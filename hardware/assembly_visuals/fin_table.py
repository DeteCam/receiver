"""The fins lying on the table while their film antennas are stuck on (steps A3 and B1, draw_film_directions.py): one fin of each
kind with its smooth face up and its tail toward the reader, the place of the film, the film with its rolled-up cable, the way the
cable leaves, and two wrong ones.  prop_pockets_up (B3) shows the hollow side of the slots, where the films go.
The directions come from the CAD: printed_parts.fin (faces, ears, cuts), export_stl (that face is on top in the print, ironed)."""
import math

import numpy as np

from parts_common import BLACK, GOLD, P, Body
from parts_radio import film_lead, film_on_fin
from scene_items import SCENE, add, add_body
from scene_style import pla
from shapes import box, cyl, merge, moved, plate, smooth_pts, tube

GREEN, RED, DOT = (0.10, 0.60, 0.25), (0.85, 0.12, 0.10), (0.66, 0.68, 0.71)
KINDS = {"up": (0, -50.0), "lo": (1, -14.0), "mid": (16, 60.0)}          # kind -> (one fin of it, its x on the table)
FACE_UP = {0: np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]), 1: np.array([[-1.0, 0, 0], [0, 0, 1], [0, 1, 0]]),
           16: np.array([[0.0, 1, 0], [0, 0, 1], [1, 0, 0]])}            # smooth face to +z, tail to -y; the ear: right, left, right
MID = {0: (59.5, 0.0, 0.0), 1: (59.5, 0.0, 0.0), 16: (0.0, 0.0, 0.0)}   # the middle of the film in the coordinates of the fin
SIDE = {0: -1.0, 1: 1.0, 16: -1.0}                                       # the cable leaves to the left or to the right
BAD_EAR, BAD_FACE = -14.0, 36.0                                          # x of the two wrong ones
Z_TABLE = -0.9 + 0.57                                                    # a cable that lies on the table
TABLE = [f"prop_{w}_{n}" for n in KINDS for w in ("fin", "film", "spot", "way")]
WRONG = ["prop_bad_ear", "prop_bad_ear_film", "prop_bad_face", "prop_bad_face_film", "prop_cross_ear", "prop_cross_face"]
ALL = TABLE + WRONG + ["prop_ok_up"]


def own_shape(k):
    """Fin k in its own coordinates (printed_parts.place_ring undone)."""
    pd = SCENE[f"H10_fin_{k:02d}"].pd
    return pd if k == 16 else moved(pd, ("z", -22.5 * k), ("t", 0.0, 0.0, -P.tier_z(k)), ("x", P.slant(k)))


def seat(k, x, turn=None):
    """(turn, shift) that lays fin k on the table with the middle of its film at (x, 0)."""
    r = FACE_UP[k] if turn is None else turn
    return r, np.array([x, 0.0, 0.0]) - r @ np.asarray(MID[k], float)


def laid(pd, at):
    """A mesh put on the table at (turn, shift)."""
    import vtk
    m = vtk.vtkMatrix4x4()
    for i in range(3):
        for j in range(3):
            m.SetElement(i, j, float(at[0][i][j]))
        m.SetElement(i, 3, float(at[1][i]))
    t, f = vtk.vtkTransform(), vtk.vtkTransformPolyDataFilter()
    t.SetMatrix(m)
    f.SetTransform(t)
    f.SetInputData(pd)
    f.Update()
    return f.GetOutput()


def cable(start, way):
    """The rest of the 300 mm cable, rolled up beside the fin, with its U.FL plug (start: end of the stub, way: -1 left, 1 right)."""
    a, b, turns = 8.5, 18.0, 2.75
    cx = start[0] + way * (a + 3.5)
    roll = []
    for i in range(int(turns * 24) + 1):
        th, f = 2.0 * math.pi * i / 24.0, 1.0 - 0.05 * i / 24.0
        roll.append((cx - way * a * f * math.cos(th), start[1] - 2.0 - b * f * math.sin(th), Z_TABLE + 0.35 * i / 24.0))
    end = np.array([cx - way * 1.0, start[1] - 2.0 + 9.0, Z_TABLE + 0.9])
    pts = [tuple(start), (start[0] + way * 1.6, start[1] - 0.3, start[2] - 0.8)] + roll[1:] + [tuple(end)]
    q = smooth_pts(np.array(pts), 0.6)[0]
    d = (q[-1] - q[-4]) / np.linalg.norm(q[-1] - q[-4])
    c = Body().add("plastic", BLACK, tube(q, 0.565))
    c.add("metal", GOLD, cyl(q[-1] - 0.5 * d, q[-1] + 2.6 * d, 0.75, 16), cyl(q[-1] + 3.4 * d - [0, 0, 0.7], q[-1] + 3.4 * d + [0, 0, 0.5], 1.4, 24))
    return c


