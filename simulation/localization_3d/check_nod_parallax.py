"""Free-space checks of the nod parallax: one spot, one camera at 0.5 / 1.0 / 1.5 m, the direct path only.
[simulation, check of the code: not evidence about the receiver]

A nod moves the ring centre (run_room_localization.nod), so a camera at distance L is seen from every look in a slightly
different direction (about 8.6 degrees for the 75 mm of a 40 degree nod at 0.5 m).

  check_nod_parallax.py synthesis [head]     does the spherical-wave synthesis put the whole parallax into the data?
     1  far away (L = 100 km) the spherical-wave response of every look equals the plane-wave response times
        exp(j k u.d), the factor the plane-wave synthesis uses for the move
     2  a head moved by d and a source at w answer like a head that did not move and a source at w - d (the same field
        vector), up to the phase and the amplitude of the longer or shorter way
     3  the same through the whole synthesis and the estimator: each look's data are read by the estimator as it is and
        compared with a head that did not move and a camera put at camera - d.  Both are scanned on the same points
        (+-8 degrees in azimuth and elevation, 0.5 degree steps).  The peak of one look alone need not sit on the true
        direction, but the two peaks have to agree.  The third peak is plane-wave data from that direction: what the
        curvature of the wave front inside the head does to a single look
     Output: the largest deviations of checks 1 and 2; for check 3 per camera and look the geometric parallax and the three
     peaks (azimuth, elevation; degrees), then per distance the largest differences.  results/nod_parallax_synthesis_check.txt

  check_nod_parallax.py estimators [head] [seeds 0,1,2] [processes 1]     does the estimator need each nod's ring centre?
     Cameras at three distances x azimuth 0..315 deg (45 deg steps) x elevation -30 / 0 / +30 deg.  Every camera is a scene
     of its own, so pose errors, noise and calibration residuals are drawn per camera.  Conditions: geom (no noise, no
     errors; seed 0 only) and design.  Estimators on the same data (keywords added to the head's own, head_config.py):
       as_is       plane waves, every look at the spot position
       disp        every look at its own ring centre (look_disp)
       disp_near   look_disp and spherical steering (near)
       near        spherical steering only
     Scored on each camera's own points: its true direction +-12 deg (2 deg steps) x 0.7 / 0.85 / 1 / 1.15 / 1.3 of its true
     distance.  No error can exceed that window: the numbers only compare the estimators.  results/nod_shift_free_space_check.txt

Head: default XT40W40r_p2.  Environment: NEC_FILES, PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1 (ENG_GPU=0 for the CPU)
"""
import multiprocessing
import os
import sys
import time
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


# ---- synthesis -------------------------------------------------------------------------------------------------
DA = np.radians(np.arange(-8.0, 8.0 + 1e-9, 0.5))
DE = np.radians(np.arange(-8.0, 8.0 + 1e-9, 0.5))
CAMS = ((90, 0), (0, 0), (45, 0), (180, 0), (0, 30), (90, 30), (225, -30))      # azimuth, elevation (deg)


def basis(th, ph):
    """theta and phi unit vectors at (th, ph)."""
    return (np.array([np.cos(th) * np.cos(ph), np.cos(th) * np.sin(ph), -np.sin(th)]),
            np.array([-np.sin(ph), np.cos(ph), 0.0]))


def angles(v):
    v = v / np.linalg.norm(v)
    return np.arccos(np.clip(v[2], -1.0, 1.0)), np.arctan2(v[1], v[0])


def check_pattern(nec, looks, fc):
    """Checks 1 and 2 on NearPat itself: largest deviation relative to the largest response."""
    rng = np.random.default_rng(0)
    k0 = 2.0 * np.pi * fc / E.C0
    far, rigid = 0.0, 0.0
    for key, _, disp in (E.look_parts(lk) for lk in looks):
        if disp is None:
            continue
        pat = E.make_pattern(nec[(key, "2g4")], fc)
        for _ in range(40):
            yaw = rng.uniform(-np.pi, np.pi)
            p = E.RotPat(pat, yaw, np.radians(rng.normal(0.0, 2.0)), np.radians(rng.normal(0.0, 2.0)))
            th, ph = np.arccos(rng.uniform(-0.8, 0.8)), rng.uniform(-np.pi, np.pi)
            aV = np.array([rng.normal() + 1j * rng.normal()])
            aH = np.array([rng.normal() + 1j * rng.normal()])
            u = np.array([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)])
            cen = disp @ p.Rt
            # 1: far field
            L = 1.0e5
            g, r = E.NearPat(p, nec[(key, "2g4")], fc, [th], [ph], [L], p.Rt, disp).element_responses(
                np.array([th]), np.array([ph]), aV, aH)
            g0, r0 = p.element_responses(np.array([th]), np.array([ph]), aV, aH)
            sh = np.exp(1j * k0 * float(u @ cen))
            far = max(far, float(np.max(np.abs(np.append(g - g0 * sh, r - r0 * sh))) / np.max(np.abs(g0))))
            # 2: rigid move
            L = rng.uniform(0.4, 2.0)
            g, r = E.NearPat(p, nec[(key, "2g4")], fc, [th], [ph], [L], p.Rt, disp).element_responses(
                np.array([th]), np.array([ph]), aV, aH)
            w = L * u - cen
            L2 = float(np.linalg.norm(w))
            th2, ph2 = angles(w)
            et, ep = basis(th, ph)
            field = aV[0] * et + aH[0] * ep
            et2, ep2 = basis(th2, ph2)
            g1, r1 = E.NearPat(p, nec[(key, "2g4")], fc, [th2], [ph2], [L2], p.Rt, None).element_responses(
                np.array([th2]), np.array([ph2]), np.array([field @ et2]), np.array([field @ ep2]))
            f = np.exp(-1j * k0 * (L2 - L)) * (L / L2)
            rigid = max(rigid, float(np.max(np.abs(np.append(g - g1 * f, r - r1 * f))) / np.max(np.abs(g1))))
    return far, rigid


