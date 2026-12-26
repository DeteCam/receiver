"""Section B: the head swept through its nod range against the base, the deck and the wall."""
import printed_parts as P
from checks.common import NODS, bbox, nod, nod_pts, ok, pts


def section_b(W):
    print(f"B. nod sweep -{P.NOD_MAX:.0f}..+{P.NOD_MAX:.0f} deg against the base (pairs every 2 deg) and the wall (every 1 deg)")
    head = {"box": P.B(-P.BX, P.BX, -P.BY, P.BY, P.Z_BOT, P.Z_TOP, rz=6.0, rbot=4.5),
            "hub": W["H4_hub_right"], "trunnion": W["H5_trunnion_left"], "clip": W["H6_trunnion_clip"],
            "plate_up": W["H9_plate_upper"], "plate_lo": W["H16_plate_lower"], "strip": W["H15_centre_strip"],
            "sleeve": W["H11_column_sleeve"], "buttress": W["H12_rail_buttress"], "column": W["H7_column"],
            "ring_up": W["H17_lock_ring_upper"], "ring_lo": W["H18_lock_ring_lower"]}
    for k in range(17):
        head[f"fin{k}"] = W[f"H10_fin_{k:02d}"]
    head["bundle"] = P.B(*P.BUNDLE_RING, P.Z_TOP, P.TIER_DZ)      # the cables anywhere in the holes of the two ring plates
    head["dome"] = W["H21_head_cover"]              # head cover
    head["drum"] = W["H23_drum"]                    # drum ring of the bias cord on the hub boss
    # the trunnion rests in the V of B2 (two flats tangent to its r 9.0, check G (9)), so it touches B2 by
    # design. That pair is checked as no overlap at any nod, and the rest of the trunnion (the journal inside the tower,
    # r 9.05, taken out) must keep the 0.1 mm of a sliding face
    journal = P.C(9.05, (0, P.TOWER_L_Y0 - 0.5, P.ZP), (0, P.TOWER_L_Y1 + 0.5, P.ZP))
    head["trunnion_rest"] = W["H5_trunnion_left"].cut(journal)
    base = {"deck_towers": W["B2_deck_towers"], "tray": W["B1_plinth_tray"], "cover": W["B3_tower_cover"],
            "door": W["B4_battery_door"], "bracket": W["W1_wall_bracket"], "cap": W["B5_tower_cap"],
            "groove_cover": W["B8_groove_cover"]}
    # the groove cover B8 ends 0.6 mm under the trunnion shaft (designed gap, like a bearing). The clip H6 is in
    # the head list although it stays with the base: the tongue of B8 stands in its opening (section A), so it does not
    # turn with the head; turning it here with the head only makes the pairs with the tower and the cap stricter
    iface = {("trunnion_rest", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("trunnion", "cap"), ("clip", "cap"),
             ("trunnion", "groove_cover")}
    near = {("trunnion_rest", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("box", "deck_towers"),
            ("trunnion", "groove_cover"), ("box", "groove_cover"),
            ("trunnion", "cap"), ("clip", "cap"), ("box", "cap"), ("box", "tray"), ("box", "cover"), ("hub", "cover"),
            ("box", "bracket"), ("plate_up", "bracket"), ("plate_lo", "bracket"), ("bundle", "bracket"),
            ("plate_up", "deck_towers"), ("plate_lo", "deck_towers"), ("plate_up", "cap"), ("plate_lo", "cap"),
            ("plate_up", "cover"), ("plate_lo", "cover"), ("ring_up", "bracket"), ("ring_lo", "bracket"),
            ("ring_lo", "deck_towers"), ("ring_lo", "cap"), ("ring_lo", "cover")}
    for k in range(16):
        near |= {(f"fin{k}", "bracket"), (f"fin{k}", "deck_towers"), (f"fin{k}", "cap"), (f"fin{k}", "cover")}
    near |= {("dome", "bracket"), ("dome", "deck_towers"), ("dome", "cap"), ("dome", "cover"), ("dome", "tray"), ("dome", "door")}
    # the drum turns in the 0.8 mm gap between the hub face and the right tower wall (the gauge T1 sets that gap;
    # the drum's outer face stays 0.1 mm behind the hub face, so the hub face meets the wall first if the head is pushed)
    near |= {("drum", "deck_towers"), ("drum", "cover"), ("drum", "tray")}
    lims = {("drum", "deck_towers"): P.GAUGE_T}
    res = {}
    v_seat = (0.0, 0)
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 2):
        moved = {n: nod(s, deg) for n, s in head.items()}
        for (hn, bn) in near:
            d = moved[hn].distance(base[bn])
            if (hn, bn) not in res or d < res[(hn, bn)][0]:
                res[(hn, bn)] = (d, deg)
        v = moved["trunnion"].intersect(base["deck_towers"]).Volume()
        if v > v_seat[0]:
            v_seat = (v, deg)
    ok(v_seat[0] < 0.001, "trunnion in the V of deck_towers", f"touches the two flats, overlap at most {v_seat[0]:.4f} mm3 over the sweep (need < 0.001)")
    shown = 0
    for (hn, bn), (d, deg) in sorted(res.items(), key=lambda kv: kv[1][0]):
        lim = lims.get((hn, bn), 0.1 if (hn, bn) in iface else 3.0)
        if d < lim or shown < 12:
            ok(d >= lim, f"{hn} vs {bn}", f"min {d:.2f} mm at {deg:+d} deg (need {lim})")
            shown += 1
    print(f"         ({len(res)} pairs checked every 2 deg, the 12 nearest shown)")
    xmin, at = 1e9, None
    for deg in NODS:
        for n, s in head.items():
            a = nod_pts(pts(s, 0.5), deg)
            if a[:, 0].min() < xmin:
                xmin, at = a[:, 0].min(), (n, deg)
    ok(xmin - P.WALL_X >= 10.0, "head vs wall plane", f"min {xmin - P.WALL_X:.1f} mm ({at[0]} at {at[1]:+d} deg), wall at x {P.WALL_X}")
    zlow = 1e9
    for deg in NODS:
        a = nod_pts(pts(head["box"], 0.3), deg)
        zlow = min(zlow, a[:, 2].min())
    ok(zlow - P.DECK_Z1 >= 3.0, "box over the deck", f"lowest box point {zlow:.1f}, deck top {P.DECK_Z1} -> {zlow - P.DECK_Z1:.1f} mm")
    ztop = max(bbox(s)[5] for n, s in W.items() if not n.startswith(("W1",)))
    print(f"         overall: x {-P.PL_X:.0f}..{P.PL_X:.0f}, y {P.PL_Y0:.1f}..{P.PL_Y1:.1f}, z {P.PL_Z0 - 10.0:.1f}..{ztop:.1f} mm "
          f"= {ztop - P.PL_Z0 + 10.0:.1f} mm high (nod 0, rubber feet 10 mm)")
