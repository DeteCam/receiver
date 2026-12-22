"""Check of the wall model: normal and oblique incidence on a thin PLA slab, both polarisations, three ways of putting the slab on the grid:
  one block    a single Meep Block (Meep's own subpixel averaging)
  two objects  a PLA body with an air body inside it, the cases of cover_far_field_fdtd.py without "e" at the end
  eff. medium  the effective-medium wall of thin_wall_medium.py (the cases with "e" at the end: every number in the results)
2-D Meep run with Bloch periodic sides against the exact slab formula.   Usage: python check_slab_oblique_incidence.py [res]"""
import cmath
import math
import os
import sys
import numpy as np
import meep as mp
from thin_wall_medium import Wall

LAM = 299.792458 / (float(os.environ.get("F_MHZ", "2437")) * 1e-3)      # F_MHZ=5500 for the added 5 GHz check
MODELS = os.environ.get("SLAB_MODELS", "block,two,eff").split(",")
if not set(MODELS) <= {"block", "two", "eff"}:
    raise SystemExit(f"unknown name in SLAB_MODELS {MODELS} | possible: block, two, eff")
FCEN = 1.0 / LAM
mp.verbosity(0)


def run(d, eps, tand, res, y0, th, pol, two):
    kx = FCEN * math.sin(math.radians(th))
    med = mp.Medium(epsilon=eps, D_conductivity=2 * math.pi * FCEN * tand) if d else None
    geo = []
    if d and two == "block":
        geo = [mp.Block(size=mp.Vector3(mp.inf, d, mp.inf), center=mp.Vector3(0, y0), material=med)]
    elif d and two == "two":   # PLA from the lower face up to 30 mm, then air from the upper face on: what is left is the slab
        geo = [mp.Block(size=mp.Vector3(mp.inf, 30.0, mp.inf), center=mp.Vector3(0, y0 - 0.5 * d + 15.0), material=med),
               mp.Block(size=mp.Vector3(mp.inf, 40.0, mp.inf), center=mp.Vector3(0, y0 + 0.5 * d + 20.0), material=mp.Medium(epsilon=1.0))]
    elif d:                    # effective-medium wall (thin_wall_medium.py)
        w = Wall([[(-1e3, y0 - 0.5 * d), (1e3, y0 - 0.5 * d), (1e3, y0 + 0.5 * d), (-1e3, y0 + 0.5 * d)]], [], eps, tand, FCEN, 1.0 / res)
        geo = [mp.Block(size=mp.Vector3(mp.inf, 12.0, mp.inf), center=mp.Vector3(0, y0), material=w.planar())]
    comp = mp.Hz if pol == "TM" else mp.Ez
    src = [mp.Source(mp.GaussianSource(FCEN, fwidth=0.3 * FCEN), component=comp, center=mp.Vector3(0, -160), size=mp.Vector3(4, 0),
                     amp_func=lambda p: cmath.exp(2j * math.pi * kx * p.x))]
    sim = mp.Simulation(cell_size=mp.Vector3(4, 800, 0), resolution=res, geometry=geo, k_point=mp.Vector3(kx, 0, 0),
                        boundary_layers=[mp.PML(200, direction=mp.Y)], sources=src, eps_averaging=True, force_complex_fields=True,
                        extra_materials=[med] if med is not None else [])   # tells Meep that the material function has loss
    mt = sim.add_dft_fields([comp], FCEN, 0, 1, center=mp.Vector3(0, 80), size=mp.Vector3())
    mr = sim.add_dft_fields([comp], FCEN, 0, 1, center=mp.Vector3(0, -60), size=mp.Vector3())
    sim.run(until_after_sources=2500)
    return complex(np.ravel(sim.get_dft_array(mt, comp, 0))[0]), complex(np.ravel(sim.get_dft_array(mr, comp, 0))[0])


def exact(d, eps, tand, th, pol):
    k = 2 * math.pi / LAM
    e1 = eps * (1 + 1j * tand)
    s = math.sin(math.radians(th))
    k0, k1 = k * math.cos(math.radians(th)), k * np.sqrt(e1 - s * s)
    p = (k1 / e1) / k0 if pol == "TM" else k1 / k0
    de = k1 * d
    t = 1.0 / (np.cos(de) - 1j * (p * p + 1) / (2 * p) * np.sin(de))
    r = 1j * (p * p - 1) / (2 * p) * np.sin(de) * t
    return t * np.exp(-1j * k0 * d), r


if __name__ == "__main__":
    if "--help" in sys.argv:
        raise SystemExit(__doc__)
    res = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    for th in (0.0, 45.0, 60.0):
        for pol in ("TE", "TM"):
            t0, r0 = run(0, 1, 0, res, 0, th, pol, "block")
            for (d, eps, tand) in ((1.2, 2.75, 0.011), (0.8, 2.75, 0.011), (1.6, 3.2, 0.02)):
                Te, Re = exact(d, eps, tand, th, pol)
                for two in MODELS:
                    out = []
                    for y0 in (0.0, 0.37, 0.9, 1.4):
                        t1, r1 = run(d, eps, tand, res, y0, th, pol, two)
                        out.append((np.degrees(np.angle(t1 / t0)), abs(r1 - r0) / abs(r0), abs(t1 / t0)))
                    o = np.array(out)
                    name = {"block": "one block  ", "two": "two objects", "eff": "eff. medium"}[two]
                    print(f"res {res} th {th:4.1f} {pol} d {d} eps {eps} {name}: T phase "
                          f"{o[:, 0].min():+.3f}..{o[:, 0].max():+.3f} (exact {np.degrees(np.angle(Te)):+.3f}) deg, |R| {o[:, 1].min():.5f}..{o[:, 1].max():.5f} "
                          f"(exact {abs(Re):.5f}), |T| {o[:, 2].min():.5f}..{o[:, 2].max():.5f} (exact {abs(Te):.5f})", flush=True)
