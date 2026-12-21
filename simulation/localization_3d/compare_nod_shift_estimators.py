"""Does the estimator need each nod's ring centre?  One spot in free space, spherical-wave synthesis, four estimators (plan
simulation/계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md, section 4.2).   [simulation, quick check: not evidence]

Hand-made scene (no ray tracing, the direct path only): the unit in the middle of a 6 x 6 x 3 m room, 1.25 m high, facing +x;
cameras at 0.5 / 1.0 / 1.5 m x azimuth 0..315 deg (45 deg steps) x elevation -30 / 0 / +30 deg (24 per distance).  Every
camera is a scene of its own with its own spot number, so pose errors, noise and calibration residuals are drawn per camera.
Synthesis: cond near (spherical wave fronts, the ring centre moves in a nod), condition
  geom    no noise, no calibration residual, no pose error (seed 0 only: nothing is random)
  design  the errors of cond design
Estimators on the same data (keywords added to the head's own, localization_3d/head_config.py):
  as_is       plane waves, every look at the spot position
  disp        every look at its own ring centre (look_disp)
  disp_near   look_disp and spherical steering (near)
  near        spherical steering only
Scored with estimator_engine.eval_maps on each camera's own points: its true direction seen from the true spot position
+-12 deg in azimuth and elevation (2 deg steps) x 0.7 / 0.85 / 1 / 1.15 / 1.3 of its true distance.  No error can exceed
that window: the numbers only compare the estimators.

Usage: python3 localization_3d/compare_nod_shift_estimators.py [head, default XT40W40r_p2] [seeds, default 0,1,2] [processes, default 1]
Environment: NEC_FILES, PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1 (ENG_GPU=0 for the CPU)
Output (stdout): per condition, estimator and distance the azimuth / elevation / 3-D angle error (deg) and the 3-D position
error (m) of the summed map's maximum (mean, median, 90 % point, worst), and how many maxima sit on the rim of the window
(direction) or at its nearest / farthest distance."""
import os
import sys
import time
import multiprocessing
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers the configurations in X.CFG)

DIMS, NODE = np.array([6.0, 6.0, 3.0]), np.array([3.0, 3.0, 1.25])
DISTS, AZ, EL = (0.5, 1.0, 1.5), np.arange(0, 360, 45), (-30, 0, 30)
WIN = np.radians(np.arange(-12.0, 12.0 + 1e-9, 2.0))
RANGES = np.array([0.7, 0.85, 1.0, 1.15, 1.3])
ESTS = (("as_is", {}), ("disp", dict(look_disp=True)), ("disp_near", dict(look_disp=True, near=True)), ("near", dict(near=True)))


def unit(az, el):
    return np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)], axis=-1)


def camera_scene(dist, az, el, seed, number):
    """One camera at (dist, az, el) from the unit and the unit's spot; `number` keys the random streams."""
    u = unit(az, el)
    sc = E.Scene.__new__(E.Scene)
    sc.D, sc.scene_id, sc.band, sc.fc, sc.seed = {}, f"free_space_{int(round(100 * dist)):03d}", "2g4", 2.437e9, seed
    sc.dims, sc.cams, sc.nodes, sc.yaw = DIMS, (NODE + dist * u)[None, :], NODE[None, :].copy(), np.zeros(1)
    sc.n_spot, sc.n_cam, sc.spot_ids, sc.n_rng, sc.pair_mask = 1, 1, np.array([number]), 1000, None
    a = np.zeros((1, 1, 2, 1), dtype=np.complex64)
    a[0, 0, 0, 0] = 1.0 / dist                       # theta-polarised direct path
    sc.paths = dict(a=a, tau=np.full((1, 1, 1), dist / E.C0), th=np.full((1, 1, 1), np.arccos(u[2]), dtype=np.float32),
                    ph=np.full((1, 1, 1), np.arctan2(u[1], u[0]), dtype=np.float32))
    return sc


