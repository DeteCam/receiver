"""Every scenario can be played to its end. The one with the failures shows the app everything that can go wrong."""
import json
import tempfile
import unittest

import app
from fake_receiver import SCENARIOS, MemoryReceiver
from phone import Gone
from sample_room import SPOTS, Placed

from detecam import contract

KEYS = {"about", "scan_s", "measure_s", "compute_s", "errors", "spreads", "turned_by", "vague_spots", "fail",
        "lost_answers", "devices"}
DEVICE_KEYS = {"address", "band", "channel", "packets_per_s", "features", "camera_prob", "judged", "reasons",
               "csi_available", "after_s", "at"}


class Scenarios(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    async def test_every_scenario_finds_its_camera(self):
        for path in sorted(SCENARIOS.glob("*.json")):
            with self.subTest(scenario=path.stem):
                content = json.loads(path.read_text(encoding="utf-8"))
                self.assertLessEqual(set(content), KEYS)
                for device in content["devices"]:
                    self.assertLessEqual(set(device), DEVICE_KEYS)
                    self.assertTrue(device["address"].startswith("02:00:00:"), "made up, nobody's own")
                self.assertLessEqual(set(content.get("fail", {}).values()), set(contract.FAIL_REASONS))
                fake = MemoryReceiver(self.folder, path.stem, fail={}, lost_answers=[])
                result, _, last = await app.follow(fake.connect, Placed())
                self.assertEqual((result["advice"], last["stop"]), ("stop", True))

    async def test_everything_that_can_go_wrong(self):
        """The app measures a spot again, with a new number, until it works."""
        fake, placed, seen, trust = MemoryReceiver(self.folder, "실패와_잃은_답"), Placed(), [], []
        phone, camera = await app.begin(fake.connect, placed.lodging())
        number, lost = 0, 0
        for spot in (1, 2, 3):
            place, yaw, kind = (*SPOTS, ((1.9, 2.3, 0.99), 60.0, "furniture"))[spot - 1]
            await phone.ask("POST", "/api/v1/spots", placed.spot(spot, place, yaw, kind))
            state = None
            while state != "done":
                number += 1
                try:
                    phone, result = await app.measure(fake.connect, phone, number, spot, camera)
                except Gone:
                    lost += 1
                    phone = await app.come_back(fake.connect, number)
                    result = await app.result_of(phone, number)
                state = result["state"]
                seen.append(result["fail_reason"])
            trust.append(result["confidence"])
        self.assertEqual(lost, 1)
        self.assertEqual({reason for reason in seen if reason}, set(contract.FAIL_REASONS))
        self.assertEqual(trust, ["high", "high", "low"])
        self.assertEqual((await phone.ask("GET", "/api/v1/next", {"device_id": camera}))["spots_measured"], 3)


if __name__ == "__main__":
    unittest.main()
