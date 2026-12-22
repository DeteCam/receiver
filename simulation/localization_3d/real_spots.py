"""Places where a person can really put the receiver in the simulated rooms.  Not a program; used by
raytrace_dense_spots.py --spots real and run_move_closer_real_spots.py.
The rule was written on 2026-12-08, before any result, and has not been changed since.  It never looks at the cameras.
There is no tripod and no stand on the floor (docs, R8), so a spot is one of:

  P  the first two spots: the room's pre-registered pair (room_tables.COMBO["pair"]) moved to where the unit fits
  F  furniture top: ring centre = top + 0.24 m; the unit can face any way (chosen at use, in steps of 45 deg)
  W  wall mount: ring axis 0.175 m off a wall or a partition, ring centre 1.2 m or 1.9 m high; faces away from the wall

Size of the unit in the rule: base 237.5 x 130 mm, height 305 mm.  Today's unit is 160 mm deep and 311 mm high; what that
means for the results is in simulation/결과_놓을_수_있는_자리.md, section 8."""
import os
import sys
import zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import room_metadata as M  # noqa: E402
from make_object_boxes import HIDING  # noqa: E402
from scene_builder import SHELL  # noqa: E402

RING_H, UNIT_H = 0.24, 0.305    # ring centre and top of the unit above its bottom (m)
CLEAR_R, WALL_OFF = 0.18, 0.175  # free radius round the ring axis; ring axis to the wall (m)
F_TOP = (0.30, 2.00)            # height of a top a person can put the unit on (m)
F_FACE = (0.25, 0.15)           # smallest top face: long side, short side (m)
F_PITCH, F_INSET = 0.9, 0.125   # distance of two spots on a long top, distance to its edge (m)
# tops that pass the size test but are no place for a 2.5 kg unit (fixtures, appliances, water, hot or sloped)
F_EXCL = ("urinal", "tap", "shower", "sauna_heater", "heater", "hand_dryer", "dispenser", "fan_dryer", "dryer",
          "spin_dryer", "kettle", "monitor", "tv", "hood", "aircon", "ac_cassette", "light", "vent", "pipes", "scale",
          "microwave", "hot_tub", "cold_tub", "basins", "towel_rail", "rail", "rack_bar", "bath_vent", "armchair",
          "sofa", "chair", "stool", "headboard", "vending", "bin")
W_HEIGHTS, W_PITCH, W_END = (1.2, 1.9), 1.2, 0.3    # ring heights, distance of two mounts, distance to a corner (m)
W_PART = (0.15, 0.9, 1.0)       # a partition a mount can go on: at most this thick, at least this long and this tall (m)
W_SKIN = 0.03                   # thin panels lying on a wall (mirror, window) count as the wall itself (m)
W_NOHOST = ("door", "bath_door", "booth_door", "stall_door", "sauna_door", "urinal_div", "tv", "winframe")
SCAN_SIG = (0.10, 0.10, 0.05)   # scan_map: 1-sigma shift of every scanned object (m)
SCAN_MIN = 0.30                 # scan_map: objects whose largest side is below this are not in the scan (m)


def furniture(scene_id, seed=0):
    """True object boxes without the room shell and without what the cameras are hidden in: lo, hi, mats, tags, room size.
    The seed only moves the cameras."""
    m = M.meta_for(scene_id, seed, "nop")
    bx = [b for b in m["boxes"] if b[3] not in SHELL + HIDING and b[2] != "body"]
    lo = np.array([b[0] for b in bx]).reshape(-1, 3)
    hi = np.array([b[1] for b in bx]).reshape(-1, 3)
    return lo, hi, [b[2] for b in bx], [b[3] for b in bx], np.asarray(m["dims"], dtype=np.float64)


def touches(clo, chi, lo, hi, skip=()):
    """Does the box (clo, chi) overlap one of the boxes (lo, hi) that are not in `skip`?"""
    ov = np.all(chi[None] > lo + 1e-9, axis=1) & np.all(clo[None] < hi - 1e-9, axis=1)
    if len(skip):
        ov[list(skip)] = False
    return bool(ov.any())


