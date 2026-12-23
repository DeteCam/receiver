"""The room's own axes from the planes that the phone has seen (docs U47)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.room_frame import RoomError, RoomFrame, find_frame, wrap  # noqa: E402

SIZE = (4.4, 5.2, 2.5)
LEFT, RIGHT = ("wall", (0.0, 2.6, 1.2), (1, 0, 0)), ("wall", (4.4, 1.0, 1.4), (-1, 0, 0))
FRONT, BACK = ("wall", (2.0, 0.0, 1.1), (0, 1, 0)), ("wall", (1.5, 5.2, 1.0), (0, -1, 0))
FLOOR, CEILING = ("floor", (1, 1, 0), (0, 0, 1)), ("ceiling", (1, 1, 2.5), (0, 0, -1))


def seen(planes, frame, lean_deg=()):
    """The planes in the coordinates of a phone. lean_deg: how far each is turned by the errors of the phone."""
    result = []
    for (kind, point, normal), lean in zip(planes, tuple(lean_deg) + (0,) * len(planes)):
        c, s = np.cos(np.radians(lean)), np.sin(np.radians(lean))
        leaned = np.array([c * normal[0] - s * normal[1], s * normal[0] + c * normal[1], normal[2]])
        result.append((kind, tuple(frame.to_phone(point)), tuple(frame.to_phone(leaned) - frame.to_phone((0, 0, 0)))))
    return result


class FindFrame(unittest.TestCase):
    def check(self, found, frame, corner_m=1e-6, turn_deg=1e-6):
        self.assertAlmostEqual(wrap(found.turn_deg - frame.turn_deg), 0, delta=turn_deg)
        np.testing.assert_allclose(found.corner, frame.corner, atol=corner_m)

    def test_any_angle_and_any_origin(self):
        for turn in (0, 30, 45, 89, 90, 135, 180, -45, -90, -179):
            frame = RoomFrame(float(turn), (3.0, -1.5, -1.3))
            with self.subTest(turn=turn):
                self.check(find_frame(seen((LEFT, RIGHT, FRONT, BACK, FLOOR), frame), SIZE), frame)

    def test_two_walls_and_the_floor_or_the_ceiling_are_enough(self):
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        for planes in ((LEFT, FRONT, FLOOR), (LEFT, BACK, FLOOR), (LEFT, FRONT, CEILING), (LEFT, BACK, CEILING, FLOOR)):
            with self.subTest(planes=[p[:2] for p in planes]):
                self.check(find_frame(seen(planes, frame), SIZE), frame)

    def test_the_first_wall_gives_the_x_axis(self):
        """The size is given along the first wall's normal, whichever wall it is."""
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        found = find_frame(seen((RIGHT, FRONT, FLOOR), frame), SIZE)
        self.assertAlmostEqual(wrap(found.turn_deg - 210.0), 0)
        np.testing.assert_allclose(found.to_room(frame.to_phone((4.4, 5.2, 0))), (0, 0, 0), atol=1e-9)
        found = find_frame(seen((FRONT, LEFT, FLOOR), frame), (5.2, 4.4, 2.5))
        np.testing.assert_allclose(found.to_room(frame.to_phone((4.4, 0, 0))), (0, 0, 0), atol=1e-9)

    def test_walls_that_lean_a_little(self):
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        found = find_frame(seen((LEFT, RIGHT, FRONT, BACK, FLOOR), frame, lean_deg=(2, -2, 1, -1)), SIZE)
        self.check(found, frame, corner_m=0.01, turn_deg=0.01)

    def test_a_slanted_wall_does_not_turn_the_room(self):
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        slanted = ("wall", (4.0, 4.8, 1.0), (-np.sqrt(0.5), -np.sqrt(0.5), 0))
        self.check(find_frame(seen((LEFT, FRONT, slanted, FLOOR), frame), SIZE), frame)

    def test_a_size_that_does_not_fit_the_walls_is_shared(self):
        frame = RoomFrame(0.0, (0.0, 0.0, 0.0))
        found = find_frame(seen((LEFT, RIGHT, FRONT, BACK, FLOOR), frame), (4.6, 5.0, 2.5))
        np.testing.assert_allclose(found.corner, (-0.1, 0.1, 0), atol=1e-9)

    def test_a_partition_does_not_move_the_corner(self):
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        partition = ("wall", (2.0, 1.0, 1.0), (1, 0, 0))
        self.check(find_frame(seen((LEFT, partition, FRONT, FLOOR), frame), SIZE), frame)

    def test_planes_that_do_not_show_the_room(self):
        frame = RoomFrame(30.0, (3.0, -1.5, -1.3))
        for planes in ((), (FLOOR,), (LEFT, FLOOR), (LEFT, RIGHT, FLOOR), (LEFT, FRONT)):
            with self.subTest(planes=[p[:2] for p in planes]), self.assertRaises(RoomError):
                find_frame(seen(planes, frame), SIZE)


class Frame(unittest.TestCase):
    frame = RoomFrame(30.0, (3.0, -1.5, -1.3))

    def test_there_and_back(self):
        points = np.random.default_rng(1).uniform(-5, 5, (20, 3))
        np.testing.assert_allclose(self.frame.to_phone(self.frame.to_room(points)), points)
        np.testing.assert_allclose(self.frame.to_room(self.frame.corner), (0, 0, 0))
        self.assertAlmostEqual(self.frame.yaw_to_phone(self.frame.yaw_to_room(-170.0)), -170.0)

    def test_directions_turn_with_the_places(self):
        a, b = (1.0, 1.0, 0.0), (2.0, 3.0, 0.0)
        yaw = np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0]))
        a, b = self.frame.to_phone(a), self.frame.to_phone(b)
        self.assertAlmostEqual(self.frame.yaw_to_phone(yaw), np.degrees(np.arctan2(b[1] - a[1], b[0] - a[0])))

    def test_a_box_stays_around_its_corners(self):
        low, high = self.frame.box_to_phone((1, 1, 0.5), (2, 1.5, 1.0))
        self.assertAlmostEqual(high[2] - low[2], 0.5)
        self.assertAlmostEqual(high[0] - low[0], np.cos(np.radians(30)) + 0.5 * np.sin(np.radians(30)))

    def test_wrap(self):
        for degrees, wrapped in ((0, 0), (180, 180), (-180, 180), (181, -179), (360, 0), (-190, 170), (725, 5)):
            self.assertAlmostEqual(wrap(degrees), wrapped)


if __name__ == "__main__":
    unittest.main()
