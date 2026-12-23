"""Turns recordings into places, without holding up the answers to the phone.

Three processes calculate, one for each pose of the head (estimator_worker.py). This module joins their maps and reads
the answer from them (locate.py). The models of the grid do not need the recording, so they are made while it runs.
"""
import asyncio
import logging
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import locate
from .calibration import DESIGN
from .estimator_worker import receive, send
from .interfaces import Estimate, MeasureError
from .locate import Stand
from .recording import POSES_DEG, Recording
from .responses import columns, responses, width_mhz

REFINE_FROM = 4                     # spots: two at the walls and two close ones, the first time that the user may stop
KEEP_BYTES = 450_000_000            # of prepared models in each process: together they stay below 2 GB (ai NFR-1)
YAW_RANGE_DEG, YAW_STEP_DEG = 15.0, 0.5     # how far the phone's direction may be off at a calibration

# What the first recording probably looks like: 2.4 GHz, and the subcarriers of a 20 MHz channel but for its pilots.
LIKELY_FREQ_HZ = 2437e6 + 312_500.0 * np.array([k for k in range(-28, 29) if abs(k) not in (0, 7, 21)])

# Seconds for each point on an x86 core, and how much slower a Raspberry Pi 4 is: a guess, until
# measure_estimator_time.py has run there. The true time of each calculation corrects the last number.
MODEL_S, FIT_S, SLOWNESS = 3.0e-4, 0.3e-4, 5.0

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Heard:
    """One recording of one device."""
    spot: int
    stand: Stand
    df: np.ndarray                  # [column], Hz
    x: np.ndarray                   # [pose, antenna, column]
    trusted: bool                   # a calibration table fits
    fit: np.ndarray                 # [point], the three poses together
    spread_deg: float
    fine: dict = field(default_factory=dict)    # {best point of the grid: fit of the points around it}


