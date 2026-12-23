"""Every message of the contract: fields, order, and what the receiver does with them."""
import asyncio
import base64
import hashlib
import json
import logging
import tempfile
import unittest
from dataclasses import replace
from unittest import mock

import app
from fake_receiver import MemoryReceiver
from phone import Gone, Refused
from sample_room import SPOTS, Placed

from detecam import contract
from detecam.fake import FakeEstimator, FakeInstruments
from detecam.models import ModelStore

ROOM = Placed(30.0, (3.0, -1.5, -1.3))


class SlowEstimator(FakeEstimator):
    """Calculates only while the test lets it, and remembers what it was asked."""

    def __init__(self, scenario):
        super().__init__(scenario)
        self.may_go_on, self.asked = asyncio.Event(), []
        self.may_go_on.set()

    async def add(self, job, recording):
        self.asked.append((job.measure_id, round(job.spot.yaw, 1)))
        await self.may_go_on.wait()
        return await super().add(job, recording)


class ApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.fake = MemoryReceiver(self.folder)
        self.estimator = self.fake.receiver.estimator = SlowEstimator(self.fake.scenario)

    async def refused(self, name, method, path, body=None):
        with self.assertRaises(Refused) as refused:
            await self.phone.ask(method, path, body)
        self.assertEqual(refused.exception.name, name, refused.exception)
        return str(refused.exception)

    async def begin(self, room=ROOM.lodging(), spots=1):
        """An inspection with a map and the first spots."""
        self.phone, self.camera = await app.begin(self.fake.connect, room)
        for number in range(1, spots + 1):
            await self.phone.ask("POST", "/api/v1/spots", ROOM.spot(number, *SPOTS[number - 1]))

    async def measure(self, number=1, spot=1):
        self.phone, result = await app.measure(self.fake.connect, self.phone, number, spot, self.camera)
        return result


class TheReceiver(ApiTest):
    async def test_status(self):
        self.phone = await self.fake.connect()
        status = await self.phone.ask("GET", "/api/v1/status")
        self.assertEqual(set(status), {"serial", "firmware", "uptime_s", "throttled", "ax210", "switch", "nod",
                                       "nod_angle", "model", "calibration"})
        self.assertEqual(set(status["firmware"]), {"daemon", "pico"})
        self.assertEqual((status["serial"], status["uptime_s"], status["model"]), ("DC-01", 0, None))
        self.assertEqual(await self.phone.ask("GET", "/api/v1/status"), status)

    async def test_model(self):
        self.phone = await self.fake.connect()
        for version, content in (("0.1.0", b"first"), ("0.2.0", b"x" * contract.LARGEST_MODEL)):
            label = {"version": version, "sha256": hashlib.sha256(content).hexdigest()}
            await self.phone.ask("PUT", "/api/v1/model", {**label, "data": base64.b64encode(content).decode()})
            self.assertEqual((await self.phone.ask("GET", "/api/v1/status"))["model"], label)
            self.assertEqual(ModelStore(self.folder).path.read_bytes(), content)
        self.assertEqual(len(list(self.fake.models.path.parent.glob("*.model"))), 1)

    async def test_a_model_that_did_not_arrive_well_changes_nothing(self):
        self.phone = await self.fake.connect()
        good = {"version": "1", "sha256": hashlib.sha256(b"model").hexdigest(),
                "data": base64.b64encode(b"model").decode()}
        await self.phone.ask("PUT", "/api/v1/model", good)
        too_large = b"x" * (contract.LARGEST_MODEL + 1)
        for name, change in (("bad_request", {"sha256": "0" * 64}), ("bad_request", {"data": "no base64!"}),
                             ("bad_request", {"data": base64.b64encode(b"other").decode()}),
                             ("too_large", {"data": base64.b64encode(too_large).decode()})):
            with self.subTest(change={key: value[:20] for key, value in change.items()}):
                await self.refused(name, "PUT", "/api/v1/model", {**good, "version": "2", **change})
                self.assertEqual(self.fake.models.current(), {"version": "1", "sha256": good["sha256"]})
                self.assertEqual(self.fake.models.path.read_bytes(), b"model")

    async def test_power(self):
        await self.begin()
        answer = await self.phone.ask("POST", "/api/v1/power", {"action": "shutdown"}, confirm=True)
        self.assertEqual(answer, {"off_after_s": 20})
        await asyncio.wait_for(self.fake.is_off.wait(), 1)
        await self.refused("bad_request", "POST", "/api/v1/power", {"action": "restart"})

    async def test_unknown_names(self):
        self.phone = await self.fake.connect()
        for method, path in (("GET", "/"), ("POST", "/api/v1/status"), ("GET", "/api/v2/status"),
                             ("GET", "/api/v1/measure/x"), ("DELETE", "/api/v1/measure/1")):
            with self.subTest(method=method, path=path):
                await self.refused("unknown_path", method, path)


