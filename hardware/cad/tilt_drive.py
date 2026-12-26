"""Nod drive between the head and the base: hub H4, cord drum H23 with the path of the cord and its spring, hollow left
trunnion H5 with its clip H6, and the gap gauge T1 (a tool)."""
import math

import cadquery as cq

from dimensions import (
    ANCHOR_Y, BY, CLIP_GROOVE, CORD_R, CORD_Y, CORD_Z, DRUM_ARC, DRUM_END, DRUM_LEAD, DRUM_POCKET_R, DRUM_POCKET_Y,
    DRUM_R, DRUM_Y, GAUGE_T, GROOVE_R, GROOVE_Y, HUB_FACE, HUB_FRONT_DEG, HUB_R, HUB_SCREW_DEG, KEY_DEG, KEY_R, KEY_W,
    NOD_MAX, PLUNGER_DEG, PLUNGER_HOLE, PLUNGER_NUT, PLUNGER_R, PUL1, PUL2, PUL_R, PUL_Y, SET_NUT, SLIT, SPRING,
    SPRING_X, TOWER_R_TOP, TRUN_END, TRUN_FLANGE_R, TRUN_SCREW_DEG, WIRE_SLOT, WIRE_SLOT_TOP, WIRE_SLOT_Y, ZP)
from solids import B, C, D, K, U, XZ, about_axis, sector, text


def plunger_seat(a):
    """Cut for one ball plunger of the hub, at the angle a: hexagon for the M5 nut in the back face (a flat toward the axis,
    0.4 mm lead-in) and the hole of the body. The hub prints on its back face, so the ceiling of the hexagon has two steps
    of one layer: a slot as wide as the hole, then a square. Every line of them is a bridge between two walls."""
    af, d = PLUNGER_NUT
    x, z = PLUNGER_R, ZP
    s = [_hexagon(x, z, af + 0.8, af, BY - 0.01, BY + 0.4), _hexagon(x, z, af, af, BY + 0.39, BY + d),
         _hexagon(x, z, af, af, BY + d - 0.01, BY + d + 0.2).intersect(B(x - 9.0, x + 9.0, BY, HUB_FACE, z - PLUNGER_HOLE, z + PLUNGER_HOLE)),
         B(x - PLUNGER_HOLE, x + PLUNGER_HOLE, BY + d, BY + d + 0.4, z - PLUNGER_HOLE, z + PLUNGER_HOLE),
         C(PLUNGER_HOLE, (x, BY - 0.1, z), (x, HUB_FACE + 0.1, z))]
    return about_axis(U(*s), a)


