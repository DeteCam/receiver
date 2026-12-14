"""Weight, centre of mass, nod torque and tip-over of the receiver.  [calculation from design values, nothing measured]
Printed parts: volume, surface and centroid from printed_parts.py; the mass comes from a shell + infill model whose scale was
set plate by plate from the Bambu Studio filament weights of the 2026-12-03 slicing (profile density 1.24 g/cm3; the
factors below). Bought parts: seller / datasheet weights or estimates (BOUGHT below, evidence in hardware/cad/README.md
section 3) at their CAD places.
Frame as printed_parts.py: origin = ring centre, +x = room side (front), y = nod axis direction, z up; the head (box, antenna
frame, cover and everything in the box) nods about the y axis through (0, 0, ZP); nod > 0 leans the head to +x.
Run:  python3 hardware/cad/weight_torque_tipover.py [--json]     (check_part_geometry.py section F calls report())"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import printed_parts as P  # noqa: E402

G0 = 9.80665
RHO_PROFILE = 1.24          # g/cm3, Generic PLA of the slicer profile
RHO_MATTE = 1.31            # g/cm3, PLA Matte data sheet value (the filament at hand is a matte PLA; its own sheet was not found)
FOOT_H = 10.0               # rubber feet 18 x 10 mm
FOOT_EDGE = 6.0             # the contact patch of a foot reaches about this far outside its centre
# slicer plates: name -> (parts on it, walls, infill fraction, sliced weight / model weight in the 12-03 slicing)
PLATES = {
    1: (("B1_plinth_tray", "B3_tower_cover", "B4_battery_door"), 3, 0.20, 0.9021),
    2: (("B2_deck_towers", "B5_tower_cap", "H4_hub_right", "H5_trunnion_left", "H6_trunnion_clip"), 4, 0.40, 0.9223),
    3: (("H1_box_tray", "H3_sp16t_bridge", "H20_tmc_finger"), 3, 0.20, 0.9713),
    4: (("H2_box_lid", "H8_rail_1", "H8_rail_2", "H15_centre_strip", "H12_rail_buttress"), 3, 0.20, 0.8820),
    5: (("H9_plate_upper", "H16_plate_lower"), 3, 0.20, 0.8702),
    6: (tuple(f"H10_fin_{k:02d}" for k in range(17)), 3, 0.20, 0.9922),
    7: (("H7_column", "H11_column_sleeve"), 4, 0.40, 1.0325),
    8: (tuple(f"H13_post_{i + 1}" for i in range(3)), 4, 1.00, 1.0020),
    9: (("W1_wall_bracket",), 4, 0.30, 1.0430),
    10: (("H17_lock_ring_upper", "H18_lock_ring_lower"), 4, 0.40, 0.8746),
    11: (("B6_bank_sleeve", "B8_groove_cover"), 3, 0.20, 0.9107),
}
SOLID = ("H21_head_cover", "H22_cover_soffit", "H22_cover_soffit_back")  # thin shells: every line is wall, mass = volume x density
F = P.FLOOR
# bought parts: name -> (group, grams, (x, y, z) of the centre, half sizes for the inertia, evidence)
BOUGHT = {
    # ---- base (does not nod)
    "worm gearbox 5840": ("base", 190.0, (0.0, P.GB_PLANE + 15.4, (P.GB_TOP + P.GB_BOT) / 2.0), (20, 15.4, 29), "estimate: set 0.50-0.60 kg (sellers), 48 mm NEMA17 about 0.38 kg"),
    "NEMA17 48 mm": ("base", 380.0, (0.0, P.GB_PLANE + 15.4, (P.GB_BOT + P.MOTOR_BOT) / 2.0), (21, 21, 24), "estimate: 17HS19 class 0.35-0.40 kg"),
    "power bank 20,000 mAh": ("base", 350.0, (0.0, P.BANK_Y0 + P.BANK[1] / 2.0, P.PL_Z0 + P.PL_FLOOR + 1.0 + P.BANK[2] / 2.0), (35, 54.5, 14), "estimate 300-400 g (seller page has no weight in text)"),
    "PD trigger, switch, WAGO E, P1 cable, base wires": ("base", 45.0, (50.0, 20.0, P.PL_Z0 + 15.0), (10, 60, 8), "estimate"),
    "rubber feet x4": ("base", 12.0, (0.0, 22.0, P.PL_Z0 - 5.0), (45, 106, 5), "estimate"),
    "steel screws and nuts in the base": ("base", 22.0, (0.0, 30.0, P.DECK_Z0), (55, 100, 20), "estimate (S6-S9, about 1.2 g per M3 x 12 + nut)"),
    # ---- head (nods)
    "CM4-IO-BASE-A + CM4 + heat sink": ("head", 67.0, ((P.CARRIER[0] + P.CARRIER[1]) / 2.0, (P.CARRIER[2] + P.CARRIER[3]) / 2.0, F + 14.0), (42, 28, 6), "carrier 34-45 g (Waveshare page 45 g, may include packing), CM4 about 12 g, heat sink about 15 g: estimate"),
    "AX210 + M.2 adapter": ("head", 6.0, (0.0, -48.0, F + 4.0), (25, 11, 2), "AX210 2.83 g (Intel brief), adapter about 3 g"),
    "SP16T board": ("head", 60.0, ((P.SP_X[0] + P.SP_X[1]) / 2.0, 0.0, P.SP_Z0 + 1.0), (30, 50, 3), "estimate from the board size and 17 SMA jacks"),
    "17 SMA - U.FL adapters": ("head", 50.0, (-14.0, 0.0, P.SP_ZM), (35, 60, 4), "2.94 g each (comparable brand data sheet)"),
    "2 attenuators + 4 RG316 jumpers": ("head", 51.0, (0.0, 0.0, -108.0), (45, 55, 10), "4.3 g each, jumpers about 16 g/m + plugs: estimate"),
    "2 Wilkinson boards": ("head", 26.0, (-2.0, -1.0, P.SPLIT_Z), (33, 52, 4), "estimate"),
    "pigtails, Pico H, TMC2209, ADXL345": ("head", 20.0, (30.0, 30.0, F + 9.0), (40, 45, 6), "estimate (Pico 5-6 g, GY-291 1.5 g)"),
    "5 V buck (potted)": ("head", 45.0, (P.BUCK_C[0], P.BUCK_C[1], F + P.BUCK_PAD + 9.0), (23, 16, 9), "estimate (a comparable 5 V 5 A sealed buck: about 50 g)"),
    "4 WAGO 221-415": ("head", 16.2, (-13.0, 2.0, F + 4.2), (48, 22, 4.2), "4.05 g each (WAGO data sheet)"),
    "dupont wires, USB cables, power wires in the box": ("head", 50.0, (5.0, 10.0, -122.0), (50, 60, 15), "estimate"),
    "screws and nuts of the head (steel S1-S5, nylon N1-N10)": ("head", 16.0, (0.0, 0.0, -115.0), (60, 75, 25), "estimate"),
    "17 film antennas with cables": ("head", 18.0, (-10.0, -5.0, -25.0), (60, 60, 60), "1.06 g each (Molex 146153, 300 mm cable)"),
}


def _props():
    """Volume (mm3), area (mm2), centroid and bounding box of every printed part (cached next to this file)."""
    cache = os.path.join(HERE, ".weight_torque_tipover_cache.json")
    stamp = os.path.getmtime(os.path.join(HERE, "printed_parts.py"))
    if os.path.exists(cache):
        d = json.load(open(cache))
        if d.get("stamp") == stamp:
            return d["parts"]
    out = {}
    for n, s in P.all_world().items():
        c, bb = s.Center(), s.BoundingBox()
        out[n] = dict(v=s.Volume(), a=s.Area(), c=(c.x, c.y, c.z), bb=(bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax))
    json.dump(dict(stamp=stamp, parts=out), open(cache, "w"))
    return out


def printed_masses(rho=RHO_PROFILE):
    """{part: grams}. Shell + infill model with the plate factors of the 12-03 slicing; parts on no plate use the mean."""
    pr, m = _props(), {}
    raw = lambda n, walls, fill: (lambda v, sh: sh + fill * (v - sh))(pr[n]["v"], min(pr[n]["v"], pr[n]["a"] * (0.42 * walls + 0.9) / 2.0)) * RHO_PROFILE / 1000.0  # noqa: E731
    for names, walls, fill, k in PLATES.values():
        m.update({n: raw(n, walls, fill) * k for n in names})
    k_mean = sum(p[3] for p in PLATES.values()) / len(PLATES)
    for n in pr:
        if n in SOLID:
            m[n] = pr[n]["v"] * RHO_PROFILE / 1000.0
        elif n not in m:
            m[n] = raw(n, 3, 0.20) * k_mean
    return {n: v * rho / RHO_PROFILE for n, v in m.items()}


def items(rho=RHO_PROFILE, cover=True, bank=True, tweak=None):
    """[(name, group, grams, centre, half sizes)] of everything on the table (no wall bracket). tweak: {name: factor}."""
    pr, pm = _props(), printed_masses(rho)
    out = []
    for n, g in pm.items():
        if n.startswith("W1") or (n.startswith(("H21", "H22")) and not cover):
            continue
        bb = pr[n]["bb"]
        out.append((n, "head" if n.startswith("H") else "base", g, pr[n]["c"], ((bb[1] - bb[0]) / 2, (bb[3] - bb[2]) / 2, (bb[5] - bb[4]) / 2)))
    for n, (grp, g, c, h, _) in BOUGHT.items():
        if n.startswith("power bank") and not bank:
            continue
        out.append((n, grp, g, c, h))
    if tweak:
        out = [(n, grp, g * next((f for key, f in tweak.items() if key in n or key == grp), 1.0), c, h) for n, grp, g, c, h in out]
    return out


def group(its, grp):
    sel = [i for i in its if i[1] == grp]
    m = sum(i[2] for i in sel)
    c = tuple(sum(i[2] * i[3][k] for i in sel) / m for k in range(3))
    return m / 1000.0, c            # kg, mm


def head_inertia(its):
    """Moment of inertia of the head about the nod axis, kg m2 (boxes of uniform density about their own centres)."""
    tot = 0.0
    for n, grp, g, c, h in its:
        if grp == "head":
            dx, dz = c[0], c[2] - P.ZP
            tot += g / 1000.0 * ((dx * dx + dz * dz) + ((2 * h[0]) ** 2 + (2 * h[2]) ** 2) / 12.0) * 1e-6
    return tot


def nod_xz(c, deg):
    """A head point at nod deg (rotation about the y axis through the pivot; nod > 0 leans to +x)."""
    t, x, z = math.radians(deg), c[0], c[2] - P.ZP
    return x * math.cos(t) + z * math.sin(t), c[1], P.ZP - x * math.sin(t) + z * math.cos(t)


def state(its, deg):
    """Total mass (kg), centre of mass (mm) and head gravity torque about the nod axis (N m, > 0 pulls toward +x) at a nod."""
    mh, ch = group(its, "head")
    mb, cb = group(its, "base")
    chn = nod_xz(ch, deg)
    m = mh + mb
    com = tuple((mh * chn[k] + mb * cb[k]) / m for k in range(3))
    return m, com, mh * G0 * (chn[0]) * 1e-3


def tip(its, deg, feet=None, edge=FOOT_EDGE):
    """Tip-over numbers at a nod: for each direction the lever (mm) from the centre of mass to the foot line, the
    incline (deg) at which it tips, and the horizontal push (N) at the highest point that starts to tip it."""
    feet = feet or P.FEET
    m, com, _ = state(its, deg)
    z_table = P.PL_Z0 - FOOT_H
    h = com[2] - z_table
    xs, ys = [f[0] for f in feet], [f[1] for f in feet]
    top = max(nod_xz((sx * (P.COV_R_IN + P.COV_WALL), 0.0, P.COV_ROOF_IN + P.COV_ROOF), deg)[2] for sx in (-1, 1)) - z_table
    out = {}
    for name, lever in (("front +x", max(xs) + edge - com[0]), ("back -x", com[0] - (min(xs) - edge)),
                        ("right +y", max(ys) + edge - com[1]), ("left -y", com[1] - (min(ys) - edge))):
        out[name] = (lever, math.degrees(math.atan2(lever, h)), m * G0 * lever / top)
    return m, com, h, top, out


def motor(i_rms, t_hold=0.42, i_rated=1.5, ratio=51.0, eta=0.30, usable=0.7):
    """Output torque (N m) of the worm stepper at a driver current (A rms): moving (usable share of the holding torque,
    running efficiency) and at stall (full holding torque, the same efficiency: upper bound for a jam)."""
    t_m = t_hold * min(1.0, i_rms * math.sqrt(2.0) / i_rated)
    return t_m * usable * ratio * eta, t_m * ratio * eta


def wall(its, m_bracket):
    """On the wall bracket (W1): the weight hangs 175 mm in front of the wall. Shear on the two suction cups and the
    pull on the upper one (the plate pivots about its lower edge). m_bracket in kg."""
    m, com, _ = state(its, 0.0)
    dz = -P.BASE_DROP - P.BASE_DEEPER
    z_up, z_lo, z_edge = -140.0 + dz, -250.0 + dz, -262.0 + dz
    mom = (m * (com[0] - P.WALL_X) + m_bracket * 60.0) * G0 * 1e-3          # N m about the wall plane (bracket centre about 60 mm out)
    a_up, a_lo = z_up - z_edge, z_lo - z_edge
    pull_up = mom * a_up / (a_up ** 2 + a_lo ** 2) * 1e3                      # N, forces in proportion to their lever
    return (m + m_bracket) * G0, mom, pull_up


def report(out=print):
    res = {}
    pm = printed_masses()
    its = items()
    mh, ch = group(its, "head")
    mb, cb = group(its, "base")
    out("F. weight, centre of mass, nod torque, tip-over (calculated; printed parts at 1.24 g/cm3, bought parts from seller data or estimates)")
    cov = sum(g for n, g in pm.items() if n.startswith(("H21", "H22")))
    out(f"   printed: head {sum(g for n, g in pm.items() if n.startswith('H')):.0f} g (cover and its two strips {cov:.0f} g), base "
        f"{sum(g for n, g in pm.items() if n.startswith('B')):.0f} g, wall bracket {pm['W1_wall_bracket']:.0f} g; "
        f"receiver without the bracket {sum(g for n, g in pm.items() if not n.startswith('W')):.0f} g at 1.24, "
        f"{sum(g for n, g in printed_masses(RHO_MATTE).items() if not n.startswith('W')):.0f} g at {RHO_MATTE} g/cm3")
    out(f"   head (nods) {mh * 1000:.0f} g, centre of mass x {ch[0]:+.1f}, y {ch[1]:+.1f}, {ch[2] - P.ZP:+.1f} mm above the nod axis; "
        f"base {mb * 1000:.0f} g, centre x {cb[0]:+.1f}, y {cb[1]:+.1f}, {cb[2] - (P.PL_Z0 - FOOT_H):.1f} mm above the table; total {(mh + mb):.2f} kg")
    inert = head_inertia(its)
    tq = {d: state(its, d)[2] for d in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1)}
    worst = max(tq, key=lambda d: abs(tq[d]))
    out(f"   gravity torque on the nod axis: {tq[-40]:+.3f} N m at -40, {tq[0]:+.3f} at 0, {tq[40]:+.3f} at +40 (largest {abs(tq[worst]):.3f} at {worst:+d}); "
        f"head inertia {inert:.4f} kg m2, so 2 rad/s2 adds {inert * 2.0:.3f} N m")
    res.update(head_kg=mh, head_com=ch, base_kg=mb, base_com=cb, total_kg=mh + mb, torque=tq, torque_max=abs(tq[worst]), inertia=inert,
               printed_g=sum(g for n, g in pm.items() if not n.startswith("W")), cover_g=cov, bracket_g=pm["W1_wall_bracket"])
    res["motor"] = {}
    for i in (0.2, 0.3, 0.35, 0.4, 0.6, 0.8):
        mv, st = motor(i)
        res["motor"][i] = (mv, st)
        out(f"   driver {i:.2f} A rms: output about {mv:.2f} N m moving ({mv / abs(tq[worst]):.1f} x the gravity torque), up to {st:.2f} N m at a jam "
            f"(seller table at 50:1: rated 0.98, instantaneous 2.45 N m)")
    for deg in (0, 40, -40):
        m, com, h, top, t = tip(its, deg)
        out(f"   nod {deg:+d}: centre of mass x {com[0]:+.1f}, y {com[1]:+.1f}, {h:.1f} mm above the table, top {top:.0f} mm; " +
            "; ".join(f"{k}: lever {v[0]:.0f} mm, tips at {v[1]:.1f} deg, push {v[2]:.1f} N" for k, v in t.items()))
        res[f"tip_{deg}"] = t
    # how the answer moves with what is not known yet: heavier filament, lighter / heavier bank, no bank, no cover
    var = {"PLA 1.31 g/cm3": dict(rho=RHO_MATTE), "bank 300 g": dict(tweak={"power bank": 300.0 / 350.0}),
           "bank 400 g": dict(tweak={"power bank": 400.0 / 350.0}), "no bank": dict(bank=False), "no cover": dict(cover=False),
           "head parts +20 %": dict(tweak={"head": 1.2})}
    res["variants"] = {}
    for name, kw in var.items():
        v = items(**kw)
        tqv = max(abs(state(v, d)[2]) for d in (-40, 40))
        worst_t = min(min(x[1] for x in tip(v, d)[4].values()) for d in (0, 40, -40))
        worst_p = min(min(x[2] for x in tip(v, d)[4].values()) for d in (0, 40, -40))
        res["variants"][name] = (group(v, "head")[0] + group(v, "base")[0], tqv, worst_t, worst_p)
        out(f"   if {name}: total {res['variants'][name][0]:.2f} kg, largest gravity torque {tqv:.3f} N m, tips first at {worst_t:.1f} deg, "
            f"smallest push {worst_p:.1f} N")
    w, mom, pull = wall(its, pm["W1_wall_bracket"] / 1000.0)
    res["wall"] = (w, mom, pull)
    out(f"   on the wall bracket: {w:.1f} N down on two suction cups ({w / 2:.1f} N each along the wall), moment {mom:.2f} N m, "
        f"pull on the upper cup about {pull:.0f} N (the cups' rating is not on the seller page: always hang the safety line)")
    return res


if __name__ == "__main__":
    r = report()
    if "--json" in sys.argv:
        print(json.dumps({k: v for k, v in r.items() if k != "torque"}, default=str))
