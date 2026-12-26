"""Electronics box of the head: tray H1, lid H2, SP16T shelf H3, clamp of the motor driver H20."""
import math

from dimensions import (
    ADXL_HOLES, ADXL_SO, AX_POCKET, BOARD_PAD, BUCK, BUCK_C, BUCK_PAD, BUCK_ROOM, BUNDLE, BUTTRESS_PTS, BX, BY, CARRIER_HOLES,
    CARRIER_NUT, CARRIER_POST, CLIP_GAP, FLOOR, HUB_SCREW_DEG, LID_BOSS_CUT, LID_BOSS_H, LID_BOSS_R, LID_PIN_GAP, LID_PIN_R,
    LID_SX, LID_SY, LID_T, M2_POST, M2_STOP, MWAGO, MWAGO_H, MWAGO_X, MWAGO_Y0, PICO_SO, POST_PTS, RAILS, RAIL_TEN,
    SHELF_BLK, SHELF_BUMP, SHELF_LEDGE, SHELF_PINS, SHELF_SPRINGS, SHELF_STOP, SH_NUTS, SH_X, SH_Z0, SH_Z1, SOF_PIN,
    SOF_TRI, SPLIT_FILLET, SPLIT_G, SPLIT_GAP, SPLIT_PIL, SPLIT_SIDE, SPLIT_STOP, SPLIT_T, SPLIT_XS, SPLIT_Y, SPLIT_Z,
    SP_X, SP_Y, SP_Z0, TMC_LUG, TMC_RIBS, TMC_RIB_HALF, TMC_SEAT, TMC_SINGLE, TMC_SPACER_TOP, TRUN_NUT,
    TRUN_SCREW_DEG, VENT_FLOOR, VENT_FLOOR_MID, VENT_HI, VENT_HIGH_Y, VENT_LEFT_X, VENT_LO, VENT_LOW_Y, VENT_PIG,
    VENT_PITCH, VENT_RIB, VENT_RIB_HI, VENT_SIDE_X, VENT_W, WAGO_A_CUT, WAGO_D, WAGO_POS, WAGO_W, WALL_T, WIN_CUT,
    WIN_HOOK, WIN_RIBS, WIN_THICK, WIN_THIN, WIN_VENT, WIN_Y, WIN_Z, ZP, Z_BOT, Z_RIM, Z_TOP)
from solids import B, C, D, K, U, XY, XZ, YZ, col_ribs, csink, hexnut, lead_hole
from rf_cabling import PIG_A, PIG_B, PIG_RIB, PIG_SLOT, PIG_THREAD, PIG_TROUGH, PIG_WALL, PIG_WALL_A, PIG_WALL_B, SMA_ADP_BACK
from antenna_ring import post_key_slot, post_screws
from head_cover import soffit_pins


def vent_slots():
    """The air vents of the box (H1) as solids to cut: floor slots under the CM4, then the upright slots of the walls."""
    (x0, x1), ys, w = VENT_FLOOR
    out = [B(x0, x1, y - w / 2.0, y + w / 2.0, Z_BOT - 1, FLOOR + 0.1) for y in ys]
    (y0, y1), xs, w = VENT_FLOOR_MID
    out += [B(x - w / 2.0, x + w / 2.0, y0, y1, Z_BOT - 1, FLOOR + 0.1) for x in xs]
    r = VENT_W / 2.0

    def upright(p, q, along_x, rows):
        """Slots with round ends through one wall: p .. q across the wall, at the places along it given with each row."""
        for places, (z0, z1) in rows:
            for c in places:
                if along_x:
                    out.append(U(B(c - r, c + r, p, q, z0 + r, z1 - r), *[C(r, (c, p, z), (c, q, z)) for z in (z0 + r, z1 - r)]))
                else:
                    out.append(U(B(p, q, c - r, c + r, z0 + r, z1 - r), *[C(r, (p, c, z), (q, c, z)) for z in (z0 + r, z1 - r)]))
    upright(-BX - 1.0, -BX + WALL_T + 0.1, False, ((VENT_LOW_Y, VENT_LO), (VENT_HIGH_Y, VENT_HI)))
    upright(-BY - 1.0, -BY + WALL_T + 0.1, True, ((VENT_LEFT_X, VENT_LO), (VENT_SIDE_X, VENT_HI)))
    upright(BY - WALL_T - 0.1, BY + 1.0, True, ((VENT_SIDE_X, VENT_HI),))
    return out


def window_outline(gap=0.0):
    """Outline (y, z) of the window in the front wall, its upper corners cut at 45 deg; gap > 0: smaller all round."""
    (y0, y1), (z0, z1), c = WIN_Y, WIN_Z, WIN_CUT
    k = c + gap * (math.sqrt(2.0) - 1.0)
    return [(y0 + gap, z0 + gap), (y1 - gap, z0 + gap), (y1 - gap, z1 - k), (y1 - k, z1 - gap), (y0 + k, z1 - gap),
            (y0 + gap, z1 - k)]