def _hexagon(x, z, af0, af1, y0, y1):
    """Hexagon round the axis (x, z) from y0 (af0 across the flats) to y1 (af1), two flats across x."""
    def wire(y, af):
        r = af / math.sqrt(3.0)
        pts = [(x + r * math.cos(math.radians(30 + 60 * k)), y, z + r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
        return cq.Wire.makePolygon([cq.Vector(*p) for p in pts], close=True)
    return cq.Solid.makeLoft([wire(y0, af0), wire(y1, af1)], True)


def set_screw_seat(a, r_tip, ys):
    """Cut for a set screw of the hub that points at the axis from the angle a: hole of 3.4 mm, slot for its M3 nut (open at the
    face of the hub, two flats of the nut on its sides, the bottom follows the corner between them)."""
    r0, r1 = SET_NUT
    e, h, w = 3.175 + 0.15, 1.5875 + 0.15, 2.85
    nut = cq.Workplane("YZ", origin=(r0, 0, 0)).polyline(
        [(HUB_FACE + 0.1, ZP - w), (ys - h, ZP - w), (ys - e, ZP), (ys - h, ZP + w), (HUB_FACE + 0.1, ZP + w)]).close().extrude(r1 - r0).val()
    return about_axis(U(nut, C(1.7, (r_tip, ys, ZP), (13.1, ys, ZP))), a)


def hub_right():
    """H4: D-shaft hub on the right wall; 4 x M3 into the nuts of the wall pad; two M3 set screws in steel nuts.
    The upper one, on the flat, is an M3 x 12: an M3 x 10 would end exactly on the flat with 0 mm to spare, so it could not
    clamp and the D could turn about +-4.5 deg in its 0.1 mm gaps. The front one, an M3 x 10 a little low (HUB_FRONT_DEG),
    presses on the round part, so that the two together push the shaft into the back of the hole. The nuts pull on 4.3 mm of
    plastic (r 8.7 to 13).
    A key rib for the drum ring H23 (KEY_DEG) and two M5 ball plungers (PLUNGER_*) in steel nuts, set from the back before the hub
    goes on the box: their balls press the tower wall, so the head is pushed toward -y and the output shaft and the gearbox body
    rest against the wall without axial play."""
    s = U(C(HUB_R, (0, BY, ZP), (0, BY + 4.0, ZP)), C(13.0, (0, BY + 4.0, ZP), (0, HUB_FACE, ZP)),
          about_axis(B(12.8, KEY_R, BY + 4.0 - 0.01, HUB_FACE, ZP - KEY_W / 2.0, ZP + KEY_W / 2.0), KEY_DEG))
    cut = [plunger_seat(a) for a in PLUNGER_DEG]
    for a in HUB_SCREW_DEG:
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 0.1, z), (x, BY + 4.1, z)))
    # D hole: 8.2 mm round with the flat 3.1 mm above the axis (shaft D8 with 7 mm across the flat), 9.3 mm deep
    dh = D(C(4.1, (0, HUB_FACE + 0.1, ZP), (0, HUB_FACE - 9.3, ZP)),
           B(-5, 5, HUB_FACE - 9.4, HUB_FACE + 0.2, ZP + 3.1, ZP + 5))
    cut.append(dh)
    ys = (BY + 4.0 + HUB_FACE) / 2.0
    cut += [set_screw_seat(90.0, 2.5, ys), set_screw_seat(HUB_FRONT_DEG, 3.5, ys)]
    for t in (math.radians(90.0), math.radians(HUB_FRONT_DEG)):    # their pan heads are up to 6.0 mm wide: a 0.4 mm hollow in the flange
        u = (math.cos(t), math.sin(t))
        cut.append(C(3.3, (13.0 * u[0], ys, ZP + 13.0 * u[1]), ((HUB_R + 1.0) * u[0], ys, ZP + (HUB_R + 1.0) * u[1])))
    return D(s, *cut)


def drum():
    """H23: drum ring of the bias cord, slid onto the hub boss after the four screws of the hub are tight and before the head goes
    into the towers. A C ring (DRUM_ARC) keyed on the rib of the hub; loose pockets over three of their pan heads; the cord
    groove (floor r GROOVE_R, 45 deg roof on the +y side) ends at a block whose slit takes the cord, and the stopper knot
    of the cord sits on the 112 deg face of the block in the opening. The cord pull presses the ring onto the boss and the
    key, so it cannot rattle; along y it stays between the hub flange (0.1 mm) and the tower wall (0.9 mm)."""
    r0, r1 = DRUM_R
    y0, y1 = DRUM_Y
    a0, a1 = DRUM_ARC
    prof = [(r0, y0), (r1, y0), (r1, GROOVE_Y[0]), (GROOVE_R, GROOVE_Y[0]), (GROOVE_R, GROOVE_Y[1]),
            (r1, GROOVE_Y[1] + (r1 - GROOVE_R)), (r1, y1), (r0, y1)]
    ring = cq.Workplane("XY").polyline(prof).close().revolve(360.0, (0, 0, 0), (0, 1, 0)).val().translate(cq.Vector(0, 0, ZP))
    full = D(C(r1, (0, y0, ZP), (0, y1, ZP)), C(r0, (0, y0 - 1.0, ZP), (0, y1 + 1.0, ZP)))
    s = U(ring.intersect(sector(a0 + DRUM_END, a1, y0 - 1.0, y1 + 1.0)), full.intersect(sector(a0, a0 + DRUM_END + 0.01, y0 - 1.0, y1 + 1.0)))
    cut = [about_axis(B(r0 - 0.3, KEY_R + 0.25, y0 - 0.1, y1 + 0.1, ZP - KEY_W / 2.0 - 0.15, ZP + KEY_W / 2.0 + 0.15), KEY_DEG),
           cq.Solid.makeCone(r0 + DRUM_LEAD + 0.1, r0, DRUM_LEAD + 0.1, cq.Vector(0, y0 - 0.1, ZP), cq.Vector(0, 1, 0))]
    for a in HUB_SCREW_DEG[1:]:
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(DRUM_POCKET_R, (x, y0 - 0.1, z), (x, DRUM_POCKET_Y, z)))
    slit = D(C(r1 + 1.0, (0, SLIT[1], ZP), (0, SLIT[2], ZP)), C(SLIT[0], (0, SLIT[1] - 0.1, ZP), (0, SLIT[2] + 0.1, ZP)))
    cut.append(slit.intersect(sector(a0 - 2.0, a0 + DRUM_END + 0.5, SLIT[1] - 0.1, SLIT[2] + 0.1)))
    return D(s, *cut)


