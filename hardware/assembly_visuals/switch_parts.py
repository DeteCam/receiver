"""What the test of the antenna switch adds to the desk: the switch and the splitter by themselves, the cables with their plugs,
the breadboard with the Pico, the power supply and the multimeter.  Every part is in its own coordinates (x: the way that a
jack or a plug opens or goes in; z up), so that the place of its rig is the place where it lies (switch_scene.py).  See
parts_common.py for what a Body is.  The sizes of what was not bought for the project are only roughly right."""
import numpy as np

import parts_radio as R
from desk_parts import BOARD_BROWN, TAPE, ribbon
from parts_common import (BLACK, CREAM, EDGE_GREEN, GOLD, HOLE, NYLON, O, P, PTFE, SILVER, STEEL, X, Z, Z_SHELF, Body, Face, along_x, angle_plug,
                          attenuator, board, frame, header, hex_body, pillow, ufl_adapter, usb_a_shell)
from parts_power import usb_micro_shell, usb_neck
from shapes import box, cyl, lathe, rounded, soft_box

FACE = P.SMA_JACK[1]                               # an SMA jack ends this far from the edge of its board
WIDE, LONG = P.SP_X[1] - P.SP_X[0], 2.0 * P.SP_Y   # the switch board
CARTON = (88.0, 48.0, 14.0)                        # the small box under it: the nuts of the plugs turn free of the desk
AXIS = P.SP_ZM - Z_SHELF                           # of the jacks, over the underside of the switch
RED, DARK_RED, CAP = (0.80, 0.10, 0.09), (0.62, 0.07, 0.07), (0.90, 0.68, 0.08)
_quarter = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
OWN = _quarter, np.array([0.0, -(P.SP_X[0] + P.SP_X[1]) / 2.0, -Z_SHELF])      # from its place in the receiver


def own(p):
    """A point of the switch in the receiver, in the coordinates of the switch by itself."""
    return OWN[0] @ np.asarray(p, float) + OWN[1]


def switch():
    """The SP16T: origin in the middle of its underside, RF1 to RF4 toward +x, RFC and the power socket toward +y."""
    return Body().put(R.sp16t().put(R.sp16t_sma()).put(R.sp_pins()), OWN)


def jack(n):
    """Jack RF n of the switch (0: RFC) as frame(): the middle of its end face, x out of it."""
    short = [x - P.SP_X[0] - WIDE / 2.0 for x in P.SP_PORTS_S]
    if n == 0:
        at, out = (0.0, WIDE / 2.0), (0.0, 1.0)
    elif n <= 4:
        at, out = (LONG / 2.0, short[4 - n]), (1.0, 0.0)
    elif n <= 12:
        at, out = (-P.SP_PORTS_B[n - 5], -WIDE / 2.0), (0.0, -1.0)
    else:
        at, out = (-LONG / 2.0, short[n - 13]), (-1.0, 0.0)
    return frame((at[0] + FACE * out[0], at[1] + FACE * out[1], AXIS), (*out, 0.0))


def cap():
    """The yellow plastic cap that every jack of the switch comes with (origin and x as in jack())."""
    return Body().add("plastic", CAP, lathe(O, X, [(-4.3, 3.3), (-4.3, 3.85), (2.4, 3.85), (2.5, 4.1), (3.4, 4.1), (3.5, 3.9)], n=32, angle=40.0))


def carton():
    a, b, h = CARTON
    return Body().add("matte", BOARD_BROWN, soft_box(-a / 2, a / 2, -b / 2, b / 2, 0.0, h, 0.6))


def header_tape():
    """The strip over the two pins of row 1 (+5 V and +3.3 V)."""
    x, y, z = own((R.sp_pin(1, "L") + R.sp_pin(1, "R")) / 2.0)
    way = [(x, y + 2.7, z - 6.0), (x, y + 2.6, z - 0.4), (x, y + 1.6, z + 0.3), (x, y - 1.6, z + 0.3), (x, y - 2.6, z - 0.4), (x, y - 2.7, z - 6.0)]
    return Body().add("glossy", TAPE, ribbon(way, 2.5, (1.0, 0.0, 0.0)))


SPLIT_BACK = P.SPLIT_L + 2 * FACE                  # from the end faces of the outputs to that of the single jack
SPLIT_OUT = P.SPLIT_W / 2.0 - P.SPLIT_PORT         # the outputs are this far from the middle


