"""Section A, antennas: the parts hold every film where the simulations have it, and plastic, cables and metal keep their
distance."""
import math

import cadquery as cq
import numpy as np

import printed_parts as P
import receiver_geometry as M
from checks.common import bbox, nod_pts, ok, pts, seg_pts
from checks.bought_parts import motor_box, power_bank_box


def antennas_and_box(W):
    """Films, fins, ring plates, column, rails, box and nod axis against receiver_geometry.py."""
    err_c, err_a = 0.0, 0.0
    for k in range(16):
        phi = 2 * math.pi * k / 16
        want_c = np.array([60 * math.cos(phi), 60 * math.sin(phi), 40.0 if k % 2 == 0 else -40.0])
        sl = math.radians(45.0 if k % 2 == 0 else -45.0)
        t = np.array([-math.sin(phi), math.cos(phi), 0.0])
        want_a = math.cos(sl) * np.array([0, 0, 1.0]) + math.sin(sl) * t
        c = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 0), k).toTuple()
        e = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple()
        err_c = max(err_c, float(np.linalg.norm(np.array(c) - want_c)))
        err_a = max(err_a, float(np.linalg.norm((np.array(e) - np.array(c)) - want_a)))
        g = M.film_corners(k)
        err_c = max(err_c, float(np.linalg.norm(g.mean(axis=0) - want_c)))
    ok(err_c < 0.01 and err_a < 1e-3, "16 elements", f"film centres r 60 at z +-40 (max error {err_c:.3f} mm), "
       f"long axis +-45 deg in the tangential plane (max error {err_a:.4f})")
    fb = np.array([bbox(W[f"H10_fin_{k:02d}"]) for k in range(16)])
    up, lo = fb[0::2], fb[1::2]
    ok(np.all(up[:, 4] < P.UP_Z0) and np.all(up[:, 5] > P.UP_Z1) and np.all(lo[:, 4] < P.LO_Z0) and np.all(lo[:, 5] > P.LO_Z1)
       and np.all(up[:, 4] > P.RING_TOP[1] + 1.0) and np.all(lo[:, 4] > P.RING_TOP[-1] + 1.0), "fins through their own plates",
       f"upper fins z {up[:, 4].min():.2f}..{up[:, 5].max():.2f}, lower fins z {lo[:, 4].min():.2f}..{lo[:, 5].max():.2f}; "
       f"tails {up[:, 4].min() - P.RING_TOP[1]:.2f} / {lo[:, 4].min() - P.RING_TOP[-1]:.2f} mm over the twist rings")
    ear = []
    for k in range(16):
        e = P.place_ring(P.B(P.EAR_U[0], P.EAR_U[1], -P.FIN_T / 2, P.FIN_T / 2, P.EAR_W0, P.EAR_W1), k)
        ear.append(bbox(e)[4] - (P.UP_Z1 if k % 2 == 0 else P.LO_Z1))
    ok(max(abs(v) for v in ear) < 0.01, "fin ears rest on the plate tops (height stop)", f"lowest ear point - plate top: "
       f"{min(ear):+.3f}..{max(ear):+.3f} mm")
    cf = bbox(W["H10_fin_16"])
    ok(np.allclose(cf, [-0.9, 0.9, -7, 9.5, P.CFIN_TAIL, 20], atol=0.05), "centre fin (reference, upright at the centre)",
       f"{np.round(cf, 2).tolist()} (longer tail for the pin, ear on +y)")
    for n, z0, z1, tier in (("H9_plate_upper", P.UP_Z0, P.UP_Z1, 1), ("H16_plate_lower", P.LO_Z0, P.LO_Z1, -1)):
        b = bbox(W[n])
        disc = bbox(W[n].intersect(P.B(-80, 80, -80, 80, z0 - 0.001, z1 + 1.0)))
        ok(abs(b[1] - M.PLATE_R) < 0.05 and abs(disc[4] - z0) < 0.05 and abs(b[5] - z1) < 0.05 and abs(b[4] - P.RING_TOP[tier]) < 0.05, n,
           f"r {b[1]:.2f}, disc z {disc[4]:.2f}..{b[5]:.2f}, 3 bosses down to the twist ring at z {b[4]:.2f}")
    col = W["H7_column"]
    cb = bbox(col)
    ok(cb[4] <= M.Z_TOP and abs(cb[5] + 1) < 0.05, "column", f"z {cb[4]:.1f}..{cb[5]:.1f} (lid to the centre strip)")
    for i, (y0, y1) in enumerate(P.RAILS):
        rb = bbox(W[f"H8_rail_{i + 1}"])
        ok(np.allclose(rb[:4], [P.RAIL_X[0], P.RAIL_X[1], y0, y1], atol=0.05) and rb[4] <= M.Z_TOP and abs(rb[5] - P.UP_Z1) < 0.05,
           f"rail {i + 1}", f"x {rb[0]:.1f}..{rb[1]:.1f}, y {rb[2]:.2f}..{rb[3]:.2f}, z {rb[4]:.1f}..{rb[5]:.1f}")
    tray, lid = bbox(W["H1_box_tray"]), bbox(W["H2_box_lid"])
    env = [min(tray[0], lid[0]), max(tray[1], lid[1]), min(tray[2], lid[2]), max(tray[3], lid[3]), min(tray[4], lid[4]), max(tray[5], lid[5])]
    mb = [M.BOX[0], M.BOX[1], M.BOX[2], M.BOX[3], M.Z_BOT, M.Z_TOP]
    ok(np.allclose(env, mb, atol=0.05), "box outside (top 88.9 mm under the centre plane = sim xrk2j)", f"{np.round(env, 2).tolist()}")
    ok(abs(P.ZP - M.PIVOT[2]) < 1e-6, "pivot", f"z {P.ZP:.3f} (model {M.PIVOT[2]:.3f}), axis y through x = 0")
    hb, tb = bbox(W["H4_hub_right"]), bbox(W["H5_trunnion_left"])
    ok(abs((hb[4] + hb[5]) / 2 - P.ZP) < 0.05 and abs((hb[0] + hb[1]) / 2) < 0.05 and abs((tb[4] + tb[5]) / 2 - P.ZP) < 0.05,
       "hub and trunnion on the pivot axis", f"hub z {(hb[4] + hb[5]) / 2:.2f}, trunnion z {(tb[4] + tb[5]) / 2:.2f}")


