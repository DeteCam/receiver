"""How well each point of the room fits the signals, and what such a map says (ai SPEC-002 S4 to S6 and S9).

The model and its likelihood are the simulation's own code (simulation/localization_3d/grid_estimator.py), so the
receiver gives the simulation's answer for the simulation's signals. Only calculation: estimator.py has the processes.
"""
import os
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .calibration import AXIS_TO_RING_M
from .recording import POSES_DEG

SIMULATION = Path(__file__).resolve().parents[2] / "simulation" / "localization_3d"
os.environ.setdefault("ENG_GPU", "0")
sys.path.insert(0, str(SIMULATION))
from grid_estimator import Est, PatX, grid_cart, look_centre  # noqa: E402

BLOCK = 1000                        # points in one step. More need much more memory at once and are not faster.
FINE_HALF_M, FINE_STEP_M, WALL_GAP_M = 0.25, 0.05, 0.03     # the last search around the best point of the grid
FINE_POINTS = 11 ** 3
VAGUE_DEG, VAGUE_M = 13.87, 0.417   # ai SPEC-002: a map wider than this is hard to trust (one spot, all spots)
ZONE_SHARE = 0.9                    # of the probability lies in the suspect zone. Starting value, never checked.
DESK_SIDE_M = 0.55                  # the app sends only the middle: a square as large as a school desk of 0.65 x 0.45 m

TABLE_FILE = SIMULATION / "nec_cab8_2g4_H4.npy"     # of the head in use, made by add_front_end_gain.py. No 5 GHz yet.
HEAD = "d120_16xrk2j_H4"            # the names in it
BANDS = {"2.4": "2g4", "5": "5g"}


@dataclass(frozen=True)
class Stand:
    """Where the head is: the ring's centre with the head upright in the room's axes, degrees, and the head's axis."""
    place: tuple
    yaw: float
    roll: float
    axis_to_ring_m: float = AXIS_TO_RING_M


def load_tables(path=TABLE_FILE):
    """{band: [antenna table of each pose]}, for the bands that the file has."""
    file = np.load(path, allow_pickle=True).item()
    tables = {}
    for band, name in BANDS.items():
        keys = [(HEAD if pose == 0 else f"{HEAD}_t{pose:+d}", name) for pose in POSES_DEG]
        if all(key in file for key in keys):
            tables[band] = [file[key] for key in keys]
    return tables


class PoseModel:
    """The fit for one pose of the head.

    The model of each point takes most of the time and does not need the recording. prepare() and prepare_next() make it
    ahead, block by block, as far as keep_bytes allows; map() makes the rest."""

    def __init__(self, table, pose_deg, points, size, keep_bytes, **options):
        """options: of the simulation's Est. The head in use is read with both polarisations (pol=2)."""
        self._pattern = PatX(table, table["f_mhz"] * 1e6)
        self._pose, self._size, self._options = np.radians(pose_deg), size, {"pol": 2, **options}
        self._blocks = [points[at:at + BLOCK] for at in range(0, len(points), BLOCK)]
        self._keep_bytes = keep_bytes
        self._wanted, self._ready = None, []

    def prepare(self, stand, df):
        """What prepare_next() works on. Forgets the models for another stand."""
        if self._wanted is None or self._wanted[0] != stand or not np.array_equal(self._wanted[1], df):
            self._wanted, self._ready = (stand, df), []

    def prepare_next(self):
        """Makes the model of one more block. False: nothing was left to do."""
        if self.left() == 0:
            return False
        self._ready.append(self._model(self._blocks[len(self._ready)], *self._wanted))
        return True

    def left(self):
        """How many blocks prepare_next() would still make."""
        return 0 if self._wanted is None or self._full() else len(self._blocks) - len(self._ready)

    def map(self, stand, df, x):
        """The fit of each point of the grid, a log-likelihood; 0 at the best one."""
        self.prepare(stand, df)
        ready = self._ready + [None] * (len(self._blocks) - len(self._ready))
        fit = np.concatenate([(model or self._model(block, stand, df)).ll(x[None])[0]
                              for model, block in zip(ready, self._blocks)])
        return fit - fit.max()

    def fit(self, points, heard):
        """[recording, point]: the fit of any points to several recordings. heard: (stand, df, x) of each."""
        return np.stack([np.concatenate([self._model(points[at:at + BLOCK], stand, df).ll(x[None])[0]
                                         for at in range(0, len(points), BLOCK)]) for stand, df, x in heard])

    def yaw_fit(self, place, stand, df, x, yaws):
        """The fit of a known place, for each yaw that the receiver might have."""
        point = np.array([place], float)
        return np.array([self._model(point, replace(stand, yaw=yaw), df).ll(x[None])[0, 0] for yaw in yaws])

    def _model(self, points, stand, df):
        yaw, h = np.radians(stand.yaw), stand.axis_to_ring_m
        moved = np.array([h * np.sin(self._pose), 0.0, h * (np.cos(self._pose) - 1.0)])     # the axis is below the ring
        centre = look_centre(np.array(stand.place, float), yaw, moved)
        pattern = _Leaning(self._pattern, stand.roll) if stand.roll else self._pattern
        return Est(points, centre, self._size, pattern, yaw, df, **self._options)

    def _full(self):
        if not self._ready:
            return False
        one = sum(array.nbytes for array in vars(self._ready[0]).values() if isinstance(array, np.ndarray))
        return one * (len(self._ready) + 1) > self._keep_bytes


