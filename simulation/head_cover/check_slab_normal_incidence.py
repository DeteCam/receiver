"""Validation 2 of 계획_2026-12-08_머리_덮개.md: normal-incidence transmission / reflection of a thin PLA slab on the coarse
grid (Meep subpixel averaging) against the exact slab formula.   Usage: python check_slab_normal_incidence.py"""
import math
import numpy as np
import meep as mp

LAM = 299.792458 / 2.437
FCEN = 1.0 / LAM
mp.verbosity(0)


def run(d, eps, tand, res, z0):
    geo = []
    if d:
        geo = [mp.Block(size=mp.Vector3(mp.inf, mp.inf, d), center=mp.Vector3(0, 0, z0),
                        material=mp.Medium(epsilon=eps, D_conductivity=2 * math.pi * FCEN * tand))]
    sim = mp.Simulation(cell_size=mp.Vector3(4, 4, 400), resolution=res, geometry=geo, k_point=mp.Vector3(),
                        boundary_layers=[mp.PML(60, direction=mp.Z)],
                        sources=[mp.Source(mp.GaussianSource(FCEN, fwidth=0.6 * FCEN), component=mp.Ex, center=mp.Vector3(0, 0, -120),
                                           size=mp.Vector3(4, 4, 0))])
    mt = sim.add_dft_fields([mp.Ex], FCEN, 0, 1, center=mp.Vector3(0, 0, 80), size=mp.Vector3())
    mr = sim.add_dft_fields([mp.Ex], FCEN, 0, 1, center=mp.Vector3(0, 0, -60), size=mp.Vector3())
    sim.run(until_after_sources=600)
    return complex(np.ravel(sim.get_dft_array(mt, mp.Ex, 0))[0]), complex(np.ravel(sim.get_dft_array(mr, mp.Ex, 0))[0])


def exact(d, eps, tand):
    k = 2 * math.pi / LAM
    n = np.sqrt(eps * (1 + 1j * tand))
    de = n * k * d
    t = 1.0 / (np.cos(de) - 1j * (n * n + 1) / (2 * n) * np.sin(de))
    r = 1j * (n * n - 1) / (2 * n) * np.sin(de) * t
    return t * np.exp(-1j * k * d), r


for res in (0.5, 1.0):
    t0, r0 = run(0, 1, 0, res, 0)
    for (d, eps, tand) in ((1.2, 2.75, 0.011), (1.6, 3.2, 0.02), (0.8, 2.75, 0.011), (2.0, 2.75, 0.011)):
        for z0 in (0.0, 0.37, 0.9):
            t1, r1 = run(d, eps, tand, res, z0)
            T = t1 / t0
            Rm = abs(r1 - r0) / abs(r0)
            Te, Re = exact(d, eps, tand)
            print(f"res {res} d {d} eps {eps} z0 {z0:4.2f}: T amp {abs(T):.5f} (exact {abs(Te):.5f}) phase {np.degrees(np.angle(T)):+.3f} "
                  f"(exact {np.degrees(np.angle(Te)):+.3f}) deg | |R| {Rm:.5f} (exact {abs(Re):.5f})", flush=True)
