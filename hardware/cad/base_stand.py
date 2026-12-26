"""Base (does not nod): tray B1, deck with both towers B2, tower cover B3, battery door B4, tower cap B5, power bank frame B6,
cover of the wire groove B8, and the holders of the AR marker cards."""
import math

import cadquery as cq

from dimensions import (
    ANCHOR_TOP, ANCHOR_Y, B8_PLUG, B8_TONGUE_X, B8_TOP_PLATE, B8_TOP_PLUG, B8_TOP_TONGUE, BANK, BANK_FOOT, BANK_LEAF,
    BANK_LEAF_X, BANK_MIDDLE, BANK_RIB, BANK_SLOPE, BANK_WALL, BANK_Y0, BAY_X, BAY_Y1, BELL_X, BELL_Z, BOSS_PTS, BY, CAP_NUT, CORD_Z,
    COVER_NUT, COVER_PTS, COVER_Y1, DECK_POCKET, DECK_Z0, DECK_Z1, DOOR_BUMP, DOOR_GAP, FEET, FLARE_R, FOOT_HOLE, FOOT_SEAT_D,
    FOOT_SEAT_R,
    GB_BOT, GB_HUB, GB_HUB_SEAT, GB_PLANE, GB_POCKET_X, GB_RIB_FLAT, GB_RIB_H, GB_RIB_Y, GB_RIB_Z, GB_ROOF_GAP, GB_TOP,
    GRIP_C, GROOVE_Y1, HUB_FACE, MARK_CARD, MARK_Y, MARK_Z, MOTOR_CAV, MOTOR_CAV_Z, PD_ROOM, PD_TIE_Y, PEG_H, PEG_PTS, PEG_RIB_T,
    PEG_SLOT_C, PEG_TIP, PLAN_R, PLUG_X, PLUG_Y0, PLUG_Z, PLUNGER_FREE, PLUNGER_HOLE, PL_FLOOR, PL_WALL, PL_X, PL_Y0, PL_Y1, PL_Z0,
    PUL1, PUL1_BOSS, PUL1_CHEEK_Y1, PUL2, PUL2_POST_R, PUL_B, PUL_D, PUL_Y, SHAFT_BRG_CH, SHAFT_BRG_R, SPRING_X,
    SW_CUT_Y, SW_CUT_Z, SW_Y, SW_Z, TIE_COIL, TIE_D, TIE_P4, TIE_W, TOWER_GROOVE_X, TOWER_L_Y0, TOWER_L_Y1, TOWER_R_RIM,
    TOWER_R_RIM_Y, TOWER_R_TOP, TOWER_R_Y0, TOWER_R_Y1, V_HALF, WAGO_E, WIRE_DROP_X, WIRE_RUN_X1, WIRE_RUN_Z, ZP)
from solids import B, C, D, K, U, XY, XZ, YZ, hexnut, text


def _rr_prism(x0, x1, y0, y1, z0, z1, r):
    """Rounded rectangle in plan (radius r), from z0 to z1."""
    return B(x0, x1, y0, y1, z0, z1, rz=r)


def base_envelope(z0=None, z1=None):
    """Outside of the base (tray + deck): plan = rounded rectangle R PLAN_R; the front and back
    bottom edges are cut at 45 deg (GRIP_C) so that the fingers get under the base from the front and the back."""
    z0 = PL_Z0 if z0 is None else z0
    z1 = DECK_Z1 if z1 is None else z1
    c = GRIP_C
    prof = XZ([(-(PL_X - c), PL_Z0), (PL_X - c, PL_Z0), (PL_X, PL_Z0 + c), (PL_X, z1 + 5.0), (-PL_X, z1 + 5.0),
               (-PL_X, PL_Z0 + c)], PL_Y0 - 1.0, PL_Y1 + 1.0)
    plan = _rr_prism(-PL_X, PL_X, PL_Y0, PL_Y1, z0, z1, PLAN_R)
    return plan.intersect(prof)


def _tray_cavity():
    """Inside of the tray: the envelope moved in by the wall (PL_WALL) and the floor (PL_FLOOR)."""
    t, f, c = PL_WALL, PL_FLOOR, GRIP_C
    zf = PL_Z0 + f
    xf = PL_X - c - t * math.sqrt(2.0) + f           # where the inside of the chamfer meets the floor
    zw = PL_Z0 + c + t * (math.sqrt(2.0) - 1.0)      # where it meets the inside of the side wall
    xi = PL_X - t
    prof = XZ([(-xf, zf), (xf, zf), (xi, zw), (xi, DECK_Z0 + 2.0), (-xi, DECK_Z0 + 2.0), (-xi, zw)], PL_Y0, PL_Y1)
    plan = _rr_prism(-xi, xi, PL_Y0 + t, PL_Y1 - t, zf, DECK_Z0 + 1.0, PLAN_R - t)
    return plan.intersect(prof)


def marker_holder(y):
    """Holder for one AR marker card (28 x 28 mm, ArUco 4x4 18 mm) on the front face: a lip around the sides and the
    bottom with an open top; the card drops in from above and is held by the lip (no glue). Two small bumps at the top."""
    x0 = PL_X - 0.01
    zc = MARK_Z
    h = MARK_CARD / 2.0
    frame = B(x0, PL_X + 1.8, y - h - 1.0, y + h + 1.0, zc - h - 1.5, zc + h + 0.5)
    slot = B(PL_X - 0.1, PL_X + 0.6, y - h - 0.25, y + h + 0.25, zc - h - 0.25, zc + h + 1.0)
    window = B(PL_X + 0.5, PL_X + 2.0, y - h + 1.0, y + h - 1.0, zc - h + 1.0, zc + h + 1.0)
    zb = zc - h - 1.5                               # 45 deg under the frame, so it prints without a cantilever
    wedge = XZ([(x0 - 0.01, zb - 0.01), (PL_X + 1.81, zb - 0.01), (PL_X + 1.81, zb + 1.82)], y - h - 1.1, y + h + 1.1)
    s = D(frame, slot, window, wedge)
    # two small bumps on the back face of the slot near the top (the card is pressed against the front lip); 45 deg
    # underside so that they print without support
    zb2 = zc + h - 2.0
    bumps = [XZ([(PL_X - 0.11, zb2), (PL_X + 0.3, zb2 + 0.41), (PL_X + 0.3, zb2 + 1.0), (PL_X - 0.11, zb2 + 1.0)], yy - 0.8, yy + 0.8)
             for yy in (y - h + 0.3, y + h - 0.3)]
    return U(s, *bumps)


