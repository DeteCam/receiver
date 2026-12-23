"""The whole way: a recording with everything that goes wrong at once, and the switch log beside it."""
import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_two_ports  # noqa: E402
import process_capture  # noqa: E402
from csi_record import parse  # noqa: E402
from synthetic_capture import CAMERA, NEIGHBOUR, Receiver, record_bytes  # noqa: E402

START = 1767225600.0


def sweep(receiver, rng, rounds=3, per_second=100, state_s=0.2, wait=0.002):
    """The 17 states in turn, with packets of two senders. Returns the recording and the switch log."""
    changes = START + 1 + state_s * np.arange(17 * rounds)
    states = np.arange(17 * rounds) % 17
    packets = []
    for time in np.sort(rng.uniform(START, changes[-1] + state_s, int(per_second * (1 + state_s * len(states))))):
        # A packet meets the antenna that is on when it arrives, however late the computer notices it.
        now = np.searchsorted(changes, time, side="right") - 1
        antenna = states[now] if now >= 0 else 0
        mac = CAMERA if rng.random() < 0.7 else NEIGHBOUR
        host = time + 0.0002 + rng.exponential(wait)
        packets.append(record_bytes(**receiver.packet(antenna, time), card_us=4_290_000_000 + (time - START) * 1e6,
                                    host_s=host, mac=mac))
    return b"".join(packets), changes, states


def lead_db(noise, anchor=0.30):
    """How much stronger the reference is than the anchor alone. The noise adds to both."""
    return 10 * np.log10((1 + noise ** 2) / (anchor ** 2 + noise ** 2))


