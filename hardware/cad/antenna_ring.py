"""Antenna frame over the box: column H7, rails H8, ring plates H9 / H16, fins H10, twist rings H17 / H18, posts H13,
centre strip H15, and the two stiffeners H11 / H12."""
import math

import cadquery as cq

from dimensions import (
    BOSS_A, BOSS_R, BOSS_RAD, CFIN_TAIL, COL_R, CPIN_Z, EAR_U, EAR_W0, EAR_W1, FIN_R0, FIN_R1, FIN_T, FIN_TAIL, FIN_Z, LOCK_R,
    LOCK_U, LOCK_W, LO_Z0, LO_Z1, PEG_D, PEG_DZ, PEG_L, PEG_LEAD, PLATE_R, PLATE_Z0, PLATE_Z1, POST_PTS, POST_W0, POST_W1,
    RAILS, RAIL_TEN, RAIL_TOP, RAIL_X, RELIEF, RING_R, RING_T, RING_TOP, SLOT_RIB, STRIP, TAB_GAP, TAB_W, TIER_DZ, TWIST,
    UP_Z0, UP_Z1, Z_RIM, Z_TOP, slant, tier_z)
from solids import B, C, D, K, U, XZ, YZ, col_ribs, csink, rotz


def column():
    """H7: column r 9, tenons into the centre strip (r 8) and the lid (r 6), slot for the centre fin.
    The fin slot goes down to -28.3 with a 1.5 mm pocket on the film side (+x), and a plastic M3 x 20
    crosses the column and the fin at z -24 (under the film, which ends at -17.5)."""
    s = U(C(COL_R, (0, 0, Z_TOP), (0, 0, PLATE_Z0)),
          C(8.0, (0, 0, PLATE_Z0), (0, 0, PLATE_Z1)),
          C(6.0, (0, 0, Z_TOP - 8.0), (0, 0, Z_TOP)))
    cut = [B(-1.05, 1.05, -7.15, 7.15, CFIN_TAIL - 0.3, PLATE_Z1 + 0.1),         # lower half of the centre fin
           B(1.0, 1.05 + RELIEF[2], -5.0, 5.0, -18.5, PLATE_Z1 + 0.1),           # film-side pocket (film 9 x 35 on +x)
           C(1.6, (-7, 0, Z_TOP - 5.5), (7, 0, Z_TOP - 5.5)),                    # cross pin below the lid
           C(1.7, (-10, 0, CPIN_Z), (10, 0, CPIN_Z)),                            # centre-fin pin
           B(-10, -8.5, -3.5, 3.5, CPIN_Z - 3.5, CPIN_Z + 3.5), B(8.5, 10, -3.5, 3.5, CPIN_Z - 3.5, CPIN_Z + 3.5)]  # flats
    return D(s, *cut)


def rails():
    """H8: two cable rails 8 x 1.5 mm, from the lid through the lower plate and the centre strip to the upper plate. 6 mm tenons at
    both ends; the shoulders sit on the lid and touch the upper plate from below (caught, no glue)."""
    out = []
    for y0, y1 in RAILS:
        out.append(U(B(RAIL_X[0], RAIL_X[1], y0, y1, Z_TOP, RAIL_TOP),
                     B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, Z_RIM, Z_TOP + 0.01),
                     B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, RAIL_TOP - 0.01, UP_Z1)))
    return out


def _fin_local(lower=False):
    """A ring fin before it is placed: radial plate r 52..67, 1.8 thick, along the element axis (local z) from FIN_TAIL
    to +20. Notches mark the film corners (film 9 x 35, centred). The outer ear is the stop on the plate top; the tail below the
    film has the tangential lock hole. The hole leans the other way in the lower fins (H10b)."""
    s = U(B(FIN_R0, FIN_R1, -FIN_T / 2, FIN_T / 2, FIN_TAIL, FIN_Z),
          B(EAR_U[0] - 0.01, EAR_U[1], -FIN_T / 2, FIN_T / 2, EAR_W0, EAR_W1))
    cut = [B(r - 0.4, r + 0.4, -2, 2, FIN_Z - 0.8, FIN_Z + 1) for r in (55.5, 64.5)]
    cut += [B(FIN_R1 - 0.8, FIN_R1 + 1, -2, 2, z - 0.4, z + 0.4) for z in (-17.5, 17.5)]
    dz = -1.0 if lower else 1.0                   # local direction of the world tangent: (0, 1, dz) / sqrt 2
    d = 4.0 / math.sqrt(2.0)
    for du in (0.0, 0.4, 0.8, 1.2):              # slot 1.2 mm long toward +u (the peg travels on an arc of r 62)
        cut.append(C(LOCK_R, (LOCK_U + du, -d, LOCK_W - dz * d), (LOCK_U + du, d, LOCK_W + dz * d)))
    if lower:                                     # mark: corner notch at the tail end, outer edge
        cut.append(B(FIN_R1 - 2.0, FIN_R1 + 1, -2, 2, FIN_TAIL - 1, FIN_TAIL + 2.0))
    return D(s, *cut)