def plinth_tray():
    """B1: base tray; battery bay under the head (inside 79.5 x 173.6 x 35 mm), front strip for wires (PD trigger),
    motor cavity at the right end. Round plan R18, chamfered grip along the front and back bottom edges, engraved name. 4 screw-on
    rubber feet (nuts dropped into bosses inside), the PD trigger between two low walls under one cable tie that runs through a
    floor channel, a pocket for WAGO E, two holders for the AR marker cards. The battery-door opening is open to the top: a strip
    over the door would be a 76 mm bridge."""
    env = base_envelope(PL_Z0, DECK_Z0)
    s = D(env, _tray_cavity())
    zf = PL_Z0 + PL_FLOOR
    add, cut, post_add = [], [], []
    for sx in (-1, 1):                                                           # bay side walls
        x0 = BAY_X if sx > 0 else -BAY_X - 1.6
        add.append(B(x0, x0 + 1.6, PL_Y0 + PL_WALL, BAY_Y1, zf - 0.1, DECK_Z0))
        for y0, y1 in ((PL_Y0 + PL_WALL, -80.0), (72.0, BAY_Y1)):                # cable notches at both ends
            cut.append(B(x0 - 0.1, x0 + 1.7, y0, y1, zf + 6.0, zf + 21.0))
    add.append(B(-BAY_X - 1.6, BAY_X + 1.6, BAY_Y1, BAY_Y1 + 2.0, zf - 0.1, DECK_Z0))    # bay end wall
    for (x, y) in BOSS_PTS:                                                      # deck screw bosses, nut 6 mm below
        add.append(C(4.5, (x, y, zf - 0.1), (x, y, DECK_Z0)))
        cut.append(C(1.7, (x, y, DECK_Z0 - 12.0), (x, y, DECK_Z0 + 0.1)))
        cut.append(B(x - 3.3 if x < 0 else x - 6.0, x + 6.0 if x < 0 else x + 3.3, y - 2.85, y + 2.85,
                     DECK_Z0 - 9.0, DECK_Z0 - 6.3))
    for (x, y) in PEG_PTS:                                                       # wall-bracket peg holes
        add.append(C(7.0, (x, y, zf - 0.1), (x, y, zf + 7.0)))
        cut.append(C(4.2, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + 6.0)))
        # slot for the 45 deg rib under the peg tip (toward -x), PEG_SLOT_C all round; the pad keeps the floor
        # at least 1.9 mm thick over it outside the boss (the slot is 2.5 mm high where it leaves the boss)
        w, e = PEG_RIB_T / 2 + PEG_SLOT_C, PEG_TIP + PEG_H + PEG_SLOT_C * math.sqrt(2.0)
        cut.append(XZ([(x - 3.0, PL_Z0 - 0.1), (x - e - 0.1, PL_Z0 - 0.1), (x - e + 6.0, PL_Z0 + 6.0), (x - 3.0, PL_Z0 + 6.0)],
                      y - w, y + w))                                             # ends at the top of the hole
        add.append(B(x - 9.0, x - 6.0, y - 2.6, y + 2.6, zf - 0.1, zf + 2.0))
    for (x, y) in FEET:                                                          # rubber feet: seat, hole, nut boss
        add.append(C(4.5, (x, y, zf - 0.1), (x, y, zf + 3.0)))
        cut.append(C(FOOT_HOLE, (x, y, PL_Z0 - 0.1), (x, y, zf + 3.1)))
        if FOOT_SEAT_D > 0:
            cut.append(C(FOOT_SEAT_R, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + FOOT_SEAT_D)))
        cut.append(hexnut(x, y, zf + 0.6, "z", 2.5))
    # PD trigger (11 x 28 mm board): it lies on the floor between two 4 mm walls (0.5 mm each side, it rests on
    # its pin tips, so no rib meets a pin), one cable tie over its middle through slots in the walls and a floor channel
    px0, px1, py0, py1 = PD_ROOM
    for (wx0, wx1) in ((px0 - 2.0, px0), (px1, px1 + 2.0)):
        add.append(B(wx0, wx1, py0 + 2.0, py1 - 2.0, zf - 0.1, zf + 4.0))
    cut.append(B(px0 - 2.5, px1 + 2.5, PD_TIE_Y - TIE_W / 2, PD_TIE_Y + TIE_W / 2, zf - TIE_D, zf + 4.1))
    # WAGO E (221-412) pocket, press fit, entries toward -y
    wx0, wx1, wy0, wy1 = WAGO_E
    add.append(B(wx0 - 1.4, wx1 + 1.4, wy0 - 0.5, wy1 + 1.2, zf - 0.1, zf + 4.5))
    cut.append(B(wx0, wx1, wy0 - 1.0, wy1, zf, zf + 4.6))
    post_add.append(B(wx0 - 0.01, wx1 + 0.01, wy0 - 0.5, wy0, zf - 0.1, zf + 1.0))
    for yy in (wy0 + 5.0, wy1 - 5.0):
        post_add.append(C(0.6, (wx0 - 0.4, yy, zf), (wx0 - 0.4, yy, zf + 4.5)))
        post_add.append(C(0.6, (wx1 + 0.4, yy, zf), (wx1 + 0.4, yy, zf + 4.5)))
    # battery door opening, open up to the deck: the flat underside of the deck B2 is the top of the opening (a strip over the
    # door would be a 76.4 mm bridge that sags)
    cut.append(B(-38.2, 38.2, PL_Y0 - 1, PL_Y0 + PL_WALL + 0.1, zf, DECK_Z0 + 0.1))
    cut.append(B(-25.2, 25.2, TOWER_R_Y1 - 0.1, PL_Y1 + 1, zf, DECK_Z0 + 0.1))   # end wall opening, closed by B3
    cut.append(B(PL_X - PL_WALL - 0.5, PL_X + 0.5, SW_Y - SW_CUT_Y / 2, SW_Y + SW_CUT_Y / 2,
                 SW_Z - SW_CUT_Z / 2, SW_Z + SW_CUT_Z / 2))                       # power switch (rocker up = on)
    b_add, b_cut = bias_seats(zf)
    add += b_add
    cut += b_cut
    # two cable-tie points on the floor, so that no wire of the base can rattle or wander toward the bias
    # cord: the motor cable on its way from the motor to the front strip (tunnel along y), its coiled slack (along x)
    for (x, y), along in ((TIE_P4, "y"), (TIE_COIL, "x")):
        add.append(B(x - 4.5, x + 4.5, y - 4.5, y + 4.5, zf - 0.1, zf + 3.4))
        if along == "y":
            cut.append(B(x - 1.9, x + 1.9, y - 4.6, y + 4.6, zf + 0.6, zf + 2.2))
        else:
            cut.append(B(x - 4.6, x + 4.6, y - 1.9, y + 1.9, zf + 0.6, zf + 2.2))
    s = U(s, *add).intersect(env)                                                # nothing pokes out of the envelope
    s = D(s, *cut)
    s = U(s, *post_add)
    try:                                                                         # name, engraved 0.7 mm in the front face
        zt = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0
        s = D(s, text("DeteCam", 10.0, 1.2, (PL_X - 0.7, 24.75, zt), plane="YZ"))
    except Exception:
        pass
    s = U(s, *[marker_holder(y) for y in MARK_Y])
    return s