class Fields(ApiTest):
    async def test_missing_and_wrong_fields_are_named(self):
        await self.begin()
        room, spot = ROOM.lodging(), ROOM.spot(2, *SPOTS[1])
        measure = {"measure_id": 1, "spot": 1, "device_id": self.camera}
        beacon = {"device_id": self.camera, "x": 1, "y": 1, "z": 1}
        requests = (
            ("POST", "inspection", {"inspection_id": "7c0e2f4a", "phone_time_ms": 1},
             {"phone_time_ms": -1, "inspection_id": ""}),
            ("PUT", "room", {key: room[key] for key in ("space", "size", "planes")},
             {"space": "garden", "size": [4, 5], "planes": [{"type": "roof", "point": [0, 0, 0], "normal": [1, 0, 0]}],
              "furniture_tops": [{"points": [[0, 0, 0], [1, 1, 1]]}], "wall_spots": [{"x": 1, "y": 1, "z": 1}],
              "obstacles": [{"points": "none"}], "desks": {}}),
            ("PUT", "model", {"version": "1", "sha256": "0", "data": "AA=="}, {"version": 1}),
            ("POST", "stimulus", {"kind": "light", "start_ms": 1, "end_ms": 2}, {"kind": "sound", "end_ms": 0}),
            ("POST", "spots", spot, {"seq": 0, "x": "1", "y": None, "z": float("nan"), "yaw": 400, "pitch": True,
                                     "kind": "floor", "surface": "wood",
                                     "pose_error": {"xy": 0.05, "z": 0.02, "yaw": 1}}),
            ("POST", "measure", measure, {"measure_id": "1", "spot": 1.5, "device_id": -1}),
            ("POST", "calibrate", {"measure_id": 1, "spot": 1, "transmitters": [beacon]},
             {"transmitters": [{"device_id": self.camera, "x": 1, "y": 1}]}),
            ("GET", "result", {"device_id": 1}, {"device_id": None}),
            ("GET", "next", {"device_id": 1}, {"device_id": "1"}),
            ("POST", "power", {"action": "shutdown"}, {"action": "sleep"}),
        )
        inner = {"planes": "type", "furniture_tops": "points", "wall_spots": "yaw", "obstacles": "points",
                 "pose_error": "tilt"}
        for method, path, body, wrong in requests:
            for field in body:
                with self.subTest(path=path, missing=field):
                    left = {name: value for name, value in body.items() if name != field}
                    self.assertIn(field, await self.refused("bad_request", method, f"/api/v1/{path}", left))
            for field, value in wrong.items():
                with self.subTest(path=path, wrong=field):
                    said = await self.refused("bad_request", method, f"/api/v1/{path}", {**body, field: value})
                    self.assertIn(inner.get(field, "z" if field == "transmitters" else field), said)
        self.assertEqual(self.fake.receiver.inspection.spots.keys(), {1})

    async def test_planes_that_do_not_show_the_room(self):
        await self.begin()
        room = ROOM.lodging()
        room["planes"] = room["planes"][:2] + room["planes"][-1:]
        self.assertIn("planes", await self.refused("bad_request", "PUT", "/api/v1/room", room))

    async def test_devices(self):
        await self.begin()
        answer = await self.phone.ask("GET", "/api/v1/devices")
        self.assertEqual(answer["scan"], {"state": "done"})
        self.assertEqual([d["judged"] for d in answer["devices"]], ["camera", "unsure", "other"])
        for device in answer["devices"]:
            self.assertEqual(set(device), {"device_id", "band", "channel", "oui", "mac_hash", "pps", "features",
                                           "camera_prob", "judged", "reasons", "csi_available"})
            self.assertEqual((len(device["features"]), len(device["mac_hash"]), len(device["oui"])), (25, 16, 8))
        self.assertNotIn("02:00:00:00", json.dumps(answer))             # an address never leaves the receiver
        self.assertEqual(await self.phone.ask("GET", "/api/v1/devices"), answer)

    async def test_a_crowded_place_still_fits_into_one_answer(self):
        reasons = ("올림 위주", "일정한 간격", "카메라에 흔한 제조사")
        crowd = [replace(self.fake.scenario.devices[0], address=f"02:00:00:00:{i // 256:02x}:{i % 256:02x}",
                         camera_prob=i / 200, features=(-1.234e-05,) * 25, reasons=reasons) for i in range(200)]
        self.fake.scenario.devices, self.fake.scenario.appears = crowd, {device.address: 0 for device in crowd}
        await self.begin(spots=0)
        devices = (await self.phone.ask("GET", "/api/v1/devices"))["devices"]
        self.assertEqual(len(devices), 120)
        self.assertEqual((devices[0]["camera_prob"], devices[-1]["camera_prob"]), (0.995, 0.4))

    async def test_scan_and_alert(self):
        self.fake.scenario.speed = 40
        self.phone = await self.fake.connect()
        await self.phone.ask("POST", "/api/v1/inspection", {"inspection_id": "a", "phone_time_ms": 1})
        answer = await self.phone.ask("GET", "/api/v1/devices")
        self.assertEqual((answer["devices"], answer["scan"]["state"]), ([], "running"))
        self.assertGreaterEqual(answer["scan"]["eta_s"], 1)
        while (answer := await self.phone.ask("GET", "/api/v1/devices"))["scan"]["state"] == "running":
            await asyncio.sleep(0.01)
        camera = next(d["device_id"] for d in answer["devices"] if d["judged"] == "camera")
        self.assertEqual(self.phone.alerts, [{"device_id": camera}])