def place_ring(shape, k):
    """Lean a shape built along +x about its radial (x) axis so that its local z leans +-45 deg toward the
    tangent (as ring_antenna_nec2 elem_slant_deg), lift it to its tier and turn it to element k."""
    v = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -slant(k))
    v = v.translate(cq.Vector(0, 0, tier_z(k)))
    return v.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 22.5 * k)


def _fin_slot(k):
    """Slanted slot of fin k through its plate (0.15 mm clearance on every side) + a 1.5 mm pocket on the film side.
    The film is on the face of the fin that looks up: -t on the upper fins (+45 deg), +t on the lower fins (-45 deg);
    the twist-ring tabs come from the other face."""
    a = B(FIN_R0 - 0.15, FIN_R1 + 0.15, -FIN_T / 2 - 0.15, FIN_T / 2 + 0.15, -FIN_Z - 20, FIN_Z + 10)
    if k % 2 == 0:
        b = B(RELIEF[0], RELIEF[1], -FIN_T / 2 - 0.15 - RELIEF[2], -FIN_T / 2 - 0.1, -FIN_Z - 20, FIN_Z + 10)
    else:
        b = B(RELIEF[0], RELIEF[1], FIN_T / 2 + 0.1, FIN_T / 2 + 0.15 + RELIEF[2], -FIN_Z - 20, FIN_Z + 10)
    return place_ring(U(a, b), k)


def _slot_ribs(ks, z0, z1):
    """Two ribs in each fin slot on the tab-side face (away from the film pocket), near the inner and the outer
    edge of the fin, reaching SLOT_RIB into the 0.15 mm gap: the fin is pressed onto the film-side wall and cannot
    rattle in its slot. Cut to the plate thickness."""
    out = []
    slab = C(PLATE_R + 1.0, (0, 0, z0), (0, 0, z1))
    for k in ks:
        sg = 1.0 if k % 2 == 0 else -1.0             # film on -t (upper fins) / +t (lower fins): ribs on the other face
        t0 = sg * (FIN_T / 2 + 0.15 - SLOT_RIB)
        t1 = sg * (FIN_T / 2 + 0.15 + 0.3)
        for (u0, u1) in ((FIN_R0 + 0.6, FIN_R0 + 2.6), (FIN_R1 - 2.6, FIN_R1 - 0.6)):
            out.append(place_ring(B(u0, u1, min(t0, t1), max(t0, t1), -FIN_Z - 20, FIN_Z + 10), k).intersect(slab))
    return out


def _common_holes(z0, z1, tenon=False):
    cut = [B(-48.5, -41.5, -14.5, -8.0, z0 - 1, z1 + 1)]                              # cable bundle
    for y0, y1 in RAILS:
        if tenon:
            cut.append(B(RAIL_TEN[0] - 0.15, RAIL_TEN[1] + 0.15, y0 - 0.15, y1 + 0.15, z0 - 1, z1 + 1))
        else:
            cut.append(B(RAIL_X[0] - 0.15, RAIL_X[1] + 0.15, y0 - 0.15, y1 + 0.15, z0 - 1, z1 + 1))
    return cut


def _bosses(tier, z_plate_bottom):
    """3 bosses under a ring plate down to its twist ring; nut slot open outward, plastic M3 x 10 from below."""
    add, cut = [], []
    zr = RING_TOP[tier]
    for a in BOSS_A[tier]:
        b = C(BOSS_R, (BOSS_RAD, 0, z_plate_bottom + 0.01), (BOSS_RAD, 0, zr))
        h = C(1.7, (BOSS_RAD, 0, zr - 0.1), (BOSS_RAD, 0, zr + 10.5))
        n = B(BOSS_RAD - 3.3, BOSS_RAD + BOSS_R + 0.1, -2.85, 2.85, zr + 2.4, zr + 5.2)
        add.append(rotz(b, a))
        cut += [rotz(h, a), rotz(n, a)]
    return add, cut


