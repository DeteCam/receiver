"""The estimator against the simulation, with the same signals: python3 -m unittest test_estimator (in this folder)."""
import asyncio
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

import phone  # noqa: F401  (finds the package detecam)
from detecam import locate
from detecam.calibration import Calibrations
from detecam.estimator import RoomEstimator
from detecam.interfaces import Device, Job, MeasureError, Room, Spot, Target, distance

import sample_signals as sample
from sample_signals import engine
from test_responses import table

DEVICE = Device("aa:bb:cc:dd:ee:ff", "2.4", 6, 100.0)
ROOM = Room("lodging", sample.SIZE)


def job(number, spots=sample.SPOTS, yaw_off=0.0, place=None):
    where, yaw = spots[number]
    spot = Spot(number, where, yaw + yaw_off, 0.0, 0.0, {}, "furniture", "dielectric")
    return Job("i", number, spot, (Target(1, DEVICE, place),), 60.0)


class EstimatorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        # Weak ring antennas: the stronger row is always the reference, and the anchor always settles the sign. When the
        # reference hears almost nothing, these two rules fail, and the simulation's signals would not come back.
        cls.folder, cls.calibration = Path(folder.name), table(gain=0.05)
        (cls.folder / "calibration").mkdir()
        cls.calibration.save(cls.folder / "calibration" / "2.4_6_dielectric.npz")
        cls.tables = sample.antenna_tables()
        cls.recordings, cls.signals, cls.scene = cls.record(sample.SPOTS, sample.CAMERA)

    @classmethod
    def record(cls, spots, camera):
        """One recording for each spot, the signals in the simulation's form, and the simulation's scene."""
        scene = sample.scene(camera, spots)
        signals = engine.synth_looks(scene, cls.tables, sample.LOOKS, sample.conditions(), "v2", {})
        paths = []
        for spot in range(len(spots)):
            paths.append(cls.folder / f"{len(list(cls.folder.iterdir()))}.npz")
            sample.recording([pose[0, spot] for pose in signals[0]], signals[2], cls.calibration).save(paths[-1])
        return paths, signals, scene

    def estimator(self, **options):
        estimator = RoomEstimator(locate.load_tables(), Calibrations(self.folder / "calibration"), **options)
        self.addCleanup(estimator.close)
        return estimator

    def test_says_what_the_simulation_says(self):
        maps = engine.eval_maps(self.scene, self.tables, sample.LOOKS, sample.conditions(), sample.OPTIONS,
                                X_pre=self.signals)
        own = np.asarray(maps["spot_ll"])[0]                                # [spot, point]
        coarse = [maps["grid"][np.argmax(np.sum(own[:count + 1], axis=0))] for count in range(3)]
        fine = engine.refine(self.scene, self.tables, sample.LOOKS, sample.conditions(), sample.OPTIONS, maps,
                             [0, 1, 2], coarse[2][None], half=0.25, step=0.05)[0]

        async def measure():
            estimator = self.estimator(refine_from=3)
            estimator.begin(ROOM)
            estimates = []
            for number, recording in enumerate(self.recordings):
                estimator.prepare(job(number).spot)
                self.assertGreater(estimator.expected_s(job(number)), 0)
                estimates.append(await estimator.add(job(number), recording))
            return estimates, estimator._heard[1]

        estimates, heard = asyncio.run(measure())
        for number in range(3):
            np.testing.assert_allclose(heard[number].fit, own[number], atol=0.02)
        for estimate, place, best in zip(estimates, (*coarse[:2], fine), coarse):
            np.testing.assert_allclose(estimate.place, place, atol=1e-6)
            np.testing.assert_allclose(estimate.coarse, best, atol=1e-6)
        last = estimates[-1]
        self.assertLess(distance(last.place, sample.CAMERA), 0.35)
        self.assertEqual(last.best_spot, min(heard.values(), key=lambda one: one.spread_deg).spot)
        self.assertEqual(last.confidence, "high" if last.spread_m <= 0.417 else "low")
        self.assertTrue(all(low <= at <= high for low, at, high in zip(last.zone[0], last.place, last.zone[1])))

    def test_forgets_and_recovers(self):
        async def measure():
            estimator = self.estimator()
            estimator.begin(ROOM)
            before = await estimator.add(job(0), self.recordings[0])
            late = asyncio.create_task(estimator.add(job(1), self.recordings[1]))
            await asyncio.sleep(0.3)
            late.cancel()
            estimator.begin(ROOM)
            again = await estimator.add(job(0), self.recordings[0])
            self.assertEqual(before, again)
            late = asyncio.create_task(estimator.add(job(1), self.recordings[1]))
            await asyncio.sleep(0.3)
            os.kill(estimator._workers[1]._process.pid, 9)
            with self.assertRaises(MeasureError) as caught:
                await late
            self.assertEqual(caught.exception.reason, "compute")
            return again, await estimator.add(job(1), self.recordings[1])

        one, two = asyncio.run(measure())
        self.assertNotEqual(one.place, two.place)

    def test_finds_the_receivers_direction(self):
        """One transmitter 0.8 m away. The reflections of this small room alone turn the answer by up to 3 degrees."""
        for (place, yaw), off in ((sample.SPOTS[0], 8.0), (sample.SPOTS[2], -9.0)):
            sent_from = np.add(place, (0.8 * np.cos(np.radians(yaw + 10)), 0.8 * np.sin(np.radians(yaw + 10)), -0.1))
            recordings, _, _ = self.record(((place, yaw),), tuple(sent_from))

            async def measure():
                estimator = self.estimator()
                estimator.begin(ROOM)
                found = await estimator.direction(job(0, ((place, yaw),), off, sent_from), recordings[0])
                with self.assertRaises(MeasureError):
                    await estimator.direction(job(0, ((place, yaw),), 40.0, sent_from), recordings[0])
                return found

            self.assertLess(abs(asyncio.run(measure()) - yaw), 3.5)

    def test_names_the_desk_and_does_not_trust_a_foreign_table(self):
        desks = tuple((x, y, 0.72) for y in (1.2, 2.2, 3.1) for x in (0.6, 1.7))
        spots = (((0.5, 0.15, 1.6), 90.0), ((1.8, 0.15, 1.6), 90.0))
        recordings, _, _ = self.record(spots, (1.68, 2.15, 0.97))

        async def measure():
            estimator = self.estimator()
            estimator.begin(Room("exam", sample.SIZE, desks=desks))
            await estimator.add(job(0, spots), recordings[0])
            other = Device(DEVICE.address, "2.4", 11, 100.0)
            last = job(1, spots)
            return await estimator.add(Job("i", 1, last.spot, (Target(1, other),), 60.0), recordings[1])

        estimate = asyncio.run(measure())
        self.assertEqual(sorted(estimate.desks), list(range(6)))
        self.assertIn(3, estimate.desks[:2])
        self.assertEqual((estimate.confidence, estimate.spot_confidence), ("low", "low"))


if __name__ == "__main__":
    unittest.main()
