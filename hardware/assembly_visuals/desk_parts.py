"""What lies on the desk in the bench tests and is not in the receiver: the M.2 adapter in its full length with the AX210 by
itself, its antennas, the memory card, plugs, books, a laptop, a router and a camera.  The boards are those of parts_boards.py
in their place in the receiver, and the desk (Z_DESK) is under them.  See parts_common.py for what a Body is.  The sizes of
what was not bought for the project are only roughly right."""
import math

import numpy as np

from parts_boards import SILVER, thread
from parts_common import (BLACK, CREAM, CX0, CY1, DARK, EDGE_GREEN, FLOOR, GOLD, HOLE, NYLON, O, P, X, Z, Z_CARRIER, Z_CTOP,
                          Body, Face, along_x, board, frame, hex_body, jack_mouth, lettering, pillow, relief_rings, usb_c_shell)
from shapes import box, cyl, lathe, plate, polydata, soft_box, sphere, with_normals

BOOK = 28.0                                        # the board lies on two books: their thickness
Z_DESK = Z_CARRIER - 0.6 - BOOK
ZT = FLOOR + P.M2_POST[4]                          # the underside of the adapter when it is plugged (the side with the socket)
AX1, AX0 = CX0 + P.M2_U0, CX0 + P.M2_U0 - 80.0     # its ends along x: the contacts, the far end
AY0, AY1 = CY1 - P.M2_V - P.M2_W / 2.0, CY1 - P.M2_V + P.M2_W / 2.0
CARD = (P.PIG_MHF["A"][0] - 1.8, AY1 - 0.25, ZT - 2.8)     # corner of the AX210 when it is plugged; its label looks down
PAPER = (0.93, 0.91, 0.84)
BOARD_BROWN = (0.72, 0.55, 0.36)
TAPE = (0.95, 0.78, 0.12)


def adapter():
    """The whole M-key to A-key adapter (80 mm), plugged into the socket under the carrier."""
    b = Body()
    low = Face("19_M2어댑터_자르기_전.jpg", (AX1, AY1, ZT), (AX0, AY1, ZT), (AX1, AY0, ZT))
    board(b, (AX0, AX1, AY0, AY1), ZT, ZT + 0.8, [(AX1 - u, AY1 - 11.45, r) for u, r in ((41.7, 1.7), (51.0, 1.65), (60.1, 1.5))], 0.0,
          (0.06, 0.06, 0.07), (0.055, 0.055, 0.065), low)
    low.raised(b, 8.5, 14.0, 0.4, 22.1, 3.4, (0.20, 0.23, 0.28))
    low.raised(b, 44.6, 49.1, 2.0, 6.3, 2.6, CREAM)
    b.put(Body().add("metal", SILVER, lathe(O, Z, [(0.0, 2.6), (2.0, 2.6), (2.0, 1.5), (0.0, 1.5)], n=20, ends=False)), low.place(41.7, 11.45))
    return b


def adapter_light():
    """The light on the adapter that is on when the card works."""
    return Body().add("glossy", (0.25, 1.0, 0.35), soft_box(AX1 - 48.6, AX1 - 46.0, AY1 - 20.8, AY1 - 19.4, ZT - 0.75, ZT, 0.1))


def wireless_card():
    """AX210NGW by itself, its label looking down."""
    b, (x, y, z) = Body(), CARD
    face = Face("08_AX210_윗면.jpg", (x, y, z), (x, y - 22.0, z), (x + 30.0, y, z))
    board(b, (x, x + 30.0, y - 22.0, y), z, z + 0.8, [], 0.0, EDGE_GREEN, (0.06, 0.30, 0.19), face)
    b.add("metal", GOLD, lathe((x + 0.02, y - 11.0, z - 0.02), (0, 0, 1), [(0.0, 1.9), (0.84, 1.9)], n=20, ends=False))
    face.raised(b, 0.6, 21.3, 3.7, 25.2, 1.2, SILVER, "metal")
    for u in (15.2, 19.75):
        b.put(Body().add("metal", GOLD, lathe(O, Z, [(0.0, 1.15), (0.35, 1.15), (0.35, 0.9), (0.9, 0.9), (0.9, 0.7), (0.1, 0.7)], n=18, ends=False),
                         lathe(O, Z, [(0.0, 0.2), (0.8, 0.2)], n=8)), face.place(u, 1.8))
    return b


