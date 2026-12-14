"""Diagnostic (plan 추가 10): where does one run lose against another?  Splits cameras by height / elevation.
usage: diagnose_by_elevation.py <tag/cfgA> <tag/cfgB> [scenes,] [band]   (two run_move_closer.py runs of the same rooms; first used for
the model with cables (A) against the one without (B)).  Results are read from OUT_ROOT (default simulation/results3d)."""
import sys, os, glob, numpy as np
ROOT = os.environ.get("OUT_ROOT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results3d")
a, b = sys.argv[1], sys.argv[2]
scenes = sys.argv[3].split(",") if len(sys.argv) > 3 else None
band = sys.argv[4] if len(sys.argv) > 4 else "2g4"
rows = {}
def add(key, cfg, ok):
    rows.setdefault(key, {}).setdefault(cfg, []).append(ok)
for fa in sorted(glob.glob(os.path.join(ROOT, a, f"*_{band}_s*.npz"))):
    fb = os.path.join(ROOT, b, os.path.basename(fa))
    if not os.path.exists(fb): continue
    sc = os.path.basename(fa).split(f"_{band}_")[0]
    if scenes and sc not in scenes: continue
    for cfg, f in (("A", fa), ("B", fb)):
        z = np.load(f, allow_pickle=True); cams = z["cams"]; dn = z["dense_nodes"]
        e4 = np.linalg.norm(z["est_four"] - cams, axis=1) <= 0.5
        for i in range(len(cams)):
            h = cams[i, 2]; kh = "four  cam z<1.0" if h < 1.0 else ("four  cam z 1.0-1.7" if h < 1.7 else "four  cam z>=1.7")
            add(kh, cfg, e4[i])
        if "est_pair_2" in z.files:
            e2 = np.linalg.norm(z["est_pair_2"] - cams, axis=1) <= 0.5
            els = []
            for k in (1, 2):
                s = dn[z[f"spot_pair_{k}"]]; d = cams - s
                els.append(np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))))
            el = np.minimum(els[0], els[1])
            for i in range(len(cams)):
                ke = "pair+2 lowest elev < -20" if el[i] < -20 else ("pair+2 lowest elev -20..+20" if el[i] < 20 else "pair+2 lowest elev > +20")
                add(ke, cfg, e2[i])
                h = cams[i, 2]; kh = "pair+2 cam z<1.0" if h < 1.0 else ("pair+2 cam z 1.0-1.7" if h < 1.7 else "pair+2 cam z>=1.7")
                add(kh, cfg, e2[i])
print(f"{a} (A) vs {b} (B)   3D<=0.5 m %   [simulation]")
for k in sorted(rows):
    A_, B_ = rows[k].get("A", []), rows[k].get("B", [])
    print(f"  {k:30s} n={len(A_):4d}/{len(B_):4d}  A {100*np.mean(A_):5.1f}  B {100*np.mean(B_):5.1f}  diff {100*(np.mean(A_)-np.mean(B_)):+5.1f}")