def film_and_cable_gaps(W, allfilm):
    """Parts that are not the antenna frame, the posts and the film edges against the films and the antenna cables."""
    frame = {"H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2",
             "H17_lock_ring_upper", "H18_lock_ring_lower"} | \
        {f"H10_fin_{k:02d}" for k in range(17)} | {f"H13{c}_post_{i + 1}" for c in "ab" for i in range(len(P.POST_PTS))}
    worst = []
    for n, s in W.items():
        if n in frame or n == "H21_head_cover" or P.PARTS.get(n, (None, ""))[1] in ("tool", "base", "wall"):
            continue                                   # the cover: section D and simulation/결과_머리_덮개.md
        a = pts(s)
        d = np.min(np.linalg.norm(a[:, None, :] - allfilm[None, ::3, :], axis=2))
        worst.append((n, d))
    bad = [w for w in worst if w[1] < 15.0]
    near = min(worst, key=lambda w: w[1])
    ok(not bad, "head parts that are not the antenna frame keep 15 mm from the films (the cover H21: see D)",
       f"nearest {near[0]} {near[1]:.1f} mm" if not bad else ", ".join(f"{n} {d:.1f} mm" for n, d in bad))
    # cables in the tier planes (on the plate tops) against the posts. The foot of an upper piece lies on the lower plate, like
    # the cables: there it is enough that a cable passes
    cab = [seg_pts(M.rib(k)) for k in range(16)] + [seg_pts(M.spine(1)), seg_pts(M.spine(-1)), seg_pts(M.ref_cable())]
    dmin, dfoot = 1e9, 1e9
    for name in (f"H13{c}_post_{i + 1}" for c in "ab" for i in range(len(P.POST_PTS))):
        pp = pts(W[name], 0.2)
        for c in cab:
            d = np.linalg.norm(pp[:, None, :] - c[None, :, :], axis=2).min(axis=1)
            foot = (pp[:, 2] > P.LO_Z1 - 0.01) & (pp[:, 2] < P.LO_Z1 + P.POST_FOOT + 0.01) if "b_" in name else np.zeros(len(pp), bool)
            dmin = min(dmin, float(d[~foot].min()))
            dfoot = min(dfoot, float(d[foot].min())) if foot.any() else dfoot
    ok(dmin >= 0.55 + 2.0 and dfoot >= 0.55, "posts clear of the cable paths",
       f"min {dmin:.1f} mm from a cable centre line (cable r 0.55), the feet on the lower plate {dfoot:.2f} mm")
    # Molex application specification AS-1461530100: route the cable 5 mm or more from the film edge. A cable must start
    # at its own film, so its first 5 mm are left out; every other film counts along the whole cable
    grid = np.linspace(0.0, 1.0, 30)

    def film_pts(k):
        c = np.array(M.film_corners(k, 0.0), float)
        return np.array([c[0] + a * (c[1] - c[0]) + b * (c[3] - c[0]) for a in grid for b in grid])

    fp = {k: film_pts(k) for k in range(17)}
    d_own, d_other = 1e9, 1e9
    fine = [seg_pts(M.rib(k), 400) for k in range(16)] + [seg_pts(M.spine(1), 400), seg_pts(M.spine(-1), 400), seg_pts(M.ref_cable(), 400)]
    for k, c in enumerate(fine):
        own = k if k < 16 else (16 if k == 18 else None)
        run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        for j in range(17):
            dj = np.min(np.linalg.norm(c[:, None, :] - fp[j][None, :, :], axis=2), axis=1)
            if j == own:
                d_own = min(d_own, float(dj[run >= 5.0].min()))
            else:
                d_other = min(d_other, float(dj.min()))
    ok(d_own >= 5.0 and d_other >= 5.0, "cables 5 mm or more from the film edges (Molex application specification)",
       f"own film after the first 5 mm of cable: {d_own:.1f} mm; films of other elements: {d_other:.1f} mm")


