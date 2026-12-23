"""Run in csi_capture/: python3 -m unittest discover tests"""
import os
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from csi_record import parse, read_file  # noqa: E402
from synthetic_capture import CAMERA, HE80, record_bytes  # noqa: E402

SAMPLES = os.environ.get("CSI_SAMPLES")     # folder CSIKit/data/feitcsi of github.com/Gi-z/CSIKit


def rows(count=2, streams=1, subcarriers=56, seed=0):
    parts = np.random.default_rng(seed).integers(-32768, 32768, (2, count, streams, subcarriers))
    return parts[0] + 1j * parts[1]


class ReadsRecords(unittest.TestCase):
    def test_every_field(self):
        csi = rows(2, 2, 996)
        (record,), skipped = parse(record_bytes(csi, 123456789, 1767225600.25, rate=HE80, rssi=(40, 71),
                                                gain=((124, -20), (160, 8))))
        self.assertEqual(skipped, 0)
        self.assertEqual((record.card_time_us, record.host_time_s), (123456789, 1767225600.25))
        self.assertEqual((record.source, record.rssi_dbm), (CAMERA, (-40, -71)))
        self.assertEqual(record.gain, ((124, -20), (160, 8)))
        self.assertEqual((record.frame_format, record.bandwidth_mhz), ("HE", 80))
        np.testing.assert_array_equal(record.csi, csi)

    def test_values_come_row_by_row_and_i_before_q(self):
        csi = np.arange(1, 9).reshape(2, 2, 2) * (1 + 10j)
        (record,), _ = parse(record_bytes(csi, 0, 1))
        self.assertEqual(record.csi[0, 0, 1], 2 + 20j)
        self.assertEqual(record.csi[0, 1, 0], 3 + 30j)
        self.assertEqual(record.csi[1, 0, 0], 5 + 50j)

    def test_one_row(self):
        (record,), _ = parse(record_bytes(rows(1), 0, 1))
        self.assertEqual(record.csi.shape, (1, 1, 56))


class SurvivesDamage(unittest.TestCase):
    one, two, three = (record_bytes(rows(seed=n), 1000 * n, 1 + n) for n in range(3))

    def times(self, data):
        records, skipped = parse(data)
        return [r.card_time_us for r in records], skipped

    def test_cut_off_end(self):
        for lost in (1, 100, 448, 500, len(self.three) - 1):
            with self.subTest(lost=lost):
                self.assertEqual(self.times(self.one + self.two + self.three[:-lost]), ([0, 1000], len(self.three) - lost))

    def test_record_cut_off_in_the_middle_of_the_file(self):
        self.assertEqual(self.times(self.one + self.two[:300] + self.three), ([0, 2000], 300))

    def test_foreign_bytes(self):
        self.assertEqual(self.times(b"\0" * 777 + self.one + b"\xff" * 5 + self.two), ([0, 1000], 782))

    def test_empty_file(self):
        self.assertEqual(self.times(b""), ([], 0))


@unittest.skipUnless(SAMPLES, "CSI_SAMPLES does not name the folder with the public FeitCSI recordings")
class ReadsPublicRecordings(unittest.TestCase):
    """Recorded by others with FeitCSI, whose header is the same except that it leaves the host time empty."""
    subcarriers = {"HT20": 56, "HT40": 114, "VHT20": 56, "VHT40": 114, "VHT80": 242, "VHT160": 484,
                   "HESU20": 242, "HESU40": 484, "HESU80": 996, "HESU160": 1992}

    def test_all(self):
        files = sorted(Path(SAMPLES).glob("*.csi"))
        self.assertEqual(len(files), 10)
        for file in files:
            with self.subTest(file=file.name):
                name = file.stem.split("_")[0]
                records, skipped = read_file(file)
                self.assertEqual(skipped, 0)
                self.assertGreater(len(records), 20)
                for record in records:
                    self.assertEqual(record.csi.shape, (2, 1, self.subcarriers[name]))
                    self.assertTrue(name.startswith(record.frame_format))
                    self.assertTrue(name.endswith(str(record.bandwidth_mhz)))


if __name__ == "__main__":
    unittest.main()
