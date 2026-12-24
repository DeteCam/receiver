"""Puts what the test of the antenna switch needs on the desk of the bench tests (desk_scene.py).  A part of switch_parts.py is in
its own coordinates, and REST has the place of its rig when everything is connected and cable 2 is on RF1; what is drawn in the
coordinates of the scene stays where it is while its rig has no place.  The cables have their real lengths.  The
RG316 ones bend with 15 mm or more and the thin pigtails with 11 mm or more, so the places are also those for the real desk
(../SP16T_도착_시험.md, 5)."""
import numpy as np

import desk_parts as D
import parts_boards as B
import parts_power as W
import switch_parts as S
from desk_play import add_cable, add_hose, shift, turn
from desk_scene import item, picture
from parts_common import P, X, Z_CARRIER, Body, frame
from scene_items import add_wire
from scene_style import WIRE
from switch_screens import breadboard_face, meter_face, supply_face

UP = np.array([0.0, 0.0, 1.0])
AXIS = D.Z_DESK + 6.0                              # of the SMA parts that lie on the desk


def place(origin, x, z=(0.0, 0.0, 1.0)):
    """frame() as a 4 x 4 matrix."""
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = frame(origin, x, z)
    return m


def on(m, at):
    """The place in the scene of a frame() that belongs to a rig at m."""
    out = np.eye(4)
    out[:3, :3], out[:3, 3] = at
    return m @ out


def lean(jack, to, deg):
    """The place of a right-angle plug on a jack: its cable leaves upward, and leans that many degrees toward a point."""
    out, side = jack[:3, 0], np.asarray(to, float) - jack[:3, 3]
    side = side * [1.0, 1.0, 0.0]
    side = side - (side @ out) * out
    a = np.radians(deg)
    return place(jack[:3, 3], out, np.cos(a) * UP + np.sin(a) * side / max(1e-9, np.linalg.norm(side)))


def between(a, b, f):
    """From one place to another: the point goes straight, the turn is the shortest one."""
    turned = b[:3, :3] @ a[:3, :3].T
    angle = np.arccos(np.clip((np.trace(turned) - 1.0) / 2.0, -1.0, 1.0))
    out = np.eye(4)
    out[:3, 3] = (1.0 - f) * a[:3, 3] + f * b[:3, 3]
    if angle < 1e-6:
        out[:3, :3] = a[:3, :3]
        return out
    k = (turned - turned.T) / (2.0 * np.sin(angle)) if angle < np.pi - 1e-3 else 0.0 * turned
    if angle >= np.pi - 1e-3:                      # half a turn: about the axis that stays
        w = np.linalg.eigh((turned + turned.T) / 2.0)[1][:, -1]
        k = np.array([[0.0, -w[2], w[1]], [w[2], 0.0, -w[0]], [-w[1], w[0], 0.0]])
    out[:3, :3] = (np.eye(3) + np.sin(f * angle) * k + (1.0 - np.cos(f * angle)) * k @ k) @ a[:3, :3]
    return out


def plugged(pico):
    """The place of the micro-USB plug in a Pico at that place."""
    return pico @ shift(26.8, 0.0, 2.35) @ turn("z", 180.0)


def spun(m, turns, out=0.0):
    """A part that is screwed on: still `out` mm in front of its place along its own x, turned that often."""
    return m @ shift(out, 0.0, 0.0) @ turn("x", 360.0 * turns)


# ---------------------------------------------------------------- where everything stands
SWITCH = place((-165.0, -130.0, D.Z_DESK + S.CARTON[2]), X)
JACK = {n: on(SWITCH, S.jack(n)) for n in range(17)}
SPLIT = place((-125.0, -245.0, AXIS), (0.0, 1.0, 0.0))                 # its two outputs look at the switch
OUTPUT = {1: place((-125.0 + S.SPLIT_OUT, -245.0, AXIS), (0.0, 1.0, 0.0)), 2: place((-125.0 - S.SPLIT_OUT, -245.0, AXIS), (0.0, 1.0, 0.0))}
PADS = [OUTPUT[1] @ shift(k * P.ATT_LEN, 0.0, 0.0) for k in range(3)]  # the two attenuators, and the free end of the second
INPUT = place((-125.0, -245.0 - S.SPLIT_BACK, AXIS), (0.0, -1.0, 0.0))
PIG = {"A": place((-74.0, -96.0, AXIS), (0.0, -1.0, 0.0)),             # the ends of the pigtails; B: while cable 2 is on it
       "B": place((-92.0, -80.0, AXIS), (np.cos(np.radians(-110.0)), np.sin(np.radians(-110.0)), 0.0)),
       "B_RFC": place((-105.0, -35.0, AXIS), (-1.0, 0.0, 0.0))}        # ... and while cable 3 is on it
