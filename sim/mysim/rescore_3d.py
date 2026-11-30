"""1A of sim/plan_20261130_3d.md: score the stored maps in 3D (no new estimation).  [simulation]
Same fusion as before (per spot: the three nod looks summed; group 'four' = COMBO four spots, 'all' = every spot),
argmax over the stored candidate grid.  Reports the plane error (as reported so far) next to the 3D error, the height
error, the per-spot elevation error, ceiling cameras apart, and the grid limit (distance from the camera to the nearest
candidate point).
Usage: python3 mysim/rescore_3d.py <results pkl>[:label] ...   (env CFG, default P0F)"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ll_study as S  # noqa: E402
import real_scenes as R  # noqa: E402

CFG = os.environ.get("CFG", "P0F")
KINDS = ("lodging", "restroom", "locker")


def st(e):
    e = np.asarray(e, dtype=np.float64)
    if len(e) == 0:
        return "n=0"
    return f"{e.mean():5.2f} {np.median(e):5.2f} {np.percentile(e, 90):5.2f} {np.percentile(e, 95):5.2f}"


def pct(mask):
    mask = np.asarray(mask, dtype=bool)
    return f"{100 * mask.mean():5.1f}" if len(mask) else "  -  "


def collect(path):
    res = S.load(path)
    pos, elev = [], []
    for key in sorted(res):
        sc, bd, seed = key
        mt, outs = res[key]
        if CFG not in outs or sc in R.EXAM or "ll_all" not in outs[CFG]:
            continue
        if os.environ.get("SCENES") and sc not in os.environ["SCENES"].split(","):
            continue
        o = outs[CFG]
        LL = o["ll_all"].astype(np.float32)
        grid = o["grid"].astype(np.float64)
        npos = o["node_pos_est"].astype(np.float64)
        cams, nodes = np.asarray(mt["cams"], float), np.asarray(mt["nodes"], float)
        H = float(mt["dims"][2])
        nsp = len(R.SPOTS[sc])
        four = list(R.COMBO[sc]["four"])
        for r in range(len(cams)):
            cam = cams[r]
            maps = [np.sum([LL[r, j] for j in S.real_looks(sc, i)], axis=0) for i in range(nsp)]
            glim = float(np.min(np.linalg.norm(grid - cam, axis=1)))
            ceil = bool(cam[2] >= H - 0.30)
            for grp, idx in (("four", four), ("all", list(range(nsp)))):
                pt = grid[int(np.argmax(np.sum([maps[i] for i in idx], axis=0)))]
                pos.append(dict(sc=sc, kind=R.KIND[sc], seed=seed, grp=grp, ceil=ceil, glim=glim,
                                e2=float(np.linalg.norm(pt[:2] - cam[:2])), e3=float(np.linalg.norm(pt - cam)),
                                ez=float(abs(pt[2] - cam[2]))))
            for i in four:
                p = grid[int(np.argmax(maps[i]))]
                el_est = np.degrees(np.arctan2(p[2] - npos[i][2], np.linalg.norm(p[:2] - npos[i][:2])))
                el_true = np.degrees(np.arctan2(cam[2] - nodes[i][2], np.linalg.norm(cam[:2] - nodes[i][:2])))
                elev.append(dict(sc=sc, kind=R.KIND[sc], ceil=ceil, err=float(abs(el_est - el_true)), el_true=float(el_true)))
    return pos, elev


def report(label, pos, elev):
    print(f"\n### {label}   cfg={CFG}   [simulation]")
    for grp in ("four", "all"):
        P = [p for p in pos if p["grp"] == grp]
        if not P:
            continue
        e2 = np.array([p["e2"] for p in P]); e3 = np.array([p["e3"] for p in P]); ez = np.array([p["ez"] for p in P])
        print(f"  group {grp:4s} n={len(P)}")
        print(f"    within 0.5 m  plane {pct(e2 <= 0.5)} %  | 3D {pct(e3 <= 0.5)} %      within 1 m  plane {pct(e2 <= 1.0)} % | 3D {pct(e3 <= 1.0)} %")
        print(f"    error (m) mean median p90 p95:  plane {st(e2)} | 3D {st(e3)} | height {st(ez)}")
        for k in KINDS:
            m = np.array([p["kind"] == k for p in P])
            if m.any():
                print(f"    kind {k:8s} 0.5 m plane {pct(e2[m] <= 0.5)} % | 3D {pct(e3[m] <= 0.5)} %    height median {np.median(ez[m]):4.2f} m  n={m.sum()}")
        c = np.array([p["ceil"] for p in P])
        print(f"    ceiling cams (within 0.3 m of ceiling, {c.sum()}): 3D 0.5 m {pct(e3[c] <= 0.5)} %, height {st(ez[c])}")
        print(f"    other cams ({(~c).sum()}): 3D 0.5 m {pct(e3[~c] <= 0.5)} %, height {st(ez[~c])}")
        rooms = sorted({p["sc"] for p in P})
        worst = min(rooms, key=lambda s: np.mean([p["e3"] <= 0.5 for p in P if p["sc"] == s]))
        wv = [p for p in P if p["sc"] == worst]
        print(f"    worst room (3D 0.5 m): {worst} {pct([p['e3'] <= 0.5 for p in wv])} % (plane {pct([p['e2'] <= 0.5 for p in wv])} %)")
        seeds = sorted({p["seed"] for p in P})
        print("    per seed 3D 0.5 m: " + "  ".join(f"s{s} {pct([p['e3'] <= 0.5 for p in P if p['seed'] == s])} %" for s in seeds))
    g = np.array([p["glim"] for p in pos if p["grp"] == "four"])
    print(f"  grid limit (nearest candidate point, m) mean median p90 p95: {st(g)};  > 0.25 m {pct(g > 0.25)} %, > 0.5 m {pct(g > 0.5)} %")
    ee = np.array([e["err"] for e in elev]); ce = np.array([e["ceil"] for e in elev])
    print(f"  per-spot elevation error (deg) mean median p90 p95: all {st(ee)} | ceiling {st(ee[ce])} | other {st(ee[~ce])}")


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        path, _, label = arg.partition(":")
        p = path if os.path.isabs(path) else os.path.join(S.ROOT, "results", path)
        pos, elev = collect(p)
        report(label or os.path.basename(path), pos, elev)