def upper_plate(press=True):
    """H9: upper ring plate r 70, z 36..39: slanted slots for the 8 upper fins (even k, +45 deg) with film-side relief,
    bundle hole, rail tenon slots, post screws (countersunk from the top), 3 bosses for the twist ring.
    Printed upside down (top face on the bed: smooth for the cables)."""
    s = C(PLATE_R, (0, 0, UP_Z0), (0, 0, UP_Z1))
    add, cut = _bosses(1, UP_Z0)
    s = U(s, *add)
    cut += _common_holes(UP_Z0, UP_Z1, tenon=True) + [_fin_slot(k) for k in range(0, 16, 2)]
    for i in range(len(POST_PTS)):
        tx, ty = post_screws(i)[2]
        cut.append(csink(tx, ty, UP_Z1, down=True, depth=4.0))
    s = D(s, *cut)
    return U(s, *_slot_ribs(range(0, 16, 2), UP_Z0, UP_Z1)) if press else s


def lower_plate(press=True):
    """H16: lower ring plate r 70, z -44..-41: slanted slots for the 8 lower fins (odd k, -45 deg) with film-side relief;
    the column passes its centre; it rests on the post shoulders and is screwed to them (countersunk from the top);
    3 bosses for the twist ring. Printed upside down."""
    s = C(PLATE_R, (0, 0, LO_Z0), (0, 0, LO_Z1))
    add, cut = _bosses(-1, LO_Z0)
    s = U(s, *add)
    cut += _common_holes(LO_Z0, LO_Z1) + [_fin_slot(k) for k in range(1, 16, 2)]
    cut.append(C(COL_R + 0.2, (0, 0, LO_Z0 - 1), (0, 0, LO_Z1 + 1)))
    for i in range(len(POST_PTS)):
        b = post_box(i, "up", 0.15)
        cut.append(B(b[0], b[1], b[2], b[3], LO_Z0 - 1, LO_Z1 + 1))
        sx, sy = post_screws(i)[1]
        cut.append(csink(sx, sy, LO_Z1, down=True, depth=4.0))
    s = D(s, *cut)
    return U(s, *_slot_ribs(range(1, 16, 2), LO_Z0, LO_Z1)) if press else s