def wall_ribs():
    """Upright ribs inside the front wall beside the window, and on the webs between the slots of the back wall."""
    out = []
    xi = BX - WALL_T
    yh, (za, zb) = WIN_HOOK
    y0 = WIN_Y[1] - 1.0
    hook = YZ([(y0, za), (yh, za), (yh, zb), (y0, zb + yh - y0)], xi - 5.0, xi + 0.1)
    for y0, y1, d, z0 in WIN_RIBS:
        out.append(D(XZ([(xi + 0.01, z0 - d), (xi - d, z0), (xi - d, Z_RIM), (xi + 0.01, Z_RIM)], y0, y1), hook))
    (d, (y0, y1)), (dm, (ya, yb), zm) = WIN_THICK, WIN_THIN
    for t, a, b, z1 in ((d, y0, ya, Z_RIM), (d, ya, yb, zm), (dm, ya, yb, Z_RIM), (d, yb, y1, Z_RIM)):
        out.append(D(B(xi - t, xi + 0.01, a - 0.01, b, FLOOR - 0.1, z1), hook))
    d, w, (za, zb), (y0, y1), zr = VENT_RIB
    ybuck, over = BUCK_ROOM[2], FLOOR + BUCK_PAD + BUCK[2] + 1.0        # room of the buck: from this y on, up to this z
    for low, ya, yb in ((za - d, y0, ybuck), (over, ybuck, y1)):
        out.append(XZ([(-xi - 0.01, low), (-xi + d, low + d), (-xi + d, zb - d), (-xi - 0.01, zb)], ya, yb))
    out.append(XZ([(-xi - 0.01, zr - d), (-xi + d, zr), (-xi + d, Z_RIM), (-xi - 0.01, Z_RIM)], -y1, y1))
    for p, q in VENT_RIB_HI:
        for ya, yb in ((p, q), (-q, -p)):
            low = zb - d if y0 < ya else zb                             # beside the band: from the wall under 45 deg
            out.append(XZ([(-xi - 0.01, low - d), (-xi + d, low), (-xi + d, zr + 0.1), (-xi - 0.01, zr + 0.1)], ya, yb))
    for a, b in zip(VENT_LOW_Y, VENT_LOW_Y[1:]):
        y = (a + b) / 2.0
        if b - a < VENT_PITCH + 0.1 and VENT_PIG[1] < y < ybuck - w / 2.0:
            out.append(B(-xi - 0.01, -xi + d, y - w / 2.0, y + w / 2.0, FLOOR - 0.1, za + 0.1))
    return out