def splitter():
    """The Wilkinson splitter, its traces up: origin in the middle between the end faces of the two outputs, x the way they open."""
    (y0, y1), (x0, _) = P.SPLIT_Y[0], P.SPLIT_XS[0]
    turned = np.diag([-1.0, -1.0, 1.0])
    return Body().put(R.splitter(0), (turned, -turned @ np.array([x0 - FACE, (y0 + y1) / 2.0, P.SPLIT_JACK])))


# ---------------------------------------------------------------- what goes on a jack: origin on the end face of the jack, x out of it
def on_jack(body):
    return Body().put(body, (np.eye(3), np.array([-FACE, 0.0, 0.0])))


def pad():
    """A 6 dB attenuator; the end face of its own jack is P.ATT_LEN further."""
    return on_jack(attenuator())


def antenna_adapter():
    return on_jack(ufl_adapter())


ADAPTER_END = P.SMA_ADP_BACK[1] + 1.0 - FACE       # where the small plug of the antenna sits on it
ANGLED = np.array([P.RA_AT, 0.0, P.RA_TUBE[0]])    # where the free cable begins behind a right-angle plug; it leaves toward z
STRAIGHT = np.array([22.0, 0.0, 0.0])              # ... and behind a straight one; it leaves toward x
PIG_TAIL = np.array([-18.9, 0.0, 0.0])             # ... and behind the jack of a pigtail; it leaves toward -x


def plug_mouth():
    """What is seen in the open end of an SMA plug: the white insulator and the pin."""
    b = Body().add("plastic", PTFE, lathe(O, X, [(0.0, 0.6), (0.0, 2.2)], n=20, ends=False))
    b.add("metal", GOLD, cyl((-2.4, 0.0, 0.0), (0.4, 0.0, 0.0), 0.45, 10))
    return b.add("metal", GOLD, lathe(O, X, [(0.0, 2.2), (0.0, 3.6)], n=24, ends=False))


def angled_plug():
    return angle_plug().put(plug_mouth())


def colour_band():
    """The coloured tape on the plug of cable 2 that goes from port to port."""
    return Body().add("glossy", (0.93, 0.10, 0.45), lathe((P.RA_AT, 0.0, 0.0), Z, [(6.6, 2.0), (6.6, 3.1), (11.6, 3.1), (11.6, 2.0)], n=24, angle=50.0))


def straight_plug():
    """The straight plug of an SMA cable."""
    b = Body().add("metal", GOLD, lathe(O, X, [(-3.1, 3.3), (-3.1, 3.95), (-1.7, 4.0)], n=28, ends=False), hex_body(-1.8, 5.6),
                   lathe(O, X, [(5.5, 2.7), (9.6, 2.7)], n=24))
    b.add("plastic", BLACK, lathe(O, X, [(9.0, 2.75), (9.4, 3.0), (12.5, 2.4), (20.8, 2.2), (22.0, 1.5)], n=20, angle=60.0))
    return b.put(plug_mouth())


# ---------------------------------------------------------------- the antenna
AERIAL_BOX = (44.0, 62.0, 86.0)


def aerial_box():
    """An empty box; the film antenna is taped to its side toward -x, with its paper still on."""
    a, w, h = AERIAL_BOX
    b = Body().add("matte", (0.86, 0.84, 0.78), soft_box(0.0, a, -w / 2, w / 2, 0.0, h, 0.8))
    b.add("matte", (0.93, 0.92, 0.88), box(-0.5, 0.0, -20.0, 20.0, 46.0, 62.0))
    Face("16_필름안테나.jpg", (-0.6, 17.5, 58.5), (-0.6, -17.5, 58.5), (-0.6, 17.5, 49.5)).sheet(b, r=1.0)
    return b.add("glossy", TAPE, *[box(-0.8, -0.5, y - 5.0, y + 5.0, 41.0, 67.0) for y in (-20.0, 20.0)])


AERIAL_WIRE = np.array([-0.9, 0.0, 49.5])          # where its cable leaves


# ---------------------------------------------------------------- the breadboard
PITCH = 2.54
BREAD = (165.1, 54.6, 8.5)
TOP = BREAD[2]


