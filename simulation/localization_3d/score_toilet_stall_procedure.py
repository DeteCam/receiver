"""Scores the stall procedure of run_move_closer.py (policy "stall:K", plan 추가 12).
usage: score_toilet_stall_procedure.py <tag/cfg> <scene,scene> [band]   -> % of cameras within 0.2 / 0.3 / 0.5 / 1.0 m (3-D), per room and all
Results are read from OUT_ROOT (default simulation/results3d)."""
import sys, os, numpy as np
ROOT = os.environ.get("OUT_ROOT") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results3d")
tag, scenes = sys.argv[1], sys.argv[2].split(",")
band = sys.argv[3] if len(sys.argv) > 3 else "2g4"
rows, per, nsp = {}, {}, {}
for sc in scenes:
    for s in (0, 1, 2):
        f = os.path.join(ROOT, tag, f"{sc}_{band}_s{s}.npz")
        if not os.path.exists(f):
            continue
        z = np.load(f, allow_pickle=True); cams = z["cams"]
        nsp[sc] = len(z["stall_nodes"]) if "stall_nodes" in z.files else 0
        keys = [("pair", "est_pair")] + [(f"pair+S+{k}", f"est_stall_{k}") for k in range(5) if f"est_stall_{k}" in z.files]
        keys += [(f"pair+S+{k} fine", f"ref_stall_{k}") for k in range(5) if f"ref_stall_{k}" in z.files]
        for name, key in keys:
            e = np.linalg.norm(z[key] - cams, axis=1)
            rows.setdefault(name, []).append(e); per.setdefault((name, sc), []).append(e)
print(f"### {tag}  {band}  stalls per room {nsp}   [simulation]")
print("  row                 spots |  0.2   0.3   0.5   1.0 m | mean  med   p90   p95 | per room 0.5 m %")
for name in rows:
    e = np.concatenate(rows[name]); k = name.split("+")
    ns = "2" if name == "pair" else "2+N+" + k[2].split()[0]
    pr = "  ".join(f"{sc} {100 * np.mean(np.concatenate(per[(name, sc)]) <= 0.5):.1f}" for sc in scenes if (name, sc) in per)
    print(f"  {name:18s} {ns:>6s} | " + " ".join(f"{100 * np.mean(e <= t):5.1f}" for t in (0.2, 0.3, 0.5, 1.0))
          + f"   | {e.mean():.2f} {np.median(e):.2f} {np.percentile(e, 90):.2f} {np.percentile(e, 95):.2f} | {pr}")
