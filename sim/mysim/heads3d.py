"""Head candidates of the 2026-12-01 3-D study (plan sim/plan_20261201_3d_best.md): NEC2 tables.   [simulation]
All heads: 16 half-wave dipoles (stand-ins for the film antennas) on a D120 ring, centre reference, the 90 x 90 x 35 mm
box 60 mm under the lowest element, NO cables (same model family as cand_heads.py; marked "no cables" in every result).
  zzNN   : elements alternately +NN / -NN mm high (vertical dipoles)
  xtNN   : zig-zag NN mm; upper ring slanted +S deg, lower ring -S deg inside the tangential plane (S = 45 unless sSS)
  xrNN   : zig-zag NN mm (0 = flat ring); upper / even elements lean outward by S deg, lower / odd elements inward
  vhNNr  : zig-zag NN mm; upper ring vertical, lower ring horizontal (radial)
  _rs    : reference dipole slanted 45 deg towards the head's +x (the side that faces the room)
  _rc    : ideal omnidirectional circularly polarised reference (table edit, upper bound; see cp_ref)
  _ty+A  : whole head nodded by A deg (cand_heads / ring_pynec convention, + = looks down)
Output: tables scaled for the H4 anchor (ring path gain g of exp_final.ANCHOR["H4"]) under the names exp3d.py uses:
<head>_H4, <head>_H4_t+20, ...
Run: python3 mysim/heads3d.py <out npy> <head,head,...|all> <2g4|5g|2g4,5g> [tilts, default 0,20,-20]"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ring_pynec as R  # noqa: E402

G_H4 = {"2g4": 0.35, "5g": 0.285}
N = 16
ANG = 2.0 * np.pi * np.arange(N) / N
EVEN = (np.arange(N) % 2 == 0)


def ring_xyz(dz_mm, d_mm=120.0, zpat=None):
    z = np.where(EVEN, dz_mm, -dz_mm) if zpat is None else np.array(list(zpat) * (N // len(zpat)), dtype=np.float64)
    return np.stack([0.5 * d_mm * np.cos(ANG), 0.5 * d_mm * np.sin(ANG), z], axis=1)


def base(xyz, **kw):
    return dict(n_elem=N, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom", elem_xyz_mm=xyz.tolist(), **kw)


REF_SLANT = [np.sin(np.radians(45.0)), 0.0, np.cos(np.radians(45.0))]
HEADS = {
    "d120_16": dict(n_elem=N, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0),            # P0 (same spec as nec_ring)
    "d120_16zz40": base(ring_xyz(40.0)),                                                  # Z40 (same spec as cand_heads)
    "d120_16zz60": base(ring_xyz(60.0)),
    "d120_16h3": base(ring_xyz(0.0, zpat=(-50.0, 0.0, 50.0, 0.0))),
    "d120_16xt40": base(ring_xyz(40.0), elem_slant_deg=np.where(EVEN, 45.0, -45.0).tolist()),
    "d120_16xt40s30": base(ring_xyz(40.0), elem_slant_deg=np.where(EVEN, 30.0, -30.0).tolist()),
    "d120_16xr40": base(ring_xyz(40.0), elem_radial_deg=np.where(EVEN, 45.0, -45.0).tolist()),
    "d120_16xr0": base(ring_xyz(0.0), elem_radial_deg=np.where(EVEN, 45.0, -45.0).tolist()),
    "d120_16vh40r": base(ring_xyz(40.0), elem_radial_deg=np.where(EVEN, 0.0, 90.0).tolist()),
}
for _k in ("d120_16zz40", "d120_16xt40", "d120_16xr40"):
    HEADS[_k + "_rs"] = dict(HEADS[_k], ref_dir=REF_SLANT)


def cp_ref(d, tilt):
    """Ideal omnidirectional circularly polarised reference at the ring centre (upper bound, not a NEC model): the
    reference response of table d is replaced by (theta-hat + j phi-hat) sin(theta') / sqrt(2) in the head frame, turned
    with the head when it nods (Ry(tilt), ring_pynec's tilt_axis "y")."""
    th = np.radians(np.arange(0, 181, 5))[None, :] * np.ones((72, 1))
    ph = np.radians(np.arange(0, 360, 5))[:, None] * np.ones((1, 37))
    t = np.radians(float(tilt))
    Ry = np.array([[np.cos(t), 0.0, np.sin(t)], [0.0, 1.0, 0.0], [-np.sin(t), 0.0, np.cos(t)]])
    u = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], axis=-1)            # (72, 37, 3)
    uh = u @ Ry                                                                                       # = Ry^T u
    th2 = np.arccos(np.clip(uh[..., 2], -1.0, 1.0))
    ph2 = np.arctan2(uh[..., 1], uh[..., 0])
    tb = np.stack([np.cos(th2) * np.cos(ph2), np.cos(th2) * np.sin(ph2), -np.sin(th2)], axis=-1)
    pb = np.stack([-np.sin(ph2), np.cos(ph2), np.zeros_like(ph2)], axis=-1)
    Eh = (np.sin(th2) / np.sqrt(2.0))[..., None] * (tb + 1j * pb)                                    # head frame
    E = Eh @ Ry.T                                                                                     # = Ry Eh
    tb0 = np.stack([np.cos(th) * np.cos(ph), np.cos(th) * np.sin(ph), -np.sin(th)], axis=-1)
    pb0 = np.stack([-np.sin(ph), np.cos(ph), np.zeros_like(ph)], axis=-1)
    d2 = dict(d)
    d2["ref_eth"] = np.sum(E * tb0, axis=-1).astype(np.complex64)
    d2["ref_eph"] = np.sum(E * pb0, axis=-1).astype(np.complex64)
    return d2


