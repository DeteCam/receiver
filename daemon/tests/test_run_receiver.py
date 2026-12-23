"""The start program puts the real parts together. Only the air is made up here."""
import asyncio
import base64
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch

from sample_frames import Air
from test_scanner import CAMERA, access_point, camera

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import list_devices  # noqa: E402
import run_receiver  # noqa: E402
from detecam import monitor, scanner  # noqa: E402
from detecam.frames import text  # noqa: E402
from traffic_features import FEATURE_NAMES  # noqa: E402


class RealParts(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, air = Path(folder.name), Air(camera(), [access_point()])
        in_this_air = partial(scanner.Scanner, clock=air.clock, sleep=air.sleep)
        for patched in patch.object(monitor, "Monitor", lambda: air), patch.object(scanner, "Scanner", in_this_air):
            patched.start()
            self.addCleanup(patched.stop)

    def judged(self, instruments):
        found = {}
        asyncio.run(instruments.scan(lambda device: found.update({device.address: device.judged})))
        return found[text(CAMERA)]

    def test_the_model_of_the_phone_judges(self):
        nobody = json.dumps({"kind": "boosted-trees", "features": FEATURE_NAMES, "start": -5, "camera_from": 0.7,
                             "other_below": 0.3, "trees": []}).encode()
        instruments, _, models = run_receiver.real_parts(self.folder)
        self.assertEqual(self.judged(instruments), "camera")
        models.put("1", hashlib.sha256(nobody).hexdigest(), base64.b64encode(nobody))
        self.assertEqual(self.judged(instruments), "other")
        instruments, _, _ = run_receiver.real_parts(self.folder)
        self.assertEqual(self.judged(instruments), "other", "it is still there after a restart")

    def test_the_list_on_the_screen_hides_the_addresses(self):
        arguments = ["list_devices.py", "--data", str(self.folder), "--mine", text(CAMERA).upper()]
        with patch.object(sys, "argv", arguments), contextlib.redirect_stdout(io.StringIO()) as screen:
            list_devices.main()
        lines = screen.getvalue().splitlines()
        self.assertEqual(len(lines), 2, lines)
        self.assertEqual([line.endswith("<- mine") for line in lines if "| camera" in line], [True], lines)
        self.assertNotRegex(screen.getvalue(), "([0-9a-f]{2}:){5}")


if __name__ == "__main__":
    unittest.main()