def conditions():
    design = dict(E.cond_params("design", "2g4"), near=True)
    geom = dict(design, snr_db=99.0, cal_phase_deg=0.0, cal_amp_db=0.0, sig_xy=0.0, sig_z=0.0, sig_head=0.0,
                sig_dims=(0.0, 0.0, 0.0), sig_tilt=0.0, sig_nod=0.0)
    return dict(geom=geom, design=design)


def run_job(job):
    """Errors of every estimator for the 24 cameras of one (head, condition, distance, seed)."""
    head, cname, dist, seed = job
    nec, cfg = X.load_nec(), X.CFG[head]
    looks, base, cond = cfg["looks"], dict(cfg.get("est") or {}), conditions()[cname]
    px, pn = {}, {}
    da, de, rr = [v.ravel() for v in np.meshgrid(WIN, WIN, RANGES, indexing="ij")]
    out = {name: [] for name, _ in ESTS}
    number = 0
    for az in np.radians(AZ):
        for el in np.radians(EL):
            sc = camera_scene(dist, az, el, seed, number)
            number += 1
            pts = NODE[None, :] + (dist * rr)[:, None] * unit(az + da, el + de)
            pre = E.synth_looks(sc, nec, looks, cond, "v2", pn)
            for name, extra in ESTS:
                res = E.eval_maps(sc, nec, looks, cond, est_kw=dict(base, **extra), grid=pts, pats_x=px, pats_np=pn, X_pre=pre)
                k = int(np.argmax(E.to_np(res["spot_ll"])[0, 0]))
                v, w = sc.cams[0] - NODE, pts[k] - NODE
                ang = np.degrees(np.arccos(np.clip(np.dot(v, w) / (np.linalg.norm(v) * np.linalg.norm(w)), -1.0, 1.0)))
                rim = max(abs(da[k]), abs(de[k])) > WIN[-1] - 1e-9
                out[name].append((abs(np.degrees(da[k])), abs(np.degrees(de[k])), ang, np.linalg.norm(pts[k] - sc.cams[0]),
                                  rim, rr[k] == RANGES[0], rr[k] == RANGES[-1]))
    return job, {name: np.array(v, dtype=np.float64) for name, v in out.items()}


def main():
    head = sys.argv[1] if len(sys.argv) > 1 else "XT40W40r_p2"
    seeds = [int(s) for s in (sys.argv[2] if len(sys.argv) > 2 else "0,1,2").split(",")]
    nproc = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    looks = X.CFG[head]["looks"]
    shift = max(float(np.linalg.norm(lk[2])) for lk in looks if len(lk) > 2 and lk[2] is not None)
    jobs = [(head, "geom", d, seeds[0]) for d in DISTS] + [(head, "design", d, s) for d in DISTS for s in seeds]
    t0 = time.time()
    if nproc > 1:
        with multiprocessing.Pool(nproc) as pool:
            done = dict(pool.map(run_job, jobs, chunksize=1))
    else:
        done = dict(run_job(j) for j in jobs)
    print(f"# head {head}, largest shift of the ring centre {1000 * shift:.0f} mm, seeds {seeds} (geom: seed {seeds[0]} only), "
          f"{len(AZ) * len(EL)} cameras per distance and seed, backend {'gpu' if E.GPU else 'numpy'}")
    print("# cond est dist_m n | azimuth_deg mean med p90 max | elevation_deg mean med p90 max | angle_deg mean med p90 max | "
          "position_m mean med p90 max | on_rim nearest farthest")
    for cname in ("geom", "design"):
        for name, _ in ESTS:
            for dist in DISTS:
                r = np.vstack([done[j][name] for j in jobs if j[1] == cname and j[2] == dist])
                cols = " | ".join(" ".join(f"{f(r[:, k]):6.2f}" for f in (np.mean, np.median, lambda x: np.percentile(x, 90), np.max))
                                  for k in range(4))
                print(f"{cname:6s} {name:9s} {dist:.1f} {len(r):3d} | {cols} | {int(r[:, 4].sum()):3d} {int(r[:, 5].sum()):3d} "
                      f"{int(r[:, 6].sum()):3d}")
    print(f"# done in {time.time() - t0:.0f} s with {nproc} process(es)")


if __name__ == "__main__":
    main()
