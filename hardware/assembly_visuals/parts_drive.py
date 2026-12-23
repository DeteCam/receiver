"""The parts that move and hold the receiver: worm gearbox, its shaft, the NEMA17 motor, rubber feet and suction cups.
See parts_common.py for what a Body is."""
import math

import numpy as np

from parts_common import CAST, HOLE, O, P, PIN, RUBBER, SILVER, STEEL, X, ZP, Body, Face, frame, loft, screw_slot
from shapes import box, lathe, plate, quad_face, rounded, soft_box, unit, wall_face, with_photo


UP = ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0))        # frame for things along y: their x is world z, their y is world x, their z is world y


def octagon(h, c):
    return [(-h, -h + c), (-h + c, -h), (h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c)]


def gearbox():
    """The 5840 worm gearbox: die-cast body with its photo on the sides, the six flat bosses, the round boss of the shaft."""
    b, at = Body(), frame((0.0, 0.0, 0.0), *UP)
    y0, y1 = P.GB_PLANE + P.GB_PAD, P.GB_PLANE + P.GB_PAD + P.GB_BODY
    zb, zt = P.GB_BOT, P.GB_TOP
    b.put(loft(rounded(zb, zt, -20.0, 20.0, 3.0, 5), lambda d: rounded(zb + d, zt - d, -20.0 + d, 20.0 - d, 3.0 - d, 5), y0, y1, 0.6, "cast", CAST), at)
    e = 0.03
    Face("11_감속기_축쪽면.jpg", (-20, y0 - e, zb), (-20, y0 - e, zt), (20, y0 - e, zb)).sheet(b, r=3.4)
    Face("11_감속기_옆면.jpg", (20, y1 + e, zt), (-20, y1 + e, zt), (20, y1 + e, zb)).sheet(b, r=3.4)
    for s, pic in ((-1.0, "11_감속기_스티커면.jpg"), (1.0, "11_감속기_옆면.jpg")):       # the two long sides, up to their round edges
        x, ya, yb = s * (20.0 + e), (y1 if s < 0 else y0), (y0 if s < 0 else y1)
        f = Face(pic, (x, ya, zt), (x, yb, zt), (x, ya, zb))
        q = [f.at(0.7, 3.0), f.at(f.w - 0.7, 3.0), f.at(f.w - 0.7, f.h - 3.0), f.at(0.7, f.h - 3.0)]
        b.photo(pic, with_photo(quad_face(q), f.corners()))
    out = (0.0, -1.0, 0.0)
    for x, z in GB_M6:                                     # four flat bosses with the M6 holes, one of them drawn out
        b.add("cast", CAST, lathe((x, y0, z), out, [(0.0, 4.6), (0.3, 4.05), (1.75, 3.95), (2.0, 3.65), (2.0, 2.6)], n=28, ends=False))
        b.add("metal", (0.35, 0.35, 0.36), lathe((x, y0, z), out, [(2.0, 2.62), (1.6, 2.45), (-2.0, 2.45)], n=20, ends=False))
        b.add("matte", HOLE, lathe((x, y0, z), out, [(0.2, 2.5), (0.2, 0.02)], n=20, ends=False))
    x, z = GB_M6[0]
    d = unit((5.0, 0.0, 4.2))
    b.put(Body().add("cast", CAST, plate([(0.0, -3.95)] + [(6.5 + 3.95 * math.sin(a), -3.95 * math.cos(a)) for a in np.radians(np.linspace(0, 180, 13))]
                                         + [(0.0, 3.95)] + [(3.95 * math.cos(a), 3.95 * math.sin(a)) for a in np.radians(np.linspace(80, -80, 9))], [], 0.0, 1.9)),
          frame((x, y0, z), d, out))
    for x in (-6.1, 6.1):
        b.add("cast", CAST, lathe((x, y0, ZP - 15.3), out, [(0.0, 4.6), (0.3, 4.05), (1.75, 3.95), (2.0, 3.6), (1.85, 2.9), (1.85, 0.02)], n=28, ends=False))
    b.add("cast", CAST, lathe((0.0, y0, ZP), out, [(0.0, 9.9), (0.3, P.GB_HUB_R), (4.2, P.GB_HUB_R - 0.05), (4.5, P.GB_HUB_R - 0.4), (4.5, 6.4), (3.9, 6.2),
                                                   (3.9, 3.9)], n=48, ends=False))
    for x in (-17.2, 17.2):                                # the four screws of the lid
        for z in (ZP + 17.3, ZP - 34.9):
            b.put(screw_slot(frame((x, y0, z), X, out), 2.1))
    return b


GB_M6 = ((-13.85, ZP - 28.65), (13.85, ZP - 28.65), (-13.85, ZP + 11.05), (13.85, ZP + 11.05))


def dshaft():
    """The 8 mm output shaft with its flat toward +z (15 mm from the round boss, the flat 13 mm long)."""
    y0, y1 = P.GB_SHAFT_END, P.GB_PLANE - P.GB_HUB + 0.5
    out = [(min(4.0 * math.cos(a), 3.0), 4.0 * math.sin(a)) for a in np.radians(np.arange(0.0, 360.0, 7.5))]
    b = Body().add("metal", STEEL, lathe((0.0, y1, ZP), (0, -1, 0), [(0.0, 4.0), (y1 - y0 - 13.0, 4.0)], n=36))
    return b.put(Body().add("metal", STEEL, plate(out, [], y0, y0 + 13.0)), frame((0.0, 0.0, ZP), *UP))


