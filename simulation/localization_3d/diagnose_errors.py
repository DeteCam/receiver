"""Where does the 3-D position error come from?  Four breakdowns of saved runs, one command each.   [simulation]

  height     share of cameras within 0.5 m (3-D) by camera height class, four spots and pair + 2 close spots
             diagnose_errors.py height <scene,scene> <tag/cfg> [...]
  elevation  two runs of the same rooms (A minus B) split by camera height and by the lowest elevation of the close spots
             diagnose_errors.py elevation <tag/cfg A> <tag/cfg B> [scene,scene] [band]
  causes     runs of run_room_localization.py split by properties of the traced links, which only the simulation knows:
             how many of the four spots have a usable direct path, in which polarisation, how the camera is concealed,
             how high it sits, how far the nearest spot is.  The links are those of the rooms without people (variant nop)
             diagnose_errors.py causes [--band 2g4] [--group four] [--key est] <label>=<tag>/<cfg> [...]
  direction  azimuth, elevation and 3-D angle error of the fused estimate seen from the spot measured last
             (pair+K from the K-th close spot, four from the fourth hand-placed spot; runs of run_move_closer.py)
             diagnose_errors.py direction [--band 2g4] [--scenes a,b] [--ref 1] <tag>/<cfg> [...]

est_... = peak of the grid map, ref_... = fine grid round it; height uses ref_ where a run has it.
Results are read from OUT_ROOT (default simulation/results3d), traced links from DATA_ROOT (default simulation/data_real).
"""
import glob
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402

C0 = 299792458.0
OUT_ROOT = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
_links = {}


def stop_if_empty(found, what):
    if not found:
        raise SystemExit(f"no result files for {what} under {OUT_ROOT}")


def within(z, key, thr=0.5):
    return np.linalg.norm(z[key] - z["cams"], axis=1) <= thr


# ---- height ----------------------------------------------------------------------------------------------------
def height(args):
    scenes = R.scenes_of(args[0], exam=False)
    print("3D<=0.5 m % by camera height [simulation]   (n) four | pair+2 | median height error of ceiling cameras, pair+2 (m)")
    for lab in args[1:]:
        acc = {}
        for sc in scenes:
            for f in sorted(glob.glob(os.path.join(OUT_ROOT, lab, f"{sc}_2g4_s*.npz"))):
                z = np.load(f, allow_pickle=True)
                cams, room_h = z["cams"], float(z["dims"][2])
                k2 = "ref_pair_2" if "ref_pair_2" in z.files else "est_pair_2"
                k4 = "ref_four" if "ref_four" in z.files else "est_four"
                e4, e2 = within(z, k4), within(z, k2)
                dz = np.abs(z[k2][:, 2] - cams[:, 2])
                for i in range(len(cams)):
                    h = cams[i, 2]
                    c = "ceiling" if h >= room_h - 0.15 else ("high" if h >= 1.7 else ("mid" if h >= 1.0 else "low"))
                    acc.setdefault(c, []).append((e4[i], e2[i], dz[i]))
        stop_if_empty(acc, f"{lab} ({', '.join(scenes)}, 2g4)")
        s = f"  {lab:26s}"
        for c in ("ceiling", "high", "mid", "low"):
            a = np.array(acc.get(c, [(np.nan, np.nan, np.nan)]), float)
            s += f" | {c} ({len(acc.get(c, []))}) {100 * a[:, 0].mean():5.1f} {100 * a[:, 1].mean():5.1f}"
        a = np.array(acc.get("ceiling", [(np.nan,) * 3]), float)
        print(s + f" | {np.median(a[:, 2]):.2f}")