def hole(column, row):
    """A hole of the breadboard; column 0 .. 62 along x, row "a" .. "j" from +y to -y (the gap is between e and f)."""
    k = "edcba".find(row)
    return np.array([(column - 31) * PITCH, 3.81 + PITCH * k if k >= 0 else -3.81 - PITCH * "fghij".index(row), TOP])


def breadboard():
    a, w, h = BREAD
    b = Body().add("plastic", (0.93, 0.93, 0.91), soft_box(-a / 2, a / 2, -w / 2, w / 2, 0.0, h - 0.02, 0.5))
    Face("breadboard", (-a / 2 + 0.6, w / 2 - 0.6, h), (a / 2 - 0.6, w / 2 - 0.6, h), (-a / 2 + 0.6, -w / 2 + 0.6, h)).sheet(b)
    return b


PICO_COLUMN = 61                                   # pins 1 and 40 are in this column, the USB socket is over the end of the board
PICO_Z = TOP + 2.5                                 # the underside of the Pico on the plastic of its header
MICRO_USB = np.array([(PICO_COLUMN - 31) * PITCH + 1.37 + 1.3, 0.0, PICO_Z + 1.0 + 1.35])      # the mouth of its socket, open toward +x


def pico_hole(n, row=None):
    """Where pin n of the Pico (1 .. 20: row c, 21 .. 40: row h) sits, or another hole of the same column."""
    return hole(PICO_COLUMN - (n - 1 if n <= 20 else 40 - n), row or ("c" if n <= 20 else "h"))


def pico():
    """Pico H the right way up: origin in the middle of its underside, x toward its USB socket, pins 1 to 20 on the +y side."""
    b, t = Body(), 1.0
    top = Face("10_Pico_윗면.jpg", (25.5, 10.5, t), (25.5, -10.5, t), (-25.5, 10.5, t))
    board(b, (-25.5, 25.5, -10.5, 10.5), 0.0, t, [(x, y, 1.05) for x in (-23.5, 23.5) for y in (-5.7, 5.7)], 0.6, EDGE_GREEN, top, (0.05, 0.36, 0.22))
    pins = [(24.13 - PITCH * k, s * 8.89) for k in range(20) for s in (-1, 1)]
    header(b, pins, -2.5, "black")
    b.add("metal", GOLD, *[cyl((x, y, -8.5), (x, y, t + 0.9), 0.36, 8) for x, y in pins])
    b.add("metal", SILVER, soft_box(20.8, 26.8, -3.75, 3.75, t, t + 2.7, 0.35))
    b.add("matte", HOLE, box(26.75, 26.83, -3.1, 3.1, t + 0.7, t + 2.1))
    top.raised(b, 6.85, 14.4, 22.6, 29.8, 0.9, BLACK)
    top.raised(b, 5.3, 8.6, 9.6, 14.3, 1.5, SILVER, "metal")
    b.add("plastic", NYLON, cyl((13.6, 3.6, t + 1.5), (13.6, 3.6, t + 2.1), 1.15, 18))
    return b.add("plastic", CREAM, soft_box(-25.0, -20.6, -3.1, 3.1, t, t + 2.9, 0.2))


BOOTSEL = np.array([13.6, 3.6, 3.1])               # its button


def resistor(row0="d", row1="g"):
    """A 1 kOhm resistor across the gap: origin on the board, in its column; brown, black, red, gold."""
    y0, y1, z = hole(31, row0)[1], hole(31, row1)[1], 2.3
    b = Body().add("metal", STEEL, *[cyl(p, q, 0.28, 8) for p, q in (((0, y0, -4.0), (0, y0, z)), ((0, y1, -4.0), (0, y1, z)), ((0, y0, z), (0, y1, z)))])
    b.add("glossy", (0.86, 0.74, 0.54), lathe((0, 3.3, z), (0, -1, 0), [(0.0, 0.7), (0.3, 1.15), (1.4, 1.2), (1.7, 1.0), (4.9, 1.0), (5.2, 1.2), (6.3, 1.15), (6.6, 0.7)], n=18))
    for s, c in ((0.9, (0.40, 0.20, 0.08)), (2.2, (0.05, 0.05, 0.05)), (3.1, (0.80, 0.08, 0.06)), (5.6, (0.83, 0.62, 0.18))):
        r = 1.24 if s in (0.9, 5.6) else 1.04
        b.add("glossy", c, lathe((0, 3.3 - s, z), (0, -1, 0), [(-0.32, r), (0.32, r)], n=18, ends=False))
    return b


