"""Builds the assembly scene: printed parts from the CAD, bought parts, screws, the bias spring with its cord, the wall and the
marks of the wiring steps.  The wires are in scene_wires.py, the tools and other helpers in scene_props.py.  build() fills
scene_items.SCENE; everything is hidden at first."""
import math

import numpy as np

from bought_parts import parts
from fin_table import fin_table
from loose_jumpers import LOOSE
from parts_common import FLOOR, P, Z_ADXL, Z_CTOP, Z_PICO, ZP, Body, frame
from parts_drive import PIN_LOCKED, PIN_UP, cup_lever, suction_cup
from parts_power import Z_BASE
from scene_items import SCENE, add, add_body, add_wire, cad_poly
from scene_props import props
from scene_places import (BUNDLE_HOLE, BUNDLE_RING, BUTTRESS_PTS, BY, CARRIER_PTS, CORD_BACK, CORD_BACK_FOOT, CORD_W, CORNERS, COVER_PTS, COVER_SET, DECK_HINGE, DECK_SET,
                          FEET, G, HUB_PTS, PICO_PTS, PLUNGERS, SLEEVE_PTS, TRUN_PTS, WRAP, YC_L, YS, Z_RIM, Z_TOP, cord_below, spine_x)
from scene_style import CORD, GROUT, GUIDE, MARK, NYLON, PEG, STEEL, TIE, WALL, WIRE, pla
from scene_wires import antenna_cables, base_wires, jumpers, motor_wires, pigtail_ways, power_wires, signal_wires, test_wires
from shapes import box, cyl, hex_bolt, hexnut, lathe, merge, screw_mark, screw_pd, soft_box, sphere, unit


def marker_cells(mid):
    """6 x 6 cells of ArUco DICT_4X4_50 marker mid (True = black)."""
    import cv2
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    img = cv2.aruco.generateImageMarker(d, mid, 6, borderBits=1)
    return img < 128


def printed_meshes():
    """Name -> surface of every printed part in its place (hardware/cad/printed_parts.py)."""
    return {n: cad_poly(shape, 0.12 if n in COVER_SET else 0.25) for n, shape in P.all_world().items()}


def printed():
    """The printed parts in the two colours of the receiver (scene_style.pla)."""
    for n, pd in printed_meshes().items():
        add(n, pd, pla(n), group="wall" if n[0] == "W" else "base" if n[0] == "B" else "head", look="matte")
    for n in ("H17_lock_ring_upper", "H18_lock_ring_lower"):              # twist rings turn about the z axis
        it = SCENE[n]
        it.axis, it.head, it.length = np.array([0.0, 0.0, 1.0]), np.zeros(3), 0.0
    for n in DECK_SET[:1]:                                                 # F2 stands the deck up about its drop hole
        SCENE[n].axis, SCENE[n].head, SCENE[n].length = np.array([1.0, 0.0, 0.0]), np.array(DECK_HINGE), 0.0
    it = SCENE["H24_window_cover"]                                         # it swings in about its left edge (D12)
    it.axis, it.head, it.length = np.array([0.0, 0.0, 1.0]), np.array([P.BX, P.WIN_Y[0] - 2.5, 0.0]), 0.0


def bought():
    """The bought parts, in the look of their seller photos (bought_parts.py)."""
    drive = ("gearbox", "dshaft", "motor", "motor_caps")
    base = ("bank", "pdtrig", "dip", "pswitch", "pswitch_on", "pswitch_tabs", "feet", "usbc_cable", "usbc_cable_out", "usbc_cable_in", "p1_tape", "test_bank_door",
            "test_bank", "test_p1", "test_pd")
    for n, body in parts().items():
        add_body(n, body, group="drive" if n in drive else "" if n in base else "head")
    for code, _, _ in LOOSE.values():                                      # the loose plugs turn about the axis of their jack
        m, u, _ = P.rf_plugs()[code]
        it = SCENE[f"jplug_{code.lower()}"]
        it.axis, it.head, it.length = unit(u), np.array(m, float), 0.0
    px0, px1 = P.PD_ROOM[:2]
    zf = Z_BASE
    add_wire("tie_pd", [(px0 - 2.3, P.PD_TIE_Y, zf - 0.8), (px0 - 2.3, P.PD_TIE_Y, zf + 7.2), (px1 + 2.3, P.PD_TIE_Y, zf + 7.2),
                        (px1 + 2.3, P.PD_TIE_Y, zf - 0.8), (px0 - 2.3, P.PD_TIE_Y, zf - 0.8)], TIE, 0.7)


