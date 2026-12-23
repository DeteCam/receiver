"""Runs VesperCSI for one measurement and reads its file while it grows (csi_capture/README.md, section 5)."""
import logging
import re
import shutil
import signal
import subprocess
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from . import neighbours

from antenna_tagger import card_seconds
from card_filter import DEBUGFS, set_addresses
from csi_record import BYTES_PER_VALUE, HEADER, MAX_SUBCARRIERS, parse

RUNNERS = neighbours.REPOSITORY / "csi_capture/program/runners.conf"        # which processor cores it uses
RUN_FOLDER = Path("/run/detecam")           # in the memory: faster than the microSD, and the addresses vanish with it
CARDS = Path("/sys/class/ieee80211")
AX210 = "0x2725"                # what the card tells the computer about its kind
WIDTHS = {"20": "20", "40+": "40", "40-": "HT40-", "80": "80", "160": "160"}        # ours -> VesperCSI's
LARGEST_VALUES = BYTES_PER_VALUE * 2 * 2 * MAX_SUBCARRIERS
RECENT = 200                    # records: the packets of one state, and enough of them to compare the two clocks
STOP_S = 3.0
LOST = re.compile(r"Records lost: (\d+) in the netlink buffer, (\d+) in the ring buffer, (\d+) while writing")

log = logging.getLogger(__name__)


class CaptureError(Exception):
    """The card or VesperCSI does not work."""


