import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import card_filter  # noqa: E402

CAMERA, ANOTHER = "02:00:00:00:00:01", "02:00:00:00:00:02"


class WritesTheList(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.debugfs = Path(folder.name)
        self.file = self.debugfs / "0000:01:00.0" / "iwlmvm" / "csi_addresses"
        self.file.parent.mkdir(parents=True)
        self.file.touch()

    def test_in_the_form_the_driver_reads(self):
        """One line, addresses separated by spaces: see iwl_dbgfs_csi_addresses_write()."""
        self.assertEqual(card_filter.set_addresses([CAMERA.upper().replace(":", "-"), ANOTHER, CAMERA], self.debugfs), 1)
        self.assertEqual(self.file.read_text(), f"{CAMERA} {ANOTHER}\n")

    def test_an_empty_list_takes_the_filter_away(self):
        card_filter.set_addresses([CAMERA], self.debugfs)
        card_filter.set_addresses([], self.debugfs)
        self.assertEqual(self.file.read_text(), "\n")

    def test_no_card(self):
        self.assertEqual(card_filter.set_addresses([CAMERA], self.debugfs / "missing"), 0)

    def test_too_many(self):
        with self.assertRaises(ValueError):
            card_filter.set_addresses([f"02:00:00:00:00:{n:02x}" for n in range(21)], self.debugfs)


if __name__ == "__main__":
    unittest.main()
