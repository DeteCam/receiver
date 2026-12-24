"""Section C: the screws that carry the base, the hub, the feet and the column, at the sizes they are sold in. Shank,
head and nut find their room, the tip comes through the nut, and air is left behind the tip (a tip that stands on the
ground of its hole keeps the head off its seat). The other plastic screws of the head are in
assembly_fit.head_screws(). Also the two lever suction cups of the wall bracket W1."""
import itertools
import math

import cadquery as cq
import numpy as np

import printed_parts as P
from checks.common import NODS, bbox, nod_pts, ok, pts

HEAD = {3.0: (3.0, 2.4), 2.5: (2.5, 2.1), 2.0: (1.75, 1.4)}      # largest pan head sold: radius, height
FLAT_R = 2.9                                                     # M3 flat head: 5.5 .. 5.8 mm wide
CORE = {3.0: 1.19, 2.5: 0.98, 2.0: 0.75}                         # core radius of screws that cut their thread
NUT_AF, NUT_H = 5.4, 2.4                                         # M3 nut (5.32 .. 5.5 mm, held by friction)
TIP_AIR = 0.5                                                    # behind the tip and past the nut: lengths vary
#                                                                  by +-0.35 .. 0.42 mm
N3_TRIM = 0.5                                                    # cut off the head and the nut of N3, lid side


def _cyl(r, p, d, a, b):
    return P.C(r, tuple(p + d * a), tuple(p + d * b))


def _nut(p, d, at, spin):
    """M3 nut whose near face lies `at` mm along d from p, one corner at `spin` deg."""
    r = NUT_AF / math.sqrt(3.0)
    plane = cq.Plane(origin=tuple(p + d * at), xDir=(0, 0, 1) if abs(d[2]) < 0.5 else (1, 0, 0), normal=tuple(d))
    turn = [math.radians(spin + 60 * k) for k in range(6)]
    return cq.Workplane(plane).polyline([(r * math.cos(t), r * math.sin(t)) for t in turn]).close().extrude(NUT_H).val()


def _ring(r, degrees):
    """(cos, sin) places on a circle about the origin."""
    return [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in degrees]


def carrying_screws():
    """[name, seat of the head, direction, length, diameter, flat head?, start of the nut along the screw, its turn].
    A screw without a nut cuts its own thread."""
    s = []

    def add(name, places, d, length, dia=3.0, flat=False, nut=None, spin=0.0):
        s.extend((name, p, d, length, dia, flat, nut, spin) for p in places)

    down = (0, 0, -1)
    # hub H4 on the right wall, trunnion H5 on the left wall
    # the two upper screws of the hub are shorter: longer ones would reach into the way of the shelf H3
    for angles, length in (((45, 135), 10.0), ((225, 315), 12.0)):
        add("S1 hub", [(x, P.BY + 4.0, P.ZP + z) for (x, z) in _ring(17.0, angles)], (0, -1, 0), length,
            nut=4.4 + P.WALL_T, spin=60.0)
    add("S3 trunnion", [(x, -P.BY - 2.8, P.ZP + z) for (x, z) in _ring(15.0, (90, 210, 330))], (0, 1, 0), 10.0,
        flat=True, nut=2.8 + P.WALL_T)
    # set screws of the hub: their tips stand on the shaft, at r 3 on the flat and at r 4 on the round
    ys = (P.BY + 4.0 + P.HUB_FACE) / 2.0
    for name, a, r, length in (("S2 set screw", 90.0, 15.0, 12.0), ("S2b set screw", P.HUB_S2B_DEG, 14.0, 10.0)):
        (x, z), t = _ring(r, (a,))[0], math.radians(a)
        add(name, [(x, ys, P.ZP + z)], (-math.cos(t), 0, -math.sin(t)), length)
    # boards on the floor of the box
    add("S4 CM4 board", [(x, y, P.FLOOR + 10.6) for (x, y) in P.CARRIER_HOLES], down, 6.0, dia=2.5)
    add("S5 Pico", [(x, y, P.FLOOR + P.PICO_SO + 1.0) for x in (42.8, 54.2) for y in (7.0, 54.0)], down, 5.0, dia=2.0)
    # deck B2 on the tray B1, tower cover B3, cap B5 on the left tower
    zs = P.DECK_Z1 - 0.3
    add("S6 deck", [(x, y, zs) for (x, y) in P.BOSS_PTS], down, 12.0, flat=True, nut=zs - P.DECK_Z0 + 6.3)
    add("S7 tower cover", [(x, P.COVER_Y1, z) for (x, z) in P.COVER_PTS], (0, -1, 0), 12.0)
    ym = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
    add("S8 tower cap", [(x, ym, P.ZP + 6.0) for x in (-16.0, 16.0)], down, 20.0, nut=12.8, spin=30.0)
    # pulleys and spring in the base
    add("S11 pulley 1", [(P.PUL1[0], P.BAY_Y1 - P.PUL1_BOSS + 0.3, P.PUL1[2])], (0, 1, 0), 12.0, flat=True)
    add("S12 pulley 2", [(*P.PUL2, P.CORD_Z + P.PUL_B / 2.0 + 0.5)], down, 10.0)
    add("S13 spring", [(P.SPRING_X, y, P.ANCHOR_TOP + 2.0) for y in P.ANCHOR_Y], down, 10.0)
    # foot S-1, 10 mm high; its screw hole has a hollow of 4 mm or more on the floor side, and the head lies in it
    add("S9 foot", [(x, y, P.PL_Z0 - 6.0) for (x, y) in P.FEET], (0, 0, 1), 12.0, nut=9.1, spin=30.0)
    # column and rails on the lid
    under = _ring(19.0, (90, 210, 330)) + [(-45.0, -24.0), (-45.0, 1.5)]
    add("N2 under the lid", [(x, y, P.Z_TOP + 2.5) for (x, y) in under], down, 10.0, nut=2.5 + P.LID_T)
    add("N3 column", [(-6.1, 0.0, P.Z_TOP - 5.5)], (1, 0, 0), 20.0, nut=12.2, spin=30.0)
    return s


