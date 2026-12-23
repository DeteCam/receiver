"""Whole inspections with the fake instruments, from the phone's point of view."""
import tempfile
import unittest

import app
import numpy as np
from fake_receiver import MemoryReceiver
from phone import Refused
from sample_room import SIZE, SPOTS, Placed

CAMERA = np.multiply((0.92, 0.62, 0.88), SIZE)          # where the scenario has hidden it


class WholeInspection(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    async def follow(self, placed):
        return await app.follow(MemoryReceiver(self.folder).connect, placed)

    async def test_lodging_room_from_the_first_spot_to_stop(self):
        result, chosen, following = await self.follow(Placed())
        self.assertEqual(following["spots_measured"], 4)
        self.assertLessEqual(following["moved"], 0.3)
        self.assertEqual(following["candidates"], [])
        self.assertEqual((result["advice"], result["confidence"]), ("stop", "high"))
        self.assertLess(np.linalg.norm([result[axis] for axis in "xyz"] - CAMERA), 0.5)
        self.assertEqual(len(chosen), 2)

    async def test_a_turned_room_gives_the_same_result(self):
        """docs U47: the phone's axes may be turned against the walls by any angle."""
        plain, plain_chosen, _ = await self.follow(Placed())
        for turn_deg in (30.0, -135.0):
            with self.subTest(turn_deg=turn_deg):
                placed = Placed(turn_deg, (3.0, -1.5, -1.3))
                turned, chosen, _ = await self.follow(placed)
                place = placed.back([turned[a] for a in "xyz"])
                np.testing.assert_allclose(place, [plain[a] for a in "xyz"], atol=0.02)
                self.assertEqual(turned["from_spot"], plain["from_spot"])
                off = (turned["azimuth"] - turn_deg - plain["azimuth"] + 180) % 360 - 180
                self.assertAlmostEqual(off, 0, delta=0.5)
                self.assertAlmostEqual(turned["elevation"], plain["elevation"], delta=0.5)
                self.assertEqual([c["kind"] for c in chosen], [c["kind"] for c in plain_chosen])
                for a, b in zip(chosen, plain_chosen):
                    np.testing.assert_allclose(placed.back([a[k] for k in "xyz"]), [b[k] for k in "xyz"], atol=0.02)

    async def test_exam_room_lists_the_suspect_desks(self):
        fake, placed = MemoryReceiver(self.folder, "시험실_카메라_한_대"), Placed(12.0, (0.4, 0.2, -1.1))
        room = placed.exam()
        phone, camera = await app.begin(fake.connect, room)
        for number, (place, yaw, kind) in enumerate(SPOTS, 1):
            await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, yaw, kind))
            phone, _ = await app.measure(fake.connect, phone, number, number, camera)
            result = await phone.ask("GET", "/api/v1/result", {"device_id": camera})
            self.assertEqual(result["advice"], "stop" if number == len(SPOTS) else "next")
        self.assertEqual(len(result["suspect_desks"]), 8)
        sent = [[round(desk[axis], 2) for axis in "xyz"] for desk in room["desks"]]
        for desk in result["suspect_desks"]:
            self.assertIn([desk[axis] for axis in "xyz"], sent)
        for name, body in (("GET /api/v1/next", {"device_id": camera}),
                           ("POST /api/v1/stimulus", {"kind": "light", "start_ms": 1, "end_ms": 2})):
            with self.subTest(name), self.assertRaises(Refused) as refused:
                await phone.ask(*name.split(), body)
            self.assertEqual(refused.exception.name, "bad_request")


if __name__ == "__main__":
    unittest.main()
