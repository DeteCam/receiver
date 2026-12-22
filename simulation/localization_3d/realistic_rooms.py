"""The 20 realistic rooms of the localisation simulation: build_real() puts one room together.  Not a program:
raytrace_rooms.py and raytrace_dense_spots.py trace the rooms, draw_room_figures.py draws them.

What these rooms have that a plain box does not (same materials and people model, see scene_builder.py):
  * rooms that are not plain boxes: bathroom boxes with glass / tile partitions inside lodging rooms, an L-shaped
    pension room, a glass-walled seminar room with a corridor behind the glass, stalls with metal posts
  * unmapped metal the estimator is not told about: ceiling light fixtures, air-conditioner cassettes, radiators,
    window mullions, kitchen appliances, hand dryers, vending machine
  * concealed cameras: part of the cameras sit inside a small plastic-like case or behind a thin glass sheet
  * receiver spots a person can really use (no stand): wall hooks at about 2 m (W), tops of furniture (F), table or
    counter height (T), inside the bathroom (B), inside a stall or booth (S)
  * exam rooms with people at the desks: single desks (exam_s) and a glass-walled seminar room (seminar_g) with
    somebody at every desk, fixed long desks with every second seat free (lecture_c)

Files: room_tables.py (sets, sizes, receiver spots), room_parts.py (shell, lights, people), rooms_lodging.py,
rooms_restroom.py, rooms_locker_and_bath.py, rooms_exam.py (walls and furniture of each room).
build_real(...) -> builder (call .finalize() for the Sionna scene), dims, spots, cams, cam_types, user_reflectors,
                   boxes, conceal
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_builder as G  # noqa: E402
import rooms_exam  # noqa: E402
import rooms_lodging  # noqa: E402
import rooms_locker_and_bath  # noqa: E402
import rooms_restroom  # noqa: E402
from room_parts import People  # noqa: E402
from room_tables import (BANDS, COMBO, DENSE_HEIGHTS, DIMS, EXAM, KIND, REAL_SCENES, SET_A, SET_B,  # noqa: E402,F401
                         SET_C, SET_D, SPOTS, VARIANTS, crc, flag, known, scenes_of)
from rooms_exam import exam_conceal  # noqa: E402


SPOT_CLEAR = 0.35   # no camera is drawn closer than this to a receiver spot (the unit would be touching the object,
                    # and the plane-wave antenna model does not hold at that distance)


def _sample(rng, b, dims, gens, n=40, spots=()):
    """gens: list of (weight, type, fn(rng) -> xyz).  Rejects points inside objects, outside the room, or within
    SPOT_CLEAR of a receiver spot."""
    L, W, H = dims
    sp = np.array([s[1:4] for s in spots], dtype=np.float64).reshape(-1, 3)
    w = np.array([g[0] for g in gens], dtype=np.float64)
    w /= w.sum()
    cams, types = [], []
    tries = 0
    solid = [bx for bx in b.boxes if bx[2] != "body"]     # people never decide where a camera is (same cameras in every variant)
    while len(cams) < n and tries < 20000:
        tries += 1
        k = int(rng.choice(len(gens), p=w))
        p = np.asarray(gens[k][2](rng), dtype=np.float64)
        if not (0.03 <= p[0] <= L - 0.03 and 0.03 <= p[1] <= W - 0.03 and 0.04 <= p[2] <= H - 0.03):
            continue
        if G._inside_any(p, solid):
            continue
        if len(sp) and np.min(np.linalg.norm(sp - p[None], axis=1)) < SPOT_CLEAR:
            continue
        cams.append(p.tolist())
        types.append(gens[k][1])
    assert len(cams) == n, (len(cams), n)
    return cams, types


def _conceal(rng, b, dims, cams, p_case=0.35, p_glass=0.10):
    """Hide part of the cameras: 'case' = inside a 10 cm plastic-like (chipboard) box, 'glass' = a thin glass sheet
    3 cm in front of the lens side that faces the room centre.  Returns the list of concealment labels."""
    L, W, H = dims
    out = []
    ctr = np.array([L / 2, W / 2, H / 2])
    for p in cams:
        u = rng.uniform()
        p = np.asarray(p)
        if u < p_case:
            h = 0.05
            b.box(p - h, p + h, "chipboard", "camcase")
            out.append("case")
        elif u < p_case + p_glass:
            d = ctr - p
            ax = int(np.argmax(np.abs(d[:2])))
            s = np.sign(d[ax]) if d[ax] != 0 else 1.0
            lo, hi = p - 0.12, p + 0.12
            lo[ax] = p[ax] + s * 0.03 - 0.003
            hi[ax] = p[ax] + s * 0.03 + 0.003
            b.box(lo, hi, "glass", "camglass")
            out.append("glass")
        else:
            out.append("open")
    return out


def _room_function(scene_id):
    for module in (rooms_lodging, rooms_restroom, rooms_locker_and_bath, rooms_exam):
        if hasattr(module, scene_id):
            return getattr(module, scene_id)
    raise ValueError(f"no rooms_*.py module has a function for the room {scene_id!r}")


def build_real(scene_id, fc, rng, mesh_dir, variant="base"):
    """variant: base (people as designed) | nop (nobody) | op1 (nobody but one operator standing in the room)."""
    known("room", scene_id, DIMS, ValueError)
    known("room variant", variant, VARIANTS, ValueError)
    b = G.SceneBuilder(fc, mesh_dir)
    ppl = People(b, variant == "base")
    refl = []
    L, W, H = DIMS[scene_id]
    built = _room_function(scene_id)(b, ppl, refl, rng, (L, W, H))
    if scene_id in EXAM:
        gens, (cams, types) = None, built
    else:
        gens = built

    if gens is not None:
        cams, types = _sample(rng, b, (L, W, H), gens, spots=SPOTS[scene_id])
        conceal = _conceal(rng, b, (L, W, H), cams)
    else:
        conceal = exam_conceal(rng, b, cams, types)
    if variant == "op1":
        # the operator: one standing person, at least 1.2 m from every receiver spot and 0.5 m from every camera
        r2 = np.random.default_rng(crc("op1", scene_id, int(rng.integers(1 << 30))))
        sp = np.array([s[1:3] for s in SPOTS[scene_id]])
        n_box = len(b.boxes)
        # body test heights: sets C and D are checked every 10 cm so that nobody stands through a bunk deck or a
        # bench; sets A and B keep the three heights they were traced with
        zs = tuple(np.round(np.arange(0.1, 1.75, 0.1), 2)) if scene_id in SET_C + SET_D else (0.3, 1.0, 1.6)
        for _ in range(400):
            p = np.array([r2.uniform(0.5, L - 0.5), r2.uniform(0.5, W - 0.5)])
            if np.min(np.linalg.norm(sp - p, axis=1)) < 1.2:
                continue
            if np.min(np.linalg.norm(np.asarray(cams)[:, :2] - p, axis=1)) < 0.5:
                continue
            if any(G._inside_any(np.array([p[0] + dx, p[1] + dy, z]), b.boxes, margin=0.0)
                   for dx in (-0.22, 0.22) for dy in (-0.12, 0.12) for z in zs):
                continue
            b.add_person_standing(p[0], p[1])
            break
        else:
            if scene_id in SET_C + SET_D:
                # small rooms with eight spots: no place 1.2 m from every spot -> allow 0.8 m (sets C and D only, so
                # that the rooms of sets A and B stay exactly as they were traced)
                for _ in range(2000):
                    p = np.array([r2.uniform(0.4, L - 0.4), r2.uniform(0.4, W - 0.4)])
                    if np.min(np.linalg.norm(sp - p, axis=1)) < 0.8:
                        continue
                    if np.min(np.linalg.norm(np.asarray(cams)[:, :2] - p, axis=1)) < 0.4:
                        continue
                    if any(G._inside_any(np.array([p[0] + dx, p[1] + dy, z]), b.boxes, margin=0.0)
                           for dx in (-0.22, 0.22) for dy in (-0.12, 0.12) for z in zs):
                        continue
                    b.add_person_standing(p[0], p[1])
                    break
        if len(b.boxes) == n_box:
            print(f"warning: {scene_id}: no free place for the operator, so this op1 room has nobody in it",
                  file=sys.stderr, flush=True)
    else:
        rng.integers(1 << 30)     # keep the stream position identical for every variant
    boxes = list(b.boxes)
    spots = SPOTS[scene_id]
    return b, (L, W, H), spots, np.array(cams, dtype=np.float64), types, refl, boxes, conceal
