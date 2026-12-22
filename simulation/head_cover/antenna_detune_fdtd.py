"""How much a nearby PLA plate moves the resonance of a strip dipole of the film
antenna's outline (35 x 9 mm).  Meep FDTD, 1 mm grid.   [simulation, order-of-magnitude estimate]
The real film antenna's trace is not known; the strip dipole stands in for it (same outline, same kind of near field).
Frame (mm): strip in the x-z plane (y = 0), length along z (z -17 .. 18, feed gap at z 0.5), width along x (x -4.5 .. 4.5).
  In the head: x = radial (outward, toward the cover wall), y = the side of the film that looks up, z = the film's long axis.
Two models per case:
  fed    current source across the one-cell gap; gap voltage by DFT; Z(f) = V(f) / I(f) with I from the source's own
         spectrum.  Gives the reactance at 2437 MHz and the frequency scaling that maps the impedance curve with a
         plate onto the curve without it.
  short  the same strip without the gap, rung by a small source near one end; Harminv reads the complex frequency of
         its half-wave resonance from the ring-down (independent of how the feed is modelled).
Usage: python antenna_detune_fdtd.py <case> <out.npz>      cases: see CASES
       python antenna_detune_fdtd.py table [folder with <case>.npz, default head_cover/out_e3]
                                                           markdown table of the finished cases (needs no Meep)
Results: simulation/결과_머리_덮개.md"""
import math
import os
import sys
import time
import numpy as np
try:
    import meep as mp
except ImportError:          # the table command only reads finished results
    mp = None

HERE = os.path.dirname(os.path.abspath(__file__))

C_MM_GHZ = 299.792458
PAD_X, PAD, PML = 25.0, 20.0, 20.0
T_CAP = 1500.0                          # Meep time units (mm / c) after the source: 5 ns; one plate needs 100 to 300
CLIP = 2.0                              # tilted plates end this far inside the PML
HALF_W, Z_LO, Z_HI, ZC = 4.5, -17.0, 18.0, 0.5
PLA = dict(eps=2.75, tand=0.011)
PLA_H = dict(eps=3.2, tand=0.02)
S45 = math.sqrt(0.5)
N_BEVEL = (math.cos(math.radians(40)), math.sin(math.radians(40)) * S45, math.sin(math.radians(40)) * S45)
N_ROOF = (0.0, S45, S45)
# name: list of pieces; ("side", d, t, mat) plate facing the long edge at distance d; ("bevel", d, t, mat) the cover's
# top bevel d away from the outer top corner; ("roof", d, t, mat) the roof d away from the top end; ("fin",) the PLA
# blade (15 x 1.8 x 50 mm) the film is taped on
CASES = {
    "none": [],
    "side5.5": [("side", 5.5, 1.2, PLA)],
    "side15": [("side", 15.0, 1.2, PLA)],
    "side5.5h16": [("side", 5.5, 1.6, PLA_H)],
    "side15h16": [("side", 15.0, 1.6, PLA_H)],
    "side6.7": [("side", 6.7, 1.2, PLA)],
    "bevel4.4": [("bevel", 4.4, 0.8, PLA)],
    "roof6.8": [("roof", 6.8, 1.2, PLA)],
    "fin": [("fin",)],
    "fin+side6.7": [("fin",), ("side", 6.7, 1.2, PLA)],
    "fin+bevel4.4": [("fin",), ("bevel", 4.4, 0.8, PLA)],
    "fin+roof6.8": [("fin",), ("roof", 6.8, 1.2, PLA)],
    "fin+cover": [("fin",), ("side", 6.7, 1.2, PLA), ("bevel", 4.4, 0.8, PLA), ("roof", 6.8, 1.2, PLA)],
    "fin+coverh": [("fin",), ("side", 6.7, 1.6, PLA_H), ("bevel", 4.4, 1.07, PLA_H), ("roof", 6.8, 1.6, PLA_H)],
}


def medium(m, fcen):
    return mp.Medium(epsilon=m["eps"], D_conductivity=2 * math.pi * fcen * m["tand"])