AERIAL = place((-46.0, -392.0, D.Z_DESK), X)
AERIAL_AT = AERIAL[:3, 3] + [0.0, 0.0, 54.0]                           # the film antenna
LEAN = [20, 20, 0, 0, 60, 60, 60, 60, 0, 0, 0, 0, 40, 40, 60, 60]      # of the free plug of cable 2 on RF1 .. RF16
CABLE_2 = {n: lean(JACK[n], OUTPUT[2][:3, 3], LEAN[n - 1]) for n in range(1, 17)} | {"B": lean(PIG["B"], OUTPUT[2][:3, 3], 30)}
BREAD = place((-197.5, -2.5, D.Z_DESK), X)                              # room for the straight plug beside the books
PICO = BREAD @ shift(S.MICRO_USB[0] - 26.8, 0.0, S.PICO_Z)             # the mouth of its USB socket is 26.8 from its middle
USB_A = on(np.eye(4), W.USB_A_AT)
SUPPLY = place((-60.0, 300.0, D.Z_DESK), X)
METER = place((-250.0, 100.0, D.Z_DESK), X)
HARNESS = {"-": np.array([-108.0, 74.0, D.Z_DESK + 5.0]), "+": np.array([-132.0, 80.0, D.Z_DESK + 5.0])}      # the bare ends of its wires
CLIP = {k: place(p, (0.12 if k == "-" else -0.12, 1.0, 0.0)) for k, p in HARNESS.items()}
REST = {"switch": SWITCH, "header_tape": SWITCH, "split": SPLIT, "att_1": PADS[0], "att_2": PADS[1], "uadp": INPUT, "aerial": AERIAL,
        "c1a": lean(PADS[2], PIG["A"][:3, 3], 30), "c1b": lean(PIG["A"], PADS[2][:3, 3], 30), "c2a": OUTPUT[2], "c2b": CABLE_2[1],
        "c3a": JACK[0], "c3b": PIG["B_RFC"], "pig_A": PIG["A"], "pig_B": PIG["B_RFC"], "pico": PICO, "usb_a": USB_A, "usb_micro": plugged(PICO),
        "supply": SUPPLY, "meter": METER, "bread": BREAD} | {f"cap_{n}": SWITCH for n in range(17)} | {f"clip_{k}": m for k, m in CLIP.items()} | {
            f"res_{k}": BREAD for k in range(9)}

# Pico pin, its name, the row and the side of the header, the name there, the colour of the wire, the column of the resistor
LINES = [(4, "GP2", 2, "L", "CTRL1", "yellow", 12), (5, "GP3", 4, "R", "CTRL2", "green", 15), (6, "GP4", 3, "R", "CTRL3", "blue", 18),
         (7, "GP5", 3, "L", "CTRL4", "purple", 21), (9, "GP6", 2, "R", "CTRL5", "white", 24), (10, "GP7", 4, "L", "CTRL6", "grey", 27),
         (11, "GP8", 5, "R", "CTRL7", "brown", 30), (12, "GP9", 5, "L", "CTRL8", "yellow", 33), (14, "GP10", 6, "R", "CTRL9", "green", 36)]
READINGS = {"off": ("", "", ""), "open": ("OL", "", "통전"), "beep": ("0.2", "Ω", "통전  삐-"), "zero": ("0.00", "V", "DC"), "five": ("5.02", "V", "DC"),
            "three": ("3.31", "V", "DC"), "high": ("3.28", "V", "DC")}
SUPPLIED = {"off": (), "set": ("5.00", "0.000", "0.05"), "on": ("5.00", "0.012", "0.05")}


def header_pin(row, side):
    """The top of a pin of the control header, in the scene."""
    return (SWITCH @ np.array([*S.own(S.R.sp_pin(row, side)), 1.0]))[:3]


def in_bread(p):
    return (BREAD @ np.array([*p, 1.0]))[:3]


