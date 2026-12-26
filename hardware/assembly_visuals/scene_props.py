"""Things that are not part of the receiver but help to put it together: the screwdriver or hex key at every screw, the four
batteries that hold the lid up (D7a-D12), the two threads that pull the shelf up to it (C10b-D12), the plug of a LAN cable in the
window of the box, the arrows that say how to hold the box, the loose antenna cables with their number tags (B6) and the weight on the
shaft of the gearbox (C0).  Their names start with prop_ and show_final leaves them out."""
import math

import numpy as np

from parts_common import CX0, CY1, P, Z_CTOP, ZP, Body, frame
from scene_items import SCENE, add, add_body, add_wire
from scene_places import CORNERS, WRAP, Z_RIM, Z_TOP, ring_pt
from shapes import box, cyl, lathe, merge, smooth_pts, soft_box, tube, unit

STEEL_BLUE, THREAD, COPPER_TOP, CELL = (0.36, 0.55, 0.78), (0.0, 0.6, 0.65), (0.80, 0.50, 0.22), (0.16, 0.17, 0.19)
RED, GREEN, WOOD = (0.85, 0.12, 0.10), (0.10, 0.60, 0.25), (0.86, 0.70, 0.45)
COAX, GOLD, TAPE = (0.10, 0.10, 0.11), (0.86, 0.66, 0.26), (0.97, 0.90, 0.66)
CABLE_L = 300.0                                                                  # the cable of a film antenna
CELL_AT = [(sx * 63.0, sy * 74.5) for sx in (1, -1) for sy in (1, -1)]           # on the corner posts of the box
THREAD_Y = (P.BY - 2.5 - 26.25, -(P.BY - 2.5 - 16.25))                           # 26 mm from the right wall, 16 mm from the left one

# the tools: name -> (radius and length of the shaft that has to reach the screw, the way it points)
_A2 = math.radians(P.HUB_FRONT_DEG)


def _lean(deg, x, y):
    """The way a driver points whose handle leans deg toward (x, y): the hand passes the plate or the wall beside the screw."""
    s, r = math.sin(math.radians(deg)), math.hypot(x, y)
    return (-x / r * s, -y / r * s, -math.cos(math.radians(deg)))


TOOLS = {"prop_driver_down": (2.5, 100.0, (0, 0, -1)), "prop_driver_up": (2.5, 100.0, (0, 0, 1)),
         "prop_driver_left": (2.5, 100.0, (0, -1, 0)), "prop_driver_right": (2.5, 100.0, (0, 1, 0)),
         "prop_driver_front": (2.5, 100.0, (1, 0, 0)),
         "prop_driver_s2b": (2.5, 100.0, (-math.cos(_A2), 0, -math.sin(_A2))), "prop_thin_down": (1.75, 100.0, (0, 0, -1)),
         "prop_key_right": (1.25, 60.0, (0, 1, 0)), "prop_key_down": (1.25, 60.0, (0, 0, -1)),
         "prop_driver_lean_left": (2.5, 100.0, _lean(10, 0, -1)), "prop_driver_lean_right": (2.5, 100.0, _lean(10, 0, 1)),
         "prop_driver_lean_front": (2.5, 100.0, _lean(5, 1, 0)), "prop_thin_lean_back": (2.0, 100.0, _lean(10, -1, 0)),
         **{f"prop_driver_corner_{i}": (2.5, 100.0, _lean(10, x, y)) for i, (x, y) in enumerate(CORNERS)}}
THIN = ("S4_0", "S5_0", "S5_1", "S5_2", "S5_3")                                  # a shaft thinner than 4 mm
# the screws that only a leaning driver reaches with the hand on it (D6, D12a, F3b, F5, F8, G5)
LEAN = {**{f"N11_{i}": "prop_driver_lean_front" for i in range(3)}, "S8_0": "prop_driver_lean_left", "S8_1": "prop_driver_lean_left",
        "S2": "prop_driver_lean_right", "S6_3": "prop_thin_lean_back",
        **{f"{n}_{i}": f"prop_driver_corner_{i}" for n in ("N1", "N1c") for i in range(4)}}


def tool_for(name, in_hand=False):
    """The tool that turns a screw (None: it is turned by hand or its cup is); in_hand: the part is still on the table."""
    it = SCENE[name]
    if name in LEAN and not in_hand:
        return LEAN[name]
    if name.startswith("S10"):
        return None
    if name == "S2b":
        return "prop_driver_s2b"
    kind = "prop_key_" if name.startswith("BP") else "prop_thin_" if name in THIN else "prop_driver_"
    way = [w for w, a in (("down", (0, 0, -1)), ("up", (0, 0, 1)), ("left", (0, -1, 0)), ("right", (0, 1, 0)), ("front", (1, 0, 0)))
           if np.dot(a, it.axis) > 0.99]
    return kind + way[0] if way and kind + way[0] in TOOLS else None