class Order(ApiTest):
    async def test_before_the_inspection(self):
        self.phone = await self.fake.connect()
        for method, path in (("PUT", "room"), ("GET", "devices"), ("POST", "stimulus"), ("POST", "spots"),
                             ("POST", "measure"), ("POST", "calibrate"), ("GET", "result"), ("GET", "next")):
            with self.subTest(path=path):
                await self.refused("bad_request", method, f"/api/v1/{path}", {"device_id": 1})
        await self.refused("not_found", "GET", "/api/v1/measure/1")     # so a phone notices that we have restarted

    async def test_before_the_map(self):
        await self.begin(room=None, spots=0)
        await self.refused("bad_request", "POST", "/api/v1/spots", ROOM.spot(1, *SPOTS[0]))

    async def test_what_does_not_exist(self):
        await self.begin()
        for body in ({"measure_id": 1, "spot": 2, "device_id": self.camera},
                     {"measure_id": 1, "spot": 1, "device_id": 99}):
            with self.subTest(body=body):
                await self.refused("not_found", "POST", "/api/v1/measure", body)
        await self.refused("not_found", "GET", "/api/v1/measure/1")
        for path in ("result", "next"):
            for device in (99, self.camera):
                with self.subTest(path=path, device=device):
                    await self.refused("not_found", "GET", f"/api/v1/{path}", {"device_id": device})

    async def test_nothing_changes_under_a_recording(self):
        await self.begin()
        body = {"measure_id": 1, "spot": 1, "device_id": self.camera}
        promise = await self.phone.ask("POST", "/api/v1/measure", body)         # not confirmed, so it has not begun yet
        self.assertEqual((await self.phone.ask("GET", "/api/v1/measure/1"))["state"], "measuring")
        self.assertEqual(await self.phone.ask("POST", "/api/v1/measure", body), promise)
        for method, path, other in (
                ("POST", "measure", {**body, "measure_id": 2}), ("PUT", "room", ROOM.lodging()),
                ("POST", "power", {"action": "shutdown"}), ("POST", "spots", ROOM.spot(1, *SPOTS[1])),
                ("POST", "inspection", {"inspection_id": "other", "phone_time_ms": 1})):
            with self.subTest(path=path):
                await self.refused("busy", method, f"/api/v1/{path}", other)

    async def test_while_it_calculates(self):
        await self.begin()
        self.estimator.may_go_on.clear()
        self.phone = await app.start(self.fake.connect, self.phone, 1, 1, self.camera)
        measure = await self.phone.ask("GET", "/api/v1/measure/1")
        self.assertEqual(measure["state"], "computing")
        self.assertEqual(set(measure), {"measure_id", "spot", "device_id", "state", "eta_s"})
        self.assertGreaterEqual(measure["eta_s"], 1)
        body = {"measure_id": 2, "spot": 1, "device_id": self.camera}
        await self.refused("busy", "POST", "/api/v1/measure", body)
        body["transmitters"] = [{"device_id": 1, "x": 1, "y": 1, "z": 1}]
        await self.refused("busy", "POST", "/api/v1/calibrate", body)
        await self.refused("busy", "GET", "/api/v1/result", {"device_id": self.camera})
        await self.refused("busy", "GET", "/api/v1/next", {"device_id": self.camera})
        await self.phone.ask("POST", "/api/v1/spots", ROOM.spot(2, *SPOTS[1]))          # the user may already walk on
        await self.phone.ask("GET", "/api/v1/devices")
        self.estimator.may_go_on.set()
        self.assertEqual((await app.result_of(self.phone, 1))["state"], "done")


