"""Plays the instruments and the estimator, so that the app can be built and tried without the receiver.

A scenario file (scenarios/*.json) says which devices are around, where the cameras are, how long things take, and what
goes wrong. Places in it are parts of the room (0 to 1 along the room's axes), so it fits every room that the app sends.
"""
import asyncio
import json
import logging
import random
import time

import numpy as np

from . import fields
from .api import Answer
from .contract import LARGEST_ANSWER
from .interfaces import Device, Estimate, MeasureError
from .session import Session

VAGUE_DEG = 13.87                   # ai SPEC-002: a map wider than this is hard to trust (one spot, all spots)
VAGUE_M = 0.417

log = logging.getLogger(__name__)


class Scenario:
    def __init__(self, path, speed=1.0):
        """speed: 10 makes everything ten times faster."""
        with open(path, encoding="utf-8") as file:
            content = json.load(file)
        self.speed = speed
        self.scan_s = content["scan_s"]
        self.measure_s = content["measure_s"]
        self.compute_s = content["compute_s"]               # after the first spot, the second, ...
        self.errors = content["errors"]                     # of the estimate after the first spot, the second, ... (m)
        self.spreads = content["spreads"]                   # of the joint map, likewise (m)
        self.turned_by = content.get("turned_by", 1.4)      # what a calibration finds: the spot's yaw is off by this
        self.vague_spots = content.get("vague_spots", [])
        self.fail = {int(number): reason for number, reason in content.get("fail", {}).items()}
        self.lost_answers = content.get("lost_answers", [])         # to the start of these measurements
        self.devices = [_device(entry) for entry in content["devices"]]
        self.appears = {entry["address"]: entry.get("after_s", 0) for entry in content["devices"]}
        self.places = {entry["address"]: entry.get("at", [0.5, 0.5, 0.5]) for entry in content["devices"]}

    async def wait(self, seconds):
        await asyncio.sleep(seconds / self.speed)


def _device(entry):
    dice = random.Random(entry["address"])
    return Device(entry["address"], entry["band"], entry["channel"], entry["packets_per_s"],
                  tuple(entry.get("features") or (dice.random() for _ in range(25))),
                  entry["camera_prob"], entry["judged"], tuple(entry.get("reasons", ())),
                  entry.get("csi_available", True))


class FakeInstruments:
    def __init__(self, scenario, off):
        """off: called when the phone shuts the receiver down."""
        self._scenario, self._off = scenario, off
        self._scan_ends = 0.0

    def status(self):
        return {"pico": "0.1.0", "throttled": "0x0", "ax210": "ok", "switch": "ok", "nod": "ok", "nod_angle": 0.1,
                "calibration": [{"band": "2.4", "channels": [1, 6, 11], "surface": surface, "version": "0",
                                 "sha256": "0" * 64} for surface in ("dielectric", "metal")]}

    def set_clock(self, unix_s):
        log.info("the phone's clock is %+.1f s off ours (not set: this is the fake receiver)", unix_s - time.time())

    async def scan(self, found):
        begun = time.monotonic()
        self._scan_ends = begun + self._scenario.scan_s / self._scenario.speed
        for device in sorted(self._scenario.devices, key=lambda d: self._scenario.appears[d.address]):
            appears = begun + self._scenario.appears[device.address] / self._scenario.speed
            await asyncio.sleep(appears - time.monotonic())
            found(device)
        await asyncio.sleep(self._scan_ends - time.monotonic())

    def scan_left_s(self):
        return max(0.0, self._scan_ends - time.monotonic())

    def stimulus(self, kind, start_s, end_s):
        log.info("stimulus %s for %.1f s", kind, end_s - start_s)

    def expected_s(self, devices):
        return self._scenario.measure_s / self._scenario.speed

    async def record(self, job):
        await self._scenario.wait(self._scenario.measure_s)
        reason = self._scenario.fail.get(job.measure_id)
        if reason not in (None, "compute"):
            raise MeasureError(reason, "as the scenario wants")
        return "no file: this is the fake receiver"

    async def shutdown(self):
        self._off()


class FakeEstimator:
    version = "0.1.0-fake"

    def __init__(self, scenario):
        self._scenario = scenario
        self._room, self._heard = None, {}          # device_id -> [(spot number, spread in degrees)]

    def begin(self, room):
        self._room, self._heard = room, {}

    def prepare(self, spot):
        pass

    def expected_s(self, job):
        return _nth(self._scenario.compute_s, len(self._heard.get(job.targets[0].device_id, ()))) / self._scenario.speed

    async def add(self, job, recording):
        await asyncio.sleep(self.expected_s(job))
        if self._scenario.fail.get(job.measure_id) == "compute":
            raise MeasureError("compute", "as the scenario wants")
        heard = self._heard.setdefault(job.targets[0].device_id, [])
        spread_deg = 21.0 if job.spot.number in self._scenario.vague_spots else 5.0 + job.spot.number % 4
        heard.append((job.spot.number, spread_deg))
        size = np.array(self._room.size)
        true = self._true_place(job.targets[0].device.address)
        place = np.clip(true + _nth(self._scenario.errors, len(heard) - 1), 0.05, size - 0.05)
        spread = _nth(self._scenario.spreads, len(heard) - 1)
        zone = tuple(map(tuple, np.clip([place - 1.5 * spread, place + 1.5 * spread], 0, size)))
        desks = tuple(sorted(range(len(self._room.desks)), key=lambda i: np.linalg.norm(self._room.desks[i] - place)))
        return Estimate(tuple(place), tuple(place), zone, spread, _trust(spread, VAGUE_M),
                        min(heard, key=lambda pair: pair[1])[0], spread_deg, _trust(spread_deg, VAGUE_DEG), desks)

    async def direction(self, job, recording):
        await asyncio.sleep(self.expected_s(job))
        return job.spot.yaw + self._scenario.turned_by

    def close(self):
        pass

    def _true_place(self, address):
        place = np.array(self._scenario.places[address]) * self._room.size
        if not self._room.desks:
            return place
        return min(np.array(self._room.desks), key=lambda desk: np.linalg.norm(desk - place))       # hidden at a desk


class FakeSession(Session):
    """Does two things more than the real one: loses the answers that the scenario names, and echoes.

    The echo shows how fast a phone's connection is (docs U31):
        POST /test/v1/echo {"data": "...", "answer_bytes": 10000}
        {"received": 3, "longest_fragment": 512, "data": "xxx..."}
    """

    def __init__(self, scenario, *args):
        self._scenario = scenario
        self._lost = None           # the answer that will not arrive
        super().__init__(*args)

    def _handle(self, method, path, body):
        if path == "/test/v1/echo":
            wanted = fields.whole(body, "answer_bytes", 0, LARGEST_ANSWER - 200)
            return Answer({"received": len(body.get("data", "")), "longest_fragment": self._longest,
                           "data": "x" * wanted})
        answer = super()._handle(method, path, body)
        if answer.then and answer.body.get("measure_id") in self._scenario.lost_answers:
            self._lost = answer.body
        return answer

    def _answer(self, number, body, flags=0):
        if body is self._lost:
            log.info("the answer to measurement %d gets lost", body["measure_id"])
            self._hang_up(False)
        else:
            super()._answer(number, body, flags)


def _nth(values, index):
    """The last value stands for all that follow."""
    return values[min(index, len(values) - 1)]


def _trust(spread, limit):
    return "high" if spread <= limit else "low"
