"""Section C: every part gets to its place. The other checks look at the parts where they end up; a plate can fit
there and still not go on (the lower ring plate once had holes of 4.8 mm for legs with heads of 8 mm). Here each part
comes straight in from the side it is put on in ../../조립_순서.md, past everything that stands there by then."""
import numpy as np

import printed_parts as P
from checks.common import ok

PX = 0.1         # mm between the lines that are looked along; an overlap narrower than two of them is not reported
TOUCH = 0.05     # mm; faces that lie on each other at the end of the way may differ by the tolerance of the mesh

UPPER = tuple(f"H10_fin_{k:02d}" for k in range(0, 16, 2))
LOWER = tuple(f"H10_fin_{k:02d}" for k in range(1, 16, 2))
LEGS_LOW = tuple(f"H13a_post_{i}" for i in (1, 2, 3))
LEGS_UP = tuple(f"H13b_post_{i}" for i in (1, 2, 3))
LOWER_RING = ("H16_plate_lower", "H18_lock_ring_lower") + LOWER
UPPER_RING = ("H9_plate_upper", "H17_lock_ring_upper") + UPPER

# (step, what comes in, from which side, the parts that come in together). Everything listed before it in the same
# group stands there already; the finished frame comes in with the lid, the finished head with the head box
FRAME = (("D1", "lid", "+z", ("H2_box_lid",)), ("D1", "column", "+z", ("H7_column",)),
         ("D1", "column clip", "+x", ("H25_column_clip",)), ("D2", "column sleeve", "+z", ("H11_column_sleeve",)),
         ("D3", "lower legs", "+z", LEGS_LOW), ("D4", "rail buttress", "+z", ("H12_rail_buttress",)),
         ("D4", "rails", "+z", ("H8_rail_1", "H8_rail_2")), ("D6", "lower ring", "+z", LOWER_RING),
         ("D6", "upper legs", "+z", LEGS_UP), ("D8", "centre strip", "+z", ("H15_centre_strip",)),
         ("D8", "centre fin", "+z", ("H10_fin_16",)), ("D9", "upper ring", "+z", UPPER_RING))
ON_LID = tuple(n for w in FRAME for n in w[3])
BOX = (("C1", "tray", "+z", ("H1_box_tray",)), ("C6", "clamp of the motor driver", "+z", ("H20_tmc_finger",)),
       ("C11", "hub", "+y", ("H4_hub_right",)), ("C12", "hollow shaft", "-y", ("H5_trunnion_left",)),
       ("C10", "shelf of the SP16T", "+z", ("H3_sp16t_bridge",)), ("D12", "lid with the antennas", "+z", ON_LID),
       ("F4", "cord ring", "+y", ("H23_drum",)), ("G5", "head cover", "+z", ("H21_head_cover",)))
HEAD = tuple(n for w in BOX[:-1] for n in w[3])
BASE = (("E1", "tray", "+z", ("B1_plinth_tray",)), ("E8", "sleeve of the power bank", "+z", ("B6_bank_sleeve",)),
        ("E7", "deck", "+z", ("B2_deck_towers",)), ("F4", "head", "+z", HEAD),
        ("F4", "groove cover", "-y", ("B8_groove_cover",)), ("F5", "bearing cap", "+z", ("B5_tower_cap",)),
        ("F9", "tower cover", "+y", ("B3_tower_cover",)))
SNAPS = {"H25_column_clip"}      # its two noses spring over the column (print_rules, rattle): not a straight way

AXIS = {"x": 0, "y": 1, "z": 2}


def mesh(shape):
    """Triangles (n, 3, 3) of a solid."""
    v, t = shape.tessellate(0.02, 0.1)
    return np.array([p.toTuple() for p in v], float)[np.array(t, int)]


def along(tri, side):
    """The same triangles seen along the way: two coordinates across it, then the one that grows toward the outside."""
    k = AXIS[side[1]]
    a, b = [i for i in range(3) if i != k]
    return np.stack([tri[..., a], tri[..., b], tri[..., k] * (1.0 if side[0] == "+" else -1.0)], -1)


