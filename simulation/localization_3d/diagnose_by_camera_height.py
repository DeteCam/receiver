"""Diagnostic: share of cameras within 0.5 m (3-D) by camera height class.  usage: diagnose_by_camera_height.py <scenes,> <tag/cfg> [...]
Results are read from OUT_ROOT (default simulation/results3d)."""
import sys, os, glob, numpy as np
ROOT = os.environ.get("OUT_ROOT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results3d")
scenes = sys.argv[1].split(",")
print("3D<=0.5 m % by camera height [simulation]   (n) four | pair+2 | median height error of ceiling cameras, pair+2 (m)")
for lab in sys.argv[2:]:
    acc = {}
    for sc in scenes:
        for f in sorted(glob.glob(os.path.join(ROOT, lab, f"{sc}_2g4_s*.npz"))):
            z = np.load(f, allow_pickle=True); cams = z["cams"]; Hc = float(z["dims"][2])
            k2 = "ref_pair_2" if "ref_pair_2" in z.files else "est_pair_2"; k4 = "ref_four" if "ref_four" in z.files else "est_four"
            e4 = np.linalg.norm(z[k4] - cams, axis=1) <= 0.5; e2 = np.linalg.norm(z[k2] - cams, axis=1) <= 0.5
            dz = np.abs(z[k2][:, 2] - cams[:, 2])
            for i in range(len(cams)):
                h = cams[i, 2]
                c = "ceiling" if h >= Hc - 0.15 else ("high" if h >= 1.7 else ("mid" if h >= 1.0 else "low"))
                acc.setdefault(c, []).append((e4[i], e2[i], dz[i]))
    s = f"  {lab:26s}"
    for c in ("ceiling", "high", "mid", "low"):
        a = np.array(acc.get(c, [(np.nan, np.nan, np.nan)]), float)
        s += f" | {c} ({len(acc.get(c, []))}) {100*a[:,0].mean():5.1f} {100*a[:,1].mean():5.1f}"
    a = np.array(acc.get("ceiling", [(np.nan,)*3]), float); s += f" | {np.median(a[:,2]):.2f}"
    print(s)
