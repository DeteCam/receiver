"""Leads an inspection: scans for devices, records at a spot, calculates. api.py translates between this and the phone.

A measurement: `promise` notes it and says how long it will take. Once the phone has that answer, `go` lets it begin: the
Bluetooth goes off, the instruments record, the Bluetooth comes back, and the estimator calculates while the phone waits.
"""
import asyncio
import logging
import math
import time

from . import next_spot
from .contract import SHORTEST_LIMIT_S
from .inspection import Inspection, Measure, Track
from .interfaces import Job, MeasureError, Spot, Target, distance

GRACE_S = 5.0                       # recordings end by themselves after max_s; this is for one that does not
SCAN_PAUSE_S = 1.0                  # between two rounds through the channels

log = logging.getLogger(__name__)


class Receiver:
    def __init__(self, instruments, estimator, radio):
        """radio: the Bluetooth server, with `await off()` and `await on()`."""
        self.instruments, self.estimator, self.radio = instruments, estimator, radio
        self.inspection = None
        self.scanned = False                # every channel has been heard once in this inspection
        self.on_new_camera = lambda device_id: None
        self._scan = self._recording = self._calculation = None         # tasks
        self._started = time.monotonic()

    @property
    def uptime_s(self):
        """Since the start of this program, because a restart of the program loses the inspection too."""
        return int(time.monotonic() - self._started)

    @property
    def busy(self):
        return self.inspection is not None and any(m.running for m in self.inspection.measures.values())

    def begin(self, identity, phone_time_s):
        """A new inspection forgets the old one. The same one again only sets the clock."""
        if self.inspection is None or self.inspection.identity != identity:
            self._cancel(self._recording)
            self._cancel(self._calculation)
            self.inspection = Inspection(identity)
            self.scanned = False
        self._cancel(self._scan)            # its times are on the clock that is set now
        self.instruments.set_clock(phone_time_s)
        self._start_scan()

    # ------------------------------------------------------------ room and spots

    def set_room(self, room, frame):
        self.inspection.room, self.inspection.frame = room, frame
        self._start_over()

    def set_spot(self, spot):
        known = self.inspection.spots.get(spot.number)
        self.inspection.spots[spot.number] = spot
        if known not in (None, spot) and any(m.spot == spot.number for m in self._recorded()):
            self._start_over()

    def spot_in_room(self, number):
        spot, frame = self.inspection.spots[number], self.inspection.frame
        return Spot(number, tuple(map(float, frame.to_room(spot.place))), frame.yaw_to_room(spot.yaw), spot.pitch, spot.roll,
                    spot.error, spot.kind, spot.surface)

    # ------------------------------------------------------------ measuring

    def promise(self, number, spot, targets):
        """targets: (device_id, place in the phone's coordinates, or None if it is wanted)."""
        devices = [self.inspection.devices.get(device_id) for device_id, _ in targets]
        expected = math.ceil(self.instruments.expected_s(devices))
        measure = Measure(number, spot, tuple(targets), expected, max(2 * expected, SHORTEST_LIMIT_S))
        self.inspection.measures[number] = measure
        return measure

    def go(self, measure):
        if self.inspection.measures.get(measure.number) is measure:     # no other inspection has begun meanwhile
            self._recording = asyncio.get_running_loop().create_task(self._record(measure))

    async def _record(self, measure):
        job = self._job(measure)
        self.estimator.prepare(job.spot)
        self._cancel(self._scan)
        await _ended(self._scan)
        await self.radio.off()
        try:
            measure.recording = await asyncio.wait_for(self.instruments.record(job), job.max_s + GRACE_S)
            measure.state = "computing"
        except MeasureError as error:
            _fail(measure, error)
        except TimeoutError:
            _fail(measure, MeasureError("head_stuck", "the recording did not end"))
        finally:
            await self.radio.on()
        self._calculate()

    def _job(self, measure):
        frame, devices = self.inspection.frame, self.inspection.devices
        targets = tuple(Target(device_id, devices.get(device_id), None if place is None else tuple(frame.to_room(place)))
                        for device_id, place in measure.targets)
        return Job(self.inspection.identity, measure.number, self.spot_in_room(measure.spot), targets, measure.max_s)

    # ------------------------------------------------------------ calculating

    def _recorded(self):
        return [m for m in self.inspection.measures.values() if m.recording is not None and not m.is_calibration]

    def _start_over(self):
        """The map or a spot has changed: calculate everything again from the recordings."""
        self._cancel(self._calculation)
        self.inspection.tracks.clear()
        self.estimator.begin(self.inspection.room)
        for measure in self._recorded():
            measure.state, measure.fail_reason = "computing", None
        self._calculate()

    def _calculate(self):
        """Works through the recordings that wait for their calculation."""
        ready_at = time.monotonic()
        for measure in self._waiting():
            ready_at += self.estimator.expected_s(self._job(measure))
            measure.ready_at = ready_at
        self._calculation = asyncio.get_running_loop().create_task(self._work_off(self._calculation))

    def _waiting(self):
        return [m for m in self.inspection.measures.values() if m.state == "computing"]

    async def _work_off(self, before):
        await _ended(before)
        while waiting := self._waiting():
            measure = waiting[0]
            try:
                if measure.is_calibration:
                    await self._calibrate(measure)
                else:
                    await self._locate(measure)
                measure.state = "done"
            except MeasureError as error:
                _fail(measure, error)
            except Exception as error:
                log.exception("a calculation failed")
                _fail(measure, MeasureError("compute", str(error)))
        self._start_scan()

    async def _locate(self, measure):
        estimate = await self.estimator.add(self._job(measure), measure.recording)
        track = self.inspection.tracks.setdefault(measure.targets[0][0], Track())
        track.moved = distance(track.estimate.place, estimate.place) if track.estimate else None
        track.estimate = estimate
        if measure.spot not in track.spots:
            track.spots.append(measure.spot)
        measure.spread_deg, measure.confidence = estimate.spot_spread_deg, estimate.spot_confidence

    async def _calibrate(self, measure):
        yaw = await self.estimator.direction(self._job(measure), measure.recording)
        measure.yaw = self.inspection.frame.yaw_to_phone(yaw)
        spot = self.inspection.spots[measure.spot]
        measure.state = "done"
        self.set_spot(spot.turned(measure.yaw))

    # ------------------------------------------------------------ results

    def eta_s(self, measure):
        """Seconds until the result, at least 1 while there is something to wait for."""
        if not measure.running:
            return 0
        if measure.state == "measuring":
            return measure.expected_s
        return max(1, math.ceil(measure.ready_at - time.monotonic()))

    def track(self, device_id):
        return self.inspection.tracks.get(device_id)

    def next_places(self, track):
        """(the measurement is finished, the best places for the next spot in the room's axes)."""
        done = next_spot.finished(len(track.spots), track.moved)
        if done:
            return True, []
        used = [self.spot_in_room(number).place for number in track.spots]
        places = next_spot.candidates(self.inspection.room, track.estimate.place, used)
        return not places, places

    # ------------------------------------------------------------ scanning and the end

    def _start_scan(self):
        before = self._scan
        if before is None or before.done() or before.cancelling():
            self._scan = asyncio.get_running_loop().create_task(self._listen(self.inspection, before))

    async def _listen(self, inspection, before):
        await _ended(before)
        while True:
            await self.instruments.scan(lambda device: self._found(inspection, device))
            self.scanned = True
            await asyncio.sleep(SCAN_PAUSE_S)

    def _found(self, inspection, device):
        number, new_camera = inspection.devices.add(device)
        if new_camera and inspection is self.inspection:
            self.on_new_camera(number)

    def shut_down(self):
        self._cancel(self._scan)
        self._last = asyncio.get_running_loop().create_task(self.instruments.shutdown())

    @staticmethod
    def _cancel(task):
        if task is not None:
            task.cancel()


async def _ended(task):
    if task is not None:
        await asyncio.wait([task])


def _fail(measure, error):
    log.warning("measurement %d: %s", measure.number, error)
    measure.state, measure.fail_reason = "failed", error.reason