def along(a0, a1, inset, pitch):
    """Points every `pitch` m between a0 and a1, centred, at least `inset` m from both ends."""
    span = (a1 - a0) - 2 * inset
    if span <= 0:
        return [0.5 * (a0 + a1)]
    n = int(np.floor(span / pitch + 1e-9)) + 1
    return list(0.5 * (a0 + a1) + (np.arange(n) - (n - 1) / 2) * pitch)


def first_pair(scene_id, H):
    """P spots: (ring centre, yaw, label)."""
    out = []
    for k in R.COMBO[scene_id]["pair"]:
        lab, x, y, z, yaw_deg, kind = R.SPOTS[scene_id][k]
        yaw = np.radians(yaw_deg)
        if kind == "W":         # room_tables has the ring 0.10 m off the wall; same place on the wall, same height
            p = np.array([x + (WALL_OFF - 0.10) * np.cos(yaw), y + (WALL_OFF - 0.10) * np.sin(yaw), z])
        else:                   # room_tables has the ring 0.12 m above the furniture
            p = np.array([x, y, z - 0.12 + RING_H])
        assert p[2] + (UNIT_H - RING_H) <= H - 0.02, (scene_id, lab)
        out.append((p, yaw, lab))
    return out


def furniture_spots(lo, hi, mats, tags, dims):
    """F spots: (ring centre, index of the piece of furniture)."""
    L, W, H = dims
    out = []
    for i in range(len(lo)):
        top = hi[i, 2]
        sx, sy = hi[i, 0] - lo[i, 0], hi[i, 1] - lo[i, 1]
        if tags[i] in F_EXCL or mats[i] == "water" or not (F_TOP[0] <= top <= F_TOP[1]):
            continue
        if max(sx, sy) < F_FACE[0] - 1e-9 or min(sx, sy) < F_FACE[1] - 1e-9 or top + UNIT_H > H - 0.02:
            continue
        for x in along(lo[i, 0], hi[i, 0], F_INSET, F_PITCH):
            for y in along(lo[i, 1], hi[i, 1], F_INSET, F_PITCH):
                if not (WALL_OFF <= x <= L - WALL_OFF and WALL_OFF <= y <= W - WALL_OFF):
                    continue
                if touches(np.array([x - CLEAR_R, y - CLEAR_R, top + 0.01]),
                           np.array([x + CLEAR_R, y + CLEAR_R, top + UNIT_H]), lo, hi):
                    continue
                out.append((np.array([x, y, top + RING_H]), i))
    return out


def wall_faces(lo, hi, mats, tags, dims):
    """Faces a wall mount can go on, the four walls and both sides of partitions: (axis across the face, its coordinate,
    side the room is on, axis along the face, from, to, box or -1 for a wall, label).  Also the boxes that are only a skin
    on a wall."""
    L, W, _ = dims
    faces = [(0, 0.0, +1, 1, 0.0, W, -1, "wx0"), (0, L, -1, 1, 0.0, W, -1, "wxl"),
             (1, 0.0, +1, 0, 0.0, L, -1, "wy0"), (1, W, -1, 0, 0.0, L, -1, "wyw")]
    skin = []
    for j in range(len(lo)):
        s = hi[j] - lo[j]
        a = int(np.argmin(s[:2]))
        if s[a] <= W_SKIN + 1e-6 and (lo[j, a] <= 0.035 or hi[j, a] >= (L, W)[a] - 0.035 or "mirror" in tags[j]
                                      or tags[j] in ("window", "winframe")):
            skin.append(j)
    for i in range(len(lo)):
        s = hi[i] - lo[i]
        ax = int(np.argmin(s[:2]))                    # the thin horizontal direction
        if (s[ax] > W_PART[0] or s[1 - ax] < W_PART[1] or s[2] < W_PART[2] or i in skin or mats[i] == "water"
                or tags[i] in W_NOHOST):
            continue
        faces.append((ax, lo[i, ax], -1, 1 - ax, lo[i, 1 - ax], hi[i, 1 - ax], i, tags[i]))
        faces.append((ax, hi[i, ax], +1, 1 - ax, lo[i, 1 - ax], hi[i, 1 - ax], i, tags[i]))
    return faces, skin