def lock_ring(tier, opened=False, crush=True):
    """H17 (upper, tier 1) / H18 (lower, tier -1): twist ring under a ring plate. Each of its 8 tabs carries a diamond
    peg that enters the tangential hole of a fin tail when the ring is turned by TWIST (upper: clockwise seen from above,
    lower: counter-clockwise). Its 3 screw holes are arc slots: the plastic M3 x 10 (from below into the plate bosses)
    hold the ring loosely while the fins go in, then the ring is turned and the screws are tightened. The pegs stop the
    fin both ways along its slanted axis; the ear on the plate top sets its height. opened=True: before the turn.
    crush=True (as printed): the root of each peg is PEG_DZ high (the hole is r 1.5), so it presses 0.2 mm into
    the top and the bottom of the fin hole and the fin cannot move along its axis. The tip keeps
    PEG_D and a PEG_LEAD taper joins them. crush=False: pegs without the press, for the clearance sweep of the twist."""
    zt = RING_TOP[tier]
    s = D(C(RING_R[1], (0, 0, zt - RING_T), (0, 0, zt)), C(RING_R[0], (0, 0, zt - RING_T - 1), (0, 0, zt + 1)))
    ks = range(0, 16, 2) if tier > 0 else range(1, 16, 2)
    sg = 1.0 if tier > 0 else -1.0                  # tab on the +y side (upper) / -y side (lower) of the fin, k = 0 frame
    tz = tier * TIER_DZ
    a = math.radians(45.0)
    th = FIN_T / 2.0 / math.cos(a)                  # half width of the fin's horizontal section (1.273)
    zh = tz + LOCK_W * math.cos(a)                  # height of the fin hole

    def yface(z):                                   # tab face, parallel to the fin, TAB_GAP (horizontal) away from it
        return sg * (z - tz) + sg * (th + TAB_GAP)
    z0, z1 = zt - 0.01, zh + 1.5
    yf0, yf1 = yface(z0), yface(z1)
    yfar = yf1 + sg * TAB_W
    tab = YZ([(yf0, z0), (yfar, z0), (yfar, z1), (yf1, z1)], LOCK_U - 3.0, LOCK_U + 3.0)
    yp = yface(zh)
    q = [(LOCK_U - PEG_D, zh), (LOCK_U, zh - PEG_D), (LOCK_U + PEG_D, zh), (LOCK_U, zh + PEG_D)]
    if crush:
        ln = PEG_L + 0.3

        def dia(y, hz):
            return [cq.Vector(LOCK_U - PEG_D, y, zh), cq.Vector(LOCK_U, y, zh - hz), cq.Vector(LOCK_U + PEG_D, y, zh),
                    cq.Vector(LOCK_U, y, zh + hz)]
        w0, w1, w2 = (cq.Wire.makePolygon(dia(y, hz), close=True) for y, hz in ((0.0, PEG_DZ), (ln - PEG_LEAD, PEG_DZ), (ln, PEG_D)))
        peg = U(cq.Solid.makeLoft([w0, w1], True), cq.Solid.makeLoft([w1, w2], True))  # along +y from y = 0
    else:
        peg = cq.Workplane("XZ").polyline(q).close().extrude(-PEG_L - 0.3).val()   # along +y from y = 0
    if sg > 0:
        peg = peg.mirror("XZ").translate(cq.Vector(0, yp + 0.3, 0))           # toward -y from the tab face
    else:
        peg = peg.translate(cq.Vector(0, yp - 0.3, 0))                         # toward +y
    unit = U(tab, peg)
    s = U(s, *[rotz(unit, 22.5 * k) for k in ks])
    cut = []
    for ang in BOSS_A[tier]:                        # arc slots from the opened to the locked screw position
        for i in range(9):
            a1 = ang - sg * TWIST * i / 8.0
            cut.append(rotz(C(1.7, (BOSS_RAD, 0, zt - RING_T - 1), (BOSS_RAD, 0, zt + 1)), a1))
    s = D(s, *cut)
    if opened:
        s = rotz(s, sg * TWIST)
    return s


def centre_strip(press=True):
    """H15: centre strip z -4..-1: holds the centre fin on the column top; the
    reference cable runs on it along the spine to the bundle. 3 crush ribs in the r 8.15 hole (column r 8)."""
    x0, x1, y0, y1 = STRIP
    s = B(x0, x1, y0, y1, PLATE_Z0, PLATE_Z1, rz=4.0)
    cut = [C(8.15, (0, 0, PLATE_Z0 - 1), (0, 0, PLATE_Z1 + 1)),
           B(-1.05, 1.05, -7.15, 7.15, PLATE_Z0 - 1, PLATE_Z1 + 1)] + _common_holes(PLATE_Z0, PLATE_Z1)
    s = D(s, *cut)
    return U(s, *col_ribs(8.15, PLATE_Z0 + 0.5, PLATE_Z1)) if press else s


def fin(k, lower=None):
    """H10: fin k (0..15 leaning ring fins on their tiers, 16 = upright centre fin in the y-z plane).
    The centre fin reaches down to CFIN_TAIL inside the column; it has an ear on +y that sits on the centre strip and a 3.4 mm
    hole for the pin through the column."""
    if k == 16:
        s = U(B(-FIN_T / 2, FIN_T / 2, -7.0, 7.0, CFIN_TAIL, FIN_Z),
              B(-FIN_T / 2, FIN_T / 2, 7.0 - 0.01, 9.5, PLATE_Z1, PLATE_Z1 + 2.5))
        cut = [B(-2, 2, y - 0.4, y + 0.4, FIN_Z - 0.8, FIN_Z + 1) for y in (-4.5, 4.5)]
        cut.append(C(1.7, (-2, 0, CPIN_Z), (2, 0, CPIN_Z)))
        return D(s, *cut)
    return place_ring(_fin_local(lower=(k % 2 == 1)), k)


