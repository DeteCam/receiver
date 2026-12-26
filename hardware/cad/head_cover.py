"""Head cover H21 and the two soffit strips H22 that close the gaps between the cover and the lid."""
import math

import cadquery as cq

from dimensions import (
    COV_BEVEL_T, COV_BOSS_R, COV_EMB, COV_LIP_X, COV_LIP_Y, COV_RIBS, COV_RIB_H, COV_ROOF, COV_ROOF_IN, COV_R_IN,
    COV_SEAT, COV_SK_H, COV_SK_R, COV_SK_X, COV_SK_Y, COV_STYLE, COV_WALL, COV_WALL_GAP, COV_WELL_LEAN, COV_WELL_R, LID_SX, LID_SY,
    NOD_MAX, SOF_PIN, SOF_R, SOF_T, SOF_X, SOF_Y, WALL_X, ZP, Z_TOP)
from solids import B, C, D, K, U, XY, XZ, YZ, rotz


def _cov_limit(z_roof, lim, z0, r_big):
    """Body of revolution under the wall-rule line (a point at radius r and height z reaches r cos40 + (z - ZP) sin40
    toward the wall at nod -40; that must stay below lim) and under z_roof."""
    sn, cs = math.sin(math.radians(NOD_MAX)), math.cos(math.radians(NOD_MAX))
    zb = (lim - r_big * cs) / sn + ZP
    rb = (lim - (z_roof - ZP) * sn) / cs
    return cq.Workplane("XZ").polyline([(0, z0), (r_big, z0), (r_big, zb), (rb, z_roof), (0, z_roof)]).close() \
        .revolve(360.0, (0, 0, 0), (0, 1, 0)).val()


def _cov_skin(style, z0, z1):
    """Outer skin of the drum between z0 and z1 (before the bevel and the roof cut it), and its largest radius."""
    r_out = COV_R_IN + COV_WALL
    if style == "round":
        return C(r_out, (0, 0, z0), (0, 0, z1)), r_out
    if style == "rib":
        r0, n, m, pts = COV_R_IN + COV_WALL - COV_RIB_H / 2.0, COV_RIBS, 10, []
        for i in range(n * m):
            a = 2.0 * math.pi * i / (n * m)
            r = r0 + COV_RIB_H * 0.5 * (1.0 + math.cos(n * a))
            pts.append((r * math.cos(a), r * math.sin(a)))
        return XY(pts, z0, z1), r0 + COV_RIB_H
    raise ValueError(style)


def cover_wells():
    """Axes (x, y) of the four wells of the cover = the four lid screws."""
    return [(sx * LID_SX, sy * LID_SY) for sx in (-1, 1) for sy in (-1, 1)]


def _leaning_well(x, y, z):
    """Second bore of a well, from the seat of the screw up and away from the axis of the cover: the hand on the driver needs that lean.
    It is 0.15 mm narrower than the well and starts above the seat: two bores of one radius that cross on one point leave an open mesh."""
    t, r = math.tan(math.radians(COV_WELL_LEAN)), math.hypot(x, y)
    ux, uy = x / r * t, y / r * t
    bore = C(COV_WELL_R - 0.15, (x - 4.0 * ux, y - 4.0 * uy, z - 4.0), (x + 40.0 * ux, y + 40.0 * uy, z + 40.0))
    return bore.intersect(B(x - 20.0, x + 20.0, y - 20.0, y + 20.0, z + 0.6, z + 35.0))