def bias_seats(zf):
    """Seats of the bias cord in the tray B1 (lists to add and to cut). Pulley 1 (623VV, axle along y)
    between the bay end wall and a cheek: its M3 x 12 countersunk axle goes in from the bay side (a 1 mm boss on the
    wall) and threads itself into the cheek; 4.6 mm collars touch only the inner ring. Pulley 2 (623VV, upright) on a
    post with a collar; its M3 x 10 pan head + washer goes in from above (before the deck). The anchor block takes the
    far hook of the spring on an M3 x 10 pan head + large washer, in one of three holes (ANCHOR_Y)."""
    add, cut = [], []
    x1, z1 = PUL1[0], PUL1[2]
    yb0, yb1 = PUL_Y - PUL_B / 2.0, PUL_Y + PUL_B / 2.0                          # bearing faces 84.53, 88.53
    yw = BAY_Y1 + 2.0                                                            # +y face of the bay end wall (84.0)
    ch = (x1 - 8.5, x1 + 8.5)                                                    # cheek x -35..-18
    add.append(B(ch[0], ch[1], yb1 + 0.3, PUL1_CHEEK_Y1, zf - 0.1, DECK_Z0 - 2.0))              # +y cheek
    add.append(B(ch[0], ch[1], yw - 0.01, yb1 + 0.31, zf - 0.1, z1 - PUL_D / 2.0 - 1.3))       # block under the bearing
    add.append(C(2.3, (x1, yw - 0.01, z1), (x1, yb0, z1)))                                     # collars on the inner ring
    add.append(C(2.3, (x1, yb1, z1), (x1, yb1 + 0.31, z1)))
    add.append(C(4.5, (x1, BAY_Y1 - PUL1_BOSS, z1), (x1, BAY_Y1 + 0.01, z1)))                  # boss on the bay side
    yh = BAY_Y1 - PUL1_BOSS                                                      # head face of the axle screw (81.0)
    cut.append(K(3.3, 1.7, (x1, yh - 0.01, z1), (x1, yh + 1.6, z1)))                           # countersink
    cut.append(C(1.7, (x1, yh - 0.1, z1), (x1, yb0 + 0.1, z1)))
    cut.append(C(1.3, (x1, yb1 - 0.1, z1), (x1, yh + 13.0, z1)))                               # pilot; the screw ends at yh + 12
    x2, y2 = PUL2
    zc = CORD_Z - PUL_B / 2.0                                                    # underside of pulley 2
    add.append(U(C(PUL2_POST_R, (x2, y2, zf - 0.1), (x2, y2, zc - 0.3)),
                 K(PUL2_POST_R + 3.0, PUL2_POST_R, (x2, y2, zf - 0.1), (x2, y2, zf + 3.0)),
                 C(2.3, (x2, y2, zc - 0.31), (x2, y2, zc))))
    cut.append(C(1.3, (x2, y2, zc - 9.0), (x2, y2, zc + 0.1)))
    ya, yz = ANCHOR_Y[0] + 4.0, ANCHOR_Y[-1] - 4.0
    add.append(B(SPRING_X - 5.0, SPRING_X + 5.0, yz, ya, zf - 0.1, ANCHOR_TOP))
    for y in ANCHOR_Y:
        cut.append(C(1.3, (SPRING_X, y, ANCHOR_TOP - 11.0), (SPRING_X, y, ANCHOR_TOP + 0.1)))
    return add, cut


def bank_leaves():
    """The four leaves in the top of B6: (x centre, root y, post centre y, direction) for each."""
    lw, la, _ = BANK_LEAF
    out = []
    for sx in (-1, 1):
        for (yr, sgn) in ((BANK_Y0 + 3.6, 1.0), (BANK_Y0 + BANK[1] - 1.4, -1.0)):     # roots on the end bars of the top
            out.append((sx * BANK_LEAF_X, yr, yr + sgn * la, sgn))
    return out


