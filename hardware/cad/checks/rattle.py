"""Section G: presses and springs that keep every loose part from rattling."""
import cadquery as cq

import printed_parts as P
from checks.common import bbox, film_sheet, ok

E_PLA = 3500.0      # MPa, modulus of PLA for the spring estimates of section G (design value, not measured)


def _leaf(width, thick, arm, defl):
    """Cantilever spring (rectangular section width x thick, load at 'arm' from the root): force (N) and root stress
    (MPa) for a deflection 'defl' (mm) at the load."""
    i = width * thick ** 3 / 12.0
    f = 3.0 * E_PLA * i * defl / arm ** 3
    return f, f * arm * (thick / 2.0) / i


def rattle_checks(W, Wc):
    """G: nothing rattles when the receiver is shaken by hand with every screw tight, or when the motor turns. Every loose part is held
    by a press or a spring instead of a gap. Design values; the forces and stresses are estimates with E = 3.5 GPa for PLA."""
    print("G. presses and springs against rattle (design values, PLA E 3.5 GPa)")
    grid = lambda z: abs(z / 0.2 - round(z / 0.2)) < 1e-6        # noqa: E731
    # 1. twist-ring pegs: the root of the peg is 0.2 mm higher and lower than the r 1.5 fin hole; each fin is pressed
    v = []
    for tier, name in ((1, "H17_lock_ring_upper"), (-1, "H18_lock_ring_lower")):
        for k in (range(0, 16, 2) if tier > 0 else range(1, 16, 2)):
            v.append(W[name].intersect(W[f"H10_fin_{k:02d}"]).Volume())
    other = sum(W[n].intersect(W[o]).Volume() for n in ("H17_lock_ring_upper", "H18_lock_ring_lower")
                for o in ("H9_plate_upper", "H16_plate_lower", "H7_column", *(n for n in W if n.startswith("H13"))))
    ok(min(v) > 0.005 and max(v) < 1.0 and other < 0.01 and P.PEG_DZ - P.LOCK_R >= 0.15,
       "twist-ring pegs press into the fin holes (the fins cannot slide along their axis)",
       f"peg root {2 * P.PEG_DZ:.1f} mm high in the {2 * P.LOCK_R:.1f} mm hole: {P.PEG_DZ - P.LOCK_R:.2f} mm into the top and the bottom; "
       f"overlap per fin {min(v):.3f}..{max(v):.3f} mm3 (a knife edge, 16 fins); tip {2 * P.PEG_D:.1f} mm, {P.PEG_LEAD} mm taper, so the "
       f"twist starts with {P.LOCK_R - P.PEG_D:.1f} mm clearance (the sweep in C uses pegs without the press); rings clear of plates, column, posts "
       f"({other:.3f} mm3)")
    # 2. fin slots: two ribs on the tab side press each fin onto the film-side wall
    v, vf = [], 0.0
    for k in range(16):
        pl = W["H9_plate_upper"] if k % 2 == 0 else W["H16_plate_lower"]
        v.append(pl.intersect(W[f"H10_fin_{k:02d}"]).Volume())
        vf += pl.intersect(film_sheet(k)).Volume()
    ok(min(v) > 0.05 and vf < 1e-4, "fin slots: ribs press each fin onto the film-side wall",
       f"rib {P.SLOT_RIB} mm into the 0.15 mm gap = {P.SLOT_RIB - 0.15:.2f} mm press, overlap per fin {min(v):.2f}..{max(v):.2f} mm3; "
       f"films clear of the ribs ({vf:.4f} mm3)")
    # 3. column tenons: three ribs in the lid hole (tenon r 6) and in the centre strip (tenon r 8)
    col = W["H7_column"]
    vl, vs = W["H2_box_lid"].intersect(col).Volume(), W["H15_centre_strip"].intersect(col).Volume()
    rl = bbox(col.intersect(P.B(-20, 20, -20, 20, P.Z_TOP - 1.6, P.Z_TOP - 1.4)))
    rs = bbox(col.intersect(P.B(-20, 20, -20, 20, P.PLATE_Z0 + 1.4, P.PLATE_Z0 + 1.6)))
    pl_, ps_ = P.COL_RIB - (6.15 - (rl[1] - rl[0]) / 2.0), P.COL_RIB - (8.15 - (rs[1] - rs[0]) / 2.0)
    ok(vl > 0.05 and vs > 0.05 and 0.05 <= pl_ <= 0.15 and 0.05 <= ps_ <= 0.15, "column tenons held by crush ribs (lid, centre strip)",
       f"tenon r {(rl[1] - rl[0]) / 2.0:.2f} in r 6.15: {pl_:.2f} mm press ({vl:.2f} mm3); tenon r {(rs[1] - rs[0]) / 2.0:.2f} in r 8.15: "
       f"{ps_:.2f} mm press ({vs:.2f} mm3); three ribs each, 120 deg apart")
    # 4. soffit pins in triangular holes
    vv = [W["H2_box_lid"].intersect(W[n]).Volume() for n in ("H22_cover_soffit", "H22_cover_soffit_back")]
    ok(min(vv) > 0.01 and P.SOF_PIN[2] - P.SOF_TRI > 0.0, "soffit pins pressed into triangular holes",
       f"pin r {P.SOF_PIN[2]} on 3 faces at {P.SOF_TRI} mm: {P.SOF_PIN[2] - P.SOF_TRI:.2f} mm press; overlap {vv[0]:.2f} / {vv[1]:.2f} mm3 "
       f"(the cover foot holds them down)")
    # 5. splitter boards: crush pillars beside the jaw press the board onto it (the board is about 0.65 mm thin)
    lid = W["H2_box_lid"]
    zj = P.SPLIT_Z - P.SPLIT_G
    press = P.SPLIT_T - P.SPLIT_GAP
    vv, hits = [], 0.0
    for (ya, yb), (sx0, sx1) in zip(P.SPLIT_Y, P.SPLIT_XS):
        board = P.B(sx0, sx1, ya, yb, zj, zj + P.SPLIT_T)
        vv.append(lid.intersect(board).Volume())
        hits += Wc["H2_box_lid"].intersect(board).Volume()
    zr = P.Z_TOP - (zj + P.SPLIT_GAP)
    ok(min(vv) > 0.1 and hits < 0.01 and grid(zr) and 0.1 <= press <= 0.3,
       "splitter boards pressed onto the jaw by crush pillars",
       f"pillar tips {P.SPLIT_GAP} mm over the plane of the jaw in the {2 * P.SPLIT_G:.1f} mm groove: {press:.2f} mm on a {P.SPLIT_T} mm board "
       f"(photo estimate; {0.55 - P.SPLIT_GAP:.2f}..{0.8 - P.SPLIT_GAP:.2f} for 0.55..0.8 mm), tips at print z {zr:.1f} (on the layers); overlap per board "
       f"{min(vv):.2f}..{max(vv):.2f} mm3 (4 pillars, {P.SPLIT_PIL[0]} mm flat); with the tips at the board top it is clear ({hits:.3f} mm3)")
    # 6. SP16T shelf: pads on spring tongues under the four lid pillars
    sh, tray = W["H3_sp16t_bridge"], W["H1_box_tray"]
    vp, free, arms, leaf = [], 0.0, [], []
    for ((px, py), (x0, x1), (y0, y1), root) in P.SHELF_SPRINGS:
        pin = P.B(px - 5.0, px + 5.0, py - 5.0, py + 5.0, P.SH_Z1 - 1.0, P.SH_Z1 + 3.0)
        vp.append(lid.intersect(pin).intersect(sh).Volume())
        tip = {"x0": (px - 1.5, x1, y0, y1), "x1": (x0, px + 1.5, y0, y1), "y0": (x0, x1, py - 1.5, y1)}[root]
        free += tray.intersect(P.B(*tip, P.SH_Z0 - 0.59, P.SH_Z0 - 0.01)).Volume()
        arms.append({"x0": px - x0, "x1": x1 - px, "y0": py - y0}[root])
        leaf.append(_leaf(x1 - x0 if root == "y0" else y1 - y0, P.SH_Z1 - P.SH_Z0, arms[-1], P.SHELF_BUMP - P.LID_PIN_GAP))
    vt = tray.intersect(sh).Volume()
    zp = P.Z_TOP - (P.SH_Z1 + P.LID_PIN_GAP)
    ok(min(vp) > 0.1 and vt < 0.01 and free < 0.01 and grid(zp) and max(s_ for (_, s_) in leaf) < 25.0,
       "SP16T shelf pressed down by four spring tongues (no lift)",
       f"pillars {P.LID_PIN_GAP} mm over the plate (print z {zp:.1f}), pads {P.SHELF_BUMP}: {P.SHELF_BUMP - P.LID_PIN_GAP:.2f} mm on arms of "
       f"{min(arms):.1f}..{max(arms):.1f} mm, {min(f_ for (f_, _) in leaf):.1f}..{max(f_ for (f_, _) in leaf):.1f} N per tongue, root "
       f"{max(s_ for (_, s_) in leaf):.0f} MPa; overlap with the pillars {min(vp):.2f}..{max(vp):.2f} mm3, with the box {vt:.3f} mm3; the box "
       f"leaves 0.6 mm free under the tips ({free:.3f} mm3 in the way)")
    # 7. SP16T board: pads lift it to the snap edges of the clips
    ok(abs(P.CLIP_GAP - P.BOARD_PAD) < 1e-6 and grid(P.SP_Z0 + P.BOARD_PAD - P.SH_Z0), "SP16T board on pads up to the snap edges",
       f"pads {P.BOARD_PAD} mm (print z {P.SP_Z0 + P.BOARD_PAD - P.SH_Z0:.1f}), snap edge {P.CLIP_GAP} mm over a 1.6 mm board: "
       f"{P.CLIP_GAP - P.BOARD_PAD:.2f} mm left (a thicker board bends the clips out, measure a thinner one first)")
    # 8. rails: shoulders on the lid and under the upper plate without a gap
    r = W["H8_rail_1"]
    sh_top = bbox(r.intersect(P.B(P.RAIL_X[0], P.RAIL_X[1], -30, 0, P.Z_TOP, P.UP_Z0 + 0.5)).intersect(
        P.B(P.RAIL_TEN[1] + 0.2, P.RAIL_X[1], -30, 0, P.Z_TOP, P.UP_Z0 + 0.5)))[5]
    gaps = [W[n].distance(W["H9_plate_upper"]) for n in ("H8_rail_1", "H8_rail_2")]
    ok(abs(sh_top - P.UP_Z0) < 1e-6 and max(gaps) < 1e-3, "rails caught between the lid and the upper plate",
       f"shoulder top z {sh_top:.2f} = underside of the upper plate {P.UP_Z0:.2f}; distance {max(gaps):.3f} mm")
    # 9. power bank: four leaves in the top of B6 press it onto the bay floor; B6 hangs from the deck
    b6, b6c = W["B6_bank_sleeve"], Wc["B6_bank_sleeve"]
    zf = P.PL_Z0 + P.PL_FLOOR
    w, l, h = P.BANK
    bank = P.B(-w / 2.0, w / 2.0, P.BANK_Y0, P.BANK_Y0 + l, zf, zf + h)
    vb = b6.intersect(bank).Volume()
    lw, la, dt = P.BANK_LEAF
    f0, s0 = _leaf(lw, 2.0, la, dt)
    f1, s1 = _leaf(lw, 2.0, la, dt - 0.4)
    f2, s2 = _leaf(lw, 2.0, la, dt + 0.4)
    tip = (dt + 0.4) * (1.0 + 1.5 * 3.0 / la)
    mass = 0.350                                         # kg, estimate (weight_torque_tipover.py)
    fric = 0.3 * (2.0 * 4.0 * f1 + mass * 9.81)          # posts on the top and the floor under it, mu 0.3
    hit = sum(b6.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B4_battery_door"))
    bb6 = bbox(b6)
    # the bank slides in by the door (door off) past the frame without its press (posts just touching)
    path = 0.0
    for dy in (110.0, 80.0, 50.0, 20.0, 5.0, 0.0):
        mv = bank.translate(cq.Vector(0, -dy, 0))
        path += sum(mv.intersect(o).Volume() for o in (b6c, W["B1_plinth_tray"], W["B2_deck_towers"]))
    ok(vb > 1.0 and hit < 0.01 and abs(bb6[5] - P.DECK_Z0) < 1e-6 and abs(bb6[4] - (zf + 0.2)) < 1e-6 and tip <= P.DECK_POCKET
       and s2 < 25.0 and path < 0.01 and fric > mass * 9.81,
       "power bank pressed onto the bay floor by the leaves of B6 (B6 hangs from the deck)",
       f"4 posts {dt} mm onto the bank top: {4 * f0:.1f} N in all ({4 * f1:.1f}..{4 * f2:.1f} N for +-0.4 mm of bank height and print), "
       f"root {s0:.0f} MPa ({s2:.0f} at most); leaf end rises {tip:.2f} mm into the {P.DECK_POCKET} mm deck pocket; B6 top on the deck "
       f"underside, feet {bb6[4] - zf:.1f} mm over the floor; overlap with tray, deck, door {hit:.3f} mm3; the bank slides in by the door "
       f"({path:.3f} mm3 with the posts just touching); friction holds it sideways up to {fric / (mass * 9.81):.1f} g (mu 0.3, "
       f"{mass * 1000:.0f} g bank, least press)")
    # 10. antenna frame: the upper piece of a leg in the socket of the lower one, the tenons of the rails, the clip under the column
    legs = [W[f"H13a_post_{i + 1}"].intersect(W[f"H13b_post_{i + 1}"]).Volume() for i in range(len(P.POST_PTS))]
    legs0 = [Wc[f"H13a_post_{i + 1}"].intersect(Wc[f"H13b_post_{i + 1}"]).Volume() for i in range(len(P.POST_PTS))]
    rails = [W[f"H8_rail_{i + 1}"].intersect(W[n]).Volume() for i in (0, 1) for n in ("H2_box_lid", "H9_plate_upper")]
    rails0 = [Wc[f"H8_rail_{i + 1}"].intersect(Wc[n]).Volume() for i in (0, 1) for n in ("H2_box_lid", "H9_plate_upper")]
    clip, clip0 = W["H25_column_clip"], Wc["H25_column_clip"]
    hold = {n: clip.intersect(W[n]).Volume() for n in ("H7_column", "H2_box_lid")}
    free = sum(clip0.intersect(Wc[n]).Volume() for n in hold)
    ok(min(legs) > 0.2 and max(legs) < 1.0 and min(rails) > 0.2 and max(rails) < 1.0 and hold["H7_column"] > 0.03 and hold["H2_box_lid"] > 0.5
       and max(legs0 + rails0 + [free]) < 0.01, "legs, rails and column clip of the antenna frame pressed",
       f"ribs {P.POST_RIB} mm in the 0.15 mm gaps of the socket: {P.POST_RIB - 0.15:.2f} mm press on each side of the tongue ({min(legs):.2f} mm3 or "
       f"more), and a screw beside it clamps the lower plate; ribs {P.RAIL_RIB} mm on the tenons of the rails: {P.RAIL_RIB - 0.15:.2f} mm "
       f"({min(rails):.2f} mm3 or more); the peg of the clip pulls the column down ({hold['H7_column']:.2f} mm3) against two ribs of 0.2 mm "
       f"under the lid ({hold['H2_box_lid']:.1f} mm3). Without the press features nothing overlaps")
