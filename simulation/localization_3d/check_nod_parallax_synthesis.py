"""Does the spherical-wave synthesis put the whole parallax of a nod into the data?  One spot in free space, the direct path
only, no noise and no errors (plan simulation/계획_2026-12-22_평평한_고리와_지금_머리_비교.md, section 2).
[simulation, check of the code: not evidence about the receiver]

A nod moves the ring centre (run_room_localization.nod), so a camera at distance L is seen from every look in a slightly
different direction: the geometric parallax is the angle between the camera seen from the spot and seen from the look's ring
centre (about 8.6 degrees for the 75 mm of a 40 degree nod at 0.5 m).  Three checks of estimator_engine.NearPat:
  1  far away (L = 100 km) the spherical-wave response of every look equals the plane-wave response times exp(j k u.d),
     the factor the plane-wave synthesis uses for the move
  2  a head moved by d and a source at w answer like a head that did not move and a source at w - d (the same field
     vector), up to the phase and the amplitude of the longer or shorter way
  3  the same through the whole synthesis and the estimator: the data of each look from a camera at 0.5 / 1.0 / 1.5 m are
     read by the estimator as it is (plane waves, every look at the spot position) like the data of a head that did
     not move from a camera put where the first camera is seen from that look's ring centre (camera - d, the same
     field vector).  Both are scanned on the same points around that direction (+-8 degrees in azimuth and elevation,
     0.5 degree steps).  The peak of one look alone need not sit on the true direction (a single look of this head
     is ambiguous in places, the estimator steers plane waves and has the room's wall images in its model), but the
     two peaks have to agree.  The third peak is plane-wave data from that direction: what the curvature of the wave
     front inside the head does to a single look.

Usage: python3 localization_3d/check_nod_parallax_synthesis.py [head, default XT40W40r_p2]
Environment: NEC_FILES, PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1 (ENG_GPU=0 for the CPU)
Output (stdout): the largest deviations of checks 1 and 2; for check 3 per camera and look the geometric parallax
(azimuth, elevation; degrees) and the three peaks (moved head, head that did not move with the camera moved the other
way, plane waves; all relative to the direction seen from the look's ring centre), then per distance the largest
difference between the first two peaks and between the first and the third."""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers the configurations in X.CFG)
import compare_nod_shift_estimators as C  # noqa: E402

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


def main():
    head = sys.argv[1] if len(sys.argv) > 1 else "XT40W40r_p2"
    nec, cfg = X.load_nec(), X.CFG[head]
    looks, base, cond = cfg["looks"], dict(cfg.get("est") or {}), C.conditions()["geom"]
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

    for dist in C.DISTS:
        for az_d, el_d in CAMS:
            az, el = np.radians(az_d), np.radians(el_d)
            sc = C.camera_scene(dist, az, el, 0, 0)
            cells = []
            for li, (_, _, disp) in enumerate(parts):
                w = dist * C.unit(az, el) - (np.zeros(3) if disp is None else disp)       # yaw 0: head frame = room axes
                d2 = float(np.linalg.norm(w))
                az2, el2 = np.arctan2(w[1], w[0]), np.arcsin(w[2] / d2)
                gaz = np.degrees((az2 - az + np.pi) % (2.0 * np.pi) - np.pi)
                gel = np.degrees(el2 - el)
                pts = C.NODE[None, :] + d2 * C.unit(az2 + da, el2 + de)
                sc2 = C.camera_scene(d2, az2, el2, 0, 0)
                field = basis(np.pi / 2.0 - el, az)[0]                                    # the first camera's field vector
                et2, ep2 = basis(np.pi / 2.0 - el2, az2)
                sc2.paths["a"][0, 0, :, 0] = (field @ et2) / d2, (field @ ep2) / d2
                a, b, c = peak(sc, cond, pts, li), peak(sc2, still, pts, li), peak(sc2, plane, pts, li)
                worst[dist] = max(worst.get(dist, 0.0), abs(a[0] - b[0]), abs(a[1] - b[1]))
                curve[dist] = max(curve.get(dist, 0.0), abs(a[0] - c[0]), abs(a[1] - c[1]))
                cells.append(f"{gaz:+5.1f} {gel:+5.1f} | {a[0]:+5.1f} {a[1]:+5.1f} | {b[0]:+5.1f} {b[1]:+5.1f} | {c[0]:+5.1f} {c[1]:+5.1f}")
            print(f"{dist:.1f} {az_d:3d} {el_d:+3d} || " + " || ".join(cells), flush=True)
    for dist in C.DISTS:
        print(f"largest difference at {dist:.1f} m: moved head against camera moved instead {worst[dist]:.1f} deg, "
              f"moved head against plane waves {curve[dist]:.1f} deg  (scan step 0.5 deg)")


if __name__ == "__main__":
    main()
