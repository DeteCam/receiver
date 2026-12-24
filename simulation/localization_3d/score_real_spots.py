"""Scores of run_move_closer_real_spots.py (docs U23).  [simulation]
Usage: python3 localization_3d/score_real_spots.py <folder with .npz> [<folder of another run>] [--close A,B]
       second folder = the same rooms, seeds, and head in another run.  The two are compared camera by camera, with a
       95 % interval from drawing the rooms again.  The other run is this program under another condition, or
       run_move_closer.py on the grid of points in the air (HOME_POL=pair:2, HOME_REFINE=1), which has four spots only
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


def errors(z, close):
    """3-D error of every camera after four spots and after the closing rule (None if the file has no close spots of its
    own), and the number of close spots that the rule took."""
    def err(p):
        return np.linalg.norm(p - z["cams"], axis=1)
    if "kst" not in z.files:
        return err(z["ref_pair_2"]), None, None
    n_close = closing_rule(z, *close) if close else z["kst"]
    steps = np.stack([z[f"ref_pair_{k}" if k >= 2 else f"est_pair_{k}"] for k in range(len(z["spot"]))])
    return err(z["ref_pair_2"]), err(steps[n_close, np.arange(len(n_close))]), n_close


def load(folder, other=None, close=None):
    """One dict per file: 3-D errors of every camera and the statistics of its close spots."""
    rows = []
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".npz") or f.endswith(".tmp.npz"):
            continue
        z = np.load(os.path.join(folder, f), allow_pickle=True)
        spot = z["spot"]
        four, closing, n_close = errors(z, close)
        used = (spot >= 0) & (np.arange(len(spot))[:, None] <= n_close)
        row = dict(room=str(z["scene"]), seed=int(z["seed"]), four=four, closing=closing, n=2 + n_close,
                   level=z["level"][1:3], nvis=z["nvis"][1:3],          # of the first two close spots
                   wall=(z["typ"][spot] == "W")[used], dist=z["dist"][used])
        if other and os.path.exists(os.path.join(other, f)):
            y = np.load(os.path.join(other, f), allow_pickle=True)
            assert np.allclose(y["cams"], z["cams"]), f"{f}: the two folders have other cameras"
            row["other"] = dict(zip(("four", "closing"), errors(y, close)[:2], strict=True))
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
    """Table of the rooms."""
    print("  room          files | 4 spots  closing  spots | no spot in 0.5-1.3 m  none in 0.3-2.0 m  none sees the estimate"
          " | wall mount  distance med | the other run less: 4 spots  closing")
    order = list(R.KIND.values())
    for room in sorted({r["room"] for r in rows}, key=lambda s: (order.index(R.KIND[s]), s)):
        rr = [r for r in rows if r["room"] == room]
        level, nvis = join("level", rr), join("nvis", rr)
        line = (f"  {room:13s} {len(rr):4d}  |  {share(join('four', rr)):5.1f}    {share(join('closing', rr)):5.1f}   "
                f"{join('n', rr).mean():.2f} |        {100 * np.mean(level >= 1):5.1f} %            {100 * np.mean(level >= 2):5.1f} %"
                f"             {100 * np.mean(nvis == 0):5.1f} %       |  {100 * join('wall', rr).mean():5.1f} %     "
                f"{np.median(join('dist', rr)):.2f} m    |")
        for key in ("four", "closing"):
            this, that = paired(rr, key)
            if len(that):
                line += f"  {share(this) - share(that):+7.1f}"
        print(line)


def paired(rows, key):
    """The errors in this run and in the other one, of the cameras that both have."""
    both = [r for r in rows if "other" in r and r["other"][key] is not None]
    if not both:
        return np.empty(0), np.empty(0)
    return join(key, both), np.concatenate([r["other"][key] for r in both])


def print_differences(rows):
    """This run less the other one, with an interval from drawing the rooms again."""
    for name, key in (("four spots", "four"), ("closing rule", "closing")):
        by_room = [paired([r for r in rows if r["room"] == room], key) for room in sorted({r["room"] for r in rows})]
        diff = np.array([share(this) - share(that) for this, that in by_room if len(that)])
        if not len(diff):
            continue
        rng = np.random.default_rng(0)
        boot = [np.mean(diff[rng.integers(0, len(diff), len(diff))]) for _ in range(4000)]
        this, that = paired(rows, key)
        here, there = this <= 0.5, that <= 0.5
        print(f"  {name}, same {len(this)} cameras: {share(this):.1f} (this run) - {share(that):.1f} (the other) = "
              f"{diff.mean():+.1f} %p [{np.percentile(boot, 2.5):+.1f}, {np.percentile(boot, 97.5):+.1f}], "
              f"better in {int(np.sum(diff > 0))} of {len(diff)} rooms; "
              f"cameras within 0.5 m only here {np.sum(here & ~there)}, only there {np.sum(there & ~here)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("other", nargs="?")
    ap.add_argument("--close", type=lambda v: tuple(int(n) for n in v.split(",")), metavar="A,B")
    a = ap.parse_args()
    folder, other = a.folder, a.other
    for d in [folder] + ([other] if other else []):
        if not os.path.isdir(d):
            raise SystemExit(f"no such folder: {d}")
    rows = load(folder, other, a.close)
    if not rows:
        raise SystemExit(f"no .npz in {folder}; make them with run_move_closer_real_spots.py")
    print(f"### {folder}: {len(rows)} files, {len(join('four', rows))} cameras   [simulation]")
    print_totals(rows)
    print_rooms(rows)
    print_differences(rows)


if __name__ == "__main__":
    main()
