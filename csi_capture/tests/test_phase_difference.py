import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from phase_difference import against_reference, level_db, phase_deg  # noqa: E402
from synthetic_capture import Receiver  # noqa: E402


class ComparesTerminals(unittest.TestCase):
    def test_phase_and_level_in_noise(self):
        for reference in (0, 1):
            receiver = Receiver(np.random.default_rng(2), anchor=0.33 * np.exp(-2.0j), noise=0.1, reference=reference)
            signals = np.array([receiver.signals(0) for _ in range(300)])
            cross, power = against_reference(signals, reference)
            self.assertEqual(cross.shape, (300, 1))
            for value in cross[:, 0] / power[:, 0]:
                self.assertAlmostEqual(phase_deg(value), np.degrees(-2.0), delta=12)
                self.assertAlmostEqual(level_db(value), 20 * np.log10(0.33), delta=1.5)

    def test_groups_of_subcarriers(self):
        ratio = np.array([1, 1j, -0.5, 2])
        signals = np.stack([np.full(4, 3 - 1j), (3 - 1j) * ratio])[None, :, None]
        groups = [[0], [1], [2, 3]]
        cross, power = against_reference(signals, 0, groups)
        np.testing.assert_allclose(cross / power, [[1, 1j, 0.75]])
        cross, power = against_reference(signals, 1, groups)
        np.testing.assert_allclose((cross / power)[:, :2], [[1, -1j]])


if __name__ == "__main__":
    unittest.main()