def cord_path(deg=0.0):
    """Centre line of the bias cord at nod deg (design values): list of (name, points). On the drum from the end block to
    the tangent point at 180 deg (world), straight down to pulley 1, a quarter round it, along -x to pulley 2, a quarter
    round it, along -y to the near hook of the spring. Used by check_part_geometry.py and weight_torque_tipover.py."""
    out = []
    a_knot = DRUM_ARC[0] - deg                                                  # world angle of the knot face
    n = 24
    arc = [(CORD_R * math.cos(math.radians(a_knot + (180.0 - a_knot) * i / n)), CORD_Y,
            ZP + CORD_R * math.sin(math.radians(a_knot + (180.0 - a_knot) * i / n))) for i in range(n + 1)]
    out.append(("drum", arc))
    out.append(("drop", [(-CORD_R, CORD_Y, ZP), (-CORD_R, PUL_Y, PUL1[2])]))
    q1 = [(PUL1[0] + PUL_R * math.cos(math.radians(-90.0 * i / 8)), PUL_Y, PUL1[2] + PUL_R * math.sin(math.radians(-90.0 * i / 8)))
          for i in range(9)]
    out.append(("pulley 1", q1))
    out.append(("run -x", [(PUL1[0], PUL_Y, CORD_Z), (PUL2[0], PUL_Y, CORD_Z)]))
    q2 = [(PUL2[0] + PUL_R * math.cos(math.radians(90.0 + 90.0 * i / 8)), PUL2[1] + PUL_R * math.sin(math.radians(90.0 + 90.0 * i / 8)),
           CORD_Z) for i in range(9)]
    out.append(("pulley 2", q2))
    out.append(("run -y", [(SPRING_X, PUL2[1], CORD_Z), (SPRING_X, spring_hook_y(deg), CORD_Z)]))
    return out


def spring_stretch(deg):
    """Extension of the spring beyond its free length at nod deg (mm): zero at -NOD_MAX (the cord is tied so that the
    spring just starts to pull there), CORD_R x angle above it."""
    return CORD_R * math.radians(deg + NOD_MAX)


def spring_hook_y(deg):
    """y of the near hook of the spring (the cord end) at nod deg, with the far hook on the first anchor hole."""
    return ANCHOR_Y[0] + SPRING[2] + spring_stretch(deg)


