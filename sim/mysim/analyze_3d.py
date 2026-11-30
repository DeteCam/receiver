"""plan sim/plan_20261130_3d_heads.md: heads and procedures compared in 3D (stored maps).  [simulation]
Usage: python3 mysim/analyze_3d.py <label>=<pkl>:<cfg>:<nod|one|flip> ...   (the first item is the reference P0)
For the nod reference, the adaptive nod P0A is derived from the same maps (pose-0 map spread > 13.87 deg -> add the
two nod looks)."""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ll_study as S  # noqa: E402
import real_scenes as R  # noqa: E402

THR_SPREAD = 13.87
KINDS = ("lodging", "restroom", "locker")


def mix4(sc):
    c = R.COMBO[sc]
    out = list(c["pair"]) + list(c["low"])[:2]
    for i in c["four"]:
        if len(out) >= 4:
            break
        if i not in out:
            out.append(i)
    return out[:4]


def spot_maps(LL, r, sc, mode, npos, grid, adaptive=False):
    """per spot: (map, number of looks used, pose-0 spread)"""
    n = len(R.SPOTS[sc])
    out = []
    for i in range(n):
        v = grid - npos[i][None]
        az = np.arctan2(v[:, 1], v[:, 0])
        m0 = LL[r, i]
        sp0 = S.circ_spread(m0, az)
        if mode == "one":
            out.append((m0, 1, sp0))
        elif mode == "flip":     # addition 2: flat + stood up by hand (looks i and n + i), no motor
            out.append((LL[r, i] + LL[r, n + i], 2, sp0))
        elif adaptive and sp0 <= THR_SPREAD:
            out.append((m0, 1, sp0))
        else:
            out.append((LL[r, i] + LL[r, n + i] + LL[r, 2 * n + i], 3, sp0))
    return out


def collect(path, cfg, mode, adaptive=False):
    res = S.load(path if os.path.isabs(path) else os.path.join(S.ROOT, "results", path))
    rows = []
    for key in sorted(res):
        sc, bd, seed = key
        mt, outs = res[key]
        if cfg not in outs or sc in R.EXAM:
            continue
        if os.environ.get("SCENES") and sc not in os.environ["SCENES"].split(","):
            continue
        o = outs[cfg]
        LL = o["ll_all"].astype(np.float32)
        grid = o["grid"].astype(np.float64)
        npos = o["node_pos_est"].astype(np.float64)
        cams, nodes = np.asarray(mt["cams"], float), np.asarray(mt["nodes"], float)
        H = float(mt["dims"][2])
        groups = {"four": list(R.COMBO[sc]["four"]), "mix4": mix4(sc), "all": list(range(len(R.SPOTS[sc])))}
        for r in range(len(cams)):
            cam = cams[r]
            sm = spot_maps(LL, r, sc, mode, npos, grid, adaptive)
            row = dict(sc=sc, kind=R.KIND[sc], seed=seed, cam=r, ceil=bool(cam[2] >= H - 0.30))
            for g, idx in groups.items():
                pt = grid[int(np.argmax(np.sum([sm[i][0] for i in idx], axis=0)))]
                row[f"e3_{g}"] = float(np.linalg.norm(pt - cam))
                row[f"e2_{g}"] = float(np.linalg.norm(pt[:2] - cam[:2]))
                row[f"ez_{g}"] = float(abs(pt[2] - cam[2]))
            az_e, el_e, looks = [], [], []
            for i in groups["four"]:
                p = grid[int(np.argmax(sm[i][0]))]
                v = p - npos[i]
                vt = cam - nodes[i]
                az_e.append(float(S.azerr(np.arctan2(v[1], v[0]), np.arctan2(vt[1], vt[0]))))
                el_e.append(abs(float(np.degrees(np.arctan2(v[2], np.hypot(v[0], v[1])) - np.arctan2(vt[2], np.hypot(vt[0], vt[1]))))))
                looks.append(sm[i][1])
            row["az"], row["el"], row["looks"] = az_e, el_e, looks
            rows.append(row)
    return rows


def st(e):
    e = np.asarray(e, dtype=np.float64)
    return f"{e.mean():6.2f} {np.median(e):6.2f} {np.percentile(e, 90):6.2f} {np.percentile(e, 95):6.2f}" if len(e) else "  n=0"


def pct(m):
    m = np.asarray(m, bool)
    return f"{100 * m.mean():5.1f}" if len(m) else "  -  "


