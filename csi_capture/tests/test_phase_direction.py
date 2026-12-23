import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from check_phase_direction import LOWER, UPPER, judge  # noqa: E402
from csi_record import parse, read_file  # noqa: E402
from synthetic_capture import record_bytes  # noqa: E402

SAMPLES = os.environ.get("CSI_SAMPLES")     # folder CSIKit/data/feitcsi of github.com/Gi-z/CSIKit
HT40 = 0x4A00                               # rate_n_flags: HT, 40 MHz, one stream


def packets(delay_ns, count=30, conjugated=False):
    """A direct path, a reflection 40 ns later, noise, and the sender's turn of the upper half."""
    dice, numbers = np.random.default_rng(3), np.concatenate([LOWER, UPPER])
    f = numbers * 312_500.0
    channel = np.exp(-2j * np.pi * f * delay_ns * 1e-9) + 0.4 * np.exp(-2j * np.pi * f * (delay_ns + 40) * 1e-9 + 2j)
    found = []
    for number in range(count):
        noise = 0.05 * (dice.normal(size=(2, len(f))) + 1j * dice.normal(size=(2, len(f))))
        rows = (channel * np.where(numbers > 0, 1j, 1) * np.exp(2j * np.pi * dice.random()) + noise) * 3000
        found += parse(record_bytes((np.conj(rows) if conjugated else rows)[:, None], number * 1000, 0, rate=HT40))[0]
    return found


class PhaseDirection(unittest.TestCase):
    def test_tells_the_channel_from_its_conjugate(self):
        for delay_ns in (0, 200, -350):
            self.assertEqual(judge(packets(delay_ns))[0], "channel")
            self.assertEqual(judge(packets(delay_ns, conjugated=True))[0], "conjugate")

    def test_says_when_it_cannot_tell(self):
        self.assertEqual(judge(packets(0, count=3))[0], "unclear")
        self.assertEqual(judge([replace(record, bandwidth_mhz=20) for record in packets(0)])[::2], ("unclear", 0))

    @unittest.skipUnless(SAMPLES, "CSI_SAMPLES does not name the folder with the public FeitCSI recordings")
    def test_public_recordings_hold_the_conjugate(self):
        for file in Path(SAMPLES).glob("*HT40_*.csi"):
            with self.subTest(file=file.name):
                self.assertEqual(judge(read_file(file)[0])[0], "conjugate")


if __name__ == "__main__":
    unittest.main()
