import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from antenna_tagger import UNKNOWN, arrival_times, tag  # noqa: E402

START = 1767225600.0                        # Unix time at which the synthetic recordings begin


def recording(seconds=60, per_second=26, card_start_us=5_000_000, drift=40e-6, seed=1):
    """True arrival times, the card's clock, and the late host stamps of a camera's packets."""
    rng = np.random.default_rng(seed)
    true = START + np.sort(rng.uniform(0, seconds, seconds * per_second))
    card = (card_start_us + (true - START) * 1e6 * (1 + drift)).astype(np.int64) % 2 ** 32
    wait = 0.0002 + rng.exponential(0.003, len(true))
    wait[rng.random(len(true)) < 0.02] += 0.1               # now and then the computer is busy
    return true, card, true + wait


class LinesUpTheClocks(unittest.TestCase):
    def test_undoes_the_wait_in_the_queues(self):
        true, card, host = recording()
        error = arrival_times(card, host) - true
        self.assertGreater(np.max(host - true), 0.1)
        self.assertLess(np.max(np.abs(error)), 0.002)

    def test_card_clock_starts_over(self):
        true, card, host = recording(card_start_us=2 ** 32 - 30_000_000)
        self.assertTrue(np.any(np.diff(card) < 0))
        self.assertLess(np.max(np.abs(arrival_times(card, host) - true)), 0.002)

    def test_no_guess_around_a_clock_that_was_set_anew(self):
        true, card, host = recording()
        for step in (-3.0, 3.0):
            with self.subTest(step=step):
                moved = np.where(true > START + 30, host + step, host)
                expected = np.where(true > START + 30, true + step, true)
                arrival = arrival_times(card, moved)
                known = ~np.isnan(arrival)
                self.assertLess(np.max(np.abs(arrival - expected)[known]), 0.002)
                self.assertGreater(known.mean(), 0.9)

    def test_recording_without_host_times(self):
        self.assertTrue(np.all(np.isnan(arrival_times([1, 2, 3], [0, 0, 0]))))
        self.assertEqual(len(arrival_times([], [])), 0)


class TagsAntennas(unittest.TestCase):
    changes, states = [10.0, 11.0, 12.0], [0, 5, 16]

    def test_state_between_two_changes(self):
        self.assertEqual(tag([10.5, 11.5, 99.0], self.changes, self.states).tolist(), [0, 5, 16])

    def test_drops_packets_around_a_change(self):
        near = [10.99, 11.0, 11.01, 11.97, 11.985]
        self.assertEqual(tag(near, self.changes, self.states, guard_s=0.02).tolist(),
                         [UNKNOWN, UNKNOWN, UNKNOWN, 5, UNKNOWN])

    def test_nothing_is_known_before_the_first_change(self):
        self.assertEqual(tag([9.0, np.nan], self.changes, self.states).tolist(), [UNKNOWN, UNKNOWN])

    def test_refuses_a_mixed_up_log(self):
        with self.assertRaises(ValueError):
            tag([10.5], [11.0, 10.0], [1, 2])


if __name__ == "__main__":
    unittest.main()