# ---------------------------------------------------------------- the instruments
XH = own((P.SP_X[1] - R.XH_IN, R.XH_Y, Z_SHELF + 1.6 + R.XH_AXIS))      # the mouth of the power socket of the switch, open toward +y
POWER_PINS = {"-": XH + [1.25, 2.5, 0.0], "+": XH + [-1.25, 2.5, 0.0]}  # where the wires go into its plug


def power_plug():
    """The XH plug of the 5 V wires in the socket of the switch."""
    x, y, z = XH
    return Body().add("plastic", CREAM, soft_box(x - 2.4, x + 2.4, y - 6.0, y + 2.5, z - 2.2, z + 2.2, 0.3))


SUPPLY = (190.0, 124.0, 148.0)                     # depth, width, height
POSTS = {"-": np.array([-8.0, -34.0, 24.0]), "+": np.array([-8.0, -6.0, 24.0])}


def supply(face):
    """A laboratory power supply; its front with the display looks toward -x (origin: middle of the lower edge of the front)."""
    a, w, h = SUPPLY
    b = Body().add("cast", (0.80, 0.81, 0.83), soft_box(0.0, a, -w / 2, w / 2, 4.0, h, 2.5))
    b.add("plastic", (0.22, 0.24, 0.28), soft_box(-3.0, 1.0, -w / 2 + 2, w / 2 - 2, 6.0, h - 2.0, 1.2))
    Face(face, (-3.05, w / 2 - 4, h - 4.0), (-3.05, -w / 2 + 4, h - 4.0), (-3.05, w / 2 - 4, 8.0)).sheet(b)
    b.add("plastic", BLACK, *[lathe((-3.0, y, 62.0), (-1, 0, 0), [(0.0, 9.0), (1.0, 9.5), (11.0, 8.6), (12.0, 7.6)], n=28) for y in (-30.0, 30.0)])
    for sign, p in POSTS.items():
        b.add("plastic", RED if sign == "+" else BLACK, lathe((-3.0, p[1], p[2]), (-1, 0, 0), [(0.0, 7.4), (4.0, 7.4), (4.2, 5.8), (14.0, 5.8)], n=24, ends=True))
        b.add("metal", GOLD, lathe((-3.0, p[1], p[2]), (-1, 0, 0), [(13.8, 2.6), (14.3, 2.6)], n=16))
    return b.add("plastic", BLACK, *[box(x, x + 14, y - 7, y + 7, 0.0, 4.0) for x in (8.0, a - 22.0) for y in (-w / 2 + 14, w / 2 - 14)])


BANANA_TAIL = np.array([-44.0, 0.0, 0.0])         # where the cable leaves a banana plug, from the middle of its post


def banana(sign):
    x, y, z = POSTS[sign]
    return Body().add("plastic", RED if sign == "+" else BLACK, lathe((x - 9.0, y, z), (-1, 0, 0), [(0.0, 4.6), (4.0, 5.2), (20.0, 4.8), (24.0, 3.2), (35.0, 2.4)], n=22, angle=50.0))


def clip(sign):
    """A crocodile clip that holds a bare wire: origin at its jaws, x toward its cable."""
    b = Body().add("metal", SILVER, soft_box(-2.0, 13.0, -2.6, 2.6, 0.5, 2.0, 0.3), soft_box(-2.0, 13.0, -2.6, 2.6, -2.0, -0.5, 0.3))
    return b.add("plastic", RED if sign == "+" else BLACK, lathe((9.0, 0, 0), X, [(0.0, 4.2), (6.0, 5.0), (20.0, 4.6), (30.0, 3.0), (38.0, 2.2)], n=20, angle=50.0))


CLIP_TAIL = np.array([46.0, 0.0, 0.0])
METER = (160.0, 82.0, 36.0)