def tools():
    """Every tool with its tip at (0, 0, 0): assembly_play.apply() puts it on the head of the screw."""
    for n, (r, length, way) in TOOLS.items():
        a = -unit(way)
        if "key" in n:                                                           # the long arm of the key and the bend of the short one
            side = np.array([1.0, 0.0, 0.0])
            pd = merge(cyl((0, 0, 0), a * length, r, 6), cyl(a * length, a * length + side * 20.0, r, 6))
        else:
            pd = merge(cyl((0, 0, 0), a * length, r, 20), cyl(a * length, a * (length + 6.0), 7.0, 20),
                       cyl(a * (length + 6.0), a * (length + 40.0), 11.0, 6))
        add(n, pd, STEEL_BLUE, opacity=0.62, look="plastic")


def cells():
    """Four AA batteries (50.5 mm high) on the corner posts of the box, taped on: they hold the lid LIFT over its place."""
    for i, (x, y) in enumerate(CELL_AT):
        c = Body().add("plastic", CELL, cyl((x, y, Z_RIM), (x, y, Z_RIM + 36.0), 7.2, 32))
        c.add("metal", COPPER_TOP, cyl((x, y, Z_RIM + 36.0), (x, y, Z_RIM + 49.0), 7.2, 32), cyl((x, y, Z_RIM + 49.0), (x, y, Z_RIM + 50.0), 2.7, 20))
        add_body(f"prop_cell_{i}", c)


def threads():
    """The two threads, laid across the box under the shelf (_lo) and later tied over the lid."""
    lay = [(78.0, -122.0), (70.5, -93.0), (69.4, -90.4), (66.0, -90.8), (62.0, -106.0), (50.0, -120.6), (-50.0, -120.6), (-62.0, -106.0),
           (-66.0, -90.8), (-69.4, -90.4), (-70.5, -93.0), (-78.0, -122.0)]
    xo, zu = P.BX + 0.8, Z_TOP + 0.8
    tie = [(0.0, zu), (xo, zu), (xo + 0.3, Z_TOP - 1.5), (60.0, -117.0), (48.0, -120.6), (-48.0, -120.6), (-60.0, -117.0), (-xo - 0.3, Z_TOP - 1.5),
           (-xo, zu), (0.0, zu)]
    low = np.array([1.0 if z < Z_TOP - 5.0 else 0.0 for _, z in tie])
    for i, y in enumerate(THREAD_Y):
        add_wire(f"prop_thread_{i}_lo", [(x, y, z) for x, z in lay], THREAD, r=0.5)
        it = add_wire(f"prop_thread_{i}", [(x, y, z) for x, z in tie], THREAD, r=0.5)
        it.sw, it.sdir = low, np.array([0.0, 0.0, 1.0])                          # its lower part comes up with the shelf


def arrow(tail, tip, r=2.6):
    """A thick arrow from tail to tip."""
    tail, tip = np.asarray(tail, float), np.asarray(tip, float)
    d = unit(tip - tail)
    neck = tip - 11.0 * d
    return merge(cyl(tail, neck, r, 16), lathe(neck, d, [(0.0, 0.0), (0.0, 2.4 * r), (11.0, 0.0)], 20))


def arrows():
    """How to hold the box: not by its walls (a crossed red arrow on the back and on the front wall), but under its floor (green).
    And the two blue arrows that show the front of the box and of the lid."""
    parts = []
    for s in (-1.0, 1.0):
        x0, x1, z = s * 108.0, s * (P.BX + 2.0), -112.0
        parts.append(arrow((x0, 0.0, z), (x1, 0.0, z)))
        c = s * 96.0
        parts += [tube(np.array([(c - 8.0, -8.0 * k, z - 8.0), (c + 8.0, 8.0 * k, z + 8.0)]), 1.6) for k in (-1.0, 1.0)]
    add("prop_no_push", merge(*parts), RED, look="matte")
    add("prop_hold_floor", merge(*[arrow((x, y, P.Z_BOT - 42.0), (x, y, P.Z_BOT - 2.0)) for x in (-42.0, 42.0) for y in (-50.0, 50.0)]), GREEN, look="matte")
    for name, y, z in (("prop_front_box", 0.0, Z_RIM + 4.0), ("prop_front_lid", 0.0, Z_TOP + 1.5)):        # which side looks into the room
        add(name, merge(arrow((P.BX + 8.0, y, z), (P.BX + 44.0, y, z))), (0.10, 0.35, 0.75), look="matte")