def snap_plug(nm):
    """The small plug of an antenna cable on socket A (the 2 on the card) or B (the 1)."""
    x, y, _ = P.PIG_MHF[nm]
    return Body().add("metal", GOLD, lathe((x, y, CARD[2] - 1.15), (0, 0, 1), [(0.0, 0.9), (0.12, 1.05), (0.9, 1.05), (1.1, 0.95)], n=20),
                      cyl((x - 0.7, y, CARD[2] - 0.6), (x - 2.4, y, CARD[2] - 0.6), 0.55, 10))


SD_AT = (CX0 - 2.2, CY1 - 30.5 + 5.5, Z_CARRIER - 1.5)     # corner of the memory card in its socket; its label looks down


def memory_card():
    """microSD, 15 x 11 x 0.8 mm, as it sits in the socket under the USB-C end of the board."""
    x, y, z = SD_AT
    out = [(x, y - 11.0), (x + 15.0, y - 11.0), (x + 15.0, y - 1.3), (x + 9.6, y - 1.3), (x + 8.3, y), (x + 5.9, y), (x + 5.9, y - 0.7),
           (x + 4.9, y - 0.7), (x + 4.9, y), (x, y)]
    b = Body().add("plastic", BLACK, plate(out, [], z, z + 0.8))
    b.add("glossy", (0.80, 0.10, 0.10), box(x + 0.6, x + 5.0, y - 10.4, y - 0.9, z - 0.03, z))
    b.put(lettering("32", 3.0, NYLON), frame((x + 9.6, y - 6.2, z - 0.05), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)))
    b.add("metal", GOLD, *[box(x + 11.0, x + 14.2, y - 2.6 - 1.1 * i, y - 1.9 - 1.1 * i, z + 0.79, z + 0.83) for i in range(8)])
    return b


def card_reader():
    """The USB reader that the memory card is put into at the laptop: x out of the plug, z up."""
    b = Body().add("plastic", DARK, soft_box(-46.0, -13.0, -11.0, 11.0, -4.5, 4.5, 1.5))
    b.add("metal", SILVER, soft_box(-13.2, 0.0, -6.0, 6.0, -2.25, 2.25, 0.3))
    return b


# ---------------------------------------------------------------- antennas
BOX = (-132.0, -76.0, -212.0, -118.0, Z_DESK, Z_DESK + 46.0)       # the small box that holds the antennas up
BOX_Y, JACK_Z = (BOX[2] + BOX[3]) / 2.0, BOX[5] + 5.4
JACKS = {"A": (BOX[0] - 1.0, BOX_Y + 20.0, JACK_Z), "B": (BOX[0] - 1.0, BOX_Y - 20.0, JACK_Z)}     # where they pass the bracket
HINGE = (22.8, 0.0, 2.0)                           # of an antenna, in the frame of its socket


def bracket():
    """The slot cover that holds the two antenna sockets, 120 x 18 mm, standing at the edge of the box."""
    x, y0, y1, z0 = BOX[0] - 1.05, BOX_Y - 60.0, BOX_Y + 60.0, JACK_Z - 9.0
    hole = [[(j[1] + 3.3 * math.cos(a), j[2] + 3.3 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 21)[:-1]] for j in JACKS.values()]
    out = [(y0, z0 + 3), (y0 + 8, z0 + 3), (y0 + 10, z0), (y1, z0), (y1, z0 + 18), (y0 + 10, z0 + 18), (y0 + 8, z0 + 15), (y0, z0 + 15)]
    return Body().add("cast", (0.80, 0.80, 0.78), along_x(out, hole, x, x + 1.0), box(x, x + 11.0, y1 - 1.0, y1, z0 + 1, z0 + 17))


