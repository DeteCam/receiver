"""Step 0 of the simulation: NEC2 antenna table of the head in use, XT40W40r (layout "xrk2j"; names: head_config.py).   [simulation]
16 half-wave dipoles (stand-ins for the Molex 146153 film antennas) on a 120 mm circle, alternately 40 mm above (even k)
and below (odd k) the centre plane and slanted +45 / -45 deg in the tangential plane; reference dipole at the centre.
  cables : one herringbone per tier (ribs slanted 45 deg towards the back, a spine 11.25 mm beside the axis), a trunk
           at the back rim that joins both tiers and the reference cable and drops to the box top (kind "back2")
  metal  : only the metal of the parts inside the printed (plastic) box: switch board 101 x 68 mm at the box top
           (88.9 mm under the centre plane), computer board 22.5 mm lower, motor block under it.  The plastic frame and box are
           left out.
Same NEC model as ring_antenna_nec2.simulate_ring(kind="custom"); all lengths in mm, z = 0 at the centre plane.
The layouts this one was compared with are in commit f446f4a.  hardware/cad/check_part_geometry.py section A checks the CAD against this layout.
Run: PYTHONHASHSEED=0 python3 localization_3d/head_antenna_nec2.py [out npy, default localization_3d/nec_cab8_2g4.npy] [keys or "all"] [2g4|5g]
     (with no argument: the three nod poses d120_16xrk2j, d120_16xrk2j_ty+40, d120_16xrk2j_ty-40 at 2.4 GHz)
     A table that is already in the output file is kept and named on the screen.
     Then localization_3d/add_front_end_gain.py (front-end gain and the key names run_room_localization.py reads)"""
import os
import sys
import numpy as np
from PyNEC import nec_context

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ring_antenna_nec2 as R  # noqa: E402

LAY = None            # layout dict of the head being built
SEG = 6.0             # cable segment length [mm]
HL = None             # element half length [mm]
_orig_box = R._box_wires


THIN_FIX = False      # True: segments of thick wires are at least 2.5 radii long (NEC thin-wire rule; 5 GHz runs)


def _n(p, q, rad=0.0):
    seg = max(SEG, 2.5 * rad) if THIN_FIX else SEG
    return max(1, int(round(float(np.linalg.norm(np.subtract(q, p))) / seg)))


def _w(p, q, rad):
    return (_n(p, q, rad), tuple(map(float, p)), tuple(map(float, q)), rad)


def _rect_box(z_top, x0, x1, hy, height, mesh):
    """Wire-grid box with a rectangular footprint x0..x1 by -hy..hy (all nodes on the common mesh)."""
    nx = int(round((x1 - x0) / mesh))
    ny = int(round(2 * hy / mesh))
    xs = np.linspace(x0, x1, nx + 1)
    ys = np.linspace(-hy, hy, ny + 1)
    rad = mesh / (2.0 * np.pi)
    z1, z2 = z_top, z_top - height
    w = []
    for z in (z1, z2):
        for y in ys:
            for i in range(nx):
                w.append((1, (xs[i], y, z), (xs[i + 1], y, z), rad))
        for x in xs:
            for j in range(ny):
                w.append((1, (x, ys[j], z), (x, ys[j + 1], z), rad))
    nz = max(1, int(round(height / mesh)))
    zs = np.linspace(z2, z1, nz + 1)
    rim = [(x, -hy) for x in xs] + [(x, hy) for x in xs] + [(x0, y) for y in ys[1:-1]] + [(x1, y) for y in ys[1:-1]]
    for (x, y) in rim:
        for k in range(nz):
            w.append((1, (x, y, zs[k]), (x, y, zs[k + 1]), rad))
    for z in zs[1:-1]:
        for i in range(nx):
            w.append((1, (xs[i], -hy, z), (xs[i + 1], -hy, z), rad))
            w.append((1, (xs[i], hy, z), (xs[i + 1], hy, z), rad))
        for j in range(ny):
            w.append((1, (x0, ys[j], z), (x0, ys[j + 1], z), rad))
            w.append((1, (x1, ys[j], z), (x1, ys[j + 1], z), rad))
    return w