def synthesis(args):
    head = X.R.known("head", args[0] if args else "XT40W40r_p2", X.CFG)[0]
    nec, cfg = X.load_nec(), X.CFG[head]
    looks, base, cond = cfg["looks"], dict(cfg.get("est") or {}), conditions()["geom"]
    parts = [E.look_parts(lk) for lk in looks]
    far, rigid = check_pattern(nec, looks, 2.437e9)
    print(f"# head {head}, looks {[p[0] for p in parts]}, backend {'gpu' if E.GPU else 'numpy'}")
    print(f"check 1 (far field = plane wave x move phase): largest relative deviation {far:.2e}")
    print(f"check 2 (moved head = source moved the other way): largest relative deviation {rigid:.2e}")
    print("check 3: dist_m az el | per look: geometric parallax az el | moved head, peak az el | camera moved instead, peak "
          "az el | plane waves, peak az el   (deg; peaks relative to the direction seen from the look's ring centre)")
    still = dict(cond, use_disp=False)                   # spherical waves, the head does not move
    plane = dict(still, near=False)                      # plane waves, the head does not move
    da, de = [v.ravel() for v in np.meshgrid(DA, DE, indexing="ij")]
    worst, curve, px, pn = {}, {}, {}, {}

    def peak(sc, cnd, pts, li):
        """Peak of look li's own map on the scan points."""
        res = E.eval_maps(sc, nec, looks, cnd, est_kw=base, grid=pts, pats_x=px, pats_np=pn, keep_looks=True)
        k = int(np.argmax(E.to_np(res["look_ll"][li])[0, 0]))
        return np.degrees(da[k]), np.degrees(de[k])

    for dist in DISTS:
        for az_d, el_d in CAMS:
            az, el = np.radians(az_d), np.radians(el_d)
            sc = camera_scene(dist, az, el, 0, 0)
            cells = []
            for li, (_, _, disp) in enumerate(parts):
                w = dist * unit(az, el) - (np.zeros(3) if disp is None else disp)       # yaw 0: head frame = room axes
                d2 = float(np.linalg.norm(w))
                az2, el2 = np.arctan2(w[1], w[0]), np.arcsin(w[2] / d2)
                gaz = np.degrees((az2 - az + np.pi) % (2.0 * np.pi) - np.pi)
                gel = np.degrees(el2 - el)
                pts = NODE[None, :] + d2 * unit(az2 + da, el2 + de)
                sc2 = camera_scene(d2, az2, el2, 0, 0)
                field = basis(np.pi / 2.0 - el, az)[0]                                    # the first camera's field vector
                et2, ep2 = basis(np.pi / 2.0 - el2, az2)
                sc2.paths["a"][0, 0, :, 0] = (field @ et2) / d2, (field @ ep2) / d2
                a, b, c = peak(sc, cond, pts, li), peak(sc2, still, pts, li), peak(sc2, plane, pts, li)
                worst[dist] = max(worst.get(dist, 0.0), abs(a[0] - b[0]), abs(a[1] - b[1]))
                curve[dist] = max(curve.get(dist, 0.0), abs(a[0] - c[0]), abs(a[1] - c[1]))
                cells.append(f"{gaz:+5.1f} {gel:+5.1f} | {a[0]:+5.1f} {a[1]:+5.1f} | {b[0]:+5.1f} {b[1]:+5.1f} | {c[0]:+5.1f} {c[1]:+5.1f}")
            print(f"{dist:.1f} {az_d:3d} {el_d:+3d} || " + " || ".join(cells), flush=True)
    for dist in DISTS:
        print(f"largest difference at {dist:.1f} m: moved head against camera moved instead {worst[dist]:.1f} deg, "
              f"moved head against plane waves {curve[dist]:.1f} deg  (scan step 0.5 deg)")


# ---- estimators ------------------------------------------------------------------------------------------------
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


def estimators(args):
    head = X.R.known("head", args[0] if args else "XT40W40r_p2", X.CFG)[0]
    seeds = [int(s) for s in (args[1] if len(args) > 1 else "0,1,2").split(",")]
    nproc = int(args[2]) if len(args) > 2 else 1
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


COMMANDS = {"synthesis": synthesis, "estimators": estimators}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        raise SystemExit(__doc__)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
