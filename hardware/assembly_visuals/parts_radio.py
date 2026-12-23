"""The radio parts: Wilkinson splitters, SP16T switch, SMA to U.FL adapters, attenuators, jumper plugs and the film antennas.
See parts_common.py for what a Body is."""
import math

import numpy as np

from parts_common import (BLACK, CREAM, FLOOR, GOLD, P, PIN, SILVER, X, XH_AXIS, XH_D, XH_H, XH_IN, XH_W, XH_Y, Z_SHELF, angle_plug, attenuator,
                          board, Body, edge_jack, Face, frame, header, pins, sp_pin, sp_ports, ufl_adapter)
from shapes import box, rounded, wall_face


def splitter(i):
    """Wilkinson splitter 1 or 2 (i = 0, 1) in its rails under the lid: the side with the traces looks down into the box."""
    b, t, zm = Body(), P.SPLIT_T, P.SPLIT_MID
    (y0, y1), (x0, x1) = P.SPLIT_Y[i], P.SPLIT_XS[i]
    z0, z1 = zm - t / 2.0, zm + t / 2.0
    low = Face("03_윌킨슨_2분배기_선로면.jpg", (x0, y0, z0), (x1, y0, z0), (x0, y1, z0))
    top = Face("03_윌킨슨_2분배기_구리면.jpg", (x1, y0, z1), (x0, y0, z1), (x1, y1, z1))
    board(b, (x0, x1, y0, y1), z0, z1, [(x0 + 61.7, y0 + v, 1.55) for v in (3.4, 32.4)], 0.0, (0.93, 0.90, 0.74), top, low)
    down = (0.0, 0.0, -1.0)
    for x, y, d in ((x1, (y0 + y1) / 2.0, 1.0), (x0, y0 + P.SPLIT_PORT, -1.0), (x0, y1 - P.SPLIT_PORT, -1.0)):
        b.put(edge_jack(SILVER, t), frame((x, y, zm), (d, 0.0, 0.0), down))
    return b


def wilk1_adp():
    (y0, y1), (_, x1) = P.SPLIT_Y[0], P.SPLIT_XS[0]
    return Body().put(ufl_adapter(), frame((x1, (y0 + y1) / 2.0, P.SPLIT_MID), (1.0, 0.0, 0.0)))


SP_SCREWS = ((3.0, 2.9), (57.0, 2.9), (3.0, 97.1), (57.0, 97.1), (2.4, 27.5), (2.3, 72.6), (47.3, 27.7), (47.5, 72.4))


def sp16t():
    """The SP16T switch board with its control header, its power socket and its three switch chips."""
    b, z0, z1 = Body(), Z_SHELF, Z_SHELF + 1.6
    (x0, x1), y = P.SP_X, P.SP_Y
    top = Face("02_SP16T_윗면.jpg", (x1, -y, z1), (x0, -y, z1), (x1, y, z1))
    low = Face("02_SP16T_밑면.jpg", (x1, -y, z0), (x1, y, z0), (x0, -y, z0))
    board(b, (x0, x1, -y, y), z0, z1, [(x1 - u, v - y, 1.6) for (u, v) in SP_SCREWS], 0.0, (0.20, 0.42, 0.28), top, low)
    header(b, [sp_pin(r, s)[:2] for r in range(1, 9) for s in "LR"], z1, "black")
    for u, v in ((31.0, 24.3), (18.0, 49.8), (31.0, 76.5)):
        top.raised(b, u - 2.0, u + 2.0, v - 2.0, v + 2.0, 0.85, BLACK)
    d, w, h, t = XH_D, XH_W / 2.0, XH_H, 0.8               # the XH socket: x out of its mouth, y across, z up from the board
    xh = Body().add("plastic", CREAM, box(-d, 0, -w, w, 0, 0.9), box(-d, 0, -w, -w + t, 0.85, h), box(-d, 0, w - t, w, 0.85, h),
                    box(-d, -d + 1.5, -w + 0.1, w - 0.1, 0.85, h - 0.05), box(-d + 0.1, 0, -w + 0.1, -1.5, h - t, h - 0.02),
                    box(-d + 0.1, 0, 1.5, w - 0.1, h - t, h - 0.02), box(-d + 0.1, -d + 2.6, -1.6, 1.6, h - t, h - 0.02))
    xh.add("matte", (0.50, 0.47, 0.38), box(-d + 1.5, -d + 1.55, -w + t, w - t, 0.9, h - t))
    xh.add("metal", PIN, *[box(-d + 1.2, -1.3, s * 1.25 - 0.32, s * 1.25 + 0.32, XH_AXIS - 0.32, XH_AXIS + 0.32) for s in (-1, 1)])
    return b.put(xh, frame((x1 - XH_IN, XH_Y, z1), X))


def sp_jack_frames():
    """Where the 16 element jacks of the SP16T are (as frame()), x out of the board."""
    return [frame((p[0], p[1], P.SP_ZM), (d[0], d[1], 0.0)) for (p, d) in sp_ports()]


def sp16t_sma():
    b, j = Body(), edge_jack(GOLD, 1.6)
    for at in sp_jack_frames() + [frame((P.SP_X[1], 0.0, P.SP_ZM), X)]:
        b.put(j, at)
    return b


def sp_pins():
    return pins([sp_pin(r, s) for r in range(1, 9) for s in "LR"], 7.0)


def adapters():
    b, a = Body(), ufl_adapter()
    for at in sp_jack_frames():
        b.put(a, at)
    return b


def att1():
    return Body().put(attenuator(), frame((P.SP_X[1], 0.0, P.SP_ZM), X))


def att2():
    x, h, y = P.PIG_B
    return Body().put(attenuator(), frame((x, y + P.SMA_JACK[1], FLOOR + h), (0.0, -1.0, 0.0)))


def jumper_plugs(names):
    """The right-angle plugs of the SMA jumpers with these names (P.rf_plugs: J1a .. J4b)."""
    b, a, at = Body(), angle_plug(), P.rf_plugs()
    for n in names:
        m, u, h = at[n]
        b.put(a, frame(m, u, h))
    return b


def film(k):
    """Film antenna k: 35 x 9 mm on the face of its fin that looks up (upper fins -t, lower fins +t, the centre one +x)."""
    if k == 16:
        c, n = [(1.1, 4.5, 17.5), (1.1, 4.5, -17.5), (1.1, -4.5, 17.5)], (0.2, 0.0, 0.0)
    elif k % 2 == 0:
        c, n = [(64.5, -1.1, 17.5), (64.5, -1.1, -17.5), (55.5, -1.1, 17.5)], (0.0, -0.2, 0.0)
    else:
        c, n = [(64.5, 1.1, -17.5), (64.5, 1.1, 17.5), (55.5, 1.1, -17.5)], (0.0, 0.2, 0.0)
    b, f = Body(), Face("16_필름안테나.jpg", *c)
    f.sheet(b, r=1.0)
    b.put(Body().add("plastic", (0.06, 0.06, 0.06), wall_face(rounded(0, f.w, -f.h, 0, 1.0), [], -0.2, 0.0)), f.place())
    if k == 16:
        return b
    a, s = math.radians(22.5 * k), math.radians(-P.slant(k))
    turn = np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])
    lean = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(s), -math.sin(s)], [0.0, math.sin(s), math.cos(s)]])
    return Body().put(b, (turn @ lean, np.array([0.0, 0.0, P.tier_z(k)])))