def _rect_plate(z, x0, x1, hy, mesh):
    """One-layer wire grid (a board's ground plane) x0..x1 by -hy..hy at height z."""
    nx = int(round((x1 - x0) / mesh)); ny = int(round(2 * hy / mesh))
    xs = np.linspace(x0, x1, nx + 1); ys = np.linspace(-hy, hy, ny + 1)
    rad = mesh / (2.0 * np.pi)
    w = []
    for y in ys:
        for i in range(nx):
            w.append((1, (xs[i], y, z), (xs[i + 1], y, z), rad))
    for x in xs:
        for j in range(ny):
            w.append((1, (x, ys[j], z), (x, ys[j + 1], z), rad))
    return w


def _parts(z_top, mesh):
    """The metal inside a 3-D printed (plastic) box, the plastic left out.
    Switch board 101 x 68 mm at z_top (the cables land on it), computer board 90 x 68 mm 22.5 mm lower on four
    stand-offs, motor 45 x 45 x 45 mm under the computer board, joined by one wire."""
    z2 = z_top - 22.5
    w = _rect_plate(z_top, -56.25, 45.0, 33.75, mesh) + _rect_plate(z2, -45.0, 45.0, 33.75, mesh)
    for x in (-45.0, 45.0):
        for y in (-33.75, 33.75):
            w.append(_w((x, y, z_top), (x, y, z2), 1.5))
    zm = z2 - 11.25
    w += _rect_box(zm, 0.0, 45.0, 22.5, 45.0, mesh)
    w.append(_w((22.5, 0.0, z2), (22.5, 0.0, zm), 1.5))
    return w


def _with_layout(z_top_mm, half_w=45.0, height=35.0, mesh_mm=11.25, sides=True, rad_mm=None):
    """Replaces ring_antenna_nec2._box_wires: the metal of the parts instead of a metal box, plus the cables."""
    if LAY is None:
        return _orig_box(z_top_mm, half_w=half_w, height=height, mesh_mm=mesh_mm, sides=sides, rad_mm=rad_mm)
    w = _parts(z_top_mm, mesh_mm)
    # zig-zag ring (elements alternately at +dz / -dz): one herringbone per tier,
    # so every cable stays in the plane of its own tier; the trunk at the back rim joins both tiers and the
    # reference cable (film at the centre, z = 0) and drops to the box top
    ys = -11.25
    dz = float(LAY["dz"])
    zk = [dz if k % 2 == 0 else -dz for k in range(16)]
    S = [(54.0 * np.cos(2.0 * np.pi * k / 16), 54.0 * np.sin(2.0 * np.pi * k / 16), zk[k]) for k in range(16)]
    sl = float(LAY.get("chevron", 1.0))
    node = {k: float(np.clip(5.625 * round((S[k][0] - sl * abs(S[k][1] - ys)) / 5.625), -45.0, 45.0)) for k in range(16)}
    for z in (dz, -dz):
        ks = [k for k in range(16) if zk[k] == z]
        xs = sorted({node[k] for k in ks} | {-45.0}, reverse=True)
        for k in ks:
            w.append(_w(S[k], (node[k], ys, z), 0.565))
        for a, b2 in zip(xs[:-1], xs[1:]):
            w.append(_w((a, ys, z), (b2, ys, z), 1.5))
    w.append(_w((0.0, -6.0, 0.0), (0.0, ys, 0.0), 0.565))
    w.append(_w((0.0, ys, 0.0), (-45.0, ys, 0.0), 0.565))
    tr = float(LAY.get("trunk_rad", 2.0))
    w.append(_w((-45.0, ys, dz), (-45.0, ys, 0.0), tr))
    w.append(_w((-45.0, ys, 0.0), (-45.0, ys, -dz), tr))
    w.append(_w((-45.0, ys, -dz), (-45.0, ys, z_top_mm), tr))
    return w


