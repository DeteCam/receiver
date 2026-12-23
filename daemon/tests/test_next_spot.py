"""The next spot must be the one that the simulation would take: its accuracy was calculated with that rule.

The simulation's own functions are used, but not its programs, which want a ray tracer to be installed.
"""
import ast
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.interfaces import Room  # noqa: E402
from detecam.next_spot import RING_HEIGHT, SAME_PLACE, candidates, finished, on_tops, on_walls, sees  # noqa: E402

SIMULATION = Path(__file__).resolve().parents[2] / "simulation" / "localization_3d"


def functions_of(program, *names):
    """These functions of a program of the simulation, together with its constants that are plain numbers."""
    known = {"np": np}
    for node in ast.parse((SIMULATION / program).read_text(encoding="utf-8")).body:
        if isinstance(node, ast.FunctionDef) and node.name in names or isinstance(node, ast.Assign):
            try:
                exec(compile(ast.Module([node], []), program, "exec"), known)
            except NameError:
                pass                # a constant that is made with one of the missing modules
    return known


def top(x0, x1, y0, y1, z):
    return np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]])


def upright_faces(low, high):
    corners = [(low[0], low[1]), (high[0], low[1]), (high[0], high[1]), (low[0], high[1])]
    return [np.array([[*a, low[2]], [*b, low[2]], [*b, high[2]], [*a, high[2]]])
            for a, b in zip(corners, corners[1:] + corners[:1])]


def random_room(dice):
    """(room, low corners, high corners of the partitions in it)."""
    size = dice.uniform((3, 3, 2.3), (9, 9, 3.0))
    tops = []
    for _ in range(dice.integers(2, 9)):
        length, width = dice.uniform(0.3, 2.4), dice.uniform(0.2, 0.9)
        length, width = (length, width) if dice.random() < 0.5 else (width, length)
        x, y = dice.uniform(0, size[0] - length), dice.uniform(0, size[1] - width)
        tops.append(top(x, x + length, y, y + width, round(dice.uniform(0.2, 2.1), 2)))
    mounts = [(0.0, y, z, 0.0) for y in np.arange(0.4, size[1], 1.2) for z in (1.2, 1.9)]
    mounts += [(x, size[1], z, -90.0) for x in np.arange(0.5, size[0], 1.2) for z in (1.2, 1.9)]
    room = Room("lodging", tuple(size), tuple(tops), tuple(mounts))
    rings = np.array([c.ring for c in on_tops(room, (0, 0, 0)) + on_walls(room, (0, 0, 0))])
    low = dice.uniform((0.5, 0.5, 0), (*size[:2] - 1.5, 0), (dice.integers(0, 4), 3))
    high = low + dice.uniform((0.05, 0.05, size[2]), (1.0, 1.0, size[2]), low.shape)
    free = [not np.any(np.all((rings > a) & (rings < b), axis=1)) for a, b in zip(low, high)]    # nobody stands in it
    low, high = low[free], high[free]
    return replace(room, obstacles=tuple(f for box in zip(low, high) for f in upright_faces(*box))), low, high


class LikeTheSimulation(unittest.TestCase):
    def test_the_same_choice_in_random_rooms(self):
        """pick() of run_move_closer_real_spots.py, with up to two spots by the walls and three close ones behind it."""
        rule = functions_of("run_move_closer_real_spots.py", "pick")
        rule["sees"] = functions_of("run_move_closer.py", "sees")["sees"]
        dice, ways = np.random.default_rng(5), set()
        for number in range(300):
            room, low, high = random_room(dice)
            estimate = dice.uniform((0.1, 0.1, 0.1), np.array(room.size) - 0.1)
            rings = np.array([c.ring for c in on_tops(room, estimate) + on_walls(room, estimate)])
            used = [int(i) for i in dice.permutation(len(rings))[:dice.integers(0, 6)]]
            far = np.full(len(rings), 9.0)
            near = np.min([far] + [np.linalg.norm(rings - rings[i], axis=1) for i in used], axis=0)
            usable = (near >= SAME_PLACE) | np.isin(np.arange(len(rings)), used)
            index, level, seen = rule["pick"](rings, usable, np.zeros(len(rings), bool), estimate, used, used[2:],
                                              low, high)
            ours = candidates(room, estimate, [rings[i] for i in used])
            with self.subTest(number=number):
                self.assertEqual(bool(ours), index >= 0)
                if ours:
                    np.testing.assert_allclose(ours[0].ring, rings[index])
            ways.add((level, seen > 0))
        self.assertLessEqual({(0, True), (0, False), (1, True), (2, True)}, ways)       # every branch has been taken

    def test_the_same_places_on_a_top(self):
        along = functions_of("real_spots.py", "along")
        dice = np.random.default_rng(6)
        for _ in range(100):
            x0, y0, length, width = dice.uniform((0.5, 0.5, 0.26, 0.26), (3, 3, 4, 4))
            room = Room("lodging", (9, 9, 2.6), (top(x0, x0 + length, y0, y0 + width, 0.7),))
            expected = [(x, y) for x in along["along"](x0, x0 + length, along["F_INSET"], along["F_PITCH"])
                        for y in along["along"](y0, y0 + width, along["F_INSET"], along["F_PITCH"])]
            found = [c.place[:2] for c in on_tops(room, (1, 1, 1))]
            np.testing.assert_allclose(sorted(found), sorted(expected), atol=1e-9)

    def test_the_same_numbers(self):
        rule, spots = functions_of("run_move_closer_real_spots.py"), functions_of("real_spots.py")
        for (moved, close), stop in (((0.31, 2), False), ((0.3, 2), True), ((0.1, 1), False), ((0.9, 4), True),
                                     ((0.9, 3), False)):
            with self.subTest(moved=moved, close=close):
                in_simulation = close >= rule["STOP_MAX"] or close >= rule["STOP_MIN"] and moved <= rule["STOP_MOVE"]
                self.assertEqual((finished(2 + close, moved), in_simulation), (stop, stop))
        self.assertEqual(spots["RING_H"], RING_HEIGHT)


