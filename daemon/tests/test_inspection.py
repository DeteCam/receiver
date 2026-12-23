"""Whole inspections with the fake instruments, from the phone's point of view."""
import asyncio
import tempfile
import unittest
from pathlib import Path

import numpy as np
from memory_radio import MemoryRadio
from phone import Gone, Refused
from sample_room import SPOTS, Placed

from detecam.api import Api
from detecam.fake import FakeEstimator, FakeInstruments, FakeSession, Scenario
from detecam.models import ModelStore
from detecam.receiver import Receiver

SCENARIO = Path(__file__).parent.parent / "scenarios" / "숙소_카메라_한_대.json"
PIN = "482913"
SPEED = 200


class FakeReceiver:
    """The fake receiver without Bluetooth."""

    def __init__(self, folder, **changes):
        self.scenario = Scenario(SCENARIO, SPEED)
        for name, value in changes.items():
            setattr(self.scenario, name, value)
        self.radio, self.is_off = MemoryRadio(), asyncio.Event()
        self.receiver = Receiver(FakeInstruments(self.scenario, self.is_off.set), FakeEstimator(self.scenario), self.radio)
        api = Api(self.receiver, ModelStore(folder), "DC-01")
        self.radio.make_session = lambda send, hang_up: FakeSession(self.scenario, api, PIN, send, hang_up)
        self.receiver.on_new_camera = lambda number: self.radio.session and self.radio.session.alert({"device_id": number})

    async def connect(self, pin=PIN):
        return await self.radio.connect(pin)


async def begin(fake, room=None, identity="7c0e2f4a"):
    """Up to the point where the camera has a number: (phone, number)."""
    phone = await fake.connect()
    await phone.ask("POST", "/api/v1/inspection", {"inspection_id": identity, "phone_time_ms": 1798020000000})
    if room:
        await phone.ask("PUT", "/api/v1/room", room)
    while (answer := await phone.ask("GET", "/api/v1/devices"))["scan"]["state"] == "running":
        await asyncio.sleep(0.01)
    return phone, next(d["device_id"] for d in answer["devices"] if d["judged"] == "camera")


async def measure(fake, phone, number, spot, device_id):
    """One measurement as the app does it: start, confirm, come back, wait for the result. Returns (phone, result)."""
    promise = await phone.ask("POST", "/api/v1/measure", {"measure_id": number, "spot": spot, "device_id": device_id}, confirm=True)
    assert promise["max_s"] >= 40
    try:
        while True:
            await phone.ask("GET", "/api/v1/status")
    except Gone:
        phone = await fake.connect()
    return phone, await result_of(phone, number)


async def result_of(phone, number):
    while (result := await phone.ask("GET", f"/api/v1/measure/{number}"))["state"] == "computing":
        assert result["eta_s"] >= 1
        await asyncio.sleep(0.005)
    return result


class WholeInspection(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._folder = tempfile.TemporaryDirectory()
        self.addCleanup(self._folder.cleanup)

    def fake(self, **changes):
        return FakeReceiver(self._folder.name, **changes)

    async def follow(self, placed):
        """The whole way in a lodging room: two spots by the walls, then where the receiver says, until it says stop."""
        fake = self.fake()
        phone, camera = await begin(fake, placed.lodging())
        chosen, number = [], 0
        for number, (place, yaw, kind) in enumerate(SPOTS, 1):
            await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, yaw, kind))
            phone, result = await measure(fake, phone, number, number, camera)
            self.assertEqual(result["state"], "done")
        while True:
            following = await phone.ask("GET", "/api/v1/next", {"device_id": camera})
            if following["stop"]:
                break
            best = following["candidates"][0]
            chosen.append(best)
            number += 1
            lift = 0.24 if best["kind"] == "furniture" else 0.0
            place = placed.back([best["x"], best["y"], best["z"] + lift])
            await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, best["yaw"] - placed.turn_deg, best["kind"]))
            phone, _ = await measure(fake, phone, number, number, camera)
        return await phone.ask("GET", "/api/v1/result", {"device_id": camera}), chosen, following

    async def test_lodging_room_from_the_first_spot_to_stop(self):
        result, chosen, following = await self.follow(Placed())
        self.assertEqual(following["spots_measured"], 4)
        self.assertLessEqual(following["moved"], 0.3)
        self.assertEqual(result["advice"], "stop")
        self.assertEqual(result["confidence"], "high")
        self.assertLess(np.linalg.norm([result[a] - t for a, t in zip("xyz", (0.92 * 4.4, 0.62 * 5.2, 0.88 * 2.5))]), 0.5)
        self.assertEqual(len(chosen), 2)

    async def test_a_turned_room_gives_the_same_result(self):
        """docs U47: the phone's axes may be turned against the walls by any angle."""
        plain, plain_chosen, _ = await self.follow(Placed())
        for turn_deg in (30.0, -135.0):
            with self.subTest(turn_deg=turn_deg):
                placed = Placed(turn_deg, (3.0, -1.5, -1.3))
                turned, chosen, _ = await self.follow(placed)
                np.testing.assert_allclose(placed.back([turned[a] for a in "xyz"]), [plain[a] for a in "xyz"], atol=0.02)
                self.assertEqual(turned["from_spot"], plain["from_spot"])
                self.assertAlmostEqual((turned["azimuth"] - turn_deg - plain["azimuth"] + 180) % 360 - 180, 0, delta=0.5)
                self.assertAlmostEqual(turned["elevation"], plain["elevation"], delta=0.5)
                self.assertEqual([c["kind"] for c in chosen], [c["kind"] for c in plain_chosen])
                for a, b in zip(chosen, plain_chosen):
                    np.testing.assert_allclose(placed.back([a[k] for k in "xyz"]), [b[k] for k in "xyz"], atol=0.02)

    async def test_exam_room_lists_the_suspect_desks(self):
        fake, placed = self.fake(), Placed(12.0, (0.4, 0.2, -1.1))
        room = placed.exam()
        phone, camera = await begin(fake, room)
        for number, (place, yaw, kind) in enumerate(SPOTS, 1):
            await phone.ask("POST", "/api/v1/spots", placed.spot(number, place, yaw, kind))
            phone, _ = await measure(fake, phone, number, number, camera)
        result = await phone.ask("GET", "/api/v1/result", {"device_id": camera})
        self.assertEqual(len(result["suspect_desks"]), 8)
        self.assertEqual(result["advice"], "stop")
        sent = [[round(desk[a], 2) for a in "xyz"] for desk in room["desks"]]
        for desk in result["suspect_desks"]:
            self.assertIn([desk[a] for a in "xyz"], sent)
        with self.assertRaises(Refused):
            await phone.ask("GET", "/api/v1/next", {"device_id": camera})


if __name__ == "__main__":
    unittest.main()
