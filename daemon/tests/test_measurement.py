"""Whole measurements, from the job to the file: a made-up card with a made-up head, or with the emulated firmware."""
import asyncio
import sys
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fake_card import REPOSITORY, FakeCard, FakeHead, Scanner, TrueStates, VirtualClock

sys.path.insert(0, str(REPOSITORY / "firmware/tests"))
from detecam.calibration import DESIGN, Calibration  # noqa: E402
from detecam.capture import Capture  # noqa: E402
from detecam.hardware import HardwareInstruments  # noqa: E402
from detecam.interfaces import Device, Job, MeasureError, Spot, Target  # noqa: E402
from detecam.recording import POSES_DEG, UNKNOWN, Recording  # noqa: E402
from detecam.responses import responses  # noqa: E402
from head_link import HeadError, HeadLink  # noqa: E402
from synthetic_capture import BENCH_SENDER, CAMERA  # noqa: E402
from test_head_link import EmulatedPort, emulator_ready  # noqa: E402

ERROR = {"xy": 0.03, "z": 0.03, "yaw": 1.0, "tilt": 0.5}
SPOT = Spot(1, (1.0, 2.0, 0.8), 30.0, 0.0, 0.0, ERROR, "furniture", "dielectric")
TABLES = [{"version": "t1", "band": "2.4", "channels": [1, 6, 11], "surface": "dielectric"}]


def job(max_s=60.0, senders=(CAMERA,), width="20"):
    targets = tuple(Target(7 + i, Device(address, "2.4", 6, 26.0, width=width)) for i, address in enumerate(senders))
    return Job("7c0e/../2f4a", 3, SPOT, targets, max_s)


class Bench:
    """Instruments on a clock of their own."""

    def __init__(self, test, stuck_at=None, angle_error=lambda change: 0.0, throttled=lambda: "0x0", **card):
        self.clock = VirtualClock()
        truth = TrueStates(self.clock)
        self.head = FakeHead(self.clock, truth, stuck_at, angle_error)
        self.card = FakeCard(self.clock, truth, **card)
        self.clock.after_each_wait.append(self.card.advance)
        folder = TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        test.addCleanup(self.card.close)
        self.folder = Path(folder.name)
        self.times_set = []
        self.instruments = HardwareInstruments(
            self.folder, Scanner(), lambda: TABLES, open_head=lambda: self.head, throttled=throttled,
            capture=Capture(self.card.folder, self.card.launch, self.card.debugfs, self.card.cards),
            clock=self.clock, sleep=self.clock.sleep, set_time=self.times_set.append)

    def record(self, job):
        started = self.clock()
        path = asyncio.run(self.instruments.record(job))
        self.took_s = self.clock() - started
        return path, Recording.load(path)