class _Leaning:
    """The antennas of a receiver that leans to its side. Turns the direction before the table is read, and leaves out
    the small turn of the polarisation, like signal_model.RotPat. The table already contains the pose of the head."""

    def __init__(self, pattern, roll_deg):
        self._pattern, self.n_elem = pattern, pattern.n_elem
        self._cos, self._sin = np.cos(np.radians(roll_deg)), np.sin(np.radians(roll_deg))

    def resp(self, th, ph, dist=None):
        x, y, z = np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)
        y, z = self._cos * y + self._sin * z, self._cos * z - self._sin * y
        return self._pattern.resp(np.arccos(np.clip(z, -1.0, 1.0)), np.arctan2(y, x), dist)


def candidates(size, desks=()):
    """(points, desk): the grid over the room, then the points over each desk. desk: its number, -1 on the grid."""
    points, owner = [grid_cart(size)], []
    owner.append(np.full(len(points[0]), -1))
    half = DESK_SIDE_M / 2 + 0.10
    side = np.linspace(-half, half, int(np.ceil(2 * half / 0.2)) + 1)
    above = np.stack(np.meshgrid(side, side, (0.04, 0.25, 0.51), indexing="ij"), axis=-1).reshape(-1, 3)
    for number, middle in enumerate(desks):
        points.append(np.asarray(middle, float) + above)
        owner.append(np.full(len(above), number))
    return np.concatenate(points), np.concatenate(owner)


def fine_points(middle, size):
    """The points of the last search, without those outside the room."""
    steps = np.arange(-FINE_HALF_M, FINE_HALF_M + 1e-9, FINE_STEP_M)
    points = np.asarray(middle) + np.stack(np.meshgrid(steps, steps, steps, indexing="ij"), axis=-1).reshape(-1, 3)
    return points[np.all((points >= WALL_GAP_M) & (points <= np.asarray(size) - WALL_GAP_M), axis=1)]


def probability(fit):
    chance = np.exp(np.asarray(fit, float) - np.max(fit))
    return chance / np.sum(chance)


def spread_deg(fit, points, place):
    """How wide the map of one spot is, as the direction seen from that spot (circular standard deviation)."""
    direction = np.arctan2(points[:, 1] - place[1], points[:, 0] - place[0])
    together = np.abs(np.sum(probability(fit) * np.exp(1j * direction)))
    return float(np.degrees(np.sqrt(max(-2.0 * np.log(max(together, 1e-9)), 0.0))))


def spread_m(fit, points):
    """How wide the joint map is: the usual horizontal distance from its best point."""
    off = points[:, :2] - points[np.argmax(fit), :2]
    return float(np.sqrt(np.sum(probability(fit) * np.sum(off ** 2, axis=1))))


def zone(fit, points, size, place):
    """(low corner, high corner) of a box around the place and the best points, which hold ZONE_SHARE of the chance."""
    chance = probability(fit)
    order = np.argsort(-chance)
    inside = points[order[:np.searchsorted(np.cumsum(chance[order]), ZONE_SHARE) + 1]]
    cell = np.array([0.125, 0.125, 0.94 * size[2] / 15 / 2])        # half a step of the grid
    low = np.minimum(np.min(inside, axis=0) - cell, place)
    high = np.maximum(np.max(inside, axis=0) + cell, place)
    return tuple(float(v) for v in np.maximum(low, 0.0)), tuple(float(v) for v in np.minimum(high, size))


def desk_order(fit, owner):
    """The numbers of the desks, the one with the most probability above it first (as in score_exam_room_desks.py)."""
    above = owner >= 0
    chance = np.exp(fit[above].astype(float) - np.max(fit[above]))
    return tuple(int(number) for number in np.argsort(-np.bincount(owner[above], chance), kind="stable"))