RC_HEADS = ["d120_16zz40_rc", "d120_16xt40_rc"]


def spec(head, tilt):
    s = dict(HEADS[head])
    if tilt:
        s.update(tilt_deg=float(tilt), tilt_axis="y")
    return s


def out_key(head, tilt):
    return f"{head}_H4" if not tilt else f"{head}_H4_t{int(tilt):+d}"


def main():
    out_p = sys.argv[1]
    heads = list(HEADS) + RC_HEADS if sys.argv[2] == "all" else sys.argv[2].split(",")
    bands = [b for b in (("2g4", 2437.0), ("5g", 5220.0)) if b[0] in sys.argv[3].split(",")]
    tilts = [int(t) for t in sys.argv[4].split(",")] if len(sys.argv) > 4 else [0, 20, -20]
    out = np.load(out_p, allow_pickle=True).item() if os.path.exists(out_p) else {}
    for band, f in bands:
        for h in heads:
            for t in tilts:
                k = (out_key(h, t), band)
                if k in out:
                    continue
                hb = h[:-3] if h.endswith("_rc") else h
                d = R.simulate_ring(f_mhz=f, **spec(hb, t))
                if h.endswith("_rc"):
                    d = cp_ref(d, t)
                d2 = dict(d)
                d2["eth"] = (d["eth"] * G_H4[band]).astype(np.complex64)
                d2["eph"] = (d["eph"] * G_H4[band]).astype(np.complex64)
                out[k] = d2
                xp_el = 20 * np.log10(np.mean(np.abs(d["eph"][:, :, 18])) / (np.mean(np.abs(d["eth"][:, :, 18])) + 1e-30) + 1e-30)
                xp_rf = 20 * np.log10(np.mean(np.abs(d["ref_eph"][:, 18])) / (np.mean(np.abs(d["ref_eth"][:, 18])) + 1e-30) + 1e-30)
                print(f"[NEC2] {k[0]:28s} {band} | S11 ring {d['s11_db'].mean():6.1f} dB ref {d['ref_s11_db']:6.1f} dB"
                      f" | horizon phi/theta level: elements {xp_el:+6.1f} dB, reference {xp_rf:+6.1f} dB", flush=True)
                tmp = out_p + ".tmp.npy"
                np.save(tmp, out, allow_pickle=True)
                os.replace(tmp, out_p)
    print("HEADS3D_DONE", heads, [b[0] for b in bands], tilts, flush=True)


if __name__ == "__main__":
    main()
