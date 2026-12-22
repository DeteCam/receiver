import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from flip_corrector import anchor_value, restore_signs, ring_antenna  # noqa: E402

ANCHOR = 0.30 * np.exp(0.7j)


def flipped_packets(value, count, seed=3, noise=0.01, flips=0.4):
    rng = np.random.default_rng(seed)
    signs = np.where(rng.random(count) < flips, -1, 1)
    return signs * (value + noise * (rng.normal(size=count) + 1j * rng.normal(size=count))), signs


class FindsTheAnchor(unittest.TestCase):
    def test_flipped_packets_do_not_cancel(self):
        packets, _ = flipped_packets(ANCHOR, 40, flips=0.5)
        self.assertLess(abs(np.mean(packets)), 0.1)
        self.assertAlmostEqual(abs(anchor_value(packets)), 0.30, delta=0.01)

    def test_stored_value_settles_the_sign(self):
        packets, _ = flipped_packets(ANCHOR, 5)
        for sign in (1, -1):
            self.assertLess(abs(anchor_value(packets, stored=sign * ANCHOR * np.exp(0.5j)) - sign * ANCHOR), 0.02)

    def test_one_wrong_packet_among_three(self):
        packets = [ANCHOR, -ANCHOR, 0.95 * np.exp(2.5j)]
        self.assertLess(abs(anchor_value(packets, stored=ANCHOR) - ANCHOR), 0.02)

    def test_no_packets(self):
        with self.assertRaises(ValueError):
            anchor_value([])


class RestoresSigns(unittest.TestCase):
    def test_every_antenna_weaker_than_the_anchor(self):
        for angle in np.arange(0, 360, 30):
            with self.subTest(angle=angle):
                ring = 0.15 * np.exp(1j * np.radians(angle))        # the anchor is 6 dB stronger
                packets, signs = flipped_packets(ANCHOR + ring, 200)
                restored, flipped, certainty = restore_signs(packets, ANCHOR)
                self.assertEqual(flipped.tolist(), (signs < 0).tolist())
                self.assertLess(abs(np.mean(ring_antenna(restored, ANCHOR)) - ring), 0.005)
                self.assertGreater(certainty.min(), 0.7)

    def test_an_antenna_that_drowns_the_anchor_is_marked_as_unsure(self):
        sideways = ANCHOR + 1j * ANCHOR * 5 - ANCHOR * 0.95
        _, _, certainty = restore_signs([sideways], ANCHOR)
        self.assertLess(certainty[0], 0.05)


if __name__ == "__main__":
    unittest.main()