def bracket_jack():
    """The antenna socket through the bracket: x out of the socket, origin on the bracket; its cable leaves toward -x."""
    b = Body()
    b.add("metal", GOLD, lathe(O, X, thread(0.0, 9.0, 3.17) + [(9.4, 2.9)], n=28, ends=False), hex_body(1.0, 3.2, 4.62, 0.35), hex_body(-3.0, -1.0),
          lathe(O, X, [(-6.0, 1.75), (-2.9, 1.75)], n=16))
    b.add("plastic", BLACK, lathe(O, X, [(-15.0, 0.9), (-14.5, 1.3), (-8.0, 1.5), (-5.0, 1.7), (-4.8, 1.2)], n=16, angle=60.0))
    jack_mouth(b, 9.75, GOLD)
    return b


def antenna_foot():
    """The nut of a flat antenna on such a socket: x out of the socket, origin on the bracket."""
    b = Body().add("metal", GOLD, lathe(O, X, [(5.0, 3.6), (5.3, 4.0), (11.0, 4.0), (11.3, 3.6)], n=28))
    return b.add("plastic", BLACK, lathe(O, X, [(6.0, 4.9), (6.4, 5.3), (17.0, 5.3), (17.5, 4.9)], n=28), soft_box(17.0, 28.5, -6.0, 6.0, -6.0, 5.0, 1.6))


def antenna_stick():
    """The antenna itself, standing up from the hinge of its foot (HINGE)."""
    b = Body().add("plastic", BLACK, soft_box(17.4, 28.2, -4.6, 4.6, -2.0, 10.0, 1.6))
    return b.put(pillow(-7.5, 7.5, -3.4, 3.4, 0.0, 172.0, 2.6, 1.6, "plastic", BLACK), frame((22.8, 0.0, 7.0), (0.0, 1.0, 0.0)))


def holder_box():
    x0, x1, y0, y1, z0, z1 = BOX
    b = Body().add("matte", BOARD_BROWN, soft_box(x0, x1, y0, y1, z0, z1, 0.8))
    return b.add("matte", (0.80, 0.66, 0.46), box(x0 - 0.05, x1 + 0.05, (y0 + y1) / 2 - 9, (y0 + y1) / 2 + 9, z1 - 12, z1 + 0.1))


def ribbon(points, wide, across=(0.0, 1.0, 0.0), thick=0.25):
    """A strip of tape through the points, `wide` mm wide along `across`."""
    q, a = np.asarray(points, float), np.asarray(across, float) * wide / 2.0
    n = len(q)
    way = np.gradient(q, axis=0)
    out = np.cross(way, np.asarray(across, float))
    out = out / np.linalg.norm(out, axis=1)[:, None] * thick
    pts = np.vstack([q - a, q + a, q - a + out, q + a + out])
    faces = [f for i in range(n - 1) for f in ([i, i + 1, n + i + 1, n + i], [2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1],
                                               [i, 2 * n + i, 2 * n + i + 1, i + 1], [n + i, n + i + 1, 3 * n + i + 1, 3 * n + i])]
    return with_normals(polydata(pts, faces), 30.0)


def board_tape():
    """The strip that pulls the far end of the adapter up to the board: from the flat socket at the board's edge, round the end
    of the adapter, to its underside."""
    y, top, end = CY1 - 26.0, Z_CTOP + 2.65, AX0 - 0.3
    way = [(CX0 + 6.4, y, top), (CX0 + 0.2, y, top), (end, y, ZT + 1.0), (end, y, ZT - 0.25), (end + 11.0, y, ZT - 0.25)]
    return Body().add("glossy", TAPE, ribbon(way, 13.0))


def bracket_tapes():
    """Two strips that hold the bracket at the front of the box."""
    b, x, z = Body(), BOX[0], BOX[5]
    for y in (BOX_Y + 38.0, BOX_Y - 38.0):
        b.add("glossy", TAPE, ribbon([(x - 0.3, y, z - 26.0), (x - 0.4, y, z - 5.0), (x - 1.5, y, z - 3.2), (x - 1.5, y, z + 14.6), (x + 0.4, y, z + 15.0),
                                      (x + 1.0, y, z + 0.6), (x + 26.0, y, z + 0.3)], 12.0))
    return b


# ---------------------------------------------------------------- cables of the board
POWER_AT, LAN_AT = (CX0 - 2.3, CY1 - 10.75, Z_CTOP + 1.6), (CX0 + 87.0, CY1 - 10.3, Z_CTOP + 6.4)


