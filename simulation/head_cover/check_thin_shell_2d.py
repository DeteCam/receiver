"""Validation 2c of 계획_2026-12-08_머리_덮개.md: a thin PLA shell around an off-centre source in 2-D, the coarse grid of
the cover runs (2 mm) against a fine grid (0.5 mm, wall 1.6 to 3 cells thick).   [simulation]
Shells: "ring" = circular wall of inside radius 72.5 mm (the cover wall in plan); "square" = flat walls turned by
25 deg against the grid (stands for the tilted bevel).  Source 60 mm from the centre (the film's place): out of plane
(Ez), in plane along the wall (Ey) and in plane toward the wall (Ex).
Models on the coarse grid:  two = PLA body with an air body inside (the first construction of cover_far_field_fdtd.py);
                            eff = effective-medium wall of thin_wall_medium.py.
Measures (144 directions, each grid against its own run without the shell): size of the scattered field over all
directions; phase and level change in the strong directions; error of the coarse grid's scattered field against the
fine grid's.  The first version of this script used the point-by-point ratio in every direction, which blows up in
the nulls of the in-plane sources (the log of that run is not in the repository).
Usage: python check_thin_shell_2d.py [fine_res]      runs what is missing in out/shell_check.npz, then prints the table
       python check_thin_shell_2d.py ana [fine_res]  prints the table from the stored far fields"""
import math
import sys
import numpy as np
import meep as mp
from thin_wall_medium import Wall

LAM = 299.792458 / 2.437
FCEN = 1.0 / LAM
R_IN, HX, PAD, PML = 72.5, 92.0, 8.0, 40.0
NPHI = 144
mp.verbosity(0)


def rot(pts, a):
    c, s = math.cos(a), math.sin(a)
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


def geometry(shape, model, d, eps, tand, res):
    med = mp.Medium(epsilon=eps, D_conductivity=2 * math.pi * FCEN * tand)
    air = mp.Medium(epsilon=1.0)
    a = math.radians(25.0)
    if shape == "ring":
        if model == "two":
            return [mp.Cylinder(radius=R_IN + d, height=mp.inf, material=med), mp.Cylinder(radius=R_IN, height=mp.inf, material=air)], med
        w = Wall([[(R_IN, -1e3), (R_IN + d, -1e3), (R_IN + d, 1e3), (R_IN, 1e3)]], [], eps, tand, FCEN, 1.0 / res)
        return [mp.Cylinder(radius=R_IN + d + 6.0, height=mp.inf, material=w.revolved())], med
    e1, e2 = mp.Vector3(math.cos(a), math.sin(a)), mp.Vector3(-math.sin(a), math.cos(a))
    if model == "two":
        return [mp.Block(size=mp.Vector3(2 * (R_IN + d), 2 * (R_IN + d), mp.inf), e1=e1, e2=e2, material=med),
                mp.Block(size=mp.Vector3(2 * R_IN, 2 * R_IN, mp.inf), e1=e1, e2=e2, material=air)], med
    sq = lambda h: rot([(-h, -h), (h, -h), (h, h), (-h, h)], a)          # noqa: E731
    w = Wall([sq(R_IN + d)], [sq(R_IN)], eps, tand, FCEN, 1.0 / res)
    return [mp.Block(size=mp.Vector3(2 * (R_IN + d) + 12.0, 2 * (R_IN + d) + 12.0, mp.inf), e1=e1, e2=e2, material=w.planar())], med


def run(shape, model, d, eps, tand, res, comp, hx=HX):
    geo, med = (geometry(shape, model, d, eps, tand, res) if d else ([], None))
    s = 2 * (hx + PAD + PML)
    src = [mp.Source(mp.GaussianSource(FCEN, fwidth=1.0 * FCEN), component=comp, center=mp.Vector3(60.0, 0.0))]
    sim = mp.Simulation(cell_size=mp.Vector3(s, s, 0), resolution=res, geometry=geo, sources=src, boundary_layers=[mp.PML(PML)],
                        eps_averaging=True, Courant=0.5, extra_materials=[med] if med is not None else [])
    n2f = sim.add_near2far(FCEN, 0, 1,
                           mp.Near2FarRegion(center=mp.Vector3(hx, 0), size=mp.Vector3(0, 2 * hx), weight=+1),
                           mp.Near2FarRegion(center=mp.Vector3(-hx, 0), size=mp.Vector3(0, 2 * hx), weight=-1),
                           mp.Near2FarRegion(center=mp.Vector3(0, hx), size=mp.Vector3(2 * hx, 0), weight=+1),
                           mp.Near2FarRegion(center=mp.Vector3(0, -hx), size=mp.Vector3(2 * hx, 0), weight=-1))
    sim.run(until_after_sources=mp.stop_when_fields_decayed(100, comp, mp.Vector3(60.0, 0.0), 1e-8))
    k = 2 if comp == mp.Ez else 5                      # Ez for the out-of-plane source, Hz for the in-plane ones
    out = []
    for i in range(NPHI):
        ph = 2 * math.pi * i / NPHI
        ff = sim.get_farfield(n2f, mp.Vector3(1e5 * math.cos(ph), 1e5 * math.sin(ph)))
        out.append(ff[k])
    return np.array(out)


