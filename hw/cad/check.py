"""Geometry checks of the printed parts (XT40W40 head, 2026-12-02; earlier rules: plan sim/plan_20261127_exterior.md
items A, B, E).  [CAD check, design values]
A  the antenna geometry the simulations use (sim/mysim/rod_heads.py layout "xrk2j"): film centres, tiers and lean of the
   16 elements, the upright centre film, the box, the pivot; parts that are not the antenna frame keep 15 mm from every
   film; the cables in the tier planes keep clear of the posts; metal (gearbox, motor, power bank) stays below the box
   top and its distance to the films at every nod is reported (11-27 rule: more than 80 mm, see WARN); bought parts
   find their room (hw/cad/README.md section 3); at both end stops a 4 mm wire bundle still goes from the hollow
   trunnion down into the tower groove (12-02).
B  the head swept from -40 to +40 deg (part pairs every 2 deg, wall and deck every 1 deg) keeps 3 mm from every
   part of the base, except the designed
   bearing / hub interfaces (no overlap, 0.1 mm); on the wall bracket the head keeps 10 mm from the wall plane;
   the power bank top is more than 200 mm under the ring plane.
E  every STL is closed (watertight) and fits the 256 mm build volume.
Run: python3 hw/cad/check.py   (prints a table; exits 1 if a check fails; WARN lines wait for a decision and do not fail)"""
import math
import os
import sys
import cadquery as cq
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "anim"))
import parts as P  # noqa: E402
import model as M  # noqa: E402

FAILS, WARNS = [], []
NODS = range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1)


def ok(cond, label, detail, warn=False):
    tag = "ok " if cond else ("WARN" if warn else "FAIL")
    print(f"  [{tag}] {label}: {detail}")
    if not cond:
        (WARNS if warn else FAILS).append(label)


def bbox(s):
    b = s.BoundingBox()
    return np.array([b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax])


def pts(s, tol=0.3):
    v, _ = s.tessellate(tol, 0.3)
    return np.array([[p.x, p.y, p.z] for p in v])


def nod(shape, deg):
    """Turn a head part about the pivot axis (y through z = ZP). + = looks down (top goes to +x), as ring_pynec."""
    return shape.rotate(cq.Vector(0, 0, P.ZP), cq.Vector(0, 1, P.ZP), deg)


def nod_pts(a, deg):
    t = math.radians(deg)
    x, z = a[:, 0], a[:, 2] - P.ZP
    return np.stack([math.cos(t) * x + math.sin(t) * z, a[:, 1], -math.sin(t) * x + math.cos(t) * z + P.ZP], axis=1)


def film_grids():
    out = []
    for k in range(17):
        g = M.film_corners(k)
        u = np.linspace(0, 1, 7)
        out.append(np.array([g[0] + (g[1] - g[0]) * i + (g[3] - g[0]) * j for i in u for j in np.linspace(0, 1, 15)]))
    return out


def seg_pts(poly, n=60):
    poly = np.asarray(poly, float)
    return np.concatenate([poly[i] + (poly[i + 1] - poly[i]) * np.linspace(0, 1, n)[:, None] for i in range(len(poly) - 1)])


