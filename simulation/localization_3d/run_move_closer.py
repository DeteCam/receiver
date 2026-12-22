"""Step 2b of the simulation, the close measurement ('move closer and measure again'): after a rough estimate from the
hand-placed spots, the unit is put near the estimated position (dense grid of candidate spots,
raytrace_dense_spots.py) and the maps are added.  [simulation]
The rule for the next spot was fixed before any result.  Results: simulation/결과_위치_추정.md

Usage: python3 localization_3d/run_move_closer.py <scenes> <design|real2> <band> <seeds> <cfg,cfg> <tag>
  scenes: A | B | C | D | all (without the exam rooms, which have no dense spots) | names; the other arguments are those
  of run_room_localization.py
Input:  <DATA_ROOT>/<variant>/... (raytrace_rooms.py) and <DATA_ROOT>/dense_<variant>/... (raytrace_dense_spots.py);
        variant = nop for design, op1 for real2; the run stops when one of the files is missing
Environment: NEC_FILES, DATA_ROOT, OUT_ROOT, ENG_RNG (default v2)
  HOME_POL    policies <start>:<number of close spots>, default "four:2,pair:2"; start = pair | four | mix4 | all |
              first2..first6 | single (groups of hand-placed spots) | stall (pair + one spot inside every stall)
  HOME_REFINE=1     also a fine grid round the estimate (ref_... in the output)
  HOME_SEE=1        spots from which the estimated point can be seen come first; needs HOME_BOXES, the object boxes
                    under DATA_ROOT (make_object_boxes.py): boxes_nop_nocam.npy leaves out the boxes that hide the
                    camera, the default boxes_nop.npy still has them
  HOME_DENSE_VAR    room variant to use instead (nop with real2: hardware risks without the operator)
  HOME_DIST, HOME_HEIGHTS, HOME_POSE, HOME_STALL_H   sensitivity runs, see the constants below
Next spot for a camera whose present estimate is p:
  dense spots 0.5 .. 1.3 m from p in the horizontal plane (not used before by this camera); the height layer nearest
  to p; in that layer the spot whose horizontal distance is nearest to 0.8 m.  From the second close spot on, spots
  seen from p at least 60 deg away from the earlier close spots come first.  Fallbacks: 0.3 .. 2.0 m, then any spot.
  The unit faces p.  Pose errors, noise and calibration errors are those of every other spot.
Output: results3d/<tag>/<cfg>/<scene>_<band>_s<seed>.npz with est_<start>_k (k = 0 .. K close spots), the chosen
  spots, and the same-count baselines est_four / est_first5 / est_first6 / est_all / est_pair / est_mix4."""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers the candidate configurations in X.CFG)

D_BEST = float(os.environ.get("HOME_DIST", "0.8"))          # wanted horizontal distance to the estimate (m)
D_LO, D_HI, SEP_DEG = D_BEST - 0.3, D_BEST + 0.5, 60.0
# sensitivity runs: only these heights of the dense grid / larger pose errors of the stand
HEIGHTS = [float(v) for v in os.environ.get("HOME_HEIGHTS", "").split(",") if v]
POSE = [float(v) for v in os.environ.get("HOME_POSE", "").split(",") if v]   # sig_xy, sig_z, sig_head, sig_tilt
# HOME_SEE=1: spots from which the estimated point can be seen (no object on the straight line, the last 0.3 m
# before the point left out) come first; the boxes are what a person in the room sees, not the hidden camera
SEE = R.flag("HOME_SEE")


# rooms with stalls -- one spot inside every stall (centre, 1.25 m high, facing the back wall) before
# the close spots; policy "stall:K" = pair + one spot per stall + K close spots.  (x0, y0, x1, y1) of every stall and
# the facing yaw; this is what a person in the room sees (doors and partitions), not the camera
STALLS = {
    "restroom_d": ([(4.1, 1.2 + 0.95 * k, 5.6, 1.2 + 0.95 * (k + 1)) for k in range(6)], 0.0),
    "restroom_e": ([(0.0, 2.6, 1.3, 4.4), (1.3, 2.6, 2.6, 4.4)], np.pi / 2),
    "restroom_f": ([(3.1, 1.6 + 0.95 * k, 4.6, 1.6 + 0.95 * (k + 1)) for k in range(4)], 0.0),
    "restroom_g": ([(0.6 + 1.0 * k, 3.1, 1.6 + 1.0 * k, 4.6) for k in range(5)], np.pi / 2),
}
STALL_H = float(os.environ.get("HOME_STALL_H", "1.25"))


