"""Weight, centre of mass, nod torque and tip-over of the receiver.  [calculation from design values, nothing measured]
Printed parts: volume, surface and centroid from printed_parts.py; the mass comes from a shell + infill model whose scale was
set plate by plate from the Bambu Studio filament weights of the 2026-12-03 slicing (profile density 1.24 g/cm3; the
factors below). Bought parts: seller / datasheet weights or estimates (BOUGHT below, each with its evidence) at
their CAD places.
Frame as printed_parts.py: origin = ring centre, +x = room side (front), y = nod axis direction, z up; the head (box, antenna
frame, cover and everything in the box) nods about the y axis through (0, 0, ZP); nod > 0 leans the head to +x.
Run:  python3 hardware/cad/weight_torque_tipover.py [--motor 1.5A] [--json]     (check_part_geometry.py section F calls report())
      --motor: label of the nod motor, see MOTORS (default: the bought motor)"""
import argparse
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
# slicer plates: name -> (parts on it, walls, infill fraction, sliced weight / model weight in the slicing of 2026-12-03)
PLATES = {
    1: (("B1_plinth_tray", "B3_tower_cover", "B4_battery_door"), 3, 0.20, 0.9021),
    2: (("B2_deck_towers", "B5_tower_cap", "H4_hub_right", "H5_trunnion_left", "H6_trunnion_clip", "H23_drum"), 4, 0.40, 0.9223),
    3: (("H1_box_tray", "H3_sp16t_bridge", "H20_tmc_finger", "H24_window_cover"), 3, 0.20, 0.9713),
    4: (("H2_box_lid", "H15_centre_strip", "H12_rail_buttress"), 3, 0.20, 0.8820),
    5: (("H9_plate_upper", "H16_plate_lower"), 3, 0.20, 0.8702),
    6: (tuple(f"H10_fin_{k:02d}" for k in range(17)), 3, 0.20, 0.9922),
    7: (("H7_column", "H11_column_sleeve"), 4, 0.40, 1.0325),
    8: (tuple(f"H13{c}_post_{i + 1}" for c in "ab" for i in range(3)) + ("H8_rail_1", "H8_rail_2", "H25_column_clip"), 4, 1.00, 1.0020),
    9: (("W1_wall_bracket",), 4, 0.30, 1.0430),
    10: (("H17_lock_ring_upper", "H18_lock_ring_lower"), 4, 0.40, 0.8746),
    11: (("B8_groove_cover",), 3, 0.20, 0.9107),
    "11, B6": (("B6_bank_sleeve",), 4, 1.00, 0.9753),       # solid; sliced alone on 2026-12-24
}
SOLID = ("H21_head_cover", "H22_cover_soffit", "H22_cover_soffit_back")  # thin shells: every line is wall, mass = volume x density
# nod motor: label -> (rated current, A rms per phase; holding torque, N m; start Vref, V; upper Vref, V). The efficiency of the
# worm gearbox is not known, so the start value has to work over a range of it:
#   start, 0.16 x current / torque: with EFF_LOW the motor still gives START_MARGIN x the torque that nodding needs, and with
#   EFF_HIGH a jammed head still stays below GEAR_MAX
#   upper, 0.203 x current / torque: a jam stays below GEAR_MAX with GEAR_EFF. Only for a head that slips at the start value
# The rule before was 3 x the need with GEAR_EFF alone. Its start value (0.51 V for the 1.3 A motor) passes GEAR_MAX at a jam as
# soon as the efficiency is over 33 %. The table in hardware/회로_설계.md 4.4 and hardware/schematic/power_budget.py have the same
# values: change them together
MOTORS = {"1.3A": (1.3, 0.52, 0.40, 0.51), "1.5A": (1.5, 0.42, 0.57, 0.73)}
MOTOR = "1.3A"              # label of the bought motor; set "1.5A" if the motor in hand says 1.5 A
RMS_PER_VREF = 0.71         # coil current per volt of Vref, A rms (MKS TMC2209 V2.0, 0.11 ohm sense resistors)
GEAR_RATIO, GEAR_EFF = 51.0, 0.30       # worm gearbox 5840: ratio and running efficiency, estimates from the seller's data
EFF_LOW, EFF_HIGH = 0.20, 0.40          # range of the efficiency that the start Vref is chosen for
START_MARGIN = 1.5                      # moving torque over the need, at the start Vref with EFF_LOW
RUN_SHARE = 0.7             # share of the holding torque that a moving stepper can use (assumed)
GEAR_MAX = 2.45             # N m, instantaneous torque of the gearbox at 50:1 (seller table)
F = P.FLOOR
# bought parts: name -> (group, grams, (x, y, z) of the centre, half sizes for the inertia, evidence)
BOUGHT = {
    # ---- base (does not nod)
    "worm gearbox 5840": ("base", 190.0, (0.0, P.GB_PLANE + 15.4, (P.GB_TOP + P.GB_BOT) / 2.0), (20, 15.4, 29), "estimate: set 0.50-0.60 kg (sellers), 48 mm NEMA17 about 0.38 kg"),
    "NEMA17 48 mm": ("base", 380.0, (0.0, P.MOTOR_Y, (P.GB_BOT + P.MOTOR_BOT) / 2.0), (21, 21, 24), "estimate: 17HS19 class 0.35-0.40 kg"),
    "power bank 20,000 mAh": ("base", 350.0, (0.0, P.BANK_Y0 + P.BANK[1] / 2.0, P.PL_Z0 + P.PL_FLOOR + 1.0 + P.BANK[2] / 2.0), (35, 54.5, 14), "estimate 300-400 g (seller page has no weight in text)"),
    "PD trigger, switch, WAGO E, P1 cable, base wires": ("base", 45.0, (50.0, 20.0, P.PL_Z0 + 15.0), (10, 60, 8), "estimate"),
    "rubber feet x4": ("base", 12.0, (0.0, 22.0, P.PL_Z0 - 5.0), (45, 106, 5), "estimate"),
    "steel screws and nuts in the base": ("base", 22.0, (0.0, 30.0, P.DECK_Z0), (55, 100, 20), "estimate (about 1.2 g per M3 x 12 + nut)"),
    "bias spring, 2 x 623VV, cord, their screws, cap plunger + nut": ("base", 17.0, (-40.0, 40.0, P.CORD_Z), (15, 60, 5), "estimate (623VV about 2.5 g, spring about 4 g, M5 plunger about 1 g, its nut 1.2 g)"),
    # ---- head (nods)
    "CM4-IO-BASE-A + CM4 + heat sink": ("head", 67.0, ((P.CARRIER[0] + P.CARRIER[1]) / 2.0, (P.CARRIER[2] + P.CARRIER[3]) / 2.0, F + 14.0), (42, 28, 6), "carrier 34-45 g (Waveshare page 45 g, may include packing), CM4 about 12 g, heat sink about 15 g: estimate"),
    "AX210 + M.2 adapter": ("head", 6.0, (0.0, -48.0, F + 4.0), (25, 11, 2), "AX210 2.83 g (Intel brief), adapter about 3 g"),
    "SP16T board": ("head", 60.0, ((P.SP_X[0] + P.SP_X[1]) / 2.0, 0.0, P.SP_Z0 + 1.0), (30, 50, 3), "estimate from the board size and 17 SMA jacks"),
    "17 SMA - U.FL adapters": ("head", 50.0, (-14.0, 0.0, P.SP_ZM), (35, 60, 4), "2.94 g each (comparable brand data sheet)"),
    "2 attenuators + 4 RG316 jumpers": ("head", 51.0, (0.0, 0.0, -108.0), (45, 55, 10), "4.3 g each, jumpers about 16 g/m + plugs: estimate"),
    "2 Wilkinson boards": ("head", 26.0, (-2.0, -1.0, P.SPLIT_MID), (33, 52, 4), "estimate"),
    "pigtails, Pico H, TMC2209, ADXL345": ("head", 20.0, (30.0, 30.0, F + 9.0), (40, 45, 6), "estimate (Pico 5-6 g, GY-291 1.5 g)"),
    "5 V buck (potted)": ("head", 45.0, (P.BUCK_C[0], P.BUCK_C[1], F + P.BUCK_PAD + 9.0), (23, 16, 9), "estimate (a comparable 5 V 5 A sealed buck: about 50 g)"),
    "4 WAGO 221-415": ("head", 16.2, (-13.0, 2.0, F + 4.2), (48, 22, 4.2), "4.05 g each (WAGO data sheet)"),
    "4 WAGO 221-412 of the motor leads": ("head", 6.8, (sum(P.MWAGO_X) / 2.0 + P.MWAGO[1] / 2.0, P.MWAGO_Y0 + P.MWAGO[0] / 2.0, F + P.MWAGO[2]),
                                          (24, 6.6, 8.4), "1.7 g each (WAGO data sheet)"),
    "dupont wires, USB cables, power wires in the box": ("head", 50.0, (5.0, 10.0, -122.0), (50, 60, 15), "estimate"),
    "screws and nuts of the head (steel, nylon)": ("head", 20.0, (0.0, 0.0, -115.0), (60, 75, 25), "estimate"),
    "2 ball plungers M5 with nuts in the hub": ("head", 4.4, (0.0, 83.0, P.ZP), (9, 4, 9), "estimate (about 1 g each, nuts 1.2 g)"),
    "17 film antennas with cables": ("head", 18.0, (-10.0, -5.0, -25.0), (60, 60, 60), "1.06 g each (Molex 146153, 300 mm cable)"),
}