class Measurement(unittest.TestCase):
    def check_numbers(self, recording, card):
        """Is every number the true one?"""
        known = recording.state != UNKNOWN
        truth = [card.true_state[int(t)] for t in recording.t_card[known]]
        self.assertEqual([(s, POSES_DEG[p]) for s, p in zip(recording.state[known], recording.pose[known])], truth)

    def fails(self, bench, wanted, job):
        with self.assertRaises(MeasureError) as caught:
            bench.record(job)
        self.assertEqual(caught.exception.reason, wanted, str(caught.exception))
        self.assertFalse(list(bench.folder.rglob("*.npz")))
        self.assertFalse(list(bench.card.folder.glob("*.csi")), "the recording in the memory has to go")

    def test_leaves_a_file_with_the_right_state_for_each_packet(self):
        bench = Bench(self)
        path, recording = bench.record(job())
        self.check_numbers(recording, bench.card)
        self.assertEqual(len(recording.short), 0)
        self.assertTrue(recording.meta["finished"])
        self.assertLess(bench.took_s, 23, "about 21 s at 26 packets per second")
        self.assertEqual(bench.head.nods, [-40, -40, 0, 40, 0])
        self.assertEqual(path, bench.folder / "7c0e____2f4a/003.npz", "the phone's number must not lead elsewhere")
        self.assertNotIn(CAMERA.encode(), path.read_bytes())
        self.assertEqual(recording.meta["calibration"], "t1")
        self.assertEqual(recording.meta["lost_records"], 3 + 2)
        self.assertEqual(recording.meta["damaged_bytes"], 0)
        self.assertEqual(recording.csi.shape[1:], (2, 1, 56))
        self.assertEqual(list(recording.freq_hz[[0, -1]]), [2437e6 - 28 * 312500, 2437e6 + 28 * 312500])
        self.assertFalse(list(bench.card.folder.glob("*.csi")))
        self.assertEqual((bench.card.driver / "csi_addresses").read_text().split(), [CAMERA])

    def test_the_phases_of_the_antennas_come_back(self):
        bench = Bench(self, rate=60.0, seed=5)
        _, recording = bench.record(job())
        wired = Calibration(DESIGN.port, np.conj(bench.card.receiver.anchor))       # the card writes the conjugate
        x, _ = responses(recording, wired)
        for p, degrees in enumerate(POSES_DEG):
            for port, element in enumerate(wired.element_of_port, 1):
                found = np.mean(x[p, element] / x[p, 16]) * wired.port[element]
                off = np.degrees(np.angle(found / np.conj(bench.card.ring[degrees, port])))
                self.assertLess(abs(off), 8, f"port {port} at {degrees} degrees")

    def test_each_pose_ends_with_all_antennas_off(self):
        _, recording = Bench(self).record(job())
        for pose in range(3):
            states = recording.state[(recording.pose == pose) & (recording.state != UNKNOWN)]
            self.assertEqual(states[np.append(True, np.diff(states) != 0)].tolist(), [*range(17), 0])

    def test_a_slow_sender_takes_the_time_that_the_plan_promises(self):
        bench = Bench(self, rate=10.0, seed=2)
        _, recording = bench.record(job(max_s=80.0))
        self.check_numbers(recording, bench.card)
        self.assertLess(bench.took_s, 40)
        self.assertLess(len(recording.short), 5)
        slow = Device(CAMERA, "2.4", 6, 10.0)
        self.assertAlmostEqual(bench.instruments.expected_s([slow]), 37, delta=1)

    def test_a_gap_in_the_signal_is_filled_at_the_end_of_the_pose(self):
        bench = Bench(self, silent=[(8.0, 10.5)])
        _, recording = bench.record(job())
        self.check_numbers(recording, bench.card)
        self.assertEqual(len(recording.short), 0)

    def test_ends_in_time_with_what_it_has(self):
        bench = Bench(self, rate=10.0)
        _, recording = bench.record(job(max_s=32.0))
        self.check_numbers(recording, bench.card)
        self.assertLessEqual(bench.took_s, 32)
        self.assertFalse(recording.meta["finished"])
        self.assertGreater(len(recording.short), 0)

    def test_a_silent_device_is_no_signal(self):
        bench = Bench(self, silent=[(0, 1000)])
        self.fails(bench, "no_signal", job())
        self.assertLess(bench.clock() - 1_798_020_000, 12, "nobody should wait for long")
        self.assertEqual(bench.head.nods, [-40, 0], "the head goes back also after a failure")

    def test_a_card_that_does_not_listen_is_no_signal(self):
        self.fails(Bench(self, starts=False), "no_signal", job())
        bench = Bench(self)
        bench.instruments._capture._launch = lambda *_, **__: open("/there/is/no/vespercsi")
        self.fails(bench, "no_signal", job())

    def test_a_device_that_goes_silent_gives_too_few_packets(self):
        self.fails(Bench(self, silent=[(6, 1000)]), "few_packets", job())

    def test_a_blocked_head(self):
        bench = Bench(self, stuck_at=40)
        self.fails(bench, "head_stuck", job())
        self.assertTrue(bench.head.closed, "the next measurement has to open it anew")

    def test_a_head_that_does_not_come_back_leaves_the_recording(self):
        bench = Bench(self)
        nod = bench.head.nod

        def fails_at_the_end(degrees):
            if len(bench.head.nods) == 4:
                raise HeadError("the move was cut off: track")
            return nod(degrees)

        bench.head.nod = fails_at_the_end
        _, recording = bench.record(job())
        self.assertEqual(len(recording.short), 0)
        self.assertTrue(bench.head.closed)

    def test_low_voltage_explains_a_failure_but_does_not_make_one(self):
        words = iter(["0x0", "0x50005", "0x50000"])
        self.fails(Bench(self, stuck_at=0, throttled=lambda: next(words)), "undervoltage", job())
        _, recording = Bench(self, throttled=lambda: "0x50000").record(job())
        self.assertEqual(recording.meta["throttled"], "0x50000")

    def test_keeps_the_most_common_format_and_counts_the_rest(self):
        bench = Bench(self, others=0.2)
        _, recording = bench.record(job())
        self.check_numbers(recording, bench.card)
        self.assertEqual((recording.meta["frame_format"], recording.csi.shape[-1]), ("HT", 56))
        self.assertGreater(recording.meta["other_packets"], 20)
        self.assertEqual(len(recording.short), 0, "packets in the other format must not count as enough")

    def test_a_calibration_waits_for_both_transmitters(self):
        bench = Bench(self, senders=(CAMERA, BENCH_SENDER))
        _, recording = bench.record(job(senders=(BENCH_SENDER, CAMERA)))
        self.check_numbers(recording, bench.card)
        self.assertEqual(len(recording.short), 0)
        self.assertEqual([t["device_id"] for t in recording.meta["targets"]], [7, 8])
        for source in (0, 1):
            middle_pose = recording.state[(recording.source == source) & (recording.pose == 1)]
            counts = np.bincount(middle_pose + 1, minlength=18)
            self.assertGreaterEqual(counts[1], 2 * 3)
            self.assertGreaterEqual(counts[2:].min(), 5)

    def test_measures_a_state_again_if_the_head_was_off(self):
        # The head tells the angle of a state with the change after it: change 5 ends CH3 of the first pose.
        bench = Bench(self, angle_error=lambda change: 0.5 if change == 5 else 0.0)
        _, recording = bench.record(job())
        self.check_numbers(recording, bench.card)
        self.assertEqual(recording.meta["left_out"][0], 3)
        self.assertLess(abs(recording.angle[0, 3, 0] + 40), 0.1)
        self.assertEqual(len(recording.short), 0)

    def test_measures_the_whole_pose_again_if_the_head_does_not_come_back(self):
        # CH3 (change 5) and its second try, which change 21 ends, are both off.
        bench = Bench(self, angle_error=lambda change: 0.5 if change in (5, 21) else 0.0)
        _, recording = bench.record(job())
        self.check_numbers(recording, bench.card)
        first_pose = recording.switch_log[recording.switch_log[:, 1] == 0]
        self.assertEqual(np.sum(first_pose[:, 2] == 3), 3)
        self.assertEqual(len(recording.short), 0)
        self.assertLess(abs(recording.angle[0, 3, 0] + 40), 0.1)


