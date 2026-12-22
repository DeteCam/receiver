"""Step 3 of the simulation, scores of run_room_localization.py: position error as a 3-D distance, one-spot azimuth and
elevation errors, paired room bootstrap against a reference configuration (results: simulation/결과_위치_추정.md).   [simulation]

Usage: python3 localization_3d/score_3d_error.py [--band 2g4] [--scenes a,b] [--group four] [--key est|ref] <label>=<tag>/<cfg> ...
Input: <OUT_ROOT, default simulation/results3d>/<tag>/<cfg>/*.npz.  Output: tables on the screen.
The first item is the reference.  est = peak of the grid map, ref = fine grid round it (ENG_REFINE=1); a label may carry
its own: <label>=<tag>/<cfg>@ref
"""
import os
import sys
import glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402

KINDS = ("lodging", "restroom", "locker", "bath", "exam")
OUT_ROOT = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")


def azerr(a, b):
    d = np.degrees(a - b)
    return np.abs((d + 180.0) % 360.0 - 180.0)


def collect(path, band="2g4", scenes=None, key="est"):
    """rows: one per (scene, seed, camera)."""
    d = path if os.path.isabs(path) else os.path.join(OUT_ROOT, path)
    rows, coarse = [], set()
    for fp in sorted(glob.glob(os.path.join(d, f"*_{band}_s*.npz"))):
        z = np.load(fp, allow_pickle=True)
        sc, seed = str(z["scene"]), int(z["seed"])
        if scenes and sc not in scenes:
            continue
        cams, nodes, npos = z["cams"], z["nodes"], z["pos_est"]
        H = float(z["dims"][2])
        four = list(R.COMBO[sc]["four"])
        sp = z["spot_pts"].astype(np.float64)
        groups = [k[4:] for k in z.files if k.startswith("est_")]
        coarse |= {g for g in groups if f"{key}_{g}" not in z.files}
        for r in range(len(cams)):
            cam = cams[r]
            row = dict(sc=sc, kind=R.KIND[sc], seed=seed, cam=r, ceil=bool(cam[2] >= H - 0.30), z=float(cam[2]))
            for g in groups:
                k = f"{key}_{g}" if f"{key}_{g}" in z.files else f"est_{g}"
                pt = z[k][r].astype(np.float64)
                row[f"e3_{g}"] = float(np.linalg.norm(pt - cam))
                row[f"e2_{g}"] = float(np.linalg.norm(pt[:2] - cam[:2]))
                row[f"ez_{g}"] = float(abs(pt[2] - cam[2]))
            v = sp[r][four] - npos[four]
            vt = cam[None] - nodes[four]
            row["az"] = azerr(np.arctan2(v[:, 1], v[:, 0]), np.arctan2(vt[:, 1], vt[:, 0])).tolist()
            row["el"] = np.abs(np.degrees(np.arctan2(v[:, 2], np.hypot(v[:, 0], v[:, 1]))
                                          - np.arctan2(vt[:, 2], np.hypot(vt[:, 0], vt[:, 1])))).tolist()
            ca = np.sum(v * vt, axis=1) / (np.linalg.norm(v, axis=1) * np.linalg.norm(vt, axis=1) + 1e-12)
            row["ang"] = np.degrees(np.arccos(np.clip(ca, -1.0, 1.0))).tolist()       # 3-D angle between the two directions
            rows.append(row)
    if not rows:
        raise SystemExit(f"no result file *_{band}_s*.npz of the wanted rooms in {d}")
    if coarse:
        print(f"note: {path}: no {key}_ estimate for {', '.join(sorted(coarse))}; the grid estimate est_ is scored there")
    return rows


def st(e):
    e = np.asarray(e, dtype=np.float64)
    return f"{e.mean():6.2f} {np.median(e):6.2f} {np.percentile(e, 90):6.2f} {np.percentile(e, 95):6.2f}" if len(e) else "   n=0"


def pct(m):
    m = np.asarray(m, bool)
    return f"{100 * m.mean():5.1f}" if len(m) else "  -  "


def boot_diff(rows_a, rows_b, key, thr=0.5, n=2000, seed=0):
    """paired difference (a - b) of the share within thr, rooms resampled; returns mean, lo, hi (%p), n cameras"""
    ka = {(r["sc"], r["seed"], r["cam"]): r[key] <= thr for r in rows_a if key in r}
    kb = {(r["sc"], r["seed"], r["cam"]): r[key] <= thr for r in rows_b if key in r}
    common = sorted(set(ka) & set(kb))
    if not common:
        return float("nan"), float("nan"), float("nan"), 0
    rooms = sorted({c[0] for c in common})
    by = {s: np.array([float(ka[c]) - float(kb[c]) for c in common if c[0] == s]) for s in rooms}
    mean = float(np.mean(np.concatenate([by[s] for s in rooms])))
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(rooms), len(rooms))
        bs.append(np.mean(np.concatenate([by[rooms[j]] for j in pick])))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return 100 * mean, 100 * lo, 100 * hi, len(common)