def box_tray():
    """H1: the electronics box without its lid. Same outside as the simulated box.
    Every loose part has a printed seat (no tape): pockets with crush ribs for the WAGO 221-415, two pads with nuts for the buck,
    standoffs for the ADXL345 (nuts from under the floor), a cradle for the TMC2209 and a lug for its hold-down finger, four rest
    blocks onto which the SP16T shelf is lowered, two slotted walls for the pigtail ends on the floor (attenuator 2 on pigtail
    B), pockets for the four WAGO 221-412 of the motor cable."""
    outer = B(-BX, BX, -BY, BY, Z_BOT, Z_RIM, rz=6.0, rbot=4.5)   # bottom edges R4.5
    inner = B(-BX + WALL_T, BX - WALL_T, -BY + WALL_T, BY - WALL_T, FLOOR, Z_RIM + 1.0, rz=3.5)
    s = D(outer, inner)
    add, cut, post_add, post_cut = [], [], [], []
    # lid screw bosses in the four corners (M3 nylon screw from the lid, nut slid in from the side)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy, zb = sx * LID_SX, sy * LID_SY, Z_RIM - LID_BOSS_H
            keep = B(LID_BOSS_CUT if sx > 0 else -BX + 0.5, BX - 0.5 if sx > 0 else -LID_BOSS_CUT,
                     -BY + 0.5, BY - 0.5, FLOOR, Z_RIM)
            add.append(C(LID_BOSS_R, (cx, cy, zb), (cx, cy, Z_RIM)).intersect(keep))
            # 45 deg cone that starts in the corner (touching both walls) and grows to the boss: no floating tip
            ax, ay = sx * (BX - WALL_T - 1.5), sy * (BY - WALL_T - 1.5)
            far = math.hypot(cx - ax, cy - ay) + LID_BOSS_R
            add.append(K(1.5, far, (ax, ay, zb - (far - 1.5)), (ax, ay, zb)).intersect(
                B(-BX + WALL_T - 0.5, BX - WALL_T + 0.5, -BY + WALL_T - 0.5, BY - WALL_T + 0.5, FLOOR, Z_RIM)).intersect(
                B(cx - 12.0 if sx > 0 else cx - LID_BOSS_R, cx + LID_BOSS_R if sx > 0 else cx + 12.0,
                  cy - 12.0 if sy > 0 else cy - LID_BOSS_R, cy + LID_BOSS_R if sy > 0 else cy + 12.0,
                  FLOOR, Z_RIM)).intersect(keep))
            cut.append(C(1.7, (cx, cy, Z_RIM - 13.0), (cx, cy, Z_RIM + 0.1)))
            cut.append(B(cx - 6.5 if sx > 0 else cx - 3.3, cx + 3.3 if sx > 0 else cx + 6.5,
                         cy - 2.85, cy + 2.85, Z_RIM - 9.2, Z_RIM - 6.4))     # nut slot opens toward the inside (the
            # closed end is 3.3 mm past the axis: a nut is 3.18 mm from its centre to a corner)
    # right wall: pad around the pivot, 4 x M3 for the D-shaft hub (nuts inside), on a 34 mm circle
    add.append(C(21.0, (0, BY - WALL_T - 3.0, ZP), (0, BY - WALL_T + 0.1, ZP)))
    for a in HUB_SCREW_DEG:
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 6.0, z), (x, BY + 0.1, z)))
        cut.append(hexnut(x, BY - WALL_T - 3.0 - 0.01, z, "y", 2.6))
    # left wall: 3 x M3 for the trunnion flange (countersunk from outside, nuts inside) and the wire hole
    cut.append(C(6.25, (0, -BY - 0.1, ZP), (0, -BY + WALL_T + 0.1, ZP)))
    for a in TRUN_SCREW_DEG:
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY - 0.1, z), (x, -BY + WALL_T + 0.1, z)))
        cut.append(hexnut(x, -BY + WALL_T - TRUN_NUT, z, "y", TRUN_NUT + 0.1))
    # seats of the SP16T shelf: a solid rest block near each corner with a 45 deg support to the wall, and a short
    # ledge beside the +x block of the right wall. At the front of the left wall there is only a narrow ledge: the
    # CM4 board goes straight down past it. A longer ledge would meet the trunnion flange nuts, and a ledge at the
    # -x end would keep the driver from the carrier screw at (-35.5, -70.5)
    yl = -BY + WALL_T                                    # left wall inside face
    yr = BY - WALL_T                                     # right wall inside face (the pad stands 3 mm out of it)
    yo = yl + SHELF_LEDGE
    add.append(YZ([(yl - 0.01, SH_Z0), (yo, SH_Z0), (yo, SH_Z0 - 2.0), (yl - 0.01, SH_Z0 - 4.01)],
                  17.0, SHELF_BLK[0][1]))
    add.append(B(17.0, SH_X[1], yr - 6.0, yr + 0.01, SH_Z0 - 2.0, SH_Z0))
    add.append(YZ([(yr + 0.01, SH_Z0 - 2.0), (yr - 6.0, SH_Z0 - 2.0), (yr + 0.01, SH_Z0 - 8.0)], 17.0, SH_X[1]))
    for (xa, xb) in SHELF_BLK:
        for (wall, sgn) in ((yl, 1.0), (yr, -1.0)):
            d, wide = 6.0 if sgn > 0 else 10.0, 6.0
            if xa > 0 and sgn > 0:                                            # the narrow ledge above
                wide = SHELF_LEDGE
            else:
                ya, yb = (wall - 0.01, wall + d) if sgn > 0 else (wall - d, wall + 0.01)
                add.append(B(xa, xb, ya, yb, SH_Z0 - 4.0, SH_Z0))
                add.append(YZ([(wall, SH_Z0 - 3.99), (wall + sgn * d, SH_Z0 - 3.99), (wall, SH_Z0 - 4.0 - d)], xa, xb))
            # ridge at the end of the shelf, so that it cannot creep along x (0.3 mm of play, 45 deg lead-in). The
            # front ones are thin: the clamp of the motor driver (H20) goes down beside the right one
            e, o = (SH_X[1], 1.0) if xa > 0 else (SH_X[0], -1.0)          # end of the plate, direction out of it
            face, back, lead = (xb, e + SHELF_STOP + 0.8, 0.4) if o > 0 else (xa, e - SHELF_STOP - 1.1, 0.6)
            over = abs(back - face)
            ya, yb = (wall - 0.01, wall + wide) if sgn > 0 else (wall - wide, wall + 0.01)
            add.append(XZ([(face - o * 0.01, SH_Z0 - over - 0.01), (back, SH_Z0), (back, SH_Z1 - 0.2),
                           (e + o * (SHELF_STOP + lead), SH_Z1 - 0.2), (e + o * SHELF_STOP, SH_Z1 - 0.8),
                           (e + o * SHELF_STOP, SH_Z0 - 0.01), (face - o * 0.01, SH_Z0 - 0.01)], ya, yb))
            # 0.6 mm pockets in the rest blocks under the tips of the shelf's spring tongues (right wall only: the tongues at the
            # left wall reach past their blocks)
            if sgn < 0:
                ty0, ty1 = SHELF_SPRINGS[2][2]
                tx = (xa - 0.5, SH_X[1] + SHELF_STOP - 0.01) if o > 0 else (SH_X[0] - SHELF_STOP + 0.01, xb + 0.5)
                cut.append(B(tx[0], tx[1], ty0 - 0.35, ty1 + 0.35, SH_Z0 - 0.6, SH_Z0 + 0.01))
    # posts of the carrier (CM4-IO-BASE-A), Pi 4 pattern 58 x 49: M3 x 10 from above into steel nuts in side slots
    (ztop, rn, zw), (zn0, zn1) = CARRIER_POST, CARRIER_NUT
    rw = rn + zw - zn1
    for (x, y) in CARRIER_HOLES:
        add.append(C(rn, (x, y, FLOOR + zw - 0.01), (x, y, FLOOR + ztop)))
        add.append(K(rw, rn, (x, y, FLOOR + zn1), (x, y, FLOOR + zw)))
        add.append(C(rw, (x, y, FLOOR - 0.1), (x, y, FLOOR + zn1 + 0.01)))
        cut.append(C(1.7, (x, y, FLOOR - 1.1), (x, y, FLOOR + ztop + 0.1)))      # room behind the tip: 1.4 mm of floor stay
        cut.append(B(min(x - 3.3 if x < 0 else x - 6.0, x), max(x + 3.3 if x > 0 else x + 6.0, x), y - 2.85, y + 2.85, FLOOR + zn0, FLOOR + zn1))
    # Pico H (upside down, pins up) standoffs: holes 11.4 x 47 mm, M2 self-tapping. 6 mm high, so that
    # the micro-USB plug under the board (USB end at y 5) clears the floor
    for x in (42.8, 54.2):
        for y in (7.0, 54.0):
            add.append(C(2.4, (x, y, FLOOR - 0.1), (x, y, FLOOR + PICO_SO)))
            cut.append(C(0.8, (x, y, FLOOR + 1.0), (x, y, FLOOR + PICO_SO + 0.1)))
    # the micro-USB socket (about 7.5 x 5.5 x 2.7 mm, under the upside-down board between the two holes at the USB
    # end) needs 0.6 mm of each standoff top there (1.0 mm wall left round the M2 hole)
    post_cut.append(B(44.6, 52.4, 3.4, 9.8, FLOOR + PICO_SO - 3.0, FLOOR + PICO_SO + 0.2))
    # TMC2209 cradle (module upside down: printed side with the trimmer down, pins up)
    cx0, cx1, cy0, cy1 = TMC_SEAT
    add.append(B(cx0 - 1.6, cx1 + 1.6, cy0 - 1.6, cy1 + 1.6, FLOOR - 0.1, FLOOR + 11.0))
    cut.append(B(cx0, cx1, cy0, cy1, FLOOR + 10.0, FLOOR + 11.1))                 # PCB seat
    # no heat sink under the board (the motor current is small). The trimmer sits at the EN/VM end next to the edge and the header
    # pins are soldered under both rows (seller photo), so the board rests only on two ribs across its middle, clear of both. Both
    # ends and the space under the rows are open through the floor; the trimmer is turned from below (Vref). No side air slots.
    xm, ym = (cx0 + cx1) / 2.0, (cy0 + cy1) / 2.0
    ribs = [(xm + a, xm + b) for (a, b) in TMC_RIBS]
    for (a, b) in ((cx0, ribs[0][0]), (ribs[0][1], ribs[1][0]), (ribs[1][1], cx1)):
        cut.append(B(a, b, cy0, cy1, Z_BOT - 0.1, FLOOR + 10.1))
    for (a, b) in ribs:                                                            # ribs 2.5 mm lower under the pin rows
        cut.append(B(a - 0.1, b + 0.1, cy0, ym - TMC_RIB_HALF, FLOOR + 7.5, FLOOR + 10.1))
        cut.append(B(a - 0.1, b + 0.1, ym + TMC_RIB_HALF, cy1, FLOOR + 7.5, FLOOR + 10.1))
    # lug at the -x end for the hold-down finger (H20): a channel keeps the finger straight, plastic
    # M3 x 10 into a nut slid in from -y
    lx0, ly = TMC_LUG
    add.append(B(lx0, cx0 - 1.5, ly - 4.0, ly + 4.5, FLOOR - 0.1, FLOOR + 11.6))
    cut.append(B(lx0 - 0.1, cx0 - 1.4, ly - 3.1, ly + 3.1, FLOOR + 10.6, FLOOR + 11.7))   # finger channel 1 mm deep
    cut.append(C(1.7, (lx0 + 3.5, ly, FLOOR + 11.7), (lx0 + 3.5, ly, FLOOR + 1.0)))
    cut.append(B(lx0 + 3.5 - 2.85, lx0 + 3.5 + 2.85, ly - 4.1, ly + 3.3, FLOOR + 5.0, FLOOR + 7.8))   # nut flats on the walls
    # ADXL345 (GY-291) on two 2 mm standoffs at its holes, plastic M3 x 6 through the board into nuts
    # pressed into hex pockets under the floor (x arrow of the board toward the room)
    for (hx, hy) in ADXL_HOLES:
        add.append(C(3.0, (hx, hy, FLOOR - 0.1), (hx, hy, FLOOR + ADXL_SO)))
        cut.append(C(1.7, (hx, hy, Z_BOT - 0.1), (hx, hy, FLOOR + ADXL_SO + 0.1)))
        cut.append(hexnut(hx, hy, Z_BOT - 0.01, "z", 2.5))
    # WAGO 221-415 pockets (press fit with crush ribs on the short ends, levers up), open on the entry side
    # with a 1 mm lip in front of the entries
    for (x0, y0, sgn) in WAGO_POS.values():
        x1, y1 = x0 + WAGO_W, y0 + WAGO_D
        ya, yb = (y0 - 1.2, y1 + 0.5) if sgn > 0 else (y0 - 0.5, y1 + 1.2)
        add.append(B(x0 - 1.4, x1 + 1.4, ya, yb, FLOOR - 0.1, FLOOR + 4.5))
        cut.append(B(x0, x1, y0 - (1.0 if sgn < 0 else 0.0), y1 + (1.0 if sgn > 0 else 0.0), FLOOR, FLOOR + 4.6))
        if sgn > 0:
            post_add.append(B(x0 - 0.01, x1 + 0.01, y1, y1 + 0.5, FLOOR - 0.1, FLOOR + 1.0))
        else:
            post_add.append(B(x0 - 0.01, x1 + 0.01, y0 - 0.5, y0, FLOOR - 0.1, FLOOR + 1.0))
        for yy in (y0 + 5.0, y1 - 5.0):                                    # ribs 0.2 mm into the pocket on both ends
            post_add.append(C(0.6, (x0 - 0.4, yy, FLOOR), (x0 - 0.4, yy, FLOOR + 4.5)))
            post_add.append(C(0.6, (x1 + 0.4, yy, FLOOR), (x1 + 0.4, yy, FLOOR + 4.5)))
    # buck on two 3 mm pads under its ear slots; steel M3 x 10 through the slots into nuts pressed into the
    # pads from under the floor (the pocket stops 0.6 mm under the pad top)
    for sx in (-1, 1):
        x = BUCK_C[0] + sx * BUCK[4] / 2.0
        add.append(C(4.2, (x, BUCK_C[1], FLOOR - 0.1), (x, BUCK_C[1], FLOOR + BUCK_PAD)))
        cut.append(C(1.7, (x, BUCK_C[1], Z_BOT - 0.1), (x, BUCK_C[1], FLOOR + BUCK_PAD + 0.1)))
        cut.append(hexnut(x, BUCK_C[1], Z_BOT - 0.01, "z", WALL_T + BUCK_PAD - 0.6))
    # under the carrier, a 1.6 mm pocket for the AX210 + MHF4 plugs and a post under the tail of the M.2 adapter
    ax0, ax1, ay0, ay1, adp = AX_POCKET
    cut.append(B(ax0, ax1, ay0, ay1, FLOOR - adp, FLOOR + 0.1))
    mx0, mx1, my0, my1, mtop = M2_POST
    post_add.append(B(mx0, mx1, my0, my1, FLOOR - 0.01, FLOOR + mtop))
    sx, stop, lead = M2_STOP                                                    # the ridge behind the broken end of the adapter
    post_add.append(XZ([(mx0, FLOOR), (sx, FLOOR), (sx, FLOOR + stop - lead), (sx - lead, FLOOR + stop), (mx0, FLOOR + stop)], my0, my1))
    # the two pigtail ends on the floor (see PIG_A, PIG_B): the trough in the floor first, then the slotted walls
    (axb, hzb, jyb), (trr, spans) = PIG_B, PIG_TROUGH
    for (ya, yb) in spans:
        cut.append(C(trr, (axb, ya, FLOOR + hzb), (axb, yb, FLOOR + hzb)).intersect(B(-BX, 0.0, -BY, BY, Z_BOT, FLOOR + 0.02)))
    for (ax_, hz_, jy_), (xa, xb, top) in ((PIG_A, PIG_WALL_A), (PIG_B, PIG_WALL_B)):
        y1 = jy_ + PIG_THREAD                                                      # the flange lies on this face
        post_add.append(D(B(xa, xb, y1 - PIG_WALL, y1, FLOOR - 0.1, FLOOR + top),
                          C(PIG_SLOT, (ax_, y1 - 9.0, FLOOR + hz_), (ax_, y1 + 9.0, FLOOR + hz_)),
                          B(ax_ - PIG_SLOT, ax_ + PIG_SLOT, y1 - 9.0, y1 + 9.0, FLOOR + hz_, FLOOR + 20.0)))
    rx0, rx1, ry0, ry1, rtop = PIG_RIB
    post_add.append(B(rx0, rx1, ry0, ry1, FLOOR - 0.1, FLOOR + rtop))
    ax0_, ay0_ = WAGO_POS["A"][0], WAGO_POS["A"][1]
    cut.append(B(ax0_ - 2.0, WAGO_A_CUT, ay0_ - 1.3, ay0_ + 0.01, FLOOR, FLOOR + 5.0))
    # two pockets for the stacked WAGO 221-412 of the motor cable. The connectors go in from above, two over each
    # other; the ends of the side walls turn in by 0.9 mm in front of them, so that they cannot slide out along x
    mw, md, mh = MWAGO
    for i, x0 in enumerate(MWAGO_X):
        x1, y0, y1 = x0 + md, MWAGO_Y0, MWAGO_Y0 + mw
        post_add.append(B(x0 - 1.2, x1 + 1.2, y0 - 1.2, y0, FLOOR - 0.1, FLOOR + MWAGO_H))                # beside the buck
        post_add.append(B(x0 - 1.2, x1 + 1.2, y1, yr + 0.01, FLOOR - 0.1, FLOOR + MWAGO_H))               # up to the box wall
        if i:
            post_add.append(B(x0 - 1.2, x0, y0 - 1.2, yr + 0.01, FLOOR - 0.1, FLOOR + MWAGO_H))           # back wall
        for (ya, yb) in ((y0 - 0.01, y0 + 0.9), (y1 - 0.9, y1 + 0.01)):
            post_add.append(B(x1, x1 + 1.2, ya, yb, FLOOR - 0.1, FLOOR + MWAGO_H))
        for xx in (x0 + 4.0, x1 - 4.0):                                             # crush ribs, 0.2 mm into the pocket
            for yy in (y0 - 0.4, y1 + 0.4):
                post_add.append(C(0.6, (xx, yy, FLOOR), (xx, yy, FLOOR + MWAGO_H)))
    # window in the front wall for the LAN and USB plugs, ribs beside it and inside the back wall
    add += wall_ribs()
    cut.append(YZ(window_outline(), BX - WALL_T - 3.0, BX + 0.5))
    cut += vent_slots()
    s = U(s, *add)
    s = D(s, *cut)
    s = U(s, *post_add)
    s = D(s, *post_cut)
    # emblem on the front face (the side that looks into the room): two rings and a dot, engraved 0.8 mm
    try:
        e = []
        for r0, r1 in ((14.0, 16.0), (7.0, 8.5)):
            e.append(D(C(r1, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)), C(r0, (BX - 1.0, 0, ZP), (BX + 0.7, 0, ZP))))
        e.append(C(3.0, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)))
        s = D(s, *e)
    except Exception:
        pass
    return s