def post_box(i, part, grow=0.0):
    """Sections of post i, all flush with its -x face (x0 = x - 3) so that it prints lying on that face:
    'low' 6 x 6 lid..lower plate, 'up' 4.5 x 4.5 lower..upper plate."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    w, z0, z1 = {"low": (POST_W0, Z_TOP, LO_Z0), "up": (POST_W1, LO_Z0, UP_Z0)}[part]
    return x0 - grow, x0 + w + grow, y - w / 2 - grow, y + w / 2 + grow, z0, z1


def post_screws(i):
    """Screw axes (x, y) of post i: foot (flat head from under the lid), shoulder (from the lower plate top),
    head (from the upper plate top). All plastic M3 x 10 flat head (FM-3X10) into nuts slid in from +x."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    return (x0 + 4.4, y), (x0 + 10.5, y), (x0 + 4.4, y)


def post(i):
    """H13: post i (3 posts): carries the lower plate on its shoulder (z -44) and the upper plate on its top (z 36).
    Foot, shoulder and head blocks have nut slots for three flat-head screws (no glue)."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    (fx, fy), (sx, sy), (tx, ty) = post_screws(i)
    s = U(B(x0, x0 + POST_W0, y - 3.0, y + 3.0, Z_TOP, LO_Z0),
          B(x0, x0 + POST_W1, y - 2.25, y + 2.25, LO_Z0 - 0.01, UP_Z0),
          B(x0, x0 + 8.0, y - 4.0, y + 4.0, Z_TOP, Z_TOP + 9.0),
          B(x0, x0 + 14.0, y - 4.0, y + 4.0, LO_Z0 - 10.0, LO_Z0),
          B(x0, x0 + 8.0, y - 4.0, y + 4.0, UP_Z0 - 9.0, UP_Z0))
    cut = [C(1.7, (fx, fy, Z_TOP - 0.1), (fx, fy, Z_TOP + 7.5)),
           B(fx - 3.3, x0 + 8.1, fy - 2.85, fy + 2.85, Z_TOP + 2.5, Z_TOP + 5.3),
           C(1.7, (sx, sy, LO_Z0 + 0.1), (sx, sy, LO_Z0 - 7.5)),
           B(sx - 3.3, x0 + 14.1, sy - 2.85, sy + 2.85, LO_Z0 - 5.3, LO_Z0 - 2.5),
           C(1.7, (tx, ty, UP_Z0 + 0.1), (tx, ty, UP_Z0 - 7.5)),
           B(tx - 3.3, x0 + 8.1, ty - 2.85, ty + 2.85, UP_Z0 - 5.3, UP_Z0 - 2.5)]
    return D(s, *cut)


def column_sleeve():
    """H11: removable stiffener over the foot of the column, z -88.9..-70 only (keeps 15 mm and more from the films)."""
    s = U(K(18.0, 12.0, (0, 0, Z_TOP), (0, 0, -70.0)), C(23.0, (0, 0, Z_TOP), (0, 0, Z_TOP + 2.5)))
    cut = [C(COL_R + 0.2, (0, 0, Z_TOP - 1), (0, 0, -69))]
    for a in (90, 210, 330):
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_TOP - 1), (x, y, Z_TOP + 3.5)))
        cut.append(C(3.6, (x, y, Z_TOP + 2.5), (x, y, Z_TOP + 12)))               # room for the screw heads (7.2 mm, pan heads up to 6 mm)
    return D(s, *cut)


def rail_buttress():
    """H12: removable stiffener at the foot of the rails, z -88.9..-70; the bundle stays free between the rails."""
    side = lambda y0, y1: XZ([(-54.0, Z_TOP), (-36.0, Z_TOP), (-39.0, -70.0), (-51.0, -70.0)], y0, y1)  # noqa: E731
    s = U(side(-20.25, -17.4), side(-5.1, -2.25),
          XZ([(-54.0, Z_TOP), (-50.2, Z_TOP), (-50.2, -70.0), (-51.0, -70.0)], -20.25, -2.25),
          B(-56.0, -34.0, -28.0, 5.5, Z_TOP, Z_TOP + 2.5, rz=3.0))
    cut = [B(-48.5, -41.5, -14.5, -8.0, Z_TOP - 1, Z_TOP + 4),
           B(-50.2, -39.8, -17.4, -5.1, Z_TOP - 1, -69.0)]                          # rails + bundle space
    for y in (-24.0, 1.5):
        cut.append(C(1.7, (-45.0, y, Z_TOP - 1), (-45.0, y, Z_TOP + 3.5)))
    return D(s, *cut)


def gauge_height():
    """Height of the highest corner of a placed fin above the top of its plate (fin centre 1 mm above the plate top)."""
    b = fin(0).BoundingBox()
    return b.zmax - UP_Z1