def main():
    W = P.all_world()
    films = film_grids()
    allfilm = np.concatenate(films)
    print("A. antenna geometry (sim layout xrk2j via model.py), clearances, metal")
    err_c, err_a = 0.0, 0.0
    for k in range(16):
        phi = 2 * math.pi * k / 16
        want_c = np.array([60 * math.cos(phi), 60 * math.sin(phi), 40.0 if k % 2 == 0 else -40.0])
        sl = math.radians(45.0 if k % 2 == 0 else -45.0)
        t = np.array([-math.sin(phi), math.cos(phi), 0.0])
        want_a = math.cos(sl) * np.array([0, 0, 1.0]) + math.sin(sl) * t
        c = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 0), k).toTuple()
        e = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple()
        err_c = max(err_c, float(np.linalg.norm(np.array(c) - want_c)))
        err_a = max(err_a, float(np.linalg.norm((np.array(e) - np.array(c)) - want_a)))
        g = M.film_corners(k)
        err_c = max(err_c, float(np.linalg.norm(g.mean(axis=0) - want_c)))
    ok(err_c < 0.01 and err_a < 1e-3, "16 elements", f"film centres r 60 at z +-40 (max error {err_c:.3f} mm), "
       f"long axis +-45 deg in the tangential plane (max error {err_a:.4f})")
    fb = np.array([bbox(W[f"H10_fin_{k:02d}"]) for k in range(16)])
    g = P.gauge_height() + 0.01
    ok(np.all(fb[0::2, 4] < P.UP_Z0) and np.all(fb[0::2, 5] > P.UP_Z1) and np.all(fb[0::2, 4] > P.UP_Z0 - g)
       and np.all(fb[0::2, 5] < P.UP_Z1 + g) and np.all(fb[1::2, 4] < P.LO_Z0) and np.all(fb[1::2, 5] > P.LO_Z1)
       and np.all(fb[1::2, 4] > P.LO_Z0 - g) and np.all(fb[1::2, 5] < P.LO_Z1 + g), "fins through their own plates",
       f"upper fins z {fb[0::2, 4].min():.1f}..{fb[0::2, 5].max():.1f}, lower fins z {fb[1::2, 4].min():.1f}..{fb[1::2, 5].max():.1f}, "
       f"gauge {g - 0.01:.1f} mm")
    cf = bbox(W["H10_fin_16"])
    ok(np.allclose(cf, [-0.9, 0.9, -7, 7, -20, 20], atol=0.05), "centre fin (reference, upright at the centre)", f"{np.round(cf, 2).tolist()}")
    for n, z0, z1 in (("H9_plate_upper", P.UP_Z0, P.UP_Z1), ("H16_plate_lower", P.LO_Z0, P.LO_Z1)):
        b = bbox(W[n])
        ok(abs(b[1] - M.PLATE_R) < 0.05 and abs(b[4] - z0) < 0.05 and abs(b[5] - z1) < 0.05, n, f"r {b[1]:.2f}, z {b[4]:.2f}..{b[5]:.2f}")
    col = W["H7_column"]
    cb = bbox(col)
    ok(cb[4] <= M.Z_TOP and abs(cb[5] + 1) < 0.05, "column", f"z {cb[4]:.1f}..{cb[5]:.1f} (lid to the centre strip)")
    for i, (y0, y1) in enumerate(P.RAILS):
        rb = bbox(W[f"H8_rail_{i + 1}"])
        ok(np.allclose(rb[:4], [-50, -40, y0, y1], atol=0.05) and rb[4] <= M.Z_TOP and abs(rb[5] - P.UP_Z1) < 0.05,
           f"rail {i + 1}", f"x {rb[0]:.1f}..{rb[1]:.1f}, y {rb[2]:.2f}..{rb[3]:.2f}, z {rb[4]:.1f}..{rb[5]:.1f}")
    tray, lid = bbox(W["H1_box_tray"]), bbox(W["H2_box_lid"])
    env = [min(tray[0], lid[0]), max(tray[1], lid[1]), min(tray[2], lid[2]), max(tray[3], lid[3]), min(tray[4], lid[4]), max(tray[5], lid[5])]
    mb = [M.BOX[0], M.BOX[1], M.BOX[2], M.BOX[3], M.Z_BOT, M.Z_TOP]
    ok(np.allclose(env, mb, atol=0.05), "box outside (top 88.9 mm under the centre plane = sim xrk2j)", f"{np.round(env, 2).tolist()}")
    ok(abs(P.ZP - M.PIVOT[2]) < 1e-6, "pivot", f"z {P.ZP:.3f} (model {M.PIVOT[2]:.3f}), axis y through x = 0")
    hb, tb = bbox(W["H4_hub_right"]), bbox(W["H5_trunnion_left"])
    ok(abs((hb[4] + hb[5]) / 2 - P.ZP) < 0.05 and abs((hb[0] + hb[1]) / 2) < 0.05 and abs((tb[4] + tb[5]) / 2 - P.ZP) < 0.05,
       "hub and trunnion on the pivot axis", f"hub z {(hb[4] + hb[5]) / 2:.2f}, trunnion z {(tb[4] + tb[5]) / 2:.2f}")
    frame = {"H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2"} | \
        {f"H10_fin_{k:02d}" for k in range(17)} | {f"H13_post_{i + 1}" for i in range(len(P.POST_PTS))}
    worst = []
    for n, s in W.items():
        if n in frame or P.PARTS.get(n, (None, ""))[1] in ("tool", "base", "wall"):
            continue
        a = pts(s)
        d = np.min(np.linalg.norm(a[:, None, :] - allfilm[None, ::3, :], axis=2))
        worst.append((n, d))
    bad = [w for w in worst if w[1] < 15.0]
    near = min(worst, key=lambda w: w[1])
    ok(not bad, "head parts that are not the antenna frame keep 15 mm from the films",
       f"nearest {near[0]} {near[1]:.1f} mm" if not bad else ", ".join(f"{n} {d:.1f} mm" for n, d in bad))
    # cables in the tier planes (on the plate tops) against the posts
    cab = [seg_pts(M.rib(k)) for k in range(16)] + [seg_pts(M.spine(1)), seg_pts(M.spine(-1)), seg_pts(M.ref_cable())]
    dmin = 1e9
    for i in range(len(P.POST_PTS)):
        pp = pts(W[f"H13_post_{i + 1}"], 0.2)
        for c in cab:
            dmin = min(dmin, float(np.min(np.linalg.norm(pp[:, None, :] - c[None, :, :], axis=2))))
    ok(dmin >= 0.55 + 2.0, "posts clear of the cable paths", f"min {dmin:.1f} mm from a cable centre line (cable r 0.55)")
    # metal: gearbox, motor, power bank
    gearbox = (-20.0, 20.0, P.GB_PLANE, P.GB_PLANE + 35.8, P.GB_BOT, P.GB_TOP)
    motor = (-21.0, 21.0, 97.65, 139.65, P.MOTOR_BOT, P.GB_BOT)
    zf = P.PL_Z0 + P.PL_FLOOR
    # power bank (parts list 21): the seller page gives no size; this is the largest box we allow for (12-02):
    # 76 x 155 x 34 mm (common 20 Ah / 45 W banks are 69-76 x 147-155 x 25-29 mm, compact ones up to about 33 mm thick)
    bank = (-38.0, 38.0, -90.5, 64.5, zf, zf + 34.0)
    for name, b in (("gearbox", gearbox), ("motor", motor), ("power bank", bank)):
        corners = np.array([[x, y, z] for x in np.linspace(b[0], b[1], 5) for y in np.linspace(b[2], b[3], 5)
                            for z in np.linspace(b[4], b[5], 7)])
        dmin, at = 1e9, 0
        for deg in range(-40, 41, 5):
            g = nod_pts(allfilm, deg)
            d = float(np.min(np.linalg.norm(g[:, None, :] - corners[None, :, :], axis=2)))
            if d < dmin:
                dmin, at = d, deg
        ok(b[5] < M.Z_TOP, f"metal: {name} below the box top", f"top z {b[5]:.1f}")
        ok(dmin > 80.0, f"metal: {name} to the films (11-27 rule 80 mm)", f"nearest film {dmin:.0f} mm at {at:+d} deg", warn=True)
    ok(bank[5] <= -200.0, "power bank 200 mm or more under the ring plane", f"top z {bank[5]:.1f}")
    bay = (-P.BAY_X, P.BAY_X, P.PL_Y0 + P.PL_WALL, P.BAY_Y1, zf, P.DECK_Z0)
    ok(bank[0] - bay[0] >= 0.5 and bay[1] - bank[1] >= 0.5 and bank[2] >= bay[2] and bank[3] <= bay[3] and bank[5] <= bay[5] - 0.5,
       "power bank fits the bay", f"bay inside {bay[1] - bay[0]:.1f} x {bay[3] - bay[2]:.1f} x {bay[5] - bay[4]:.1f} mm, "
       f"largest bank allowed {bank[1] - bank[0]:.0f} x {bank[3] - bank[2]:.0f} x {bank[5] - bank[4]:.0f} mm (measure the real one)")
    # motor connector (NEMA17 side plug, about 16 x 8 x 10 mm): the worm axis position on the 5840 box is not on the
    # seller drawing we saw, so the motor centre may sit anywhere from y 109.9 (centred on the box) to 118.65
    room = []
    for yc in (109.9, 118.65):
        room.append(max((yc - 21.0) - P.MOTOR_CAV[2], P.MOTOR_CAV[3] - (yc + 21.0)))
    ok(min(room) >= 9.0, "motor plug has room on one side (turn the motor on its flange)",
       f"free space beside the motor along y: {room[0]:.1f} mm (centred) / {room[1]:.1f} mm (offset); "
       f"along x only {P.MOTOR_CAV[1] - 21.0:.1f} mm, so the plug must face +y or -y")
    # power switch (12-02): the room behind the front wall must be empty (no boss, bay wall, cavity wall in it)
    sw = P.B(P.PL_X - P.PL_WALL - P.SW_BODY[0], P.PL_X - P.PL_WALL - 0.05, P.SW_Y - P.SW_BODY[1] / 2, P.SW_Y + P.SW_BODY[1] / 2,
             P.SW_Z - P.SW_BODY[2] / 2, P.SW_Z + P.SW_BODY[2] / 2)
    hit = sum(sw.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover"))
    inside = sw.cut(P._tray_cavity()).Volume()
    ok(hit < 1.0 and inside < 1.0, "power switch room behind the front wall",
       f"{P.SW_BODY[0]:.0f} x {P.SW_BODY[1]:.0f} x {P.SW_BODY[2]:.0f} mm free inside the tray at y {P.SW_Y:.0f} "
       f"(overlap {hit:.2f} mm3, outside the cavity {inside:.2f} mm3); cut-out {P.SW_CUT_Y} x {P.SW_CUT_Z} mm in a {P.PL_WALL} mm wall")
    # 12-02: loose parts taped on the floors (no printed seats) must find their room free of printed features.
    # WAGO 221-412 13.1 x 18.6 x 8.4 mm and 221-415 30 x 18.6 x 8.4 mm (WAGO datasheets). The PD trigger and the buck
    # are not measured (seller pages could not be read), so the room kept for them is what is checked.
    zf = P.PL_Z0 + P.PL_FLOOR
    base_parts = ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover")
    loose = (
        ("WAGO E (221-412) on the front-strip floor", [(43.0, 56.1, 70.0, 88.6, zf + 0.05, zf + 8.4)], base_parts, True),
        ("PD trigger room on the front-strip floor", [(42.0, 58.0, -76.0, -36.0, zf + 0.05, zf + 8.0)], base_parts, True),
        ("head floor under the SP16T shelf: WAGO A..D (221-415) 2 x 2",
         [(-28.0, 2.0, -15.5, 3.1, P.FLOOR + 0.05, P.FLOOR + 8.4), (4.0, 34.0, -15.5, 3.1, P.FLOOR + 0.05, P.FLOOR + 8.4),
          (-28.0, 2.0, 5.0, 23.6, P.FLOOR + 0.05, P.FLOOR + 8.4), (4.0, 34.0, 5.0, 23.6, P.FLOOR + 0.05, P.FLOOR + 8.4)],
         ("H1_box_tray",), False),
        ("head floor: buck converter", [(-28.0, -6.0, 29.0, 46.0, P.FLOOR + 0.05, P.FLOOR + 8.5)], ("H1_box_tray",), False),
        ("head floor: room for a potted buck up to 32 x 46 x 22 mm (lengthwise)",
         [(-28.0, 4.0, 25.0, 71.0, P.FLOOR + 0.05, P.FLOOR + 22.0)], ("H1_box_tray",), False))
    for label, boxes, solids, in_base in loose:
        hit, out = 0.0, 0.0
        for b in boxes:
            s = P.B(*b)
            hit += sum(s.intersect(W[n]).Volume() for n in solids)
            out += s.cut(P._tray_cavity()).Volume() if in_base else 0.0
        b = np.array(boxes)
        ok(hit < 1.0 and out < 1.0, label, f"x {b[:, 0].min():.1f}..{b[:, 1].max():.1f}, y {b[:, 2].min():.1f}..{b[:, 3].max():.1f}, "
           f"h {b[0, 5] - b[0, 4]:.1f} mm (overlap {hit:.2f} mm3)")
    feet = [abs(x) + P.FOOT_R for (x, y) in P.FEET]
    ok(P.FOOT_R * 2 >= 8.4 and max(feet) < P.PL_X - P.GRIP_C, "pad seats", f"{2 * P.FOOT_R:.1f} mm seats for the 8 mm pads, "
       f"outer edge x {max(feet):.1f} inside the flat bottom (x {P.PL_X - P.GRIP_C:.0f})")
    ok(gearbox[0] >= -20.25 and gearbox[1] <= 20.25 and gearbox[4] >= P.GB_BOT - 0.3 and gearbox[5] <= P.GB_TOP + 0.3,
       "gearbox fits the tower pocket", "58 x 40 profile + 0.3 mm")
    ok(motor[4] >= P.PL_Z0 + P.PL_FLOOR and motor[0] >= P.MOTOR_CAV[0] and motor[1] <= P.MOTOR_CAV[1]
       and motor[2] >= P.MOTOR_CAV[2] and motor[3] <= P.MOTOR_CAV[3],
       "NEMA17 fits the motor cavity", f"bottom {motor[4]:.2f} over the floor {P.PL_Z0 + P.PL_FLOOR:.2f}")
    # 12-02: the wire slot under the hollow trunnion turns with the head, the groove under the left bearing does not.
    # At both end stops a 4 mm round bundle (2 x 22 AWG + 4 motor wires, about 9 mm2) must still go straight down
    # from the bore into the groove without touching the trunnion or the tower (35 deg slot: no room at 40 deg).
    fits = []
    for deg in (-int(P.NOD_MAX), int(P.NOD_MAX)):
        tr = nod(W["H5_trunnion_left"], deg)
        free = []
        for i in range(-30, 31):
            x = i / 10.0
            yc = (P.WIRE_SLOT_Y[0] + P.WIRE_SLOT_Y[1]) / 2.0                 # middle of the full-width part
            probe = P.C(2.0, (x, yc, P.ZP - 4.0), (x, yc, P.ZP - 16.0))
            if tr.intersect(probe).Volume() < 0.01 and W["B2_deck_towers"].intersect(probe).Volume() < 0.01:
                free.append(x)
        fits.append((deg, free))
    ok(all(f for _, f in fits), "6 wires from the hollow trunnion into the tower groove at both end stops",
       f"slot +-{P.WIRE_SLOT:.0f} deg (+-{P.WIRE_SLOT_TOP:.0f} at the outer end), groove x +-{P.TOWER_GROOVE_X}; 4 mm bundle centre free at "
       + ", ".join(f"{d:+d} deg x {min(f):.1f}..{max(f):.1f}" if f else f"{d:+d} deg nowhere" for d, f in fits))

    # printed base parts (PLA, not in the simulation) against the films at every nod: the 12-02 exterior must not
    # bring plastic closer than the 11-27/12-02 base did (right tower top, 40 mm or more)
    bp = np.concatenate([pts(W[n], 0.6) for n in ("B2_deck_towers", "B3_tower_cover", "B5_tower_cap", "B1_plinth_tray")])
    dmin, at = 1e9, 0
    for deg in range(-40, 41, 5):
        g = nod_pts(allfilm[::2], deg)
        d = float(np.min(np.linalg.norm(g[:, None, :] - bp[None, ::2, :], axis=2)))
        if d < dmin:
            dmin, at = d, deg
    ok(dmin >= 40.0, "printed base parts to the films (plastic, 12-02 exterior)", f"nearest {dmin:.0f} mm at {at:+d} deg (need 40)")

    print(f"B. nod sweep -{P.NOD_MAX:.0f}..+{P.NOD_MAX:.0f} deg against the base (pairs every 2 deg) and the wall (every 1 deg)")
    head = {"box": P.B(-P.BX, P.BX, -P.BY, P.BY, P.Z_BOT, P.Z_TOP, rz=6.0, rbot=4.5),
            "hub": W["H4_hub_right"], "trunnion": W["H5_trunnion_left"], "clip": W["H6_trunnion_clip"],
            "plate_up": W["H9_plate_upper"], "plate_lo": W["H16_plate_lower"], "strip": W["H15_centre_strip"],
            "sleeve": W["H11_column_sleeve"], "buttress": W["H12_rail_buttress"], "column": W["H7_column"]}
    for k in range(17):
        head[f"fin{k}"] = W[f"H10_fin_{k:02d}"]
    head["bundle"] = P.C(3.0, (P.G[0], P.G[1], P.TIER_DZ), (P.G[0], P.G[1], P.Z_TOP))
    base = {"deck_towers": W["B2_deck_towers"], "tray": W["B1_plinth_tray"], "cover": W["B3_tower_cover"],
            "door": W["B4_battery_door"], "bracket": W["W1_wall_bracket"], "cap": W["B5_tower_cap"]}
    iface = {("trunnion", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("trunnion", "cap"), ("clip", "cap")}
    near = {("trunnion", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("box", "deck_towers"),
            ("trunnion", "cap"), ("clip", "cap"), ("box", "cap"), ("box", "tray"), ("box", "cover"), ("hub", "cover"),
            ("box", "bracket"), ("plate_up", "bracket"), ("plate_lo", "bracket"), ("bundle", "bracket"),
            ("plate_up", "deck_towers"), ("plate_lo", "deck_towers"), ("plate_up", "cap"), ("plate_lo", "cap"),
            ("plate_up", "cover"), ("plate_lo", "cover")}
    for k in range(16):
        near |= {(f"fin{k}", "bracket"), (f"fin{k}", "deck_towers"), (f"fin{k}", "cap"), (f"fin{k}", "cover")}
    res = {}
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 2):
        moved = {n: nod(s, deg) for n, s in head.items()}
        for (hn, bn) in near:
            d = moved[hn].distance(base[bn])
            if (hn, bn) not in res or d < res[(hn, bn)][0]:
                res[(hn, bn)] = (d, deg)
    shown = 0
    for (hn, bn), (d, deg) in sorted(res.items(), key=lambda kv: kv[1][0]):
        lim = 0.1 if (hn, bn) in iface else 3.0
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
    print(f"         overall: x {-P.PL_X:.0f}..{P.PL_X:.0f}, y {P.PL_Y0:.1f}..{P.PL_Y1:.1f}, z {P.PL_Z0 - 1.0:.1f}..{ztop:.1f} mm (nod 0, feet 1 mm)")

    print("E. STL files")
    import trimesh
    sd = os.path.join(HERE, "stl")
    for f in sorted(os.listdir(sd)):
        if not f.endswith(".stl"):
            continue
        m = trimesh.load(os.path.join(sd, f), force="mesh")
        ext = m.bounds[1] - m.bounds[0]
        ok(m.is_watertight and max(ext) <= 256.0, f, f"watertight {m.is_watertight}, {ext[0]:.0f} x {ext[1]:.0f} x {ext[2]:.0f} mm, "
           f"{len(m.faces)} triangles")
    print("WARN:", WARNS if WARNS else "none")
    print("FAILED:", FAILS if FAILS else "none")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