def window_cover():
    """H24: cover of the window in the front wall; put on and taken off by hand, without a tool.
    A plate lies on the outside over the edge of the window. The tab at its left end goes behind the wall first,
    then a push on the right end snaps the hook in. The hook sits at the end of a hairpin spring that reaches 6 mm
    into the box, over the cable U1 and beside the LAN socket (while a LAN plug is in, the cover is off). The hook
    has 45 deg faces: a pull on the ridge at the right end takes the cover off. Printed standing on its upper edge:
    all bending goes along the layers. The tab and the spring grow under 45 deg out of the plate, leg by leg up to
    the hook, so nothing starts in the air and no support is needed."""
    (y0, y1), (z0, z1) = WIN_Y, WIN_Z
    xo, xi = BX, BX - WALL_T                                                  # outside and inside of the front wall
    t, over, top = 2.0, 2.5, z1 + 1.2                                   # plate: thickness, overlap; its upper edge
    ya, yb, zb, c = y0 - over, y1 + over, z0 - 2.3, 0.6
    plate = XY([(xo, ya), (xo + t - c, ya), (xo + t, ya + c), (xo + t, yb - c), (xo + t - c, yb), (xo, yb)], zb, top)
    xr = xo + t
    ridge = XY([(xr - 0.1, yb - 3.0), (xr + 2.0, yb - 3.8), (xr + 2.0, yb - c), (xr - 0.1, yb - c - 0.8)],
               zb + 1.5, top)
    lip = XZ([(xo + 0.1, z0 + 3.7), (xi + 0.3, z0 + 1.5), (xi + 0.3, z0 + 0.3), (xo + 0.1, z0 + 0.3)],
             y0 + 4.0, y1 - 4.0)
    tab = XY([(xo + 0.1, y0 + 0.4), (xi - 0.3, y0 + 0.4), (xi - 0.3, y0 - 1.3), (xi - 0.7, y0 - 1.7),
              (xi - 2.2, y0 - 1.7), (xi - 2.2, y0 + 2.2), (xo + 0.1, y0 + 2.2)], -124.0, top)
    # what goes through the window keeps 0.4 mm from its cut corners, and grows under 45 deg from there (print)
    g, k = 0.4 * math.sqrt(2.0), 40.0
    yl, yr = y0 + WIN_CUT, y1 - WIN_CUT
    zt, low = z1 - g - (yl - (y0 + 2.2)), -130.0                              # the tab starts here at the plate
    tab = tab.intersect(XZ([(xo + 1.0, zt), (xo, zt), (xo - 10.0, zt - 10.0), (xo - 10.0, low), (xo + 1.0, low)],
                           y0 - 5.0, y0 + 5.0))
    # hairpin: in through the window, round, and back to the wall, 0.8 mm thick; the hook stands 0.6 mm behind the wall
    xe, ye, w, r = xi - 3.5, y1 - 0.4, 0.8, 4.8                         # inner end, outer face of the leg with the hook
    leg = B(xe, xo + 0.1, ye - r, ye - r + w, -125.5, top)
    back = XY([(xe, ye - r), (xe, ye), (xi - 2.05, ye), (xi - 1.05, y1 + 0.6), (xi - 0.62, y1 + 0.6), (xi + 0.38, ye),
               (xo - 0.6, ye), (xo - 0.6, ye - w), (xe + w, ye - w), (xe + w, ye - r)], -125.5, top)
    # the turn starts at the first leg, the second leg at the turn
    yi, za_, zb_ = ye - r + w, top - (xo - xe), top - (xo - xe) - (r - 2.0 * w)
    back = back.intersect(YZ([(yi - 2.0, top), (yi, top), (yi, za_), (yi + 10.0, za_ - 10.0), (yi + 10.0, low),
                              (yi - 2.0, low)], xe - 1.0, xo + 1.0))
    back = back.intersect(XZ([(xe - 1.0, top), (xe + w, top), (xe + w, zb_), (xe + w + 10.0, zb_ - 10.0),
                              (xe + w + 10.0, low), (xe - 1.0, low)], ye - r - 1.0, y1 + 3.0))
    pin = U(leg, back)
    room = YZ([(yl - k, z1 - k - g), (yl, z1 - g), (yr, z1 - g), (yr + k, z1 - k - g), (yr + k, z0 - 5.0),
               (yl - k, z0 - 5.0)], xi - 20.0, xo + 0.1)
    s = U(plate, ridge, U(lip, tab, pin).intersect(room))
    w, p, (za, zb_), n = WIN_VENT                                             # air slots, as in the walls of the box
    ym = (y0 + y1) / 2.0
    for i in range(n):
        y = ym + p * (i - (n - 1) / 2.0)
        s = D(s, B(xo - 0.1, xo + t + 0.1, y - w / 2.0, y + w / 2.0, za + w / 2.0, zb_ - w / 2.0),
              *[C(w / 2.0, (xo - 0.1, y, z), (xo + t + 0.1, y, z)) for z in (za + w / 2.0, zb_ - w / 2.0)])
    # under 45 deg from the upper edge of the plate, inside and outside
    return D(s, XZ([(xo, top + 0.01), (xo - 30.0, top - 30.0), (xo - 30.0, top + 1.0), (xo, top + 1.0)],
                   ya - 1.0, yb + 1.0),
             XZ([(xo + t, top + 0.01), (xo + t + 5.0, top - 5.0), (xo + t + 5.0, top + 1.0), (xo + t, top + 1.0)],
                ya - 1.0, yb + 1.0))