def meter():
    """A multimeter on its back, its top toward +x: origin in the middle of its underside."""
    a, w, h = METER
    b = pillow(-a / 2, a / 2, -w / 2, w / 2, 0.0, h, 12.0, 6.0, "plastic", (0.88, 0.45, 0.06))
    b.add("plastic", (0.16, 0.17, 0.19), soft_box(-a / 2 + 9, a / 2 - 9, -w / 2 + 8, w / 2 - 8, h - 1.0, h + 1.2, 1.0))
    b.add("plastic", (0.10, 0.10, 0.11), lathe((-14.0, 0.0, h + 1.2), Z, [(0.0, 21.0), (3.0, 20.0), (3.5, 19.0)], n=40))
    b.add("plastic", (0.30, 0.31, 0.34), soft_box(-32.0, 4.0, -3.6, 3.6, h + 4.5, h + 9.0, 1.4))
    b.add("matte", NYLON, box(-1.5, 3.4, -0.7, 0.7, h + 9.0, h + 9.06))
    for y, c in ((-15.0, RED), (15.0, BLACK)):
        b.add("plastic", c, lathe((-60.0, y, h + 1.2), Z, [(0.0, 6.4), (1.4, 6.0)], n=24))
        b.add("matte", HOLE, lathe((-60.0, y, h + 2.62), Z, [(0.0, 0.0), (0.02, 3.4)], n=20))
    return b


def meter_glass(face):
    """The display of the multimeter with a reading."""
    z = METER[2] + 1.5
    b = Body().add("plastic", BLACK, box(18.0, 64.0, -30.0, 30.0, z - 1.0, z - 0.05))
    Face(face, (62.0, 28.0, z), (62.0, -28.0, z), (20.0, 28.0, z)).sheet(b)
    return b


METER_JACKS = {"+": np.array([-60.0, -15.0, METER[2] + 16.0]), "-": np.array([-60.0, 15.0, METER[2] + 16.0])}


def meter_plug(sign):
    x, y, z = METER_JACKS[sign]
    return Body().add("plastic", RED if sign == "+" else BLACK, lathe((x, y, z - 13.0), Z, [(0.0, 5.4), (11.0, 5.0), (13.0, 2.6), (17.0, 2.0)], n=20))


def probe(sign):
    """A probe of the multimeter: origin at its point, x toward its cable."""
    b = Body().add("metal", SILVER, lathe(O, X, [(0.0, 0.12), (2.2, 0.8), (15.0, 0.95)], n=14))
    c = RED if sign == "+" else BLACK
    return b.add("plastic", c, lathe(O, X, [(14.0, 1.6), (15.0, 3.2), (27.0, 3.6), (28.0, 6.4), (30.0, 6.4), (31.0, 4.2), (88.0, 4.6), (96.0, 3.6), (100.0, 2.2)], n=22, angle=50.0))


PROBE_TAIL = np.array([100.0, 0.0, 0.0])


def polarity_flag():
    """The tape on the wire that turned out to be minus: origin on the wire, x along it."""
    b = Body().add("glossy", TAPE, soft_box(-5.5, 5.5, -1.4, 13.0, 1.0, 1.5, 0.15), soft_box(-5.5, 5.5, -1.6, 1.6, -1.2, 1.4, 0.4))
    return b.add("matte", BLACK, box(-0.8, 0.8, 3.4, 10.0, 1.5, 1.56))


def usb_plug(big):
    """A straight USB plug, A (big) or micro-B (usual sizes): x into the socket, origin at its mouth; the cable leaves toward -x."""
    b = Body()
    if big:
        usb_a_shell(b, -0.5, 11.4, 6.0, 2.25)
        b.add("plastic", BLACK, soft_box(-21.0, 0.0, -7.8, 7.8, -3.9, 3.9, 0.9))
    else:
        usb_micro_shell(b).add("plastic", BLACK, along_x(rounded(-5.4, 5.4, -4.3, 2.9, 2.6), [], -17.0, 0.0))
    r, at = (3.4, (-21.0, 0.0, 0.0)) if big else (3.0, (-17.0, 0.0, -0.7))
    return b.put(Body().add("plastic", BLACK, usb_neck(0.0, 0.0, 0.0, r, 3)), frame(at, (0.0, -1.0, 0.0)))


USB_TAIL = {True: np.array((-29.9, 0.0, 0.0)), False: np.array((-25.9, 0.0, -0.7))}          # where the cable comes out


def coil(turns, r, rise, n=26):
    """Points of a cable that lies in rings."""
    a = np.linspace(0.0, 2 * np.pi * turns, int(n * turns))
    return np.column_stack([r * np.cos(a), r * np.sin(a), rise * a / (2 * np.pi)])
