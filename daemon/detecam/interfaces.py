"""What the program expects of its two working parts, and the data that goes between them.

Instruments: the wireless card, the antenna switch, and the motor. hardware.py has the real ones, fake.py plays them.
Estimator:   turns recordings into places. estimator.py has the real one, fake.py plays it.

All places and directions are in the room's own axes (room_frame.py): metres, degrees, the floor's corner is (0, 0, 0).
"""
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from .contract import FAIL_REASONS


class MeasureError(Exception):
    """A measurement or its calculation failed. `reason` is one of contract.FAIL_REASONS and goes to the phone."""

    def __init__(self, reason, detail=""):
        assert reason in FAIL_REASONS
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


@dataclass(frozen=True)
class Device:
    """A Wi-Fi device in the neighbourhood, as the scan has seen it. The address never leaves the receiver."""
    address: str                    # "aa:bb:cc:dd:ee:ff"
    band: str                       # "2.4" or "5"
    channel: int
    packets_per_s: float
    features: tuple = ()            # the 25 numbers of ai/model FEATURE_NAMES
    camera_prob: float = 0.0
    judged: str = "unsure"          # "camera", "unsure", or "other"
    reasons: tuple = ()
    csi_available: bool = True
    width: str = "20"               # of its channel in MHz: "20", "40+" (the second one lies above), "40-", "80", "160"


@dataclass(frozen=True)
class Room:
    space: str                      # one of contract.SPACES
    size: tuple                     # length along x, y, and z
    tops: tuple = ()                # furniture tops: an array [corner, xyz] each
    mounts: tuple = ()              # places for the wall mount: (x, y, z, yaw), x and y on the wall, z of the ring
    obstacles: tuple = ()           # upright faces that hide things: an array [4, xyz] each
    desks: tuple = ()               # (x, y, z) of the middle of each desk; only in exam rooms


@dataclass(frozen=True)
class Spot:
    """Where the receiver stands. The place is the centre of the antenna ring with the head upright."""
    number: int
    place: tuple                    # x, y, z
    yaw: float
    pitch: float                    # only to check the head's own sensor, which already contains it
    roll: float
    error: dict                     # standard deviations that the phone estimates: xy, z, yaw, tilt
    kind: str                       # "furniture" or "wall_mount"
    surface: str                    # "dielectric" or "metal"


@dataclass(frozen=True)
class Target:
    device_id: int
    device: Device
    place: tuple | None = None      # known only for the transmitters of a calibration


@dataclass(frozen=True)
class Job:
    """One measurement at one spot."""
    inspection_id: str
    measure_id: int
    spot: Spot
    targets: tuple                  # one device; for a calibration one or two transmitters whose places are known
    max_s: float                    # when this time is over, the recording ends with what it has


@dataclass(frozen=True)
class Estimate:
    """What all recordings of one device say together."""
    place: tuple                    # x, y, z
    coarse: tuple                   # the best point of the grid, before the last search around it
    zone: tuple                     # the box where the device should be: (low corner, high corner)
    spread_m: float                 # of the joint map
    confidence: str                 # "high" or "low"
    best_spot: int                  # number of the spot whose own map is the sharpest
    spot_spread_deg: float          # of the newest spot's own map
    spot_confidence: str
    desks: tuple = ()               # places in Room.desks, the most suspect one first; only in exam rooms


class Instruments(Protocol):
    def status(self) -> dict:
        """pico (its version), throttled, ax210, switch, nod ("ok" or "fault"), nod_angle."""

    def set_clock(self, unix_s: float) -> None:
        """Called at the beginning of an inspection, never during a recording."""

    async def scan(self, found: Callable[[Device], None]) -> None:
        """Listens once on every channel. Calls found() for each device, and again when its numbers have changed."""

    def scan_left_s(self) -> float:
        """How long the running scan still takes."""

    def stimulus(self, kind: str, start_s: float, end_s: float) -> None:
        """The user has switched the light or moved during this time (Unix time)."""

    def expected_s(self, devices: list[Device]) -> float:
        """How long record() will take for these devices, with the movements of the head."""

    async def record(self, job: Job) -> Path:
        """Measures in the three poses and returns the file (recording.py). Raises MeasureError."""

    async def shutdown(self) -> None:
        """Switches the computer off."""


class Estimator(Protocol):
    version: str

    def begin(self, room: Room) -> None:
        """A new inspection or a new map of the room. Forgets all recordings."""

    def prepare(self, spot: Spot) -> None:
        """The next recording comes from this spot: calculate what does not need the recording."""

    def expected_s(self, job: Job) -> float:
        """How long add() will take."""

    async def add(self, job: Job, recording: Path) -> Estimate:
        """Joins the recording to those of the same device. Raises MeasureError."""

    async def direction(self, job: Job, recording: Path) -> float:
        """Calibration: the yaw of the spot, from transmitters whose places are known. Raises MeasureError."""

    def close(self) -> None:
        """Drops whatever is still being calculated."""


def distance(a, b):
    return float(np.linalg.norm(np.subtract(a, b)))
