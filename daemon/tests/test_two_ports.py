"""The bench test of the two ports with a made-up card: it passes a steady one, and says what is wrong with others."""
import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import record_two_ports
from detecam.capture import Capture, CaptureError, Channel
from fake_card import CAMERA, FakeCard, TrueStates, VirtualClock

from csi_record import read_file


class TwoPorts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def card(self, **options):
        self.clock = VirtualClock()
        self.fake = FakeCard(self.clock, TrueStates(self.clock), **{"rate": 40.0, **options})
        self.addCleanup(self.fake.close)
        self.clock.after_each_wait.append(self.fake.advance)
        return Capture(self.fake.folder, self.fake.launch, self.fake.debugfs, self.fake.cards)

    def run_test(self, capture, address=CAMERA, **options):
        """(word of the verdict, what was on the screen)"""
        screen = io.StringIO()
        with contextlib.redirect_stdout(screen):
            word = record_two_ports.run_test(capture, address, Channel("2.4", 6), table=self.folder / "table.csv",
                                             clock=self.clock, sleep=self.clock.sleep, **options)
        return word, screen.getvalue()

    def table(self):
        with open(self.folder / "table.csv", newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def test_a_steady_card_passes(self):
        word, screen = self.run_test(self.card(), note="카메라 3 m")
        self.assertEqual(word, "PASS", screen)
        self.assertEqual(screen.count("dBm\n"), 6 + 1, "one line every 10 s and one at the end")
        line, = self.table()
        self.assertEqual((line["result"], line["note"], line["kind"]), ("PASS", "카메라 3 m", "HT 20 MHz, 1 stream"))
        self.assertAlmostEqual(float(line["per_second"]), 40, delta=3)
        self.assertLess(float(line["spread_deg"]), 3)
        self.assertAlmostEqual(float(line["level_gap_db"]), 10.4, delta=0.2)
        self.assertLess(float(line["flips_per_s"]), 1.5)
        self.assertEqual(line["lost"], "5")
        self.assertNotIn(CAMERA, screen + str(line))

    def test_a_phase_that_turns_slowly_fails(self):
        capture = self.card()
        turn = np.exp(1j * np.radians(12) * 0.2 / 60)               # 12 degrees in a minute, a step at each wait
        self.clock.after_each_wait.append(lambda: setattr(self.fake.receiver, "anchor",
                                                          self.fake.receiver.anchor * turn))
        word, screen = self.run_test(capture)
        self.assertEqual(word, "FAIL", screen)
        self.assertIn("The phase difference moves", screen)
        self.assertGreater(float(self.table()[0]["drift_deg"]), 5)

    def test_a_quiet_sender_is_not_the_fault_of_the_card(self):
        word, screen = self.run_test(self.card(rate=12.0))
        self.assertEqual(word, "TOO FEW", screen)

    def test_two_ports_that_cannot_be_told_apart(self):
        capture = self.card()
        self.fake.receiver.anchor, self.fake.receiver.noise = 1.0, 0.01
        word, screen = self.run_test(capture)
        self.assertEqual(word, "ALIKE", screen)
        self.assertIn("Move one antenna", screen)

    def test_nothing_from_this_address(self):
        word, screen = self.run_test(self.card(), address="02:00:00:00:00:09")
        self.assertEqual(word, "NOTHING", screen)
        self.assertRegex(screen, r"\d+ packets of other senders")
        self.assertEqual(self.table()[0]["packets"], "0")

    def test_only_one_port(self):
        capture = self.card()
        both = self.fake.receiver.packet
        self.fake.receiver.packet = lambda *arguments: {**(packet := both(*arguments)), "rows": packet["rows"][:1]}
        word, screen = self.run_test(capture)
        self.assertEqual(word, "FAIL", screen)
        self.assertIn("Only one port", screen)
        self.assertRegex(screen, r"came: \d+ HT 20 MHz, 1 rows")

    def test_a_short_recording_is_not_judged(self):
        self.assertEqual(self.run_test(self.card(), seconds=20)[0], "TOO SHORT")
        word, screen = self.run_test(self.card(silent=[(30, 100)]))
        self.assertEqual(word, "TOO SHORT", "the sender stopped after half a minute")
        self.assertIn("Packets came for 29 seconds", screen)

    def test_lines_are_added_to_the_table(self):
        for note in ("first", "second"):
            self.run_test(self.card(), note=note)
        self.assertEqual([line["note"] for line in self.table()], ["first", "second"])

    def test_keeps_the_raw_records_only_when_asked(self):
        kept = self.folder / "kept.csi"
        self.run_test(self.card(), keep=kept)
        records, skipped = read_file(kept)
        self.assertEqual((len(records), skipped), (int(self.table()[0]["packets"]), 0))
        self.assertFalse((self.fake.folder / "capture.csi").exists())

    def test_vespercsi_that_never_listens(self):
        with self.assertRaisesRegex(CaptureError, "does not begin"):
            self.run_test(self.card(starts=False))


class Missing(unittest.TestCase):
    """What the user is told to do first."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.pci = Path(folder.name)
        clock = VirtualClock()
        self.fake = FakeCard(clock, TrueStates(clock))
        self.addCleanup(self.fake.close)
        self.capture = Capture(self.fake.folder, self.fake.launch, self.fake.debugfs, self.fake.cards)

    def missing(self, user=0, program="/usr/local/bin/vespercsi"):
        with mock.patch("os.geteuid", return_value=user), mock.patch("shutil.which", return_value=program):
            return record_two_ports.missing(self.capture, self.pci)

    def test_one_after_another(self):
        self.assertIn("sudo", self.missing(user=1000))
        self.assertIn("does not see the AX210", self.missing())
        (self.pci / "0000:01:00.0").mkdir()
        (self.pci / "0000:01:00.0/device").write_text("0x2725\n")
        self.assertIsNone(self.missing())
        self.assertIn("VesperCSI", self.missing(program=None))
        (self.fake.driver / "csi_enabled").unlink()
        self.assertIn("driver", self.missing())


if __name__ == "__main__":
    unittest.main()