def lan_plug():
    """An RJ45 plug with its cable in the jack of the CM4 board, reached through the window of the box."""
    b = Body()
    b.add("plastic", (0.86, 0.90, 0.94), soft_box(-10.0, 11.5, -5.8, 5.8, -3.3, 3.3, 0.6))
    b.add("plastic", (0.86, 0.90, 0.94), box(-8.0, 5.0, -1.6, 1.6, -5.8, -3.3))                 # the latch, under the plug
    b.add("matte", (0.10, 0.35, 0.70), soft_box(11.5, 24.0, -4.6, 4.6, -3.6, 3.6, 1.2))
    b.add("matte", (0.10, 0.35, 0.70), tube(np.array([(23.0, 0.0, 0.0), (40.0, 0.0, 0.0), (62.0, 0.0, -4.0), (84.0, 0.0, -16.0), (104.0, 0.0, -36.0)]), 2.9))
    add_body("prop_lan_plug", Body().put(b, frame((CX0 + 87.0, CY1 - 10.3, Z_CTOP + 8.4), (1, 0, 0))), group="head")


def pick():
    """The toothpick that pushes the knot of the cord into the gap of the end block (G1b), from behind and above."""
    a = math.radians(WRAP[0] + P.NOD_MAX)                                         # where the knot is with the head at -40 deg
    tip = np.array([P.CORD_R * math.cos(a), P.CORD_Y, ZP + P.CORD_R * math.sin(a)])
    d = unit((-0.55, 0.0, 0.83))
    add("prop_pick", merge(lathe(tip + 0.8 * d, d, [(0.0, 0.0), (6.0, 1.0), (64.0, 1.0), (64.0, 0.0)], 12)), WOOD, look="matte")


def loose_cable(k):
    """The points of the cable of element k while the plate lies on the table: from the film over the plate, between two fins and out,
    in waves that make it CABLE_L long."""
    x, y = ring_pt(k, 1.0)
    a0, z = math.degrees(math.atan2(y, x)), P.tier_z(k)

    def path(wave):
        pts = [(53.0, 0.0, 0.0), (43.0, 7.0, 0.2), (45.0, 17.0, 0.4), (58.0, 22.5, 0.6), (74.0, 22.0, 0.8), (88.0, 9.0, 0.8)]
        pts += [(96.0 + 80.0 * u, math.degrees(wave * math.sin(4.0 * math.pi * u) / (96.0 + 80.0 * u)), 0.8 - 8.0 * u)
                for u in np.linspace(0.0, 1.0, 17)]
        polar = [(r * math.cos(math.radians(a0 + a)), r * math.sin(math.radians(a0 + a)), z + dz) for r, a, dz in pts]
        return smooth_pts(polar)[0]
    wave = 2.0
    while np.linalg.norm(np.diff(path(wave), axis=0), axis=1).sum() < CABLE_L and wave < 60.0:
        wave += 1.0
    return path(wave)


def tag_at(k, back=20.0):
    """Where the number tag of element k goes, 2 cm from the connector: (the point, the way the cable runs there)."""
    pts = loose_cable(k)[::-1]
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    i = int(np.searchsorted(s, back))
    return pts[i], unit(pts[i - 1] - pts[i])


def cables_and_tags():
    """The cables of a plate before they are gathered (prop_cables_up, prop_cables_lo) and a number tag of masking tape on each: 12 mm of
    tape wound tightly round the cable, because a flag would not pass the holes beside the other cables."""
    for name, k0 in (("prop_cables_up", 0), ("prop_cables_lo", 1)):
        b = Body()
        for k in range(k0, 16, 2):
            pts = loose_cable(k)
            b.add("matte", COAX, tube(pts, 0.8))
            b.add("metal", GOLD, cyl(pts[-1] - [0.0, 0.0, 1.0], pts[-1] + [0.0, 0.0, 1.4], 2.0, 20))
            at, way = tag_at(k)
            flag = Body().add("matte", TAPE, cyl((-6.0, 0.0, 0.0), (6.0, 0.0, 0.0), 1.25, 20))
            add_body(f"prop_tag_{k:02d}", Body().put(flag, frame(tuple(at), tuple(way), (0, 0, 1))))
        add_body(name, b)


def weight():
    """C0: 370 g on an arm of 10 cm on the shaft of the gearbox, which must not turn."""
    y, z = 84.0, P.ZP
    b = Body().add("metal", (0.62, 0.64, 0.68), cyl((0, y - 4.0, z), (0, y + 4.0, z), 8.0, 32), box(0.0, 104.0, y - 2.0, y + 2.0, z - 4.0, z + 4.0))
    b.add("matte", THREAD, tube(np.array([(100.0, y, z - 3.0), (100.0, y, z - 48.0)]), 0.6))
    b.add("metal", (0.35, 0.37, 0.41), cyl((100.0, y, z - 78.0), (100.0, y, z - 48.0), 15.0, 40))
    add_body("prop_weight", b)


def block():
    """F4 to F7: what holds the right side of the head box up until the shaft of the gearbox is in the hub."""
    add_body("prop_block", Body().add("matte", (0.80, 0.68, 0.50), box(-26.0, 26.0, 30.0, 66.0, P.DECK_Z1, P.Z_BOT - 0.3)))


def props():
    tools()
    pick()
    cells()
    threads()
    arrows()
    lan_plug()
    cables_and_tags()
    weight()
    block()