def _solids(name, p, d, length, dia, flat, nut_at, spin):
    """Shank, head and (if there is one) nut of a screw."""
    r = dia / 2.0 if nut_at is not None else CORE[dia]
    hr, hh = HEAD[dia]
    if flat:
        head = P.K(FLAT_R, dia / 2.0, tuple(p), tuple(p + d * (FLAT_R - dia / 2.0)))
    else:
        head = _cyl(hr, p, d, -hh, -0.01)
    body = [_cyl(r, p, d, 1.5 if flat else 0.0, length), head]
    if nut_at is not None:
        body.append(_nut(p, d, nut_at, spin))
    if name.startswith("N3"):                                    # trimmed under the lid
        lid = P.B(-20.0, 20.0, -5.0, 5.0, p[2] + hr - N3_TRIM, p[2] + 5.0)
        body = [b.cut(lid) for b in body]
    return body


def screw_checks(W):
    boxes = {n: bbox(w) for n, w in W.items()}
    bad, short, air = [], [], {}
    for name, p, d, length, dia, flat, nut_at, spin in carrying_screws():
        p, d = np.array(p, float), np.array(d, float)
        # the plastic round the screw, cut out once
        ends = np.array([p - d * HEAD[dia][1], p + d * (length + 6.0)])
        lo, hi = ends.min(axis=0) - 4.0, ends.max(axis=0) + 4.0
        block = P.B(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])
        near = {n: block.intersect(W[n]) for n, w in boxes.items() if np.all(w[1::2] >= lo) and np.all(w[0::2] <= hi)}
        body = _solids(name, p, d, length, dia, flat, nut_at, spin)
        for (i, b), (n, w) in itertools.product(enumerate(body), near.items()):
            v = b.intersect(w).Volume()
            if v > (0.3 if i == 2 else 0.005):                   # a nut may be pressed in
                bad.append(f"{name} in {n} {v:.2f} mm3")
        if nut_at is not None and length - nut_at - NUT_H < TIP_AIR:
            short.append(name)
        r = dia / 2.0 if nut_at is not None else CORE[dia]
        way = _cyl(r, p, d, length - 0.5, length + 6.0)
        far = [bbox(c) for c in (way.intersect(w) for w in near.values()) if c.Volume() > 0.005]
        k = int(np.argmax(np.abs(d)))
        gap = min([abs((q[2 * k] if d[k] > 0 else q[2 * k + 1]) - p[k]) - length * abs(d[k]) for q in far] or [6.0])
        air[name] = min(gap, air.get(name, 99.0))
    low = min(air, key=air.get)
    ok(not bad, "screws that carry load: shank, head and nut find their room",
       f"{len(carrying_screws())} screws with the largest heads sold (M3: 6.0 mm)" if not bad else "; ".join(bad))
    ok(air[low] >= TIP_AIR and not short, "tips of these screws",
       f"at least {air[low]:.1f} mm of air behind the tip ({low})"
       + (f", too short for the nut: {short}" if short else f", {TIP_AIR} mm or more through the nut"))


def cup_checks(W):
    """The two lever suction cups (bought part 39) of W1. Each has its bolt in the plate and its lever pin CUP_PIN
    beside the bolt. The upper cup is turned so that its lever points up, the lower one so that it points down, and
    each lever needs a way through the plane of the plate."""
    w1, yc, dz = W["W1_wall_bracket"], (P.PL_Y0 + P.PL_Y1) / 2.0, -P.BASE_DROP - P.BASE_DEEPER
    bolts = {1.0: -140.0 + dz, -1.0: -250.0 + dz}
    hit, cams = 0.0, []
    for s, z in bolts.items():
        a, b = sorted((z + s * (P.CUP_PIN - 6.5), z + s * (P.CUP_PIN + 40.0)))   # the cam reaches 6.3 mm past its pin
        hit += P.B(P.WALL_X, P.WALL_X + 45.0, yc - 12.5, yc + 12.5, a, b).intersect(w1).Volume()
        cams.append((P.WALL_X + P.CUP_CAM, yc, z + s * P.CUP_PIN))
    head = np.concatenate([pts(w, 1.0) for n, w in W.items() if n.startswith("H")])
    near = min(float(np.linalg.norm(nod_pts(head, deg) - np.array(cams[0]), axis=1).min()) for deg in NODS)
    ok(hit < 0.01 and near > 15.0, "levers of the two suction cups on the wall bracket",
       f"free way 25 mm wide through or past the plate (overlap {hit:.2f} mm3); nodding head to the upper cam "
       f"{near:.0f} mm; the cups take {bolts[1.0] - bolts[-1.0] + 2 * (P.CUP_PIN + P.CUP_R):.0f} mm of wall in height")