def bank_sleeve(press=True):
    """B6: frame round the 70 x 109 x 28 mm power bank at the door end of the bay. It reaches from the bay floor (0.2 mm over it) to
    the deck underside and is printed upside down (its top on the bed). The bank (about 350 g, the heaviest loose part) is held by
    springs, so that it cannot jump: four leaves in the top press a post each onto the bank top (BANK_LEAF[2] = 0.8 mm), so the bank
    is pressed onto the bay floor and the frame is pressed up against the deck by the same force (it hangs 0.2 mm over the floor).
    The leaves bend up into shallow pockets of the deck B2 (DECK_POCKET). The side walls keep 0.8 mm to the bank (it is held there
    by the friction of the press). The posts have 45 deg ends along y, so the bank still slides in and out by the door.
    The walls stand across the print layers, where matte PLA is weakest, and a first frame with 1.6 mm walls broke there in the
    hand. So the walls fill the gap to the bay wall (BANK_WALL), have a 45 deg foot (BANK_FOOT), are low at the door end, where no
    end wall holds them (BANK_SLOPE), and the bars between them are as deep as the room over the bank allows (BANK_RIB).
    press=False: the posts just touch the bank top (clearance checks)."""
    zf = PL_Z0 + PL_FLOOR
    zt = DECK_Z0                                         # top of the frame = deck underside
    w, l, h = BANK
    g = 0.8
    xb, xw = w / 2.0 + g, BAY_X - 0.3                    # bank side + gap, bay wall - gap
    xo = xb + BANK_WALL                                  # outer face of the walls (pads reach out to xw)
    y0, yb = BANK_Y0 - g, BANK_Y0 + l + g                # bank port end, far end
    y1 = yb + BANK_WALL                                  # back of the end wall
    yend = BAY_Y1 - 0.3
    lw, la, dtop = BANK_LEAF
    zp = zt - 2.0                                        # underside of the 2 mm top
    zb = zf + 0.2                                        # foot of the walls
    xr = 27.6                                            # inner edge of the long bands of the top (over the bank's edge)
    y_door, y_far = BANK_Y0 + 3.6, BANK_Y0 + l - 1.4     # leaf roots
    m0, m1 = BANK_MIDDLE
    low, run = BANK_SLOPE
    e = 0.01
    parts_ = [B(-xw, xw, y0, y_door, zp, zt),                                    # door-end bar (leaf roots)
              B(-xw, xw, y_far, y1, zp, zt),                                     # far-end bar (leaf roots)
              B(-xw, xw, m0, m1, zp, zt),                                        # middle plate
              B(-xw, xw, yb, y1, zb, zt),                                        # end wall (stops the bank)
              B(-24.0, 24.0, yend - BANK_WALL, yend, zp - 1.5, zt)]              # end bar on the bay end wall
    for (ya, yz) in ((y0, y_door), (m0, m0 + BANK_WALL), (m1 - BANK_WALL, m1)):  # ribs; 45 deg on the door side for the bank
        zr = zp - BANK_RIB
        parts_.append(YZ([(ya, zp + e), (yz, zp + e), (yz, zr), (ya + 1.5, zr), (ya, zr + 1.5)], -xb - e, xb + e))
    for sx in (-1, 1):
        def x(a, b):
            return sorted((sx * a, sx * b))
        parts_.append(B(*x(xr, xw), y0, y1, zp, zt))                             # long bands
        parts_.append(YZ([(y0, zt), (y1, zt), (y1, zb), (y0 + run, zb), (y0, zp - low)], *x(xb, xo)))    # side walls
        parts_.append(XZ([(sx * (xb + e), zp + e), (sx * (xb - BANK_FOOT), zp + e), (sx * (xb + e), zp - BANK_FOOT)],
                         y0, yb + e))                                            # 45 deg foot of the wall
        for (yy, z) in ((y0, zp - low), (y0 + run, zb), (y1 - 6.0, zb)):         # pads out to the bay wall
            parts_.append(B(*x(xo - e, xw), yy, yy + 6.0, z, zt))
        parts_.append(B(*x(16.0, 24.0), y1 - 0.1, yend, zp, zt))                 # top legs to the bay end wall
        parts_.append(YZ([(y1 - 0.05, zp + e), (yend, zp + e), (yend, zp - 1.5), (y1 - 0.05, zp - 24.0)],
                         sx * BANK_LEAF_X - BANK_WALL / 2.0, sx * BANK_LEAF_X + BANK_WALL / 2.0))        # web under each leg
    s = U(*parts_)
    # the four leaves: 2 mm strips in the top, root on an end bar, post near the free end
    for (xc, yr, yp, sgn) in bank_leaves():
        ye = yp + sgn * 3.0                                                      # free end (the post ends there)
        ya_, yz_ = min(yr, ye), max(yr, ye)
        s = U(s, B(xc - lw / 2.0, xc + lw / 2.0, ya_, yz_, zp, zt))
        q = zf + h - (dtop if press else 0.0)                                    # bottom of the post
        post = YZ([(yp - 3.0, zp + e), (yp + 3.0, zp + e), (yp + 3.0, q + 2.0), (yp + 1.0, q),
                   (yp - 1.0, q), (yp - 3.0, q + 2.0)], xc - 3.0, xc + 3.0)      # 45 deg ends along y
        s = U(s, post)
        # slots round the leaf (0.8 mm), so that it hangs from its root only
        for (x0_, x1_) in ((xc - lw / 2.0 - 0.8, xc - lw / 2.0), (xc + lw / 2.0, xc + lw / 2.0 + 0.8)):
            s = D(s, B(x0_, x1_, min(yr + sgn * e, ye + sgn * 0.8), max(yr + sgn * e, ye + sgn * 0.8), zp - 1.0, zt + 1.0))
        s = D(s, B(xc - lw / 2.0 - 0.8, xc + lw / 2.0 + 0.8, min(ye, ye + sgn * 0.8), max(ye, ye + sgn * 0.8),
                   zp - 1.0, zt + 1.0))
    return s