def frame(n):
    n = np.array(n, dtype=float)
    n /= np.linalg.norm(n)
    a = np.cross(n, [1.0, 0.0, 0.0] if abs(n[0]) < 0.9 else [0.0, 1.0, 0.0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    return n, a, b


def plate(n, p0, d, t, med):
    """Slab of thickness t whose near face is d away from the point p0 along the unit normal n."""
    n, a, b = frame(n)
    c = np.array(p0, dtype=float) + n * (d + 0.5 * t)
    return mp.Block(size=mp.Vector3(t, 600.0, 600.0), center=mp.Vector3(*c), e1=mp.Vector3(*n), e2=mp.Vector3(*a), e3=mp.Vector3(*b), material=med)


def air_frame():
    """Air over the absorbing layers and CLIP mm inside them: placed after the tilted plates, it ends them inside the
    cell.  A plate that enters the PML at an angle is not what a PML can absorb (the gap field then never decays)."""
    c = cell()
    hx, hy, hz = 0.5 * c.x, 0.5 * c.y, 0.5 * c.z
    t, big, air = PML + CLIP, 1000.0, mp.Medium(epsilon=1.0)
    o = []
    for sgn in (-1.0, 1.0):
        o.append(mp.Block(size=mp.Vector3(t, big, big), center=mp.Vector3(sgn * (hx - 0.5 * t), 0, 0), material=air))
        o.append(mp.Block(size=mp.Vector3(big, t, big), center=mp.Vector3(0, sgn * (hy - 0.5 * t), 0), material=air))
        o.append(mp.Block(size=mp.Vector3(big, big, t), center=mp.Vector3(0, 0, sgn * (hz - 0.5 * t)), material=air))
    return o


def objects(case, fcen, gap=True):
    o, side, fin = [], [], []
    for piece in CASES[case]:
        if piece[0] == "fin":            # under the film (y < 0), 15 mm wide, from 30 mm below the film centre to 20 mm above
            fin.append(mp.Block(size=mp.Vector3(15.0, 1.8, 50.0), center=mp.Vector3(-0.5, -0.9 - 0.05, ZC - 5.0), material=medium(PLA, fcen)))
            continue
        kind, d, t, m = piece
        if kind == "side":               # square to the cell walls: may run on into the PML
            side.append(plate((1, 0, 0), (HALF_W, 0, ZC), d, t, medium(m, fcen)))
        elif kind == "bevel":
            o.append(plate(N_BEVEL, (HALF_W, 0, Z_HI), d, t, medium(m, fcen)))
        elif kind == "roof":
            o.append(plate(N_ROOF, (0, 0, Z_HI), d, t, medium(m, fcen)))
        else:
            raise ValueError(f"unknown piece {kind!r} in CASES[{case!r}] | possible: fin, side, bevel, roof")
    if o:                                # tilted plates: clipped CLIP mm inside the PML (later objects win in Meep)
        o += air_frame()
    o += side + fin
    # the strip: two thin PEC sheets on the y = 0 plane of the Ez / Ex grid points, one free Ez layer (z 0.5) between them
    if gap:
        o.append(mp.Block(size=mp.Vector3(2 * HALF_W - 0.2, 0.8, Z_HI - 0.8 + 0.2), center=mp.Vector3(0, 0, 0.5 * (Z_HI + 0.2 + 0.8)), material=mp.metal))
        o.append(mp.Block(size=mp.Vector3(2 * HALF_W - 0.2, 0.8, 0.2 - (Z_LO - 0.2)), center=mp.Vector3(0, 0, 0.5 * (0.2 + Z_LO - 0.2)), material=mp.metal))
    else:
        o.append(mp.Block(size=mp.Vector3(2 * HALF_W - 0.2, 0.8, Z_HI - Z_LO + 0.4), center=mp.Vector3(0, 0, 0.5 * (Z_HI + Z_LO)), material=mp.metal))
    return o


def cell():
    return mp.Vector3(2 * (HALF_W + 0.5 + PAD_X + PML), 2 * (PAD + PML), 2 * (17.5 + 0.5 + PAD + PML))


def run_fed(case, fcen, df, f_lo=1.6, f_hi=5.2, nf=361):
    src_t = mp.GaussianSource(fcen, fwidth=df)
    wid = 2 * HALF_W - 1.0                   # Ez grid points x -4 .. 4: the end points carry half weight
    src = [mp.Source(src_t, component=mp.Ez, center=mp.Vector3(0, 0, ZC), size=mp.Vector3(wid, 0, 0))]
    sim = mp.Simulation(cell_size=cell(), resolution=1.0, geometry=objects(case, fcen), sources=src,
                        boundary_layers=[mp.PML(PML)], eps_averaging=True, Courant=0.5)
    fr = np.linspace(f_lo, f_hi, nf) / C_MM_GHZ
    dft = sim.add_dft_fields([mp.Ez], fr, center=mp.Vector3(0, 0, ZC), size=mp.Vector3(wid, 0, 0), yee_grid=True)
    # stop when the gap field has decayed by 1e-6, or T_CAP after the source at the latest (several plates that cross
    # each other ring for long); t_meep in the output tells which one ended the run
    sim.run(until_after_sources=[mp.stop_when_fields_decayed(100, mp.Ez, mp.Vector3(0, 0, ZC), 1e-6), T_CAP])
    ez = np.array([np.atleast_1d(sim.get_dft_array(dft, mp.Ez, i)) for i in range(nf)])       # (nf, points along x)
    v = -ez.mean(axis=1) * 1.0                                                                   # gap 1 mm
    # current through the gap: Meep's Gaussian source is the time derivative of a Gaussian dipole moment whose
    # transform fourier_transform() gives without the factor f / fcen; real fields carry half of the complex source
    i_src = 0.5 * wid * np.array([src_t.fourier_transform(f) for f in fr]) * (fr / fcen)
    z = np.conj(v / i_src) * 376.730313      # engineering convention exp(+j w t), ohm
    return fr * C_MM_GHZ, z, ez.shape[1], sim.meep_time()


def run_short(case, fcen, df):
    src = [mp.Source(mp.GaussianSource(fcen, fwidth=df, cutoff=3), component=mp.Ez, center=mp.Vector3(0, 2.0, Z_LO - 1.5))]
    sim = mp.Simulation(cell_size=cell(), resolution=1.0, geometry=objects(case, fcen, gap=False), sources=src,
                        boundary_layers=[mp.PML(PML)], eps_averaging=True, Courant=0.5)
    h = mp.Harminv(mp.Hx, mp.Vector3(0, 0.5, ZC), fcen, df)             # Hx just over the middle of the strip = its current
    h.Q_thresh, h.err_thresh = 0.5, 1.0                                 # the resonance is broad (Q about 4): keep low-Q poles
    sim.run(mp.after_sources(h), until_after_sources=700)
    return [(m.freq * C_MM_GHZ, m.Q, abs(m.amp), abs(m.err)) for m in h.modes]


def run(case, out):
    fcen, df = 3.4 / C_MM_GHZ, 4.4 / C_MM_GHZ
    t0 = time.time()
    f, z, npt, tm = run_fed(case, fcen, df)
    modes = run_short(case, fcen, df)
    np.savez(out, f_ghz=f, z=z, case=case, n_pts=npt, t_meep=tm, modes=np.array(modes, dtype=float).reshape(-1, 4), t_run=time.time() - t0)
    j24 = int(np.argmin(np.abs(f - 2.437)))
    j38 = int(np.argmin(np.abs(f - 3.8)))
    best = max((m for m in modes if 2.5 < m[0] < 5.0), key=lambda m: m[2], default=None)
    print(f"DONE {case}: Z(2.437) = {z[j24].real:.1f} {z[j24].imag:+.1f}j, Z(3.8) = {z[j38].real:.1f} {z[j38].imag:+.1f}j ohm; "
          f"half-wave pole {'%.4f GHz Q %.2f err %.1e' % (best[0], best[1], best[3]) if best else 'not found'} ({len(modes)} poles); "
          f"gap points {npt}, {time.time() - t0:.0f} s", flush=True)


# ---- table -----------------------------------------------------------------------------------------------------
KO = {"none": "띠만", "fin": "띠 + 날개(지금 머리에 이미 있는 것)",
      "side5.5": "옆 판 5.5 mm, 1.2 mm", "side15": "옆 판 15 mm, 1.2 mm", "side5.5h16": "옆 판 5.5 mm, 1.6 mm · εr 3.2",
      "side15h16": "옆 판 15 mm, 1.6 mm · εr 3.2", "side6.7": "옆벽 6.7 mm, 1.2 mm", "bevel4.4": "깎은 면 4.4 mm, 0.8 mm",
      "roof6.8": "지붕 6.8 mm, 1.2 mm", "fin+side6.7": "날개 + 옆벽 6.7 mm", "fin+bevel4.4": "날개 + 깎은 면 4.4 mm",
      "fin+roof6.8": "날개 + 지붕 6.8 mm", "fin+cover": "날개 + 옆벽 · 깎은 면 · 지붕 (설계안)",
      "fin+coverh": "날개 + 옆벽 · 깎은 면 · 지붕 (불리한 쪽: 1.6 mm · εr 3.2)"}
ORDER = ["fin", "side5.5", "side15", "side5.5h16", "side15h16", "side6.7", "bevel4.4", "roof6.8", "fin+side6.7", "fin+bevel4.4",
         "fin+roof6.8", "fin+cover", "fin+coverh"]


def load(folder, c):
    p = os.path.join(folder, c + ".npz")
    if not os.path.exists(p):
        return None
    d = np.load(p)
    m = d["modes"]
    m = m[(m[:, 0] > 2.5) & (m[:, 0] < 5.0)]
    pole = m[np.argmax(m[:, 2])] if len(m) else None
    return dict(f=d["f_ghz"], z=d["z"], pole=pole)


def scaling(a, b, lo=2.0, hi=4.5):
    """delta that minimises sum |Z_a(f) - Z_b(f (1 + delta))|^2: the curve of a is the curve of b moved down by delta."""
    f = a["f"]
    m = (f >= lo) & (f <= hi)
    best = None
    for dl in np.linspace(-0.03, 0.08, 2201):
        zb = np.interp(f[m] * (1 + dl), b["f"], b["z"].real) + 1j * np.interp(f[m] * (1 + dl), b["f"], b["z"].imag)
        e = float(np.sum(np.abs(a["z"][m] - zb) ** 2))
        if best is None or e < best[0]:
            best = (e, dl)
    return best[1]


def table(folder):
    """Every case against its reference ("none", or "fin" for the cases that include the fin): shift of the half-wave
    resonance of the strip without a gap, the frequency scaling that maps the fed strip's impedance curve onto the
    reference curve (least squares, 2.0-4.5 GHz), and the change of the feed reactance at 2437 MHz."""
    base = {"none": load(folder, "none"), "fin": load(folder, "fin")}
    if base["none"] is None:
        raise SystemExit(f"no none.npz in {folder}")
    j = int(np.argmin(np.abs(base["none"]["f"] - 2.437)))
    for k, b in base.items():
        if b is not None:
            print(f"{KO[k]}: 틈 없는 띠의 반파장 공진 {b['pole'][0]:.4f} GHz (Q {b['pole'][1]:.2f}, Harminv 오차 {b['pole'][3]:.1e}), "
                  f"급전한 띠의 Z(2437 MHz) = {b['z'][j].real:.1f} {b['z'][j].imag:+.1f}j Ω")
    print()
    lost = [c for c in ["fin", *ORDER] if load(folder, c) is None]
    if lost:
        print(f"결과 파일이 없어 뺀 경우: {', '.join(dict.fromkeys(lost))}\n")
    print("| 경우 | 비교 기준 | 공진 이동 % (틈 없는 띠) | 임피던스 곡선 이동 % (급전한 띠) | 2437 MHz 리액턴스 변화 Ω | 2437 MHz로 옮긴 이동 MHz (두 값) |")
    print("|---|---|---|---|---|---|")
    for c in ORDER:
        a = load(folder, c)
        ref = "fin" if c.startswith("fin+") else "none"
        b = base[ref]
        if a is None or b is None:
            continue
        s1 = 100 * (a["pole"][0] / b["pole"][0] - 1) if a["pole"] is not None else float("nan")
        s2 = -100 * scaling(a, b)
        dx = a["z"][j].imag - b["z"][j].imag
        print(f"| {KO[c]} | {KO[ref].split('(')[0].strip()} | {s1:+.2f} | {s2:+.2f} | {dx:+.2f} | {s1 * 24.37:+.1f} / {s2 * 24.37:+.1f} |")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "table":
        table(sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "out_e3"))
    elif len(sys.argv) == 3 and sys.argv[1] in CASES:
        if mp is None:
            raise SystemExit("Meep is not installed (pip install pymeep==1.36.0)")
        mp.verbosity(0)
        run(sys.argv[1], sys.argv[2])
    else:
        raise SystemExit(__doc__)
