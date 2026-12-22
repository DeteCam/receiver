"""Section F: weight, motor torque and tipping, from the numbers of weight_torque_tipover.py."""
import printed_parts as P
import weight_torque_tipover as PH
from checks.common import ok


def stability_checks():
    r = PH.report(out=lambda s: print(s if s.startswith("F.") else "      " + s.strip()))
    b = r["bias"]
    need = b["need"]                     # gravity + bias spring, the friction with the bias and the 2 rad/s2 ramp
    rated, hold, v_start, v_max = PH.MOTORS[PH.MOTOR]       # with the start value and the upper limit of Vref
    mv, jam = r["motor"][v_start]
    ok(b["sign"] and b["e_min"] >= 0.25, "bias cord keeps the worm gear on one flank at every nod",
       f"gravity + spring {b['e'][-40][0]:+.3f} N m at -40, {b['e'][0][0]:+.3f} at 0, {b['e'][40][0]:+.3f} at +40 (gravity alone "
       f"{b['e'][-40][1]:+.3f} / {b['e'][0][1]:+.3f} / {b['e'][40][1]:+.3f}, it changes sign near 0); smallest {b['e_min']:.3f} N m (need 0.25): "
       f"the head can be shaken sideways at about {b['e_min'] / b['per_g']:.1f} g before the gear could leave its flank; spring rate "
       f"-20 %: {b['variants']['k -20 %'][1]:.3f} N m, still one sign")
    ok(mv >= 0.99 * 3.0 * need and jam <= PH.GEAR_MAX,
       "nod motor against gravity, the bias spring and the friction (driver at the start Vref)",
       f"at Vref {v_start:.2f} V ({v_start * PH.RMS_PER_VREF:.3f} A rms, a {hold:.2f} N m / {rated} A motor) about {mv:.2f} N m moving "
       f"against at most {b['e_max']:.3f} N m of gravity + spring, the bearing and plunger friction and {2.0 * r['inertia']:.3f} for the "
       f"2 rad/s2 ramp = {need:.3f} N m ({mv / need:.2f} x; rule 3 x, met at {b['i_need']:.3f} A = {b['vref']:.3f} V, so the 0.01 V "
       f"rounding of the setting is under 1 %; with 8.8 N plungers {b['variants']['plungers 8.8 N'][3]:.3f} N m); a jam then gives "
       f"{jam:.2f} N m (seller {PH.GEAR_MAX}); head {r['head_kg'] * 1000:.0f} g, its centre of mass {r['head_com'][2] - P.ZP:+.1f} mm above the "
       f"axis. Whether the worm holds with the power off is a seller statement: bench test (G3)")
    worst = min(min(v[1] for v in r[f"tip_{d}"].values()) for d in (0, 40, -40))
    wv = min(v[2] for v in r["variants"].values())
    ok(worst >= 25.0 and wv >= 25.0, "stands without tipping (table, any nod)",
       f"tips first at {worst:.1f} deg of table slope ({wv:.1f} deg in the least favourable variant; need 25; a 10 deg tilt is the usual "
       f"product test); a push of {min(min(v[2] for v in r[f'tip_{d}'].values()) for d in (0, 40, -40)):.1f} N at the very top starts to tip it")
    jam = r["motor"][v_max][1]
    ok(jam <= PH.GEAR_MAX, "driver current limit keeps a jam below the gearbox rating",
       f"at Vref {v_max} V ({v_max * PH.RMS_PER_VREF:.3f} A rms) a jam gives at most {jam:.2f} N m (seller: {PH.GEAR_MAX} N m "
       f"instantaneous); set the driver to Vref {v_start}..{v_max} V", warn=True)
    w, mom, pull = r["wall"]
    ok(pull <= 60.0, "wall bracket: pull on the upper suction cup", f"about {pull:.0f} N with {w / 2:.1f} N along the wall on each cup "
       f"(total {w / PH.G0:.2f} kg, moment {mom:.2f} N m); the cups' rating is not on the seller page, so the safety line stays", warn=True)
    tot = r["printed_g"] * PH.RHO_MATTE / PH.RHO_PROFILE
    ok(tot <= 950.0, "filament for the receiver without the wall bracket", f"{r['printed_g']:.0f} g at 1.24 g/cm3, about {tot:.0f} g if the "
       f"matte PLA is 1.31 g/cm3 (bracket {r['bracket_g']:.0f} g more): one 1 kg roll is not enough", warn=True)