class Places(unittest.TestCase):
    def test_only_tops_that_can_carry_the_receiver(self):
        size = (5, 5, 2.4)
        for corners, count in ((top(1, 1.6, 1, 1.6, 0.75), 1), (top(1, 1.6, 1, 1.6, 0.29), 0),
                               (top(1, 1.6, 1, 1.6, 2.01), 0), (top(1, 1.24, 1, 1.24, 0.75), 0),
                               (top(1, 1.25, 1, 1.15, 0.75), 1), (top(1, 3, 1, 1.4, 0.75), 2),
                               (top(0, 0.3, 1, 1.6, 0.75), 0)):
            with self.subTest(corners=corners.tolist()):
                self.assertEqual(len(on_tops(Room("lodging", size, (corners,)), (3, 3, 1))), count)

    def test_a_turned_top_and_one_that_is_not_a_rectangle(self):
        c, s = np.cos(0.5), np.sin(0.5)
        turned = top(-1, 1, -0.3, 0.3, 0) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + (2.5, 2.5, 0.75)
        places = on_tops(Room("lodging", (5, 5, 2.4), (turned,)), (3, 3, 1))
        self.assertEqual(len(places), 2)
        self.assertAlmostEqual(np.linalg.norm(np.subtract(places[0].ring, places[1].ring)), 0.9)
        corner_desk = np.array([[1, 1], [3, 1], [3, 1.5], [1.5, 1.5], [1.5, 3], [1, 3]])
        desk = np.column_stack([corner_desk, np.full(6, 0.72)])
        for place in on_tops(Room("lodging", (5, 5, 2.4), (desk,)), (3, 3, 1)):
            x, y, _ = place.place
            self.assertTrue(1 <= x <= 3 and 1 <= y <= 1.5 or 1 <= x <= 1.5 and 1 <= y <= 3, place)

    def test_the_front_faces_the_estimate_or_away_from_the_wall(self):
        room = Room("lodging", (5, 5, 2.4), (top(1, 1.6, 1, 1.6, 0.75),), ((0.0, 3.0, 1.2, 0.0),))
        on_top, on_wall = on_tops(room, (1.3, 4, 2))[0], on_walls(room, (1.3, 4, 2))[0]
        self.assertAlmostEqual(on_top.yaw, 90.0)
        np.testing.assert_allclose(on_top.ring, (1.3, 1.3, 0.75 + RING_HEIGHT))
        self.assertEqual((on_wall.yaw, on_wall.place), (0.0, (0.0, 3.0, 1.2)))
        np.testing.assert_allclose(on_wall.ring, (0.175, 3.0, 1.2))

    def test_no_places_at_all(self):
        self.assertEqual(candidates(Room("toilet", (3, 3, 2.4)), (1, 1, 1), []), [])

    def test_faces_that_hide(self):
        wall = np.array([[2, 0, 0], [2, 2, 0], [2, 2, 2], [2, 0, 2.0]])
        for start, end, free in (((1, 1, 1), (3, 1, 1), False), ((1, 1, 1), (3, 5, 1), True),
                                 ((1, 1, 1), (1.5, 1, 1), True), ((1, 1, 1), (2.2, 1, 1), True),
                                 ((2, 0.5, 1), (2, 5, 1), True), ((1, 1, 2.5), (3, 1, 2.5), True)):
            with self.subTest(start=start, end=end):
                self.assertEqual(sees(start, end, [wall]), free)
                self.assertEqual(sees(start, end, [wall[::-1]]), free)


if __name__ == "__main__":
    unittest.main()
