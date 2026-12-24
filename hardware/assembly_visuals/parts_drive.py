"""The parts that move and hold the receiver: worm gearbox, its shaft, the NEMA17 motor, rubber feet and suction cups.
See parts_common.py for what a Body is."""
import math

import numpy as np

from parts_common import CAST, HOLE, O, P, PIN, RUBBER, SILVER, STEEL, X, ZP, Body, Face, frame, loft, screw_slot
from shapes import box, lathe, plate, quad_face, rounded, soft_box, sphere, unit, wall_face, with_photo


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


# the lever suction cup, read from the seller photos (+-2 mm): x away from the wall, origin on the wall under the M6 post
CUP_C = (0.0, 0.0, -P.CUP_PIN)                         # the middle of the cup is beside the post
PIN_UP, PIN_LOCKED = 24.5, 29.0                        # height of the lever pin over the wall: lever up, lever pressed down
CUP_BLACK = (0.05, 0.05, 0.055)


def suction_cup():
    """The suction cup without its lever: clear rubber disc with a tab, black dome, M6 post at its side, and the stem in the
    middle that the lever pulls."""
    b, black = Body(), CUP_BLACK
    clear = (0.78, 0.83, 0.86)
    b.add("clear", clear, lathe(CUP_C, X, [(0.0, 31.5), (0.4, 33.0), (1.8, 33.0), (2.4, 31.8)], n=56))
    b.add("clear", clear, soft_box(0.3, 2.1, -2.6, 2.6, -P.CUP_PIN - 38.5, -P.CUP_PIN - 32.0, 0.4),
          sphere((2.6, 0.0, -P.CUP_PIN - 40.6), 3.1, 18))
    b.add("glossy", black, lathe(CUP_C, X, [(1.6, 30.6), (2.2, 31.8), (4.3, 31.8), (5.0, 31.1), (5.0, 29.2)], n=56, ends=False))
    top, rise = 17.5, 12.5                                 # the dome: a cap of a ball
    ball = (29.4 ** 2 + rise ** 2) / (2.0 * rise)
    cap = [(top - ball + math.sqrt(ball ** 2 - r * r), r) for r in np.linspace(29.4, 0.0, 12)]
    b.add("glossy", black, lathe(CUP_C, X, cap, n=56, ends=False, angle=60.0))
    h = P.CUP_POST_H
    b.add("plastic", black, lathe(O, X, [(3.0, 11.2), (10.0, 10.7), (h - 2.9, 10.3), (h - 2.8, 9.9), (h - 2.4, 9.9), (h - 2.3, 10.3),
                                         (h - 0.6, 10.3), (h, 9.7), (h, 4.8), (h - 1.4, 4.7)], n=40, ends=False))
    b.add("metal", SILVER, lathe(O, X, [(h - 1.3, 4.7), (h - 1.3, 3.3)], n=30, ends=False),
          lathe(O, X, [(h - 1.3 - 0.5 * i, 3.3 if i % 2 else 2.7) for i in range(26)], n=30, ends=False, angle=70.0))
    b.add("matte", HOLE, lathe(O, X, [(h - 13.8, 3.3), (h - 13.8, 0.02)], n=20, ends=False))
    b.add("plastic", black, soft_box(14.0, PIN_LOCKED + 2.6, -3.1, 3.1, -P.CUP_PIN - 4.2, -P.CUP_PIN + 4.2, 1.2))
    return b


def cup_lever():
    """The lever of the suction cup, pressed down.  Its two cheeks are the cam that rests on the dome; turned a quarter about its
    pin it stands up (assembly_play.py, op "lever").  Outlines in (along the handle, toward the post) from the pin."""
    q, black = Body(), CUP_BLACK
    cheek = [(-5.6, -10.8), (-3.8, -12.6), (12.0, -12.6), (12.0, -5.0), (9.0, 4.4), (6.2, 7.0), (-2.6, 7.0), (-5.6, 4.0)]
    q.add("plastic", black, plate(cheek, [], 3.4, 6.5), plate(cheek, [], -6.5, -3.4))
    under = [(2.0, -12.6), (12.0, -13.2), (22.0, -13.6), (32.0, -13.2), (37.8, -12.0), (39.2, -10.8)]
    over = [(38.6, -9.4), (32.0, -9.8), (24.0, -9.4), (16.0, -8.0), (10.0, -5.4), (6.5, -4.2), (2.0, -4.2)]
    q.add("plastic", black, plate(under + over, [], -6.5, 6.5))
    u, w = np.array(over[::-1]).T
    for s in np.arange(16.5, 37.0, 3.0):                   # the ridges for the thumb
        t = float(np.interp(s, u, w))
        q.add("plastic", black, soft_box(s - 0.6, s + 0.6, t - 0.5, t + 0.6, -5.2, 5.2, 0.25))
    q.add("metal", STEEL, lathe(O, (0, 0, 1), [(-6.9, 1.2), (-6.7, 1.5), (6.7, 1.5), (6.9, 1.2)], n=16))
    return Body().put(q, frame((PIN_LOCKED, 0.0, -P.CUP_PIN), (0, 0, -1), (0, -1, 0)))
