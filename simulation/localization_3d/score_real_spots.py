"""Scores of run_move_closer_real_spots.py (docs U23).  [simulation]
Usage: python3 localization_3d/score_real_spots.py <folder with .npz> [<folder of run_move_closer.py results>]
       [--close A,B]
       second folder = the same rooms and head on the grid of points in the air (HOME_POL=pair:2, HOME_REFINE=1); the four
       spots are then compared camera by camera, with a 95 % interval from drawing the rooms again
       --close A,B = stop after A to B close spots, as soon as one moved the estimate by 0.3 m or less; for files made
       with --close-spots, which hold every spot (without it the number of close spots in the file is used)
Prints the shares of the 3-D error for four spots and for the closing rule, by kind of space, room and seed, and where the
close spots were."""
import argparse
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402

LIMITS = (0.2, 0.3, 0.5, 1.0)           # m
STOP_MOVE = 0.3                         # m, as in run_move_closer_real_spots.py


def share(err, limit=0.5):
    return 100 * np.mean(err <= limit)


def join(key, rows):
    return np.concatenate([np.ravel(r[key]) for r in rows])


def closing_rule(z, fewest, most):
    """Close spots of every camera: from `fewest` on, until one moved the estimate by STOP_MOVE or less; or `most`."""
    est = np.stack([z[f"est_pair_{k}"] for k in range(len(z["spot"]))])
    moved = np.linalg.norm(np.diff(est, axis=0), axis=2)     # row k - 1 = by close spot k
    n_close = np.minimum(z["kst"], most)
    for k in range(most, fewest - 1, -1):
        n_close = np.where((moved[k - 1] <= STOP_MOVE) & (k <= z["kst"]), k, n_close)
    return n_close


def load(folder, air=None, close=None):
    """One dict per file: 3-D errors of every camera and the statistics of its close spots."""
    rows = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".npz") or f.endswith(".tmp.npz"):
            continue
        z = np.load(os.path.join(folder, f), allow_pickle=True)
        cams, spot = z["cams"], z["spot"]
        n_close = closing_rule(z, *close) if close else z["kst"]
        steps = np.stack([z[f"ref_pair_{k}" if k >= 2 else f"est_pair_{k}"] for k in range(len(spot))])
        err = lambda p: np.linalg.norm(p - cams, axis=1)  # noqa: E731
        used = (spot >= 0) & (np.arange(len(spot))[:, None] <= n_close)
        row = dict(room=str(z["scene"]), seed=int(z["seed"]), four=err(z["ref_pair_2"]),
                   closing=err(steps[n_close, np.arange(len(cams))]), n=2 + n_close,
                   level=z["level"][1:3], nvis=z["nvis"][1:3],          # of the first two close spots
                   wall=(z["typ"][spot] == "W")[used], dist=z["dist"][used])
        if air and os.path.exists(os.path.join(air, f)):
            y = np.load(os.path.join(air, f), allow_pickle=True)
            assert np.allclose(y["cams"], cams), f"{f}: the two folders have other cameras"
            row["air"] = err(y["ref_pair_2"])
        rows.append(row)
    return rows


def print_totals(rows):
    kinds = sorted({R.KIND[r["room"]] for r in rows}, key=list(R.KIND.values()).index)
    print("               | 3D <=0.2   0.3   0.5   1.0 m | mean  med   p90   p95 (m) | <=0.5 m by kind of space")
    for name, key in (("four spots", "four"), ("closing rule", "closing")):
        e = join(key, rows)
        print(f"  {name:12s} | " + " ".join(f"{share(e, t):5.1f}" for t in LIMITS) + f"    | {e.mean():.2f}  {np.median(e):.2f}  "
              f"{np.percentile(e, 90):.2f}  {np.percentile(e, 95):.2f}     | " + "  ".join(
                  f"{k} {share(join(key, [r for r in rows if R.KIND[r['room']] == k])):.1f}" for k in kinds))
    n = join("n", rows)
    print(f"  spots: mean {n.mean():.2f}, " +
          ", ".join(f"{k}: {100 * np.mean(n == k):.1f} %" for k in sorted(set(n.tolist()))))
    seeds = sorted({r["seed"] for r in rows})
    print("  closing rule by seed: " + "  ".join(
        f"s{s} {share(join('closing', [r for r in rows if r['seed'] == s])):.1f}" for s in seeds))


def print_rooms(rows):
    """Table of the rooms; returns the differences (real spots - air, %p) of the rooms that have both."""
    diff = []
    print("  room          files | 4 spots  closing  spots | no spot in 0.5-1.3 m  none in 0.3-2.0 m  none sees the estimate"
          " | wall mount  distance med | air, 4 spots  difference")
    order = list(R.KIND.values())
    for room in sorted({r["room"] for r in rows}, key=lambda s: (order.index(R.KIND[s]), s)):
        rr = [r for r in rows if r["room"] == room]
        level, nvis = join("level", rr), join("nvis", rr)
        line = (f"  {room:13s} {len(rr):4d}  |  {share(join('four', rr)):5.1f}    {share(join('closing', rr)):5.1f}   "
                f"{join('n', rr).mean():.2f} |        {100 * np.mean(level >= 1):5.1f} %            {100 * np.mean(level >= 2):5.1f} %"
                f"             {100 * np.mean(nvis == 0):5.1f} %       |  {100 * join('wall', rr).mean():5.1f} %     "
                f"{np.median(join('dist', rr)):.2f} m    |")
        both = [r for r in rr if "air" in r]
        if both:
            a, b = share(join("four", both)), share(join("air", both))
            diff.append(a - b)
            line += f"    {b:5.1f}       {a - b:+5.1f}"
        print(line)
    return diff


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("air", nargs="?")
    ap.add_argument("--close", type=lambda v: tuple(int(n) for n in v.split(",")), metavar="A,B")
    a = ap.parse_args()
    folder, air = a.folder, a.air
    for d in [folder] + ([air] if air else []):
        if not os.path.isdir(d):
            raise SystemExit(f"no such folder: {d}")
    rows = load(folder, air, a.close)
    if not rows:
        raise SystemExit(f"no .npz in {folder}; make them with run_move_closer_real_spots.py")
    print(f"### {folder}: {len(rows)} files, {len(join('four', rows))} cameras   [simulation]")
    print_totals(rows)
    diff = print_rooms(rows)
    if diff:
        both = [r for r in rows if "air" in r]
        diff, rng = np.array(diff), np.random.default_rng(0)
        boot = [np.mean(diff[rng.integers(0, len(diff), len(diff))]) for _ in range(4000)]
        print(f"  four spots, same cameras: {share(join('four', both)):.1f} (real spots) - {share(join('air', both)):.1f} (air) = "
              f"{diff.mean():+.1f} %p [{np.percentile(boot, 2.5):+.1f}, {np.percentile(boot, 97.5):+.1f}], "
              f"better in {int(np.sum(diff > 0))} of {len(diff)} rooms")


if __name__ == "__main__":
    main()