def metal_to_films(allfilm):
    """Gearbox, motor and power bank: below the box top, and their distance to the films at every nod."""
    gearbox = (-20.0, 20.0, P.GB_PLANE - P.GB_HUB, P.GB_PLANE - P.GB_HUB + 35.8, P.GB_BOT, P.GB_TOP)
    motor, bank = motor_box(), power_bank_box()
    for name, b in (("gearbox", gearbox), ("motor", motor), ("power bank", bank)):
        corners = np.array([[x, y, z] for x in np.linspace(b[0], b[1], 5) for y in np.linspace(b[2], b[3], 5)
                            for z in np.linspace(b[4], b[5], 7)])
        dmin, at = 1e9, 0
        for deg in range(-40, 41, 5):
            g = nod_pts(allfilm, deg)
            d = float(np.min(np.linalg.norm(g[:, None, :] - corners[None, :, :], axis=2)))
            if d < dmin:
                dmin, at = d, deg
        ok(b[5] < M.Z_TOP, f"metal: {name} below the box top", f"top z {b[5]:.1f}")
        ok(dmin > 80.0, f"metal: {name} to the films (rule: 80 mm)", f"nearest film {dmin:.0f} mm at {at:+d} deg", warn=True)
    ok(bank[5] <= -200.0, "power bank 200 mm or more under the ring plane", f"top z {bank[5]:.1f}")


def base_plastic_to_films(W, allfilm):
    """Printed base parts (PLA, not in the simulation) keep 40 mm from the films at every nod."""
    bp = np.concatenate([pts(W[n], 0.6) for n in ("B2_deck_towers", "B3_tower_cover", "B5_tower_cap", "B1_plinth_tray")])
    dmin, at = 1e9, 0
    for deg in range(-40, 41, 5):
        g = nod_pts(allfilm[::2], deg)
        d = float(np.min(np.linalg.norm(g[:, None, :] - bp[None, ::2, :], axis=2)))
        if d < dmin:
            dmin, at = d, deg
    ok(dmin >= 40.0, "printed base parts to the films (plastic)", f"nearest {dmin:.0f} mm at {at:+d} deg (need 40)")