def head_cover(style=None):
    """H21: head cover. One thin shell, printed upside down (roof on the bed, no supports): roof with the ring emblem,
    top bevel that follows the wall-bracket line, ribbed drum, and below the belt line a skirt that flares out to the
    outline of the box. A 45 deg lip inside the foot stiffens its free edges: a finger that pushes the middle of a
    side breaks the 1.2 mm wall along a layer at 39 N, and at 11 N without the lip (calculated, 13 MPa across layers).
    The cover slides on from above (no part of it is inside r 72.5), stands on the lid only (never
    on the antenna frame) and is held by the four lid screws through the bosses in its corners. The two soffit strips
    (H22) sit in the 1.2 mm reliefs of its foot."""
    style = style or COV_STYLE
    lim = abs(WALL_X) - COV_WALL_GAP
    z_roof, z0, t = COV_ROOF_IN + COV_ROOF, Z_TOP, COV_WALL
    zs = z0 + COV_SK_H                                     # top of the skirt = belt line where the ribs start
    r_top = COV_R_IN + COV_WALL + COV_RIB_H / 2.0          # cone radius there = the rib tips
    skin, r_max = _cov_skin(style, zs - 1.0, z_roof + 5.0)
    drum = skin.intersect(_cov_limit(z_roof, lim, zs - 1.0, r_max + 10.0))
    skirt = B(-COV_SK_X, COV_SK_X, -COV_SK_Y, COV_SK_Y, z0, zs, rz=COV_SK_R).intersect(
        K(r_top + COV_SK_H, r_top, (0, 0, z0), (0, 0, zs)))
    # inside of the skirt: the outline moved in by the wall, except the corner bosses and the lip under the eaves
    ri = r_top - t * math.sqrt(2.0)
    xi = COV_SK_X - t
    yi = COV_SK_Y - t

    def lip(inner, edge):                           # the room over a 45 deg lip that closes the foot in to `edge`
        return [(-(edge - 1.0), z0 - 1.0), (edge - 1.0, z0 - 1.0), (inner, z0 + inner - edge), (inner, zs + 2.0),
                (-inner, zs + 2.0), (-inner, z0 + inner - edge)]
    room = B(-xi, xi, -yi, yi, z0 - 1.0, zs + 1.0, rz=COV_SK_R - t).intersect(
        K(ri + COV_SK_H + 1.0, ri - 1.0, (0, 0, z0 - 1.0), (0, 0, zs + 1.0))).intersect(
        XZ(lip(xi, COV_LIP_X), -COV_SK_Y, COV_SK_Y)).intersect(YZ(lip(yi, COV_LIP_Y), -COV_SK_X, COV_SK_X))
    room = D(room, *[C(COV_BOSS_R, (x, y, z0 - 2.0), (x, y, zs + 2.0)) for (x, y) in cover_wells()])
    hole = C(COV_R_IN, (0, 0, z0 - 2.0), (0, 0, z_roof + 5.0))
    cut = [hole.intersect(_cov_limit(COV_ROOF_IN, lim - COV_BEVEL_T, z0 - 3.0, r_max + 10.0)), room]
    for (x, y) in cover_wells():
        cut += [C(1.7, (x, y, z0 - 1.0), (x, y, z0 + COV_SEAT + 0.01)),
                K(1.7, 3.2, (x, y, z0 + COV_SEAT), (x, y, z0 + COV_SEAT + 1.5)),       # 45 deg seat, prints without support
                C(COV_WELL_R, (x, y, z0 + COV_SEAT + 1.5), (x, y, zs + 1.0)),          # well, open to the top, and away from
                _leaning_well(x, y, z0 + COV_SEAT + 1.5)]                              # the drum
    for sgn in (1.0, -1.0):                                # reliefs for the soffit strips (front, back)
        rel = C(SOF_R + 0.2, (0, 0, z0 - 0.1), (0, 0, z0 + SOF_T + 0.2)).intersect(
            B(SOF_X - 0.3, SOF_R + 1.0, -SOF_R, SOF_R, z0 - 1.0, z0 + SOF_T + 1.0))
        cut.append(rel if sgn > 0 else rotz(rel, 180.0))
    (ra0, ra1), (rb0, rb1), rd, dep = COV_EMB              # emblem engraved in the roof (first layers of the print)
    zt = z_roof
    cut += [D(C(ra1, (0, 0, zt - dep), (0, 0, zt + 1.0)), C(ra0, (0, 0, zt - dep - 1.0), (0, 0, zt + 2.0))),
            D(C(rb1, (0, 0, zt - dep), (0, 0, zt + 1.0)), C(rb0, (0, 0, zt - dep - 1.0), (0, 0, zt + 2.0))),
            C(rd, (0, 0, zt - dep), (0, 0, zt + 1.0))]
    return D(U(drum, skirt), *cut)


def soffit_pins():
    """Axes (x, y) of the four blind holes in the lid top that take the pins of the two soffit strips."""
    px, py = SOF_PIN[0], SOF_PIN[1]
    return [(sx * px, sy * py) for sx in (1, -1) for sy in (1, -1)]


def cover_soffit(side=1):
    """H22 (x 2: front side = 1, back side = -1, the same part turned round): soffit strip. A 1 mm circular segment that
    lies on the lid and closes the crescent between the lid edge (x 67.5) and the inside of the cover (r 72.5). Two pins
    underneath sit in blind holes of the lid top, the arc lies in the relief under the foot of the cover. No screw, no
    glue. Laid on the lid just before the cover goes on (its centre of gravity is on the lid, so it stays there)."""
    z0 = Z_TOP
    seg = C(SOF_R, (0, 0, z0), (0, 0, z0 + SOF_T)).intersect(B(SOF_X, SOF_R + 1.0, -SOF_Y, SOF_Y, z0 - 1.0, z0 + SOF_T + 1.0))
    px, py, pr, pl = SOF_PIN
    pins = []
    for sy in (1, -1):
        pins += [C(pr, (px, sy * py, z0 - pl + 0.4), (px, sy * py, z0 + 0.01)),
                 K(pr - 0.4, pr, (px, sy * py, z0 - pl), (px, sy * py, z0 - pl + 0.4))]
    s = U(seg, *pins)
    return s if side > 0 else rotz(s, 180.0)