def boot_diff(rows_a, rows_b, key, n=2000, seed=0):
    """paired difference (a - b) of the 'within 0.5 m' indicator, rooms resampled"""
    ka = {(r["sc"], r["seed"], r["cam"]): r[key] <= 0.5 for r in rows_a}
    kb = {(r["sc"], r["seed"], r["cam"]): r[key] <= 0.5 for r in rows_b}
    common = sorted(set(ka) & set(kb))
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


def report(label, rows):
    print(f"\n### {label}   n={len(rows)} cameras   [simulation]")
    for g in ("four", "mix4", "all"):
        e3 = np.array([r[f"e3_{g}"] for r in rows]); e2 = np.array([r[f"e2_{g}"] for r in rows]); ez = np.array([r[f"ez_{g}"] for r in rows])
        kinds = "  ".join(f"{k} {pct([r[f'e3_{g}'] <= 0.5 for r in rows if r['kind'] == k])}" for k in KINDS)
        print(f"  {g:4s} 3D 0.5 m {pct(e3 <= 0.5)} % (plane {pct(e2 <= 0.5)} %) 1 m {pct(e3 <= 1.0)} % | 3D err {st(e3)} | height {st(ez)} | {kinds}")
    rooms = sorted({r["sc"] for r in rows})
    worst = min(rooms, key=lambda s: np.mean([r["e3_four"] <= 0.5 for r in rows if r["sc"] == s]))
    print(f"  worst room (four, 3D 0.5 m): {worst} {pct([r['e3_four'] <= 0.5 for r in rows if r['sc'] == worst])} %;"
          + "  per seed: " + " ".join(f"s{s} {pct([r['e3_four'] <= 0.5 for r in rows if r['seed'] == s])}" for s in sorted({r['seed'] for r in rows})))
    c = np.array([r["ceil"] for r in rows])
    print(f"  ceiling cams {c.sum()}: four 3D 0.5 m {pct([r['e3_four'] <= 0.5 for r in rows if r['ceil']])} % | others {pct([r['e3_four'] <= 0.5 for r in rows if not r['ceil']])} %")
    az = np.concatenate([r["az"] for r in rows]); el = np.concatenate([r["el"] for r in rows]); lk = np.concatenate([r["looks"] for r in rows])
    print(f"  one spot azimuth err (deg) mean median p90 p95 {st(az)} | elevation err {st(el)}")
    print(f"  looks per spot {lk.mean():.2f} (motor moves per spot {np.mean(np.where(lk > 1, 2, 0)):.2f}, nodded spots {100 * np.mean(lk > 1):.1f} %)")


def main():
    items = []
    for a in sys.argv[1:]:
        lab, _, rest = a.partition("=")
        p, cfg, mode = rest.split(":")
        items.append((lab, p, cfg, mode))
    data = {}
    for lab, p, cfg, mode in items:
        data[lab] = collect(p, cfg, mode)
        if mode == "nod":
            data[lab + "A"] = collect(p, cfg, mode, adaptive=True)
    for lab, rows in data.items():
        report(lab, rows)
    ref = items[0][0]
    az_ref = np.mean(np.concatenate([r["az"] for r in data[ref]]))
    print(f"\n## judgement 1 (vs {ref}, group four): 3D 0.5 m paired diff, room bootstrap 95 %; azimuth mean ratio")
    for lab, rows in data.items():
        if lab == ref:
            continue
        m, lo, hi, n = boot_diff(rows, data[ref], "e3_four")
        azm = np.mean(np.concatenate([r["az"] for r in rows]))
        ok = lo > -3.0 and azm <= 1.10 * az_ref
        print(f"  {lab:6s} diff {m:+5.1f} %p [{lo:+5.1f}, {hi:+5.1f}] n={n} | azimuth mean {azm:5.2f} vs {az_ref:5.2f} ({100 * (azm / az_ref - 1):+5.1f} %) -> {'replaces the nod' if ok else 'no'}")
    print("\n## judgement 2 (same head): mix4 - four, 3D 0.5 m paired diff, room bootstrap 95 %")
    for lab, rows in data.items():
        rm = [dict(r, e3_four=r["e3_mix4"]) for r in rows]
        m, lo, hi, n = boot_diff(rm, rows, "e3_four")
        print(f"  {lab:6s} {m:+5.1f} %p [{lo:+5.1f}, {hi:+5.1f}] -> {'helps' if lo > 0 else 'not shown'}")


if __name__ == "__main__":
    main()
