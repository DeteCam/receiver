"""Step 3b of the simulation, scores of the close measurement (run_move_closer.py).  [simulation]
Usage: python3 localization_3d/score_move_closer.py [--band 2g4] [--scenes a,b] [--seeds 0,1] [--ref 1] <tag>/<cfg> [...]
       python3 localization_3d/score_move_closer.py [--band 2g4] --scenes a,b --stalls 1 <tag>/<cfg> [...]
Input: <OUT_ROOT, default simulation/results3d>/<tag>/<cfg>/*.npz.  Output: tables on the screen.
Rows: four = the four hand-placed spots, pair+2 = the pair and two close spots, pair+stop = pair and close spots until the
estimate stops moving (STOP_... below).  --ref 1 scores the fine estimate where a run has one; the rows without one are named.
Same-count comparisons, fixed before the runs: pair+2 vs four (4 spots), four+1 vs first5 (5), four+2 vs first6 (6).
Paired room bootstrap of the 3-D 0.5 m share (and of the 0.3 m share).
--stalls scores the restroom procedure (policy "stall:K": one spot inside every stall, then K close spots)."""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402

ROWS = [("pair", "est_pair", 2), ("pair+1", "est_pair_1", 3), ("pair+2", "est_pair_2", 4), ("four", "est_four", 4),
        ("mix4", "est_mix4", 4), ("single+3", "est_single_3", 4), ("four+1", "est_four_1", 5), ("pair+3", "est_pair_3", 5),
        ("first5", "est_first5", 5), ("four+2", "est_four_2", 6), ("pair+4", "est_pair_4", 6), ("first6", "est_first6", 6),
        ("four+3", "est_four_3", 7), ("all", "est_all", 0), ("pair+stop", "stop", -1)]
PAIRS = [("pair+2", "four"), ("pair+2", "mix4"), ("four+1", "first5"), ("pair+3", "first5"), ("four+2", "first6"),
         ("pair+4", "first6"), ("pair+4", "all"), ("pair+stop", "four")]
STOP_MOVE, STOP_MIN, STOP_MAX = 0.3, 2, 4     # stop rule: one more close spot while the estimate still moves


def boot(d, n=4000, seed=0):
    rng = np.random.default_rng(seed)
    d = np.asarray(d)
    b = [np.mean(d[rng.integers(0, len(d), len(d))]) for _ in range(n)]
    return d.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)


def score_stalls(root, tag, scenes, band):
    """Table of the stall procedure of run_move_closer.py: % of cameras within 0.2 / 0.3 / 0.5 / 1.0 m, per room and all."""
    rows, per, nsp, lost = {}, {}, {}, []
    for sc in scenes:
        for s in (0, 1, 2):
            f = os.path.join(root, tag, f"{sc}_{band}_s{s}.npz")
            if not os.path.exists(f):
                lost.append(os.path.basename(f))
                continue
            z = np.load(f, allow_pickle=True)
            nsp[sc] = len(z["stall_nodes"]) if "stall_nodes" in z.files else 0
            keys = [("pair", "est_pair")] + [(f"pair+S+{k}", f"est_stall_{k}") for k in range(5) if f"est_stall_{k}" in z.files]
            keys += [(f"pair+S+{k} fine", f"ref_stall_{k}") for k in range(5) if f"ref_stall_{k}" in z.files]
            for name, key in keys:
                e = np.linalg.norm(z[key] - z["cams"], axis=1)
                rows.setdefault(name, []).append(e)
                per.setdefault((name, sc), []).append(e)
    if not rows:
        raise SystemExit(f"no result file in {os.path.join(root, tag)}: {', '.join(lost)}")
    if lost:
        print(f"note: {tag}: not there, left out: {', '.join(lost)}")
    print(f"### {tag}  {band}  stalls per room {nsp}   [simulation]")
    print("  row                 spots |  0.2   0.3   0.5   1.0 m | mean  med   p90   p95 | per room 0.5 m %")
    for name in rows:
        e = np.concatenate(rows[name])
        ns = "2" if name == "pair" else "2+N+" + name.split("+")[2].split()[0]
        pr = "  ".join(f"{sc} {100 * np.mean(np.concatenate(per[(name, sc)]) <= 0.5):.1f}" for sc in scenes if (name, sc) in per)
        print(f"  {name:18s} {ns:>6s} | " + " ".join(f"{100 * np.mean(e <= t):5.1f}" for t in (0.2, 0.3, 0.5, 1.0))
              + f"   | {e.mean():.2f} {np.median(e):.2f} {np.percentile(e, 90):.2f} {np.percentile(e, 95):.2f} | {pr}")