def _props():
    """Volume (mm3), area (mm2), centroid and bounding box of every printed part (cached next to this file)."""
    cache = os.path.join(HERE, ".weight_torque_tipover_cache.json")
    stamp = [os.path.getmtime(os.path.join(HERE, f"{m}.py")) for m in P.SOURCES]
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
    """{part: grams}. Shell + infill model with the plate factors of the slicing of 2026-12-03; parts on no plate use the mean."""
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


def motor(i_rms, eff=GEAR_EFF):
    """Output torque (N m) of the worm stepper at a driver current (A rms) with a gearbox efficiency: moving (usable share of
    the holding torque) and at stall (full holding torque, the same efficiency: upper bound for a jam).
    The rated current on a stepper label is an rms value per phase, the same basis as the driver's rms current, so the
    motor torque is label holding torque x (rms current / rated current), without a factor sqrt(2)."""
    rated, hold = MOTORS[MOTOR][:2]
    jam = hold * min(1.0, i_rms / rated) * GEAR_RATIO * eff
    return jam * RUN_SHARE, jam


def axis_loads(its, mu=0.35):
    """Loads on the two nod bearings (N) and their friction torque (N m). The head rests on the left trunnion (r 9) and,
    on the gearbox output shaft (r 4) in the right bearing of the tower wall; the gearbox and the motor hang
    on that shaft, so all their weight goes to the right bearing (the crush ribs of the pocket may carry some: upper
    bound). mu: dry PLA on steel / on PLA, assumed (not measured)."""
    mh, ch = group(its, "head")
    drive = [i for i in its if i[0].startswith(("worm gearbox", "NEMA17"))]
    md = sum(i[2] for i in drive) / 1000.0
    yd = sum(i[2] * i[3][1] for i in drive) / (md * 1000.0)
    y_l = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
    y_r = (P.TOWER_R_Y0 + P.GB_PLANE - P.GB_HUB - 0.2 - P.SHAFT_BRG_CH) / 2.0
    w_h, w_d = mh * G0, md * G0
    f_r = (w_h * (ch[1] - y_l) + w_d * (yd - y_l)) / (y_r - y_l)
    f_l = w_h + w_d - f_r
    return f_l, f_r, mu * (f_l * 9.0 + f_r * 4.0) * 1e-3