def deck_pockets():
    """Pockets in the deck underside over the outer half of each leaf of B6 (DECK_POCKET deep), so that the
    leaf can bend up by its press and the tolerances (it lies flush with the deck underside)."""
    lw, la, _ = BANK_LEAF
    out = []
    for (xc, yr, yp, sgn) in bank_leaves():
        ya_, yz_ = sorted((yr + sgn * la * 0.45, yp + sgn * 4.5))
        out.append(B(xc - lw / 2.0 - 1.5, xc + lw / 2.0 + 1.5, ya_, yz_, DECK_Z0 - 0.1, DECK_Z0 + DECK_POCKET))
    return out


def _flare(x_face, sgn, y0, y1, z_base=None, r=FLARE_R):
    """Concave fillet (radius r) between a vertical tower face at x = x_face (tower on the -sgn side) and the deck."""
    z_base = DECK_Z1 if z_base is None else z_base
    xa = x_face if sgn > 0 else x_face - r
    blk = B(xa, xa + r, y0, y1, z_base - 0.1, z_base + r)
    xc = x_face + sgn * r
    return D(blk, C(r, (xc, y0 - 1, z_base + r + 0.8), (xc, y1 + 1, z_base + r + 0.8)))   # 0.8 mm foot, no knife edge


def _left_fairing_pts():
    """Front fairing of the left tower (x-z outline): smooth quarter curve from the tower front (22, -140) down to the
    deck front (60, -160) (it covers the wire channel that runs at z -162..-156 out to x 55)."""
    pts = [(22.0, DECK_Z1 - 0.1)]
    pts.append((60.0, DECK_Z1 - 0.1))
    for i in range(12, -1, -1):
        a = (math.pi / 2.0) * i / 12.0
        pts.append((22.0 + 38.0 * math.sin(a), -140.0 - 20.0 * (1.0 - math.cos(a))))
    return pts


def _bell_pts(z_foot, wall=25.0):
    """Foot of the right tower and of its cover (x-z outline, both sides): a skirt at |x| = BELL_X from z_foot up to
    BELL_Z[0], then an S-curve (vertical at both ends) in to the tower wall (|x| = wall) at BELL_Z[1]."""
    side = [(BELL_X, z_foot)]
    for i in range(0, 25):
        t = i / 24.0
        side.append((wall + (BELL_X - wall) * (1.0 + math.cos(math.pi * t)) / 2.0, BELL_Z[0] + (BELL_Z[1] - BELL_Z[0]) * t))
    return side + [(-x, z) for (x, z) in reversed(side)]


def _tower_outline(y, out, z_foot):
    """Outline of the right tower at y: the bell, the sides and the round top (R9), all `out` mm wider than the plain tower."""
    w, zt, rr = 25.0 + out, TOWER_R_TOP + out, 9.0 + out
    bell = _bell_pts(z_foot, w)
    half = len(bell) // 2
    k = rr * (1.0 - math.sqrt(0.5))                      # middle of a round corner, in from its two sides
    return (cq.Workplane("XZ", origin=(0, y, 0)).polyline(bell[:half]).lineTo(w, zt - rr)
            .threePointArc((w - k, zt - k), (w - rr, zt)).lineTo(-w + rr, zt)
            .threePointArc((-w + k, zt - k), (-w, zt - rr)).lineTo(*bell[half]).polyline(bell[half:], includeCurrent=False)
            .close().val())


def _tower_slice(y0, out0, y1, out1, z_foot):
    """The right tower from y0 (standing out0 mm over its plain sides) to y1 (out1 mm)."""
    return cq.Solid.makeLoft([_tower_outline(y0, out0, z_foot), _tower_outline(y1, out1, z_foot)], True)


