"""Tools that every check module uses: the result line of a check, points and boxes of a shape, the nod turn, the
films."""
import math
import os

import cadquery as cq
import numpy as np

import printed_parts as P
import receiver_geometry as M

CAD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))         # hardware/cad
FAILS, WARNS = [], []
NODS = range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1)


def ok(cond, label, detail, warn=False):
    tag = "ok " if cond else ("WARN" if warn else "FAIL")
    print(f"  [{tag}] {label}: {detail}")
    if not cond:
        (WARNS if warn else FAILS).append(label)


def bbox(s):
    b = s.BoundingBox()
    return np.array([b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax])


def pts(s, tol=0.3):
    v, _ = s.tessellate(tol, 0.3)
    return np.array([[p.x, p.y, p.z] for p in v])


def nod(shape, deg):
    """Turn a head part about the pivot axis (y through z = ZP). + = looks down (top goes to +x), as ring_antenna_nec2."""
    return shape.rotate(cq.Vector(0, 0, P.ZP), cq.Vector(0, 1, P.ZP), deg)


def nod_pts(a, deg):
    t = math.radians(deg)
    x, z = a[:, 0], a[:, 2] - P.ZP
    return np.stack([math.cos(t) * x + math.sin(t) * z, a[:, 1], -math.sin(t) * x + math.cos(t) * z + P.ZP], axis=1)


def film_grids():
    out = []
    for k in range(17):
        g = M.film_corners(k)
        u = np.linspace(0, 1, 7)
        out.append(np.array([g[0] + (g[1] - g[0]) * i + (g[3] - g[0]) * j for i in u for j in np.linspace(0, 1, 15)]))
    return out


def seg_pts(poly, n=60):
    poly = np.asarray(poly, float)
    return np.concatenate([poly[i] + (poly[i + 1] - poly[i]) * np.linspace(0, 1, n)[:, None] for i in range(len(poly) - 1)])


def film_sheet(k, th=0.25, grow=0.0):
    """Film k with its tape as a thin sheet on the face of the fin that looks up (upper fins -t, lower fins +t, centre +x)."""
    if k == 16:
        return P.B(P.FIN_T / 2, P.FIN_T / 2 + th, -4.5 - grow, 4.5 + grow, -17.5 - grow, 17.5 + grow)
    t0, t1 = (-P.FIN_T / 2 - th, -P.FIN_T / 2) if k % 2 == 0 else (P.FIN_T / 2, P.FIN_T / 2 + th)
    return P.place_ring(P.B(55.5 - grow, 64.5 + grow, t0, t1, -17.5 - grow, 17.5 + grow), k)


def clearance_world(W):
    """The parts without their press features: crush ribs, crush pegs, ridges, bumps and pillars that are
    meant to touch a part with interference are left out or just touch, so that the clearance sweeps of sections A-D
    see the plain gaps; section G checks the presses themselves."""
    Wc = dict(W)
    Wc["H2_box_lid"] = P.box_lid(press=False)
    Wc["H3_sp16t_bridge"] = P.sp16t_bridge(press=False)
    Wc["H9_plate_upper"] = P.upper_plate(press=False)
    Wc["H16_plate_lower"] = P.lower_plate(press=False)
    Wc["H15_centre_strip"] = P.centre_strip(press=False)
    Wc["H25_column_clip"] = P.column_clip(press=False)
    for i, rail in enumerate(P.rails(press=False)):
        Wc[f"H8_rail_{i + 1}"] = rail
    for i in range(len(P.POST_PTS)):
        Wc[f"H13a_post_{i + 1}"] = P.post_lower(i, press=False)
    Wc["H17_lock_ring_upper"] = P.lock_ring(1, crush=False)
    Wc["H18_lock_ring_lower"] = P.lock_ring(-1, crush=False)
    Wc["B6_bank_sleeve"] = P.bank_sleeve(press=False)
    Wc["B8_groove_cover"] = P.groove_cover(press=False)
    return Wc
