"""A lodging room and an exam room as the app would send them, turned and moved by any amount."""
import numpy as np

SIZE = (4.4, 5.2, 2.5)
WALLS = (((0.0, 2.6, 1.2), (1, 0, 0)), ((4.4, 1.0, 1.4), (-1, 0, 0)),
         ((2.0, 0.0, 1.1), (0, 1, 0)), ((1.5, 5.2, 1.0), (0, -1, 0)))
TOPS = (((1.6, 2.0), (2.2, 2.6), 0.75), ((3.6, 4.4), (4.3, 5.1), 0.55), ((3.7, 2.2), (4.3, 3.6), 0.72))
MOUNTS = (((0.0, 3.4, 1.2), 0.0), ((0.0, 3.4, 1.9), 0.0), ((4.4, 2.0, 1.2), 180.0), ((4.4, 3.2, 1.9), 180.0),
          ((3.0, 5.2, 1.9), -90.0), ((3.0, 0.0, 1.9), 90.0))
WARDROBE = ((3.8, 0.0, 0.0), (3.8, 1.2, 0.0), (3.8, 1.2, 2.0), (3.8, 0.0, 2.0))
SPOTS = (((0.6, 0.6, 0.95), 45.0, "furniture"), ((0.6, 4.7, 0.95), -45.0, "furniture"))


class Placed:
    """The phone's coordinates: the room turned by `turn_deg` and its corner moved to `corner`."""

    def __init__(self, turn_deg=0.0, corner=(0.0, 0.0, 0.0)):
        c, s = np.cos(np.radians(turn_deg)), np.sin(np.radians(turn_deg))
        self._axes = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        self._corner, self.turn_deg = np.array(corner), turn_deg

    def point(self, xyz):
        return [float(v) for v in np.asarray(xyz, float) @ self._axes + self._corner]

    def back(self, xyz):
        return self._axes @ (np.asarray(xyz, float) - self._corner)

    def direction(self, xyz):
        return [float(v) for v in np.asarray(xyz, float) @ self._axes]

    def spot(self, seq, place, yaw, kind="furniture"):
        x, y, z = self.point(place)
        return {"seq": seq, "x": x, "y": y, "z": z, "yaw": (yaw + self.turn_deg + 180) % 360 - 180, "pitch": 0.6,
                "roll": -0.4, "pose_error": {"xy": 0.05, "z": 0.025, "yaw": 1.5, "tilt": 1.0}, "kind": kind,
                "surface": "dielectric"}

    def planes(self):
        return [{"type": "wall", "point": self.point(p), "normal": self.direction(n)} for p, n in WALLS] + [
            {"type": "floor", "point": self.point((1, 1, 0)), "normal": [0, 0, 1]}]

    def lodging(self):
        tops = [[(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)] for (x0, y0), (x1, y1), z in TOPS]
        mounts = [(self.point(p), (yaw + self.turn_deg + 180) % 360 - 180) for p, yaw in MOUNTS]
        return {"space": "lodging", "size": list(SIZE), "planes": self.planes(),
                "furniture_tops": [{"points": [self.point(p) for p in top]} for top in tops],
                "wall_spots": [{"x": p[0], "y": p[1], "z": p[2], "yaw": yaw} for p, yaw in mounts],
                "obstacles": [{"points": [self.point(p) for p in WARDROBE]}], "desks": []}

    def exam(self):
        desks = [self.point((0.8 + 0.9 * column, 1.2 + 0.8 * row, 0.72)) for row in range(5) for column in range(4)]
        return {"space": "exam", "size": list(SIZE), "planes": self.planes(),
                "desks": [{"x": x, "y": y, "z": z} for x, y, z in desks]}
