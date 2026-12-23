"""A made-up head and wireless card. The card writes, as VesperCSI does, what the antennas would give at each moment.

It knows the true state of the switch for each packet, so a test can compare it with the number that the packet got.
"""
import bisect
import heapq
import signal
import sys
import tempfile
from pathlib import Path

import numpy as np

REPOSITORY = Path(__file__).resolve().parents[2]
for folder in ("csi_capture/tests", "csi_capture/tools", "firmware/host"):
    sys.path.insert(0, str(REPOSITORY / folder))
from head_link import Angle, HeadError, SwitchChange  # noqa: E402
from synthetic_capture import CAMERA, HT20, Receiver, record_bytes  # noqa: E402

CLOCK_ERROR = 20e-6             # of the card's crystal
CARD_ZERO_US = 2 ** 32 - 5_000_000      # the card's clock starts over 5 s after the beginning


class VirtualClock:
    """Time that passes only while somebody waits."""

    def __init__(self):
        self.now, self.after_each_wait = 1_798_020_000.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        for call in self.after_each_wait:
            call()


class TrueStates:
    """What the switch and the head really did: (time, state, degrees)."""

    def __init__(self, clock):
        self._clock, self._times, self._what = clock, [clock()], [(0, 0.0)]

    def change(self, state=None, degrees=None):
        old_state, old_degrees = self._what[-1]
        self._times.append(self._clock())
        self._what.append((old_state if state is None else state, old_degrees if degrees is None else degrees))

    def at(self, time_s):
        return self._what[max(0, bisect.bisect_right(self._times, time_s) - 1)]


class FakeHead:
    """The calls of HeadLink that a measurement needs."""

    def __init__(self, clock, truth, stuck_at=None, angle_error=lambda change: 0.0):
        self._clock, self._truth, self._stuck_at, self._angle_error = clock, truth, stuck_at, angle_error
        self.info = {"fw": "0.1.0"}
        self.changes, self.nods, self.closed = 0, [], False

    def nod(self, degrees):
        if degrees == self._stuck_at:
            raise HeadError("the move was cut off: track")
        self._clock.sleep(2.5 if degrees != self._truth.at(self._clock())[1] else 0.3)
        self._truth.change(degrees=float(degrees))
        self.nods.append(degrees)
        return float(degrees)

    def switch(self, state):
        self._clock.sleep(0.002)
        before, degrees = self._truth.at(self._clock())
        self._truth.change(state=state)
        self.changes += 1
        mean = degrees + self._angle_error(self.changes)        # of the state that ends now
        angle = Angle(9, mean, mean - 0.02, mean + 0.02)
        change = SwitchChange(self._clock(), self.changes, state, before, 0x08C, angle)
        self._clock.sleep(0.002)
        return change

    def status(self):
        return {"fault": "none", "sensor": 1, "deg": self._truth.at(self._clock())[1]}

    def close(self):
        self.closed = True