# ---- elevation -------------------------------------------------------------------------------------------------
def elevation(args):
    a, b = args[0], args[1]
    scenes = R.scenes_of(args[2]) if len(args) > 2 else None
    band = R.known("band", args[3] if len(args) > 3 else "2g4", R.BANDS)[0]
    rows, alone = {}, []

    def add(key, cfg, ok):
        rows.setdefault(key, {}).setdefault(cfg, []).append(ok)

    for fa in sorted(glob.glob(os.path.join(OUT_ROOT, a, f"*_{band}_s*.npz"))):
        fb = os.path.join(OUT_ROOT, b, os.path.basename(fa))
        if scenes and os.path.basename(fa).split(f"_{band}_")[0] not in scenes:
            continue
        if not os.path.exists(fb):
            alone.append(os.path.basename(fa))
            continue
        for cfg, f in (("A", fa), ("B", fb)):
            z = np.load(f, allow_pickle=True)
            cams, dn = z["cams"], z["dense_nodes"]
            band_of = lambda h: "z<1.0" if h < 1.0 else ("z 1.0-1.7" if h < 1.7 else "z>=1.7")  # noqa: E731
            e4 = within(z, "est_four")
            for i in range(len(cams)):
                add(f"four  cam {band_of(cams[i, 2])}", cfg, e4[i])
            if "est_pair_2" not in z.files:
                continue
            e2 = within(z, "est_pair_2")
            els = []
            for k in (1, 2):
                d = cams - dn[z[f"spot_pair_{k}"]]
                els.append(np.degrees(np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1]))))
            el = np.minimum(els[0], els[1])
            for i in range(len(cams)):
                add("pair+2 lowest elev " + ("< -20" if el[i] < -20 else ("-20..+20" if el[i] < 20 else "> +20")), cfg, e2[i])
                add(f"pair+2 cam {band_of(cams[i, 2])}", cfg, e2[i])
    stop_if_empty(rows, f"both {a} and {b}")
    if alone:
        print(f"note: only in A, left out: {', '.join(alone)}")
    print(f"{a} (A) vs {b} (B)   3D<=0.5 m %   [simulation]")
    for k in sorted(rows):
        va, vb = rows[k].get("A", []), rows[k].get("B", [])
        print(f"  {k:30s} n={len(va):4d}/{len(vb):4d}  A {100 * np.mean(va):5.1f}  B {100 * np.mean(vb):5.1f}  "
              f"diff {100 * (np.mean(va) - np.mean(vb)):+5.1f}")


# ---- causes --------------------------------------------------------------------------------------------------
def link_stats(sc, band, seed, variant="nop"):
    """per (camera, spot): direct-path power in each polarisation and the power of everything else"""
    k = (sc, band, seed, variant)
    if k not in _links:
        D = np.load(os.path.join(DATA_ROOT, variant, f"{sc}_{band}_s{seed}.npy"), allow_pickle=True).item()
        a, tau = D["paths"]["a"], D["paths"]["tau"]
        cams, nodes = np.asarray(D["cams"]), np.asarray(D["nodes"])
        d = np.linalg.norm(cams[:, None, :] - nodes[None, :, :], axis=2)
        pv, ph = np.abs(a[:, :, 0]) ** 2, np.abs(a[:, :, 1]) ** 2
        los = (np.abs(tau - d[:, :, None] / C0) < 0.08e-9) & ((pv + ph) > 1e-24)
        lv, lh = (pv * los).sum(-1), (ph * los).sum(-1)
        ov, oh = pv.sum(-1) - lv, ph.sum(-1) - lh
        _links[k] = dict(lv=lv, lh=lh, ov=ov, oh=oh, d=d, conceal=list(D["conceal"]), types=list(D["cam_types"]),
                         cams=cams, nodes=nodes, dims=np.asarray(D["dims"]))
    return _links[k]


def collect(path, band, group, key):
    d = path if os.path.isabs(path) else os.path.join(OUT_ROOT, path)
    rows = []
    for fp in sorted(glob.glob(os.path.join(d, f"*_{band}_s*.npz"))):
        z = np.load(fp, allow_pickle=True)
        sc, seed = str(z["scene"]), int(z["seed"])
        L = link_stats(sc, band, seed)
        four = list(R.COMBO[sc]["four"])
        kk = f"{key}_{group}"
        R.known(f"estimate in {os.path.basename(fp)}", kk, [k for k in z.files if k.startswith(("est_", "ref_"))])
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