def depth_map(tri, x0, y0, nx, ny, far):
    """On lines PX apart: the point of the triangles furthest out (far) or furthest in; nan where there is none."""
    best = np.full(nx * ny, -np.inf)
    sign = 1.0 if far else -1.0
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    j0 = np.clip(np.ceil((tri[..., 1].min(1) - y0) / PX), 0, ny).astype(int)
    j1 = np.clip(np.floor((tri[..., 1].max(1) - y0) / PX), -1, ny - 1).astype(int)
    keep = (np.abs(det) > 1e-9) & (j1 >= j0) & (tri[..., 0].max(1) > x0) & (tri[..., 0].min(1) < x0 + nx * PX)
    tri, det, j0, rows = tri[keep], det[keep], j0[keep], (j1 - j0 + 1)[keep]
    for part in np.array_split(np.arange(len(tri)), max(1, int(rows.sum() // 200000) + 1)):
        if not len(part):
            continue
        i = np.repeat(part, rows[part])                                     # one entry for every row a triangle crosses
        first = np.repeat(np.cumsum(rows[part]) - rows[part], rows[part])
        j = j0[i] + np.arange(len(i)) - first
        y = y0 + j * PX
        lo, hi = np.full(len(i), np.inf), np.full(len(i), -np.inf)
        for p, q in ((0, 1), (1, 2), (2, 0)):
            (xp, yp), (xq, yq) = tri[i, p, :2].T, tri[i, q, :2].T
            cross = (np.minimum(yp, yq) <= y) & (y < np.maximum(yp, yq))
            x = xp + (y - yp) / np.where(yq == yp, 1.0, yq - yp) * (xq - xp)
            lo, hi = np.where(cross, np.minimum(lo, x), lo), np.where(cross, np.maximum(hi, x), hi)
        k0, k1 = (np.clip(np.ceil((v - x0) / PX), 0, nx).astype(int) for v in (lo, hi))    # columns inside the triangle
        n = np.maximum(k1 - k0, 0)
        i, j, y, k0 = (np.repeat(v, n) for v in (i, j, y, k0))
        k = k0 + np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n)
        x = x0 + k * PX
        p, q, r = tri[i, 0], tri[i, 1], tri[i, 2]
        u = ((x - p[:, 0]) * (r[:, 1] - p[:, 1]) - (r[:, 0] - p[:, 0]) * (y - p[:, 1])) / det[i]
        w = ((q[:, 0] - p[:, 0]) * (y - p[:, 1]) - (x - p[:, 0]) * (q[:, 1] - p[:, 1])) / det[i]
        np.maximum.at(best, k * ny + j, sign * (p[:, 2] + u * (q[:, 2] - p[:, 2]) + w * (r[:, 2] - p[:, 2])))
    return np.where(np.isfinite(best), sign * best, np.nan).reshape(nx, ny)


def in_the_way(moving, standing, side):
    """Area (mm2) in which a standing part lies in front of the moving one on its way in, and how far in front (mm)."""
    m, s = along(moving, side), along(standing, side)
    lo = np.maximum(m[..., :2].min((0, 1)), s[..., :2].min((0, 1)))
    hi = np.minimum(m[..., :2].max((0, 1)), s[..., :2].max((0, 1)))
    if (hi - lo < 2 * PX).any() or s[..., 2].max() < m[..., 2].min() + TOUCH:
        return 0.0, 0.0
    nx, ny = np.ceil((hi - lo) / PX).astype(int) + 1
    x0, y0 = lo + (0.0137 * PX, 0.0291 * PX)                              # off the edges of the parts
    front = depth_map(s, x0, y0, nx, ny, True) - depth_map(m, x0, y0, nx, ny, False)
    hit = front > TOUCH
    wide = hit[1:-1, 1:-1] & hit[:-2, 1:-1] & hit[2:, 1:-1] & hit[1:-1, :-2] & hit[1:-1, 2:]     # more than one line
    return float(hit.sum()) * PX * PX if wide.any() else 0.0, float(np.nanmax(np.where(hit, front, 0.0)))


def ways_in(W):
    """All the ways of the frame on the lid, of the box and of the base, and one that has to be found blocked."""
    tris, bad, pairs, count = {}, [], 0, 0

    def tri(n):
        if n not in tris:
            tris[n] = mesh(W[n])
        return tris[n]
    for group in (FRAME, BOX, BASE):
        there = []
        for step, what, side, names in group:
            for m in names:
                for s in there:
                    if m in SNAPS:
                        continue
                    area, front = in_the_way(tri(m), tri(s), side)
                    pairs += 1
                    if area > 0.0:
                        bad.append(f"{step} {what}: {s} stands {front:.1f} mm in front of {m} ({area:.1f} mm2)")
            there += names
            count += 1
    ok(not bad, "every part goes straight in to its place", "; ".join(bad) if bad else
       f"{count} ways in the order of assembly, {pairs} pairs of parts, looked along on lines {PX} mm apart")
    area, _ = in_the_way(tri("H16_plate_lower"), tri(LEGS_UP[0]), "+z")
    ok(area > 0.0, "the same look finds a way that is blocked", f"a leg in one piece: its head would cover "
       f"{area:.0f} mm2 of the lower plate round the hole of {P.POST_W1 + 0.3:.1f} mm")
