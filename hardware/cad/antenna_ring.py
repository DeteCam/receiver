"""Antenna frame over the box: column H7 with its clip H25, rails H8, ring plates H9 / H16, fins H10, twist rings H17 / H18,
posts H13 (two pieces each), centre strip H15, and the two stiffeners H11 / H12."""
import math

import cadquery as cq

from dimensions import (
    BOSS_A, BOSS_R, BOSS_RAD, BUNDLE, BUNDLE_RING, BUTTRESS_PTS, CFIN_TAIL, CLIP_END, CLIP_H, CLIP_NOSE, CLIP_PEG, CLIP_R, COL_R, CPIN_Z, EAR_U, EAR_W0, EAR_W1,
    FIN_R0, FIN_R1, FIN_T, FIN_TAIL, FIN_Z, LOCK_R, LOCK_U, LOCK_W, LO_Z0, LO_Z1, PEG_D, PEG_DZ, PEG_L, PEG_LEAD, PLATE_R,
    PLATE_Z0, PLATE_Z1, POST_BACK, POST_CORNER, POST_FOOT, POST_HEAD, POST_KEY, POST_PTS, POST_RIB, POST_ROOF, POST_SOCKET, POST_TONGUE,
    POST_W0, POST_W1, RAILS, RAIL_RIB, RAIL_TEN, RAIL_TOP, RAIL_X, RELIEF, RING_R, RING_T, RING_TOP, SLOT_RIB, STRIP, TAB_GAP,
    TAB_W, TIER_DZ, TWIST, UP_Z0, UP_Z1, Z_RIM, Z_TOP, slant, tier_z)
from solids import B, C, D, K, U, XY, XZ, YZ, col_ribs, csink, lead_hole, rotz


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


def rails(press=True):
    """H8: two cable rails 8 x 1.5 mm, from the lid through the lower plate and the centre strip to the upper plate. 6 mm tenons at
    both ends; the shoulders sit on the lid and touch the upper plate from below (caught, no glue). Small ribs on both edges of a
    tenon press in its slot, so the rail does not rattle. press=False: without the ribs, for clearance sweeps."""
    out = []
    e, h = RAIL_RIB, 0.8                                                         # how far a rib stands out, half its length
    for y0, y1 in RAILS:
        s = [B(RAIL_X[0], RAIL_X[1], y0, y1, Z_TOP, RAIL_TOP),
             B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, Z_RIM, Z_TOP + 0.01),
             B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, RAIL_TOP - 0.01, UP_Z1)]
        if press:
            for zc in ((Z_RIM + Z_TOP) / 2.0, (UP_Z0 + UP_Z1) / 2.0):
                for xr, sg in ((RAIL_TEN[0], -1.0), (RAIL_TEN[1], 1.0)):
                    s.append(XZ([(xr - sg * 0.1, zc - h - 0.35), (xr + sg * e, zc - h), (xr + sg * e, zc + h),
                                 (xr - sg * 0.1, zc + h + 0.35)], y0, y1))
        out.append(U(*s))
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