def motor():
    """The NEMA 17 motor under the gearbox: black laminated core with its label, white 6-pin socket on the side away from
    the room (-x); the two black end caps are motor_caps()."""
    b, zb, zt = Body(), P.MOTOR_BOT, P.GB_BOT
    c0, c1, n = zb + 9.5, zt - 9.0, 28
    core, at = octagon(20.75, 4.4), ((np.eye(3)), np.array([0.0, P.MOTOR_Y, 0.0]))
    q = Body()
    for i in range(n):                                     # the sheets of the core, drawn as fine bands of two tones
        za, zz = c0 + (c1 - c0) * i / n, c0 + (c1 - c0) * (i + 1) / n
        q.add("plastic", (0.075, 0.075, 0.08) if i % 2 else (0.125, 0.125, 0.13), wall_face(core, [], za, zz))
    b.put(q, at)
    y = P.MOTOR_Y - 21.0
    Face("11_모터_라벨.jpg", (-7.6, y - 0.03, zt - 38.7), (-7.6, y - 0.03, zt - 7.7), (12.9, y - 0.03, zt - 38.7)).sheet(b, r=1.4)
    white = (0.90, 0.90, 0.87)
    z0, z1, ym = zb + 1.7, zb + 8.6, P.MOTOR_Y
    b.add("plastic", white, soft_box(-24.4, -20.5, ym - 7.6, ym + 7.6, z0 - 0.3, z1 + 0.2, 0.3))
    b.add("matte", (0.42, 0.42, 0.40), box(-24.44, -24.38, ym - 6.7, ym + 6.7, z0 + 0.7, z1 - 0.7))
    b.add("metal", PIN, *[box(-24.6, -23.0, ym - 5.0 + 2.0 * i - 0.25, ym - 5.0 + 2.0 * i + 0.25, (z0 + z1) / 2 - 0.25, (z0 + z1) / 2 + 0.25) for i in range(6)])
    return b


def motor_caps():
    b, at = Body(), (np.eye(3), np.array([0.0, P.MOTOR_Y, 0.0]))
    o = octagon(21.0, 4.8)
    k = lambda d: [(x * (21.0 - d) / 21.0, y * (21.0 - d) / 21.0) for (x, y) in o]
    zb, zt = P.MOTOR_BOT, P.GB_BOT
    b.put(loft(o, k, zb, zb + 9.6, 0.5, "plastic", (0.10, 0.10, 0.105), 2), at)
    b.put(loft(o, k, zt - 9.1, zt - 0.02, 0.5, "plastic", (0.10, 0.10, 0.105), 2), at)
    for s in (-1, 1):                                      # the long screws of the motor show at its bottom
        for t in (-1, 1):
            b.put(screw_slot(frame((s * 15.5, P.MOTOR_Y + t * 15.5, zb), X, (0, 0, -1)), 2.6))
    return b


def feet():
    """Rubber feet 18 x 10 mm, a little narrower below, with the hollow for the screw."""
    b = Body()
    for x, y in P.FEET:
        b.add("matte", RUBBER, lathe((x, y, P.PL_Z0), (0, 0, -1), [(0.0, 8.2), (0.4, 9.0), (8.8, 8.0), (10.0, 6.9), (10.0, 4.6), (9.6, 4.2), (5.0, 4.0), (5.0, 1.6)],
                                     n=36, ends=False))
        b.add("metal", SILVER, lathe((x, y, P.PL_Z0), (0, 0, -1), [(5.02, 3.9), (5.02, 1.7)], n=24, ends=False))
    return b


def suction_cup():
    """Suction cup, 65 mm, with its M6 post and the lever pressed down: x away from the wall, origin on the wall under the post."""
    b, c = Body(), (0.0, 0.0, -19.0)                       # the dome is off to the side of the post, as on the photos
    black = (0.05, 0.05, 0.055)
    b.add("plastic", (0.50, 0.52, 0.53), lathe(c, X, [(0.0, 31.5), (0.2, 33.0), (1.3, 33.0), (1.7, 31.8)], n=56, ends=False))
    b.add("glossy", black, lathe(c, X, [(1.2, 32.0), (2.4, 31.6), (4.0, 30.2), (7.5, 26.5), (11.0, 21.0), (14.0, 14.5), (15.6, 9.0), (16.2, 0.0)], n=56, ends=False, angle=60.0))
    b.add("plastic", black, lathe(O, X, [(3.0, 9.2), (9.0, 8.4), (27.2, 7.9), (28.0, 7.2), (28.0, 4.9)], n=36, ends=False))
    b.add("metal", SILVER, lathe(O, X, [(27.9, 4.95), (27.9, 3.2), (27.4, 2.6), (14.0, 2.6)], n=30, ends=False))
    b.add("matte", HOLE, lathe(O, X, [(16.0, 2.65), (16.0, 0.02)], n=20, ends=False))
    b.add("plastic", black, *[soft_box(13.5, 24.0, s * 4.6 - 1.3, s * 4.6 + 1.3, -24.5, -13.5, 0.5) for s in (-1, 1)],
          soft_box(17.5, 23.0, -3.1, 3.1, -26.0, -14.5, 0.8), soft_box(19.0, 23.0, -5.2, 5.2, -51.0, -24.5, 0.9),
          *[soft_box(22.7, 23.8, -4.6, 4.6, z, z + 1.1, 0.25) for z in np.arange(-49.0, -31.0, 2.6)])
    b.add("metal", STEEL, lathe((20.5, -6.2, -19.0), (0, 1, 0), [(0.0, 1.2), (12.4, 1.2)], n=12))
    return b