def power_plug():
    """A straight USB-C plug in the power socket; its cable leaves toward -x."""
    c = Body()
    usb_c_shell(c, -0.5, 6.6)
    c.add("plastic", NYLON, soft_box(-20.0, -0.4, -6.0, 6.0, -3.2, 3.2, 1.4), relief_rings((-19.8, 0, 0), (-1, 0, 0), 2.7, 5, 1.9))
    return Body().put(c, frame(POWER_AT, X))


def lan_plug():
    """An RJ45 plug in the network socket; its cable leaves toward +x."""
    c = Body().add("clear", (0.90, 0.93, 0.96), soft_box(-1.0, 12.5, -5.85, 5.85, -4.1, 4.1, 0.4))
    c.add("metal", GOLD, *[box(8.0, 12.6, -3.57 + 1.02 * i - 0.2, -3.57 + 1.02 * i + 0.2, 3.6, 4.15) for i in range(8)])
    c.add("plastic", (0.16, 0.36, 0.70), soft_box(-15.0, -0.5, -6.0, 6.0, -4.6, 4.6, 1.2), relief_rings((-14.8, 0, 0), (-1, 0, 0), 3.6, 4, 1.9))
    return Body().put(c, frame(LAN_AT, (-1.0, 0.0, 0.0)))


def charger():
    """The 5 V, 3 A power supply: x toward its cable."""
    b = Body().add("plastic", NYLON, soft_box(-52.0, 0.0, -24.0, 24.0, 0.0, 30.0, 4.0))
    b.add("metal", SILVER, *[cyl((-52.0, y, 15.0), (-70.0, y, 15.0), 2.2) for y in (-9.5, 9.5)])
    return b.put(lettering("5V 3A", 8.0, DARK), frame((-26.0, 0.0, 30.1), (0.0, -1.0, 0.0)))


def socket_strip(x, y0, n):
    """A strip of n mains sockets on the desk, along y; the middle of socket i is at (x, y0 + 45 i)."""
    top = Z_DESK + 38.0
    b = Body().add("plastic", (0.93, 0.93, 0.92), soft_box(x - 27.0, x + 27.0, y0 - 32.0, y0 + 45.0 * n - 13.0, Z_DESK, top, 4.0))
    for i in range(n):
        o = (x, y0 + 45.0 * i, top + 0.05)
        b.add("plastic", (0.80, 0.80, 0.80), lathe(o, Z, [(0.0, 20.0), (1.2, 20.0), (1.2, 18.4), (0.0, 18.4)], n=36, ends=False))
        b.add("matte", (0.62, 0.62, 0.63), lathe(o, Z, [(0.0, 0.0), (0.1, 18.4)], n=36))
        b.add("matte", HOLE, *[lathe((x, o[1] + s, o[2] + 0.1), Z, [(0.0, 0.0), (0.05, 2.6)], n=16) for s in (-9.5, 9.5)])
    return b


def tape_roll():
    """A roll of insulating tape, lying: the origin is under its middle."""
    b = Body().add("glossy", TAPE, lathe(O, Z, [(0.0, 21.0), (0.0, 31.0), (18.0, 31.0), (18.0, 21.0)], n=48, ends=False))
    return b.add("matte", (0.82, 0.74, 0.60), lathe(O, Z, [(0.2, 20.9), (0.2, 19.0), (17.8, 19.0), (17.8, 20.9)], n=48, ends=False))


def card_screw():
    """The short round screw that holds the AX210 on the nut of the adapter; it comes from the side of the label."""
    x, y, z = AX1 - 41.7, AY1 - 11.45, CARD[2]
    return Body().add("metal", SILVER, lathe((x, y, z), (0, 0, -1), [(-3.2, 0.95), (0.0, 0.95), (0.02, 2.3), (0.7, 2.2), (1.2, 1.4)], n=24, angle=50.0)) \
        .add("matte", HOLE, box(x - 1.3, x + 1.3, y - 0.22, y + 0.22, z - 1.24, z - 1.1), box(x - 0.22, x + 0.22, y - 1.3, y + 1.3, z - 1.24, z - 1.1))