def _common_holes(z0, z1, tenon=False, bundle=BUNDLE_RING):
    """Cable bundle and rails. The hole of the bundle has a lead-in on both faces; 0.5 mm of it goes into the 1.1 mm walls that
    guide the rails, 0.6 mm of them stay at the face."""
    cut = [lead_hole(*bundle, z0, z1, top=(1.5, 0.5, 1.5), bottom=(1.0, 0.5, 1.0))]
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
           B(-1.05, 1.05, -7.15, 7.15, PLATE_Z0 - 1, PLATE_Z1 + 1)] + _common_holes(PLATE_Z0, PLATE_Z1, bundle=BUNDLE)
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
    """Screw axes (x, y) of post i: foot (flat head from under the lid), shoulder (pan head on the foot of the upper piece, through
    the lower plate), head (flat head from the upper plate top). All plastic M3 x 10 into nuts slid in from +x."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    return (x0 + 4.4, y), (x0 + 10.5, y), (x0 + 4.4, y)


def post_lower(i, press=True):
    """H13a: lower piece of post i, lid .. lower plate. The lower plate lies on its shoulder (z LO_Z0); the tongue of the upper
    piece stands in the socket of the shoulder, held by two crush ribs. The key under the back edge of its foot stands in a slot of
    the lid (post_key_slot): one screw holds the foot, and without the key the post could turn on it or be put on back to front.
    It prints lying on its -x face, POST_BACK behind that of the upper piece: floor and roof of the socket lie on 0.2 mm layers,
    and the key starts on the bed. press=False: without the ribs, for clearance sweeps."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    xb = x0 - POST_BACK
    (fx, fy), (sx, sy), _ = post_screws(i)
    s = U(B(xb, xb + POST_W0, y - 3.0, y + 3.0, Z_TOP, LO_Z0),
          B(xb, x0 + 8.0, y - 4.0, y + 4.0, Z_TOP, Z_TOP + 9.0),
          B(xb, xb + POST_KEY[0], y - 4.0, y + 4.0, Z_TOP - POST_KEY[1], Z_TOP + 0.01),
          B(xb, x0 + 14.0, y - 4.0, y + 4.0, LO_Z0 - 10.0, LO_Z0))
    w = POST_W1 / 2 + 0.15                                                       # half width of the socket
    zn = LO_Z0 - POST_ROOF                                                       # top of the nut slot
    s = D(s, C(1.7, (fx, fy, Z_TOP - 0.1), (fx, fy, Z_TOP + 7.5)),
          B(fx - 3.3, x0 + 8.1, fy - 2.85, fy + 2.85, Z_TOP + 2.5, Z_TOP + 5.3),
          C(1.7, (sx, sy, LO_Z0 + 0.1), (sx, sy, LO_Z0 - 7.5)),
          B(sx - 3.3, x0 + 14.1, sy - 2.85, sy + 2.85, zn - 2.8, zn),
          B(x0 - 0.2, x0 + 4.8, y - w, y + w, LO_Z0 - POST_SOCKET, LO_Z0 + 0.1))
    z0, z1 = LO_Z0 - POST_SOCKET - 0.01, LO_Z0 - 1.0
    ribs = [B(x0 - 0.21, x0, y - 0.8, y + 0.8, z0, z1)]                          # one layer on the floor: the tongue lies on it
    if press:
        for sg in (-1.0, 1.0):                                                   # side walls: two layers touch the tongue, lead-in
            a, b = y + sg * (w + 0.01), y + sg * (w - POST_RIB)                  # at the top
            lead = YZ([(a, z0), (b, z0), (b, z1 - 0.5), (a, z1)], x0 + 1.0, x0 + 3.4)
            ribs.append(XY([(x0 + 1.74, a), (x0 + 2.0, b), (x0 + 2.4, b), (x0 + 2.66, a)], z0, z1).intersect(lead))
    return U(s, *ribs)


def post_key_slot(i):
    """Slot in the lid top for the key of post i, one layer wider at the face (that face prints on the bed)."""
    x, y = POST_PTS[i]
    w, _, g, d = POST_KEY
    xb = x - POST_W0 / 2 - POST_BACK
    return U(B(xb - g, xb + w + g, y - 4.0 - g, y + 4.0 + g, Z_TOP - d, Z_TOP + 1.0),
             B(xb - g - 0.2, xb + w + g + 0.2, y - 4.2 - g, y + 4.2 + g, Z_TOP - 0.2, Z_TOP + 1.0))


