"""Can the fingers that carry a part stay clear of everything else, from the start of its way in to its place?

    check_hands.py OUT.json [I N [STEP,STEP...]]        one slice of N; the scene is built from the CAD first

The film moves every part along the way a person would.  For each of these moves the program looks for one grip that
works at every point of the way: two fingers that pinch the part (tip radius 7 mm, then 8 mm for 55 mm) with the
closed hand behind them (radius 36 mm, or the hand laid flat, 86 x 44 mm).  The last PUSH millimetres may also be done by one
fingertip on top of the part, or by a blunt tool.  Wide or heavy parts need a grip on two opposite sides at once.
What is measured is the smallest gap between the hand and any other part that is there at that moment.
Wires give way, so they are measured apart.  Screws, nuts and plugs are not carried parts: they are left out here.
"""
import copy
import json
import re
import sys
import time

import numpy as np
import vtk
from numba import njit
from scipy.spatial import cKDTree
from vtk.util.numpy_support import vtk_to_numpy

import make_assembly_video as film
from assembly_play import State, apply
from assembly_steps import STEPS
from scene_items import SCENE

PUSH = 5.0            # mm before the end that may be pushed instead of carried
SQUASH = 1.5          # mm a fingertip gives way on the part it holds
WIDEST = 85.0         # mm two fingers of one hand can span
ENOUGH = 2.0          # mm of room that also suits a larger hand
MOST = 1800           # grips that are followed along the whole way
STEP_MM = 1.6         # spacing of the points that stand for a surface
UNREAL = ("guide_", "wall", "towel", "prop_no", "prop_hold", "prop_cables", "prop_tag", "test_", "cord_marks", "prop_driver",
          "prop_thin", "prop_key", "prop_thread")
FASTENER = re.compile(r"^(N|S|BP)\d")
NOT_CARRIED = re.compile(r"^(jplug|usb_plug|usbc|motor_plug|film_|cap|washer|pig_sma|p1_tape|marker|prop_pick|prop_weight|prop_block|dip$)")
HEAD_TILTS = ("F7", "G1a", "G1b", "G2+G3", "G6")              # the head is nodded or tipped, nothing goes in
HOLD = {"D6": "H16_plate|H13b", "D7a": "H2_box_lid", "D9": "H9_plate", "D12a": "H2_box_lid", "F1": "H1_box_tray|H2_box_lid",
        "F4b": "H1_box_tray|H2_box_lid", "C10b": "H3_|sp16t$", "D7c": "H3_|sp16t$", "E7": "B2_", "F2": "B2_", "F3b": "B2_", "C11a": "H4_",
        "C3b": "carrier|att2|wago", "D3": "H13a", "F5": "H6_|B5_"}
TWO_HANDS = {("C1a", "H1_box_tray"), ("D1", "H2_box_lid"), ("D6", "H16_plate_lower"), ("D7a", "H2_box_lid"), ("D9", "H9_plate_upper"),
             ("D12a", "H2_box_lid"), ("E1", "B1_plinth_tray"), ("E5", "B2_deck_towers"), ("E7", "B2_deck_towers"), ("F1", "H1_box_tray"),
             ("F1", "H2_box_lid"), ("F2", "B2_deck_towers"), ("F3b", "B2_deck_towers"), ("F4b", "H1_box_tray"), ("F4b", "H2_box_lid"),
             ("G5", "H21_head_cover")}


def fingers(scale=1.0):
    """Spheres of one finger as (distance from the tip, radius)."""
    return [(0.0, 7.0 * scale), (8.0, 7.6 * scale), (16.0, 8.0 * scale), (25.0, 8.0 * scale), (35.0, 8.0 * scale), (45.0, 8.0 * scale),
            (55.0, 8.0 * scale)]


def matrix(name):
    t = SCENE[name].actor.GetUserTransform()
    if t is None:
        return np.eye(4)
    return np.array([[t.GetMatrix().GetElement(i, j) for j in range(4)] for i in range(4)])


def is_wire(name):
    return SCENE[name].wire is not None or name.startswith(("pigtails", "jumper", "cord"))


@njit(cache=False)
def _count(tri, h):
    n = 0
    for t in range(len(tri)):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        k = int(max(np.sqrt(((b - a) ** 2).sum()), np.sqrt(((c - a) ** 2).sum()), np.sqrt(((c - b) ** 2).sum())) / h) + 1
        n += (k + 1) * (k + 2) // 2
    return n