def wall_spots(lo, hi, mats, tags, dims):
    """W spots: (ring centre, yaw, box or -1, label)."""
    L, W, H = dims
    faces, skin = wall_faces(lo, hi, mats, tags, dims)
    out = []
    for ax, c, sgn, oax, u0, u1, box, label in faces:
        for u in along(u0, u1, W_END, W_PITCH):
            for z in W_HEIGHTS:
                if box >= 0 and not (lo[box, 2] <= z - 0.20 and hi[box, 2] >= z + 0.05):
                    continue
                p = np.zeros(3)
                p[ax], p[oax], p[2] = c + sgn * WALL_OFF, u, z
                if not (0.02 <= p[0] <= L - 0.02 and 0.02 <= p[1] <= W - 0.02) or z + (UNIT_H - RING_H) > H - 0.02:
                    continue
                clo, chi = p.copy(), p.copy()         # the room the unit and its mount need
                clo[ax], chi[ax] = sorted((c + sgn * 0.005, c + sgn * (WALL_OFF + CLEAR_R)))
                clo[oax], chi[oax] = u - CLEAR_R, u + CLEAR_R
                clo[2], chi[2] = z - RING_H - 0.02, z + (UNIT_H - RING_H)
                if np.any(clo[:2] < -1e-9) or chi[0] > L + 1e-9 or chi[1] > W + 1e-9:
                    continue
                if touches(clo, chi, lo, hi, skip=([box] if box >= 0 else []) + skin):
                    continue
                yaw = (0.0 if sgn > 0 else np.pi) if ax == 0 else sgn * np.pi / 2
                out.append((p, yaw, box, label))
    return out


def spots_for(scene_id):
    """All spots of a room: dict(pos (n, 3) ring centres, typ "P" | "F" | "W", yaw (rad; nan = free), tag, host = index of
    the box the unit stands on or hangs from (-1 = wall or first pair), dims)."""
    lo, hi, mats, tags, dims = furniture(scene_id)
    rows = [(p, "P", yaw, lab, -1) for p, yaw, lab in first_pair(scene_id, dims[2])]
    rows += [(p, "F", np.nan, tags[i], i) for p, i in furniture_spots(lo, hi, mats, tags, dims)]
    rows += [(p, "W", yaw, label, box) for p, yaw, box, label in wall_spots(lo, hi, mats, tags, dims)]
    pos, typ, yaw, tag, host = zip(*rows)
    return dict(pos=np.array(pos), typ=np.array(typ), yaw=np.array(yaw), tag=list(tag), host=np.array(host), dims=dims)


def scan_map(scene_id, seed):
    """Object boxes as a phone scan would give them (lo, hi): no small objects, not what the cameras are hidden in, and
    every object shifted by its own error."""
    lo, hi, _, _, _ = furniture(scene_id)
    keep = np.max(hi - lo, axis=1) >= SCAN_MIN
    idx = np.nonzero(keep)[0]
    lo, hi = lo[keep].copy(), hi[keep].copy()
    for n, i in enumerate(idx):
        stream = zlib.crc32(repr(("scan", scene_id, seed, int(i))).encode()) & 0x7FFFFFFF
        d = np.random.default_rng(stream).standard_normal(3) * np.array(SCAN_SIG)
        if lo[n, 2] <= 1e-6:                          # things standing on the floor keep standing on it
            if hi[n, 2] > 1.5:
                d[2] = 0.0
            lo[n, :2] += d[:2]
            hi[n, :2] += d[:2]
            hi[n, 2] = max(hi[n, 2] + d[2], 0.05)
        else:
            lo[n] += d
            hi[n] += d
    return lo, hi