def post_upper(i):
    """H13b: upper piece of post i, lower plate .. upper plate. The tongue goes through the hole of the lower plate into H13a, the
    foot lies on the plate and is screwed down beside the tongue, the head carries the upper plate (z UP_Z0). One corner of the
    foot is cut off: the cable of element 13 runs past the rear leg there (all three legs are the same, so none can be mixed
    up). It prints lying on its -x face, which all sections share."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    _, (sx, sy), (tx, ty) = post_screws(i)
    h, zf = POST_W1 / 2, LO_Z1 + POST_FOOT
    zt = LO_Z0 - POST_TONGUE
    s = U(XZ([(x0, zt), (x0 + POST_W1 - 0.6, zt), (x0 + POST_W1, zt + 0.6), (x0 + POST_W1, UP_Z0), (x0, UP_Z0)], y - h, y + h),
          B(x0, x0 + 14.0, y - 4.0, y + 4.0, LO_Z1, zf),
          B(x0, x0 + POST_HEAD, y - 4.0, y + 4.0, UP_Z0 - 9.0, UP_Z0),
          YZ([(y - 4.0, zf - 0.01), (y + 4.0, zf - 0.01), (y + h, zf + 5.0), (y - h, zf + 5.0)], x0, x0 + POST_W1),      # the root of
          XZ([(x0 + POST_W1 - 0.01, zf - 0.01), (x0 + 7.2, zf - 0.01), (x0 + POST_W1 - 0.01, zf + 6.0)], y - h, y + h))  # the body
    cut = [YZ([(y + sg * (h + 0.1), zt - 0.1), (y + sg * (h - 0.6), zt - 0.1), (y + sg * (h - 0.6), zt), (y + sg * h, zt + 0.6),
               (y + sg * (h + 0.1), zt + 0.6)], x0 - 0.1, x0 + POST_W1 + 0.1) for sg in (-1.0, 1.0)]     # lead-in of the tongue
    e = x0 + 14.1, y + 4.1
    cut += [XY([e, (e[0] - POST_CORNER - 0.2, e[1]), (e[0], e[1] - POST_CORNER - 0.2)], LO_Z1 - 0.1, zf + 0.1),
            C(1.7, (sx, sy, LO_Z1 - 0.1), (sx, sy, zf + 0.1)),
            C(1.7, (tx, ty, UP_Z0 + 0.1), (tx, ty, UP_Z0 - 7.5)),
            B(tx - 3.3, x0 + POST_HEAD + 0.1, ty - 2.85, ty + 2.85, UP_Z0 - 5.3, UP_Z0 - 2.5)]
    return D(s, *cut)


def column_clip(press=True):
    """H25: clip under the lid that keeps the column down. It is pushed on from the side (+x), without a screw: its peg goes into the
    cross hole of the column tenon and two noses close behind the tenon. The tenon ends 5 mm under the lid and the hole is only
    2.5 mm under it, less than the half width of a screw head. The clip pulls the column down on the lid without a gap: the lower
    edge of the peg stands 0.15 mm into the hole, and two ribs of one 0.2 mm layer press on the lid (they take up its thickness).
    press=False: without both, for clearance sweeps. It prints as it lies; the peg rises toward its tip, so it needs no support."""
    zc, r = Z_TOP - 5.5, 6.0                                                     # axis of the cross hole, radius of the tenon
    z1, z0 = Z_RIM, Z_RIM - CLIP_H
    outer = U(C(CLIP_R, (0, 0, z0), (0, 0, z1)), B(-CLIP_END, 0.0, -CLIP_R, CLIP_R, z0, z1))
    bore = U(C(r + 0.15, (0, 0, z0 - 1), (0, 0, z1 + 1)), B(-CLIP_END - 1.0, 0.0, -r - 0.15, r + 0.15, z0 - 1, z1 + 1))
    s = D(outer, bore)
    xn = -math.sqrt((r + 0.1) ** 2 - (r + 0.15 - CLIP_NOSE) ** 2)                # the noses touch the tenon behind its widest part
    noses = [XY([(-CLIP_END, sg * (r + 0.25)), (-CLIP_END, sg * (r + 0.15)), (xn - 1.2, sg * (r + 0.15 - CLIP_NOSE)),
                 (xn, sg * (r + 0.15 - CLIP_NOSE)), (xn + 1.6, sg * (r + 0.15)), (xn + 1.6, sg * (r + 0.25))], z0, z1) for sg in (-1.0, 1.0)]

    def dia(x, hy, hz):
        return cq.Wire.makePolygon([cq.Vector(x, -hy, zc), cq.Vector(x, 0, zc - hz), cq.Vector(x, hy, zc), cq.Vector(x, 0, zc + hz)],
                                   close=True)
    hz = CLIP_PEG if press else 1.6
    w0, w1, w2 = dia(r + 0.6, 1.5, hz), dia(r - 1.4, 1.5, hz), dia(r - 3.0, 0.7, 0.6)
    peg = U(cq.Solid.makeLoft([w0, w1], True), cq.Solid.makeLoft([w1, w2], True))
    ribs = [B(-6.0, 1.5, min(sg * 7.2, sg * 7.7), max(sg * 7.2, sg * 7.7), z1 - 0.01, z1 + 0.2) for sg in (-1.0, 1.0)] if press else []
    return U(s, peg, *noses, *ribs)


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
    """H12: removable stiffener at the foot of the rails, z -88.9..-70; the bundle stays free between the rails. Its opening is as long
    as the hole in the lid, with a lead-in at the front. Its two screws are 2 mm out of line, so it cannot go on back to front."""
    side = lambda y0, y1: XZ([(-54.0, Z_TOP), (-36.0, Z_TOP), (-39.0, -70.0), (-51.0, -70.0)], y0, y1)  # noqa: E731
    s = U(side(-20.25, -17.4), side(-5.1, -2.25),
          XZ([(-54.0, Z_TOP), (-50.2, Z_TOP), (-50.2, -70.0), (-51.0, -70.0)], -20.25, -2.25),
          B(-56.0, -34.0, -28.0, 5.5, Z_TOP, Z_TOP + 2.5, rz=3.0))
    x1, zb = BUNDLE[1], Z_TOP + 2.5
    cut = [B(BUNDLE[0], x1, -17.4, -5.1, Z_TOP - 1, -69.0),                              # rails + bundle space
           XZ([(x1 - 0.01, zb - 1.2), (x1 + 1.25, zb + 0.06), (x1 - 0.01, zb + 0.06)], -17.4, -5.1)]
    for x, y in BUTTRESS_PTS:
        cut.append(C(1.7, (x, y, Z_TOP - 1), (x, y, Z_TOP + 3.5)))
    return D(s, *cut)


def gauge_height():
    """Height of the highest corner of a placed fin above the top of its plate (fin centre 1 mm above the plate top)."""
    b = fin(0).BoundingBox()
    return b.zmax - UP_Z1
