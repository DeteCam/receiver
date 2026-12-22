import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from csi_record import parse  # noqa: E402
from source_filter import from_sources, normalize_mac  # noqa: E402
from synthetic_capture import BENCH_SENDER, CAMERA, NEIGHBOUR, record_bytes  # noqa: E402


class FiltersSources(unittest.TestCase):
    def test_keeps_the_camera_and_our_sender(self):
        senders = [CAMERA, NEIGHBOUR, BENCH_SENDER, CAMERA]
        records, _ = parse(b"".join(record_bytes([[[1]], [[1]]], n, 1, mac=mac) for n, mac in enumerate(senders)))
        self.assertEqual(from_sources(records, [CAMERA.upper(), BENCH_SENDER.replace(":", "-")]).tolist(),
                         [True, False, True, True])
        self.assertEqual(from_sources([], [CAMERA]).tolist(), [])

    def test_refuses_what_is_no_address(self):
        for text in ("", "02:00:00:00:00", "02:00:00:00:00:0g", "camera"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                normalize_mac(text)


if __name__ == "__main__":
    unittest.main()
