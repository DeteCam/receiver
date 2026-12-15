"""E2 of simulation/계획_2026-12-08_머리_덮개.md: 3-D localisation with and without the head cover, same scenes and same random
streams (the streams are keyed by scene / seed / camera / spot, not by the antenna table).   [simulation]

Usage: python run_cover_localization.py <cond: design|real2n> <estimator table> <signal,signal,...> <scene> <seed>
  tables: BASE = current head (d120_16xrk2j_H4, no cover); T12, T16h, ... = with the cover of that E1 case
          (first-order model of make_cover_tables.py); T12m, ... = the 17-source model
  One call = one estimator table (what the receiver believes) and several signal tables (what the hardware really is).
  The estimator's work per spot and look is shared by the signals: the cameras of all signals are stacked.
  Output: <OUT_ROOT>/<cond>/<signal>__<estimator>/<scene>_2g4_s<seed>.npz
    BASE__BASE  = XT40W40r_p2 as it is (checked bit-identical with localization_3d/run_room_localization.py)
    T12__T12    = cover on, calibration table made with the cover on
    T12__BASE   = cover on, old table kept
  real2n = the hardware-risk values of the "real2" condition on the scenes without a person (the scenes with the
           operator, data_real/op1, are not in this computing environment)
Everything else (estimator settings, groups of spots, grid) is localization_3d/run_room_localization.py run_one, unchanged.
Environment: NEC_FILES (base table, cover tables), DATA_ROOT (default simulation/data_real), OUT_ROOT (default
simulation/results3d_cover)."""
import copy
import os
import sys
import time
import numpy as np

os.environ.setdefault("ENG_GPU", "0")
SIMC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # simulation/
sys.path.insert(0, os.path.join(SIMC, "localization_3d"))
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401
import estimator_engine as E  # noqa: E402
import realistic_rooms as R  # noqa: E402

BASE = "d120_16xrk2j_H4"
EST_KW = dict(pol=2)


def key_of(name):
    return BASE if name == "BASE" else BASE.replace("_H4", f"{name}_H4")


def looks_of(name):
    return X.nod(key_of(name), (40,))


def run(cond_name, est, sigs, scene, seed, out_root):
    assert X.CFG["XT40W40r_p2"] == dict(looks=looks_of("BASE"), est=EST_KW), "BASE must be the current head configuration"
    outs = {s: os.path.join(out_root, cond_name, f"{s}__{est}", f"{scene}_2g4_s{seed}.npz") for s in sigs}
    sigs = [s for s in sigs if not os.path.exists(outs[s])]
    if not sigs:
        return
    t0 = time.time()
    sc = E.Scene(os.path.join(os.environ.get("DATA_ROOT") or os.path.join(SIMC, "data_real"), "nop", f"{scene}_2g4_s{seed}.npy"))
    nec = X.load_nec()
    cond = E.cond_params("design" if cond_name == "design" else "real2", sc.band, exam=sc.scene_id in R.EXAM)
    pats_np, pats_x = {}, {}
    Xl, st = [], []
    for s in sigs:
        Xs, stats, df = E.synth_looks(sc, nec, looks_of(s), cond, "v2", pats_np)
        Xl.append(Xs)
        st.append(stats)
    t1 = time.time()
    nc, V = sc.n_cam, len(sigs)
    sc2 = copy.copy(sc)
    sc2.n_cam, sc2.cams = V * nc, np.tile(sc.cams, (V, 1))
    Xcat = [np.concatenate([Xl[v][li] for v in range(V)], axis=0) for li in range(len(Xl[0]))]
    res = E.eval_maps(sc2, nec, looks_of(est), cond, est_kw=dict(EST_KW), rng_mode="v2", X_pre=(Xcat, st[0], df),
                      pats_x=pats_x, pats_np=pats_np)
    grid, sl = res["grid"], res["spot_ll"]
    gx = E.xp.asarray(grid)
    groups = X.groups_of(sc.scene_id)
    line = []
    for v, s in enumerate(sigs):
        slv = sl[v * nc:(v + 1) * nc]
        out = dict(cams=sc.cams, nodes=sc.nodes, pos_est=res["pos_est"], dims=sc.dims, dims_est=res["dims_est"],
                   scene=sc.scene_id, band=sc.band, seed=sc.seed, cfg=f"{s}__{est}",
                   los=np.stack([q[:, :, 0] for q in st[v]], axis=0))
        out["spot_pts"] = E.to_np(gx[E.xp.argmax(slv, axis=2)]).astype(np.float32)
        for g, idx in groups.items():
            f = slv[:, E.xp.asarray(idx)].sum(axis=1)
            out[f"est_{g}"] = E.to_np(gx[E.xp.argmax(f, axis=1)]).astype(np.float32)
        os.makedirs(os.path.dirname(outs[s]), exist_ok=True)
        np.savez(outs[s] + ".tmp.npz", **out)
        os.replace(outs[s] + ".tmp.npz", outs[s])
        e3 = np.linalg.norm(out["est_four"] - sc.cams, axis=1)
        line.append(f"{s} {100 * np.mean(e3 <= 0.5):.1f}")
    print(f"[{time.time() - t0:6.1f}s, signals {t1 - t0:5.1f}s] {cond_name:7s} est {est:6s} {scene:13s} s{seed} | four 3D<=0.5 m (%): " + ", ".join(line), flush=True)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4], int(sys.argv[5]),
        os.environ.get("OUT_ROOT") or os.path.join(SIMC, "results3d_cover"))