def deck_towers():
    """B2: deck (lid of the tray) with the right drive tower and the left trunnion tower.
    Round plan R18 with a 2 mm top edge. The left tower has a smooth fairing in front and a concave flare behind; the foot of the
    right tower is a bell that holds the pockets of the motor plug."""
    deck = B(-PL_X, PL_X, PL_Y0, PL_Y1, DECK_Z0, DECK_Z1, rz=PLAN_R, rtop=2.0)
    # right tower: gearbox pocket open to +y (closed by B3), motor cavity below, wall with the shaft hole
    # A rim round its open end puts plastic beside the cover screws; it comes out of the tower at 45 deg
    zf, yr = DECK_Z1 - 0.1, TOWER_R_RIM_Y - TOWER_R_RIM
    tr = U(_tower_slice(TOWER_R_Y0, 0.0, yr, 0.0, zf),
           _tower_slice(yr, 0.0, TOWER_R_RIM_Y, TOWER_R_RIM, zf),
           _tower_slice(TOWER_R_RIM_Y, TOWER_R_RIM, TOWER_R_Y1, TOWER_R_RIM, zf),
           B(-25.0, 25.0, 82.0, TOWER_R_Y0 + 1.0, zf, GB_BOT - 0.3),                   # lower part to the head side
           XZ(_bell_pts(zf), 82.0, TOWER_R_Y0 + 1.0))
    # left tower: block up to the pivot (the cap B5 closes the bearing), smooth front fairing with the wire tunnel,
    # back flare
    arm = B(-22.0, 22.0, TOWER_L_Y0, TOWER_L_Y1, DECK_Z1 - 0.1, ZP)
    try:                                                # soft outer edges of the arm (the face you see from the side)
        arm = cq.Workplane(obj=arm).edges("|Z and <Y").fillet(2.5).val()
    except Exception:
        pass
    tl = U(arm,
           XZ(_left_fairing_pts(), TOWER_L_Y0, TOWER_L_Y1),
           _flare(-22.0, -1, TOWER_L_Y0, TOWER_L_Y1))
    s = U(deck, tr, tl)
    cut = []
    # gearbox pocket (58 x 40 profile + 0.3), relief for the bosses on its mounting face, shaft hole
    cut.append(B(-GB_POCKET_X, GB_POCKET_X, GB_PLANE, TOWER_R_Y1 + 1, GB_BOT - 0.3, GB_TOP + GB_ROOF_GAP))   # roof is a 40 mm bridge: room for sag
    # round recess for the round boss (0.2 mm deeper; its top is a 45 deg roof cut flat 1 mm over the circle, a 7 mm
    # bridge), 0.6 mm less wall behind the two middle flat bosses (so that the four corner ones carry), 1 mm for the
    # heads of the four screws of the gearbox lid
    ys = GB_PLANE - GB_HUB - 0.2
    th = GB_HUB_SEAT / math.sqrt(2.0)
    cut.append(C(GB_HUB_SEAT, (0, ys, ZP), (0, GB_PLANE + 0.1, ZP)))
    cut.append(XZ([(-th, ZP + th), (th, ZP + th), (2.0 * th - GB_HUB_SEAT - 1.0, ZP + GB_HUB_SEAT + 1.0),
                   (GB_HUB_SEAT + 1.0 - 2.0 * th, ZP + GB_HUB_SEAT + 1.0)], ys, GB_PLANE + 0.1))
    cut.append(B(-10.5, 10.5, GB_PLANE - 0.6, GB_PLANE + 0.1, ZP - 20.5, ZP - 5.0))
    for (x, z) in ((-17.2, 17.3), (17.2, 17.3), (-17.2, -34.9), (17.2, -34.9)):
        cut.append(C(3.6, (x, GB_PLANE - 1.0, ZP + z), (x, GB_PLANE + 0.1, ZP + z)))
    # the output shaft rests in the wall (right bearing of the nod axis)
    tp = SHAFT_BRG_R / math.sqrt(2.0)
    cut.append(C(SHAFT_BRG_R, (0, TOWER_R_Y0 - 1, ZP), (0, GB_PLANE + 0.1, ZP)))
    cut.append(XZ([(-tp, ZP + tp), (0.0, ZP + 2.0 * tp), (tp, ZP + tp), (0.0, ZP)], TOWER_R_Y0 - 1, GB_PLANE + 0.1))
    cut.append(K(SHAFT_BRG_R, SHAFT_BRG_R + SHAFT_BRG_CH + 0.01, (0, ys - SHAFT_BRG_CH, ZP), (0, ys + 0.01, ZP)))
    # motor cavity (through the deck into the tray): full width up to MOTOR_CAV_Z[0], then 45 deg in to
    # the pocket width beside the gearbox; full width up to MOTOR_CAV_Z[1] under the wall in front of the gearbox
    mz0, mz1 = MOTOR_CAV_Z
    cut.append(B(MOTOR_CAV[0], MOTOR_CAV[1], MOTOR_CAV[2], TOWER_R_Y1 + 1, DECK_Z0 - 1, mz0))
    cut.append(B(MOTOR_CAV[0], MOTOR_CAV[1], MOTOR_CAV[2], GB_PLANE, mz0 - 0.01, mz1))
    cut.append(XZ([(MOTOR_CAV[0], mz0 - 0.01), (MOTOR_CAV[1], mz0 - 0.01), (MOTOR_CAV[1], mz0), (GB_POCKET_X, mz1),
                   (-GB_POCKET_X, mz1), (MOTOR_CAV[0], mz0)], GB_PLANE - 0.01, TOWER_R_Y1 + 1))
    # the wall over the cavity starts as a 46 mm bridge. Its gearbox side stands 1 mm back there and comes out at
    # 45 deg up to the lower flat bosses, so that the recesses of the two lower screw heads do not cut the first bridge lines
    cut.append(YZ([(GB_PLANE - 1.0, mz1 - 0.1), (GB_PLANE + 0.1, mz1 - 0.1), (GB_PLANE + 0.1, mz1 + 2.3), (GB_PLANE - 1.0, mz1 + 1.2)],
                  -GB_POCKET_X, GB_POCKET_X))
    # pockets for the motor plug beside the cavity, through the deck (the cable drops into the tray)
    for sx in (-1, 1):
        cut.append(XZ([(sx * 22.9, DECK_Z0 - 1), (sx * PLUG_X, DECK_Z0 - 1), (sx * PLUG_X, PLUG_Z), (sx * 22.9, PLUG_Z + PLUG_X - 22.9)],
                      PLUG_Y0, TOWER_R_Y1 + 1))
    for (x, z) in COVER_PTS:                            # cover screws: M3 x 12 into steel nuts that go in from the gearbox pocket
        cut.append(C(1.7, (x, TOWER_R_Y1 - 11.0, z), (x, TOWER_R_Y1 + 0.1, z)))
        near, far = math.copysign(GB_POCKET_X - 0.5, x), x + math.copysign(3.25, x)       # a nut is 3.18 mm from centre to corner
        cut.append(B(min(near, far), max(near, far), *COVER_NUT, z - 2.85, z + 2.85))
    # the bias cord drops through the cavity 1.24 mm from its -x wall; 1 mm more room there
    cut.append(B(-24.0, MOTOR_CAV[0] + 0.01, MOTOR_CAV[2], TOWER_R_Y0 + 0.1, DECK_Z0 - 1, GB_BOT - 0.2))
    # left tower: lower half of the bearing, cap screws (nuts slid in from the front), wire channel into the front strip.
    # The lower half is a V of two flats at +-V_HALF from the bottom, tangent to r 9.0 (the trunnion r 9 rests
    # on two lines; the ball plunger in the cap B5 presses it down), so the 0.2 mm of the 9.2 mm bore cannot rattle
    tv = 9.0 / math.cos(math.radians(V_HALF))
    vreg = XZ([(0.0, ZP - tv), (30.0, ZP - tv + 30.0 * math.tan(math.radians(V_HALF))), (30.0, ZP + 30.0), (-30.0, ZP + 30.0),
               (-30.0, ZP - tv + 30.0 * math.tan(math.radians(V_HALF)))], TOWER_L_Y0 - 1, TOWER_L_Y1 + 1)
    cut.append(C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP)).intersect(vreg))
    for x in (-16.0, 16.0):                             # nut slots 3.2 mm past the axis (a nut is 3.18 mm from centre to corner)
        cut.append(C(1.7, (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP - 16.0), (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP + 0.1)))
        cut.append(B(x - 2.85, x + 2.85, (TOWER_L_Y0 + TOWER_L_Y1) / 2 - 3.2, TOWER_L_Y1 + 0.1, ZP - 9.5, ZP - 6.8))
    # the wire groove is open on the outer face (y = -91): wires and the motor plug are laid in, not threaded; the
    # press-fit cover B8 closes it afterwards
    ya, yb = TOWER_L_Y0 - 0.1, GROOVE_Y1
    rz0, rz1 = WIRE_RUN_Z
    cut.append(B(-TOWER_GROOVE_X, TOWER_GROOVE_X, ya, yb, rz0, ZP - 5.0))
    # horizontal run: its roof rises 45 deg toward the open face so that it prints without a long bridge
    cut.append(YZ([(ya, rz0), (yb, rz0), (yb, rz1), (ya, rz1 + (yb - ya))], -TOWER_GROOVE_X, WIRE_RUN_X1))
    cut.append(B(WIRE_DROP_X[0], WIRE_DROP_X[1], ya, yb, DECK_Z0 - 1, rz1))
    cut.append(B(-PLUG_X, PLUG_X, TOWER_R_Y1 - 0.01, PL_Y1 + 1, DECK_Z0 - 1, DECK_Z1 + 1))   # room for the cover B3, and the way in
                                                                                            # for the motor plug
    # the upper set screw of the hub H4 is turned from above, between the box and this tower. The ring plates of the head stand over
    # it, so the driver leans out over the top edge of the wall by 8 deg and more
    ys, zs = (BY + 4.0 + HUB_FACE) / 2.0, ZP + 17.0
    lean = math.tan(math.radians(14.0))
    cut.append(C(3.8, (0, ys, zs), (0, ys + 20.0 * lean, zs + 20.0)))
    # deck screws (countersunk)
    for (x, y) in BOSS_PTS:
        cut.append(C(1.7, (x, y, DECK_Z0 - 1), (x, y, DECK_Z1 + 1)))
        cut.append(K(1.7, 3.3, (x, y, DECK_Z1 - 1.6), (x, y, DECK_Z1 + 0.01)))
    cut += deck_pockets()                                       # room for the leaves of B6 to bend up
    s = D(s, *cut)
    # crush ribs on the side walls of the gearbox pocket. A 0.6 mm flat top (on the 0.2 mm layers a pointed rib
    # would touch the body with one layer only) and 45 deg flanks (they print on the vertical wall without support); the
    # body is pushed in from the open side past a 4 mm lead-in and then stands without a gap
    ribs = []
    ya, yb, yc = GB_RIB_Y
    for sx in (-1, 1):
        w = sx * GB_POCKET_X
        for z in GB_RIB_Z:
            h = GB_RIB_FLAT / 2.0
            r = XZ([(w + sx * 0.2, z - h - GB_RIB_H - 0.2), (w - sx * GB_RIB_H, z - h), (w - sx * GB_RIB_H, z + h),
                    (w + sx * 0.2, z + h + GB_RIB_H + 0.2)], ya, yc)
            lead = XY([(w - sx * (GB_RIB_H + 0.1), yb), (w - sx * GB_RIB_H, yb), (w, yc), (w, yc + 0.1),
                       (w - sx * (GB_RIB_H + 0.1), yc + 0.1)], z - 1.0, z + 1.0)
            ribs.append(D(r, lead))
    return U(s, *ribs)


