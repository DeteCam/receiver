"""Diagnostic (plan 추가 12): for the first close spot, was there a spot in the 0.5-1.3 m band that sees the estimate?
usage: diagnose_visible_spot.py <tag/cfg> <scene,scene> [band]
Results are read from OUT_ROOT (default simulation/results3d), the object boxes from DATA_ROOT (default simulation/data_real)."""
import sys, os, numpy as np
os.environ.setdefault("ENG_GPU", "0"); os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["HOME_SEE"] = "1"
import run_move_closer as H
ROOT = os.environ.get("OUT_ROOT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results3d")
DATA = os.environ.get("DATA_ROOT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_real")
tag, scenes = sys.argv[1], sys.argv[2].split(",")
band = sys.argv[3] if len(sys.argv) > 3 else "2g4"
bx = np.load(os.path.join(DATA, "boxes_nop.npy"), allow_pickle=True).item()
rows = {}
for sc in scenes:
    for s in (0, 1, 2):
        f = os.path.join(ROOT, tag, f"{sc}_{band}_s{s}.npz")
        if not os.path.exists(f): continue
        z = np.load(f, allow_pickle=True); cams, dn = z["cams"], z["dense_nodes"]; lo, hi = bx[(sc, s)]
        p0 = z["est_pair"].astype(float); e2 = np.linalg.norm(z["est_pair_2"] - cams, axis=1) <= 0.5
        es = np.linalg.norm(z["est_pair_4"] - cams, axis=1) <= 0.5 if "est_pair_4" in z.files else e2
        for r in range(len(cams)):
            d = np.linalg.norm(dn[:, :2] - p0[r, :2], axis=1)
            band1 = np.nonzero((d >= 0.5) & (d <= 1.3))[0]; band2 = np.nonzero((d >= 0.3) & (d <= 2.0))[0]
            v1 = any(H.sees(dn[c], p0[r], lo, hi) for c in band1); v2 = any(H.sees(dn[c], p0[r], lo, hi) for c in band2)
            perr = np.linalg.norm(p0[r] - cams[r])
            s1, s2 = dn[z["spot_pair_1"][r]], dn[z["spot_pair_2"][r]]
            nsee = int(H.sees(s1, cams[r], lo, hi, 0.05)) + int(H.sees(s2, cams[r], lo, hi, 0.05))
            k1 = "band sees estimate" if v1 else ("only wider band sees" if v2 else "no spot sees estimate")
            for key in (f"A {k1}", f"B close spots seeing the camera: {nsee}", f"C first estimate error {'<=1 m' if perr <= 1 else '>1 m'}"):
                rows.setdefault(key, []).append((e2[r], es[r]))
print(f"{tag} {scenes}  [simulation]   n, share %, pair+2 0.5 m %, pair+4 0.5 m %")
tot = sum(len(v) for k, v in rows.items() if k.startswith("A"))
for k in sorted(rows):
    a = np.array(rows[k], float); print(f"  {k:40s} {len(a):4d} {100*len(a)/tot:5.1f}  {100*a[:,0].mean():5.1f}  {100*a[:,1].mean():5.1f}")