def markers():
    """The two AR marker cards in their holders on the front face of the base."""
    for i, mid in enumerate((10, 11)):                                       # AR marker cards in their holders
        y = P.MARK_Y[i]
        h = P.MARK_CARD / 2.0
        xc = P.PL_X + 0.3
        cells = marker_cells(mid)
        blk = []
        s_ = 18.0 / 6.0
        for r_ in range(6):
            for c_ in range(6):
                if cells[r_, c_]:
                    yy0 = y - 9.0 + s_ * c_
                    zz1 = P.MARK_Z + 9.0 - s_ * r_
                    blk.append(box(xc + 0.25, xc + 0.35, yy0, yy0 + s_, zz1 - s_, zz1))
        add(f"marker_{mid}", box(xc, xc + 0.25, y - h, y + h, P.MARK_Z - h, P.MARK_Z + h), (0.99, 0.99, 0.99), look="matte")
        add(f"marker_{mid}_ink", merge(*blk), (0.05, 0.05, 0.06), look="matte")


def scr(name, head, axis, length, kind, color, group="head"):
    """A screw: head = the point under (pan) or on (flat) its head, axis = the way it goes in."""
    it = add(name, screw_pd(head, axis, length, kind), color, group=group, look="metal" if color is STEEL else "plastic")
    it.kid(screw_mark(head, axis, kind), (0.03, 0.03, 0.03), "matte")
    it.axis, it.length, it.head = unit(axis), length, np.asarray(head, float)
    return it


