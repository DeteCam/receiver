"""Rules for combining the stored per-spot maps (no new measurement).  [simulation]
Plan: simulation/계획_2026-12-01_3차원_최선_구조.md, section "추가 1".
Usage: python3 localization_3d/compare_map_fusion_rules.py [--band 2g4] [--scenes a,b] [--group four] <tag>/<cfg> [<tag>/<cfg> ...]
Rules: sum (the present rule) | clipT (each spot's map minus its maximum, floored at -T, then summed) |
       trim1 (per cell the lowest spot is left out) | wpeak (spots weighted by how peaked their map is) |
       oracle (not a method: the best of the 15 subsets of the four spots, chosen with the true position)."""
import os
import sys
import itertools
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import run_room_localization as X  # noqa: E402

CLIPS = (1.0, 2.0, 4.0, 8.0, 16.0, 32.0)


def fuse(sl, rule):
    """sl (n_cam, k, C) float -> fused map (n_cam, C)."""
    if rule == "sum":
        return sl.sum(axis=1)
    rel = sl - sl.max(axis=2, keepdims=True)
    if rule.startswith("clip"):
        return np.maximum(rel, -float(rule[4:])).sum(axis=1)
    if rule == "trim1":
        return rel.sum(axis=1) - (rel.min(axis=1) if sl.shape[1] >= 4 else 0.0)
    if rule == "wpeak":
        pk = -np.median(rel, axis=2)                                   # (n_cam, k): how far the peak stands out
        w = pk / np.maximum(pk.mean(axis=1, keepdims=True), 1e-9)
        return (rel * w[:, :, None]).sum(axis=1)
    raise ValueError(rule)


def main():
    args = sys.argv[1:]
    band, scenes, group = "2g4", None, "four"
    while args and args[0].startswith("--"):
        k, v = args[0], args[1]
        args = args[2:]
        if k == "--band":
            band = v
        elif k == "--scenes":
            scenes = v.split(",")
        elif k == "--group":
            group = v
    root = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
    rules = ["sum"] + [f"clip{t:g}" for t in CLIPS] + ["trim1", "wpeak"]
    for lab in args:
        d = os.path.join(root, lab)
        files = sorted(f for f in os.listdir(d) if f.endswith(f"_{band}_s0.npz") or f"_{band}_s" in f)
        err = {r: {} for r in rules + ["oracle"]}
        for f in files:
            sc = f.split(f"_{band}_s")[0]
            if scenes and sc not in scenes:
                continue
            z = np.load(os.path.join(d, f), allow_pickle=True)
            if "spot_ll" not in z.files:
                continue
            sl, grid, cams = z["spot_ll"].astype(np.float64), z["grid"].astype(np.float64), z["cams"]
            idx = X.groups_of(sc)[group]
            sub = sl[:, idx]
            for r in rules:
                e = np.linalg.norm(grid[np.argmax(fuse(sub, r), axis=1)] - cams, axis=1)
                err[r].setdefault(sc, []).append(e)
            best = np.full(len(cams), np.inf)
            for k in range(1, len(idx) + 1):
                for comb in itertools.combinations(range(len(idx)), k):
                    e = np.linalg.norm(grid[np.argmax(sub[:, list(comb)].sum(axis=1), axis=1)] - cams, axis=1)
                    best = np.minimum(best, e)
                if len(idx) > 6 and k >= 3:
                    break
            err["oracle"].setdefault(sc, []).append(best)
        rooms = sorted(err["sum"])
        if not rooms:
            print(f"### {lab}: no stored maps")
            continue
        print(f"### {lab}  group {group}  {band}  rooms {len(rooms)}   [simulation]")
        base = {sc: np.concatenate(err["sum"][sc]) for sc in rooms}
        rng = np.random.default_rng(0)
        for r in rules + ["oracle"]:
            per = {sc: np.concatenate(err[r][sc]) for sc in rooms}
            a = np.concatenate([per[sc] for sc in rooms])
            diff = np.array([np.mean(per[sc] <= 0.5) - np.mean(base[sc] <= 0.5) for sc in rooms]) * 100
            bs = [np.mean(diff[rng.integers(0, len(rooms), len(rooms))]) for _ in range(2000)]
            pr = " ".join(f"{sc[:9]} {100 * np.mean(per[sc] <= 0.5):4.0f}" for sc in rooms) if len(rooms) <= 6 else ""
            print(f"  {r:7s} 3D<=0.3/0.5/1.0 {100 * np.mean(a <= 0.3):5.1f} {100 * np.mean(a <= 0.5):5.1f} "
                  f"{100 * np.mean(a <= 1.0):5.1f} % med {np.median(a):.2f} p90 {np.percentile(a, 90):.2f} | vs sum "
                  f"{diff.mean():+5.1f} [{np.percentile(bs, 2.5):+5.1f},{np.percentile(bs, 97.5):+5.1f}] "
                  f"rooms+ {int(np.sum(diff > 0))}/{len(rooms)} | {pr}")


if __name__ == "__main__":
    main()