def measures(f_with, f_free, strong=0.3):
    """Far fields with and without the shell on one grid.  The in-plane sources have nulls in their far field (Hz), where
    the point-by-point ratio means nothing, so: (1) size of the scattered field over all directions,
    RMS |F_with - F_free| / RMS |F_free|, in dB; (2) phase and level change of the ratio only in the strong directions
    (|F_free| at least `strong` of its largest value)."""
    sc = f_with - f_free
    size = 20 * np.log10(np.sqrt(np.mean(np.abs(sc) ** 2) / np.mean(np.abs(f_free) ** 2)))
    m = np.abs(f_free) >= strong * np.abs(f_free).max()
    t = f_with[m] / f_free[m]
    ph = np.degrees(np.angle(t))
    lv = 20 * np.log10(np.abs(t))
    return size, ph.mean(), ph.std(), lv.std(), int(m.sum())


def off_fine(fw_c, ff_c, fw_f, ff_f):
    """Error of the coarse grid's scattered field against the fine grid's, percent of the fine grid's scattered field,
    all directions.  The two grids' free fields differ by one complex factor (source strength on the grid), removed first."""
    c = np.vdot(ff_f, ff_c) / np.vdot(ff_f, ff_f)
    s_c, s_f = (fw_c - ff_c) / c, fw_f - ff_f
    free_mismatch = np.sqrt(np.mean(np.abs(ff_c / c - ff_f) ** 2) / np.mean(np.abs(ff_f) ** 2))
    return 100 * np.sqrt(np.mean(np.abs(s_c - s_f) ** 2) / np.mean(np.abs(s_f) ** 2)), 100 * free_mismatch


def line(tag, fw, ff, ref=None):
    size, pm, psd, lsd, n = measures(fw, ff)
    s = f"{tag}: scattered {size:6.1f} dB, strong directions ({n}) phase mean {pm:+.2f} sd {psd:.2f} deg, level sd {lsd:.3f} dB"
    if ref is not None:
        e, fm = off_fine(fw, ff, *ref)
        s += f", off the fine grid by {e:.1f} % (free fields differ by {fm:.2f} %)"
    return s


SHAPES = ("ring", "square")
COMPS = (("Ez", "Ez (out of plane)"), ("Ey", "Ey (in plane, along the wall)"), ("Ex", "Ex (in plane, toward the wall)"))
WALLS = ((1.2, 2.75, 0.011), (0.8, 2.75, 0.011), (1.6, 3.2, 0.02))
STORE = "out/shell_check.npz"


def report(d, fine):
    for shape in SHAPES:
        for cn, cname in COMPS:
            if f"{shape}|{cn}|free|fine" not in d or f"{shape}|{cn}|free|coarse" not in d:
                continue
            ff_f, ff_c = d[f"{shape}|{cn}|free|fine"], d[f"{shape}|{cn}|free|coarse"]
            for (w, eps, tand) in WALLS:
                k = f"{shape}|{cn}|{w}|{eps}"
                if k + "|fine" not in d:
                    continue
                fw_f = d[k + "|fine"]
                print(line(f"{shape} {cname} d {w} eps {eps} | fine grid {1 / fine:.2f} mm ", fw_f, ff_f), flush=True)
                for model in ("two", "eff"):
                    if k + "|" + model in d:
                        print(line(f"{shape} {cname} d {w} eps {eps} | 2 mm grid, {model}   ", d[k + "|" + model], ff_c, (fw_f, ff_f)), flush=True)


if __name__ == "__main__":
    import os
    args = sys.argv[1:]
    only_report = bool(args) and args[0] == "ana"
    fine = float(args[1 if only_report else 0]) if len(args) > (1 if only_report else 0) else 2.0
    d = dict(np.load(STORE)) if os.path.exists(STORE) else {}
    if only_report:
        report(d, fine)
        sys.exit(0)
    comp_of = {"Ez": mp.Ez, "Ey": mp.Ey, "Ex": mp.Ex}

    def need(key, fn):
        if key not in d:
            d[key] = fn()
            np.savez(STORE, **d)

    for shape in SHAPES:
        for cn, cname in COMPS:
            comp = comp_of[cn]
            need(f"{shape}|{cn}|free|fine", lambda: run(shape, None, 0, 1, 0, fine, comp))
            need(f"{shape}|{cn}|free|coarse", lambda: run(shape, None, 0, 1, 0, 0.5, comp))
            for (w, eps, tand) in WALLS:
                k = f"{shape}|{cn}|{w}|{eps}"
                need(k + "|fine", lambda: run(shape, "two", w, eps, tand, fine, comp))
                for model in ("two", "eff"):
                    need(k + "|" + model, lambda: run(shape, model, w, eps, tand, 0.5, comp))
            print(f"-- {shape} {cn} done", flush=True)
    report(d, fine)