# ---------------------------------------------------------------- the items
def radio():
    item("carton", Body().put(S.carton(), frame((-165.0, -130.0, D.Z_DESK), X)))
    item("switch", S.switch(), "switch")
    item("header_tape", S.header_tape(), "header_tape")
    for n in range(17):
        item(f"cap_{n}", Body().put(S.cap(), S.jack(n)), f"cap_{n}")
    item("split", S.splitter(), "split")
    item("att_1", S.pad(), "att_1")
    item("att_2", S.pad(), "att_2")
    item("uadp", S.antenna_adapter(), "uadp")
    item("aerial", S.aerial_box(), "aerial")
    add_hose("aerial_wire", (("uadp", (S.ADAPTER_END, 0.0, 0.0), X), ("aerial", S.AERIAL_WIRE, -UP)), 288.0, 0.6, WIRE["coax"], D.Z_DESK)
    for name, a, b, plug, at, way, long in (("cable_1", "c1a", "c1b", S.angled_plug, S.ANGLED, UP, 124.0), ("cable_2", "c2a", "c2b", S.angled_plug, S.ANGLED, UP, 174.0),
                                            ("cable_3", "c3a", "c3b", S.straight_plug, S.STRAIGHT, np.array(X), 56.0)):
        for rig in (a, b):
            item("plug_" + rig, plug() if rig != "c2b" else plug().put(S.colour_band()), rig)
        add_hose(name, ((a, at, way), (b, at, way)), long, 1.25, WIRE["rg316"], D.Z_DESK)
    under = [("board", P.CARRIER[0], P.CARRIER[1], P.CARRIER[2], P.CARRIER[3], Z_CARRIER), ("kit", D.AX0, D.AX1, D.AY0, D.AY1, D.ZT)]
    for nm in "AB":
        x, y, z = B.SOCKETS[nm]
        item("mhf_" + nm, B.snap_plug(nm), "mhf_" + nm)
        at = (x - 2.4, y, z - 0.6), (-1.0, 0.0, 0.0)
        item("pig_" + nm, B.pigtail_jack(), "pig_" + nm)
        add_hose("pigtail_" + nm, (("mhf_" + nm, *at), ("pig_" + nm, S.PIG_TAIL, (-1.0, 0.0, 0.0))), 70.3, 0.6, WIRE["coax"], D.Z_DESK, faces=under)
        # the antenna cables of the first test, before they are taken off
        add_hose("old_" + nm, (("plug_" + nm, *at), ("old_" + nm, (0.0, 0.0, 0.0), X)), 160.0, 0.6, WIRE["coax"], D.Z_DESK, faces=under)


def control():
    item("bread", S.breadboard(), "bread")
    item("pico", S.pico(), "pico")
    for k, (n, _, row, side, _, colour, column) in enumerate(LINES):
        item(f"res_{k}", Body().put(S.resistor(), (np.eye(3), S.hole(column, "e") * [1.0, 0.0, 1.0])), f"res_{k}")
        a, b = in_bread(S.pico_hole(n, "a")), in_bread(S.hole(column, "b"))
        high = 20.0 + 0.30 * abs(a[0] - b[0])
        out = 3.0 + 0.10 * abs(a[0] - b[0])
        way = [a, a + [0.0, 0.0, 15.0], a + [0.18 * (b[0] - a[0]), out, high], (a + b) / 2.0 + [0.0, 1.35 * out, 1.12 * high], b + [0.18 * (a[0] - b[0]), out, high], b + [0.0, 0.0, 15.0], b]
        add_wire(f"jump_{k}", way, WIRE[colour], 0.7, ends=("pin", "pin")).rig = f"jump_{k}"
        a, b = in_bread(S.hole(column, "i")), header_pin(row, side)
        top = 38.0 + 1.6 * k
        way = [a, a + [0.0, 0.0, 15.0], a + [0.0, -14.0, 0.8 * top], (a + b) / 2.0 + [0.0, 0.0, top], b + [0.25 * (a[0] - b[0]), 24.0, 30.0 + 1.2 * k], b + [0.0, 0.0, 14.0], b]
        add_wire(f"ctrl_{k}", way, WIRE[colour], 0.7, ends=("pin", "dupont")).rig = f"ctrl_{k}"
    a, b = in_bread(S.pico_hole(3, "a")), header_pin(8, "L")
    way = [a, a + [0.0, 0.0, 15.0], a + [-4.0, -10.0, 40.0], (a + b) / 2.0 + [6.0, 10.0, 52.0], b + [-3.0, 26.0, 34.0], b + [0.0, 0.0, 14.0], b]
    add_wire("ctrl_9", way, WIRE["black"], 0.7, ends=("pin", "dupont")).rig = "ctrl_9"
    for k, colour in enumerate((*(line[5] for line in LINES), "black")):                     # the wires before they are used
        x, y, z = -338.0 - 3.4 * k, 60.0, D.Z_DESK + 2.0
        add_wire(f"laid_{k}", [(x, y, z), (x, y + 18.0, z), (x + 5.0, y + 55.0, z), (x - 3.0, y + 95.0, z), (x, y + 130.0, z), (x, y + 146.0, z)], WIRE[colour], 0.7, ends=("pin", "dupont")).rig = None
    for big, rig in ((True, "usb_a"), (False, "usb_micro")):
        item(rig, S.usb_plug(big), rig)
    z = D.Z_DESK
    ends = [(m @ np.array([*S.USB_TAIL[big], 1.0]))[:3] for m, big in ((USB_A, True), (plugged(PICO), False))]
    way = [ends[0], ends[0] + [12.0, 0.0, 0.0], (113.0, -34.0, z + 37.0), (115.0, -8.0, z + 37.0), (100.0, 22.0, z + 34.0), (68.0, 44.0, z + 30.5), (24.0, 53.0, z + 30.0),
           (-20.0, 54.0, z + 30.0), (-52.0, 48.0, z + 30.5), (-70.0, 30.0, z + 24.0), (-77.0, 10.0, z + 15.0), ends[1] + [7.0, 0.0, 0.0], ends[1]]     # over the plug of the LAN cable
    add_cable("usb_cable", way, 1.8, WIRE["black"], "usb_a_in", held=12.0, loose=0.35)
    add_hose("usb_hose", (("usb_a", S.USB_TAIL[True], (-1.0, 0.0, 0.0)), ("usb_micro", S.USB_TAIL[False], (-1.0, 0.0, 0.0))), 214.0, 1.8, WIRE["black"], D.Z_DESK)


