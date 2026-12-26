"""Section A, wires: the six wires between the head and the base fit through the hollow trunnion, the tower groove and the
deck hole."""
import math

import cadquery as cq

import printed_parts as P
from checks.common import bbox, nod, ok


def _free_section(axis, at, box, solids, th=0.02):
    """Free cross-section (mm2) and its bounding box: a slab of the box, th thick along the axis at 'at', minus the solids."""
    b = list(box)
    i = {"x": 0, "y": 2, "z": 4}[axis]
    b[i], b[i + 1] = at - th / 2.0, at + th / 2.0
    slab = P.B(*b)
    for o in solids:
        slab = slab.cut(o)
    return slab.Volume() / th, bbox(slab)


def _turn_corner(a, b, t):
    """Longest rigid bar of thickness t that turns the corner from a passage a wide into a passage b wide."""
    return min(a / math.cos(q) + b / math.sin(q) - t / (math.sin(q) * math.cos(q)) for q in (math.radians(d / 4.0) for d in range(20, 341)))


# the 6 wires that cross the trunnion, each counted as a square of its outer diameter:
# P2, P3 (22 AWG silicone, 1.7 mm), motor x 4 (1.3 mm)
WIRES_MM2 = 2 * 1.7 ** 2 + 4 * 1.3 ** 2
WIRES_NEED = math.ceil(WIRES_MM2 / 0.40)  # 32 mm2: every part of the path is given 1 / 0.40 times the wires (fill 40 %)
BUNDLE = (4.0, 4.0)                      # the 6 wires as one bundle (4 mm round), taken as a 4 x 4 mm square
MOTOR_PLUG = (13.9, 4.5, 6.0)            # 6-pin housing of the motor cable (JST PH series value; agrees with the photos of the
                                        # bought set within the reading error, not yet held against the part itself)