@njit(cache=False)
def _fill(tri, h, out):
    n = 0
    for t in range(len(tri)):
        a, b, c = tri[t, 0], tri[t, 1], tri[t, 2]
        k = int(max(np.sqrt(((b - a) ** 2).sum()), np.sqrt(((c - a) ** 2).sum()), np.sqrt(((c - b) ** 2).sum())) / h) + 1
        for i in range(k + 1):
            for j in range(k + 1 - i):
                out[n] = a + (b - a) * (i / k) + (c - a) * (j / k)
                n += 1
    return n


@njit(cache=False)
def _hits(p, d, tri, out, limit):
    """Signed distances along the line p + s d at which it meets the triangles."""
    n = 0
    for t in range(len(tri)):
        a, e1, e2 = tri[t, 0], tri[t, 1] - tri[t, 0], tri[t, 2] - tri[t, 0]
        h = np.array([d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]])
        det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]
        if abs(det) < 1e-9:
            continue
        s = p - a
        u = (s[0] * h[0] + s[1] * h[1] + s[2] * h[2]) / det
        if u < 0 or u > 1:
            continue
        q = np.array([s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]])
        v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) / det
        if v < 0 or u + v > 1:
            continue
        if n < limit:
            out[n] = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / det
            n += 1
    return n


TRIS, POINTS = {}, {}


def local_tris(name):
    it = SCENE[name]
    key = (name, id(it.pd))
    if key not in TRIS:
        f = vtk.vtkTriangleFilter()
        f.SetInputData(it.pd)
        f.PassLinesOff()
        f.PassVertsOff()
        f.Update()
        o = f.GetOutput()
        TRIS[key] = np.zeros((0, 3, 3)) if not o.GetNumberOfPolys() else \
            vtk_to_numpy(o.GetPoints().GetData()).astype(float)[vtk_to_numpy(o.GetPolys().GetConnectivityArray()).reshape(-1, 3)]
    return TRIS[key]


def local_points(name):
    key = (name, id(SCENE[name].pd))
    if key not in POINTS:
        tri = local_tris(name)
        out = np.zeros((_count(tri, STEP_MM), 3)) if len(tri) else np.zeros((0, 3))
        if len(tri):
            _fill(tri, STEP_MM, out)
            out = np.unique(np.round(out / 0.8).astype(np.int32), axis=0) * 0.8
        POINTS[key] = out
    return POINTS[key]


def put(points, m):
    return points @ m[:3, :3].T + m[:3, 3]


class Around:
    """Everything that stands still around a move: distance from any point to its surface."""

    def __init__(self, clouds):
        clouds = [c for c in clouds if len(c)]
        self.tree = cKDTree(np.concatenate(clouds), leafsize=24, balanced_tree=False, compact_nodes=False) if clouds else None

    def gap(self, centres, radii):
        """centres (candidates, spheres, 3) -> smallest gap of each candidate"""
        if self.tree is None or not len(centres):
            return np.full(len(centres), 99.0)
        flat = centres.reshape(-1, 3)
        d, _ = self.tree.query(flat, distance_upper_bound=float(radii.max()) + 25.0)
        return (np.minimum(d, radii.max() + 25.0).reshape(centres.shape[:2]) - radii).min(1)


def directions(normal, n, turn=0.0):
    ref = np.array([1.0, 0, 0]) if abs(normal[0]) < 0.8 else np.array([0, 1.0, 0])
    u = np.cross(normal, ref)
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    w = np.arange(n) * 2 * np.pi / n + turn
    return np.cos(w)[:, None] * u + np.sin(w)[:, None] * v


def hand_spheres(mid, a, side, flat):
    """The closed hand behind the fingers: one ball, or nine balls when the hand is laid flat."""
    if not flat:
        return [(mid + a * 88.0, 36.0)]
    return [(mid + a * s + side * w, 22.0) for s in (74.0, 104.0, 134.0) for w in (-21.0, 0.0, 21.0)]