class Measuring(ApiTest):
    async def test_the_result_of_one_spot(self):
        await self.begin()
        result = await self.measure()
        self.assertEqual(set(result), {"measure_id", "spot", "device_id", "state", "eta_s", "fail_reason",
                                       "map_spread_deg", "confidence"})
        self.assertEqual((result["state"], result["eta_s"], result["fail_reason"]), ("done", 0, None))
        self.assertEqual(self.fake.radio.times_off, 1)
        answer = await self.phone.ask("GET", "/api/v1/next", {"device_id": self.camera})
        self.assertEqual((answer["moved"], answer["spots_measured"], answer["stop"]), (None, 1, False))

    async def test_failures(self):
        self.fake.scenario.fail = {1: "no_signal", 2: "compute"}
        await self.begin()
        for number, reason in self.fake.scenario.fail.items():
            result = await self.measure(number)
            self.assertEqual((result["state"], result["fail_reason"], result["eta_s"]), ("failed", reason, 0))
            self.assertNotIn("map_spread_deg", result)
            await self.refused("not_found", "GET", "/api/v1/result", {"device_id": self.camera})
        self.assertEqual((await self.measure(3))["state"], "done")

    async def test_a_part_that_breaks_does_not_stop_the_receiver(self):
        async def breaks(*_):
            raise OSError("the wireless card is gone")

        async def never_ends(*_):
            await asyncio.sleep(60)

        await self.begin()
        for number, record in enumerate((breaks, never_ends), 1):
            with (self.subTest(record=record.__name__), mock.patch.object(FakeInstruments, "record", record),
                  mock.patch("detecam.receiver.GRACE_S", 0.02 - contract.SHORTEST_LIMIT_S)):
                result = await self.measure(number)
                self.assertEqual((result["state"], result["fail_reason"]), ("failed", "internal"))
        with mock.patch.object(SlowEstimator, "add", breaks):
            self.assertEqual((await self.measure(3))["fail_reason"], "compute")
        self.assertEqual((await self.measure(4))["state"], "done")

    async def test_a_scan_that_breaks_is_tried_again(self):
        scan, tries = FakeInstruments.scan, []

        async def breaks_once(instruments, found):
            tries.append(1)
            if len(tries) == 1:
                raise OSError("the wireless card is busy")
            await scan(instruments, found)

        with mock.patch.object(FakeInstruments, "scan", breaks_once), mock.patch("detecam.receiver.SCAN_PAUSE_S", 0.01):
            await self.begin()
        self.assertGreaterEqual(len(tries), 2)

    async def test_a_lost_answer(self):
        """The phone does not know whether the measurement has begun. It asks for it, or simply starts it again."""
        self.fake.scenario.lost_answers = [1]
        await self.begin()
        body = {"measure_id": 1, "spot": 1, "device_id": self.camera}
        with self.assertRaises(Gone):
            await self.phone.ask("POST", "/api/v1/measure", body)
        self.phone = await app.come_back(self.fake.connect, 1)
        self.assertEqual((await app.result_of(self.phone, 1))["state"], "done")
        promise = await self.phone.ask("POST", "/api/v1/measure", body, confirm=True)
        self.assertEqual(promise["measure_id"], 1)
        await asyncio.sleep(0.05)
        self.assertEqual(self.fake.radio.times_off, 1)


