"""The real instruments of the receiver: the head with the antenna switch and the motor, and the AX210 with VesperCSI.

A measurement runs in a thread of its own, because HeadLink waits for its answers. It ends by itself before job.max_s,
also when nobody waits for it any more.
"""
import asyncio
import logging
import re
import subprocess
import threading
import time
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import neighbours  # noqa: F401  (finds the modules of the last two imports)
from .capture import Capture, CaptureError, Channel, kind
from .interfaces import MeasureError
from .recording import POSES_DEG, STATES, UNKNOWN, Recording
from .subcarriers import offsets_hz
from .sweep import Sweep, enough, expected_s

from antenna_tagger import GUARD_S, arrival_times, tag
from head_link import HeadError, HeadLink

MOVES_S = 10.0                  # to the three poses and back
CLOSING_S = 6.0                 # of max_s: the last movement, the way back, and the file
STARTING_S = 10.0               # longest wait for VesperCSI to listen
FIRST_PACKET_S = 5.0            # then the device is silent: five times as long as a state waits for its packets
FEWEST_STATES = 26              # with a packet, of the 51 (3 poses, 17 states): fewer than half are no measurement
CLOCK_OFF_S = 0.2               # a smaller difference to the phone's clock is mostly the way over the Bluetooth
UNDERVOLTAGE = 0x1_0001         # "now" and "since the start" in the answer of vcgencmd get_throttled

log = logging.getLogger(__name__)


def read_throttled():
    """The computer's own record of its supply voltage and temperature, such as "0x50005"."""
    try:
        said = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2, check=True)
        return said.stdout.strip().partition("=")[2]
    except (OSError, subprocess.SubprocessError) as error:
        log.warning("vcgencmd: %s", error)
        return "0x0"


class HardwareInstruments:
    def __init__(self, folder, scanner, calibrations=lambda: [], capture=None, open_head=HeadLink,
                 throttled=read_throttled, clock=time.time, sleep=time.sleep,
                 set_time=lambda unix_s: time.clock_settime(time.CLOCK_REALTIME, unix_s)):
        """folder: for the recordings. scanner: has scan(), scan_left_s(), and stimulus() of interfaces.Instruments.

        calibrations(): the list for the phone (contract, message 1). The other arguments are for tests.
        """
        self._folder, self._scanner, self._calibrations = Path(folder), scanner, calibrations
        self._capture = capture or Capture()
        self._open_head, self._throttled = open_head, throttled
        self._clock, self._sleep, self._set_time = clock, sleep, set_time
        self._link = None
        self._one_at_a_time = threading.Lock()
        self.scan, self.scan_left_s, self.stimulus = scanner.scan, scanner.scan_left_s, scanner.stimulus

    # ------------------------------------------------------------ state

    def status(self):
        pico, state = None, {}
        try:
            head = self._head()
            pico, state = head.info["fw"], head.status()
        except HeadError as error:
            log.warning("head: %s", error)
            self._close_head()
        works = state.get("fault") == "none"
        return {"pico": pico, "throttled": self._throttled(), "ax210": _word(self._capture.card_ready),
                "switch": _word(works), "nod": _word(works and state.get("sensor")), "nod_angle": state.get("deg"),
                "calibration": self._calibrations()}

    def set_clock(self, unix_s):
        if abs(unix_s - self._clock()) > CLOCK_OFF_S:
            self._set_time(unix_s)
            self._close_head()          # it has compared the Pico's clock with the old time

    def expected_s(self, devices):
        return MOVES_S + expected_s(min(device.packets_per_s for device in devices))

    async def shutdown(self):
        self._close_head()
        await asyncio.create_subprocess_exec("systemctl", "poweroff")

    def _head(self):
        if self._link is None:
            try:
                self._link = self._open_head()
            except OSError as error:                # the port is there but does not open
                raise HeadError(str(error)) from None
        return self._link

    def _close_head(self):
        link, self._link = self._link, None
        if link is not None:
            link.close()

    # ------------------------------------------------------------ measuring

    async def record(self, job):
        return await asyncio.to_thread(self._record, job)

    def _record(self, job):
        with self._one_at_a_time:
            before = int(self._throttled(), 16)
            try:
                return self._measure(job, self._clock())
            except HeadError as error:
                self._close_head()
                failure = MeasureError("head_stuck", str(error))
            except CaptureError as error:
                failure = MeasureError("no_signal", str(error))
            except MeasureError as error:
                failure = error
            finally:
                self._capture.stop()
                self._stand_up()
            if (int(self._throttled(), 16) & ~before | before & 1) & UNDERVOLTAGE:
                log.warning("the voltage was too low during a failed measurement (%s)", failure)
                failure = MeasureError("undervoltage", str(failure))
            raise failure

    def _measure(self, job, started_s):
        device, addresses = job.targets[0].device, [target.device.address for target in job.targets]
        channel = Channel(device.band, device.channel, device.width)
        head, capture = self._head(), self._capture

        def heard(since_s):
            capture.poll()
            return min(capture.count(address, since_s) for address in addresses)

        try:
            capture.start(addresses, channel)
        except OSError as error:                    # no VesperCSI, or this program may not use the card
            raise CaptureError(str(error)) from None
        head.nod(POSES_DEG[0])                      # while VesperCSI starts
        self._wait(lambda: capture.running, STARTING_S, "VesperCSI does not listen")
        self._wait(lambda: heard(0), FIRST_PACKET_S, "no packet has come")
        sweep = Sweep(head, heard, started_s + job.max_s - CLOSING_S, self._clock, self._sleep)
        finished = sweep.run()
        lost = capture.stop()
        recording = make_recording(capture.records, sweep.visits, addresses, channel)
        states = len(set(zip(recording.pose, recording.state)) - {(pose, UNKNOWN) for pose in recording.pose})
        if states < FEWEST_STATES:
            raise MeasureError("few_packets", f"packets in {states} of {len(POSES_DEG) * STATES} states")
        recording.meta = {**self._about(job, device), **recording.meta, "finished": finished, "lost_records": lost,
                          "damaged_bytes": capture.damaged_bytes, "throttled": self._throttled()}
        return self._save(recording, job)

    def _stand_up(self):
        """Brings the head back to the middle. If that fails, the recording is still good."""
        try:
            if self._link is not None:
                self._link.nod(0)
        except HeadError as error:
            log.warning("head: %s", error)
            self._close_head()

    def _wait(self, ready, longest_s, otherwise):
        until = self._clock() + longest_s
        while not ready():
            if self._clock() > until:
                raise MeasureError("no_signal", otherwise)
            self._sleep(0.01)

    # ------------------------------------------------------------ the file

    def _about(self, job, device):
        """Everything but the address of the device."""
        surface = job.spot.surface
        table = next((entry["version"] for entry in self._calibrations() if entry["band"] == device.band
                      and device.channel in entry["channels"] and entry["surface"] == surface), None)
        return {"inspection_id": job.inspection_id, "measure_id": job.measure_id,
                "targets": [{"device_id": target.device_id, "place": target.place} for target in job.targets],
                "spot": asdict(job.spot), "band": device.band, "channel": device.channel, "width": device.width,
                "calibration": table}

    def _save(self, recording, job):
        folder = self._folder / re.sub(r"[^0-9A-Za-z-]", "_", job.inspection_id)       # the phone has chosen it
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{job.measure_id:03d}.npz"
        draft = path.with_suffix(".part")
        recording.save(draft)
        draft.replace(path)
        return path


