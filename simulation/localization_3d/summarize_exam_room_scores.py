"""Tables of score_exam_room_desks.py outputs (plan simulation/계획_2026-12-16_시험실_책상_채점.md).   [simulation]

Usage: python3 localization_3d/summarize_exam_room_scores.py [--detail] <label>=<npz or glob> ...
  Several npz files matched by one glob are joined (runs split by EXAM_SCENES / EXAM_SEEDS).
  --detail adds the breakdowns by camera type, by distance to the spots and by the direct-path power share.
Environment: DATA_ROOT (default simulation/data_real); the spot positions are read from DATA_ROOT/base.
"""
import os
import sys
import glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
SCENES = ("exam_s", "lecture_c", "seminar_g")
GROUPS = ("single", "pair", "four", "all", "low", "front_furniture")   # the last two only in runs that scored them
TYPES = ("chest", "glasses", "pencil_case", "desk")
_spots = {}


def spots(scene, seed):
    if (scene, seed) not in _spots:
        d = np.load(os.path.join(DATA_ROOT, "base", f"{scene}_2g4_s{seed}.npy"), allow_pickle=True).item()
        _spots[(scene, seed)] = (np.asarray(d["nodes"], float), np.asarray(d["cams"], float))
    return _spots[(scene, seed)]


def load(spec):
    files = sorted(glob.glob(spec))
    if not files:
        raise SystemExit(f"no file matches {spec}")
    recs = [dict(np.load(f, allow_pickle=True)) for f in files]
    return {k: np.concatenate([r[k] for r in recs]) for k in recs[0]}, len(files)


def pct(x):
    return 100.0 * np.mean(x)


def line(r, g, m, name):
    """One table line: 3-D (and horizontal) error and the desk scores of spot group g over the cameras in mask m."""
    e3, eh, ez = r[f"{g}_e3"][m], r[f"{g}_eh"][m], r[f"{g}_ez"][m]
    return (f"{name} n {m.sum():3d} | 3D<=0.5 {pct(e3 <= 0.5):5.1f} 3D<=1.0 {pct(e3 <= 1.0):5.1f} horiz<=0.5 {pct(eh <= 0.5):5.1f} "
            f"3D mean {np.mean(e3):.2f} median {np.median(e3):.2f} p90 {np.percentile(e3, 90):.2f} p95 {np.percentile(e3, 95):.2f} "
            f"|dz| median {np.median(ez):.2f} | top3 {pct(r[f'{g}_top3'][m]):5.1f} top1 {pct(r[f'{g}_top1'][m]):5.1f} "
            f"alt3 {pct(r[f'{g}_alt3'][m]):5.1f} alt1 {pct(r[f'{g}_alt1'][m]):5.1f}")


def main():
    detail = "--detail" in sys.argv
    for arg in [a for a in sys.argv[1:] if a != "--detail"]:
        label, spec = arg.split("=", 1)
        r, nfiles = load(spec)
        scene = r["scene"]
        print(f"===== {label}  files {nfiles}  cameras {len(scene)}")
        w = max(len(g) for g in GROUPS)
        for g in [g for g in GROUPS if f"{g}_e3" in r]:
            print(line(r, g, np.ones(len(scene), bool), f"{g:{w}s}"))
            for sc in SCENES:
                m = scene == sc
                if m.any():
                    print(line(r, g, m, f"  {sc:{w - 2}s}"))
        if not detail:
            continue
        d_front, d_four = [], []
        for sc, sd, c in zip(r["scene"], r["seed"], r["cam"]):
            nodes, cams = spots(str(sc), int(sd))
            dd = np.linalg.norm(nodes[:4, :2] - cams[int(c)][:2], axis=1)
            d_front.append(dd[:2].min())
            d_four.append(dd.min())
        d_front, d_four = np.array(d_front), np.array(d_four)
        print("  -- by camera type")
        for t in TYPES:
            m = r["type"] == t
            print(f"     {t:12s} n {m.sum():3d} | pair 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} top3 {pct(r['pair_top3'][m]):5.1f} "
                  f"alt3 {pct(r['pair_alt3'][m]):5.1f} |dz| {np.median(r['pair_ez'][m]):.2f} | four 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} "
                  f"top3 {pct(r['four_top3'][m]):5.1f}")
        print("  -- pair, by horizontal distance to the nearer front spot")
        for lo, hi in ((0, 3), (3, 5), (5, 99)):
            m = (d_front >= lo) & (d_front < hi)
            if m.any():
                print(f"     {lo}-{hi} m n {m.sum():3d} | 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} horiz {pct(r['pair_eh'][m] <= 0.5):5.1f} "
                      f"top3 {pct(r['pair_top3'][m]):5.1f} alt3 {pct(r['pair_alt3'][m]):5.1f}")
        print("  -- four, by horizontal distance to the nearest corner spot")
        for lo, hi in ((0, 3), (3, 5), (5, 99)):
            m = (d_four >= lo) & (d_four < hi)
            if m.any():
                print(f"     {lo}-{hi} m n {m.sum():3d} | 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} horiz {pct(r['four_eh'][m] <= 0.5):5.1f} "
                      f"top3 {pct(r['four_top3'][m]):5.1f}")
        print("  -- by the best direct-path power share over the four corner spots")
        for lo, hi in ((0, 0.1), (0.1, 0.3), (0.3, 1.01)):
            m = (r["los"] >= lo) & (r["los"] < hi)
            if m.any():
                print(f"     {lo}-{hi} n {m.sum():3d} | four 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} pair 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} "
                      f"pair top3 {pct(r['pair_top3'][m]):5.1f}")


if __name__ == "__main__":
    main()