@dataclass(frozen=True)
class Channel:
    band: str                   # "2.4" or "5"
    number: int                 # of the main 20 MHz channel
    width: str = "20"           # "20", "40+" (the second channel lies above the main one), "40-" (below), "80", "160"

    @property
    def main_mhz(self):
        if self.band == "5":
            return 5000 + 5 * self.number
        return 2484 if self.number == 14 else 2407 + 5 * self.number

    def centre_mhz(self, packet_mhz):
        """Middle of a packet. It may be narrower than the channel; it always contains the main channel."""
        if packet_mhz == 20:
            return self.main_mhz
        if packet_mhz == 40 and self.width in ("40+", "40-"):
            return self.main_mhz + (10 if self.width == "40+" else -10)
        first = 149 if self.number >= 149 else 36               # the wide channels of 5 GHz are counted from here
        channels = packet_mhz // 5
        lowest = first + (self.number - first) // channels * channels
        return 5000 + 5 * (lowest + channels // 2 - 2)

    @property
    def narrower(self):
        """The next smaller width round the same main channel, or None."""
        if self.width == "20":
            return None
        width = {"160": "80", "80": "40+" if self.centre_mhz(40) > self.main_mhz else "40-"}.get(self.width, "20")
        return replace(self, width=width)


def find_card(cards=CARDS):
    """The folder of the AX210, or None. The Wi-Fi of a laptop often has the same driver, and it must be left alone."""
    for number in sorted(Path(cards).glob("*/device/device")):
        if number.read_text().strip() == AX210 and (number.parent / "driver").resolve().name == "iwlwifi":
            return number.parents[1]
    return None


def switch_on(card):
    """Ends a block of all Wi-Fi (rfkill). Under it no interface comes up, and VesperCSI waits forever."""
    for block in card.glob("rfkill*/soft"):
        block.write_text("0")


class Capture:
    """The records of one measurement at a time: start(), then poll() again and again, then stop()."""

    def __init__(self, folder=RUN_FOLDER, launch=subprocess.Popen, debugfs=DEBUGFS, cards=CARDS):
        self._folder, self._launch, self._debugfs, self._cards = Path(folder), launch, Path(debugfs), Path(cards)
        self._file, self._log = self._folder / "capture.csi", self._folder / "vespercsi.log"
        self._process = self._reader = None
        self._begin()

    def _begin(self):
        self.records = []
        self.damaged_bytes = 0
        self._rest = b""                    # a record that is not complete yet
        self._kinds = {}                    # address -> Counter of the kinds of its packets

    @property
    def card_ready(self):
        """Is the card there, with the driver that gives CSI?"""
        return find_card(self._cards) is not None and any(self._debugfs.glob("*/iwlmvm/csi_enabled"))

    def start(self, addresses, channel):
        """Lets the card listen to these senders only. Returns at once; `running` tells when it listens."""
        self._begin()
        card = find_card(self._cards)
        if card is None:
            raise CaptureError("no AX210 with the iwlwifi driver")
        if not set_addresses(addresses, self._debugfs):
            raise CaptureError("the driver does not give CSI")
        switch_on(card)
        self._folder.mkdir(parents=True, exist_ok=True)
        self._file.write_bytes(b"")         # VesperCSI adds to a file that is there
        # -u keeps packets of every format. Without it, all but one kind would be thrown away in silence.
        command = ["vespercsi", "-i", (card / "macaddress").read_text().strip(), "-f", str(channel.main_mhz),
                   "-w", WIDTHS[channel.width], "-u", "-c", str(RUNNERS), "-o", str(self._file)]
        self._incomplete = self._incomplete_records()
        with open(self._log, "wb") as output:
            self._process = self._launch(command, stdout=output, stderr=subprocess.STDOUT)
        self._reader = open(self._file, "rb", buffering=0)

    @property
    def running(self):
        self._check()
        return b"Capture Runner started" in self._log.read_bytes()

    def _check(self):
        if self._process.poll() is not None:
            raise CaptureError(f"VesperCSI has ended: {self._last_words()}")

    def poll(self):
        """Reads the records that have come since the last time."""
        self._check()
        self._read()

    def _read(self):
        self._rest += self._reader.read() or b""
        while (size := self._next_size()) is not None:
            found, damaged = parse(self._rest[:size])
            self._rest = self._rest[size:]
            self.damaged_bytes += damaged
            for record in found:
                self.records.append(record)
                self._kinds.setdefault(record.source, Counter())[kind(record)] += 1

    def _next_size(self):
        """Bytes at the front of the rest that can be read now, or None if the first record is not complete."""
        if len(self._rest) < HEADER.size:
            return None
        values = int.from_bytes(self._rest[:4], "little")
        if values > LARGEST_VALUES:
            return len(self._rest)          # damaged: parse() looks for the next record in all that is there
        return HEADER.size + values if len(self._rest) >= HEADER.size + values else None

    def count(self, address, since_s):
        """Packets of a sender that have arrived since then. Only the kind that this sender sends most counts.

        A late record can belong to a packet from before, so this compares the clocks as antenna_tagger.py does, but
        quickly, because it is asked every few milliseconds.
        """
        if address not in self._kinds:
            return 0
        usual = self._kinds[address].most_common(1)[0][0]
        recent = self.records[-RECENT:]
        card = card_seconds([r.card_time_us for r in recent])
        arrival = card + np.min(np.array([r.host_time_s for r in recent]) - card)
        return sum(r.source == address and kind(r) == usual for r, time_s in zip(recent, arrival) if time_s >= since_s)

    def stop(self, keep=None):
        """Ends VesperCSI and returns how many records got lost on the way, or None if it did not say so.

        keep: a file for the raw records. Otherwise they vanish, because they hold the addresses.
        """
        if self._process is None:
            self._file.unlink(missing_ok=True)          # from a start that failed
            return None
        self._process.send_signal(signal.SIGINT)        # the only signal that it ends by itself on
        try:
            self._process.wait(timeout=STOP_S)
        except subprocess.TimeoutExpired:
            log.error("VesperCSI did not end by itself")
            self._process.kill()
            self._process.wait()
        self._process = None
        self._read()
        self.damaged_bytes += len(self._rest)
        self._reader.close()
        said = LOST.search(self._log.read_text(errors="replace"))
        if keep is not None:
            shutil.copyfile(self._file, keep)
        self._file.unlink(missing_ok=True)
        if said is None:
            return None
        return sum(map(int, said.groups())) + self._incomplete_records() - self._incomplete

    def _incomplete_records(self):
        """Records of which the driver has got only a part, since it was loaded."""
        return sum(int(file.read_text()) for file in self._debugfs.glob("*/iwlmvm/csi_incomplete"))

    def _last_words(self):
        lines = self._log.read_text(errors="replace").strip().splitlines()
        return lines[-1] if lines else "it said nothing"


def kind(record):
    return record.frame_format, record.bandwidth_mhz, record.csi.shape