def stall_spots(scene_id, nodes):
    """Dense node of every stall: inside the stall (0.1 m margin), at STALL_H, nearest to the stall centre."""
    rects, yaw = STALLS[scene_id]
    out = []
    for k, (x0, y0, x1, y1) in enumerate(rects):
        ins = ((nodes[:, 0] > x0 + 0.1) & (nodes[:, 0] < x1 - 0.1) & (nodes[:, 1] > y0 + 0.1) & (nodes[:, 1] < y1 - 0.1)
               & (np.abs(nodes[:, 2] - STALL_H) < 1e-6))
        if ins.any():
            c = np.nonzero(ins)[0]
            d = np.hypot(nodes[c, 0] - 0.5 * (x0 + x1), nodes[c, 1] - 0.5 * (y0 + y1))
            out.append(int(c[np.argmin(d)]))
        else:
            print(f"warning: {scene_id}: no candidate spot at {STALL_H} m inside stall {k + 1}, it is left out", flush=True)
    return out, yaw


def sees(a, p, lo, hi, exempt=0.3):
    d = p - a
    L = np.linalg.norm(d)
    if L <= exempt or len(lo) == 0:
        return True
    d = d * (L - exempt) / L
    tmin, tmax = np.full(len(lo), -np.inf), np.full(len(lo), np.inf)
    for k in range(3):
        if abs(d[k]) < 1e-12:
            ins = (a[k] >= lo[:, k]) & (a[k] <= hi[:, k])
            tmin = np.maximum(tmin, np.where(ins, -np.inf, np.inf))
            tmax = np.minimum(tmax, np.where(ins, np.inf, -np.inf))
        else:
            t1, t2 = (lo[:, k] - a[k]) / d[k], (hi[:, k] - a[k]) / d[k]
            tmin, tmax = np.maximum(tmin, np.minimum(t1, t2)), np.minimum(tmax, np.maximum(t1, t2))
    return not np.any((tmax >= np.maximum(tmin, 0.0)) & (tmin <= 1.0))


def next_spot(p, nodes, used, prev_close, boxes=None):
    """Index of the next dense spot for the estimate p (3,), and the facing yaw."""
    d = np.linalg.norm(nodes[:, :2] - p[None, :2], axis=1)
    free = np.ones(len(nodes), dtype=bool)
    free[list(used)] = False
    if HEIGHTS:
        free &= np.min(np.abs(nodes[:, 2:3] - np.array(HEIGHTS)[None, :]), axis=1) < 1e-6
    for lo, hi in ((D_LO, D_HI), (min(0.3, D_LO), max(2.0, D_HI + 0.7)), (0.0, 1e9)):
        cand = np.nonzero(free & (d >= lo) & (d <= hi))[0]
        if len(cand):
            break
    if boxes is not None:
        vis = np.array([sees(nodes[c], p, boxes[0], boxes[1]) for c in cand])
        if vis.any():
            cand = cand[vis]
    if len(prev_close):
        b = np.arctan2(nodes[cand, 1] - p[1], nodes[cand, 0] - p[0])
        ok = np.ones(len(cand), dtype=bool)
        for j in prev_close:
            bj = np.arctan2(nodes[j, 1] - p[1], nodes[j, 0] - p[0])
            ok &= np.abs(np.angle(np.exp(1j * (b - bj)))) >= np.radians(SEP_DEG)
        if ok.any():
            cand = cand[ok]
    dz = np.abs(nodes[cand, 2] - p[2])
    cand = cand[dz <= dz.min() + 1e-6]
    j = int(cand[np.argmin(np.abs(d[cand] - D_BEST))])
    return j, float(np.arctan2(p[1] - nodes[j, 1], p[0] - nodes[j, 0]))


def run_one(path, dpath, nec, name, cond_name, out_dir, rng_mode, policies, cache, do_refine):
    cfg = X.CFG[name]
    sc, scd = E.Scene(path), E.Scene(dpath)
    assert np.allclose(sc.cams, scd.cams), "dense file has other cameras"
    cond = E.cond_params(cond_name, sc.band, exam=sc.scene_id in R.EXAM)
    if cfg.get("cond"):
        cond.update(cfg["cond"])
    est_kw = dict(cfg.get("est") or {})
    kw = dict(est_kw=est_kw, rng_mode=rng_mode, est_looks=cfg.get("est_looks"), pats_x=cache.setdefault("px", {}),
              pats_np=cache.setdefault("pn", {}))
    t0 = time.time()
    res = E.eval_maps(sc, nec, cfg["looks"], cond, **kw)
    grid, sl = res["grid"], res["spot_ll"]
    gx = E.xp.asarray(grid)
    nc = sc.n_cam
    ar = np.arange(nc)
    out = dict(cams=sc.cams, nodes=sc.nodes, dense_nodes=scd.nodes, dims=sc.dims, scene=sc.scene_id, band=sc.band,
               seed=sc.seed, cfg=name)
    groups = X.groups_of(sc.scene_id)
    groups["single"] = [R.COMBO[sc.scene_id]["single"]]
    fused = {}
    for g, idx in groups.items():
        fused[g] = sl[:, E.xp.asarray(idx)].sum(axis=1)
        out[f"est_{g}"] = E.to_np(gx[E.xp.argmax(fused[g], axis=1)]).astype(np.float32)
    boxes = None
    if SEE:
        boxes = np.load(os.path.join(os.path.dirname(os.path.dirname(dpath)), os.environ.get("HOME_BOXES", "boxes_nop.npy")),
                        allow_pickle=True).item()[(sc.scene_id, sc.seed)]
    t1 = time.time()
    for start, K in policies:
        base = "pair" if start == "stall" else start
        F = fused[base].copy()
        est = out[f"est_{base}"].astype(np.float64)
        used = [set() for _ in range(nc)]
        close = [[] for _ in range(nc)]
        parts = []
        if start == "stall":                       # one spot inside every stall, the same spots for every camera
            sj, syaw = stall_spots(sc.scene_id, scd.nodes)
            out["stall_nodes"] = np.array(sj, dtype=np.int64)
            for j0 in sj:
                ps = E.pair_scene(scd, np.full(nc, j0, dtype=np.int64), np.full(nc, syaw))
                cc = dict(cond, sig_xy=POSE[0], sig_z=POSE[1], sig_head=POSE[2], sig_tilt=POSE[3]) if POSE else cond
                rk = E.eval_maps(ps, nec, cfg["looks"], cc, grid=grid, **kw)
                F += rk["spot_ll"][E.xp.asarray(ar), E.xp.asarray(ar)]
                parts.append((ps, dict(X=rk["X"], dims_est=rk["dims_est"], pos_est=rk["pos_est"], head_est=rk["head_est"])))
                del rk
                E.free_gpu()
                for r in range(nc):
                    used[r].add(j0)
            est = E.to_np(gx[E.xp.argmax(F, axis=1)]).astype(np.float64)
        out[f"est_{start}_0"] = est.astype(np.float32)
        for k in range(1, K + 1):
            j, yaw = np.zeros(nc, dtype=np.int64), np.zeros(nc)
            for r in range(nc):
                j[r], yaw[r] = next_spot(est[r], scd.nodes, used[r], close[r], boxes)
                used[r].add(int(j[r]))
                close[r].append(int(j[r]))
            ps = E.pair_scene(scd, j, yaw)
            cc = dict(cond, sig_xy=POSE[0], sig_z=POSE[1], sig_head=POSE[2], sig_tilt=POSE[3]) if POSE else cond
            rk = E.eval_maps(ps, nec, cfg["looks"], cc, grid=grid, **kw)
            F += rk["spot_ll"][E.xp.asarray(ar), E.xp.asarray(ar)]
            est = E.to_np(gx[E.xp.argmax(F, axis=1)]).astype(np.float64)
            out[f"est_{start}_{k}"] = est.astype(np.float32)
            out[f"spot_{start}_{k}"] = j
            out[f"dist_{start}_{k}"] = np.linalg.norm(scd.nodes[j] - sc.cams, axis=1).astype(np.float32)
            parts.append((ps, dict(X=rk["X"], dims_est=rk["dims_est"], pos_est=rk["pos_est"], head_est=rk["head_est"])))
            del rk
            E.free_gpu()
            if do_refine and k >= 2:               # fine local grid from the second close spot on (cost)
                rkw = dict(est_looks=cfg.get("est_looks"), pats_x=cache["px"])
                tot, pts, inside = E.refine_tot(sc, nec, cfg["looks"], cond, est_kw, res, groups[base], est, **rkw)
                for ps_, r_ in parts:
                    tot += E.refine_tot(ps_, nec, cfg["looks"], cond, est_kw, r_, "diag", est, **rkw)[0]
                tot[~inside] = -1e9
                out[f"ref_{start}_{k}"] = pts[ar, np.argmax(tot, axis=1)].astype(np.float32)
        del F
    if do_refine:
        for g in ("four", "first5", "first6", "all"):
            if g in groups:
                c = out[f"est_{g}"].astype(np.float64)
                tot, pts, inside = E.refine_tot(sc, nec, cfg["looks"], cond, est_kw, res, groups[g], c,
                                                est_looks=cfg.get("est_looks"), pats_x=cache["px"])
                tot[~inside] = -1e9
                out[f"ref_{g}"] = pts[ar, np.argmax(tot, axis=1)].astype(np.float32)
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(out_dir, f"{sc.scene_id}_{sc.band}_s{sc.seed}.npz")
    np.savez(fp + ".tmp.npz", **out)
    os.replace(fp + ".tmp.npz", fp)
    del res, sl, fused
    E.free_gpu()
    line = " ".join(f"{s}+{k}:{100 * np.mean(np.linalg.norm(out[f'est_{s}_{k}'] - sc.cams, axis=1) <= 0.5):4.0f}"
                    for s, K in policies for k in range(K + 1))
    return t1 - t0, time.time() - t1, line


def main():
    which, cond, band, seeds, names, tag = sys.argv[1:7]
    scenes = R.known("room with dense spots", R.scenes_of(which, exam=False), [s for s in R.REAL_SCENES if s not in R.EXAM])
    R.known("condition", cond, E.CONDITIONS)
    R.known("band", band, R.BANDS)
    names = R.known("head configuration", names.split(","), X.CFG)
    seeds = [int(s) for s in seeds.split(",")]
    rng_mode = R.known("ENG_RNG", os.environ.get("ENG_RNG", "v2"), E.RNG_MODES)[0]
    pol = [(a.split(":")[0], int(a.split(":")[1])) for a in os.environ.get("HOME_POL", "four:2,pair:2").split(",")]
    for start, _ in pol:
        for sc in scenes:
            R.known(f"start in HOME_POL for {sc}", start,
                    [*X.groups_of(sc), "single"] + (["stall"] if sc in STALLS else []))
    R.known("HOME_HEIGHTS", HEIGHTS, R.DENSE_HEIGHTS)
    R.known("HOME_STALL_H", [STALL_H], R.DENSE_HEIGHTS)
    if len(POSE) not in (0, 4):
        raise SystemExit("HOME_POSE needs four numbers: sig_xy, sig_z (m), sig_head, sig_tilt (deg)")
    data_root = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
    out_root = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
    var = "nop" if cond == "design" else "op1"
    # "nop": real2 hardware risks on the rooms without the operator
    var = R.known("HOME_DENSE_VAR", os.environ.get("HOME_DENSE_VAR", var), R.VARIANTS)[0]
    jobs = []
    for name in names:
        for sc in scenes:
            for s in seeds:
                od = os.path.join(out_root, tag, name)
                if os.path.exists(os.path.join(od, f"{sc}_{band}_s{s}.npz")):
                    print("kept (exists)", os.path.join(od, f"{sc}_{band}_s{s}.npz"), flush=True)
                    continue
                jobs.append((name, sc, s, os.path.join(data_root, var, f"{sc}_{band}_s{s}.npy"),
                             os.path.join(data_root, f"dense_{var}", f"{sc}_{band}_s{s}.npy"), od))
    X.stop_if_missing([j[3] for j in jobs], "make them with raytrace_rooms.py")
    X.stop_if_missing([j[4] for j in jobs], "make them with raytrace_dense_spots.py")
    if SEE:
        boxes = os.environ.get("HOME_BOXES", "boxes_nop.npy")
        X.stop_if_missing([os.path.join(data_root, boxes)], "make it with make_object_boxes.py")
        if "nocam" not in boxes:
            print(f"note: {boxes} also holds the boxes the cameras are hidden in; HOME_BOXES=boxes_nop_nocam.npy leaves them out",
                  flush=True)
    nec = X.load_nec()
    cache = {}
    for name, sc, s, p, dp, od in jobs:
        t1, t2, line = run_one(p, dp, nec, name, cond, od, rng_mode, pol, cache, R.flag("HOME_REFINE"))
        print(f"[{t1:5.1f}s+{t2:6.1f}s] {name:12s} {sc:12s} {band} s{s} | 3D<=0.5 m % {line}", flush=True)
    print("HOME3D_DONE", which, cond, band, seeds, names, tag, rng_mode, flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 7 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