# The bias cord (tilt_drive.py: drum H23, pulleys, extension spring) pulls the head toward -theta at
# every nod so that the worm gear always rests on the same flank; the ball plungers take out the axial play and the
# play of the left bearing. They add friction that the motor has to move as well.
PLUNGER_F = 7.2             # N, ball force of each M5 ball plunger at its working stroke: MISUMI C-BPK M5 (body 8, ball 3,
                            # stroke 1, 4 N at rest .. 20 N fully in: 16 N/mm), 0.2 mm in (hub: flush bodies and the 0.8 mm gauge;
                            # cap: in to the stop, then one turn back). +-0.1 mm gives 5.6 .. 8.8 N, a body of 10 mm 11.2 N
MU_BALL = 0.35              # steel ball sliding on PLA (assumed, as mu of the bearings)


def spring_force(deg, fi=None, k=None, pre=0.0):
    """Pull of the extension spring (N) at a nod: initial tension + rate x stretch; pre: extra stretch at -NOD_MAX set by
    where the stopper knot is tied (assembly step G1)."""
    fi = P.SPRING[4] if fi is None else fi
    k = P.SPRING[3] if k is None else k
    return fi + k * (P.spring_stretch(deg) + pre)


def bias(its, deg, **kw):
    """(E, gravity, spring) torque on the nod axis (N m, > 0 toward +x). E < 0 at every nod: the gear rests on one flank."""
    g = state(its, deg)[2]
    s = -spring_force(deg, **kw) * P.CORD_R * 1e-3
    return g + s, g, s


