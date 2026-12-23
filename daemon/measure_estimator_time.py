#!/usr/bin/env python3
"""Measures how long the receiver's computer calculates for one spot, and in how much memory (plan 4.4).

    cd daemon && python3 measure_estimator_time.py              # on the Raspberry Pi 4: some minutes

It makes its own signals: random numbers of the right shape, because the time does not depend on them.
For three sizes of a room it calculates one recording in three ways:
  nothing ahead    one process makes the models and the maps of the three poses after the recording
  models ahead     one process, the models are there when the recording ends (plan 4.4, step 1)
  as the receiver  one process for each pose as well (steps 1 and 2): detecam/estimator.py as it is
The goal is 5 seconds from the last packet to the answer and 2 GB of memory (ai SPEC-002 NFR-1).
"""
import argparse
import asyncio
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):    # before numpy: one core for each process, like estimator.py
    os.environ[name] = "1"

import numpy as np  # noqa: E402

from detecam import locate  # noqa: E402
from detecam.calibration import AXIS_TO_RING_M, Calibrations  # noqa: E402
from detecam.estimator import KEEP_BYTES, LIKELY_FREQ_HZ, REFINE_FROM, RoomEstimator  # noqa: E402
from detecam.interfaces import Device, Job, Room, Spot, Target  # noqa: E402
from detecam.locate import PoseModel, Stand  # noqa: E402
from detecam.recording import POSES_DEG, Recording  # noqa: E402
from detecam.responses import columns  # noqa: E402

import card_model  # noqa: E402  (detecam/neighbours.py has found its folder)

ROOMS = {"small room": (2.3, 3.6, 2.3), "lodging": (4.4, 5.2, 2.5), "largest room": (11.0, 8.0, 2.8)}
GOAL_S, GOAL_BYTES = 5.0, 2e9
PACKETS = 40                        # for each antenna and pose


def random_recording(dice):
    pose, state, _ = (axis.ravel() for axis in np.indices((len(POSES_DEG), 17, PACKETS)))
    shape = (len(pose), 1, len(LIKELY_FREQ_HZ))
    a = dice.normal(size=shape) + 1j * dice.normal(size=shape) + 3
    switched = (0.3 + 0.1 * (state[:, None, None] > 0)) * a
    csi, gain, rssi = card_model.write(np.stack([a, switched], axis=1), unit_dbm=-55.0)
    n = np.arange(len(pose))
    return Recording(csi=csi.astype(np.complex64), freq_hz=LIKELY_FREQ_HZ, rssi=rssi, gain=gain, t_host=n / 26.0,
                     t_card=(n * 1e6 / 26).astype(np.int64), source=0 * n,
                     pose=pose, state=state, angle=np.zeros((3, 17, 3)), switch_log=np.zeros((0, 3)),
                     short=np.zeros((0, 2)), meta={})


def job(number, size):
    spot = Spot(number, (0.5, 0.5 + 0.3 * number, 1.0), 30.0, 0.0, 0.5, {}, "furniture", "dielectric")
    return Job("time", number, spot, (Target(1, Device("", "2.4", 6, 100.0)),), 60.0)


def in_one_process(size):
    """{"models": seconds, "maps": seconds, "bytes": of this process at most}. Runs in a process of its own."""
    dice = np.random.default_rng(0)
    spot, df = job(1, size).spot, columns(LIKELY_FREQ_HZ)[1]
    stand = Stand(spot.place, spot.yaw, spot.roll, AXIS_TO_RING_M)
    poses = [PoseModel(table, pose, locate.candidates(size)[0], size, KEEP_BYTES)
             for table, pose in zip(locate.load_tables()["2.4"], POSES_DEG)]
    began = time.monotonic()
    for pose in poses:
        pose.prepare(stand, df)
        while pose.prepare_next():
            pass
    ready = time.monotonic()
    for pose in poses:
        x = (dice.normal(size=(17, len(df))) + 1j * dice.normal(size=(17, len(df)))).astype(np.complex64)
        pose.map(stand, df, x)
    return {"models": ready - began, "maps": time.monotonic() - ready, "bytes": _peak_bytes(os.getpid())}


async def as_the_receiver(size, tables, recording, folder, spots):
    """{"models": seconds until everything is prepared, "add": seconds of each spot, "bytes": of all processes}."""
    estimator = RoomEstimator(tables, Calibrations(folder))
    try:
        estimator.begin(Room("lodging", size))
        times = []
        for number in range(1, spots + 1):
            began = time.monotonic()
            estimator.prepare(job(number, size).spot)
            while any([await worker.ask("left") for worker in estimator._workers]):
                await asyncio.sleep(0.05)
            ready = time.monotonic()
            await estimator.add(job(number, size), recording)
            times.append(time.monotonic() - ready)
            if number == 1:
                models = ready - began
        peak = sum(_peak_bytes(pid) for pid in (os.getpid(), *(worker._process.pid for worker in estimator._workers)))
        return {"models": models, "add": times, "bytes": peak}
    finally:
        estimator.close()


def _peak_bytes(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1]) * 1024
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--one-process", help=argparse.SUPPRESS)
    asked = parser.parse_args().one_process
    if asked:
        print(json.dumps(in_one_process(ROOMS[asked])))
        return
    model = Path("/proc/device-tree/model")
    name = model.read_text().strip("\0") if model.exists() else platform.processor() or platform.machine()
    print(f"computer: {name}, {os.cpu_count()} cores, Python {platform.python_version()}, numpy {np.__version__}")
    print(f"goal: {GOAL_S:.0f} s from the last packet to the answer, {GOAL_BYTES / 1e9:.0f} GB\n")
    print(f"{'room':<13}{'points':>7} | {'nothing ahead':>14} | {'models ahead':>13} {'(making them':>13} {'GB)':>5} | "
          f"{'as the receiver':>15} {'(making them':>13} {'GB)':>5} | goal")
    dice = np.random.default_rng(1)
    with tempfile.TemporaryDirectory() as folder:
        recording = Path(folder, "recording.npz")
        random_recording(dice).save(recording)
        (Path(folder) / "calibration").mkdir()
        tables = locate.load_tables()
        for name, size in ROOMS.items():
            one = json.loads(subprocess.run([sys.executable, __file__, "--one-process", name], check=True,
                                            capture_output=True, text=True).stdout)
            spots = REFINE_FROM if name == "small room" else 1
            all_ = asyncio.run(as_the_receiver(size, tables, recording, Path(folder, "calibration"), spots))
            first = all_["add"][0]
            fits = first <= GOAL_S and all_["bytes"] <= GOAL_BYTES
            points = len(locate.candidates(size)[0])
            print(f"{name:<13}{points:>7} | {one['models'] + one['maps']:>12.2f} s | {one['maps']:>11.2f} s "
                  f"{one['models']:>11.2f} s {one['bytes'] / 1e9:>5.2f} | {first:>13.2f} s {all_['models']:>11.2f} s "
                  f"{all_['bytes'] / 1e9:>5.2f} | {'met' if fits else 'missed'}", flush=True)
            if spots > 1:
                last = all_["add"][-1] - first
    print(f"\nThe last search cannot be made ahead. In every room it adds {last:.2f} s at spot {REFINE_FROM}, and "
          f"about {last / REFINE_FROM:.2f} s at each later one\nwhile the best point of the grid stays the same.")


if __name__ == "__main__":
    main()