def pinches(held, rng, lines, turns, scale):
    """Two fingers on opposite faces of the held part. Returns centres (n, spheres, 3), radii, and the contact points."""
    tri = np.concatenate(held)
    nrm = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    area = np.linalg.norm(nrm, axis=1)
    ok = area > 1e-6
    tri, nrm, area = tri[ok], nrm[ok] / area[ok][:, None], area[ok]
    pick = rng.choice(len(tri), lines, p=np.sqrt(area) / np.sqrt(area).sum())
    uv = rng.random((lines, 2))
    uv[uv.sum(1) > 1] = 1 - uv[uv.sum(1) > 1]
    pts = tri[pick, 0] + (tri[pick, 1] - tri[pick, 0]) * uv[:, :1] + (tri[pick, 2] - tri[pick, 0]) * uv[:, 1:]
    buf, out, touch, presses = np.zeros(400), [], [], []
    F = fingers(scale)
    s_tip, r_f = np.array([f[0] for f in F]), np.array([f[1] for f in F])
    for p, n in zip(pts, nrm[pick]):
        k = _hits(p, n, tri, buf, 400)
        s = np.unique(np.round(buf[:k], 2))
        if len(s) == 0:
            continue
        for v in (s[0], s[-1]) if len(s) < 8 else s[:: max(1, len(s) // 6)]:
            presses.append((p + n * v, n))
            presses.append((p + n * v, -n))
        pairs = {(0, len(s) - 1)} | {(i, i + 1) for i in range(len(s) - 1)}
        for i, j in pairs:
            w = s[j] - s[i]
            if not 0.3 <= w <= WIDEST:
                continue
            c0, c1 = p + n * s[i], p + n * s[j]
            for a in directions(n, turns, rng.random() * 6.28):
                for back, off in ((0.0, r_f[0]), (4.0, np.sqrt(r_f[0] ** 2 - 16.0))):
                    f0 = (c0 - n * off + a * back) + a * s_tip[:, None]
                    f1 = (c1 + n * off + a * back) + a * s_tip[:, None]
                    out.append((f0, f1, (c0 + c1) / 2, a, n))
                    touch.append(((c0 + c1) / 2, a, w))
    return out, touch, presses, r_f


def grips(held, rng, lines, turns, scale, flat):
    raw, touch, presses, r_f = pinches(held, rng, lines, turns, scale)
    C, H = [], []
    for f0, f1, mid, a, n in raw:
        H.append(hand_spheres(mid, a, n if flat != 2 else np.cross(a, n), bool(flat)))
        C.append(np.concatenate([f0, f1, [c for c, _ in H[-1]]]))
    R = np.concatenate([r_f, r_f, [r for _, r in H[0]]]) if H else np.zeros(0)
    return np.array(C) if C else np.zeros((0, len(R), 3)), R, touch, presses


def better(sides, key, whole, early, how, balls, radii):
    """Keep the best grip on one side of a wide part: one for the whole way, one for all but the last PUSH millimetres."""
    old = sides.setdefault(key, [(-99.0, "", []), (-99.0, "", [])])
    for i, gap in enumerate((whole, early)):
        if gap > old[i][0]:
            old[i] = (gap, how, np.column_stack([balls, radii]).round(1).tolist())


def pushes(presses, away, rng, scale, tool, straight=0.5):
    """One fingertip (or a blunt stick) on a face that looks back along the way in."""
    F = fingers(scale) if not tool else [(0.0, 3.0), (6.0, 3.0), (14.0, 3.0), (24.0, 3.5), (36.0, 4.0), (50.0, 5.0), (65.0, 6.0), (80.0, 6.0)]
    s_tip, r_f = np.array([f[0] for f in F]), np.array([f[1] for f in F])
    C, touch = [], []
    for p, m in presses:
        if m @ away < straight:
            continue
        for tilt in (0.0, 0.5, 1.0):
            for side in directions(m, 1 if tilt == 0 else 8, rng.random() * 6.28):
                a = np.cos(tilt) * m + np.sin(tilt) * side
                hand = p + m * r_f[0] + a * (88.0 if not tool else 125.0)
                C.append(np.concatenate([p + m * r_f[0] + a * s_tip[:, None], hand[None]]))
                touch.append((p, a, 0.0))
    return np.array(C) if C else np.zeros((0, len(r_f) + 1, 3)), np.append(r_f, 36.0), touch


def moved(C, m):
    return C @ m[:3, :3].T + m[:3, 3]


def best_grip(C, R, touch, own, around, rel, floor, fingers_n):
    """Largest over the grips of the smallest gap over the way. Also the gap at every point for the grip that wins."""
    if not len(C):
        return None
    soft = np.where(np.arange(len(R)) < fingers_n, SQUASH, 0.0)
    keep = np.arange(len(C))
    d = own.gap(C, R - soft)
    keep = keep[d > 0]
    if floor is not None:
        low = np.min([(moved(C[keep], m)[:, :, 2] - R).min(1) for m in rel], axis=0) - floor
        keep = keep[low > -0.5]
    if not len(keep):
        return None
    if len(keep) > MOST:
        keep = keep[np.linspace(0, len(keep) - 1, MOST).astype(int)]
    return keep, np.array([around.gap(moved(C[keep], m), R) for m in rel])


def along(positions, times):
    """Points of the way at 0, 25, 50, 75, 90 and 100 % of its length, and just before the last PUSH millimetres."""
    P = np.array([m[:3, 3] for m in positions])
    if np.abs(np.array([m[:3, :3] - positions[0][:3, :3] for m in positions])).max() > 1e-3:
        return sorted(set(np.linspace(0, len(positions) - 1, 9).astype(int)))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    want = [0, 0.25 * s[-1], 0.5 * s[-1], 0.75 * s[-1], 0.9 * s[-1], s[-1] - PUSH - 0.1, s[-1]]
    return sorted({int(np.abs(s - w).argmin()) for w in want if w >= 0})


def find_moves(step, state):
    """Groups of parts that move as one body in this step: (first index, last index, names) and the places at every tenth of a second."""
    ts = np.round(np.arange(0, step["dur"] + 0.05, 0.1), 2)
    places = []
    for t in ts:
        apply(state, float(t), step, None)
        places.append({n: matrix(n) for n, it in SCENE.items() if it.actor.GetVisibility() and not n.startswith(UNREAL)})
    runs = {}
    for n in sorted(set().union(*places)):
        if is_wire(n):
            continue
        cur = None
        for i in range(1, len(ts)):
            if n in places[i] and n in places[i - 1] and np.abs(places[i][n] - places[i - 1][n]).max() > 2e-3:
                cur = [i - 1, i] if cur is None else [cur[0], i]
            elif cur:
                runs.setdefault(tuple(cur), []).append(n)
                cur = None
        if cur:
            runs.setdefault(tuple(cur), []).append(n)
    out = []
    for (i0, i1), names in sorted(runs.items()):
        left = names
        while left:
            inv = [np.linalg.inv(places[i][left[0]]) for i in range(i0, i1 + 1)]
            same = [n for n in left if all(np.abs(inv[i - i0] @ places[i][n] - inv[0] @ places[i0][n]).max() < 1e-2 for i in range(i0, i1 + 1))]
            left = [n for n in left if n not in same]
            out.append((i0, i1, same))
    return ts, places, out


def try_move(code, held_names, group, places, idx, rng, scale=1.0, fine=False, with_floor=True):
    lead = held_names[0]
    end = places[idx[-1]]
    rel = [places[i][lead] @ np.linalg.inv(end[lead]) for i in idx]
    rest = [n for n in end if n not in group]
    clouds, wires = [], []
    span = np.concatenate([put(local_points(n), places[i][n]) for n in held_names for i in (idx[0], idx[-1])])
    lo, hi = span.min(0) - 160, span.max(0) + 160
    floor = 1e9
    for n in rest:
        p = put(local_points(n), end[n])
        if not len(p):
            continue
        floor = min(floor, p[:, 2].min())
        p = p[((p > lo) & (p < hi)).all(1)]
        (wires if is_wire(n) else clouds).append(p)
    around, wires = Around(clouds), Around(wires)
    own_pts = np.concatenate([put(local_points(n), end[n]) for n in group if n in end])
    floor = min(floor, own_pts[:, 2].min())
    own = Around([own_pts])
    held = [put(local_tris(n).reshape(-1, 3), end[n]).reshape(-1, 3, 3) for n in held_names]
    start = places[idx[0]][lead][:3, 3] - end[lead][:3, 3]
    travel = np.array([np.linalg.norm(m[:3, 3] - end[lead][:3, 3] + 0) for m in [places[i][lead] for i in idx]])
    away = start / np.linalg.norm(start) if np.linalg.norm(start) > 0.5 else np.array([0, 0, 1.0])
    fl = floor if with_floor and away[2] > -0.5 else None
    result = dict(floor=fl is not None)
    lines, turns = (170, 10) if not fine else (520, 16)
    best, sides, reach = None, {}, np.full(len(rel), -99.0)
    for flat in (0, 1, 2):
        C, R, touch, presses = grips(held, rng, lines, turns, scale, flat)
        g = best_grip(C, R, touch, own, around, rel, fl, 14)
        if flat == 0:
            press_list = presses
        if g is None:
            continue
        keep, G = g
        whole = G.min(0)
        early = G[travel > PUSH].min(0) if (travel > PUSH).any() else whole
        reach = np.maximum(reach, np.minimum.accumulate(G, axis=0).max(1))
        for kind, score in (("whole", whole), ("early", early)):
            k = int(score.argmax())
            val = float(score[k])
            if kind not in result or val > result[kind]["gap"] + (1.0 if flat else 0.0):
                p, a, w = touch[keep[k]]
                result[kind] = dict(gap=round(val, 2), hand=("fist", "flat along the pinch", "flat across the pinch")[flat], at=p.round(1).tolist(),
                                    towards=a.round(2).tolist(), width=round(float(w), 1), gaps=[round(float(v), 1) for v in G[:, k]],
                                    balls=np.column_stack([C[keep[k]], R]).round(1).tolist())
        if (code, held_names[0]) in TWO_HANDS:
            mid = own_pts.mean(0)
            for q, k in enumerate(keep):
                v = touch[k][0] - mid
                ax = 0 if abs(v[0]) > abs(v[1]) else 1
                better(sides, ("-x", "+x", "-y", "+y")[ax * 2 + int(v[ax] > 0)], float(whole[q]), float(early[q]), "pinch", C[k], R)
        if flat == 0 and best is None and result.get("whole", dict(gap=-99))["gap"] > 6 and (code, held_names[0]) not in TWO_HANDS:
            break
    if (code, held_names[0]) in TWO_HANDS:
        for key, out in (("-x", (-1.0, 0, 0)), ("+x", (1.0, 0, 0)), ("-y", (0, -1.0, 0)), ("+y", (0, 1.0, 0))):
            C, R, touch = pushes(press_list, np.array(out), rng, scale, False, 0.95)      # palms or fingers pressed on two opposite sides
            g = best_grip(C, R, touch, own, around, rel, fl, 7)
            if g is not None:
                for q, k in enumerate(g[0]):
                    early = g[1][travel > PUSH][:, q].min() if (travel > PUSH).any() else g[1][:, q].min()
                    better(sides, key, float(g[1][:, q].min()), float(early), "press", C[k], R)
        for kind, part in (("two", 0), ("two_early", 1)):
            v = {k: s[part] for k, s in sides.items()}
            pair = max((("-x", "+x"), ("-y", "+y")), key=lambda p: min(v.get(p[0], (-99,))[0], v.get(p[1], (-99,))[0]))
            gap = min(v.get(p, (-99,))[0] for p in pair)
            result[kind] = dict(gap=round(gap, 2), sides={k: (round(x[0], 1), x[1]) for k, x in v.items()}, pair=pair,
                                balls=sum((v[p][2] for p in pair if p in v), []), at=own_pts.mean(0).round(1).tolist(), towards=[0, 0, 1.0])
    near = [m for m, s in zip(rel, travel) if s <= PUSH]
    if result.get("whole", dict(gap=-99))["gap"] < 3:                 # let go on the way and push the rest, for a part that slides in a guide
        for tool in (False, True):
            C, R, touch = pushes(press_list, away, rng, scale, tool)
            g = best_grip(C, R, touch, own, around, rel, fl, 7 if not tool else 8)
            if g is None:
                continue
            after = np.minimum.accumulate(g[1][::-1], axis=0)[::-1].max(1)
            both = np.minimum(reach, after)
            fine_from = np.nonzero(both >= ENOUGH)[0]
            k = int(fine_from[-1] if len(fine_from) else both.argmax())       # hold on as long as there is room
            if both[k] > result.get("let_go", dict(gap=-99))["gap"] + (0.5 if tool else 0) and "let_go" not in result or \
                    result.get("let_go", dict(gap=99))["gap"] < ENOUGH <= both[k]:
                q = int(g[1][k:].min(0).argmax())
                result["let_go"] = dict(gap=round(float(both[k]), 2), left=round(float(travel[k]), 1), by="stick" if tool else "finger",
                                        balls=np.column_stack([C[g[0][q]], R]).round(1).tolist(), at=touch[g[0][q]][0].round(1).tolist(),
                                        towards=touch[g[0][q]][1].round(2).tolist())
    for tool in (False, True):
        C, R, touch = pushes(press_list, away, rng, scale, tool)
        g = best_grip(C, R, touch, own, around, near, fl, 7 if not tool else 8)
        if g is None:
            continue
        keep, G = g
        k = int(G.min(0).argmax())
        p, a, _ = touch[keep[k]]
        result["finger" if not tool else "stick"] = dict(gap=round(float(G.min(0)[k]), 2), at=p.round(1).tolist(), towards=a.round(2).tolist(),
                                                         balls=np.column_stack([C[keep[k]], R]).round(1).tolist())
        if not tool and result["finger"]["gap"] > 1:
            break
    for r in (result.get(k) for k in ("whole", "early", "finger", "stick", "let_go")):
        if r:
            b = np.array(r["balls"])
            r["wires"] = round(float(wires.gap(moved(b[None, :, :3], rel[-1]), b[:, 3])[0]), 1)
    return result


def verdict(r):
    whole, early = r.get("whole", {}).get("gap", -99), r.get("early", {}).get("gap", -99)
    push = max(r.get("finger", {}).get("gap", -99), r.get("stick", {}).get("gap", -99))
    if "two" in r:
        whole, early = r["two"]["gap"], r["two_early"]["gap"]
    return max(whole, min(early, push), r.get("let_go", {}).get("gap", -99) if "two" not in r else -99)


def main():
    out = sys.argv[1]
    i_of, n_of = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
    only = sys.argv[4].split(",") if len(sys.argv) > 4 else None
    scale = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    t0 = time.time()
    film.build()
    print("built", round(time.time() - t0, 1), "s", flush=True)
    state, rows, count = State(), [], 0
    for k, step in enumerate(STEPS):
        code = step["code"]
        if step.get("intro") or code == "0":
            continue
        if k % n_of == i_of and code not in HEAD_TILTS and (only is None or code in only):
            ts, places, moves = find_moves(step, copy.deepcopy(state))
            for i0, i1, group in moves:
                rule = HOLD.get(code)
                names = [n for n in group if not FASTENER.match(n)]
                held = [n for n in names if (re.search(rule, n) if rule and len(group) > 3 else not NOT_CARRIED.match(n))]
                if not held:
                    continue
                way = [places[i][held[0]] for i in range(i0, i1 + 1)]
                if max(np.linalg.norm(m[:3, 3] - way[0][:3, 3]) for m in way) < 0.5:
                    continue
                idx = [i0 + j for j in along(way, ts[i0:i1 + 1])]
                # a group of several loose parts is carried one by one: grip the one that is the hardest to grip
                loose = held if code in ("D3", "D6", "B3", "B5", "D4") and len(held) > 1 and "H16" not in held[0] else [held]
                loose = [h if isinstance(h, list) else [h] for h in loose]
                for h in loose[:1] if code not in ("D3", "D6") else loose:
                    t1 = time.time()
                    r = try_move(code, h, group, places, idx, np.random.default_rng(1), scale)
                    if verdict(r) < 3:
                        r = try_move(code, h, group, places, idx, np.random.default_rng(2), scale, fine=True)
                    if verdict(r) < 0 and r["floor"]:
                        r["without_table"] = round(verdict(try_move(code, h, group, places, idx, np.random.default_rng(1), scale, with_floor=False)), 2)
                    count += 1
                    row = dict(code=code, t0=float(ts[i0]), t1=float(ts[i1]), part=h, group=len(group), gap=round(verdict(r), 2), **r)
                    rows.append(row)
                    print(f"{code:6s} {ts[i0]:5.1f}-{ts[i1]:5.1f} {','.join(h)[:44]:44s} gap {row['gap']:6.2f}",
                          " ".join(f"{q} {r[q]['gap']}" for q in ("whole", "early", "two", "two_early", "finger", "stick", "let_go") if q in r),
                          f"no table {r['without_table']}" if "without_table" in r else "", f"({time.time() - t1:.1f} s)", flush=True)
        apply(state, step["dur"] + 1.0, step, None)
    json.dump(rows, open(out, "w"), default=float, indent=0)
    print("moves", count, round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
