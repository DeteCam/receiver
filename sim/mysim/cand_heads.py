"""Candidate heads for the realistic-room study (plan sim/plan_20261126_real.md, section 6).
Zig-zag rings: 16 vertical half-wave dipoles on a circle, alternately raised / lowered, centre reference at mid
height, the 90 x 90 x 35 mm box underneath (same model as the D120 ring).  A turn of the whole head about the vertical
axis needs no extra table (the pattern is rotated in the evaluation).
Run: python3 mysim/cand_heads.py mysim/nec_cand.npy [keys]"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ring_pynec as R  # noqa: E402


def zigzag(diam_mm, dz_mm, n=16):
    a = 2.0 * np.pi * np.arange(n) / n
    z = np.where(np.arange(n) % 2 == 0, dz_mm, -dz_mm)
    return np.stack([0.5 * diam_mm * np.cos(a), 0.5 * diam_mm * np.sin(a), z], axis=1)


def zz_spec(diam_mm, dz_mm):
    return dict(n_elem=16, diam_mm=float(diam_mm), ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                elem_xyz_mm=zigzag(diam_mm, dz_mm).tolist())


def tiered(d_out_mm, d_in_mm, dz_mm, n=16):
    """plan_20261130_3d_heads.md T40: outer n/2 elements low, inner n/2 elements high, offset by half a step."""
    m = n // 2
    a = 2.0 * np.pi * np.arange(m) / m
    b = a + np.pi / m
    out = np.stack([0.5 * d_out_mm * np.cos(a), 0.5 * d_out_mm * np.sin(a), np.full(m, -dz_mm)], axis=1)
    inn = np.stack([0.5 * d_in_mm * np.cos(b), 0.5 * d_in_mm * np.sin(b), np.full(m, dz_mm)], axis=1)
    return np.vstack([out, inn])


def dome3():
    """plan_20261130_3d_heads.md stage 2, D3: 8 x D120 at -40 mm, 6 x D80 at +10 mm (30 deg), 2 x D30 at +50 mm."""
    def ring(n, d, z, rot=0.0):
        a = np.radians(rot) + 2.0 * np.pi * np.arange(n) / n
        return np.stack([0.5 * d * np.cos(a), 0.5 * d * np.sin(a), np.full(n, z)], axis=1)
    return np.vstack([ring(8, 120.0, -40.0), ring(6, 80.0, 10.0, 30.0), ring(2, 30.0, 50.0)])


def cross8j():
    """stage 2, X8j: horizontal ring 8 x D120 at 22.5 + 45k deg, vertical ring 8 in the x-z plane at 22.5 + 45k deg,
    radius 70 / 50 mm alternately so that no two vertical dipoles share a line."""
    a = np.radians(22.5 + 45.0 * np.arange(8))
    hor = np.stack([60.0 * np.cos(a), 60.0 * np.sin(a), np.zeros(8)], axis=1)
    r = 60.0 + np.where(np.arange(8) % 2 == 0, 10.0, -10.0)
    ver = np.stack([r * np.cos(a), np.zeros(8), r * np.sin(a)], axis=1)
    return np.vstack([hor, ver])


def ring4l(n, d, z_pattern, rot_deg=0.0):
    """plan_20261130_3d_heads.md addition 2: ring with a repeating height pattern (R4L: -40, +5, -22, +40 mm)."""
    a = np.radians(rot_deg) + 2.0 * np.pi * np.arange(n) / n
    z = np.array(list(z_pattern) * (n // len(z_pattern)), dtype=np.float64)
    return np.stack([0.5 * d * np.cos(a), 0.5 * d * np.sin(a), z], axis=1)


def vring(d=120.0, n=16):
    """addition 2, VR: ring standing in the local y-z plane (faces +x, i.e. into the room when hung on a wall);
    dipoles point away from the ring centre (radial) so that their broadside faces the room."""
    a = np.radians(11.25) + 2.0 * np.pi * np.arange(n) / n   # no element on the vertical axis of the centre reference
    P = np.stack([np.zeros(n), 0.5 * d * np.cos(a), 0.5 * d * np.sin(a)], axis=1)
    D = np.stack([np.zeros(n), np.cos(a), np.sin(a)], axis=1)
    return P, D


_VR_P, _VR_D = vring()

SPECS = {
    "d190zz25": zz_spec(190.0, 25.0),
    "d190zz40": zz_spec(190.0, 40.0),
    "d170zz25": zz_spec(170.0, 25.0),
    "d190_16": dict(n_elem=16, diam_mm=190.0, ref_dz_mm=0.0, box_gap_mm=60.0),
    "d190_16_ty+20": dict(n_elem=16, diam_mm=190.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=20.0, tilt_axis="y"),
    "d190_16_ty-20": dict(n_elem=16, diam_mm=190.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=-20.0, tilt_axis="y"),
    # POST-HOC additions (after the first set-A results): flat rings between D120 and D190 with the nod
    "d160_16_ty+20": dict(n_elem=16, diam_mm=160.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=20.0, tilt_axis="y"),
    "d160_16_ty-20": dict(n_elem=16, diam_mm=160.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=-20.0, tilt_axis="y"),
    "d150_16": dict(n_elem=16, diam_mm=150.0, ref_dz_mm=0.0, box_gap_mm=60.0),
    "d150_16_ty+20": dict(n_elem=16, diam_mm=150.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=20.0, tilt_axis="y"),
    "d150_16_ty-20": dict(n_elem=16, diam_mm=150.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=-20.0, tilt_axis="y"),
    # plan_20261130_3d_heads.md (motor-free 3D heads, D120)
    "d120_16zz25": zz_spec(120.0, 25.0),
    "d120_16zz40": zz_spec(120.0, 40.0),
    "d120_16t40": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                       elem_xyz_mm=tiered(120.0, 70.0, 40.0).tolist()),
    "d120_16d3": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=-40.0, box_gap_mm=60.0, kind="custom",
                      elem_xyz_mm=dome3().tolist()),
    "d120_16x8": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                      elem_xyz_mm=cross8j().tolist()),
    # addition 2 of plan_20261130_3d_heads.md
    "d120_16r4l": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                       elem_xyz_mm=ring4l(16, 120.0, (-40.0, 5.0, -22.0, 40.0)).tolist()),
    "d120_32r4l": dict(n_elem=32, diam_mm=180.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                       elem_xyz_mm=np.vstack([ring4l(16, 120.0, (-40.0, 5.0, -22.0, 40.0)),
                                              ring4l(16, 180.0, (22.0, -5.0, 40.0, -40.0), 11.25)]).tolist()),
    "d120_16vr": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, kind="custom",
                      elem_xyz_mm=_VR_P.tolist(), elem_dir=_VR_D.tolist()),
    "d120_16_ty+45": dict(n_elem=16, diam_mm=120.0, ref_dz_mm=0.0, box_gap_mm=60.0, tilt_deg=45.0, tilt_axis="y"),
    # addition 4 (post hoc): Z40 nodded like the current head
    "d120_16zz40_ty+20": dict(zz_spec(120.0, 40.0), tilt_deg=20.0, tilt_axis="y"),
    "d120_16zz40_ty-20": dict(zz_spec(120.0, 40.0), tilt_deg=-20.0, tilt_axis="y"),
    "d190zz25_ty+20": dict(zz_spec(190.0, 25.0), tilt_deg=20.0, tilt_axis="y"),
    "d190zz25_ty-20": dict(zz_spec(190.0, 25.0), tilt_deg=-20.0, tilt_axis="y"),
}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "nec_cand.npy")
    keys = sys.argv[2].split(",") if len(sys.argv) > 2 else list(SPECS)
    bands = (("2g4", 2437.0), ("5g", 5220.0))
    if len(sys.argv) > 3:
        bands = tuple(b for b in bands if b[0] in sys.argv[3].split(","))
    R.build({k: SPECS[k] for k in keys}, out, bands=bands)
    print("CAND_DONE", keys, flush=True)
