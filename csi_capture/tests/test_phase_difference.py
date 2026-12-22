import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from phase_difference import level_db, phase_deg, port_ratio  # noqa: E402
from synthetic_capture import Receiver  # noqa: E402


class ComparesPorts(unittest.TestCase):
    def packets(self, count=300, **habits):
        receiver = Receiver(np.random.default_rng(2), flips=0, **habits)
        return [port_ratio(receiver.csi(0)) for _ in range(count)]

    def test_phase_and_level_in_noise(self):
        for ratio in self.packets(anchor=0.33 * np.exp(-2.0j), noise=0.1):
            self.assertAlmostEqual(phase_deg(ratio.value), np.degrees(-2.0), delta=12)
            self.assertAlmostEqual(level_db(ratio.value), 20 * np.log10(0.33), delta=1.5)

    def test_reference_is_the_stronger_row_wherever_it_is(self):
        ratios = self.packets(weak_reference=0.5)
        self.assertEqual({ratio.reference_row for ratio in ratios}, {0, 1})
        for ratio in ratios:
            self.assertAlmostEqual(phase_deg(ratio.value), np.degrees(0.7), delta=3)
            self.assertAlmostEqual(ratio.row_gap_db, -20 * np.log10(0.30), delta=0.5)

    def test_needs_two_rows_with_a_signal(self):
        for csi in (np.ones((1, 1, 56)), np.stack([np.ones((1, 56)), np.zeros((1, 56))])):
            with self.assertRaises(ValueError):
                port_ratio(csi)


if __name__ == "__main__":
    unittest.main()