def friction(its, deg, f_p=PLUNGER_F, mu=0.35, **kw):
    """Friction torque (N m) on the nod axis with the bias at a nod: left V (two flats at +-V_HALF, r 9) loaded by the
    head and the cap plunger, the cap ball on the trunnion top (r 9), the right bearing (r 4) loaded by the head, the
    drive and the cord pull, the two hub plungers on the tower wall (r PLUNGER_R). mu as axis_loads (assumed)."""
    f_l, f_r, _ = axis_loads(its, mu)
    t = spring_force(deg, **kw)
    y_l = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
    y_r = (P.TOWER_R_Y0 + P.GB_PLANE - P.GB_HUB - 0.2 - P.SHAFT_BRG_CH) / 2.0
    t_r = t * (P.CORD_Y - y_l) / (y_r - y_l)
    t_l = t - t_r
    n_v = (f_l + t_l + f_p) / (2.0 * math.cos(math.radians(P.V_HALF)))
    left = mu * 2.0 * n_v * 9.0 + MU_BALL * f_p * 9.0
    right = mu * (f_r + t_r) * 4.0
    hub = MU_BALL * 2.0 * f_p * P.PLUNGER_R
    return (left + right + hub) * 1e-3, (left * 1e-3, right * 1e-3, hub * 1e-3)