def groove_cover(press=True):
    """B8: cover of the wire groove on the outer face of the left tower (vertical run, horizontal run, drop to the
    deck). A 1.6 mm plate on the face and 1.5 mm plugs that press into the groove mouth (ribs 0.15 mm), no tape.
    Its top end is a tongue that stands in the opening of the clip H6 and ends 0.6 mm under the trunnion shaft; the plug of the
    run ends 0.1 mm under the 45 deg roof. press=False: without the ribs, for clearance sweeps."""
    y0 = TOWER_L_Y0
    gx = TOWER_GROOVE_X
    rz0, rz1 = WIRE_RUN_Z
    dx0, dx1 = WIRE_DROP_X
    zr = rz1 + (GROOVE_Y1 - y0)                          # roof of the run at the open face (-149.0)
    zp = zr - B8_PLUG - 0.1                              # top of the run plug: 0.1 mm under the 45 deg roof at its inner
                                                         # edge
    lap = 1.5                                            # the plate lies this far on the tower face round the mouth
    plate = U(B(-gx - lap, gx + lap, y0 - 1.6, y0, rz0 - lap, B8_TOP_PLATE),
              B(-B8_TONGUE_X, B8_TONGUE_X, y0 - 1.6, y0, B8_TOP_PLATE - 0.01, B8_TOP_TONGUE),
              B(-gx - lap, dx1 + 2.0, y0 - 1.6, y0, rz0 - lap, zr + 1.6),
              B(dx0 - lap, dx1 + lap, y0 - 1.6, y0, DECK_Z1 + 0.3, zr + 1.5))
    plugs = U(B(-gx + 0.1, gx - 0.1, y0 - 0.01, y0 + B8_PLUG, rz0 + 0.1, B8_TOP_PLUG),
              B(-gx + 0.1, dx1 - 0.1, y0 - 0.01, y0 + B8_PLUG, rz0 + 0.1, zp),
              B(dx0 + 0.1, dx1 - 0.1, y0 - 0.01, y0 + B8_PLUG, DECK_Z1 + 0.5, zp))
    ribs = []
    for z in (-150.0, -135.0):
        for sx in (-1, 1):
            ribs.append(C(0.5, (sx * (gx - 0.25), y0 + 0.2, z - 4), (sx * (gx - 0.25), y0 + 0.2, z + 4)))
    for xx in (15.0, 35.0):
        ribs.append(C(0.5, (xx - 4, y0 + 0.2, rz0 + 0.25), (xx + 4, y0 + 0.2, rz0 + 0.25)))
    return U(plate, plugs, *ribs) if press else U(plate, plugs)


