"""The room's own axes, found from the planes that the phone has seen (docs U47).

The phone's coordinates begin where its camera was switched on and are turned against the walls by any angle. The estimator
knows only boxes: x runs away from the first wall, y along it, z up, and the corner of the floor is (0, 0, 0).
"""
from dataclasses import dataclass

import numpy as np

STRAIGHT_DEG = 10.0                 # a wall that leans more than this against the others is not a wall of the box


class RoomError(ValueError):
    """The planes do not show where the room is. The message is for the user of the phone."""


@dataclass(frozen=True)
class RoomFrame:
    turn_deg: float                 # direction of the room's x axis in the phone's coordinates
    corner: tuple                   # the room's (0, 0, 0) in the phone's coordinates

    def to_room(self, points):
        """points: one (x, y, z), or an array of them."""
        return (np.asarray(points, float) - self.corner) @ self._axes().T

    def to_phone(self, points):
        return np.asarray(points, float) @ self._axes() + self.corner

    def yaw_to_room(self, yaw):
        return wrap(yaw - self.turn_deg)

    def yaw_to_phone(self, yaw):
        return wrap(yaw + self.turn_deg)

    def box_to_phone(self, low, high):
        """The box around a box of the room, along the phone's axes: (low, high)."""
        corners = np.array([[x, y, z] for x in (low[0], high[0]) for y in (low[1], high[1]) for z in (low[2], high[2])])
        turned = self.to_phone(corners)
        return turned.min(axis=0), turned.max(axis=0)

    def _axes(self):
        c, s = np.cos(np.radians(self.turn_deg)), np.sin(np.radians(self.turn_deg))
        return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def wrap(degrees):
    """The same direction between -180 (left out) and 180."""
    return -((180.0 - degrees) % 360.0 - 180.0)


def find_frame(planes, size):
    """planes: (type, point, normal into the room), the first wall gives the x axis. size: length along x, y, and z."""
    walls = [(np.asarray(point, float), np.asarray(normal, float)) for kind, point, normal in planes if kind == "wall"]
    if not walls:
        raise RoomError("벽이 하나도 없습니다")
    turn = _turn([normal for _, normal in walls])
    x_axis, y_axis = RoomFrame(turn, (0, 0, 0))._axes()[:2]
    x0 = _low_side(walls, x_axis, size[0])
    y0 = _low_side(walls, y_axis, size[1])
    if y0 is None:
        raise RoomError("첫 벽과 직각인 벽이 있어야 방의 모서리를 찾습니다")
    corner = x0 * x_axis + y0 * y_axis
    corner[2] = _floor(planes, size[2])
    return RoomFrame(float(turn), tuple(map(float, corner)))


def _turn(normals):
    """Direction of the first normal, improved with the other walls, which stand along it or at a right angle to it."""
    directions = np.array([np.degrees(np.arctan2(n[1], n[0])) for n in normals])
    off = (directions - directions[0] + 45.0) % 90.0 - 45.0
    return wrap(directions[0] + off[np.abs(off) <= STRAIGHT_DEG].mean())


def _low_side(walls, axis, length):
    """Where the box begins along an axis, or None if no wall stands across it."""
    facing = [(point @ axis, normal @ axis / np.linalg.norm(normal)) for point, normal in walls]
    straight = np.cos(np.radians(STRAIGHT_DEG))
    low = [at for at, along in facing if along >= straight]
    high = [at for at, along in facing if along <= -straight]
    if low and high:                # share the difference between the two walls and the length evenly
        return (min(low) + max(high) - length) / 2
    if low:
        return min(low)
    return max(high) - length if high else None


def _floor(planes, height):
    floors = [point[2] for kind, point, _ in planes if kind == "floor"]
    ceilings = [point[2] for kind, point, _ in planes if kind == "ceiling"]
    if floors:
        return min(floors)
    if ceilings:
        return max(ceilings) - height
    raise RoomError("바닥이나 천장이 있어야 높이를 압니다")