def tmc_finger():
    """H20: clamp of the TMC2209 on the lug beside its seat; one steel M3 x 10 into the lug nut.
    The bought driver (MKS TMC2209 V2.0, seller photos) has two single pins with their spacer at the VM/EN edge, and small
    capacitors all along the DIR edge that nothing may press on. The clamp rests on the plastic spacers of the pins only:
    on the spacer of the two single pins (they stand in a notch) and on the inner 0.6 mm of
    the EN row beside the free pins MS1 .. NC. It leaves the plugs, the chip and the capacitors alone. A heel at the far end
    and 0.6 mm of air under the screw let it follow a board of 1.2 .. 2.0 mm (1.6 mm by design)."""
    lx0, ly = TMC_LUG
    xs = lx0 + 3.5                                  # the screw
    z0 = FLOOR + 10.6                               # floor of the lug channel
    zc, zt = FLOOR + TMC_SPACER_TOP, FLOOR + TMC_SPACER_TOP + 2.5
    zh = FLOOR + 14.6                               # under the screw head (deep enough for the screw to fill the nut)
    x1 = TMC_SEAT[0] - 1.5
    (px, pa), (_, pb) = TMC_SINGLE
    en = pb + 2.54                                  # y of the EN row
    s = U(B(lx0, lx0 + 1.2, ly - 3.0, ly + 3.0, z0, zc),                                     # heel
          B(lx0, x1, ly - 3.0, ly + 3.0, z0 + 0.6, zc),                                      # in the channel
          B(lx0 - 0.6, x1 + 0.3, ly - 4.5, ly + 4.5, FLOOR + 12.2, zt),                      # over the lug
          XY([(x1, pa - 4.8), (px + 5.89, pa - 4.8), (px + 5.89, pa - 0.7), (px + 7.89, en - 3.75),
              (px + 13.54, en - 3.75), (px + 13.54, en - 0.65), (px + 1.54, en - 0.65), (px + 1.54, en - 1.7),
              (x1, en - 1.7)], zc, zt))
    head = C(3.2, (xs, ly, zh), (xs, ly, zt + 0.1))
    # printed on its flat top, the head recess closes over two layers bridged crosswise before the round hole starts
    slot = C(3.2, (xs, ly, zh - 0.2), (xs, ly, zh + 0.1)).intersect(B(xs - 1.7, xs + 1.7, ly - 4.0, ly + 4.0, zh - 0.3, zh + 0.2))
    return D(s, B(px - 0.65, px + 0.65, pa - 0.65, en, zc - 0.1, zt + 0.1),                  # notch for the two single pins
             C(1.7, (xs, ly, z0 - 0.1), (xs, ly, zt + 0.1)), head, slot,
             B(xs - 1.7, xs + 1.7, ly - 1.7, ly + 1.7, zh - 0.4, zh))