class ChangesAfterwards(ApiTest):
    async def times_left(self, *numbers):
        return [(await self.phone.ask("GET", f"/api/v1/measure/{number}"))["eta_s"] for number in numbers]

    async def test_a_new_map_calculates_every_spot_again(self):
        await self.begin(spots=2)
        for number in (1, 2):
            await self.measure(number, number)
        before = await self.phone.ask("GET", "/api/v1/result", {"device_id": self.camera})
        self.estimator.asked.clear()
        self.estimator.may_go_on.clear()
        await self.phone.ask("PUT", "/api/v1/room", ROOM.lodging())
        self.assertEqual((await self.phone.ask("GET", "/api/v1/measure/1"))["state"], "computing")
        await self.refused("busy", "GET", "/api/v1/result", {"device_id": self.camera})
        self.estimator.expected_s = lambda job: 30.0
        await self.phone.ask("PUT", "/api/v1/room", ROOM.lodging())                      # and once more in between
        self.assertEqual(await self.times_left(1, 2), [30, 60])
        del self.estimator.expected_s
        self.estimator.may_go_on.set()
        for number in (1, 2):
            self.assertEqual((await app.result_of(self.phone, number))["state"], "done")
        self.assertEqual(await self.phone.ask("GET", "/api/v1/result", {"device_id": self.camera}), before)
        self.assertEqual([number for number, _ in self.estimator.asked][-2:], [1, 2])

    async def test_a_spot_sent_again_counts_only_when_it_is_different(self):
        await self.begin()
        await self.measure()
        self.estimator.asked.clear()
        await self.phone.ask("POST", "/api/v1/spots", ROOM.spot(1, *SPOTS[0]))
        self.assertEqual((await self.phone.ask("GET", "/api/v1/measure/1"))["state"], "done")
        place, yaw, kind = SPOTS[0]
        await self.phone.ask("POST", "/api/v1/spots", ROOM.spot(1, place, yaw + 5, kind))
        self.assertEqual((await app.result_of(self.phone, 1))["state"], "done")
        self.assertEqual(self.estimator.asked, [(1, yaw + 5)])

    async def test_calibration_turns_the_spot(self):
        await self.begin(spots=2)
        for number in (1, 2):
            await self.measure(number, number)
        self.estimator.asked.clear()
        self.estimator.may_go_on.clear()
        self.estimator.expected_s = lambda job: 0.0 if job.measure_id == 3 else 30.0
        body = {"measure_id": 3, "spot": 1, "transmitters": [{"device_id": 1, "x": 1, "y": 1, "z": 1}]}
        promise = await self.phone.ask("POST", "/api/v1/calibrate", body, confirm=True)
        self.assertEqual(set(promise), {"measure_id", "expected_s", "max_s"})
        await self.phone.gone()
        self.phone = await self.fake.connect()
        result = await app.result_of(self.phone, 3)
        self.assertEqual(set(result), {"measure_id", "spot", "state", "eta_s", "fail_reason", "yaw"})
        self.assertAlmostEqual(result["yaw"], SPOTS[0][1] + ROOM.turn_deg + 1.4, places=1)
        self.assertEqual(await self.times_left(1, 2), [30, 60])
        del self.estimator.expected_s
        self.estimator.may_go_on.set()
        for number in (1, 2):
            self.assertEqual((await app.result_of(self.phone, number))["state"], "done")
        self.assertEqual(self.estimator.asked, [(1, SPOTS[0][1] + 1.4), (2, SPOTS[1][1])])
        for number in (0, 3):
            await self.refused("bad_request", "POST", "/api/v1/calibrate",
                               {"measure_id": 4, "spot": 1, "transmitters": body["transmitters"] * number})

    async def test_another_inspection_forgets_everything(self):
        await self.begin()
        await self.measure()
        hashes = [d["mac_hash"] for d in (await self.phone.ask("GET", "/api/v1/devices"))["devices"]]
        self.estimator.may_go_on.clear()
        self.phone = await app.start(self.fake.connect, self.phone, 2, 1, self.camera)
        again = {"inspection_id": "7c0e2f4a", "phone_time_ms": 1798020000000}
        self.assertEqual(await self.phone.ask("POST", "/api/v1/inspection", again), {"inspection_id": "7c0e2f4a"})
        self.assertEqual((await self.phone.ask("GET", "/api/v1/measure/1"))["state"], "done")
        self.assertEqual((await self.phone.ask("GET", "/api/v1/devices"))["scan"], {"state": "done"})
        await self.phone.ask("POST", "/api/v1/inspection", {**again, "inspection_id": "other"})
        await self.refused("not_found", "GET", "/api/v1/measure/1")
        await self.refused("bad_request", "POST", "/api/v1/spots", ROOM.spot(1, *SPOTS[0]))
        while (answer := await self.phone.ask("GET", "/api/v1/devices"))["scan"]["state"] == "running":
            await asyncio.sleep(0.01)
        self.assertFalse(set(hashes) & {d["mac_hash"] for d in answer["devices"]})
        self.estimator.may_go_on.set()
        await self.phone.ask("PUT", "/api/v1/room", ROOM.lodging())
        await self.phone.ask("POST", "/api/v1/spots", ROOM.spot(1, *SPOTS[0]))
        self.assertEqual((await self.measure())["state"], "done")


if __name__ == "__main__":
    unittest.main()
