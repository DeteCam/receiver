"""Step 2 of the simulation: 3-D localisation on the realistic rooms.  The unit measures at the hand-placed spots of
every room (walls, furniture tops) and the spot maps are added (results: simulation/결과_위치_추정.md).   [simulation]

Usage: python3 localization_3d/run_room_localization.py <scenes> <cond> <band> <seeds> <cfg,cfg> <tag>
  scenes: A | B | C | D | all (without the exam rooms, see score_exam_room_desks.py) | room names separated by commas
  cond:   design = the error sizes the design assumes, nobody in the room (traced variant nop)
          real2  = the harder "realistic" condition: more pose, calibration and noise error, hardware risks, one operator
                   in the room (variant op1); every number is in signal_model.cond_params and REAL2_KW
          (exam rooms: people at the desks, variant base, in both conditions)
  band:   2g4 | 5g        seeds: 0,1,2
  cfg:    XT40W40r_p2 (the head in use; the names are explained in localization_3d/head_config.py)
Input:  <DATA_ROOT, default simulation/data_real>/<variant>/<scene>_<band>_s<seed>.npy  (raytrace_rooms.py)
Output: <OUT_ROOT, default simulation/results3d>/<tag>/<cfg>/<scene>_<band>_s<seed>.npz  (estimates per spot group,
        per-spot peaks, optional maps); a file that exists is kept.  Next: score_3d_error.py
Environment: NEC_FILES=a.npy,b.npy (antenna tables, later files win)  ENG_RNG=v2|legacy (random streams, signal_model.py)
             ENG_MAPS=1 (keep float16 spot maps)  ENG_REFINE=1 (also a fine grid round the estimate)
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import realistic_rooms as R  # noqa: E402
from antenna_pattern_3d import load_nec  # noqa: E402

PIVOT_H = 0.117   # ring centre above the nod axis (m): box top 89 mm under the ring plane + half the 56 mm box


def nod(base, angles=(20,), h=PIVOT_H):
    """Looks of a nodded head: level, then +a (looks down) and -a.  A nod about the axis under the ring moves the
    ring centre by (h sin a, 0, h (cos a - 1)) in the head frame (about 4 cm at 20 degrees)."""
    out = [(base, 0.0, None)]
    for a in angles:
        t = np.radians(a)
        out += [(f"{base}_t+{a}", 0.0, (h * np.sin(t), 0.0, h * (np.cos(t) - 1.0))),
                (f"{base}_t-{a}", 0.0, (-h * np.sin(t), 0.0, h * (np.cos(t) - 1.0)))]
    return out


# name -> dict(looks=[(table key, yaw offset deg)], est=dict(estimator keywords), est_looks=..., refine=dict(...))
CFG = {}                                                       # filled by localization_3d/head_config.py


def register(name, **kw):
    CFG[name] = kw


def mix4(sc):
    c = R.COMBO[sc]
    out = list(c["pair"]) + list(c["low"])[:2]
    for i in c["four"]:
        if len(out) >= 4:
            break
        if i not in out:
            out.append(i)
    return out[:4]


def groups_of(sc):
    c = R.COMBO[sc]
    n = len(R.SPOTS[sc])
    g = {"pair": list(c["pair"]), "four": list(c["four"]), "mix4": mix4(sc), "all": list(range(n))}
    # "measure more" order fixed before any result: the four-combo spots first, then the remaining spots in list order
    order = list(c["four"]) + [i for i in range(n) if i not in c["four"]]
    for k in (2, 3, 5, 6):
        if k <= n:
            g[f"first{k}"] = order[:k]
    return g


def run_one(path, nec, name, cond_name, out_dir, rng_mode, keep_maps, cache):
    cfg = CFG[name]
    sc = E.Scene(path)
    cond = E.cond_params(cond_name, sc.band, exam=sc.scene_id in R.EXAM)
    if cfg.get("cond"):
        cond.update(cfg["cond"])
    est_kw = dict(cfg.get("est") or {})
    t0 = time.time()
    res = E.eval_maps(sc, nec, cfg["looks"], cond, est_kw=est_kw, rng_mode=rng_mode, est_looks=cfg.get("est_looks"),
                      pats_x=cache.setdefault("px", {}), pats_np=cache.setdefault("pn", {}))
    grid, sl = res["grid"], res["spot_ll"]
    out = dict(cams=sc.cams, nodes=sc.nodes, pos_est=res["pos_est"], dims=sc.dims, dims_est=res["dims_est"],
               grid=grid.astype(np.float32), scene=sc.scene_id, band=sc.band, seed=sc.seed, cfg=name,
               los=np.stack([s[:, :, 0] for s in res["X"][1]], axis=0))
    gx = E.xp.asarray(grid)
    out["spot_pts"] = E.to_np(gx[E.xp.argmax(sl, axis=2)]).astype(np.float32)          # (n_cam, n_spot, 3)
    groups = groups_of(sc.scene_id)
    for g, idx in groups.items():
        f = sl[:, E.xp.asarray(idx)].sum(axis=1)
        out[f"est_{g}"] = E.to_np(gx[E.xp.argmax(f, axis=1)]).astype(np.float32)
    rf = cfg.get("refine") or (dict(groups=("four", "all"), half=0.25, step=0.05)
                                if R.flag("ENG_REFINE") else None)
    if rf:
        for g in rf.get("groups", ("four", "all")):
            out[f"ref_{g}"] = E.refine(sc, nec, cfg["looks"], cond, est_kw, res, groups[g], out[f"est_{g}"].astype(np.float64),
                                       half=rf.get("half", 0.30), step=rf.get("step", 0.06), est_looks=cfg.get("est_looks"),
                                       pats_x=cache["px"]).astype(np.float32)
    if keep_maps:
        out["spot_ll"] = np.maximum(E.to_np(sl), -6.0e4).astype(np.float16)
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(out_dir, f"{sc.scene_id}_{sc.band}_s{sc.seed}.npz")
    np.savez(fp + ".tmp.npz", **out)
    os.replace(fp + ".tmp.npz", fp)
    e3 = np.linalg.norm(out["est_four"] - sc.cams, axis=1)
    del res, sl
    E.free_gpu()
    return time.time() - t0, float(np.mean(e3 <= 0.5)), float(np.median(e3))


def stop_if_missing(files, how):
    """Every input file has to be there before the first result is computed: a skipped room would change the mean."""
    lost = sorted({f for f in files if not os.path.exists(f)})
    if lost:
        raise SystemExit("missing input files (" + how + "):\n  " + "\n  ".join(lost))


def main():
    which, cond, band, seeds, names, tag = sys.argv[1:7]
    scenes = R.scenes_of(which, exam=False)
    R.known("condition", cond, E.CONDITIONS)
    R.known("band", band, R.BANDS)
    seeds = [int(s) for s in seeds.split(",")]
    rng_mode = R.known("ENG_RNG", os.environ.get("ENG_RNG", "v2"), E.RNG_MODES)[0]
    keep = R.flag("ENG_MAPS")
    data_root = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
    out_root = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
    import head_config  # registers the heads (into the module copy named run_room_localization when run as a script)
    CFG.update(head_config.X.CFG)
    names = R.known("head configuration", names.split(","), CFG)
    jobs = []
    for name in names:
        for sc in scenes:
            for s in seeds:
                var = "base" if sc in R.EXAM else ("nop" if cond == "design" else "op1")
                od = os.path.join(out_root, tag, name)
                if os.path.exists(os.path.join(od, f"{sc}_{band}_s{s}.npz")):
                    print("kept (exists)", os.path.join(od, f"{sc}_{band}_s{s}.npz"), flush=True)
                    continue
                jobs.append((name, sc, s, os.path.join(data_root, var, f"{sc}_{band}_s{s}.npy"), od))
    stop_if_missing([j[3] for j in jobs], "make them with raytrace_rooms.py")
    nec = load_nec()
    cache = {}
    for name, sc, s, fp, od in jobs:
        dt, p05, med = run_one(fp, nec, name, cond, od, rng_mode, keep, cache)
        print(f"[{dt:6.1f}s] {name:14s} {sc:13s} {band} s{s} | four 3D<=0.5 m {100 * p05:5.1f} %  median {med:.2f} m", flush=True)
    print("EXP3D_DONE", which, cond, band, seeds, names, tag, rng_mode, "gpu" if E.GPU else "numpy", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 7 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