def nut(name, c, axis, color, flat, af=5.5, h=2.4, group="head", bore=2.7):
    """A nut about c; flat = the way one of its flat sides looks: the walls of its slot, so that it does not stand in them."""
    it = add(name, hexnut(c, axis, af, h, bore, flat), color, group=group, look="metal" if color is STEEL else "plastic")
    it.axis, it.length, it.head = unit(axis), 0.0, np.asarray(c, float)
    return it


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def fasteners():
    """Screws and nuts at the places that hardware/cad/checks/screw_rooms.py tests.  The names are only for the code: N = plastic
    (near the antennas), S = metal; the words that people read come from assembly_tables.py."""
    for i, (x, y) in enumerate(CORNERS):
        scr(f"N1_{i}", (x, y, Z_TOP), (0, 0, -1), 15.0, "pan", NYLON)
        scr(f"N1c_{i}", (x, y, Z_TOP + P.COV_SEAT + 1.05), (0, 0, -1), 15.0, "pan", NYLON)   # the same screw through the cover (G5)
        nut(f"N1n_{i}", (x, y, Z_RIM - 7.8), Z, NYLON, Y)
    for i, (x, y) in enumerate(SLEEVE_PTS + BUTTRESS_PTS):
        scr(f"N2_{i}", (x, y, Z_TOP + 2.5), (0, 0, -1), 10.0, "pan", NYLON)
        nut(f"N2n_{i}", (x, y, Z_RIM - 1.2), Z, NYLON, Y)
    for i in range(3):                                                       # N4: feet and heads of the posts, N11: their shoulders
        (fx, fy), (sx_, sy_), (tx, ty) = P.post_screws(i)
        scr(f"N4f_{i}", (fx, fy, Z_RIM), Z, 10.0, "flat", NYLON)
        nut(f"N4fn_{i}", (fx, fy, Z_TOP + 3.9), Z, NYLON, Y)
        scr(f"N11_{i}", (sx_, sy_, P.LO_Z1 + P.POST_FOOT), (0, 0, -1), 10.0, "pan", NYLON)
        nut(f"N11n_{i}", (sx_, sy_, P.LO_Z0 - P.POST_ROOF - 1.4), Z, NYLON, Y)
        scr(f"N4h_{i}", (tx, ty, P.UP_Z1), (0, 0, -1), 10.0, "flat", NYLON)
        nut(f"N4hn_{i}", (tx, ty, P.UP_Z0 - 3.9), Z, NYLON, Y)
    for tier, tag in ((1, "u"), (-1, "l")):                                  # N5: twist rings
        zr = P.RING_TOP[tier]
        for i, a in enumerate(P.BOSS_A[tier]):
            x, y = P.BOSS_RAD * math.cos(math.radians(a)), P.BOSS_RAD * math.sin(math.radians(a))
            scr(f"N5{tag}_{i}", (x, y, zr - P.RING_T), (0, 0, 1), 10.0, "pan", NYLON)
            nut(f"N5{tag}n_{i}", (x, y, zr + 3.8), Z, NYLON, (-math.sin(math.radians(a)), math.cos(math.radians(a)), 0))
    scr("N6", (-8.5, 0.0, P.CPIN_Z), (1, 0, 0), 20.0, "pan", NYLON)
    nut("N6n", (9.7, 0.0, P.CPIN_Z), X, NYLON, Y)
    for i, sx in enumerate((-1, 1)):                                         # S15: buck ears
        x = P.BUCK_C[0] + sx * P.BUCK[4] / 2.0
        scr(f"S15_{i}", (x, P.BUCK_C[1], FLOOR + P.BUCK_PAD + P.BUCK_EAR_T), (0, 0, -1), 10.0, "pan", STEEL)
        nut(f"S15n_{i}", (x, P.BUCK_C[1], FLOOR + 1.2), Z, STEEL, X)
    lx0, ly = P.TMC_LUG
    scr("S14", (lx0 + 3.5, ly, FLOOR + 14.6), (0, 0, -1), 10.0, "pan", STEEL)
    nut("S14n", (lx0 + 3.5, ly, FLOOR + 6.4), Z, STEEL, X)
    for i, (x, y) in enumerate(P.ADXL_HOLES):                                # plastic: parts and copper lie beside these holes
        scr(f"N9_{i}", (x, y, Z_ADXL + 1.6), (0, 0, -1), 6.0, "pan", NYLON)
        nut(f"N9n_{i}", (x, y, P.Z_BOT + 1.25), Z, NYLON, X)
    for i, (x, z) in enumerate(HUB_PTS):
        scr(f"S1_{i}", (x, BY + 4.0, z), (0, -1, 0), 10.0 if i < 2 else 12.0, "pan", STEEL)      # the upper two are shorter
        nut(f"S1n_{i}", (x, BY - P.WALL_T - 1.6, z), Y, STEEL, X)
    ys = (P.BY + 4.0 + P.HUB_FACE) / 2.0                                       # set screws: their nuts lie on the outer side of the slots
    for n, a, r, length in (("S2", 90.0, 15.0, 12.0), ("S2b", P.HUB_FRONT_DEG, 14.0, 10.0)):      # tips on the flat and on the round
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        scr(n, (r * c, ys, ZP + r * s), (-c, 0, -s), length, "pan", STEEL)
        nut(f"{n}n", ((P.SET_NUT[1] - 1.3) * c, ys, ZP + (P.SET_NUT[1] - 1.3) * s), (c, 0, s), STEEL, (-s, 0, c))
    for i, (x, z) in enumerate(TRUN_PTS):
        scr(f"S3_{i}", (x, -BY - 2.8, z), (0, 1, 0), 10.0, "flat", STEEL)
        nut(f"S3n_{i}", (x, -BY + P.WALL_T - P.TRUN_NUT + 1.2, z), Y, STEEL, X)
    for i, (x, y) in enumerate(CARRIER_PTS):
        scr(f"S4_{i}", (x, y, Z_CTOP), (0, 0, -1), 10.0, "pan", STEEL)
        nut(f"S4n_{i}", (x, y, FLOOR + P.CARRIER_NUT[1] - 1.3), Z, STEEL, Y)
    for i, (x, y) in enumerate(PICO_PTS):
        scr(f"S5_{i}", (x, y, Z_PICO + 1.0), (0, 0, -1), 5.0, "pan", STEEL)
    for i, (x, y) in enumerate(P.BOSS_PTS):
        scr(f"S6_{i}", (x, y, P.DECK_Z1 - 0.3), (0, 0, -1), 12.0, "flat", STEEL, group="")
        nut(f"S6n_{i}", (x, y, P.DECK_Z0 - 7.65), Z, STEEL, Y, group="")
    for i, (x, z) in enumerate(COVER_PTS):
        scr(f"S7_{i}", (x, P.COVER_Y1, z), (0, -1, 0), 12.0, "pan", STEEL, group="")
        nut(f"S7n_{i}", (x, P.COVER_NUT[1] - 1.3, z), Y, STEEL, Z, group="")
    for i, x in enumerate((-16.0, 16.0)):
        scr(f"S8_{i}", (x, YC_L, ZP + 6.0), (0, 0, -1), 20.0, "pan", STEEL, group="")
        nut(f"S8n_{i}", (x, YC_L, ZP - 8.15), Z, STEEL, X, group="")
    for i, (x, y) in enumerate(FEET):                                        # S9: rubber feet
        scr(f"S9_{i}", (x, y, P.PL_Z0 - 5.0), (0, 0, 1), 12.0, "pan", STEEL, group="")
        nut(f"S9n_{i}", (x, y, Z_BASE + 1.85), Z, STEEL, X, group="")
    for n in DECK_SET[1:]:                                                 # they turn with the deck (F2)
        SCENE[n].axis, SCENE[n].head, SCENE[n].length = np.array([1.0, 0.0, 0.0]), np.array(DECK_HINGE), 0.0