def _solve(wires, ports, drive_idx, f_mhz, term_r, ref_load=50.0, ref_idx=0):
    """ring_antenna_nec2._solve with the extended thin-wire kernel (thick cable bundles)."""
    ctx = nec_context()
    geo = ctx.get_geometry()
    for tag, nseg, p0, p1, rad in wires:
        geo.wire(int(tag), int(nseg), p0[0] * R.MM, p0[1] * R.MM, p0[2] * R.MM, p1[0] * R.MM, p1[1] * R.MM,
                 p1[2] * R.MM, rad * R.MM, 1.0, 1.0)
    ctx.geometry_complete(0)
    ctx.set_extended_thin_wire_kernel(True)
    for i, (tag, seg) in enumerate(ports):
        if i == drive_idx:
            continue
        r = ref_load if i == ref_idx else term_r
        ctx.ld_card(0, int(tag), int(seg), int(seg), float(r), 0.0, 0.0)
    ctx.ld_card(5, 0, 0, 0, 5.8e7, 0.0, 0.0)
    ctx.fr_card(0, 1, float(f_mhz), 0.0)
    dtag, dseg = ports[drive_idx]
    ctx.ex_card(0, int(dtag), int(dseg), 0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    ctx.rp_card(0, 37, 72, 1, 0, 0, 0, 0.0, 0.0, 5.0, 5.0, 0.0, 0.0)
    rp = ctx.get_radiation_pattern(0)
    eth = np.asarray(rp.get_e_theta()).reshape(72, 37)
    eph = np.asarray(rp.get_e_phi()).reshape(72, 37)
    zin = complex(ctx.get_input_parameters(0).get_impedance()[0])
    return zin, eth.astype(np.complex128), eph.astype(np.complex128)


R._box_wires = _with_layout
R._solve = _solve

BASE = R.RING_SPECS["d120_16"]
LAYOUTS = {
    # XT40W40r: zig-zag +-40 mm, elements slanted +-45 deg in the tangential plane, two-tier herringbone
    # cables, box top 88.9 mm under the centre plane (the longest cable fits the ordered 300 mm film antennas), plastic
    # box with only the metal of the parts
    "xrk2j": dict(kind="back2", z_top=-48.9, ref_dz=0.0, thin_fix=True, chevron=1.0, dz=40.0, parts=True,
                  cfg=dict(n_elem=16, diam_mm=120.0, kind="custom", elem_xyz_mm=[[60.0 * float(np.cos(2.0 * np.pi * k / 16)), 60.0 * float(np.sin(2.0 * np.pi * k / 16)), 40.0 if k % 2 == 0 else -40.0] for k in range(16)],
                           elem_slant_deg=[45.0 if k % 2 == 0 else -45.0 for k in range(16)])),
}
SPECS = {}
for _name in LAYOUTS:
    for _t in (0, 40, -40):                      # the three nod poses of the built head
        SPECS[f"d120_16{_name}" + ("" if _t == 0 else f"_ty{_t:+d}")] = (_name, float(_t))
BANDS = {"2g4": 2437.0, "5g": 5220.0}


def build(keys, out_path, band="2g4"):
    global LAY, SEG, HL, THIN_FIX
    lost = [k for k in keys if k not in SPECS] + ([band] if band not in BANDS else [])
    if lost:
        raise SystemExit(f"unknown key or band: {', '.join(lost)} | keys: {', '.join(SPECS)} | bands: {', '.join(BANDS)}")
    f_mhz = BANDS[band]
    out = np.load(out_path, allow_pickle=True).item() if os.path.exists(out_path) else {}
    for key in keys:
        if (key, band) in out:
            print("kept (already in the file)", key, band, flush=True)
            continue
        name, t = SPECS[key]
        lay = LAYOUTS[name]
        HL = 0.235 * (R.C0 / (f_mhz * 1e6) * 1e3)
        SEG = 6.0 if f_mhz < 4000 else 3.0
        cfg = dict(BASE, box_gap_mm=abs(lay["z_top"]) - HL, ref_dz_mm=lay["ref_dz"])
        cfg.update(lay.get("cfg", {}))
        if t:
            cfg = dict(cfg, tilt_deg=t, tilt_axis="y")
        LAY = lay
        THIN_FIX = bool(lay.get("thin_fix"))
        res = R.simulate_ring(f_mhz=f_mhz, **cfg)
        LAY = None
        out[(key, band)] = res
        print(f"[NEC2/PyNEC] {key:22s} {band} | S11 ring mean={res['s11_db'].mean():6.1f} dB  ref={res['ref_s11_db']:6.1f} dB"
              f" | Zin ring={res['zin'].mean():.1f} ref={res['ref_zin']:.1f} | scale={res['scale']:.3f}", flush=True)
        tmp = out_path + ".tmp.npy"
        np.save(tmp, out, allow_pickle=True)
        os.replace(tmp, out_path)
    return out


if __name__ == "__main__":
    if "--help" in sys.argv:
        raise SystemExit(__doc__)
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "nec_cab8_2g4.npy")
    keys = sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] != "all" else list(SPECS)
    band = sys.argv[3] if len(sys.argv) > 3 else "2g4"
    build(keys, out, band)
    print("NEC_DONE", keys, band, flush=True)