def bias_report(its, inert, out=print):
    """Bias torque, friction, the motor need with the bias, how hard the receiver can be shaken before the gear could
    leave its flank, and the driver current that the start rule asks for (START_MARGIN with EFF_LOW)."""
    degs = range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1)
    e = {d: bias(its, d) for d in degs}
    fr = {d: friction(its, d) for d in degs}
    need = max(abs(e[d][0]) + fr[d][0] for d in degs) + 2.0 * inert
    mh, ch = group(its, "head")
    per_g = mh * G0 * (ch[2] - P.ZP) * 1e-3                                 # N m per 1 g of sideways shaking (along x)
    e_min = min(abs(v[0]) for v in e.values())
    e_max = max(abs(v[0]) for v in e.values())
    sign = all(v[0] < 0 for v in e.values())
    rated, hold = MOTORS[MOTOR][:2]
    i_need = START_MARGIN * need / motor(rated, EFF_LOW)[0] * rated     # the torque grows with the current up to the rated one
    vref = i_need / RMS_PER_VREF
    jam = motor(i_need, EFF_HIGH)[1]
    out(f"   bias cord: spring {P.SPRING[0]:.0f} x {P.SPRING[1]} x {P.SPRING[2]:.0f} mm, rate {P.SPRING[3]} N/mm, initial "
        f"tension {P.SPRING[4]} N, cord on r {P.CORD_R:.2f}; spring pull {spring_force(-40):.1f} N at -40, {spring_force(0):.1f} at 0, "
        f"{spring_force(40):.1f} at +40 (stretch {P.spring_stretch(40):.1f} mm)")
    out(f"   gravity + spring: {e[-40][0]:+.3f} N m at -40, {e[0][0]:+.3f} at 0, {e[40][0]:+.3f} at +40 (gravity alone {e[-40][1]:+.3f} / "
        f"{e[0][1]:+.3f} / {e[40][1]:+.3f}); one sign at every nod: {'yes' if sign else 'NO'}, smallest {e_min:.3f} N m = sideways "
        f"shaking of about {e_min / per_g:.1f} g before the gear could leave its flank ({per_g:.3f} N m per g)")
    out(f"   friction with the bias (mu 0.35, plungers {PLUNGER_F:.1f} N): {fr[-40][0]:.3f} N m at -40, {fr[40][0]:.3f} at +40 (left V + cap "
        f"ball {fr[40][1][0]:.3f}, right bearing {fr[40][1][1]:.3f}, hub plungers {fr[40][1][2]:.3f} at +40); the motor has to move "
        f"bias + friction + 2 rad/s2 = {need:.3f} N m")
    out(f"   {START_MARGIN} x that is {START_MARGIN * need:.2f} N m: with a gearbox efficiency of only {EFF_LOW:.0%} it takes {i_need:.3f} A rms = "
        f"Vref {vref:.3f} V for a {hold:.2f} N m / {rated} A motor (with {EFF_HIGH:.0%} a jam then gives {jam:.2f} N m, seller limit {GEAR_MAX})")
    # what moves the answer: spring tolerances, standard plungers, a spring with less initial tension tied with pre-stretch
    var = {}
    for name, kw, fp in (("k -20 %", dict(k=P.SPRING[3] * 0.8), PLUNGER_F), ("k +20 %", dict(k=P.SPRING[3] * 1.2), PLUNGER_F),
                         ("initial tension 3 N, tied 4 mm tighter", dict(fi=3.0, pre=4.0), PLUNGER_F),
                         ("initial tension 8 N", dict(fi=8.0), PLUNGER_F), ("plungers 5.6 N", {}, 5.6),
                         ("plungers 8.8 N", {}, 8.8)):
        ev = [bias(its, d, **kw)[0] for d in degs]
        nd = max(abs(bias(its, d, **kw)[0]) + friction(its, d, f_p=fp, **kw)[0] for d in degs) + 2.0 * inert
        var[name] = (max(ev) < 0, min(abs(x) for x in ev), max(abs(x) for x in ev), nd)
        out(f"   if {name}: one sign {'yes' if max(ev) < 0 else 'NO'}, |E| {min(abs(x) for x in ev):.3f}..{max(abs(x) for x in ev):.3f} N m, "
            f"motor need {nd:.3f} N m")
    return dict(e=e, friction=fr, need=need, e_min=e_min, e_max=e_max, sign=sign, per_g=per_g, i_need=i_need, vref=vref, jam=jam,
                variants=var)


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
    f_l, f_r, t_f = axis_loads(its)
    res["bearing"] = (f_l, f_r, t_f)
    out(f"   nod bearings: left trunnion {f_l:.1f} N, right bearing (gearbox shaft in the tower wall) {f_r:.1f} N; friction about "
        f"{t_f:.3f} N m at mu 0.35 (assumed). The motor has to move gravity + friction + 2 rad/s2: "
        f"{abs(tq[worst]) + t_f + inert * 2.0:.3f} N m at the end stops")
    res["bias"] = b = bias_report(its, inert, out)
    rated, hold, v_start, v_max = MOTORS[MOTOR]
    out(f"   motor {hold:.2f} N m / {rated} A behind the {GEAR_RATIO:.0f}:1 gearbox (seller table at 50:1: rated 0.98, "
        f"instantaneous {GEAR_MAX} N m), by the efficiency of the gearbox (not known):")
    res["motor"] = {}
    for vref, use in ((v_start, "start"), (v_max, "upper limit")):
        i = vref * RMS_PER_VREF
        res["motor"][vref] = {eff: motor(i, eff) for eff in (EFF_LOW, GEAR_EFF, EFF_HIGH)}
        for eff, (mv, st) in res["motor"][vref].items():
            out(f"   Vref {vref:.2f} V ({use}) = {i:.3f} A rms, {eff:.0%}: output about {mv:.2f} N m moving ({mv / b['need']:.2f} x the need), "
                f"up to {st:.2f} N m at a jam{'' if st <= GEAR_MAX else ', MORE THAN THE GEARBOX TAKES'}")
        out(f"   Vref {vref:.2f} V ({use}): a jam passes {GEAR_MAX} N m when the efficiency is over {GEAR_MAX / motor(i, 1.0)[1]:.0%}")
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
    ap = argparse.ArgumentParser(description="Weight, centre of mass, nod torque and tip-over of the receiver")
    ap.add_argument("--motor", choices=MOTORS, default=MOTOR, help="label of the nod motor (default: %(default)s)")
    ap.add_argument("--json", action="store_true", help="print the results as JSON too")
    args = ap.parse_args()
    MOTOR = args.motor
    r = report()
    if args.json:
        print(json.dumps({k: v for k, v in r.items() if k != "torque"}, default=str))
