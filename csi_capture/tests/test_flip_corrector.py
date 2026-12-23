import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from card_model import flips  # noqa: E402
from flip_corrector import anchor_value, restore_signs, ring_antenna, signs_in_time  # noqa: E402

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


class RestoresSignsInTime(unittest.TestCase):
    """Three poses, and in each all antennas off, 16 antennas, and all off again; 5 packets each, 26 in a second."""
    POSE, PLACE, _ = (axis.ravel() for axis in np.indices((3, 18, 5)))
    STATE = PLACE % 17
    TIME = np.arange(len(POSE)) / 26 + 2 * 0.012 * (18 * POSE + PLACE) + 3.0 * POSE

    def wrong(self, strength, per_s, seed, anchor=ANCHOR):
        """Shares of the packets whose sign is wrong: by the rule for a whole measurement, and packet by packet.
        strength: of the ring antennas against the anchor. At 1.0 packet by packet is as often wrong as in the rooms."""
        dice = np.random.default_rng(seed)
        ring = strength * abs(anchor) / np.sqrt(2) * (dice.normal(size=(3, 17)) + 1j * dice.normal(size=(3, 17)))
        ring[:, 0] = 0
        signs = flips(self.TIME, dice, per_s)
        noise = 0.01 * (dice.normal(size=len(signs)) + 1j * dice.normal(size=len(signs)))
        power = dice.uniform(0.5, 2.0, (len(signs), 1))
        cross = signs[:, None] * (anchor + ring[self.POSE, self.STATE] + noise)[:, None] * power
        got = signs_in_time(cross, power, np.array([anchor]), self.TIME, self.POSE, self.STATE)
        alone = np.where(restore_signs(cross[:, 0], anchor)[1], -1, 1)
        self.found = got
        return np.mean(got.sign != signs), np.mean(alone != signs)

    def test_better_than_packet_by_packet(self):
        for per_s, limit in ((0.0, 0.01), (0.55, 0.02), (2.0, 0.04)):
            together, alone = np.mean([self.wrong(1.0, per_s, seed) for seed in range(60)], axis=0)
            self.assertLess(together, limit)
            self.assertGreater(alone, 0.05)

    def test_no_worse_when_the_card_flips_at_every_packet(self):
        together, alone = np.mean([self.wrong(1.0, np.inf, seed) for seed in range(60)], axis=0)
        self.assertAlmostEqual(together, alone, delta=0.005)

    def test_weak_antennas_are_never_wrong(self):
        for per_s in (0.55, np.inf):
            self.assertEqual(max(self.wrong(0.2, per_s, seed)[0] for seed in range(20)), 0)
            self.assertGreater(np.min(self.found.certainty), 0.99)

    def test_counts_the_flips_and_knows_when_it_is_unsure(self):
        rates, sure, unsure = [], [], []
        for seed in range(60):
            self.wrong(1.0, 0.55, seed)
            rates.append(self.found.flips_per_s)
        self.assertAlmostEqual(np.mean(rates), 0.55, delta=0.15)
        for seed in range(60):
            dice = np.random.default_rng(seed)
            ring = 0.3 / np.sqrt(2) * (dice.normal(size=17) + 1j * dice.normal(size=17))
            ring[0], state = 0, np.repeat(np.arange(17), 5)
            signs = flips(np.arange(85) / 26, dice, np.inf)
            cross = (signs * (ANCHOR + ring[state]))[:, None]
            found = signs_in_time(cross, np.ones((85, 1)), np.array([ANCHOR]), np.arange(85) / 26, 0 * state, state)
            sure += list((found.sign != signs)[found.certainty > 0.95])
            unsure += list((found.sign != signs)[found.certainty < 0.7])
        self.assertLess(np.mean(sure), 0.03)
        self.assertGreater(np.mean(unsure), 0.2)

    def test_one_stay_and_one_packet(self):
        for count in (1, 2):
            found = signs_in_time(-ANCHOR * np.ones((count, 1)), np.ones((count, 1)), np.array([ANCHOR]),
                                  np.arange(count) / 26, np.zeros(count), np.full(count, 3))
            self.assertEqual(found.sign.tolist(), [-1.0] * count)


if __name__ == "__main__":
    unittest.main()
