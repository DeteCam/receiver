"""Where does the 3-D error come from?  Breaks the cameras of one or more run_room_localization.py runs down by properties of the
ray-traced links (which only the simulation knows): how many of the four spots have a usable direct path, in which
polarisation, how the camera is concealed, how high it sits.  (plan simulation/계획_2026-12-01_3차원_최선_구조.md, section 9)
[simulation]

Usage: python3 localization_3d/diagnose_error_sources.py [--band 2g4] [--group four] [--key est] <label>=<tag>/<cfg> ...
"""
import os
import sys
import glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402

C0 = 299792458.0
OUT_ROOT = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
_cache = {}


def link_stats(sc, band, seed, variant="nop"):
    """per (camera, spot): direct-path power in each polarisation and the power of everything else"""
    k = (sc, band, seed, variant)
    if k not in _cache:
        D = np.load(os.path.join(DATA_ROOT, variant, f"{sc}_{band}_s{seed}.npy"), allow_pickle=True).item()
        a, tau = D["paths"]["a"], D["paths"]["tau"]
        cams, nodes = np.asarray(D["cams"]), np.asarray(D["nodes"])
        d = np.linalg.norm(cams[:, None, :] - nodes[None, :, :], axis=2)
        pv, ph = np.abs(a[:, :, 0]) ** 2, np.abs(a[:, :, 1]) ** 2
        los = (np.abs(tau - d[:, :, None] / C0) < 0.08e-9) & ((pv + ph) > 1e-24)
        lv, lh = (pv * los).sum(-1), (ph * los).sum(-1)
        ov, oh = pv.sum(-1) - lv, ph.sum(-1) - lh
        _cache[k] = dict(lv=lv, lh=lh, ov=ov, oh=oh, d=d, conceal=list(D["conceal"]), types=list(D["cam_types"]),
                         cams=cams, nodes=nodes, dims=np.asarray(D["dims"]))
    return _cache[k]


def collect(path, band, group, key):
    d = path if os.path.isabs(path) else os.path.join(OUT_ROOT, path)
    rows = []
    for fp in sorted(glob.glob(os.path.join(d, f"*_{band}_s*.npz"))):
        z = np.load(fp, allow_pickle=True)
        sc, seed = str(z["scene"]), int(z["seed"])
        L = link_stats(sc, band, seed)
        four = list(R.COMBO[sc]["four"])
        kk = f"{key}_{group}" if f"{key}_{group}" in z.files else f"est_{group}"
        est = z[kk].astype(np.float64)
        cams = z["cams"]
        kv = L["lv"] / (L["ov"] + 1e-30)                    # direct / rest, vertical polarisation
        kh = L["lh"] / (L["oh"] + 1e-30)
        kb = (L["lv"] + L["lh"]) / (L["ov"] + L["oh"] + 1e-30)
        for r in range(len(cams)):
            e = est[r] - cams[r]
            gv = int(np.sum(kv[r, four] > 0.5))             # spots whose vertical-pol direct path is above -3 dB
            gb = int(np.sum(np.maximum(kv[r, four], kh[r, four]) > 0.5))
            has = int(np.sum((L["lv"][r, four] + L["lh"][r, four]) > 0))
            rows.append(dict(sc=sc, seed=seed, cam=r, kind=R.KIND[sc], e3=float(np.linalg.norm(e)),
                             e2=float(np.linalg.norm(e[:2])), ez=float(abs(e[2])), gv=gv, gb=gb, has=has,
                             conceal=L["conceal"][r], ctype=L["types"][r], z=float(cams[r][2]),
                             zrel=float(cams[r][2] / L["dims"][2]), dmin=float(L["d"][r, four].min())))
    return rows


def tab(rows, keyf, title, order=None):
    groups = {}
    for r in rows:
        groups.setdefault(keyf(r), []).append(r)
    print(f"  -- {title}")
    for g in (order or sorted(groups)):
        if g not in groups:
            continue
        v = groups[g]
        e = np.array([q["e3"] for q in v])
        print(f"     {str(g):22s} n={len(v):4d} ({100 * len(v) / len(rows):4.1f} %)  3D<=0.3 {100 * np.mean(e <= 0.3):5.1f}  <=0.5 {100 * np.mean(e <= 0.5):5.1f}"
              f"  <=1.0 {100 * np.mean(e <= 1.0):5.1f} %  median {np.median(e):.2f} m | plane<=0.5 {100 * np.mean([q['e2'] <= 0.5 for q in v]):5.1f}"
              f"  height<=0.3 {100 * np.mean([q['ez'] <= 0.3 for q in v]):5.1f} %")


def main():
    args = sys.argv[1:]
    band, group, key = "2g4", "four", "est"
    items = []
    while args:
        a = args.pop(0)
        if a == "--band":
            band = args.pop(0)
        elif a == "--group":
            group = args.pop(0)
        elif a == "--key":
            key = args.pop(0)
        else:
            lab, _, p = a.partition("=")
            items.append((lab, p))
    for lab, p in items:
        rows = collect(p, band, group, key)
        if not rows:
            print(f"\n### {lab}: no data")
            continue
        e = np.array([r["e3"] for r in rows])
        print(f"\n### {lab}  group {group}  n={len(rows)}  3D<=0.5 {100 * np.mean(e <= 0.5):.1f} %  median {np.median(e):.2f} m   [simulation]")
        tab(rows, lambda r: r["has"], "spots (of the four) where a direct path exists at all")
        tab(rows, lambda r: r["gv"], "spots whose VERTICAL-pol direct path is above -3 dB of the rest")
        tab(rows, lambda r: r["gb"], "spots whose direct path is above -3 dB in the better polarisation")
        tab(rows, lambda r: f"V{r['gv']} / best{r['gb']}", "vertical-only count / better-polarisation count")
        tab(rows, lambda r: r["conceal"], "concealment", order=("open", "case", "glass"))
        tab(rows, lambda r: "ceiling" if r["zrel"] > 0.9 else ("high" if r["zrel"] > 0.6 else ("mid" if r["zrel"] > 0.3 else "low")),
            "camera height", order=("ceiling", "high", "mid", "low"))
        tab(rows, lambda r: "<1 m" if r["dmin"] < 1 else ("1-2 m" if r["dmin"] < 2 else ">2 m"), "distance to the nearest of the four spots",
            order=("<1 m", "1-2 m", ">2 m"))
        tab(rows, lambda r: r["kind"], "kind of room")
        # error split of the misses: mostly horizontal, mostly vertical, or both
        miss = [r for r in rows if r["e3"] > 0.5]
        if miss:
            hz = np.mean([r["e2"] > 0.5 for r in miss])
            vt = np.mean([r["ez"] > 0.5 for r in miss])
            both = np.mean([(r["e2"] <= 0.5) and (r["ez"] <= 0.5) for r in miss])
            print(f"  -- misses (3D > 0.5 m, n={len(miss)}): plane error alone > 0.5 m in {100 * hz:.0f} %, height error alone > 0.5 m in {100 * vt:.0f} %,"
                  f" neither alone (only the sum) in {100 * both:.0f} %")


if __name__ == "__main__":
    main()