def screwdriver():
    """A small cross-head driver in the head of that screw, pointing away from the adapter."""
    x, y, z = AX1 - 41.7, AY1 - 11.45, CARD[2] - 0.9
    b = Body().add("metal", SILVER, lathe((x, y, z), (0, 0, -1), [(0.0, 0.5), (1.6, 1.5), (52.0, 1.5)], n=18))
    return b.add("plastic", (0.85, 0.22, 0.14), lathe((x, y, z), (0, 0, -1), [(48.0, 3.0), (52.0, 5.6), (60.0, 6.4), (108.0, 6.4), (116.0, 4.6)], n=10, angle=20.0))


# ---------------------------------------------------------------- the room
def person():
    """Somebody, as a pawn of a board game: the origin is on the floor."""
    c = (0.55, 0.60, 0.72)
    b = Body().add("matte", c, lathe(O, Z, [(0.0, 150.0), (30.0, 165.0), (700.0, 150.0), (1150.0, 215.0), (1330.0, 205.0), (1420.0, 90.0), (1470.0, 62.0)], n=36))
    return b.add("matte", (0.86, 0.72, 0.62), sphere((0.0, 0.0, 1590.0), 125.0, 32))


def book(x0, x1, y0, y1, colour, spine):
    """A closed book on the desk; spine: +1 / -1, the side along y where its back is."""
    z0, z1, c = Z_DESK, Z_DESK + BOOK, 1.8
    b = Body().add("matte", colour, soft_box(x0, x1, y0, y1, z0, z0 + c, 0.4), soft_box(x0, x1, y0, y1, z1 - c, z1, 0.4))
    s = y1 if spine > 0 else y0
    b.add("matte", colour, soft_box(x0, x1, *sorted((s, s - spine * c)), z0, z1, 0.4))
    inner = sorted((s - spine * c, (y0 if spine > 0 else y1) + spine * 2.5))
    b.add("matte", PAPER, box(x0 + 2.5, x1 - 2.5, *inner, z0 + c, z1 - c))
    b.add("matte", tuple(0.8 * v for v in PAPER), *[box(x0 + 2.45, x1 - 2.45, inner[0] - 0.05, inner[1] + 0.05, z, z + 0.25)
                                                   for z in np.arange(z0 + c + 2, z1 - c - 1, 3.1)])
    return b


LAPTOP = (330.0, 95.0)                             # the middle of its front edge is at x = LAPTOP[0]; it opens toward -x


def laptop(screen):
    """An open laptop, 325 x 225 mm; screen: the name of the picture on it."""
    x, y = LAPTOP
    grey = (0.42, 0.43, 0.46)
    b = pillow(x, x + 225.0, y - 162.5, y + 162.5, Z_DESK + 1.0, Z_DESK + 15.0, 8.0, 2.0, "cast", grey)
    z = Z_DESK + 15.05
    for row in range(5):
        for col in range(13):
            xx, yy = x + 105.0 + 19.0 * row, y + 118.0 - 19.7 * col
            b.add("plastic", DARK, soft_box(xx, xx + 16.0, yy - 16.5, yy, z - 0.4, z + 0.9, 0.3))
    b.add("plastic", (0.36, 0.37, 0.40), box(x + 14.0, x + 84.0, y - 55.0, y + 55.0, z - 0.3, z + 0.05))
    lean = math.radians(18.0)
    up, out = np.array([math.sin(lean), 0.0, math.cos(lean)]), np.array([-math.cos(lean), 0.0, math.sin(lean)])
    foot = np.array([x + 222.0, y, Z_DESK + 13.0])
    lid = pillow(-162.5, 162.5, 0.0, 212.0, -5.0, 0.0, 8.0, 1.5, "cast", grey)
    b.put(lid, (np.column_stack([[0.0, -1.0, 0.0], up, out]), foot))
    face = Face(screen, foot + 205.0 * up + 0.2 * out + [0, 152.0, 0], foot + 205.0 * up + 0.2 * out - [0, 152.0, 0], foot + 14.0 * up + 0.2 * out + [0, 152.0, 0])
    face.sheet(b)
    return b


