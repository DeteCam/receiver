"""Every message of the contract: takes the fields out of the request, asks the receiver, shapes the answer.

The fields are explained in the app repository, docs/앱_수신기_API_필드.md. The numbers of the sections below are the same.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from . import VERSION, contract, fields
from .contract import ACK_WAIT_S, ApiError
from .fields import bad
from .inspection import PhoneSpot
from .interfaces import Room
from .next_spot import FIRST_SPOTS
from .room_frame import RoomError, find_frame

MEASURE = re.compile(r"/api/v1/measure/(\d{1,9})")
SHUTDOWN_WAIT_S = 1.0               # the answer gets out before the computer goes down


@dataclass(frozen=True)
class Answer:
    body: dict
    then: Callable | None = None    # what to do once the phone has the answer
    wait_s: float = ACK_WAIT_S      # ... or after this time, if the phone does not confirm it


class Api:
    def __init__(self, receiver, models, serial):
        self._receiver, self._models, self._serial = receiver, models, serial
        self._handlers = {
            ("GET", "/api/v1/status"): self._status,
            ("PUT", "/api/v1/model"): self._model,
            ("POST", "/api/v1/inspection"): self._inspection,
            ("PUT", "/api/v1/room"): self._room,
            ("GET", "/api/v1/devices"): self._devices,
            ("POST", "/api/v1/stimulus"): self._stimulus,
            ("POST", "/api/v1/spots"): self._spots,
            ("POST", "/api/v1/measure"): self._measure,
            ("POST", "/api/v1/calibrate"): self._calibrate,
            ("GET", "/api/v1/result"): self._result,
            ("GET", "/api/v1/next"): self._next,
            ("POST", "/api/v1/power"): self._power,
        }

    def handle(self, method, path, body):
        """Returns an Answer or raises ApiError."""
        measure = MEASURE.fullmatch(path)
        if method == "GET" and measure:
            return Answer(self._measured(int(measure[1])))
        handler = self._handlers.get((method, path))
        if handler is None:
            raise ApiError("unknown_path", f"{method} {path}: 없는 이름입니다")
        if self._receiver.measuring and method != "GET" and handler not in (self._measure, self._calibrate):
            raise ApiError("busy", "재는 중입니다")        # nothing may change under a recording
        answer = handler(body)
        return answer if isinstance(answer, Answer) else Answer(answer)

    @property
    def _current(self):
        if self._receiver.inspection is None:
            raise bad("먼저 점검을 시작해야 합니다")
        return self._receiver.inspection

    # ------------------------------------------------------------ 1, 2: the receiver itself

    def _status(self, _):
        parts = dict(self._receiver.instruments.status())
        return {"serial": self._serial, "firmware": {"daemon": VERSION, "pico": parts.pop("pico")},
                "uptime_s": self._receiver.uptime_s, **parts, "model": self._models.current()}

    def _model(self, body):
        self._models.put(fields.text(body, "version", 50), fields.text(body, "sha256", 64),
                         fields.text(body, "data", contract.LARGEST_REQUEST))
        return {}

    # ------------------------------------------------------------ 3 to 7: what the phone tells

    def _inspection(self, body):
        identity = fields.text(body, "inspection_id", 64)
        self._receiver.begin(identity, fields.number(body, "phone_time_ms", 0) / 1000)
        return {"inspection_id": identity}

    def _room(self, body):
        inspection = self._current
        space = fields.choice(body, "space", contract.SPACES)
        size = fields.triple(body, "size", 0.5, 100)
        planes = [(fields.choice(plane, "type", contract.PLANES), fields.triple(plane, "point"), _direction(plane))
                  for plane in fields.records(body, "planes")]
        try:
            frame = find_frame(planes, size)
        except RoomError as error:
            raise bad(f"planes: {error}") from None
        desks = [fields.place(desk) for desk in fields.records(body, "desks")]
        mounts = [(fields.place(spot), fields.number(spot, "yaw")) for spot in fields.records(body, "wall_spots")]
        room = Room(space, size,
                    tops=tuple(frame.to_room(fields.triples(top, "points", 3))
                               for top in fields.records(body, "furniture_tops")),
                    mounts=tuple((*map(float, frame.to_room(place)), frame.yaw_to_room(yaw)) for place, yaw in mounts),
                    obstacles=tuple(frame.to_room(fields.triples(face, "points", 4))
                                    for face in fields.records(body, "obstacles")),
                    desks=tuple(tuple(map(float, frame.to_room(desk))) for desk in desks))
        inspection.desks = desks
        self._receiver.set_room(room, frame)
        return {}

    def _devices(self, _):
        inspection, receiver = self._current, self._receiver
        scan = {"state": "done"} if receiver.scanned else {
            "state": "running", "eta_s": max(1, round(receiver.instruments.scan_left_s()))}
        devices = [{"device_id": number, "band": device.band, "channel": device.channel, "oui": device.address[:8],
                    "mac_hash": inspection.devices.hash_of(device.address), "pps": round(device.packets_per_s, 1),
                    "features": [_short(value) for value in device.features],
                    "camera_prob": round(device.camera_prob, 3), "judged": device.judged,
                    "reasons": list(device.reasons), "csi_available": device.csi_available}
                   for number, device in inspection.devices.listing()]
        return {"scan": scan, "devices": devices[:contract.MOST_DEVICES]}

    def _stimulus(self, body):
        self._no_exam()
        kind = fields.choice(body, "kind", contract.STIMULI)
        start, end = fields.number(body, "start_ms", 0), fields.number(body, "end_ms", 0)
        if end < start:
            raise bad("end_ms가 start_ms보다 빠릅니다")
        self._receiver.instruments.stimulus(kind, start / 1000, end / 1000)
        return {}

    def _spots(self, body):
        inspection, error = self._current, fields.record(body, "pose_error")
        if inspection.room is None:
            raise bad("먼저 방 지도를 보내야 합니다")
        number = fields.whole(body, "seq")
        self._receiver.set_spot(PhoneSpot(
            number, fields.place(body), fields.number(body, "yaw", -360, 360), fields.number(body, "pitch", -90, 90),
            fields.number(body, "roll", -90, 90),
            {name: fields.number(error, name, 0) for name in ("xy", "z", "yaw", "tilt")},
            fields.choice(body, "kind", contract.SPOT_KINDS), fields.choice(body, "surface", contract.SURFACES)))
        return {"seq": number}

    # ------------------------------------------------------------ 8, 9: measuring

    def _measure(self, body):
        return self._start(body, lambda: [(self._device(fields.whole(body, "device_id")), None)])

    def _calibrate(self, body):
        def transmitters():
            given = fields.records(body, "transmitters")
            if not 1 <= len(given) <= 2:
                raise bad("transmitters: 송신기 한두 개여야 합니다")
            return [(self._device(fields.whole(item, "device_id")), fields.place(item)) for item in given]
        return self._start(body, transmitters)

    def _start(self, body, targets):
        inspection, number, spot = self._current, fields.whole(body, "measure_id"), fields.whole(body, "spot")
        measure = inspection.measures.get(number)
        if measure is not None:             # the phone has lost our answer: say the same again and measure only once
            return {"measure_id": number, "expected_s": measure.expected_s, "max_s": measure.max_s}
        if self._receiver.busy:
            raise ApiError("busy", "재거나 계산하는 중입니다")
        if spot not in inspection.spots:
            raise ApiError("not_found", f"{spot}번 자리가 없습니다")
        measure = self._receiver.promise(number, spot, targets())
        return Answer({"measure_id": number, "expected_s": measure.expected_s, "max_s": measure.max_s},
                      then=lambda: self._receiver.go(measure))

    def _measured(self, number):
        inspection = self._receiver.inspection
        measure = inspection.measures.get(number) if inspection else None
        if measure is None:
            raise ApiError("not_found", f"{number}번 측정이 없습니다")
        body = {"measure_id": number, "spot": measure.spot}
        if not measure.is_calibration:
            body["device_id"] = measure.targets[0][0]
        body |= {"state": measure.state, "eta_s": self._receiver.eta_s(measure)}
        if measure.running:
            return body
        body["fail_reason"] = measure.fail_reason
        if measure.state == "done" and measure.is_calibration:
            body["yaw"] = _round(measure.yaw, 1)
        elif measure.state == "done":
            body |= {"map_spread_deg": round(measure.spread_deg, 1), "confidence": measure.confidence}
        return body

    # ------------------------------------------------------------ 10, 11: results

    def _result(self, body):
        inspection, device_id, track = self._track(body)
        frame, estimate = inspection.frame, track.estimate
        place = frame.to_phone(estimate.place)
        seen = place - inspection.spots[estimate.best_spot].place
        low, high = frame.box_to_phone(*estimate.zone)
        stop = len(track.spots) >= FIRST_SPOTS if inspection.is_exam else self._receiver.next_places(track)[0]
        return {"device_id": device_id, **_xyz(place), "azimuth": _angle(seen[1], seen[0]),
                "elevation": _angle(seen[2], np.hypot(seen[0], seen[1])), "from_spot": estimate.best_spot,
                "zone": {"min": _rounded(low), "max": _rounded(high)}, "map_spread_m": round(estimate.spread_m, 2),
                "confidence": estimate.confidence,
                "suspect_desks": [_xyz(inspection.desks[i]) for i in estimate.desks[:contract.MOST_DESKS]],
                "method_ver": self._receiver.estimator.version, "advice": "stop" if stop else "next"}

    def _next(self, body):
        self._no_exam()
        inspection, device_id, track = self._track(body)
        stop, places = self._receiver.next_places(track)
        frame = inspection.frame
        return {"device_id": device_id, "estimate": _xyz(frame.to_phone(track.estimate.place)),
                "candidates": [{**_xyz(frame.to_phone(p.place)), "yaw": _round(frame.yaw_to_phone(p.yaw), 1),
                                "kind": p.kind, "distance": round(p.distance, 2)} for p in places],
                "stop": stop, "moved": None if track.moved is None else round(track.moved, 2),
                "spots_measured": len(track.spots)}

    # ------------------------------------------------------------ 12: the end

    def _power(self, body):
        fields.choice(body, "action", ("shutdown",))
        return Answer({"off_after_s": contract.OFF_AFTER_S}, self._receiver.shut_down, SHUTDOWN_WAIT_S)

    # ------------------------------------------------------------ common checks

    def _device(self, device_id):
        if self._current.devices.get(device_id) is None:
            raise ApiError("not_found", f"{device_id}번 기기가 없습니다")
        return device_id

    def _track(self, body):
        device_id = self._device(fields.whole(body, "device_id"))
        track = self._receiver.track(device_id)
        if track is None:
            if self._receiver.busy:
                raise ApiError("busy", "아직 계산하는 중입니다")
            raise ApiError("not_found", f"{device_id}번 기기는 아직 재지 않았습니다")
        return self._current, device_id, track

    def _no_exam(self):
        if self._current.is_exam:
            raise bad("시험실에서는 쓰지 않는 요청입니다")


def _direction(plane):
    normal = fields.triple(plane, "normal", -1.01, 1.01)
    if np.linalg.norm(normal) < 0.5:
        raise bad("normal: 길이가 1인 방향이어야 합니다")
    return normal


def _xyz(place):
    return dict(zip("xyz", _rounded(place)))


def _rounded(values):
    return [_round(value, 2) for value in values]


def _angle(opposite, adjacent):
    return _round(np.degrees(np.arctan2(opposite, adjacent)), 1)


def _round(value, digits):
    return round(float(value), digits) + 0.0        # turns -0.0 into 0.0


def _short(value):
    """Four digits are enough for the classifier and keep the answer small."""
    return float(f"{value:.4g}")