def instruments():
    for name, words in SUPPLIED.items():
        picture("supply_" + name, supply_face(*words))
        item("supply_" + name, S.supply("supply_" + name), "supply")
    item("meter", S.meter().put(S.meter_plug("+")).put(S.meter_plug("-")), "meter")
    for name, (value, unit, note) in READINGS.items():
        picture("meter_" + name, meter_face(value, unit, note))
        item("reads_" + name, S.meter_glass("meter_" + name), "meter")
    for sign in "+-":
        c = WIRE["red" if sign == "+" else "black"]
        item("probe_" + sign, S.probe(sign), "probe_" + sign)
        add_hose("lead_" + sign, (("meter", S.METER_JACKS[sign] + [0.0, 0.0, 3.0], UP), ("probe_" + sign, S.PROBE_TAIL, X)), 340.0, 1.5, c, D.Z_DESK, 0.5)
        item("clip_" + sign, S.clip(sign), "clip_" + sign)
        item("banana_" + sign, S.banana(sign), "supply")
        add_hose("feed_" + sign, (("clip_" + sign, S.CLIP_TAIL, X), ("supply", S.POSTS[sign] + S.BANANA_TAIL, (-1.0, 0.0, 0.0))), 300.0, 1.6, c, D.Z_DESK)
    item("xh_plug", Body().put(S.power_plug(), (SWITCH[:3, :3], SWITCH[:3, 3])), "harness")
    for sign in "+-":
        p, e = (SWITCH @ np.array([*S.POWER_PINS[sign], 1.0]))[:3], HARNESS[sign]
        way = [p, p + [0.0, 9.0, 0.0], p + [2.0, 32.0, 14.0], (p[0] + 5.0, 0.5 * (p[1] + e[1]), D.Z_DESK + 38.0), (0.4 * p[0] + 0.6 * e[0], e[1] - 34.0, D.Z_DESK + 15.0), e + [0.0, -10.0, 0.0], e]
        add_cable("harness_" + sign, way, 0.7, WIRE["black" if sign == "-" else "red"], "harness", "harness_ends", held=8.0, loose=0.35)
    item("harness_strips", Body().add("metal", (0.85, 0.55, 0.33), *[S.cyl(tuple(e - [0.0, 0.5, 0.0]), tuple(e + [0.0, 7.0, 0.0]), 0.42, 8) for e in HARNESS.values()]), "harness_ends")
    item("minus_flag", Body().put(S.polarity_flag(), frame(HARNESS["-"] + [0.0, -13.0, 0.0], (0.0, -1.0, 0.0))), "minus_flag")


def supply_line():
    """The power of the CM4 on this desk: the socket strip stands behind the power supply, and the cable passes under the Pico's plug."""
    x, y, zp = D.POWER_AT
    z, top = D.Z_DESK, D.Z_DESK + 38.0 + 54.0
    end = np.array([196.0, 300.0, top])
    item("strip_2", D.socket_strip(196.0, 300.0, 3))
    item("charger_2", Body().put(D.charger(), frame(end, UP, (-1.0, 0.0, 0.0))))
    add_cable("power_2", [(x - 19.0, y, zp), (x - 29.0, y + 1.0, zp - 5.0), (-75.0, y + 10.0, z + 9.0), (-75.0, 4.0, z + 1.8), (-75.0, 60.0, z + 1.8), (-66.0, 120.0, z + 1.8), (-20.0, 172.0, z + 1.8),
                          (60.0, 196.0, z + 1.8), (140.0, 230.0, z + 1.8), (168.0, 280.0, z + 40.0), (186.0, 300.0, top + 34.0), (196.0, 300.0, top + 22.0), tuple(end - [0.0, 0.0, 1.0])],
              1.7, (0.93, 0.93, 0.92), "power", held=6.0, loose=0.3)


def build():
    picture("breadboard", breadboard_face())
    radio()
    control()
    instruments()
    supply_line()