class ProcessesARecording(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(4)
        angles = self.rng.uniform(0, 2 * np.pi, 16)
        self.ring = {n + 1: 0.15 * np.exp(1j * angle) for n, angle in enumerate(angles)}
        self.receiver = Receiver(self.rng, ring=self.ring, noise=0.05)
        self.data, self.changes, self.states = sweep(self.receiver, self.rng)

    def test_finds_every_antenna(self):
        records, _ = parse(self.data)
        measurements, anchor = process_capture.process(records, self.changes, self.states, [CAMERA],
                                                       stored_anchor=self.receiver.anchor)
        self.assertLess(abs(anchor - self.receiver.anchor), 0.01)
        self.assertEqual({m.source for m in measurements}, {CAMERA})
        self.assertEqual({m.antenna for m in measurements}, set(range(17)))
        for antenna, expected in self.ring.items():
            with self.subTest(antenna=antenna):
                values = np.array([m.ring for m in measurements if m.antenna == antenna])
                self.assertGreater(len(values), 15)
                self.assertLess(np.max(np.abs(values - expected)), 0.06)        # not one packet of another antenna

    def test_without_the_guard_neighbours_mix(self):
        records, _ = parse(self.data)
        late = self.changes + 0.004                         # a switch log that is 4 ms off
        for guard, mixed in ((0.0, True), (0.02, False)):
            measurements, _ = process_capture.process(records, late, self.states, [CAMERA], self.receiver.anchor, guard)
            wrong = [m for m in measurements if abs(m.ring - self.ring.get(m.antenna, 0)) > 0.06]
            self.assertEqual(bool(wrong), mixed)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "capture.csi").write_bytes(self.data[:-100])
            with open(folder / "switches.csv", "w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["time_s", "state"])
                writer.writerows(zip(self.changes, self.states))
            arguments = ["process_capture.py", str(folder / "capture.csi"), "--switches", str(folder / "switches.csv"),
                         "--source", CAMERA, "--anchor", "0.23+0.19j", "--out", str(folder / "packets.csv")]
            with mock.patch.object(sys, "argv", arguments), contextlib.redirect_stdout(io.StringIO()) as printed:
                process_capture.main()
            with open(folder / "packets.csv", newline="") as file:
                lines = list(csv.DictReader(file))
        self.assertIn("620 damaged bytes", printed.getvalue())      # one record is 720 bytes and lost its last 100
        self.assertEqual({line["antenna"] for line in lines}, {str(n) for n in range(17)})
        self.assertEqual({line["device"] for line in lines}, {"1"})                 # not the MAC address

    def test_the_cables_may_be_plugged_in_the_other_way_round(self):
        for reference in (0, 1):
            receiver = Receiver(self.rng, ring=self.ring, noise=0.05, reference=reference)
            data, changes, states = sweep(receiver, self.rng)
            for told in (None, reference):
                measurements, _ = process_capture.process(parse(data)[0], changes, states, [CAMERA], receiver.anchor,
                                                          reference=told)
                self.assertGreater(len(measurements), 300)
                self.assertLess(max(abs(m.ring - self.ring.get(m.antenna, 0)) for m in measurements), 0.06)
                self.assertAlmostEqual(np.median([m.lead_db for m in measurements if m.antenna == 0]), lead_db(0.05),
                                       delta=0.05)

    def test_each_sender_has_signs_of_its_own(self):
        records, _ = parse(self.data)
        measurements, _ = process_capture.process(records, self.changes, self.states, [NEIGHBOUR, CAMERA],
                                                  self.receiver.anchor)
        self.assertEqual({m.source for m in measurements}, {CAMERA, NEIGHBOUR})
        self.assertEqual([m.time_s for m in measurements], sorted(m.time_s for m in measurements))
        self.assertLess(max(abs(m.ring - self.ring.get(m.antenna, 0)) for m in measurements), 0.06)


class ChecksTwoPorts(unittest.TestCase):
    def recording(self, turned_deg=lambda t: 0.0, seconds=60, **habits):
        """turned_deg: how far the phase between the ports has moved at the time t."""
        receiver = Receiver(np.random.default_rng(5), **{"noise": 0.1, **habits})
        start, packets = receiver.anchor, []
        for t in np.arange(0, seconds, 1 / 40):
            receiver.anchor = start * np.exp(1j * np.radians(turned_deg(t)))
            packets.append(record_bytes(**receiver.packet(0, t), card_us=t * 1e6, host_s=START + t + 0.001))
        return b"".join(packets)

    def check(self, data):
        (result,), _ = check_two_ports.check(parse(data)[0], [CAMERA])
        return result

    def test_rate_phase_level_and_flips(self):
        data = self.recording() + record_bytes(np.ones((1, 1, 56)), 60e6, START + 60.001)
        (result,), two_rows = check_two_ports.check(parse(data)[0], [CAMERA])
        self.assertEqual((result.kind, result.packets), ("HT 20 MHz, 1 stream", 2400))
        self.assertAlmostEqual(result.per_second, 40, delta=0.1)
        self.assertAlmostEqual(two_rows, 2400 / 2401)
        self.assertAlmostEqual(result.phase_deg % 180, np.degrees(0.7), delta=0.5)
        self.assertAlmostEqual(result.level_gap_db, lead_db(0.1), delta=0.05)
        self.assertLess(result.spread_deg, 5)
        self.assertEqual(result.sorted, 1)
        self.assertAlmostEqual(result.flips_per_s, 0.55, delta=0.3)

    def test_two_antennas_that_receive_equally_well(self):
        fading = self.check(self.recording(anchor=0.8 * np.exp(0.7j), noise=0.3))       # which is stronger changes a lot
        self.assertAlmostEqual(fading.phase_deg % 180, np.degrees(0.7), delta=1)
        self.assertGreater(fading.sorted, 0.5)
        self.assertFalse(fading.alike)
        self.assertTrue(self.check(self.recording(anchor=np.exp(0.7j), noise=0.01)).alike)

    def test_a_phase_that_stands_still_passes(self):
        still = self.check(self.recording())
        self.assertLess(still.drift_deg, 2)
        self.assertTrue(still.steady)

    def test_a_phase_that_moves_fails_although_its_spread_is_small(self):
        slow_turn = self.check(self.recording(lambda t: 12 * t / 60))
        short_step = self.check(self.recording(lambda t: 8.0 * (20 <= t < 25)))
        for moving, moved in ((slow_turn, 12), (short_step, 8)):
            self.assertLess(moving.spread_deg, 5)
            self.assertAlmostEqual(moving.drift_deg, moved, delta=1.5)
            self.assertFalse(moving.steady)

    def test_a_few_late_packets_are_no_drift(self):
        times = np.append(np.arange(0, 60, 1 / 40), 60.5)
        deviation = np.radians(np.append(np.zeros(len(times) - 1), 20))
        self.assertAlmostEqual(check_two_ports._drift_deg(deviation, times), 0)

    def test_printed_verdict(self):
        for data, verdict in ((self.recording(), "deg: steady"),
                              (self.recording(lambda t: t / 5), "deg: NOT STEADY"),
                              (self.recording(seconds=10), "deg: too short to judge"),
                              (self.recording(anchor=1, noise=0), "cannot be told apart")):
            with tempfile.TemporaryDirectory() as folder:
                capture = Path(folder) / "first.csi"
                capture.write_bytes(data)
                with mock.patch.object(sys, "argv", ["check_two_ports.py", str(capture), "--source", CAMERA]), \
                        contextlib.redirect_stdout(io.StringIO()) as printed:
                    check_two_ports.main()
            self.assertIn(verdict, printed.getvalue())


if __name__ == "__main__":
    unittest.main()
