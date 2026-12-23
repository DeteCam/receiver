import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from csi_record import parse  # noqa: E402
from measure_gain_steps import angles, changes  # noqa: E402
from synthetic_capture import Receiver, record_bytes  # noqa: E402
from terminals import QUARTER_DB, STEP_PHASE_DEG  # noqa: E402

TABLE = {gain: (turn_0, turn_1) for gain, turn_0, turn_1 in STEP_PHASE_DEG["2.4"]}


def recording(levels_dbm, packets=600):
    """One sender whose level goes back and forth between these, without changing anything else."""
    dice = np.random.default_rng(8)
    receiver, data, time_s = Receiver(dice, anchor=0.3 * np.exp(1j), noise=0.004), b"", 1.0
    for level in dice.choice(levels_dbm, packets):
        time_s += dice.exponential(0.01)
        receiver.level_dbm = level
        data += record_bytes(**receiver.packet(0, time_s), card_us=time_s * 1e6, host_s=time_s)
    return parse(data)[0]


class FindsTheTable(unittest.TestCase):
    def test_steps_that_changes_join(self):
        """Terminal 1 is 10.5 dB weaker. From one of these levels to the next, only one of them takes another step."""
        found, seen = changes(recording((-46.0, -40.0, -38.0, -36.0, -32.0)))
        for terminal in (0, 1):
            group, = angles(found, seen, terminal)
            steps = [step * QUARTER_DB for step in group]
            self.assertEqual(len(steps), 3)
            want = np.array([TABLE[min(TABLE, key=lambda gain: abs(gain - step))][terminal] for step in steps])
            got = np.array([degrees for degrees, _ in group.values()])
            np.testing.assert_allclose(got - got[0], want - want[0], atol=0.2)

    def test_steps_that_no_change_joins(self):
        records = recording((-28.0,), 50) + recording((-34.0,), 50)
        for i, record in enumerate(records):        # a second apart, so that no two of them make a pair
            object.__setattr__(record, "card_time_us", 1_000_000 * i)
        found, seen = changes(records)
        self.assertEqual(found, [])
        self.assertEqual([list(group) for group in angles(found, seen, 0)], [[84], [108]])


if __name__ == "__main__":
    unittest.main()
