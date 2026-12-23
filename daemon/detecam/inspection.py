"""What the receiver knows about the inspection that is going on. Lives in memory only: after a restart the phone sends
everything again (contract, section 5)."""
import hashlib
import secrets
from dataclasses import dataclass, field, replace

from .interfaces import Device, Estimate, Room
from .room_frame import RoomFrame


@dataclass
class PhoneSpot:
    """A spot as the phone gave it, in the phone's coordinates."""
    number: int
    place: tuple
    yaw: float
    pitch: float
    roll: float
    error: dict
    kind: str
    surface: str

    def turned(self, yaw):
        return replace(self, yaw=yaw)


@dataclass
class Measure:
    number: int
    spot: int
    targets: tuple                  # (device_id, place or None)
    expected_s: int
    max_s: int
    state: str = "measuring"        # then "computing", then "done" or "failed"
    fail_reason: str | None = None
    recording: object = None
    ready_at: float = 0.0           # when the calculation should be over
    spread_deg: float | None = None
    confidence: str | None = None
    yaw: float | None = None        # result of a calibration, in the phone's coordinates

    @property
    def is_calibration(self):
        return self.targets[0][1] is not None

    @property
    def running(self):
        return self.state in ("measuring", "computing")


@dataclass
class Track:
    """What is known about the place of one device."""
    estimate: Estimate | None = None
    moved: float | None = None      # how far the last spot has moved the estimate
    spots: list = field(default_factory=list)       # numbers of the spots, in the order of measuring


class Devices:
    """Gives every address a number. The addresses stay here; the phone gets the number and a hash."""

    def __init__(self):
        self._salt = secrets.token_bytes(16)
        self._numbers = {}
        self._found = {}

    def add(self, device: Device):
        """Returns the number, and whether the device now looks like a camera and did not before."""
        number = self._numbers.setdefault(device.address, len(self._numbers) + 1)
        before = self._found.get(number)
        self._found[number] = device
        return number, device.judged == "camera" and (before is None or before.judged != "camera")

    def get(self, number):
        return self._found.get(number)

    def listing(self):
        """(number, device), the most camera-like first."""
        return sorted(self._found.items(), key=lambda item: -item[1].camera_prob)

    def hash_of(self, address):
        return hashlib.sha256(self._salt + address.encode()).hexdigest()[:16]


@dataclass
class Inspection:
    identity: str
    devices: Devices = field(default_factory=Devices)
    room: Room | None = None
    frame: RoomFrame | None = None
    desks: list = field(default_factory=list)       # as the phone sent them
    spots: dict = field(default_factory=dict)
    measures: dict = field(default_factory=dict)
    tracks: dict = field(default_factory=dict)      # device_id -> Track

    @property
    def is_exam(self):
        return self.room is not None and self.room.space == "exam"