def bias_items():
    """The ball plungers BP1 BP2 (hub) and BP3 (cap B5), the gap gauge T1, the two 623VV pulleys with S11 S12 S13 and
    their washers, the extension spring and the cord in its four shapes: clipped on the back wall of the tray (E8 to F3),
    clipped on the tower top (F3 to G1), tied (G1 on), and its part on the drum (head group, grown with the nod)."""
    def plunger(name, back, axis, out, group):              # M5 body, 3 mm ball `out` mm past its end
        a, n = unit(axis), P.PLUNGER_L
        b = np.asarray(back, float)
        it = add(name, merge(cyl(b, b + a * n, 2.5, 16), sphere(b + a * (n + out - 1.5), 1.5)), STEEL, group=group, look="metal")
        it.axis, it.length, it.head = a, n, b
        return it
    for i, (a_, (x, z)) in enumerate(zip(P.PLUNGER_DEG, PLUNGERS)):    # bodies flush with the face of the hub, balls 1.0 mm proud
        plunger(f"BP{i + 1}", (x, P.HUB_FACE - P.PLUNGER_L, z), (0, 1, 0), 1.0, "head")
        nut(f"BP{i + 1}n", (x, BY + 2.0, z), Y, STEEL, (math.cos(math.radians(a_)), 0, math.sin(math.radians(a_))), 8.0, 4.0, bore=4.6)
    plunger("BP3", (0.0, YC_L, ZP + 9.8 + P.PLUNGER_L), (0, 0, -1), 0.8, "")    # set back one turn: ball 0.2 mm in
    nut("BP3n", (0.0, YC_L, ZP + sum(P.CAP_NUT[:2]) / 2.0), Z, STEEL, X, 8.0, 4.0, "", 4.6)
    add("T1_gap_gauge", cad_poly(P.gap_gauge(), tol=0.15), pla("T1"), look="matte")
    v_ = [(-2.0, 6.0), (-1.5, 6.0), (0.0, 4.5), (1.5, 6.0), (2.0, 6.0), (2.0, 2.6), (2.05, 2.6), (2.05, 1.6)]
    x1, _, z1 = P.PUL1
    x2, y2 = P.PUL2
    cz = P.CORD_Z
    add("pulley1", lathe((x1, P.PUL_Y, z1), (0, 1, 0), [(-2.05, 1.6), (-2.05, 2.6), (-2.0, 2.6)] + v_), STEEL, look="metal")
    add("pulley2", lathe((x2, y2, cz), (0, 0, 1), [(-2.05, 1.6), (-2.05, 2.6), (-2.0, 2.6)] + v_), STEEL, look="metal")
    scr("S11", (x1, P.BAY_Y1 - P.PUL1_BOSS, z1), (0, 1, 0), 12.0, "flat", STEEL, group="")
    w_ = add("washer_s12", cyl((x2, y2, cz + P.PUL_B / 2.0), (x2, y2, cz + P.PUL_B / 2.0 + 0.5), 3.5, 20), STEEL, look="metal")
    w_.axis, w_.head, w_.length = np.array([0.0, 0.0, -1.0]), np.array([x2, y2, cz + P.PUL_B / 2.0 + 0.5]), 0.0   # pulled with S12 on its card
    scr("S12", (x2, y2, cz + P.PUL_B / 2.0 + 0.5), (0, 0, -1), 10.0, "pan", STEEL, group="")
    zh = P.ANCHOR_TOP + P.SPRING[1] / 2.0                   # wire centre of the hooks, on the spring axis
    w_ = add("washer_s13", cyl((P.SPRING_X, P.ANCHOR_Y[0], zh + 0.6), (P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4), 4.5, 20), STEEL, look="metal")
    w_.axis, w_.head, w_.length = np.array([0.0, 0.0, -1.0]), np.array([P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4]), 0.0
    scr("S13", (P.SPRING_X, P.ANCHOR_Y[0], zh + 1.4), (0, 0, -1), 10.0, "pan", STEEL, group="")
    # the spring at its free length (the cord is tied at -40 deg so that it just starts to pull there): far hook round S13,
    # close-wound body, near hook where the cord is tied. Weights: how much each point follows the near hook (along +y)
    re_ = (P.SPRING[0] - P.SPRING[1]) / 2.0
    xs_, yf, yn = P.SPRING_X, P.ANCHOR_Y[0], P.spring_hook_y(-P.NOD_MAX)
    pts, w = [], []
    for j in range(25):
        f = 2.0 * math.pi * j / 24
        pts.append((xs_ - re_ * math.sin(f), yf + re_ * math.cos(f), zh))
        w.append(0.0)
    yb0, yb1 = yf + re_ + P.SPRING[1] * 0.5, yn - 2.0 * re_ - P.SPRING[1] * 0.5     # body between the two hooks
    nt = max(1, int(round((yb1 - yb0) / P.SPRING[1])))
    m_ = 12
    for j in range(nt * m_ + 1):
        f = j / (nt * m_)
        a_ = 2.0 * math.pi * nt * f
        pts.append((xs_ + re_ * math.cos(a_), yb0 + (yb1 - yb0) * f, zh + re_ * math.sin(a_)))
        w.append(f)
    for j in range(25):
        f = 2.0 * math.pi * j / 24
        pts.append((xs_ + re_ * math.sin(f), yn - re_ - re_ * math.cos(f), zh))
        w.append(1.0)
    it = add_wire("spring", pts, STEEL, r=P.SPRING[1] / 2.0, look="metal")
    it.sw, it.sdir = np.array(w), np.array([0.0, 1.0, 0.0])
    # the cord: (a) E8: up from pulley 1 and over the back wall of the tray, clipped there; (b) F3: up through the motor
    # cavity of the deck past the drum, clipped on the tower top; (c) G1: tied, from the drum at 180 deg (world) down
    below = cord_below()
    xr = -P.CORD_R                                           # the cord stands at x -21.77 above pulley 1
    zw = P.DECK_Z0 + 6.0
    add_wire("cord_wall", below + [(xr, P.PUL_Y, zw - 2.0), (xr - 3.0, P.PUL_Y, zw), (-P.PL_X + 1.2, P.PUL_Y, zw),
                                   (-P.PL_X - 1.0, P.PUL_Y, zw - 2.0), (-P.PL_X - 1.0, P.PUL_Y, P.DECK_Z0 - 1.5)], CORD, CORD_W)
    add("clip_wall", merge(box(-P.PL_X - 3.5, -P.PL_X - 1.6, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 - 3.5, P.DECK_Z0 + 7.5),
                           box(-P.PL_X + P.PL_WALL + 0.1, -P.PL_X + P.PL_WALL + 2.0, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 - 3.5,
                               P.DECK_Z0 + 7.5),
                           box(-P.PL_X - 3.5, -P.PL_X + P.PL_WALL + 2.0, P.PUL_Y - 4.5, P.PUL_Y + 4.5, P.DECK_Z0 + 5.0,
                               P.DECK_Z0 + 7.5)), PEG)
    zt_ = P.TOWER_R_TOP
    add_wire("cord_up", below + [(xr - 4.0, P.PUL_Y, zt_ + 8.0)], CORD, CORD_W)
    xa, xb = xr - 11.0, xr - 1.4                             # beside the drum, which comes down here (F4), and the gap gauge (F8)
    add("clip_top", merge(box(xa, xb, P.PUL_Y - 2.5, P.PUL_Y - 0.6, zt_ - 4.0, zt_ + 11.0),
                          box(xa, xb, P.TOWER_R_Y0 + 2.6, P.TOWER_R_Y0 + 4.5, zt_ - 4.0, zt_ + 11.0),
                          box(xa, xb, P.PUL_Y - 2.5, P.TOWER_R_Y0 + 4.5, zt_ + 8.5, zt_ + 11.0)), PEG)
    tied = below + [(xr, P.CORD_Y, ZP)]
    it = add_wire("cord_tied", tied, CORD, CORD_W)
    it.sw, it.sdir = np.array([1.0] + [0.0] * (len(tied) - 1)), np.array([0.0, 1.0, 0.0])   # only the spring end moves
    wrap = [(P.CORD_R * math.cos(math.radians(a)), P.CORD_Y, ZP + P.CORD_R * math.sin(math.radians(a)))
            for a in np.linspace(WRAP[0], WRAP[1], 112)]
    add_wire("cord_wrap", wrap, CORD, CORD_W, group="head")
    a0 = math.radians(WRAP[0])
    add("cord_knot", sphere((P.CORD_R * math.cos(a0), P.CORD_Y, ZP + P.CORD_R * math.sin(a0)), 1.2, 10), CORD, group="head")
    # tying it (G1b): two marks on the cord held straight up, at the top of the tower and 13 mm under it; then the cord laid back
    # over the rear edge of the base, where the lower mark comes out behind the box and the knot is made
    add("cord_marks", merge(*[cyl((xr, P.PUL_Y, z - 1.0), (xr, P.PUL_Y, z + 1.0), 1.0, 12) for z in (zt_, zt_ - 13.0)]), MARK, look="matte")
    foot, knot = CORD_BACK_FOOT, CORD_BACK
    lean = unit(knot - foot)
    end = knot + 21.0 * lean
    add_wire("cord_back", below + [tuple(foot - [0.0, 0.0, 6.0]), tuple(foot), tuple(knot), tuple(end)], CORD, CORD_W)
    add("cord_back_marks", merge(*[cyl(knot + (d - 1.0) * lean, knot + (d + 1.0) * lean, 1.0, 12) for d in (0.0, 13.0)]), MARK, look="matte")
    add("cord_back_knot", merge(sphere(knot, 1.8, 12), sphere(knot + 1.4 * lean, 1.4, 12)), CORD)


