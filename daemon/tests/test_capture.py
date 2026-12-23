"""The file of VesperCSI while it grows, its command, and the frequencies of the subcarriers."""
import sys
import unittest

import numpy as np
from fake_card import REPOSITORY, FakeCard, TrueStates, VirtualClock

sys.path.insert(0, str(REPOSITORY / "csi_capture/tests"))
from detecam.capture import Capture, CaptureError, Channel  # noqa: E402
from detecam.subcarriers import USED, offsets_hz  # noqa: E402
from synthetic_capture import BENCH_SENDER, CAMERA, HE80, record_bytes  # noqa: E402


class GrowingFile(unittest.TestCase):
    def setUp(self):
        self.clock = VirtualClock()
        self.card = FakeCard(self.clock, TrueStates(self.clock), rate=0.001)      # writes nothing by itself
        self.addCleanup(self.card.close)
        self.capture = Capture(self.card.folder, self.card.launch, self.card.debugfs, self.card.cards)
        self.addCleanup(self.capture.stop)

    def write(self, data):
        self.card._write(data)
        self.capture.poll()

    def record(self, number, mac=CAMERA, late_s=0.0):
        return record_bytes(np.full((2, 1, 56), 100 + number), 10_000 * number, 1000 + 0.01 * number + late_s, mac)

    def test_waits_for_the_rest_of_a_record(self):
        self.capture.start([CAMERA], Channel("2.4", 6))
        data = self.record(1) + self.record(2)
        for begin in range(0, len(data), 100):
            self.write(data[begin:begin + 100])
            self.assertEqual(len(self.capture.records), min(begin + 100, len(data)) // (len(data) // 2))
        self.assertEqual([record.csi[0, 0, 0] for record in self.capture.records], [101, 102])

    def test_finds_the_next_record_after_damage(self):
        self.capture.start([CAMERA], Channel("2.4", 6))
        self.write(self.record(1) + b"\xff" * 50 + self.record(2))
        self.assertEqual((len(self.capture.records), self.capture.damaged_bytes), (2, 50))

    def test_counts_by_the_time_of_the_packet(self):
        self.capture.start([CAMERA], Channel("2.4", 6))
        self.write(self.record(1) + self.record(2) + self.record(3, late_s=0.03) + self.record(6))
        self.write(self.record(7, BENCH_SENDER))
        self.assertEqual(self.capture.count(CAMERA, 1000.035), 1, "packet 3 came to us at 1000.06 but is from 1000.03")
        self.assertEqual(self.capture.count(CAMERA, 1000.015), 3)
        self.assertEqual(self.capture.count(BENCH_SENDER, 0), 1)
        self.assertEqual(self.capture.count("02:00:00:00:00:09", 0), 0)

    def test_starts_vespercsi_for_the_channel_of_the_device(self):
        self.capture.start([CAMERA, BENCH_SENDER], Channel("5", 40, "40-"))
        command = " ".join(self.card.command)
        self.assertTrue(command.startswith("vespercsi -i 02:00:00:00:00:aa -f 5200 -w HT40- -u -c "), command)
        self.assertTrue(self.capture.running)
        self.assertEqual((self.card.driver / "csi_addresses").read_text().split(), [CAMERA, BENCH_SENDER])
        self.assertEqual(self.capture.stop(), 3 + 2, "three that VesperCSI tells and two that the driver has counted")
        self.assertIsNone(self.capture.stop(), "a second time does nothing")

    def test_tells_why_vespercsi_has_ended(self):
        self.capture.start([CAMERA], Channel("2.4", 6))
        self.card._said.write_text("Failed to set the frequency\n")
        self.card.code = 1
        for call in (self.capture.poll, lambda: self.capture.running):
            with self.assertRaisesRegex(CaptureError, "Failed to set the frequency"):
                call()

    def test_a_missing_card_or_driver(self):
        (self.card.driver / "csi_addresses").unlink()
        with self.assertRaisesRegex(CaptureError, "driver"):
            self.capture.start([CAMERA], Channel("2.4", 6))
        (self.card.cards / "phy0/device/device").write_text("0x51f1\n")         # the Wi-Fi of a laptop
        self.assertFalse(self.capture.card_ready)
        with self.assertRaisesRegex(CaptureError, "no AX210"):
            self.capture.start([CAMERA], Channel("2.4", 6))


class Frequencies(unittest.TestCase):
    def test_middle_of_a_packet(self):
        for channel, packet_mhz, middle in (
                (Channel("2.4", 6), 20, 2437), (Channel("2.4", 14), 20, 2484), (Channel("2.4", 6, "40+"), 40, 2447),
                (Channel("2.4", 11, "40-"), 40, 2452), (Channel("5", 36, "80"), 80, 5210),
                (Channel("5", 48, "80"), 80, 5210), (Channel("5", 48, "80"), 40, 5230),
                (Channel("5", 48, "80"), 20, 5240), (Channel("5", 100, "80"), 80, 5530),
                (Channel("5", 157, "80"), 80, 5775), (Channel("5", 165), 20, 5825),
                (Channel("5", 100, "160"), 160, 5570)):
            self.assertEqual(channel.centre_mhz(packet_mhz), middle, (channel, packet_mhz))

    def test_narrower_channels(self):
        for number, half in ((36, "40+"), (48, "40-"), (100, "40+"), (136, "40-"), (149, "40+"), (161, "40-")):
            channel, widths = Channel("5", number, "160"), []
            while channel := channel.narrower:
                self.assertEqual(channel.number, number)
                widths.append(channel.width)
            self.assertEqual(widths, ["80", half, "20"])
        self.assertEqual(Channel("2.4", 6, "40-").narrower, Channel("2.4", 6))

    def test_subcarriers_lie_evenly_around_the_middle(self):
        counts = {("legacy", 20): 52, ("HT", 20): 56, ("HT", 40): 114, ("VHT", 80): 242, ("VHT", 160): 484,
                  ("HE", 20): 242, ("HE", 40): 484, ("HE", 80): 996, ("HE", 160): 1992}
        for (frame_format, width), count in counts.items():
            offsets = offsets_hz(frame_format, width, count)
            self.assertEqual(len(offsets), count)
            np.testing.assert_allclose(offsets, -offsets[::-1])
            self.assertTrue(np.all(np.diff(offsets) > 0))
            self.assertLess(offsets[-1], width / 2 * 1e6)
        self.assertEqual(len(USED), len(counts) + 2, "VHT20 and VHT40 are as HT20 and HT40")

    def test_an_unknown_number_of_subcarriers_has_no_frequencies(self):
        self.assertIsNone(offsets_hz("HT", 20, 52))
        self.assertIsNone(offsets_hz("EHT", 20, 242))

    def test_a_wide_packet_can_be_read(self):
        clock = VirtualClock()
        card = FakeCard(clock, TrueStates(clock), rate=0.001)
        self.addCleanup(card.close)
        capture = Capture(card.folder, card.launch, card.debugfs, card.cards)
        self.addCleanup(capture.stop)
        capture.start([CAMERA], Channel("5", 36, "80"))
        card._write(record_bytes(np.ones((2, 1, 996)), 0, 1000, rate=HE80))
        capture.poll()
        record, = capture.records
        self.assertEqual((record.frame_format, record.bandwidth_mhz, record.csi.shape), ("HE", 80, (2, 1, 996)))


if __name__ == "__main__":
    unittest.main()