class FakeCard:
    """Card, driver, and VesperCSI. `launch` stands in for subprocess.Popen."""

    def __init__(self, clock, truth, rate=26.0, senders=(CAMERA,), others=0.0, silent=(), starts=True, seed=1):
        """rate: packets per second of each sender. others: share of the packets in an old format.

        silent: stretches of time without packets, (from, to) in seconds after the start of VesperCSI.
        """
        self._clock, self._truth, self._rate, self._senders = clock, truth, rate, senders
        self._others, self._silent, self._starts = others, silent, starts
        self.rng = np.random.default_rng(seed)
        phases = self.rng.uniform(-np.pi, np.pi, (3, 16))
        self.ring = {(pose, antenna + 1): 0.15 * np.exp(1j * phases[p, antenna])
                     for p, pose in enumerate((-40.0, 0.0, 40.0)) for antenna in range(16)}
        self.receiver = Receiver(self.rng, noise=0.05)
        self.set_up = self._ring_of_the_pose    # called with (state, degrees, time) before each packet
        self.true_state = {}            # card's time in us -> (state, degrees)
        self.code, self.command = None, None
        self._temporary = tempfile.TemporaryDirectory()
        root = Path(self._temporary.name)
        self.folder, self.debugfs, self.cards = root / "run", root / "debugfs", root / "cards"
        self.driver = self.debugfs / "0000:01:00.0/iwlmvm"
        self.driver.mkdir(parents=True)
        for name, text in (("csi_enabled", "0\n"), ("csi_addresses", "\n"), ("csi_incomplete", "7\n")):
            (self.driver / name).write_text(text)
        (root / "iwlwifi").mkdir()
        (self.cards / "phy0/device").mkdir(parents=True)
        (self.cards / "phy0/device/driver").symlink_to(root / "iwlwifi")
        (self.cards / "phy0/device/device").write_text("0x2725\n")
        (self.cards / "phy0/macaddress").write_text("02:00:00:00:00:aa\n")
        (self.cards / "phy0/rfkill0").mkdir()
        self._block = self.cards / "phy0/rfkill0/soft"
        self._block.write_text("1\n")

    def close(self):
        self._temporary.cleanup()

    # ------------------------------------------------------------ the process

    def launch(self, command, stdout, stderr):
        self.command, self.code = command, None
        self._said, self._file = Path(stdout.name), Path(command[command.index("-o") + 1])
        self._begun, self._waiting, self._unwritten = self._clock(), [], b""
        self._next = {mac: self._begun + 0.5 + self.rng.exponential(1 / self._rate) for mac in self._senders}
        if self._starts and self._block.read_text().strip() == "0":
            self._said.write_text("\x1b[32m[INFO]\x1b[0m Capture Runner started\n")
        return self

    def poll(self):
        return self.code

    def send_signal(self, number):
        assert number == signal.SIGINT, "VesperCSI ends by itself on this signal only"
        self.advance()
        self._write(self._unwritten)
        with open(self._said, "a") as said:
            said.write("Records lost: 1 in the netlink buffer, 2 in the ring buffer, 0 while writing\n")
        (self.driver / "csi_incomplete").write_text("9\n")
        self.code = 0

    def wait(self, timeout=None):
        return self.code

    # ------------------------------------------------------------ the packets

    def advance(self):
        """Lets the packets come that are due by now."""
        if self.command is None or self.code is not None:
            return
        now = self._clock()
        for mac, due in self._next.items():
            while due <= now:
                if not any(begin <= due - self._begun < end for begin, end in self._silent):
                    self._receive(mac, due)
                due += self.rng.exponential(1 / self._rate)
            self._next[mac] = due
        ready = b""
        while self._waiting and self._waiting[0][0] <= now:
            ready += heapq.heappop(self._waiting)[2]
        whole = max(0, len(ready) - 100)            # the last record is there only in part until the next time
        self._write(self._unwritten + ready[:whole])
        self._unwritten = ready[whole:]

    def _receive(self, mac, time_s):
        state, degrees = self._truth.at(time_s)
        card_us = (int((time_s - self._begun) * 1e6 * (1 + CLOCK_ERROR)) + CARD_ZERO_US) % 2 ** 32
        self.true_state[card_us] = state, degrees
        old = self.rng.random() < self._others
        self.set_up(state, degrees, time_s)
        packet = self.receiver.packet(state, time_s, 52 if old else 56)
        late = 0.0005 + self.rng.exponential(0.001) + (0.03 if self.rng.random() < 0.05 else 0)
        arrives = max([time_s + late] + [entry[0] for entry in self._waiting])      # records keep their order
        record = record_bytes(**packet, card_us=card_us, host_s=arrives, mac=mac, rate=0x4100 if old else HT20)
        heapq.heappush(self._waiting, (arrives, len(self.true_state), record))

    def _ring_of_the_pose(self, state, degrees, time_s):
        self.receiver.ring = {state: self.ring.get((degrees, state), 0)}

    def _write(self, data):
        with open(self._file, "ab") as file:
            file.write(data)


class Scanner:
    """The part that looks for devices. A measurement does not use it."""

    async def scan(self, found):
        pass

    def scan_left_s(self):
        return 0.0

    def stimulus(self, kind, start_s, end_s):
        pass