def make_recording(records, visits, addresses, channel, guard_s=GUARD_S):
    """Gives each packet its pose and its state. `meta` holds only what this function knows."""
    arrival = arrival_times([r.card_time_us for r in records], [r.host_time_s for r in records])
    wanted = [i for i, r in enumerate(records) if r.source in addresses]
    kinds = Counter(kind(records[i]) for i in wanted
                    if records[i].csi.shape[0] == 2 and _offsets(records[i]) is not None)
    if not kinds:
        raise MeasureError("no_signal", "no packet with two rows")
    usual = kinds.most_common(1)[0][0]
    kept = [i for i in wanted if kind(records[i]) == usual]
    packets, arrival = [records[i] for i in kept], arrival[kept]
    starts = [visit.start_s for visit in visits]
    state = tag(arrival, starts, [visit.state if visit.counts else UNKNOWN for visit in visits], guard_s)
    poses = np.array([UNKNOWN] + [visit.pose for visit in visits])
    pose = poses[np.where(np.isnan(arrival), 0, np.searchsorted(starts, arrival, side="right"))]
    frame_format, bandwidth_mhz, _ = usual
    source = np.array([addresses.index(packet.source) for packet in packets])
    return Recording(
        csi=np.array([packet.csi for packet in packets], np.complex64),
        freq_hz=channel.centre_mhz(bandwidth_mhz) * 1e6 + _offsets(packets[0]),
        rssi=np.array([packet.rssi_dbm for packet in packets]),
        gain=np.array([packet.gain for packet in packets], np.int16),
        t_host=np.array([packet.host_time_s for packet in packets]),
        t_card=np.array([packet.card_time_us for packet in packets], np.int64),
        source=source, pose=pose, state=state,
        angle=_angles(visits),
        switch_log=np.array([(visit.start_s, visit.pose, visit.state) for visit in visits]).reshape(-1, 3),
        short=np.array([(p, s) for p in range(len(POSES_DEG)) for s in range(STATES)
                        if np.bincount(source[(pose == p) & (state == s)], minlength=len(addresses)).min() < enough(s)],
                       int).reshape(-1, 2),
        meta={"frame_format": frame_format, "bandwidth_mhz": bandwidth_mhz, "other_packets": len(wanted) - len(kept),
              "left_out": [i for i, visit in enumerate(visits) if not visit.counts]})


def _offsets(record):
    return offsets_hz(record.frame_format, record.bandwidth_mhz, record.csi.shape[2])


def _angles(visits):
    """Mean, lowest, and highest angle in each pose and state, over all visits that count."""
    angles = np.full((len(POSES_DEG), STATES, 3), np.nan)
    for pose, state in {(visit.pose, visit.state) for visit in visits}:
        known = [visit.angle for visit in visits
                 if (visit.pose, visit.state) == (pose, state) and visit.counts and visit.angle is not None]
        if known:
            angles[pose, state] = (np.average([a.mean for a in known], weights=[a.readings for a in known]),
                                   min(a.lowest for a in known), max(a.highest for a in known))
    return angles


def _word(works):
    return "ok" if works else "fault"
