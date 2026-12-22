"""Exam rooms, the two front-wall spots only: how the receiver tells the two chain rows apart, and the U38 ladder (one real2
element at a time back to its design value), for the built head and the flat ring with cables and parts (plan
simulation/계획_2026-12-18_행_가르기_규칙과_U38_사다리.md).   [simulation]

Usage: python3 localization_3d/score_exam_room_ladder.py <head> <variant> <out.npz>
  head     XT40W40r_p2 (the built head) or P0r (comparison only, table d120_16rk2i_H4 made by the code of commit f446f4a,
           see score_exam_room_desks.py)
  variant  design | real2
           real2_no_snr | real2_no_cal | real2_no_pose | real2_no_sweep | real2_no_agc | real2_no_order | real2_no_mix |
           real2_no_leak | real2_no_pad   one real2 element back to its design value (VARIANTS below; no_pad added on
           2026-12-22, plan simulation/계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md)
           real2_ref_level | real2_ref_level_port   other row rules (synthesize_csi.py order_proc)
           real2_weighted_mean   the S2 text of ai SPEC-002: weighted conjugate mean instead of the trimmed mean
           real2_trim_weighted   (2026-12-22) the packets the trimmed mean keeps, combined by the weighted conjugate mean
Environment: as score_exam_room_desks.py: NEC_FILES, DATA_ROOT (ray-traced files under DATA_ROOT/base), EXAM_SCENES,
             EXAM_SEEDS, PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1 (ENG_GPU=0 for the CPU)
Only the two front-wall spots are synthesised and scored.  Their random streams stay those of the whole file (Scene.spot_ids
keeps the spot numbers and n_rng the spot count), so design and real2 give the pair values of score_exam_room_desks.py.
Output: one row per camera: scene, seed, cam, type, pair_e3 / _eh / _ez / _top1 / _top3 / _alt1 / _alt3 (as
score_exam_room_desks.py; alt3 is the G4 score), row_wrong (kept packets whose reference row is really the switch chain,
mean over the pair's links and looks) and row_dropped (packets dropped by the row rule).
"""
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import room_metadata as M  # noqa: E402
import score_exam_room_desks as D  # noqa: E402  registers P0, P0r and XT40W40r_p0; desk scoring helpers

VARIANTS = ("design", "real2", "real2_no_snr", "real2_no_cal", "real2_no_pose", "real2_no_sweep", "real2_no_agc",
            "real2_no_order", "real2_no_mix", "real2_no_leak", "real2_ref_level", "real2_ref_level_port",
            "real2_weighted_mean", "real2_no_pad", "real2_trim_weighted")


def variant_cond(name, band):
    """estimator_engine.cond_params for exam rooms, with one change.  The no_* variants put one element of real2 back to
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
        raise ValueError(name)
    return c


def keep_spots(sc, idx):
    """Keep spots idx of the scene with the random streams of the whole file."""
    idx = np.asarray(idx, dtype=np.int64)
    n_full = sc.n_spot
    sc.nodes, sc.yaw = sc.nodes[idx], sc.yaw[idx]
    sc.paths = {k: v[:, idx] for k, v in sc.paths.items()}
    sc.n_spot, sc.spot_ids, sc.n_rng = len(idx), idx, n_full
    return sc


def main():
    head, variant, out_npz = sys.argv[1:4]
    if variant not in VARIANTS:
        raise SystemExit(f"unknown variant {variant}")
    nec = X.load_nec()
    cfg = X.CFG[head]
    for lk in cfg["looks"]:
        assert (lk[0], "2g4") in nec, ("missing antenna table", lk[0])
    data_dir = os.path.join(D.DATA_ROOT, "base")
    rec = {k: [] for k in ("scene", "seed", "cam", "type", "row_wrong", "row_dropped")}
    cache = {}
    t_all = time.time()
    for sc_id in D.SCENES:
        pair = D.spot_groups(sc_id)["pair"]
        for s in D.SEEDS:
            t0 = time.time()
            sc = E.Scene(os.path.join(data_dir, f"{sc_id}_2g4_s{s}.npy"))
            cond = variant_cond(variant, sc.band)
            if cfg.get("cond"):
                cond.update(cfg["cond"])
            dims_full, _, _ = sc.pose(cond, len(cfg["looks"]), "v2")
            sc = keep_spots(sc, pair)
            dims_est, _, _ = sc.pose(cond, len(cfg["looks"]), "v2")
            assert np.allclose(dims_est, dims_full)
            grid0 = E.grid_cart(dims_est)
            meta = M.meta_for(sc_id, s, "base")
            assert np.allclose(meta["cams"], sc.cams, atol=1e-6)
            cpts, cdesk = D.candidate_points(meta["desks"], sc_id, s)
            grid = np.vstack([grid0, cpts])
            n0 = len(grid0)
            res = D.eval_maps_chunked(sc, nec, cfg["looks"], cond, dict(cfg.get("est") or {}), grid,
                                      cache.setdefault("px", {}), cache.setdefault("pn", {}))
            f = res["spot_ll"].astype(np.float64).sum(axis=1)       # (camera, grid + candidates), both spots
            st = np.stack(res["X"][1], axis=0)                       # (look, camera, spot, 4)
            dks = np.array(meta["desks"])
            dctr = np.stack([0.5 * (dks[:, 0] + dks[:, 1]), 0.5 * (dks[:, 2] + dks[:, 3]), dks[:, 4]], axis=1)
            true_desk = np.array([int(np.argmin(np.linalg.norm(dctr[:, :2] - c[:2], axis=1) + 3.0 * np.abs(dctr[:, 2] - (c[2] - 0.25))))
                                  for c in sc.cams])
            par = D.column_parity(dctr)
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
                rec.setdefault(f"pair_{k}", []).extend(list(val))
            nc = len(sc.cams)
            rec["scene"] += [sc_id] * nc
            rec["seed"] += [s] * nc
            rec["cam"] += list(range(nc))
            rec["type"] += list(meta["cam_types"])
            rec["row_wrong"] += list(st[..., 2].mean(axis=(0, 2)))
            rec["row_dropped"] += list(st[..., 3].mean(axis=(0, 2)))
            print(f"[{time.time() - t0:5.1f}s] {head} {variant} {sc_id} s{s} | pair alt3 {100 * np.mean(alt3):5.1f} "
                  f"top3 {100 * np.mean(top3):5.1f} 3D<=0.5 m {100 * np.mean(e3 <= 0.5):5.1f} | rows wrong "
                  f"{100 * st[..., 2].mean():4.1f}% dropped {100 * st[..., 3].mean():4.1f}%", flush=True)
            del res
            E.free_gpu()
    np.savez(out_npz, **{k: np.array(v) for k, v in rec.items()})
    print(f"saved {out_npz} ({time.time() - t_all:.0f} s)")


if __name__ == "__main__":
    main()