def gap_gauge():
    """T1 (tool): a GAUGE_T (0.8 mm) strip that stands between the hub face and the tower wall at x -11..-5 while the set
    screws of the hub are tightened (assembly step F8), with a handle above the tower top. Clear of the ball plungers and the
    head of the upper set screw. Not part of the receiver: kept out of all_world()."""
    strip = B(-11.0, -5.0, HUB_FACE, HUB_FACE + GAUGE_T, ZP + 1.0, TOWER_R_TOP + 6.0)
    handle = B(-20.0, 4.0, HUB_FACE - 2.0, HUB_FACE + GAUGE_T, TOWER_R_TOP + 6.0 - 0.01, TOWER_R_TOP + 20.0, rz=0.0)
    s = U(strip, handle)
    try:                                                                         # mark it, so that it is not taken for scrap
        s = D(s, text(f"{GAUGE_T:.1f}", 6.0, 0.6, (-8.0, HUB_FACE - 2.0 + 0.5, TOWER_R_TOP + 13.0), plane="XZ"))
    except Exception:
        pass
    return s


def trunnion_left():
    """H5: hollow trunnion on the left wall: the 6 wires (15 V, GND, motor x 4) pass inside it."""
    s = U(C(TRUN_FLANGE_R, (0, -BY, ZP), (0, -BY - 3.0, ZP)), C(9.0, (0, -BY - 3.0, ZP), (0, TRUN_END, ZP)))
    cut = [C(6.25, (0, -BY + 0.1, ZP), (0, TRUN_END - 0.1, ZP))]
    for a in TRUN_SCREW_DEG:                                                     # M3 countersunk, nuts inside the box
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY + 0.1, z), (x, -BY - 3.1, z)))
        cut.append(K(1.7, 3.2, (x, -BY - 1.5, z), (x, -BY - 3.05, z)))
    # wire slot at the bottom, inside the bearing (wires leave downward into the tower groove). It turns with the head:
    # +-WIRE_SLOT deg still overlaps the fixed groove (+-29 deg at the bearing) by 44 deg at +-40 deg, so the 6 wires
    # are not caught between the slot edge and the groove wall (checks/wire_path.py). Toward the outer end it narrows to
    # +-WIRE_SLOT_TOP in 8 steps (about 48 deg overhang when printed flange down): Bambu Studio reports a 100-110 deg flat roof as
    # a floating cantilever, but not a 90 deg one or this narrowing slot.
    r_out = 10.5                                                                # past the 9 mm shaft over the whole angle

    def sector(half, y0, y1):
        pts = [(0.0, 0.0)] + [(r_out * math.sin(math.radians(a)), -r_out * math.cos(math.radians(a)))
                              for a in (-half + half * i / 11.0 for i in range(23))]
        return XZ([(p[0], ZP + p[1]) for p in pts], min(y0, y1), max(y0, y1))
    ya, yb, yc = WIRE_SLOT_Y
    cut.append(sector(WIRE_SLOT, ya, yb))
    for k in range(8):
        cut.append(sector(WIRE_SLOT + (WIRE_SLOT_TOP - WIRE_SLOT) * (k + 1) / 8.0,
                          yb + (yc - yb) * k / 8.0, yb + (yc - yb) * (k + 1) / 8.0))
    # groove for the clip. The core left inside it is 0.1 mm longer at both ends, so that the shaft stays one solid. Printed flange
    # down in 0.2 mm layers the groove comes out 1.8 mm wide for the 1.6 mm clip H6
    cut.append(D(C(9.5, (0, CLIP_GROOVE[0], ZP), (0, CLIP_GROOVE[1], ZP)),
                 C(8.0, (0, CLIP_GROOVE[0] + 0.1, ZP), (0, CLIP_GROOVE[1] - 0.1, ZP))))
    return D(s, *cut)


def trunnion_clip():
    """H6: C clip that keeps the trunnion in the left tower."""
    s = D(C(13.0, (0, -91.35, ZP), (0, -92.95, ZP)), C(8.1, (0, -91.0, ZP), (0, -93.3, ZP)))
    return D(s, B(-6.75, 6.75, -94, -90, ZP - 14, ZP))                            # opening (snaps over the 16 mm groove)
