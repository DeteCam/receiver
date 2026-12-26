"""Section D: head cover H21 with its two soffit strips H22."""
import math

import cadquery as cq
import numpy as np

import printed_parts as P
import receiver_geometry as M
from checks.common import bbox, film_sheet, ok, pts, seg_pts


def cover_checks(W):
    print("D. head cover H21 with its soffit strips H22")
    cov, lid = W["H21_head_cover"], W["H2_box_lid"]
    strips = [W["H22_cover_soffit"], W["H22_cover_soffit_back"]]
    plain = P.head_cover("round")          # same skirt, bosses and inside (r 72.5) as the ribbed style (faster to test)
    cb = bbox(cov)
    zs = P.Z_TOP + P.COV_SK_H
    ok(abs(cb[4] - P.Z_TOP) < 0.01 and abs(cb[5] - (P.COV_ROOF_IN + P.COV_ROOF)) < 0.01, "cover size",
       f"stands on the lid top z {cb[4]:.1f}, roof z {cb[5]:.1f} ({cb[5] - cb[4]:.1f} mm high), drum wall to r "
       f"{P.COV_R_IN + P.COV_WALL:.1f} (ribs to {P.COV_R_IN + P.COV_WALL + P.COV_RIB_H / 2.0:.2f}), skirt {P.COV_SK_H:.0f} mm high, foot "
       f"{cb[1] - cb[0]:.1f} x {cb[3] - cb[2]:.1f} mm; {cov.Volume() / 1000.0 * 1.24:.0f} g of PLA at 1.24 g/cm3 (all of it wall)")
    lb = bbox(lid)
    ok(np.allclose(lb[:4], [-P.BX, P.BX, -P.BY, P.BY], atol=0.05) and abs(lb[5] - P.Z_TOP) < 0.05,
       "lid outline unchanged (box outside as in the simulations)",
       f"x {lb[0]:.2f}..{lb[1]:.2f}, y {lb[2]:.2f}..{lb[3]:.2f}, top z {lb[5]:.2f}; only four blind holes for the strip pins were added")
    # the foot covers the whole lid and nothing of the cover is inside the drum bore
    over = lid.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 0.5, P.Z_TOP + 0.01)).cut(
        P.B(-P.COV_SK_X, P.COV_SK_X, -P.COV_SK_Y, P.COV_SK_Y, P.Z_TOP - 1.0, P.Z_TOP + 1.0, rz=P.COV_SK_R)).Volume()
    inside = plain.intersect(P.C(P.COV_R_IN - 0.01, (0, 0, P.Z_TOP - 1.0), (0, 0, 50.0))).Volume()    # the top bevel starts at z 51.7
    ok(over < 0.01 and inside < 0.01, "foot outline covers the lid; nothing of the cover inside r 72.5",
       f"lid outside the foot outline {over:.3f} mm3 (foot {2 * P.COV_SK_X:.0f} x {2 * P.COV_SK_Y:.1f} mm, R {P.COV_SK_R}: "
       f"{P.COV_SK_X - P.BX:.1f} mm over the front and back of the box, {P.COV_SK_Y - P.BY:.1f} mm over its sides); "
       f"cover inside the bore {inside:.3f} mm3")
    # touches the lid only; where it stands
    v = cov.intersect(lid).Volume()
    foot = plain.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 0.01, P.Z_TOP + 0.05))
    flat = P.B(-P.BX + 2.0, P.BX - 2.0, -P.BY + 2.0, P.BY - 2.0, P.Z_TOP - 1, P.Z_TOP + 1, rz=4.0)   # the flat top inside the R2 edge
    on = foot.intersect(flat).Volume() / 0.05
    boss = sum(foot.intersect(P.C(P.COV_BOSS_R, (x, y, P.Z_TOP - 1), (x, y, P.Z_TOP + 1))).intersect(flat).Volume() for (x, y) in P.cover_wells()) / 0.05
    ok(v < 0.01 and cov.distance(lid) < 0.01 and boss > 4 * 25.0, "cover stands on the lid (contact, no overlap)",
       f"overlap {v:.3f} mm3; {on:.0f} mm2 of its foot lie on the flat lid top, {boss:.0f} mm2 of that under the four screw bosses")
    frame = ["H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2", "H17_lock_ring_upper",
             "H18_lock_ring_lower", "H11_column_sleeve", "H12_rail_buttress"] + [f"H10_fin_{k:02d}" for k in range(17)] + \
        [f"H13{c}_post_{i + 1}" for c in "ab" for i in range(len(P.POST_PTS))]
    d = {n: plain.distance(W[n]) for n in frame}
    n0 = min(d, key=d.get)
    ok(d[n0] >= 1.0, "cover keeps 1 mm from every part of the antenna frame", f"nearest {n0} {d[n0]:.2f} mm; fins "
       f"{min(v for n, v in d.items() if 'fin' in n):.2f}, ring plates {min(d['H9_plate_upper'], d['H16_plate_lower']):.2f} mm")
    sheets = [film_sheet(k) for k in range(17)]
    df = [plain.distance(f) for f in sheets]
    skirt = plain.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 1.0, zs))
    ds = min(skirt.distance(f) for f in sheets[1:16:2])
    ok(min(df) >= 4.0, "cover to the films (reported; closer than the 15 mm rule, see simulation/결과_머리_덮개.md)",
       f"upper films {min(df[0:16:2]):.1f} mm, lower films {min(df[1:16:2]):.1f} mm, centre film {df[16]:.1f} mm; the skirt "
       f"(below z {zs:.1f}) keeps {ds:.1f} mm from the lower films, farther than a straight drum would")
    cab = [seg_pts(M.rib(k)) for k in range(16)] + [seg_pts(M.spine(1)), seg_pts(M.spine(-1)), seg_pts(M.ref_cable())]
    cp = pts(plain, 0.4)
    dc = min(float(np.min(np.linalg.norm(cp[:, None, :] - c[None, :, :], axis=2))) for c in cab)
    ok(dc >= 2.0, "cover clear of the cable paths", f"min {dc:.1f} mm from a cable centre line")
    # soffit strips: on the lid, pins in the blind holes, under the relief of the foot, clear of everything else
    bad, hold = [], []
    others = {n: W[n] for n in frame}
    for i, s in enumerate(strips):
        for n, o in list(others.items()) + [("lid", lid), ("cover", cov)]:
            vv = s.intersect(o).Volume()
            if vv > 0.01:
                bad.append(f"strip {i} x {n} {vv:.2f} mm3")
        sb = bbox(s)
        # centre of gravity over the flat lid top, and how much of the arc the foot of the cover holds down
        c = s.Center()
        up = s.translate(cq.Vector(0, 0, 0.4)).intersect(plain).Volume() / 0.2          # 0.2 mm play, so 0.2 mm of overlap
        hold.append((abs(c.x), up, sb))
    dl = min(s.distance(W["H12_rail_buttress"]) for s in strips)
    ok(not bad and all(h[0] < P.BX - 2.0 for h in hold) and all(h[1] > 40.0 for h in hold) and dl >= 0.5,
       "soffit strips H22 (front and back crescents)",
       f"no overlap with the lid, the cover or the frame; centre of gravity at x +-{hold[0][0]:.1f} (flat lid top to {P.BX - 2.0:.1f}); "
       f"lifted 0.4 mm they meet {hold[0][1]:.0f} / {hold[1][1]:.0f} mm2 of the cover foot; {dl:.1f} mm from the rail buttress"
       if not bad else "; ".join(bad))
    # slides on from above past the finished head (films on) and the two strips
    others = [W[n] for n in frame] + sheets + [lid] + strips
    hit, steps = 0.0, [1.3] + list(np.arange(8.0, 157.0, 7.0))
    for dz in steps:
        mv = plain.translate(cq.Vector(0, 0, float(dz)))
        hit += sum(mv.intersect(o).Volume() for o in others)
    ok(hit < 0.01, "cover slides on from above (finished head, films on, strips on the lid)",
       f"lifted {steps[0]}..{steps[-1]:.0f} mm in {len(steps)} steps, overlap {hit:.3f} mm3; nothing of the cover is inside r {P.COV_R_IN}")
    # the lid screws (plastic M3 x 15) with the cover under their heads
    seat = P.COV_SEAT + (2.75 - 1.7)                       # head underside above the lid top (5.5 mm head; a 6 mm head sits 0.25 higher)
    past = [15.0 - s_ - (P.LID_T + 6.4 + 2.4 + 0.4) for s_ in (seat, seat + 0.25)]   # thread past a nut that still lies on the slot floor
    rim = (P.COV_R_IN + P.COV_WALL + P.COV_RIB_H / 2.0 + P.COV_SK_H) - (math.hypot(P.LID_SX, P.LID_SY) + P.COV_WELL_R) - (P.COV_SEAT + 1.5)
    ok(min(past) >= 0.5 and rim >= 2.4 + 0.5, "lid screws (plastic M3 x 15) hold cover + lid",
       f"head seat {seat:.2f} mm over the lid top: the thread ends {past[0]:.2f} mm past the nut ({past[1]:.2f} mm with a 6 mm head); "
       f"the well is {rim:.1f} mm deep at its lowest edge (head 2.1..2.4 mm high stays below the surface); screwdriver straight from "
       f"above, {math.hypot(P.LID_SX, P.LID_SY) - P.COV_R_IN - P.COV_WALL - P.COV_RIB_H / 2.0:.1f} mm outside the drum")
    # printing: upside down on the roof; steepest overhangs
    ok(P.NOD_MAX <= 45.0, "cover prints on its roof without supports", f"top bevel leans {P.NOD_MAX:.0f} deg from the vertical; the skirt, "
       f"the foot lip under the eaves, the bosses that grow out of the skirt and the screw seats are 45 deg; the strip reliefs are open "
       f"to the top of the print (limit 45)")