class RoomEstimator:
    """The Estimator of interfaces.py."""
    version = "grid-1"

    def __init__(self, tables, calibrations, refine_from=REFINE_FROM, keep_bytes=KEEP_BYTES, **options):
        """tables: locate.load_tables(). calibrations: calibration.Calibrations. options: of the simulation's Est."""
        self._tables, self._calibrations = tables, calibrations
        self._refine_from, self._keep_bytes, self._options = refine_from, keep_bytes, options
        self._workers, self._band = [], None
        self._likely = "2.4", columns(LIKELY_FREQ_HZ)[1], DESIGN.axis_to_ring_m         # of the next recording
        self._slowness = SLOWNESS
        self._room, self._points, self._owner = None, None, None
        self._heard = {}                                    # device: {number of the spot: _Heard}

    def begin(self, room):
        self.close()                                        # drops what the processes are still calculating
        self._room, self._heard = room, {}
        self._points, self._owner = locate.candidates(room.size, room.desks if room.space == "exam" else ())

    def close(self):
        for worker in self._workers:
            worker.close()
        self._workers = []

    def prepare(self, spot):
        """Counts on a recording like the latest one. add() makes the models again if it turns out different."""
        band, df, axis_to_ring_m = self._likely
        if self._room is not None and band in self._tables:
            for worker in self._running(band):
                worker.tell("prepare", Stand(spot.place, spot.yaw, spot.roll, axis_to_ring_m), df)

    def expected_s(self, job):
        """Without making the models of the grid: that is done while the recording runs."""
        others = [one for spot, one in self._heard.get(job.targets[0].device_id, {}).items() if spot != job.spot.number]
        searched = 1 + sum(not one.fine for one in others) if self._refines(len(others) + 1) else 0
        return self._work_s(searched) * self._slowness

    def _work_s(self, searched):
        """On the x86 core. searched: how many recordings the last search still has to look at."""
        return len(self._points) * FIT_S + searched * locate.FINE_POINTS * (MODEL_S + FIT_S)

    def _refines(self, spots):
        """The last search needs new models for every spot, and an exam room only needs the desk."""
        return self._room.space != "exam" and spots >= self._refine_from

    async def add(self, job, recording):
        began = time.monotonic()
        room, points, grid = self._room, self._points, self._owner < 0
        device = job.targets[0].device_id
        band = job.targets[0].device.band
        stand, trusted, [(x, df)] = await asyncio.to_thread(self._read, job, recording)
        self._likely = band, df, stand.axis_to_ring_m

        fit = np.sum(await self._ask(band, "map", [(stand, df, x_pose) for x_pose in x]), axis=0)
        width = locate.spread_deg(fit[grid], points[grid], stand.place)
        new = _Heard(job.spot.number, stand, df, x, trusted, fit, width)
        heard = {**self._heard.get(device, {}), new.spot: new}
        joint = np.sum([one.fit for one in heard.values()], axis=0)
        coarse = points[grid][np.argmax(joint[grid])]
        place, searched = coarse, 0
        if self._refines(len(heard)):
            place, searched = await self._refined(band, coarse, list(heard.values()))
        self._heard[device] = heard

        took = time.monotonic() - began
        self._slowness = (self._slowness + took / self._work_s(searched)) / 2
        log.info("spot %d of device %d calculated in %.1f s", new.spot, device, took)
        spread = locate.spread_m(joint[grid], points[grid])
        sure = spread <= locate.VAGUE_M and all(one.trusted for one in heard.values())
        spot_sure = width <= locate.VAGUE_DEG and trusted
        return Estimate(
            place=tuple(float(v) for v in place), coarse=tuple(float(v) for v in coarse),
            zone=locate.zone(joint[grid], points[grid], room.size, place),
            spread_m=spread, confidence="high" if sure else "low",
            best_spot=min(heard.values(), key=lambda one: one.spread_deg).spot,
            spot_spread_deg=width, spot_confidence="high" if spot_sure else "low",
            desks=locate.desk_order(joint, self._owner) if room.space == "exam" and room.desks else ())

    async def _refined(self, band, place, heard):
        """(the best point near the best one of the grid, how many recordings had to be looked at). The others have been
        looked at when the same point of the grid was the best one before."""
        points, key = locate.fine_points(place, self._room.size), tuple(place)
        new = [one for one in heard if key not in one.fine]
        if new:
            asked = [(points, [(one.stand, one.df, one.x[at]) for one in new]) for at in range(len(POSES_DEG))]
            for one, fit in zip(new, np.sum(await self._ask(band, "fit", asked), axis=0)):
                one.fine[key] = fit
        return points[np.argmax(np.sum([one.fine[key] for one in heard], axis=0))], len(new)

    async def direction(self, job, recording):
        band, middle = job.targets[0].device.band, job.spot.yaw
        stand, _, measured = await asyncio.to_thread(self._read, job, recording, True)
        yaws = middle + np.arange(-YAW_RANGE_DEG, YAW_RANGE_DEG + 1e-9, YAW_STEP_DEG)
        fit = np.zeros(len(yaws))
        for target, (x, df) in zip(job.targets, measured):
            asked = [(target.place, stand, df, x_pose, yaws) for x_pose in x]
            fit += np.sum(await self._ask(band, "yaw_fit", asked), axis=0)
        best = int(np.argmax(fit))
        if best in (0, len(yaws) - 1):
            raise MeasureError("compute", f"no direction within {YAW_RANGE_DEG:.0f} degrees of the phone's fits")
        before, at, after = fit[best - 1:best + 2]
        yaw = yaws[best] + YAW_STEP_DEG * (after - before) / (2 * (2 * at - before - after) or 1)   # top of a parabola
        return float((yaw + 180) % 360 - 180)

    def _read(self, job, recording, calibrating=False):
        """(where the head was, whether a calibration table fits, the responses to each target)."""
        content, spot, device = Recording.load(recording), job.spot, job.targets[0].device
        width = width_mhz(content.freq_hz)
        table, trusted = self._calibrations.choose(device.band, device.channel, width, spot.surface)
        if calibrating and table is DESIGN:                 # it would replace the phone's direction by a worse one
            raise MeasureError("compute", "a direction needs a calibration table")
        measured = [responses(content, table, source) for source in range(len(job.targets))]
        return Stand(spot.place, spot.yaw, spot.roll, table.axis_to_ring_m), trusted, measured

    async def _ask(self, band, what, arguments):
        """The answers of the three processes. arguments: one tuple for each."""
        if band not in self._tables:
            raise MeasureError("compute", f"no antenna table for {band} GHz")
        try:
            workers = self._running(band)
            return await asyncio.gather(*(worker.ask(what, *each) for worker, each in zip(workers, arguments)))
        except Exception as error:                          # also when a process has died, perhaps for lack of memory
            raise MeasureError("compute", repr(error)) from error

    def _running(self, band):
        """The three processes, started again when one has died or the band is another one."""
        if band != self._band or not self._workers or not all(worker.alive() for worker in self._workers):
            self.close()
            self._band = band
            self._workers = [_Worker() for _ in POSES_DEG]
            for at, worker in enumerate(self._workers):
                worker.tell("room", self._tables[band][at], POSES_DEG[at], self._points, self._room.size,
                            self._keep_bytes, self._options)
        return self._workers


class _Worker:
    """One process. A thread of its own talks to it, because writing and reading both can take long."""

    def __init__(self):
        self._process = subprocess.Popen(
            [sys.executable, "-m", "detecam.estimator_worker"], cwd=Path(__file__).parents[1],
            env={**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._thread = ThreadPoolExecutor(1, "estimator")

    def alive(self):
        return self._process.poll() is None

    def tell(self, what, *arguments):
        self._thread.submit(send, self._process.stdin, (what, arguments))

    def ask(self, what, *arguments):
        return asyncio.wrap_future(self._thread.submit(self._exchange, what, arguments))

    def _exchange(self, what, arguments):
        send(self._process.stdin, (what, arguments))
        answer = receive(self._process.stdout)
        if answer is None:
            raise ChildProcessError("the estimator's process has ended")
        if isinstance(answer, Exception):
            raise answer
        return answer

    def close(self):
        self._process.kill()                                # whatever still waits in the thread fails at once
        self._thread.submit(self._end)
        self._thread.shutdown(wait=False)

    def _end(self):
        self._process.wait()
        self._process.stdout.close()
        self._process.stdin.close()