def tower_cap():
    """B5: upper half of the left tower (pillow-block cap); 2 x M3 x 20 down into nuts in the lower half. The ring plates of the
    head stand over these two screws, so the driver leans out by 8 deg and more: their wells are open on the outside. 0.8 mm of
    plastic stay on the side of the head; the cap prints lying on that face.
    An M5 ball plunger at x 0 presses the trunnion into the V of the lower half (B2), so the left bearing has no play; it can be
    set from above at any time (hex key). It turns in a steel M5 nut that is pushed into a slot through the cap (two flats on the
    sides of the slot; its corners stand 0.6 mm out of both faces). Under the nut the body runs in a tight 5.0 mm hole."""
    s = D(U(B(-22.0, 22.0, TOWER_L_Y0, TOWER_L_Y1, ZP, ZP + 8.0), C(22.0, (0, TOWER_L_Y0, ZP), (0, TOWER_L_Y1, ZP))),
          B(-30, 30, TOWER_L_Y0 - 1, TOWER_L_Y1 + 1, ZP - 30, ZP))
    yc = (TOWER_L_Y0 + TOWER_L_Y1) / 2
    cut = [C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP)),
           C(PLUNGER_HOLE, (0, yc, ZP + 8.0), (0, yc, ZP + CAP_NUT[0] + 0.1)),
           C(PLUNGER_FREE, (0, yc, ZP + CAP_NUT[1] - 0.1), (0, yc, ZP + 22.1)),
           B(-CAP_NUT[2], CAP_NUT[2], TOWER_L_Y0 - 1, TOWER_L_Y1 + 1, ZP + CAP_NUT[0], ZP + CAP_NUT[1])]
    for x in (-16.0, 16.0):
        yc = (TOWER_L_Y0 + TOWER_L_Y1) / 2
        cut.append(C(1.7, (x, yc, ZP - 0.1), (x, yc, ZP + 22.0)))
        cut.append(B(x - 3.6, x + 3.6, TOWER_L_Y0 - 1, yc + 3.2, ZP + 6.0, ZP + 22.1))            # pan heads are 5.5 ... 6 mm wide
    return D(s, *cut)


def tower_cover():
    """B3: cover on the open side of the right tower and the motor opening of the tray.
    Same outline as the open end of the tower: with the rim, so that 3.5 mm of plastic stand beside every screw hole. The foot
    follows the bell of the tower; two tongues fill the gaps of the deck beside the tray opening, where the motor plug slides in
    (they stand 0.15 mm over the end wall of the tray)."""
    y0, y1 = TOWER_R_Y1, COVER_Y1
    zb = PL_Z0 + PL_FLOOR + 0.2
    s = U(_tower_slice(y0, TOWER_R_RIM, y1, TOWER_R_RIM, DECK_Z1 + 0.15),        # stands on the deck
          B(-25.0, 25.0, y0, y1, zb, BELL_Z[0]),                                 # closes the end wall of the tray
          B(-PLUG_X + 0.2, PLUG_X - 0.2, y0, y1, DECK_Z0 + 0.15, DECK_Z1 + 0.2))
    cut = []
    for (x, z) in COVER_PTS:
        cut.append(C(1.7, (x, TOWER_R_Y1 - 0.1, z), (x, COVER_Y1 + 0.1, z)))
    # vents as two rings of arcs round the nod axis (the motif of the box front and the cover roof)
    for (r0, r1) in ((13.8, 16.2), (6.8, 9.2)):
        for k in range(4):
            a0, a1 = math.radians(90.0 * k + 12.0), math.radians(90.0 * k + 78.0)
            n = 12
            arc = [(r1 * math.cos(a0 + (a1 - a0) * i / n), ZP + r1 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)] + \
                  [(r0 * math.cos(a1 - (a1 - a0) * i / n), ZP + r0 * math.sin(a1 - (a1 - a0) * i / n)) for i in range(n + 1)]
            cut.append(XZ(arc, TOWER_R_Y1 - 0.1, COVER_Y1 + 0.1))
    return D(s, *cut)


def battery_door():
    """B4: door at the left end of the tray (friction fit + two bumps, finger notch, rounded corners). Two pegs on its inside stop the
    power bank (upper corners, clear of the ports and the plug). The opening of the tray is open up to the deck, so the two bumps on
    the bar press 0.4 mm against the flat underside of the deck B2. The plate ends level with the bar, so that the bar does not hang
    over its edge in the print."""
    zb = DECK_Z0 - DOOR_GAP                                                      # top of the bar and of the plate
    plate = B(-40.5, 40.5, PL_Y0 - 1.6, PL_Y0, PL_Z0 + 0.5, zb)
    try:
        plate = cq.Workplane(obj=plate).edges("|Y").fillet(3.0).val()
    except Exception:
        pass
    s = U(plate, B(-37.9, 37.9, PL_Y0, PL_Y0 + PL_WALL, PL_Z0 + PL_FLOOR + 0.2, zb))
    add = [C(0.8, (x, PL_Y0 + PL_WALL - 1.2, zb), (x, PL_Y0 + PL_WALL - 1.2, zb + DOOR_GAP + DOOR_BUMP)) for x in (-25, 25)]
    zf = PL_Z0 + PL_FLOOR
    for x in (-30.0, 30.0):                                                      # pegs to the bank's port end
        add.append(B(x - 2.0, x + 2.0, PL_Y0 + PL_WALL - 0.01, BANK_Y0 - 0.4, zf + 22.0, zf + 26.0))
    s = U(s, *add)
    return D(s, B(-12.0, 12.0, PL_Y0 - 2.0, PL_Y0 - 0.8, DECK_Z0 - 9.0, zb + 0.1))       # finger notch, open to the top
