"""Exam rooms (exam_s, lecture_c, seminar_g): 3-D position error and the desk score of the 2026-11-26 results (is the true desk among
the three most suspicious desks?) with the 3-D estimator (plan simulation/계획_2026-12-16_시험실_책상_채점.md).   [simulation]

Usage: python3 localization_3d/score_exam_room_desks.py <head> <cond design|real2> <diag none|los_only|dyn0> <variant base|nop> <out.npz>
  head     XT40W40r_p2 (the built head, localization_3d/head_config.py).  P0 (flat ring, nod 0 / +-20 deg) and P0r (the same ring
           with spine cables, plastic box and parts) are only for the comparison in the results document.  Their NEC2 tables
           (d120_16_H4 in nec_h3d_2g4_1.npy, d120_16rk2i_H4 in nec_cab6_2g4_H4.npy) were made by the code of commit f446f4a.
           XT40W40r_p0 (the built head read with the one-polarisation steering model of P0 / P0r, pol=0) only splits the
           head-against-flat-ring gap of the results into head and estimator (added after the first results).
  diag     none | los_only (every path except the direct one removed) | dyn0 (no moving paths; exam rooms otherwise use 35%)
  variant  ray-tracing variant under DATA_ROOT: base (examinees seated, the exam-room default) or nop (people removed)
Environment: NEC_FILES=a.npy,b.npy  DATA_ROOT (default simulation/data_real)  EXAM_SCENES (default exam_s,lecture_c,seminar_g)
             EXAM_SEEDS (default 0,1,2)  PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1
Output: one row per camera (scene, seed, cam, type, los = best direct-path power share over the four corner spots) and per spot
group (single = front spot 0, pair = the two front-wall spots, four = the four corner spots, all = every spot; added after the
first results: low = the table-height combination fixed in realistic_rooms.COMBO, front_furniture = every furniture top in the
front half of the room, because the receiver stands on furniture unless it hangs on the wall mount, R8):
  <group>_e3 / _eh / _ez   3-D, horizontal and height error of the grid maximum (0.25 m grid, no local refinement, as on 12-01)
  <group>_top1 / _top3     the true desk is the heaviest desk / among the three heaviest desks (every desk is a candidate)
  <group>_alt1 / _alt3     the same among the desks of the true desk's column parity (examinees sit one desk apart: the G4 score)
Desk score (ported from the 2026-11-26 evaluation): candidate points over every desk (outline +-0.10 m, 0.2 m spacing, desk top
+0.04 / 0.25 / 0.51 m), all shifted by one registration error N(0, 0.10 m) per scene and seed; the group's likelihood on the
candidates is turned into a posterior mass per desk.  The true desk minimises horizontal distance + 3 x |desk top - (camera
height - 0.25 m)|.  No seat information enters the estimator (R10): the candidates only score the maps.
The estimator is built on grid chunks to fit the GPU; the per-look maximum is taken over the full grid, so the maps equal
estimator_engine.eval_maps.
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


def column_parity(centres):
    """Parity of the desk column (the axis with more distinct positions); alternate seating uses one parity."""
    nx = len(np.unique(np.round(centres[:, 0], 1)))
    ny = len(np.unique(np.round(centres[:, 1], 1)))
    axis = 0 if nx >= ny else 1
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
    a, b = (np.array(sp[i][1:3]) for i in g["pair"])
    axis = int(np.argmin(np.abs(a - b)))
    half = 0.5 * R.DIMS[sc_id][axis]
    assert a[axis] < half, (sc_id, "front wall is not at 0")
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


def main():
    head, cond_name, diag, variant, out_npz = sys.argv[1:6]
    nec = X.load_nec()
    cfg = X.CFG[head]
    for lk in cfg["looks"]:
        assert (lk[0], "2g4") in nec, ("missing antenna table", lk[0])
    data_dir = os.path.join(DATA_ROOT, variant)
    cache = {}
    rec = {k: [] for k in ("scene", "seed", "cam", "type", "los")}
    groups_used = None
    t_all = time.time()
    for sc_id in SCENES:
        for s in SEEDS:
            t0 = time.time()
            sc = E.Scene(os.path.join(data_dir, f"{sc_id}_2g4_s{s}.npy"))
            cond = E.cond_params(cond_name, sc.band, exam=True)
            if cfg.get("cond"):
                cond.update(cfg["cond"])
            if diag == "los_only":
                cond["los_only"] = True
            elif diag == "dyn0":
                cond["dyn_frac"] = 0.0
            elif diag != "none":
                raise ValueError(diag)
            dims_est, _, _ = sc.pose(cond, len(cfg["looks"]), "v2")
            grid0 = E.grid_cart(dims_est)
            meta = M.meta_for(sc_id, s, "base")          # desks and cameras are the same in every variant
            assert np.allclose(meta["cams"], sc.cams, atol=1e-6)
            cpts, cdesk = candidate_points(meta["desks"], sc_id, s)
            grid = np.vstack([grid0, cpts])
            n0 = len(grid0)
            res = eval_maps_chunked(sc, nec, cfg["looks"], cond, dict(cfg.get("est") or {}), grid,
                                    cache.setdefault("px", {}), cache.setdefault("pn", {}))
            sl = res["spot_ll"].astype(np.float64)        # (camera, spot, grid + candidates)
            los = np.stack([st[:, :, 0] for st in res["X"][1]], axis=0).mean(axis=0)   # (camera, spot)
            dks = np.array(meta["desks"])
            dctr = np.stack([0.5 * (dks[:, 0] + dks[:, 1]), 0.5 * (dks[:, 2] + dks[:, 3]), dks[:, 4]], axis=1)
            true_desk = np.array([int(np.argmin(np.linalg.norm(dctr[:, :2] - c[:2], axis=1) + 3.0 * np.abs(dctr[:, 2] - (c[2] - 0.25))))
                                  for c in sc.cams])
            par = column_parity(dctr)
            groups = spot_groups(sc_id)
            if s == SEEDS[0]:
                print(f"spots {sc_id}: " + "  ".join(f"{k} {v}" for k, v in groups.items()), flush=True)
            groups_used = list(groups)
            for gname, idx in groups.items():
                f = sl[:, idx].sum(axis=1)
                est = grid0[np.argmax(f[:, :n0], axis=1)]
                e3 = np.linalg.norm(est - sc.cams, axis=1)
                eh = np.linalg.norm(est[:, :2] - sc.cams[:, :2], axis=1)
                ez = np.abs(est[:, 2] - sc.cams[:, 2])
                v = f[:, n0:]
                w = np.exp(v - v.max(axis=1, keepdims=True))
                top1, top3, alt1, alt3 = [], [], [], []
                for r in range(len(sc.cams)):
                    mass = np.zeros(len(dctr))
                    np.add.at(mass, cdesk, w[r])
                    order = np.argsort(-mass)
                    top1.append(order[0] == true_desk[r])
                    top3.append(true_desk[r] in order[:3])
                    alt = np.where(par == par[true_desk[r]], mass, -1.0)
                    order_alt = np.argsort(-alt)
                    alt1.append(order_alt[0] == true_desk[r])
                    alt3.append(true_desk[r] in order_alt[:3])
                for k, val in (("e3", e3), ("eh", eh), ("ez", ez), ("top1", top1), ("top3", top3), ("alt1", alt1), ("alt3", alt3)):
                    rec.setdefault(f"{gname}_{k}", []).extend(list(val))
            nc = len(sc.cams)
            rec["scene"] += [sc_id] * nc
            rec["seed"] += [s] * nc
            rec["cam"] += list(range(nc))
            rec["type"] += list(meta["cam_types"])
            rec["los"] += list(los[:, :4].max(axis=1))
            last = lambda k: 100 * np.mean(np.array(rec[k][-nc:]))  # noqa: E731
            print(f"[{time.time() - t0:5.1f}s] {head} {cond_name} {diag} {variant} {sc_id} s{s} | 3D<=0.5 m pair "
                  f"{100 * np.mean(np.array(rec['pair_e3'][-nc:]) <= 0.5):5.1f} four {100 * np.mean(np.array(rec['four_e3'][-nc:]) <= 0.5):5.1f}"
                  f" | desks top3 pair {last('pair_top3'):5.1f} alt3 pair {last('pair_alt3'):5.1f}"
                  f" | front furniture 3D<=0.5 m {100 * np.mean(np.array(rec['front_furniture_e3'][-nc:]) <= 0.5):5.1f}"
                  f" top3 {last('front_furniture_top3'):5.1f} alt3 {last('front_furniture_alt3'):5.1f}", flush=True)
            del res, sl
            E.free_gpu()
    np.savez(out_npz, **{k: np.array(v) for k, v in rec.items()})
    print(f"saved {out_npz} ({time.time() - t_all:.0f} s, groups {groups_used})")


if __name__ == "__main__":
    main()