def with_film(k, at, way, turn_film=False, on=None):
    """The film on fin k (on: another kind's film place) lying at at, with its cable."""
    f = film_on_fin(k if on is None else on)[0]
    lead = film_lead(k if on is None else on)
    if turn_film:                                                        # half a turn about the middle of the film, in its face
        half, m = np.diag([-1.0, 1.0, -1.0]), np.array(MID[k])
        f, lead = Body().put(f, (half, m - half @ m)), half @ lead + m - half @ m
    b = Body().put(f, at)
    return b.put(cable(at[0] @ lead + at[1], way))


def flat_arrow(x, y, z, way, long=15.0):
    """A flat arrow in the table plane that starts at x and points left (-1) or right (1)."""
    pts = [(0, -1.5), (long - 6.0, -1.5), (long - 6.0, -4.0), (long, 0), (long - 6.0, 4.0), (long - 6.0, 1.5), (0, 1.5)]
    pts = [(x + way * u, y + v) for u, v in pts]
    return plate(pts if way > 0 else pts[::-1], [], z, z + 0.6)


def cross(x, y, z, s=5.5):
    """A red x."""
    w = 1.3
    bar = box(-s, s, -w, w, 0.0, 0.8)
    return merge(moved(bar, ("z", 45.0), ("t", x, y, z)), moved(bar, ("z", -45.0), ("t", x, y, z)))


def circle(x, y, z, r=5.5):
    """A green ring."""
    a = np.linspace(0.0, 2.0 * math.pi, 49)
    return tube(np.stack([x + r * np.cos(a), y + r * np.sin(a), np.full_like(a, z)], 1), 0.9)


def frame_of(x, z):
    """The outline of the place of the film: 9 x 35 mm."""
    g = 0.45
    return merge(box(x - 4.5 - g, x + 4.5 + g, 17.5, 17.5 + g, z, z + 0.25), box(x - 4.5 - g, x + 4.5 + g, -17.5 - g, -17.5, z, z + 0.25),
                 box(x - 4.5 - g, x - 4.5, -17.5, 17.5, z, z + 0.25), box(x + 4.5, x + 4.5 + g, -17.5, 17.5, z, z + 0.25))


def rough(x):
    """The dots on the face that lay on the textured plate (only drawn on the wrong one, so that the two faces look different)."""
    ds = []
    for i in range(9):
        for j in range(31):
            u, v = x - 6.7 + 1.65 * i + (0.8 if j % 2 else 0.0), -29.0 + 1.6 * j
            if u < x + 7.0 and not (abs(u - x) < 5.2 and abs(v) < 18.2) and math.hypot(u - x, v + 26.0) > 2.2:
                ds.append(cyl((u, v, 0.9), (u, v, 0.97), 0.38, 8))
    return merge(*ds)


def fin_table():
    white = pla("H10_fin_00")
    for n, (k, x) in KINDS.items():
        at = seat(k, x)
        add(f"prop_fin_{n}", laid(own_shape(k), at), white, look="matte")
        add_body(f"prop_film_{n}", with_film(k, at, SIDE[k]))
        add(f"prop_spot_{n}", frame_of(x, 0.9), GREEN, look="matte")
        add(f"prop_way_{n}", flat_arrow(x + SIDE[k] * 9.0, 9.0, 5.0, SIDE[k]), GREEN, look="matte")
    at = seat(0, BAD_EAR)                                                 # wrong 1: the film half a turn round, its cable crosses the ear
    add("prop_bad_ear", laid(own_shape(0), at), white, look="matte")
    add_body("prop_bad_ear_film", with_film(0, at, 1.0, turn_film=True))
    at = seat(0, BAD_FACE, FACE_UP[1])                                    # wrong 2: the film on the rough face
    b = Body().add("matte", white, laid(own_shape(0), at)).add("matte", DOT, rough(BAD_FACE))
    add_body("prop_bad_face", b)
    add_body("prop_bad_face_film", with_film(0, at, 1.0, on=1))
    add("prop_cross_ear", cross(BAD_EAR, 28.0, 1.0), RED, look="matte")
    add("prop_cross_face", cross(BAD_FACE, 28.0, 1.0), RED, look="matte")
    add("prop_ok_up", circle(KINDS["up"][1], 28.0, 1.0), GREEN, look="matte")
    spots = [moved(box(55.0, 65.0, -4.6, -2.5, 39.02, 39.3), ("z", 22.5 * k)) for k in range(0, 16, 2)]
    add("prop_pockets_up", merge(*spots), GREEN, look="matte")