def box_lid(press=True):
    """H2: lid; carries the column, the two rails, the three posts and the bundle hole.
    Post feet in slots for their keys, held by plastic flat-head screws from under the lid (countersunk, nothing hangs down: the
    splitters lie over these screws later, so they are tightened for good at once), rail tenons, and two pairs of
    guides underneath that take the Wilkinson splitters (slid in from the front before the lid goes on). Two crush pillars per
    rail, beside the jaw of the groove (SPLIT_GAP), press each thin board onto the jaw. press=False (clearance sweeps): the pillars
    just clear the board, and a 0.45 mm bump closes the open end of the groove."""
    s = B(-BX, BX, -BY, BY, Z_RIM, Z_TOP, rz=6.0, rtop=2.0)        # top edge R2
    add, cut = [], [C(6.15, (0, 0, Z_RIM - 1), (0, 0, Z_TOP + 1))]               # column tenon
    for y0, y1 in RAILS:
        cut.append(B(RAIL_TEN[0] - 0.15, RAIL_TEN[1] + 0.15, y0 - 0.15, y1 + 0.15, Z_RIM - 1, Z_TOP + 1))
    # cable bundle: under the opening of the rail foot, which has the lead-in at the ends of the hole
    cut.append(lead_hole(*BUNDLE, Z_RIM, Z_TOP, top=(0.0, 0.5, 1.0), bottom=(1.2, 0.0, 1.2)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cut.append(C(1.7, (sx * LID_SX, sy * LID_SY, Z_RIM - 1), (sx * LID_SX, sy * LID_SY, Z_TOP + 1)))
    for a in (90, 210, 330):                                                     # column sleeve, 38 mm circle
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_RIM - 1), (x, y, Z_TOP + 1)))
    for x, y in BUTTRESS_PTS:                                                    # rail buttress
        cut.append(C(1.7, (x, y, Z_RIM - 1), (x, y, Z_TOP + 1)))
    for i in range(len(POST_PTS)):                                               # post feet (flat head from below)
        fx, fy = post_screws(i)[0]
        cut += [csink(fx, fy, Z_RIM, down=False, depth=LID_T + 0.2), post_key_slot(i)]
    for (x, y) in soffit_pins():                                                 # pins of the soffit strips (H22), blind
        if press:                                                                # triangle, inradius SOF_TRI: the pin
            ro = 2.0 * SOF_TRI                                                   # presses on its 3 faces
            tri = [(x + ro * math.cos(math.radians(a)), y + ro * math.sin(math.radians(a))) for a in (0.0, 120.0, 240.0)]
            cut.append(XY(tri, Z_TOP - 2.0, Z_TOP + 1))
        else:
            cut.append(C(SOF_PIN[2] + 0.2, (x, y, Z_TOP - 2.0), (x, y, Z_TOP + 1)))
    # splitter guides: walls along x hanging under the lid, a 2.2 mm groove at the board plane, 0.9 mm deeper than the board edge;
    # the stop is 0.6 mm past the nominal board end. The lid is printed upside down, where the jaw under each groove hangs in
    # mid-air: a 45 deg fillet fills the groove corner between the web and the jaw over the side-play zone (SPLIT_FILLET =
    # SPLIT_SIDE), so only the 1.0 mm that carries the board edge hangs free. A board wider than its drawing rides up the two
    # fillets: it fits up to +1.2 mm
    ridges = []
    for (ya, yb), (sx0, sx1) in zip(SPLIT_Y, SPLIT_XS):
        e, st, fl = SPLIT_SIDE, SPLIT_STOP, SPLIT_FILLET
        zj = SPLIT_Z - SPLIT_G                                                   # top of the jaw
        for (r0, r1, g0, g1, web, sgn) in ((ya - e - 1.6, ya + 1.0, ya - e, ya + 1.1, ya - e, 1.0),
                                           (yb - 1.0, yb + e + 1.6, yb - 1.1, yb + e, yb + e, -1.0)):
            rail = B(sx0 - st - 1.0, sx1 + 1.5, r0, r1, SPLIT_Z - SPLIT_G - 1.6, Z_RIM + 0.01)
            rail = D(rail, B(sx0 - st, sx1 + 1.6, g0, g1, SPLIT_Z - SPLIT_G, SPLIT_Z + SPLIT_G))
            rail = U(rail, YZ([(web - sgn * 0.01, zj - 0.01), (web + sgn * fl, zj - 0.01), (web + sgn * fl, zj),
                               (web, zj + fl), (web - sgn * 0.01, zj + fl)], sx0 - st, sx1 + 1.5))
            if not press:                                                        # end bump, only without the press: with the
                rail = U(rail, B(sx1 + 0.45, sx1 + 1.5, g0 - 0.01, g1 + 0.01, SPLIT_Z - SPLIT_G - 0.01,   # pillars it would
                                 SPLIT_Z - SPLIT_G + 0.45))                      # lift the end of the board by 0.45 mm
            add.append(rail)
            # two pillars on the inner face of the rail, from the lid down to SPLIT_GAP over the jaw plane (on the layer
            # grid). They stand beside the jaw, not over it, so in the upside-down print nothing hangs over their tips; they
            # reach the board wherever it lies in its 0.9 mm side play; 45 deg ends, the board slides in along x
            zt_, zr1 = zj + (SPLIT_GAP if press else SPLIT_T + 0.01), SPLIT_Z + SPLIT_G
            fl_, o0, o1 = SPLIT_PIL
            ye, hl, hw = (ya if sgn > 0 else yb), fl_ / 2.0, fl_ / 2.0 + zr1 - zt_
            ya_, yb_ = sorted((ye + sgn * o0, ye + sgn * o1))
            yc_, yd_ = sorted((ye + sgn * 0.9, ye + sgn * o1))
            for xc in (sx0 + 12.0, sx1 - 12.0):
                ridges += [XZ([(xc - hw, zr1 + 0.01), (xc - hl, zt_), (xc + hl, zt_), (xc + hw, zr1 + 0.01)], ya_, yb_),
                           B(xc - hw, xc + hw, yc_, yd_, zr1, Z_RIM + 0.01)]
    # four pillars, one near each corner, hold the SP16T shelf down (they end LID_PIN_GAP over the plate, on the layer grid; pads on
    # the spring tongues of the shelf press up on them)
    for (x, y) in SHELF_PINS:
        add.append(C(LID_PIN_R, (x, y, SH_Z1 + LID_PIN_GAP), (x, y, Z_RIM + 0.01)))
    if press:                                                                    # crush ribs for the column tenon
        ridges += col_ribs(6.15, Z_RIM, Z_TOP - 0.5)                             # (after the cuts: they stand in the hole)
    s = U(s, *add)
    s = D(s, *cut)
    return U(s, *ridges) if ridges else s


