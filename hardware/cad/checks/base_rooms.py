"""Section A, base: every bought part finds its room in the tray and the deck, and the loose parts of the head floor their
seats."""
import math

import numpy as np

import printed_parts as P
from checks.common import bbox, ok
from checks.bought_parts import MOTOR_CONN, MOTOR_HALF, motor_box, motor_cable_rooms, power_bank_box


def power_bank(W):
    """Power bank in the bay with its frame B6 and the pegs of the door."""
    zf = P.PL_Z0 + P.PL_FLOOR
    bank = power_bank_box()
    bay = (-P.BAY_X, P.BAY_X, P.PL_Y0 + P.PL_WALL, P.BAY_Y1, zf, P.DECK_Z0)
    bk = P.B(*bank)
    hit = sum(bk.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B6_bank_sleeve", "B4_battery_door", "B2_deck_towers"))
    sl = bbox(W["B6_bank_sleeve"])
    pegs = P.PL_Y0 + P.PL_WALL + (P.BANK_Y0 - 0.4 - (P.PL_Y0 + P.PL_WALL))
    # also the sleeve itself (no overlap with the tray, the door or the deck) and the play of the bank along y
    v6 = sum(W["B6_bank_sleeve"].intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B4_battery_door", "B2_deck_towers"))
    stop = bbox(W["B6_bank_sleeve"].intersect(P.B(-30.0, 30.0, bank[3], bank[3] + 3.5, zf + 11.0, zf + 19.0)))
    play = (bank[2] - pegs) + (stop[2] - bank[3]) + (bay[3] - sl[3])
    ok(hit < 0.01 and bank[0] - bay[0] >= 0.5 and bay[1] - bank[1] >= 0.5 and bank[2] >= bay[2] + 10.0 and bank[5] <= bay[5] - 3.0
       and v6 < 0.01 and bay[3] - bank[3] >= 5.0 and 0.2 <= bay[3] - sl[3] <= 0.4 and play <= 1.6,
       "power bank fits the bay with its sleeve (B6) and the door pegs",
       f"bank {P.BANK[0]:.0f} x {P.BANK[1]:.0f} x {P.BANK[2]:.0f} mm, bay inside {bay[1] - bay[0]:.1f} x {bay[3] - bay[2]:.1f} x "
       f"{bay[5] - bay[4]:.1f}; {bank[2] - bay[2]:.1f} mm for the USB-C plug at the door end, {bay[5] - bank[5]:.1f} mm over the top; "
       f"door pegs end at y {pegs:.1f} (bank {bank[2]:.1f}); {bay[3] - bank[3]:.1f} mm behind the bank, filled by the stop bar and the "
       f"top legs of B6 (B6 ends {bay[3] - sl[3]:.1f} mm from the bay end wall; play of the bank along y {play:.1f} mm, held by the "
       f"press of the leaves, section G); overlap bank {hit:.3f} mm3, frame {v6:.3f} mm3")


def motor_plug(W):
    """Plug on the side of the motor: room in the pocket of the tower foot, and the way in."""
    zf = P.PL_Z0 + P.PL_FLOOR
    # motor connector: the maker's drawing gives the motor axis (P.MOTOR_Y) and the photos show the connector on the
    # side that looks to the back; the pockets of the tower foot take it on either side. The set slides in from +y with
    # its plug on, so the way in is checked too
    v_room, v_way, d_plug = 0.0, 0.0, 1e9
    near_ = [W[n] for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover")]
    for sx, r in motor_cable_rooms(zf).items():
        for b in (r["plug"], (*r["drop"][:4], zf + 4.0, r["drop"][5])):       # over the tie point on the floor (3.4 mm high)
            v_room += sum(P.B(*b).intersect(w).Volume() for w in near_)
        x0, x1, y0, y1, z0, z1 = r["plug"]
        d_plug = min([d_plug] + [P.B(*r["plug"]).distance(w) for w in near_])
        xe = sorted((r["drop"][0], r["drop"][1]), key=abs)[1]
        xa, xb = min(x0, xe), max(x1, xe)
        v_way += sum(P.B(xa, xb, y0, P.COVER_Y1 + 40.0, P.DECK_Z0 + 0.05, z1).intersect(w).Volume() for w in near_[:2])
    ok(v_room < 0.01 and v_way < 0.01 and d_plug >= 2.0, "motor plug in the pocket of the tower foot (either side), way in from +y",
       f"plug {MOTOR_CONN[0]} mm over the motor side and {MOTOR_CONN[3]} mm to bend its wires: overlap {v_room:.3f} mm3, nearest part to the plug "
       f"{d_plug:.1f} mm; sliding in with the plug on {v_way:.3f} mm3")


def loose_parts(W):
    """Power switch, WAGO connectors, PD trigger, buck, wires and rubber feet."""
    # power switch: the room behind the front wall must be empty (no boss, bay wall, cavity wall in it)
    sw = P.B(P.PL_X - P.PL_WALL - P.SW_BODY[0], P.PL_X - P.PL_WALL - 0.05, P.SW_Y - P.SW_BODY[1] / 2, P.SW_Y + P.SW_BODY[1] / 2,
             P.SW_Z - P.SW_BODY[2] / 2, P.SW_Z + P.SW_BODY[2] / 2)
    hit = sum(sw.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover"))
    inside = sw.cut(P._tray_cavity()).Volume()
    ok(hit < 1.0 and inside < 1.0, "power switch room behind the front wall",
       f"{P.SW_BODY[0]:.0f} x {P.SW_BODY[1]:.0f} x {P.SW_BODY[2]:.0f} mm free inside the tray at y {P.SW_Y:.0f} "
       f"(overlap {hit:.2f} mm3, outside the cavity {inside:.2f} mm3); cut-out {P.SW_CUT_Y} x {P.SW_CUT_Z} mm in a {P.PL_WALL} mm wall")
    # every loose part has a printed seat (no tape); here the room it needs must be free of other features.
    # WAGO 221-412 13.2 x 18.6 x 8.4 mm (data sheet width, the pocket is 13.3) and 221-415 30 x 18.6 x 8.4 mm. The PD trigger
    # (seller text 11 x 28 mm) and the buck (seller drawing 63 x 32 x 18 mm) with the room round them.
    zf = P.PL_Z0 + P.PL_FLOOR
    base_parts = ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover", "B6_bank_sleeve")
    loose = [
        ("WAGO E (221-412, 13.2 mm wide) in its pocket (crush ribs excluded)", [(P.WAGO_E[0] + 0.25, P.WAGO_E[1] - 0.25, P.WAGO_E[2], P.WAGO_E[3], zf + 0.01, zf + 8.4)], base_parts, True),
        ("PD trigger (11 x 28 mm + USB-C, seller text) between its walls, on its pin tips, terminal 10 mm high",
         [(P.PD_ROOM[0], P.PD_ROOM[1], P.PD_ROOM[2], P.PD_ROOM[3], zf + 0.01, zf + 14.0)], base_parts, True),
        ("P1 straight USB-C plug (25 mm) + its bend to the door-end notch",
         [(P.PD_C[0] - 6.0, P.PD_C[0] + 6.0, P.PD_ROOM[2] - 25.0, P.PD_ROOM[2], zf + 0.5, zf + 11.0),
          (P.BAY_X + 1.7, 50.0, -91.0, P.PD_ROOM[2] - 25.0, zf + 6.0, zf + 11.0)], base_parts, True),
        ("head floor: WAGO A..D (221-415, 30 x 18.6 x 8.4 mm) in their pockets (crush ribs excluded)",
         [(x0 + 0.25, x0 + P.WAGO_W - 0.25, y0, y0 + P.WAGO_D, P.FLOOR + 0.01, P.FLOOR + P.WAGO_H) for (x0, y0, sg) in P.WAGO_POS.values()],
         ("H1_box_tray",), False),
        ("head floor: wire band in front of the WAGO entries (15 mm)",
         [(x0, x0 + P.WAGO_W, y0 + P.WAGO_D + 0.6, y0 + P.WAGO_D + 15.0, P.FLOOR + 1.01, P.FLOOR + 10.0) if sg > 0 else
          (x0, x0 + P.WAGO_W, y0 - 9.0, y0 - 0.6, P.FLOOR + 1.01, P.FLOOR + 10.0) for (x0, y0, sg) in P.WAGO_POS.values()],
         ("H1_box_tray",), False),
        ("head floor: room round the buck on its pads (seller drawing 63 x 32 x 18 mm, 0.75 mm or more each side)",
         [(P.BUCK_ROOM[0], P.BUCK_ROOM[1], P.BUCK_ROOM[2], P.BUCK_ROOM[3], P.FLOOR + P.BUCK_PAD + 0.01, P.FLOOR + P.BUCK_PAD + P.BUCK[2] + 1.0)],
         ("H1_box_tray", "H3_sp16t_bridge"), False),
        # the entries lie 3 to 10 mm from the pocket side next to the buck; the wires leave straight, turn up on that side (the
        # support of a rest block of the shelf slopes down at the wall) and run over the second stack under the shelf
        ("head floor: wires in front of the motor WAGO stacks (8 mm between the stacks, 15 mm in front of the second)",
         [b for x0, x1 in ((P.MWAGO_X[0] + P.MWAGO[1] + 1.25, P.MWAGO_X[1] - 1.25), (P.MWAGO_X[1] + P.MWAGO[1] + 1.25, P.MWAGO_X[1] + P.MWAGO[1] + 16.25))
          for b in ((x0, x1, P.MWAGO_Y0 + 0.1, P.MWAGO_Y0 + 11.7, P.FLOOR + 0.01, P.FLOOR + 14.0),
                    (x0, x1, P.MWAGO_Y0 + 0.1, P.MWAGO_Y0 + 6.2, P.FLOOR + 14.0, P.FLOOR + 22.0))]
         + [(P.MWAGO_X[1] - 1.25, P.MWAGO_X[1] + P.MWAGO[1] + 1.25, P.MWAGO_Y0 + 0.1, P.MWAGO_Y0 + 6.2, P.FLOOR + 2.0 * P.MWAGO[2], P.FLOOR + 22.0)],
         ("H1_box_tray", "H3_sp16t_bridge"), False),
    ]
    for label, boxes, solids, in_base in loose:
        hit, out = 0.0, 0.0
        for b in boxes:
            sb = P.B(*b)
            hit += sum(sb.intersect(W[n]).Volume() for n in solids)
            out += sb.cut(P._tray_cavity()).Volume() if in_base else 0.0
        b = np.array(boxes)
        ok(hit < 0.01 and out < 0.01, label, f"x {b[:, 0].min():.1f}..{b[:, 1].max():.1f}, y {b[:, 2].min():.1f}..{b[:, 3].max():.1f}, "
           f"h {b[0, 5] - b[0, 4]:.1f} mm (overlap {hit:.3f} mm3)")
    fl = [(abs(x) + P.FOOT_SEAT_R, abs(y)) for (x, y) in P.FEET]
    seat_in = all(P.base_envelope().intersect(P.C(P.FOOT_SEAT_R, (x, y, P.PL_Z0 - 0.5), (x, y, P.PL_Z0 + 0.3))).Volume()
                  > 0.999 * math.pi * P.FOOT_SEAT_R ** 2 * 0.3 for (x, y) in P.FEET)
    ok(max(f[0] for f in fl) <= P.PL_X - P.GRIP_C and seat_in, "rubber feet (screw-on, 18 x 10 mm)",
       f"feet {2 * P.FOOT_SEAT_R - 0.6:.0f} mm (room {2 * P.FOOT_SEAT_R:.1f} mm, on the flat bottom, no recess) at x +-{abs(P.FEET[0][0]):.0f}, "
       f"y {P.FEET[0][1]:.0f} / {P.FEET[2][1]:.0f}: outer edge x "
       f"{max(f[0] for f in fl):.1f} inside the flat bottom (x {P.PL_X - P.GRIP_C:.0f}), all inside the plan")


def ar_markers(W):
    """Two marker cards on the front face, seen from the room side."""
    win = []
    for y in P.MARK_Y:
        h = P.MARK_CARD / 2.0
        ray = P.B(P.PL_X + 2.1, 400.0, y - h + 1.0, y + h - 1.0, P.MARK_Z - h + 1.0, P.MARK_Z + h - 1.0)
        win.append(sum(ray.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover", "W1_wall_bracket")))
    hb = bbox(P.marker_holder(P.MARK_Y[0]))
    ok(max(win) < 0.01 and hb[4] >= P.PL_Z0 + P.GRIP_C and hb[5] <= P.DECK_Z0, "AR marker holders on the front face",
       f"2 cards {P.MARK_CARD:.0f} x {P.MARK_CARD:.0f} mm, {P.MARK_Y[1] - P.MARK_Y[0]:.0f} mm apart, z {hb[4]:.1f}..{hb[5]:.1f} "
       f"inside the flat band; nothing in front of the windows (also on the wall bracket)")


def motor_cavity(W):
    """The motor as a solid against the printed parts round it, and the roof over the gearbox."""
    motor = motor_box()
    # the motor as a solid (at the place of the maker's drawing) against the printed parts round it
    mot = [P.B(*motor)]
    hitm = max(sum(m.intersect(W[n]).Volume() for n in ("B2_deck_towers", "B1_plinth_tray", "B3_tower_cover")) for m in mot)
    dm = min(m.distance(W["B2_deck_towers"]) for m in mot)
    ok(motor[4] >= P.PL_Z0 + P.PL_FLOOR and motor[0] >= P.MOTOR_CAV[0] and motor[1] <= P.MOTOR_CAV[1]
       and motor[2] >= P.MOTOR_CAV[2] and motor[3] <= P.MOTOR_CAV[3] and hitm < 0.01 and dm >= 1.0,
       "NEMA17 fits the motor cavity", f"bottom {motor[4]:.2f} over the floor {P.PL_Z0 + P.PL_FLOOR:.2f}; the 42.3 x 42.3 x 48 mm body at "
       f"y {motor[2]:.2f}..{motor[3]:.2f} overlaps no printed part ({hitm:.2f} mm3), nearest face of B2 {dm:.2f} mm (the cavity top is a 45 deg "
       f"slope from z {P.MOTOR_CAV_Z[0]:.3f} to {P.MOTOR_CAV_Z[1]:.3f}), {P.TOWER_R_Y1 - motor[3]:.1f} mm to the cover B3")
    roof = bbox(W["B2_deck_towers"].intersect(P.B(-5.0, 5.0, 110.0, 120.0, P.GB_TOP, P.GB_TOP + 10.0)))
    tops = (bbox(W["B2_deck_towers"])[5], bbox(W["B3_tower_cover"])[5])
    ok(abs(roof[4] - P.GB_TOP - P.GB_ROOF_GAP) < 0.01 and P.GB_ROOF_GAP >= 1.2 and abs(tops[0] - tops[1]) < 0.01,
       "gearbox pocket roof (a 40.5 mm bridge) has room to sag", f"{roof[4] - P.GB_TOP:.2f} mm over the gearbox, roof "
       f"{roof[5] - roof[4]:.2f} mm thick; tower top z {tops[0]:.3f}, its cover B3 {tops[1]:.3f}")