class Status(unittest.TestCase):
    def test_tells_what_works(self):
        bench = Bench(self)
        self.assertEqual(bench.instruments.status(), {
            "pico": "0.1.0", "throttled": "0x0", "ax210": "ok", "switch": "ok", "nod": "ok", "nod_angle": 0.0,
            "calibration": TABLES})

    def test_a_missing_head_and_card_are_faults(self):
        bench = Bench(self)
        (bench.card.driver / "csi_enabled").unlink()
        bench.instruments._open_head = lambda: bench.head.nod(bench.head._stuck_at)
        bench.head._stuck_at = 1
        state = bench.instruments.status()
        self.assertIsNone(state["pico"])
        self.assertEqual({state[part] for part in ("ax210", "switch", "nod")}, {"fault"})

    def test_sets_the_clock_only_if_it_is_wrong_and_opens_the_head_anew(self):
        bench = Bench(self)
        bench.instruments.status()
        bench.instruments.set_clock(bench.clock() + 0.1)
        self.assertEqual((bench.times_set, bench.head.closed), ([], False))
        bench.instruments.set_clock(bench.clock() + 60)
        self.assertEqual((len(bench.times_set), bench.head.closed), (1, True))


class WatchedPort(EmulatedPort):
    """Sees what the head is told, so that the made-up card knows which antenna is on."""

    def __init__(self, truth, **options):
        super().__init__(**options)
        self._truth = truth

    def write(self, data):
        super().write(data)
        _, command, *values = data.decode().split()
        if command == "sw":
            self._truth.change(state=int(values[0]))
        elif command == "nod":
            self._truth.change(degrees=float(values[0]))


@unittest.skipUnless(emulator_ready(), "needs the built firmware and the emulator, see firmware/README.md")
class WithFirmware(unittest.TestCase):
    def instruments(self, **options):
        truth = TrueStates(time.time)
        self.card = FakeCard(time.time, truth, rate=300.0)
        self.addCleanup(self.card.close)
        folder, over = TemporaryDirectory(), threading.Event()
        self.addCleanup(folder.cleanup)

        def play():
            while not over.wait(0.001):
                self.card.advance()

        def open_head():
            head = HeadLink(WatchedPort(truth, **options))
            self.addCleanup(head.close)
            return head

        card = threading.Thread(target=play)
        instruments = HardwareInstruments(
            folder.name, Scanner(), open_head=open_head, throttled=lambda: "0x0",
            capture=Capture(self.card.folder, self.card.launch, self.card.debugfs, self.card.cards))
        card.start()
        self.addCleanup(card.join)
        self.addCleanup(over.set)
        return instruments

    def test_a_measurement_in_real_time(self):
        # The emulated Pico falls behind when this computer is busy, and its clock with it. So only the made-up head can
        # tell whether each packet has the right number; here the question is whether the firmware does what is asked.
        recording = Recording.load(asyncio.run(self.instruments().record(job())))
        self.assertTrue(recording.meta["finished"])
        first_visits = [tuple(change) for change in recording.switch_log[:, 1:]]
        for pose in range(3):
            begins = first_visits.index((pose, 0))
            self.assertEqual(first_visits[begins:begins + 17], [(pose, state) for state in range(17)])
        self.assertLess(np.abs(recording.angle[:, :, 0] - np.array(POSES_DEG)[:, None]).max(), 0.5)
        self.assertGreater(np.mean(recording.state != UNKNOWN), 0.05)

    def test_a_motor_that_turns_the_wrong_way(self):
        with self.assertRaises(MeasureError) as caught:
            asyncio.run(self.instruments(turns=-1).record(job()))
        self.assertEqual(caught.exception.reason, "head_stuck")


if __name__ == "__main__":
    unittest.main()