def causes(args):
    args = list(args)
    band, group, key = "2g4", "four", "est"
    items = []
    while args:
        a = args.pop(0)
        if a == "--band":
            band = R.known("band", args.pop(0), R.BANDS)[0]
        elif a == "--group":
            group = args.pop(0)
        elif a == "--key":
            key = R.known("estimate key", args.pop(0), ("est", "ref"))[0]
        elif a.startswith("--") or "=" not in a:
            raise SystemExit(f"cannot read {a!r}\n{__doc__}")
        else:
            lab, _, p = a.partition("=")
            items.append((lab, p))
    for lab, p in items:
        rows = collect(p, band, group, key)
        stop_if_empty(rows, f"{lab}={p} ({band})")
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


# ---- direction -----------------------------------------------------------------------------------------------
def ang(v):
    return np.degrees(np.arctan2(v[:, 1], v[:, 0])), np.degrees(np.arctan2(v[:, 2], np.linalg.norm(v[:, :2], axis=1)))


def errs(est, cam, spot):
    a, b = est - spot, cam - spot
    az1, el1 = ang(a)
    az0, el0 = ang(b)
    daz = np.abs((az1 - az0 + 180.0) % 360.0 - 180.0)
    c = np.sum(a * b, axis=1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-9)
    return daz, np.abs(el1 - el0), np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def direction(args):
    band, scenes, use_ref = "2g4", None, False
    while args and args[0].startswith("--"):
        k, v = args[0], args[1]
        args = args[2:]
        if k == "--band":
            band = R.known("band", v, R.BANDS)[0]
        elif k == "--scenes":
            scenes = R.scenes_of(v, exam=False)
        elif k == "--ref":
            use_ref = v == "1"
        else:
            raise SystemExit(f"unknown option {k}\n{__doc__}")
    st = lambda x: f"{np.mean(x):6.2f} {np.median(x):6.2f} {np.percentile(x, 90):6.2f} {np.percentile(x, 95):6.2f}"  # noqa: E731
    for lab in args:
        d = os.path.join(OUT_ROOT, lab)
        acc = {}
        for f in sorted(os.listdir(d)):
            if f"_{band}_s" not in f or not f.endswith(".npz"):
                continue
            sc = f.split(f"_{band}_s")[0]
            if scenes and sc not in scenes:
                continue
            z = np.load(os.path.join(d, f), allow_pickle=True)
            cams = z["cams"].astype(np.float64)
            four = list(R.COMBO[sc]["four"])
            rows = [("four", "est_four", z["nodes"][four[-1]][None, :].repeat(len(cams), 0))]
            for k in (2, 3, 4):
                if f"spot_pair_{k}" in z.files:
                    rows.append((f"pair+{k}", f"est_pair_{k}", z["dense_nodes"][z[f"spot_pair_{k}"]]))
            for name, key, spot in rows:
                key = key.replace("est_", "ref_") if use_ref and key.replace("est_", "ref_") in z.files else key
                acc.setdefault(name, []).append(np.stack(errs(z[key].astype(np.float64), cams, spot.astype(np.float64)), axis=1))
        stop_if_empty(acc, f"{lab} ({band})")
        print(f"### {lab}  {band}  direction error of the fused estimate seen from the last spot (deg): mean / median / "
              f"90 % / 95 %   [simulation]")
        for name, v in acc.items():
            e = np.concatenate(v)
            print(f"  {name:7s} n={len(e):4d} | azimuth {st(e[:, 0])} | elevation {st(e[:, 1])} | 3-D angle {st(e[:, 2])}")


COMMANDS = {"height": height, "elevation": elevation, "causes": causes, "direction": direction}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        raise SystemExit(__doc__)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
