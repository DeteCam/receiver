"""Where to put the receiver next, close to the estimated place of the camera (ai SPEC-002, rule S9).

The order of preference is the one that the simulation was scored with: simulation/localization_3d/
run_move_closer_real_spots.py, pick().
"""
from dataclasses import dataclass

import numpy as np

from .interfaces import distance

RING_HEIGHT = 0.24                  # centre of the ring above the feet
UNIT_HEIGHT = 0.311
MOUNT_DEPTH = 0.175                 # axis of the ring in front of the wall that the mount hangs on
TOP_HEIGHTS = (0.30, 2.00)          # tops that a person can put the receiver on, above the floor
SMALLEST_TOP = (0.25, 0.15)
TOP_PITCH, TOP_EDGE = 0.9, 0.125    # distance between two places on a long top, and from its edge
HEADROOM = 0.02

RANGES = ((0.5, 1.3), (0.3, 2.0))   # horizontal distance to the estimate; beyond them any place in the room will do
BEST_DISTANCE = 0.8
APART_DEG = 60.0                    # between two close spots, seen from the estimate
NEAR_CAMERA = 0.3                   # a face this close to the estimate may be the thing that the camera hides in
SAME_PLACE = 0.35                   # a place closer than this to a spot already used counts as used

FIRST_SPOTS = 2                     # the spots by the wall; the close ones come after them
FEWEST_CLOSE, MOST_CLOSE = 2, 4
STILL = 0.3                         # the estimate has settled when the last spot moved it by no more than this


@dataclass(frozen=True)
class Candidate:
    place: tuple                    # what the phone shows: a point on the top, or the place for the wall mount
    ring: tuple                     # centre of the antenna ring there
    yaw: float
    kind: str
    distance: float                 # horizontal, to the estimate


def finished(spots_measured, moved):
    close = spots_measured - FIRST_SPOTS
    return close >= MOST_CLOSE or (close >= FEWEST_CLOSE and moved is not None and moved <= STILL)


def candidates(room, estimate, used, most=5):
    """The best places for the next spot, the best one first.

    used: the ring's centre at every spot where this camera was measured, in the order of measuring.
    """
    estimate = np.asarray(estimate, float)
    close = [bearing(estimate, ring) for ring in used[FIRST_SPOTS:]]
    ranked = []
    for candidate in on_tops(room, estimate) + on_walls(room, estimate):
        if any(distance(candidate.ring, ring) < SAME_PLACE for ring in used):
            continue
        reach = next((level for level, (low, high) in enumerate(RANGES) if low <= candidate.distance <= high),
                     len(RANGES))
        hidden = not sees(candidate.ring, estimate, room.obstacles)
        beside = any(abs(turn(bearing(estimate, candidate.ring), other)) < APART_DEG for other in close)
        height = round(abs(candidate.ring[2] - estimate[2]), 3)
        ranked.append(((reach, hidden, beside, height, abs(candidate.distance - BEST_DISTANCE)), candidate))
    ranked.sort(key=lambda pair: pair[0])
    return [candidate for _, candidate in ranked[:most]]


def on_tops(room, estimate):
    """Places on furniture. The front of the receiver faces the estimate."""
    found = []
    for corners in room.tops:
        height = float(np.mean(corners[:, 2]))
        if not TOP_HEIGHTS[0] <= height <= TOP_HEIGHTS[1] or height + UNIT_HEIGHT > room.size[2] - HEADROOM:
            continue
        for x, y in _points_on(corners[:, :2]):
            if not all(MOUNT_DEPTH <= at <= length - MOUNT_DEPTH for at, length in zip((x, y), room.size)):
                continue            # the head would touch the wall
            ring = (x, y, height + RING_HEIGHT)
            found.append(Candidate((x, y, height), ring, bearing(ring, estimate), "furniture", _across(ring, estimate)))
    return found


def on_walls(room, estimate):
    """Places for the wall mount, as the phone has found them. The front faces away from the wall."""
    found = []
    for x, y, z, yaw in room.mounts:
        ring = (x + MOUNT_DEPTH * np.cos(np.radians(yaw)), y + MOUNT_DEPTH * np.sin(np.radians(yaw)), z)
        found.append(Candidate((x, y, z), ring, yaw, "wall_mount", _across(ring, estimate)))
    return found


def sees(start, end, faces):
    """Is the straight line free of these flat faces? The last stretch before `end` does not count."""
    start, way = np.asarray(start, float), np.subtract(end, start)
    length = np.linalg.norm(way)
    if length <= NEAR_CAMERA:
        return True
    return not any(_crosses(start, way * (1 - NEAR_CAMERA / length), np.asarray(face, float)) for face in faces)


def bearing(start, end):
    """Horizontal direction from one place to another, in degrees."""
    return float(np.degrees(np.arctan2(end[1] - start[1], end[0] - start[0])))


def turn(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def _across(a, b):
    return distance(a[:2], b[:2])


def _crosses(start, way, corners):
    normal = np.cross(corners[1] - corners[0], corners[2] - corners[0])
    slope = way @ normal
    if abs(slope) < 1e-12:
        return False                # along the face
    at = (corners[0] - start) @ normal / slope
    if not 0 <= at <= 1:
        return False
    hit = start + at * way
    sides = [np.cross(b - a, hit - a) @ normal for a, b in zip(corners, np.roll(corners, -1, axis=0))]
    return min(sides) >= 0 or max(sides) <= 0


def _points_on(corners):
    """Points on a top, along its longest edge and across it."""
    edges = np.roll(corners, -1, axis=0) - corners
    longest = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    along = longest / np.linalg.norm(longest)
    axes = np.array([along, [-along[1], along[0]]])
    spread = corners @ axes.T
    low, high = spread.min(axis=0), spread.max(axis=0)
    if np.any(high - low < np.array(SMALLEST_TOP) - 1e-9):
        return []
    grid = [_steps(a, b) for a, b in zip(low, high)]
    points = [(np.array([u, v]) @ axes) for u in grid[0] for v in grid[1]]
    return [(float(x), float(y)) for x, y in points if _inside((x, y), corners)]


def _steps(low, high):
    room = high - low - 2 * TOP_EDGE
    count = int(room / TOP_PITCH + 1e-9) + 1 if room > 0 else 1
    return [(low + high) / 2 + (i - (count - 1) / 2) * TOP_PITCH for i in range(count)]


def _inside(point, corners):
    """Counts how often a line from the point to the right crosses the outline."""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(corners, np.roll(corners, 1, axis=0)):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside
