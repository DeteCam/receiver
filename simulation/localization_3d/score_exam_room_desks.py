"""The three exam rooms (exam_s, lecture_c, seminar_g), localisation and score in one program: 3-D position error and the desk
score (is the true desk among the three most suspicious desks?).  Input: raytrace_rooms.py --variants base.   [simulation]

Usage: python3 localization_3d/score_exam_room_desks.py [--pair-only] <head> <cond> <diag> <variant> <out.npz>
  head     XT40W40r_p2 (the head in use, head_config.py).  P0 (flat ring, nod 0 / +-20 deg) and P0r (the same ring with
           spine cables, plastic box and parts) are only for comparisons.  Their NEC2 tables (d120_16_H4 in
           nec_h3d_2g4_1.npy, d120_16rk2i_H4 in nec_cab6_2g4_H4.npy) are made by the code of commit f446f4a.
           XT40W40r_p0 is the head in use read with the one-polarisation steering model (pol=0): it splits a head
           difference into head and estimator.
  cond     design (the error sizes the design assumes) | real2 (the harder "realistic" condition, signal_model.cond_params),
           or real2 with one element put back or replaced (variant_cond):
           real2_no_snr | _no_cal | _no_pose | _no_sweep | _no_agc | _no_order | _no_mix | _no_leak | _no_pad
           real2_ref_level | real2_ref_level_port          other rules for telling the two chains apart (synthesize_csi.py)
           real2_weighted_mean | real2_trim_weighted       other ways to combine the packets of a port
  diag     none | los_only (every path except the direct one removed) | dyn0 (no moving paths; exam rooms otherwise use 35 %)
  variant  ray-tracing variant under DATA_ROOT: base (examinees seated, the exam-room default) or nop (people removed)
  --pair-only  synthesise and score only the two front-wall spots.  The random streams stay those of the whole file, so
           the pair values equal those of a full run.  Adds row_wrong (kept packets whose reference row is really the
           switch chain, mean over the pair's links and looks) and row_dropped (packets dropped by the chain rule).
Environment: NEC_FILES=a.npy,b.npy  DATA_ROOT (default simulation/data_real)  EXAM_SCENES (default exam_s,lecture_c,seminar_g)
             EXAM_SEEDS (default 0,1,2)  PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1  (ENG_GPU=0 for the CPU)
Output: one row per camera (scene, seed, cam, type, los = best direct-path power share over the four corner spots) and per spot
group (single = front spot 0, pair = the two front-wall spots, four = the four corner spots, all = every spot, low = the
table-height combination of room_tables.COMBO, front_furniture = every furniture top in the front half of the room):
  <group>_e3 / _eh / _ez   3-D, horizontal and height error of the grid maximum (0.25 m grid, no local refinement)
  <group>_top1 / _top3     the true desk is the heaviest desk / among the three heaviest desks (every desk is a candidate)
  <group>_alt1 / _alt3     the same among the desks of the true desk's column parity (examinees sit one desk apart, every
                           other column is empty): the invigilator walks down the list and skips the empty desks.
                           alt3 is the desk score the documents quote
  <group>_rank / _alt_rank rank of the true desk among all desks / among the desks of its parity, from 1
Desk score: candidate points over every desk (outline +-0.10 m, 0.2 m spacing, desk top +0.04 / 0.25 / 0.51 m), all shifted
by one registration error N(0, 0.10 m) per scene and seed; the group's likelihood on the candidates is turned into a posterior
mass per desk.  The true desk minimises horizontal distance + 3 x |desk top - (camera height - 0.25 m)|.  No seat information
enters the estimator: the candidates only score the maps.
The estimator is built on grid chunks to fit the GPU; the per-look maximum is taken over the full grid, so the maps equal
grid_estimator.eval_maps.  summarize_exam_room_scores.py prints the tables.
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  registers XT40W40r_p2
import realistic_rooms as R  # noqa: E402
import room_metadata as M  # noqa: E402

X.register("P0", looks=X.nod("d120_16_H4"), est={})          # P0r is registered by head_config.py
X.register("XT40W40r_p0", looks=X.nod("d120_16xrk2j_H4", (40,)), est={})
SCENES = os.environ.get("EXAM_SCENES", "exam_s,lecture_c,seminar_g").split(",")
SEEDS = [int(v) for v in os.environ.get("EXAM_SEEDS", "0,1,2").split(",")]
DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")


def candidate_points(desks, scene_id, seed, reg_sig=0.10):
    rng = np.random.default_rng(R.crc("reg", scene_id, seed))
    off = np.array([rng.normal(0, reg_sig), rng.normal(0, reg_sig), 0.0])
    pts, owner = [], []
    for i, (x0, x1, y0, y1, zt) in enumerate(desks):
        xs = np.linspace(x0 - 0.10, x1 + 0.10, max(2, int(np.ceil((x1 - x0 + 0.2) / 0.2)) + 1))
        ys = np.linspace(y0 - 0.10, y1 + 0.10, max(2, int(np.ceil((y1 - y0 + 0.2) / 0.2)) + 1))
        zs = zt + np.array([0.04, 0.25, 0.51])
        XX, YY, ZZ = np.meshgrid(xs, ys, zs, indexing="ij")
        p = np.stack([XX.ravel(), YY.ravel(), ZZ.ravel()], axis=1) + off
        pts.append(p)
        owner.append(np.full(len(p), i))
    return np.vstack(pts), np.concatenate(owner)


def front_axis(sc_id):
    """Axis (0 = x, 1 = y) that points from the front wall into the room: the two front-wall spots agree on it."""
    a, b = (np.array(R.SPOTS[sc_id][i][1:3]) for i in X.groups_of(sc_id)["pair"])
    return int(np.argmin(np.abs(a - b)))


def column_parity(centres, axis):
    """Parity of the desk column; axis = the axis along the front wall.  Alternate seating uses one parity."""
    v = np.round(centres[:, axis], 1)
    cols, last = [], None
    for x in np.unique(v):
        if last is None or x - last > 0.3:
            cols.append(x)
        last = x
    return np.array([int(np.argmin(np.abs(np.array(cols) - x))) for x in v]) % 2


def spot_groups(sc_id):
    """Spot groups scored for one exam room.  The wall spots (type W) hang on the wall with the ring centre at 2.0 m (2.6 m on
    the raised back wall of lecture_c); furniture tops (T, F) have the ring centre 0.12 m above the top (realistic_rooms.SPOTS).
    front_furniture: the front axis is the one along which the two front-wall spots agree; a furniture top is in the front half
    when its coordinate on that axis is under half the room.  exam_s: podium + teacher's desk, lecture_c: lectern only,
    seminar_g: teacher's desk + TV cart."""
    g = X.groups_of(sc_id)
    sp = R.SPOTS[sc_id]
    axis = front_axis(sc_id)
    half = 0.5 * R.DIMS[sc_id][axis]
    assert sp[g["pair"][0]][1 + axis] < half, (sc_id, "front wall is not at 0")
    front_furniture = [i for i, s in enumerate(sp) if s[5] in ("T", "F") and s[1 + axis] < half]
    return {"single": [0], "pair": list(g["pair"]), "four": list(g["four"]), "all": list(g["all"]),
            "low": list(R.COMBO[sc_id]["low"]), "front_furniture": front_furniture}


def eval_maps_chunked(sc, nec_db, looks, cond, est_kw, grid, pats_x, pats_np, chunk=9000):
    est_kw, use_disp = E.est_options(est_kw)
    dims_est, pos_est, head_est = sc.pose(cond, len(looks), "v2")
    Xs, stats, df = E.synth_looks(sc, nec_db, looks, cond, "v2", pats_np)
    n, nc, C = sc.n_spot, sc.n_cam, len(grid)
    spot_ll = np.zeros((nc, n, C), dtype=np.float32)
    for li, look in enumerate(looks):
        key, yoff, disp = E.look_parts(look)
        if not use_disp:
            disp = None
        pk = (key, sc.band)
        if pk not in pats_x:
            pats_x[pk] = E.PatX(nec_db[pk], sc.fc)
        for i in range(n):
            Xg = E.xp.asarray(Xs[li][:, i])
            lf = np.zeros((nc, C), dtype=np.float32)
            yaw_t = sc.yaw[i] + np.radians(yoff) + head_est[i]
            for c0 in range(0, C, chunk):
                gx = E.xp.asarray(grid[c0:c0 + chunk])
                Cc = len(grid[c0:c0 + chunk])
                est = E.Est(gx, E.look_centre(pos_est[i], yaw_t, disp), dims_est, pats_x[pk], yaw_t, df, **est_kw)
                bs = max(1, int(E.GPU_MEM / (Cc * est.R * (Xg.shape[2] + 4.0 * est.Ftc.shape[1]) * 8.0)))
                for b0 in range(0, nc, bs):
                    lf[b0:b0 + bs, c0:c0 + Cc] = E.to_np(est.ll(Xg[b0:b0 + bs]))
                del est, gx
                E.free_gpu()
            lf -= lf.max(axis=1, keepdims=True)
            spot_ll[:, i] += lf
            del Xg
    return dict(spot_ll=spot_ll, X=(Xs, stats, df), dims_est=dims_est)


def variant_cond(name, band):
    """signal_model.cond_params for exam rooms, with at most one change.  The no_* variants put one element of real2 back to
    its design value: snr (-4 dB), cal (port 8 deg / 0.6 dB and anchor 6 deg / 0.5 dB), pose (8 / 4 cm, 3 deg yaw, 2 deg
    levelling, 1 deg nod), sweep (6 sweeps per look), agc (per-chain gain states and level jitter), order (rows ordered by
    RSS: without it the rows are always right, an upper bound for any row rule), mix (5 % packets labelled with a
    neighbouring port, with the edge guard), leak (switch isolation -30 dB), pad (attenuator 2 at the chain-B input,
    6 dB, counted in the noise)."""
    des = E.cond_params("design", band, exam=True)
    if name == "design":
        return des
    c = E.cond_params("real2", band, exam=True)
    kw = c["synth_kw"]
    if name == "real2":
        pass
    elif name == "real2_no_snr":
        c["snr_db"] = des["snr_db"]
    elif name == "real2_no_cal":
        c.update(cal_phase_deg=des["cal_phase_deg"], cal_amp_db=des["cal_amp_db"])
        kw.update(alpha_err_deg=3.0, alpha_err_db=0.25)          # synthesize_csi defaults (design)
    elif name == "real2_no_pose":
        for k in ("sig_xy", "sig_z", "sig_head", "sig_tilt", "sig_nod"):
            c[k] = des[k]
    elif name == "real2_no_sweep":
        c["n_sweep"] = des["n_sweep"]
    elif name == "real2_no_agc":
        kw["agc"] = None
    elif name == "real2_no_order":
        kw["order_model"] = None
    elif name == "real2_no_mix":
        kw.update(p_mis=0.0, mis_guard=False)
    elif name == "real2_no_leak":
        kw["leak_db"] = None
    elif name == "real2_ref_level":
        kw["order_proc"] = "ref_level"
    elif name == "real2_ref_level_port":
        kw["order_proc"] = "ref_level_port"
    elif name == "real2_weighted_mean":
        kw["agg"] = "mean"                                        # synth_looks passes agg_mode="conj"
    elif name == "real2_no_pad":
        kw["sw_pad_db"] = 0.0
    elif name == "real2_trim_weighted":
        kw["agg"] = "trim_weighted"
    else:
        raise ValueError(f"unknown condition {name!r} | possible: {', '.join(E.EXAM_CONDITIONS)}")
    return c


def keep_spots(sc, idx):
    """Keep spots idx of the scene with the random streams of the whole file."""
    idx = np.asarray(idx, dtype=np.int64)
    n_full = sc.n_spot
    sc.nodes, sc.yaw = sc.nodes[idx], sc.yaw[idx]
    sc.paths = {k: v[:, idx] for k, v in sc.paths.items()}
    sc.n_spot, sc.spot_ids, sc.n_rng = len(idx), idx, n_full
    return sc


def desk_scores(f, grid0, cdesk, cams, dctr, true_desk, par):
    """Errors of the grid maximum and desk ranks of one fused map f (camera, grid + candidates)."""
    n0 = len(grid0)
    est = grid0[np.argmax(f[:, :n0], axis=1)]
    v = f[:, n0:]
    w = np.exp(v - v.max(axis=1, keepdims=True))
    rank, alt_rank = np.zeros(len(cams), dtype=int), np.zeros(len(cams), dtype=int)
    for r in range(len(cams)):
        mass = np.zeros(len(dctr))
        np.add.at(mass, cdesk, w[r])
        alt = np.where(par == par[true_desk[r]], mass, -1.0)
        rank[r] = 1 + int(np.flatnonzero(np.argsort(-mass) == true_desk[r])[0])
        alt_rank[r] = 1 + int(np.flatnonzero(np.argsort(-alt) == true_desk[r])[0])
    return dict(e3=np.linalg.norm(est - cams, axis=1), eh=np.linalg.norm(est[:, :2] - cams[:, :2], axis=1),
                ez=np.abs(est[:, 2] - cams[:, 2]), top1=rank == 1, top3=rank <= 3, alt1=alt_rank == 1, alt3=alt_rank <= 3,
                rank=rank, alt_rank=alt_rank)


def main():
    args = sys.argv[1:]
    pair_only = "--pair-only" in args
    args = [a for a in args if a != "--pair-only"]
    if len(args) != 5:
        raise SystemExit(__doc__)
    head, cond_name, diag, variant, out_npz = args
    R.known("head", head, X.CFG)
    R.known("condition", cond_name, E.EXAM_CONDITIONS)
    R.known("diag", diag, ("none", "los_only", "dyn0"))
    R.known("room variant", variant, ("base", "nop"))
    R.known("room in EXAM_SCENES", SCENES, R.EXAM)
    data_dir = os.path.join(DATA_ROOT, variant)
    X.stop_if_missing([os.path.join(data_dir, f"{sc}_2g4_s{s}.npy") for sc in SCENES for s in SEEDS],
                      f"make them with raytrace_rooms.py --variants {variant}")
    nec = X.load_nec()
    cfg = X.CFG[head]
    for lk in cfg["looks"]:
        if (lk[0], "2g4") not in nec:
            raise SystemExit(f"the head {head} needs the antenna table {lk[0]} (2g4), which is in none of the NEC_FILES; "
                             f"they hold: {', '.join(sorted({k[0] for k in nec}))}")
    cache = {}
    rec = {k: [] for k in ("scene", "seed", "cam", "type") + (("row_wrong", "row_dropped") if pair_only else ("los",))}
    groups_used = None
    t_all = time.time()
    for sc_id in SCENES:
        for s in SEEDS:
            t0 = time.time()
            sc = E.Scene(os.path.join(data_dir, f"{sc_id}_2g4_s{s}.npy"))
            cond = variant_cond(cond_name, sc.band)
            if cfg.get("cond"):
                cond.update(cfg["cond"])
            if diag == "los_only":
                cond["los_only"] = True
            elif diag == "dyn0":
                cond["dyn_frac"] = 0.0
            dims_est, _, _ = sc.pose(cond, len(cfg["looks"]), "v2")
            groups = spot_groups(sc_id)
            if pair_only:
                sc = keep_spots(sc, groups["pair"])
                assert np.allclose(sc.pose(cond, len(cfg["looks"]), "v2")[0], dims_est)
                groups = {"pair": [0, 1]}
            grid0 = E.grid_cart(dims_est)
            meta = M.meta_for(sc_id, s, "base")          # desks and cameras are the same in every variant
            assert np.allclose(meta["cams"], sc.cams, atol=1e-6)
            cpts, cdesk = candidate_points(meta["desks"], sc_id, s)
            res = eval_maps_chunked(sc, nec, cfg["looks"], cond, dict(cfg.get("est") or {}), np.vstack([grid0, cpts]),
                                    cache.setdefault("px", {}), cache.setdefault("pn", {}))
            sl = res["spot_ll"].astype(np.float64)        # (camera, spot, grid + candidates)
            st = np.stack(res["X"][1], axis=0)            # (look, camera, spot, 4)
            dks = np.array(meta["desks"])
            dctr = np.stack([0.5 * (dks[:, 0] + dks[:, 1]), 0.5 * (dks[:, 2] + dks[:, 3]), dks[:, 4]], axis=1)
            true_desk = np.array([int(np.argmin(np.linalg.norm(dctr[:, :2] - c[:2], axis=1) + 3.0 * np.abs(dctr[:, 2] - (c[2] - 0.25))))
                                  for c in sc.cams])
            par = column_parity(dctr, 1 - front_axis(sc_id))
            if s == SEEDS[0]:
                print(f"spots {sc_id}: " + "  ".join(f"{k} {v}" for k, v in groups.items()), flush=True)
            groups_used = list(groups)
            for gname, idx in groups.items():
                for k, val in desk_scores(sl[:, idx].sum(axis=1), grid0, cdesk, sc.cams, dctr, true_desk, par).items():
                    rec.setdefault(f"{gname}_{k}", []).extend(list(val))
            nc = len(sc.cams)
            rec["scene"] += [sc_id] * nc
            rec["seed"] += [s] * nc
            rec["cam"] += list(range(nc))
            rec["type"] += list(meta["cam_types"])
            if pair_only:
                rec["row_wrong"] += list(st[..., 2].mean(axis=(0, 2)))
                rec["row_dropped"] += list(st[..., 3].mean(axis=(0, 2)))
            else:
                rec["los"] += list(st[..., 0].mean(axis=0)[:, :4].max(axis=1))
            text = "  ".join(f"{g} {100 * np.mean(np.array(rec[f'{g}_e3'][-nc:]) <= 0.5):5.1f} / {100 * np.mean(rec[f'{g}_top3'][-nc:]):5.1f}"
                             f" / {100 * np.mean(rec[f'{g}_alt3'][-nc:]):5.1f}" for g in ("pair", "four", "front_furniture") if g in groups)
            if pair_only:
                text += f" | rows wrong {100 * st[..., 2].mean():4.1f} % dropped {100 * st[..., 3].mean():4.1f} %"
            print(f"[{time.time() - t0:5.1f}s] {head} {cond_name} {diag} {variant} {sc_id} s{s} | 3D<=0.5 m / top3 / alt3 (%): {text}", flush=True)
            del res, sl
            E.free_gpu()
    np.savez(out_npz, **{k: np.array(v) for k, v in rec.items()})
    print(f"saved {out_npz} ({time.time() - t_all:.0f} s, groups {groups_used})")


if __name__ == "__main__":
    main()