def main():
    args = sys.argv[1:]
    band, scenes, seeds, use_ref, stalls = "2g4", None, None, False, False
    while args and args[0].startswith("--"):
        k, v = args[0], args[1]
        args = args[2:]
        if k == "--band":
            band = R.known("band", v, R.BANDS)[0]
        elif k == "--scenes":
            scenes = R.scenes_of(v, exam=False)
        elif k == "--seeds":
            seeds = [int(x) for x in v.split(",")]
        elif k == "--ref":
            use_ref = v == "1"
        elif k == "--stalls":
            stalls = v == "1"
        else:
            raise SystemExit(__doc__)
    if not args:
        raise SystemExit(__doc__)
    root = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
    if stalls:
        if not scenes:
            raise SystemExit("--stalls needs --scenes")
        for lab in args:
            score_stalls(root, lab, scenes, band)
        return
    ALL = {}
    for lab in args:
        d = os.path.join(root, lab)
        err, dist, nstop, coarse = {}, {}, [], set()
        nfile = 0
        for f in sorted(os.listdir(d)):
            if f"_{band}_s" not in f or not f.endswith(".npz"):
                continue
            sc, sd = f.split(f"_{band}_s")[0], int(f.split(f"_{band}_s")[1].split(".")[0])
            if (scenes and sc not in scenes) or (seeds is not None and sd not in seeds):
                continue
            z = np.load(os.path.join(d, f), allow_pickle=True)
            nfile += 1
            pre = "ref_" if use_ref else "est_"
            for name, key, _ in ROWS:
                fine = key.replace("est_", "ref_")
                if use_ref and key in z.files and fine not in z.files:
                    coarse.add(name)
                key = fine if use_ref and fine in z.files else key
                if key in z.files:
                    err.setdefault(name, {}).setdefault(sc, []).append(np.linalg.norm(z[key] - z["cams"], axis=1))
            if f"est_pair_{STOP_MAX}" in z.files:
                # stop rule on the grid estimates; the score uses the fine estimate of the stopping step when asked
                E_ = [z[f"est_pair_{k}"].astype(np.float64) for k in range(STOP_MAX + 1)]
                kst = np.full(len(z["cams"]), STOP_MAX)
                for k in range(STOP_MAX, STOP_MIN - 1, -1):
                    kst[np.linalg.norm(E_[k] - E_[k - 1], axis=1) <= STOP_MOVE] = k
                fin = np.stack([z[f"{pre}pair_{k}"] if f"{pre}pair_{k}" in z.files else z[f"est_pair_{k}"]
                                for k in range(STOP_MAX + 1)], axis=0)[kst, np.arange(len(kst))]
                err.setdefault("pair+stop", {}).setdefault(sc, []).append(np.linalg.norm(fin - z["cams"], axis=1))
                nstop.append(2 + kst)
            for k in z.files:
                if k.startswith("dist_"):
                    dist.setdefault(k[5:], []).append(z[k])
        if not err:
            raise SystemExit(f"no result file *_{band}_s*.npz of the wanted rooms and seeds in {d}")
        if coarse:
            print(f"note: {lab}: no fine estimate for {', '.join(sorted(coarse))}; the grid estimate is scored there")
        rooms = sorted(next(iter(err.values())))
        ALL[lab] = err
        kinds = sorted({R.KIND[sc] for sc in rooms})
        print(f"### {lab}  {band}  rooms {len(rooms)}  files {nfile}  {'fine local grid' if use_ref else 'grid'}   [simulation]")
        print("  rule      spots | 3D<=0.2  0.3  0.5  1.0 m | mean  med  p90  p95 | " + " ".join(f"{k[:8]:>8s}" for k in kinds)
              + " | worst room")
        for name, key, n in ROWS:
            if name not in err:
                continue
            rr = [sc for sc in rooms if sc in err[name]]          # a room with fewer spots has no first6
            per = {sc: np.concatenate(err[name][sc]) for sc in rr}
            a = np.concatenate(list(per.values()))
            kk = " ".join((f"{100 * np.mean(np.concatenate([per[sc] for sc in rr if R.KIND[sc] == k]) <= 0.5):8.1f}"
                           if any(R.KIND[sc] == k for sc in rr) else "       -") for k in kinds)
            w = min(rr, key=lambda sc: np.mean(per[sc] <= 0.5))
            name = name + ("*" if len(rr) < len(rooms) else "")
            n = f"{np.mean(np.concatenate(nstop)):.2f}" if n == -1 else n
            print(f"  {name:9s} {n if n else '6-9':>5} | {100 * np.mean(a <= 0.2):6.1f} {100 * np.mean(a <= 0.3):5.1f} "
                  f"{100 * np.mean(a <= 0.5):5.1f} {100 * np.mean(a <= 1.0):5.1f}   | {a.mean():.2f} {np.median(a):.2f} "
                  f"{np.percentile(a, 90):.2f} {np.percentile(a, 95):.2f} | {kk} | {w} {100 * np.mean(per[w] <= 0.5):.0f}")
        for a_, b_ in PAIRS:
            if a_ in err and b_ in err:
                out = []
                for thr in (0.5, 0.3):
                    rr = [sc for sc in rooms if sc in err[a_] and sc in err[b_]]
                    dd = [100 * (np.mean(np.concatenate(err[a_][sc]) <= thr) - np.mean(np.concatenate(err[b_][sc]) <= thr))
                          for sc in rr]
                    m, lo, hi = boot(dd)
                    out.append(f"{thr} m {m:+5.1f} %p [{lo:+5.1f},{hi:+5.1f}] rooms+ {int(np.sum(np.array(dd) > 0))}/{len(rr)}")
                print(f"  paired {a_:7s} - {b_:7s}: " + " | ".join(out))
        if dist:
            print("  true distance of the chosen close spot (median m): "
                  + "  ".join(f"{k} {np.median(np.concatenate(v)):.2f}" for k, v in sorted(dist.items())))

    labs = list(ALL)
    for other in labs[1:]:                      # first label minus each other label, same rule, paired by room
        print(f"## {labs[0]} minus {other} (paired room bootstrap 95 %)")
        for name in ("four", "pair+2", "pair+3", "pair+4", "pair+stop"):
            if name in ALL[labs[0]] and name in ALL[other]:
                rooms = sorted(set(ALL[labs[0]][name]) & set(ALL[other][name]))
                out = []
                for thr in (0.5, 0.3, 0.2):
                    dd = [100 * (np.mean(np.concatenate(ALL[labs[0]][name][sc]) <= thr)
                                 - np.mean(np.concatenate(ALL[other][name][sc]) <= thr)) for sc in rooms]
                    m, lo, hi = boot(dd)
                    out.append(f"{thr} m {m:+5.1f} [{lo:+5.1f},{hi:+5.1f}] {int(np.sum(np.array(dd) > 0))}/{len(rooms)}")
                print(f"  {name:9s}: " + " | ".join(out))


if __name__ == "__main__":
    if len(sys.argv) < 2 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