def report(label, rows, groups=("four", "mix4", "all")):
    print(f"\n### {label}   n={len(rows)} cameras, {len({r['sc'] for r in rows})} rooms   [simulation]")
    if not rows:
        return
    for g in groups:
        if f"e3_{g}" not in rows[0]:
            continue
        e3 = np.array([r[f"e3_{g}"] for r in rows]); e2 = np.array([r[f"e2_{g}"] for r in rows]); ez = np.array([r[f"ez_{g}"] for r in rows])
        kinds = "  ".join(f"{k} {pct([r[f'e3_{g}'] <= 0.5 for r in rows if r['kind'] == k])}" for k in KINDS
                          if any(r["kind"] == k for r in rows))
        print(f"  {g:6s} 3D within 0.2/0.3/0.5/1.0 m {pct(e3 <= 0.2)} {pct(e3 <= 0.3)} {pct(e3 <= 0.5)} {pct(e3 <= 1.0)} % (plane 0.5 m {pct(e2 <= 0.5)} %)"
              f" | 3D err mean/med/p90/p95 {st(e3)} | height {st(ez)} | {kinds}")
    rooms = sorted({r["sc"] for r in rows})
    per_room = {s: np.mean([r["e3_four"] <= 0.5 for r in rows if r["sc"] == s]) for s in rooms}
    worst = min(rooms, key=lambda s: per_room[s])
    print(f"  worst room (four, 3D 0.5 m): {worst} {100 * per_room[worst]:.1f} %;  per seed: "
          + " ".join(f"s{s} {pct([r['e3_four'] <= 0.5 for r in rows if r['seed'] == s])}" for s in sorted({r['seed'] for r in rows})))
    print("  per room (four, 3D 0.5 m): " + "  ".join(f"{s} {100 * per_room[s]:.0f}" for s in rooms))
    c = np.array([r["ceil"] for r in rows])
    print(f"  ceiling cams {int(c.sum())}: four 3D 0.5 m {pct([r['e3_four'] <= 0.5 for r in rows if r['ceil']])} % | others {pct([r['e3_four'] <= 0.5 for r in rows if not r['ceil']])} %")
    az = np.concatenate([r["az"] for r in rows]); el = np.concatenate([r["el"] for r in rows]); an = np.concatenate([r["ang"] for r in rows])
    print(f"  one spot: azimuth err (deg) mean/med/p90/p95 {st(az)} | elevation err {st(el)} | 3-D direction err {st(an)}")


def main():
    args = sys.argv[1:]
    band, scenes, group, key = "2g4", None, "four", "est"
    items = []
    while args:
        a = args.pop(0)
        if a == "--band":
            band = R.known("band", args.pop(0), R.BANDS)[0]
        elif a == "--scenes":
            scenes = R.scenes_of(args.pop(0))
        elif a == "--group":
            group = args.pop(0)
        elif a == "--key":
            key = args.pop(0)
        elif a.startswith("--") or "=" not in a:
            raise SystemExit(f"cannot read {a!r}\n{__doc__}")
        else:
            lab, _, rest = a.partition("=")
            p, _, k = rest.partition("@")
            items.append((lab, p, k or key))
    if not items:
        raise SystemExit(__doc__)
    R.known("estimate key", [k for _, _, k in items], ("est", "ref"))
    data = {lab: collect(p, band, scenes, k) for lab, p, k in items}
    for lab, rows in data.items():
        R.known(f"--group for {lab}", group, [k[3:] for k in rows[0] if k.startswith("e3_")])
    for lab, rows in data.items():
        report(lab, rows)
    ref = items[0][0]
    az_ref = np.mean(np.concatenate([r["az"] for r in data[ref]]))
    print(f"\n## paired difference vs {ref} (group {group}), room bootstrap 95 %: 3D within 0.5 m | within 0.3 m | one-spot azimuth mean")
    for lab, rows in data.items():
        if lab == ref:
            continue
        m, lo, hi, n = boot_diff(rows, data[ref], f"e3_{group}")
        m3, lo3, hi3, _ = boot_diff(rows, data[ref], f"e3_{group}", thr=0.3)
        azm = np.mean(np.concatenate([r["az"] for r in rows]))
        print(f"  {lab:10s} {m:+5.1f} %p [{lo:+5.1f}, {hi:+5.1f}] | {m3:+5.1f} %p [{lo3:+5.1f}, {hi3:+5.1f}] n={n} | azimuth {azm:5.2f} vs {az_ref:5.2f} ({100 * (azm / az_ref - 1):+5.1f} %)")


if __name__ == "__main__":
    if len(sys.argv) < 2 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