def router(at):
    x, y, z = at
    b = pillow(x - 70, x + 70, y - 115, y + 115, z, z + 34.0, 16.0, 6.0, "plastic", (0.93, 0.93, 0.94))
    for yy in (-95.0, -32.0, 32.0, 95.0):
        b.add("plastic", (0.88, 0.88, 0.90), lathe((x + 62.0, y + yy, z + 20.0), Z, [(0.0, 7.0), (12.0, 7.0), (14.0, 6.0), (170.0, 4.6), (173.0, 3.5)], n=18))
    return b.add("glossy", (0.25, 0.85, 0.40), *[box(x - 70.4, x - 69.6, y + yy, y + yy + 5, z + 16, z + 19) for yy in (-24, -8, 8, 24)])


def camera_on_stand(x, y, z, floor):
    """An indoor Wi-Fi camera on a small round table whose top is at height z; it looks toward +y."""
    white = (0.95, 0.95, 0.95)
    b = Body().add("matte", (0.66, 0.50, 0.34), lathe((x, y, z - 22.0), Z, [(0.0, 176.0), (3.0, 180.0), (19.0, 180.0), (22.0, 176.0)], n=48))
    b.add("cast", (0.30, 0.30, 0.33), lathe((x, y, floor), Z, [(0.0, 150.0), (9.0, 146.0), (12.0, 22.0), (z - floor - 22.0, 22.0)], n=36))
    b.add("plastic", white, lathe((x, y, z), Z, [(0.0, 34.0), (3.0, 36.0), (12.0, 34.0), (20.0, 18.0), (40.0, 14.0)], n=36, angle=60.0),
          sphere((x, y, z + 72.0), 38.0, 40))
    b.add("glossy", BLACK, lathe((x, y + 24.0, z + 72.0), (0, 1, 0), [(0.0, 31.0), (8.0, 28.5), (13.0, 22.0)], n=36, angle=60.0))
    b.add("glossy", (0.10, 0.16, 0.34), lathe((x, y + 36.0, z + 72.0), (0, 1, 0), [(0.0, 12.0), (3.0, 11.0), (5.0, 7.0)], n=28, angle=60.0))
    return b.add("glossy", (0.25, 0.75, 1.0), sphere((x, y + 37.0, z + 90.0), 2.6, 12))


def desk(x0, x1, y0, y1, floor):
    wood, leg = (0.80, 0.68, 0.52), (0.28, 0.28, 0.30)
    b = Body().add("matte", wood, soft_box(x0, x1, y0, y1, Z_DESK - 25.0, Z_DESK, 2.0))
    return b.add("cast", leg, *[box(x, x + 40, y, y + 40, floor, Z_DESK - 25.0) for x in (x0 + 30, x1 - 70) for y in (y0 + 30, y1 - 70)])


def shelf(x0, x1, y0, y1, z, floor):
    white = (0.90, 0.90, 0.88)
    b = Body().add("matte", white, soft_box(x0, x1, y0, y1, z - 20.0, z, 2.0), soft_box(x0 + 12, x1, y0 + 8, y1 - 8, floor, z - 20.0, 2.0))
    return b.add("matte", (0.78, 0.78, 0.76), *[box(x0 + 11.5, x0 + 12.5, (y0 + y1) / 2 + s - 3, (y0 + y1) / 2 + s + 3, floor + 260, floor + 380) for s in (-14, 14)],
                 box(x0 + 11.5, x0 + 12.4, (y0 + y1) / 2 - 1, (y0 + y1) / 2 + 1, floor + 10, z - 25))


def room(x0, x1, y0, y1, floor, high):
    """The floor and the wall behind."""
    b = Body().add("matte", (0.74, 0.70, 0.64), box(x0, x1, y0, y1, floor - 20.0, floor))
    b.add("matte", (0.66, 0.62, 0.56), *[box(x0, x1, y, y + 4.0, floor, floor + 0.6) for y in np.arange(y0, y1, 420.0)])
    b.add("matte", (0.86, 0.87, 0.88), box(x1, x1 + 30.0, y0, y1, floor, floor + high))
    return b.add("matte", (0.95, 0.95, 0.94), box(x1 - 12.0, x1, y0, y1, floor, floor + 90.0))