WALL_X = P.WALL_X - P.CUP_POST_H               # face of the wall: the posts of the suction cups hold the bracket in front of it
RAIL_X, RAIL_Z, RAIL_R = WALL_X + 45.0, 110.0, 8.0                    # a towel rail, for the safety cord


def wall():
    """What H1 to H4 need: a tiled wall with a towel rail, two suction cups with their levers, the bolts S10 that hold them on
    the bracket W1, and the safety cord."""
    yc = (P.PL_Y0 + P.PL_Y1) / 2.0
    dz = -P.BASE_DROP - P.BASE_DEEPER
    tiles, joints = Body(), ((-190.0, yc - 150.0, yc + 150.0, 240.0), (-420.0, -352.0, 170.0))      # tiles 300 mm wide, 600 mm high
    for y0, y1 in zip(joints[0], joints[0][1:]):
        for z0, z1 in zip(joints[1], joints[1][1:]):
            tiles.add("plastic", WALL, soft_box(WALL_X - 8.0, WALL_X, y0 + 1.0, y1 - 1.0, z0 + 1.0, z1 - 1.0, 0.5))
    tiles.add("matte", GROUT, box(WALL_X - 12.0, WALL_X - 0.8, joints[0][0], joints[0][-1], joints[1][0], joints[1][-1]))
    add_body("wall", tiles, group="wallplane")
    ya, yb = yc - 125.0, yc + 125.0
    rail = Body().add("metal", STEEL, cyl((RAIL_X, ya, RAIL_Z), (RAIL_X, yb, RAIL_Z), RAIL_R, 28),
                      *[cyl((WALL_X, y, RAIL_Z), (RAIL_X, y, RAIL_Z), 6.0, 24) for y in (ya + 12.0, yb - 12.0)],
                      *[cyl((WALL_X, y, RAIL_Z), (WALL_X + 4.0, y, RAIL_Z), 14.0, 32) for y in (ya + 12.0, yb - 12.0)])
    add_body("towel_rail", rail, group="wallplane")

    for i, (z, way) in enumerate(((-140.0 + dz, -1.0), (-250.0 + dz, 1.0))):     # the upper cup upside down: its lever points up
        at = frame((WALL_X, yc, z), (1, 0, 0), (0, 0, way))
        add_body(f"cup_{i}", Body().put(suction_cup(), at), group="wall")
        it = add_body(f"cup_lever_{i}", Body().put(cup_lever(), at), group="wall")
        it.axis, it.length = np.array([0.0, -way, 0.0]), 0.0                     # turned about its pin by +90 deg it stands up
        it.head = np.array([WALL_X + PIN_LOCKED, yc, z - way * P.CUP_PIN])
        turn = np.array([[0.0, 0.0, -way], [0.0, 1.0, 0.0], [way, 0.0, 0.0]])     # cup and lever as one, its lever up: turned onto S10 (H1)
        up = (turn, it.head + [PIN_UP - PIN_LOCKED, 0.0, 0.0] - turn @ it.head)
        whole = Body().put(suction_cup(), at).put(Body().put(cup_lever(), at), up)
        it = add_body(f"cup_{i}_loose", whole, group="wall")
        it.axis, it.length, it.head = np.array([1.0, 0.0, 0.0]), 0.0, np.array([P.WALL_X, yc, z])
        head = (P.WALL_X + 2.0, yc, z)                                           # in the hexagon seat of the bracket
        it = add(f"S10_{i}", hex_bolt(head, (-1, 0, 0), 10.0), STEEL, group="wall", look="metal")
        it.axis, it.length, it.head = np.array([-1.0, 0.0, 0.0]), 10.0, np.array(head)

    zh, r = -121.0 + dz, RAIL_R + 1.2                                            # the holes in the upper corners of the bracket
    wrap = [(RAIL_X + r * math.cos(a), yc + 8.0 * s, RAIL_Z + r * math.sin(a))   # one and a half turns round the rail
            for s, a in zip(np.linspace(-1.0, 1.0, 19), np.linspace(math.pi, -2.0 * math.pi, 19))]
    ends = [[(P.WALL_X + 8.0, y, zh), (P.WALL_X + 2.0, y, zh), (P.WALL_X - 5.0, y, zh + 5.0), (P.WALL_X - 7.0, y, zh + 16.0)]
            for y in (yc - 44.0, yc + 44.0)]
    add_wire("lanyard", ends[0] + wrap + ends[1][::-1], WIRE["blue"], 1.2, "wall", k=0.9, look="matte")
    add("lanyard_knots", merge(*[sphere((P.WALL_X + 8.6, y, zh), 3.2) for y in (yc - 44.0, yc + 44.0)]), WIRE["blue"],
        group="wall", look="matte")