def sp16t_bridge(press=True):
    """H3: shelf for the SP16T Core Board (60 x 100). The plate lies at z -119.0..-117.0 and is open over the CM4 heat sink between the
    ribs. The board stands 2.6 mm above the plate on 4 corner posts and 2 ribs (the SMA jacks hang 2.4 mm under the board, their
    legs and the through-hole pins less), held by 4 corner clips with a 0.3 mm snap edge (45 deg lead-in, 0.2 mm over the
    board). The plate is open under the adapter nuts of the short edges, under the common jack and behind the back edge; big
    windows let the CM4 breathe.
    It is lowered straight down onto four rest blocks of the box; ridges on the blocks keep it in place along x, the side walls
    along y, and the four lid pillars hold it down (no shelf screws). It could not slide in: with the plugs on, only 3.5 mm of
    play is left between the front wall and the back wall, all chains counted."""
    z0, z1 = SH_Z0, SH_Z1
    yl, yr = -BY + WALL_T, BY - WALL_T
    xb0, xb1 = SP_X
    s = B(SH_X[0], SH_X[1], yl + 0.3, yr - 3.3, z0, z1, rz=2.0)
    cut = [B(xb0 + 8.0, xb1 - 15.0, -40.0, 40.0, z0 - 1, z1 + 1, rz=3.0),        # air window between the ribs
           B(xb0 + 8.0, xb1 - 15.0, -52.0, -38.0, z0 - 1, z1 + 1),               # joined to the nut opening over the CM4 heat sink
           B(xb1 - 11.0, 21.0, -44.0, -8.0, z0 - 1, z1 + 1, rz=2.0),             # second window, over the +x part of the heat sink
           B(SH_X[0] - 1, xb0 + 0.5, -45.0, 45.0, z0 - 1, z1 + 1),               # behind the back edge (8 jacks)
           B(xb1 - 0.5, SH_X[1] + 1, -5.5, 5.5, z0 - 1, z1 + 1),                  # under the common jack and the attenuator's nut
           B(-9.5, 9.5, yl - 1.0, yl + 5.0, z0 - 1, z1 + 1),                      # wires at the trunnion
           B(25.0, SH_X[1] + 1, -38.0, -17.0, z0 - 1, z1 + 1),                    # RJ45 while the shelf is lowered
           B(25.4, SH_X[1] + 1, -55.0, -37.0, z0 - 1, z1 + 1)]                    # USB-A too (x 29.7 in the maker's STEP)
    for sy in (-1, 1):                                                           # adapter nuts and back discs on the short edges
        ya, yb = sorted((sy * (SP_Y - 0.5), sy * (SP_Y + SMA_ADP_BACK[1] + 0.8)))
        cut.append(B(SH_NUTS[0], SH_NUTS[1], ya, yb, z0 - 1, z1 + 1, rz=2.0))
    if press:
        # spring tongues (slots 0.8 mm), one near each corner, with bumps on top under the lid pillars. A tongue bends down (into a
        # 0.6 mm pocket of the rest block, or past the block) and pushes the plate onto the blocks: the shelf cannot lift
        for (_, (x0, x1), (y0, y1), root) in SHELF_SPRINGS:
            if root == "y0":                                                     # inside the plate: slots on three sides
                cut += [B(x0 - 0.8, x0, y0, y1 + 0.8, z0 - 1, z1 + 1), B(x1, x1 + 0.8, y0, y1 + 0.8, z0 - 1, z1 + 1),
                        B(x0 - 0.8, x1 + 0.8, y1, y1 + 0.8, z0 - 1, z1 + 1)]
            else:                                                                # open at the edge of the plate
                xa, xb = (x0, x1 + 1) if root == "x0" else (x0 - 1, x1)
                cut += [B(xa, xb, y0 - 0.8, y0, z0 - 1, z1 + 1), B(xa, xb, y1, y1 + 0.8, z0 - 1, z1 + 1)]
    else:
        for (x, y) in SHELF_PINS:
            cut.append(C(1.7, (x, y, z0 - 1), (x, y, z1 + 1)))
    s = D(s, *cut)
    add = []
    if press:
        for (x, y) in SHELF_PINS:                                                # pads under the pillars (0.1 mm of press)
            add.append(B(x - 1.5, x + 1.5, y - 1.5, y + 1.5, z1 - 0.01, z1 + SHELF_BUMP))
    zb = SP_Z0                                                                   # board underside
    for (xa, xb) in ((xb0, xb0 + 5.2), (xb1 - 5.2, xb1)):                        # corner posts
        for sy in (-1, 1):
            ya, yb = sorted((sy * (SP_Y - 4.5), sy * SP_Y))
            add.append(B(xa, xb, ya, yb, z1 - 0.01, zb))
    for (xa, xb) in ((xb0 + 5.5, xb0 + 7.5), (xb1 - 15.0, xb1 - 13.0)):          # ribs under the middle of the board
        add.append(B(xa, xb, -42.0, 42.0, z1 - 0.01, zb))
    if press:                                                                    # 1-layer pads on the corner posts lift
        for cx in (xb0 + 1.2, xb1 - 1.2):                                        # the board to the snap edges (CLIP_GAP)
            for sy in (-1, 1):
                add.append(C(0.9, (cx, sy * (SP_Y - 1.2), zb - 0.01), (cx, sy * (SP_Y - 1.2), zb + BOARD_PAD)))
    zt = zb + 1.6                                                                # board top

    def clip(xa, xb, ya, yb, lip):
        """Clip wall from the plate to 0.7 mm over the board top, with a 0.3 mm snap edge toward the board.
        The underside of the edge is one 0.2 mm layer over the board (a smaller gap is lost in the layer rounding) and its top is cut
        at 45 deg, so that the board finds its way in when it is pressed down."""
        w = B(xa, xb, ya, yb, z1 - 0.01, zt + 0.7)
        dx, dy = lip
        za, zb_, zc = zt + CLIP_GAP, zt + 0.7 - abs(dx + dy), zt + 0.7          # underside, start of the lead-in, top
        if dx:
            f = xb if dx > 0 else xa                                             # wall face that looks at the board
            e = XZ([(f - dx / 30.0, za), (f + dx, za), (f + dx, zb_), (f, zc), (f - dx / 30.0, zc)], ya, yb)
        else:
            f = yb if dy > 0 else ya
            e = YZ([(f - dy / 30.0, za), (f + dy, za), (f + dy, zb_), (f, zc), (f - dy / 30.0, zc)], xa, xb)
        return U(w, e)
    for sy in (-1, 1):
        y_in, y_out = sorted((sy * (SP_Y + 0.2), sy * (SP_Y + 2.2)))
        y_a, y_b = sorted((sy * (SP_Y - 4.5), sy * (SP_Y + 2.2)))
        add.append(clip(xb0 - 2.2, xb0 - 0.2, y_a, y_b, (0.3, 0.0)))             # back edge
        add.append(clip(xb0 - 2.2, xb0 + 5.2, y_in, y_out, (0.0, -0.3 * sy)))    # short edge, back corner
        add.append(clip(xb1 + 0.2, xb1 + 2.2, y_a, y_b, (-0.3, 0.0)))            # front edge
        add.append(clip(xb1 - 5.2, xb1 + 2.2, y_in, y_out, (0.0, -0.3 * sy)))    # short edge, front corner
    return U(s, *add)