def wire_path_checks(W):
    """The wires between the head and the base. Path: bore of the hollow trunnion, slot in its wall (turns with
    the head), groove under the left bearing, horizontal run in the fairing, drop hole through the deck into the front
    strip of the tray. The cover B8 closes the open face with 1.5 mm plugs; the wires lie behind them."""
    b2, b8, h5, h6 = W["B2_deck_towers"], W["B8_groove_cover"], W["H5_trunnion_left"], W["H6_trunnion_clip"]
    need = WIRES_NEED
    yp = P.TOWER_L_Y0 + P.B8_PLUG                                  # inner face of the cover plugs
    yi = (yp, P.TOWER_L_Y1 - 0.01)                                 # behind the plugs, inside the left tower
    rz0, rz1 = P.WIRE_RUN_Z
    xm = (P.WIRE_DROP_X[0] + P.WIRE_DROP_X[1]) / 2.0
    parts = [("groove under the bearing", "z", (P.ZP - 14.0 + rz1) / 2.0, (-12.0, 12.0) + yi + (0, 0), (b2, b8)),
             ("horizontal run", "x", (P.TOWER_GROOVE_X + P.WIRE_DROP_X[0]) / 2.0, (0, 0) + yi + (rz0 - 6.0, rz1 + 12.0), (b2, b8)),
             ("drop to the deck", "z", (rz0 + P.DECK_Z1) / 2.0, (xm - 10.0, xm + 10.0) + yi + (0, 0), (b2, b8)),
             ("hole through the deck plate (no plug there)", "z", (P.DECK_Z0 + P.DECK_Z1) / 2.0,
              (xm - 10.0, xm + 10.0, P.TOWER_L_Y0 - 2.0, P.TOWER_L_Y1 - 0.01, 0, 0), (b2, b8))]
    disc = P.C(8.9, (0, -82.01, P.ZP), (0, -81.99, P.ZP)).cut(h5)   # bore of the trunnion, between the box wall and the slot
    bore = 2.0 * math.sqrt(disc.Volume() / 0.02 / math.pi)
    res = [("bore of the trunnion", disc.Volume() / 0.02, bore, bore)]
    for name, axis, at, box, solids in parts:
        a, b = _free_section(axis, at, box, solids)
        sides = sorted(v for v in (b[1] - b[0], b[3] - b[2], b[5] - b[4]) if v > 0.1)
        res.append((name, a, sides[0], sides[1]))
    worst = min(res, key=lambda r: r[1])
    ok(all(r[1] >= need and r[2] >= 5.0 for r in res), f"wire path: free cross-section for the 6 wires ({WIRES_MM2:.1f} mm2 as squares, fill 40 %)",
       "; ".join(f"{n} {a:.1f} mm2 ({s0:.1f} x {s1:.1f})" for (n, a, s0, s1) in res) + f"; need {need} mm2 and 5 mm on the narrow "
       f"side, behind the {P.B8_PLUG} mm plugs of B8; smallest: {worst[0]}")
    # The slot in the trunnion wall is a short window (2.75 mm of wall), and it turns with the head while the groove
    # under it does not. Its free area is taken straight down: the part of the plan (x, y) where a vertical line from
    # the axis into the groove meets nothing (the horizontal sections every 0.25 mm, laid over each other), behind the
    # cover plug. The hard check: the 6 wires as a 4 mm bundle go straight down from the bore into the
    # groove at nod 0 and at both end stops, touching neither the trunnion, the tower nor the cover.
    local = P.B(-14.0, 14.0, P.TOWER_L_Y0 - 3.0, P.TOWER_L_Y1 + 3.0, P.ZP - 20.0, P.ZP + 12.0)
    b2l, b8l = b2.intersect(local), b8.intersect(local)
    slot, fits = {}, {}
    yc = (P.WIRE_SLOT_Y[0] + yp) / 2.0
    for deg in (0, int(P.NOD_MAX), -int(P.NOD_MAX)):
        tr = nod(h5, deg).intersect(local)
        down = P.B(-P.TOWER_GROOVE_X - 0.3, P.TOWER_GROOVE_X + 0.3, yp, P.GROOVE_Y1, -0.5, 0.5)       # the plan, as a 1 mm plate
        for k in range(49):
            z = P.ZP - 0.25 * k
            for o in (tr, b2l, b8l):
                sect = o.intersect(P.B(-12.0, 12.0, yp - 1.0, P.GROOVE_Y1 + 1.0, z - 0.005, z + 0.005))
                for sol in sect.Solids():                # each piece of the section as a prism through the plate
                    if sol.Volume() < 1e-6:
                        continue
                    f = max(sol.Faces(), key=lambda f_: abs(f_.normalAt().z) * f_.Area())
                    prism = cq.Solid.extrudeLinear(f, cq.Vector(0, 0, 3.0))
                    down = down.cut(prism.translate(cq.Vector(0, 0, -bbox(prism)[4] - 1.5)))
        slot[deg] = down.Volume() / 1.0
        free = []
        for i in range(-45, 46):
            x = i / 10.0
            probe = P.B(x - BUNDLE[0] / 2.0, x + BUNDLE[0] / 2.0, yc - BUNDLE[1] / 2.0, yc + BUNDLE[1] / 2.0, P.ZP - 16.0, P.ZP - 4.0)
            if tr.intersect(probe).Volume() < 0.01 and b2l.intersect(probe).Volume() < 0.01 and b8l.intersect(probe).Volume() < 0.01:
                free.append(x)
        fits[deg] = free
    ok(all(fits.values()), "6 wires from the hollow trunnion into the tower groove at nod 0 and at both end stops",
       f"slot +-{P.WIRE_SLOT:.0f} deg (+-{P.WIRE_SLOT_TOP:.0f} at the outer end), groove x +-{P.TOWER_GROOVE_X}; a {BUNDLE[0]} x {BUNDLE[1]} mm "
       f"bundle goes straight down with its centre at " + ", ".join(
           f"{d:+d} deg x {min(f):.1f}..{max(f):.1f}" if f else f"{d:+d} deg nowhere" for d, f in fits.items()))
    play = min((max(f) - min(f)) if f else -1.0 for f in fits.values())
    ok(min(slot.values()) >= need and play >= 1.0, "wire slot in the trunnion wall: free area for the 6 wires (short window, turns with the head)",
       "straight down from the bore into the groove: " +
       ", ".join(f"{a:.1f} mm2 at {d:+d} deg (fill {100.0 * WIRES_MM2 / a:.0f} %)" for d, a in slot.items()) +
       f"; rule {need} mm2 (groove {2 * P.TOWER_GROOVE_X:.0f} x {P.GROOVE_Y1 - yp:.1f} mm behind the plug). "
       f"The bundle has {play:.1f} mm of side play at the end stops. At the first assembly nod the head by "
       f"hand to both stops with all wires in and see that the slot edge does not squeeze them", warn=True)
    # plugs that have to pass (cover B8 off: the groove, the run and the drop are open at the face, wires are laid in)
    win = (bore * math.sin(math.radians(P.WIRE_SLOT)), abs(P.WIRE_SLOT_Y[2] - P.WIRE_SLOT_Y[0]))     # slot window at the bore surface
    hole = (res[4][3], res[4][2])
    turn_m = _turn_corner(bore, win[1], MOTOR_PLUG[1])
    ok(math.hypot(MOTOR_PLUG[2], MOTOR_PLUG[1]) < bore - 1.0 and MOTOR_PLUG[2] <= win[0] - 1.0 and turn_m >= MOTOR_PLUG[0] + 1.0
       and MOTOR_PLUG[2] <= hole[0] - 1.0 and MOTOR_PLUG[1] <= hole[1] - 1.0,
       "motor plug passes the bore, the slot and the deck hole lengthwise",
       f"bore dia {bore:.1f} mm, slot window {win[0]:.1f} x {win[1]:.1f} mm, deck hole {hole[0]:.1f} x {hole[1]:.1f} mm; motor plug "
       f"{MOTOR_PLUG[0]} x {MOTOR_PLUG[1]} x {MOTOR_PLUG[2]:.0f} mm with its long side along the path: up to {turn_m:.1f} mm turns "
       f"(plug size is a series value: measure on arrival)", warn=True)
    # groove cover B8: its plugs press into the groove (ribs only), it keeps clear of the trunnion at every nod and its
    # tongue stands in the opening of the clip H6, so the clip does not turn with the head. W holds it without the ribs
    v_plain = b8.intersect(b2).Volume()
    v_ribs = P.groove_cover(press=True).intersect(b2).Volume() - v_plain
    d_tr, v_tr = 1e9, 0.0
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10):
        tr = nod(h5, deg).intersect(local)
        v_tr += b8l.intersect(tr).Volume()
        d_tr = min(d_tr, b8l.distance(tr))
    d_clip = b8.distance(h6)
    gx = P.TOWER_GROOVE_X
    plug = bbox(b8.intersect(P.B(-gx, gx, P.TOWER_L_Y0 + 0.5, P.TOWER_L_Y0 + P.B8_PLUG + 1.0, -129.5, -128.5)))    # between the ribs
    ok(v_tr < 0.01 and d_tr >= 0.5 and 0.5 <= d_clip <= 1.0 and v_plain < 0.01 and 1.0 <= v_ribs <= 12.0
       and abs((plug[1] - plug[0]) - (2 * gx - 0.2)) < 0.01
       and abs(plug[3] - (P.TOWER_L_Y0 + P.B8_PLUG)) < 0.01,
       "groove cover B8: presses into the groove, clear of the trunnion, keyed in the clip opening",
       f"plug {plug[1] - plug[0]:.1f} mm wide in the {2 * gx:.0f} mm groove, {P.B8_PLUG} mm deep, crush ribs overlap {v_ribs:.1f} mm3; "
       f"trunnion at nod -40..+40: overlap {v_tr:.3f} mm3, nearest {d_tr:.2f} mm; "
       f"tongue x +-{P.B8_TONGUE_X} in the clip opening x +-6.75: {d_clip:.2f} mm")