def guide_marks():
    """Marks for the wiring steps (spine band, bundle holes) - drawn only in D7 and D10."""
    def outline(x0, x1, y0, y1, z, w=1.3, h=0.7):
        return merge(box(x0 - w, x1 + w, y0 - w, y0, z, z + h), box(x0 - w, x1 + w, y1, y1 + w, z, z + h),
                     box(x0 - w, x0, y0, y1, z, z + h), box(x1, x1 + w, y0, y1, z, z + h))
    for tag, k0 in (("lo", 1), ("up", 0)):
        zt = P.tier_z(k0)
        x1 = max(spine_x(k) for k in range(k0, 16, 2)) + 3.0
        add(f"guide_spine_{tag}", box(G[0] - 1.0, x1, YS - 2.6, YS + 2.6, zt - 0.95, zt - 0.4), GUIDE, opacity=0.7, group="head", look="matte")
        add(f"guide_hole_{tag}", outline(*BUNDLE_RING, zt - 0.95), GUIDE, group="head", look="matte")
    add("guide_hole_mid", outline(*BUNDLE_HOLE, -1.0), GUIDE, group="head", look="matte")
    add("guide_hole_lid", outline(*BUNDLE_HOLE, Z_TOP), GUIDE, group="head", look="matte")
    x0, x1, gy = BUNDLE_HOLE[0] + 1.0, BUNDLE_HOLE[1] - 1.0, YS   # the way the bundle goes down, through the holes and between the rails
    add("guide_drop_lo", box(x0, x1, gy - 2.4, gy + 2.4, Z_TOP - 6.0, P.tier_z(1) - 1.0), GUIDE, opacity=0.3, group="head", look="matte")
    add("guide_drop_up", box(x0, x1, gy - 2.4, gy + 2.4, P.tier_z(1) - 1.0, P.tier_z(0) - 1.0), GUIDE, opacity=0.3, group="head",
        look="matte")


def build():
    """Everything of the scene, hidden at first."""
    printed()
    bought()
    antenna_cables()
    jumpers()
    signal_wires()
    power_wires()
    pigtail_ways()
    motor_wires()
    base_wires()
    test_wires()
    markers()
    fasteners()
    bias_items()
    wall()
    guide_marks()
    props()
    fin_table()
