"""DeteCam receiver, printed parts (design values, not measured).  CadQuery 2.8.
World frame = hw/anim/model.py: mm, origin = ring centre, +x = room side (front), -x = wall side, z up,
the head nods about the y axis through PIVOT = (0, 0, -117.025), poses 0 and +-40 deg.
Every part is built in the world frame at nod 0 deg; PRINT gives the turn that puts it flat on the bed.
Head geometry that the simulations use (sim/mysim/rod_heads.py layout "xrk2j" = XT40W40r, 2026-12-01): 16 film
antennas on a 120 mm circle, alternately 40 mm above (even k) and below (odd k) the centre plane, each leaning
+45 (even) / -45 (odd) deg in its tangential plane; reference antenna upright at the centre; cables in the two tier
planes to the spine y = -11.25, bundle at (-45, -11.25) down to the box top z -88.9; pivot through the box middle.
check.py compares the parts with these values (model.py).  The frame and box are PLA; the simulation has only the
metal of the parts.
Run:  python3 hw/cad/parts.py   (writes hw/cad/stl/*.stl)"""
import math
import os
import cadquery as cq

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- fixed head geometry (from model.py, do not change)
Z_TOP, BOX_H = -88.9, 56.25
Z_BOT = Z_TOP - BOX_H                       # -145.15
ZP = Z_TOP - BOX_H / 2.0                    # -117.025 pivot height
BX, BY = 67.5, 78.75                        # box half sizes
PLATE_R, PLATE_Z0, PLATE_Z1 = 70.0, -4.0, -1.0       # PLATE_Z0/1: the centre strip (reference antenna), as the old plate
FIN_R0, FIN_R1, FIN_T, FIN_Z = 52.0, 67.0, 1.8, 20.0
# XT40W40 (plan sim/plan_20261201_3d_best.md, additions 9 and 14): tiers and lean of the 16 ring fins
TIER_DZ, SLANT, NOD_MAX = 40.0, 45.0, 40.0
UP_Z0, UP_Z1 = TIER_DZ - 4.0, TIER_DZ - 1.0          # upper ring plate 36..39 (upper-tier cables on its top)
LO_Z0, LO_Z1 = -TIER_DZ - 4.0, -TIER_DZ - 1.0        # lower ring plate -44..-41 (lower-tier cables on its top)
POST_PTS = ((12.68, 27.19), (12.68, -27.19), (-15.0, -25.98))   # three posts, r 30 at 65, 295, 240 deg (clear of the cables)
POST_W0, POST_W1, POST_TEN = 6.0, 4.5, 3.0          # post 6 x 6 lid..lower plate (shoulder), 4.5 x 4.5 above, 3 x 3 tenon
STRIP = (-54.0, 12.0, -21.0, 12.0)                  # centre strip x0, x1, y0, y1 (holds the centre fin and the reference cable)


def tier_z(k):
    return TIER_DZ if k % 2 == 0 else -TIER_DZ


def slant(k):
    return SLANT if k % 2 == 0 else -SLANT
COL_R = 9.0
G = (-45.0, -11.25)                         # cable bundle goes down here
RAILS = ((-17.25, -15.75), (-6.75, -5.25))  # y ranges of the two rails, x = -50..-40

# ---------------------------------------------------------------- new exterior (plan sim/plan_20261127_exterior.md)
WALL_T, LID_T = 2.5, 3.0
Z_RIM = Z_TOP - LID_T                       # -91.9 top of the tray walls
FLOOR = Z_BOT + WALL_T                      # -142.65 inside floor of the box
# right drive: 5840 worm gearbox (seller drawing WL5840: 58 x 40 x 30.8 body, 35.8 over the bosses, D8 x 15 output
# 20.2 mm from the far end) over a NEMA17 (42 x 42 x 48); output shaft on the pivot axis
GB_PLANE = 94.5                             # y of the gearbox mounting plane (pads / shaft boss) = face of the wall
GB_TOP, GB_BOT = ZP + 20.2, ZP - 37.8       # -96.825, -154.825
MOTOR_BOT = GB_BOT - 48.0                   # -202.825
HUB_FACE = 88.5                             # outer face of the right hub (1 mm from the tower wall at 89.5)
TOWER_R_Y0, TOWER_R_Y1 = 89.5, 141.0        # right tower, wall side .. open side (closed by the cover)
COVER_Y1 = 143.5
TOWER_L_Y0, TOWER_L_Y1 = -91.0, -83.0       # left tower (8 mm), bearing for the hollow trunnion
TRUN_END = -93.5
WIRE_SLOT = 55.0                            # half-angle of the wire slot under the hollow trunnion (12-02: 35 -> 55 for the +-40 nod)
WIRE_SLOT_TOP = 40.0                        # ... narrowing to this at the outer end, so the print needs no long bridge
WIRE_SLOT_Y = (-84.2, -88.4, -90.5)         # y: full width from the box side to the 2nd value, then narrowing to the 3rd
TOWER_GROOVE_X = 4.5                        # half-width of the wire groove under the left bearing (fixed, x -4.5..4.5)
# base
PL_X = 65.0
PL_Y0, PL_Y1 = -94.0, COVER_Y1
BASE_DROP = 30.0                            # 12-02: base 30 mm lower than the 11-27 exterior, so that the box clears the
                                            # deck at +-40 deg and the power bank top is more than 200 mm under the ring plane
BASE_DEEPER = 4.0                           # 12-02 exterior: the base is 4 mm deeper so that the power bank bay is 35 mm
                                            # high (the seller page gives no size for the chosen bank; compact 20 Ah banks are up
                                            # to about 33 mm thick). The deck (and so the head clearance) does not move.
PL_Z0, DECK_Z0, DECK_Z1 = -206.0 - BASE_DROP - BASE_DEEPER, -172.5 - BASE_DROP, -170.0 - BASE_DROP
PL_WALL, PL_FLOOR = 2.4, 2.5
PLAN_R = 18.0                               # 12-02 exterior: plan corner radius of the base (was 10)
GRIP_C = 6.0                                # 12-02 exterior: 45 deg chamfer along the front and back bottom edges (finger grip)
FOOT_R, FOOT_D = 4.3, 1.0                   # seats for the 8 mm silicone pads (parts list 33): 8.6 mm, 1 mm deep
FEET = ((-50.0, -80.0), (50.0, -80.0), (-50.0, 130.0), (50.0, 130.0))
FLARE_R = 14.0                              # 12-02 exterior: concave flare where the towers meet the deck
# 12-02 power switch (user request): KCD1-type 2-pin rocker (bezel 21 x 15 mm) on the front face of the tray at the right
# end, where the battery bay wall does not limit the depth (the front strip beside the bay is only 21 mm wide).
# Cut-out for a 2.0-3.0 mm panel: 19.6 x 13.0 mm (Wuerth WS-RSTV 21 x 15 drawing: 19.4-19.8 for 2-3 mm panels).
LID_SX, LID_SY, LID_BOSS_R = 61.5, 72.75, 4.5   # 12-02: lid screws 3.5 mm from both inner walls (were 60 / 71.25, r 5.5)
SW_Y, SW_CUT_Y, SW_CUT_Z = 106.0, 13.0, 19.6
SW_Z = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0     # middle of the vertical band of the front face
SW_BODY = (24.0, 15.0, 21.0)                # room kept behind the wall for the body + tabs + spade plugs (x depth, y, z)
BAY_X = 39.75                               # battery bay half width (inside)
BAY_Y1 = 82.0                               # bay ends at the motor cavity wall
MOTOR_CAV = (-23.0, 23.0, 84.5, TOWER_R_Y1)  # x0, x1, y0, y1 of the motor cavity under the gearbox
# wall bracket: wall plane 175 mm behind the pivot (the upper fins clear the wall by 10 mm at -40 deg; 120 mm at +-20 deg)
WALL_X = -175.0
BOSS_PTS = ((-55.0, -82.0), (55.0, -82.0), (-55.0, 30.0), (55.0, 30.0), (-55.0, 132.0), (55.0, 132.0))
PEG_PTS = ((-50.0, 60.0), (50.0, 60.0))


# ---------------------------------------------------------------- helpers (all shapes in world coordinates)
def B(x0, x1, y0, y1, z0, z1, rz=0.0, rbot=0.0, rtop=0.0):
    w = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
    if rz:
        w = w.edges("|Z").fillet(rz)
    if rbot:
        w = w.faces("<Z").edges().fillet(rbot)
    if rtop:
        w = w.faces(">Z").edges().fillet(rtop)
    return w.val().translate(cq.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def C(r, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCylinder(r, d.Length, a, d.normalized())


def K(r0, r1, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCone(r0, r1, d.Length, a, d.normalized())


def XZ(pts, y0, y1):
    """Prism of a polygon given in (x, z), from y0 to y1."""
    return cq.Workplane("XZ").polyline(pts).close().extrude(y1 - y0).val().translate(cq.Vector(0, y1, 0))


def YZ(pts, x0, x1):
    """Prism of a polygon given in (y, z), from x0 to x1."""
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).val().translate(cq.Vector(x0, 0, 0))


def U(a, *bs):
    return a.fuse(*bs).clean() if bs else a


def D(a, *bs):
    return a.cut(*bs) if bs else a


def hexnut(x, y, z, axis, depth, af=5.7):
    """Hexagonal pocket for an M3 nut (across flats af), axis 'x' | 'y' | 'z', starting at the point, depth along +axis."""
    r = af / math.sqrt(3.0)
    pts = [(r * math.cos(math.radians(30 + 60 * k)), r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    if axis == "z":
        return cq.Workplane("XY").polyline(pts).close().extrude(depth).val().translate(cq.Vector(x, y, z))
    if axis == "y":
        s = cq.Workplane("XZ").polyline(pts).close().extrude(-depth).val()
        return s.translate(cq.Vector(x, y, z))
    s = cq.Workplane("YZ").polyline(pts).close().extrude(depth).val()
    return s.translate(cq.Vector(x, y, z))


def ring_xy(k, r):
    a = 2.0 * math.pi * k / 16
    return r * math.cos(a), r * math.sin(a)


def text(s, size, depth, at, plane="YZ", rot=0.0):
    """Raised text on a face: plane 'YZ' (front face, reading along +y) or 'XY'."""
    w = cq.Workplane(plane).text(s, size, depth, kind="bold", halign="center", valign="center")
    v = w.val()
    if rot:
        v = v.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), rot)
    return v.translate(cq.Vector(*at))


# ================================================================ head (nods)
def box_tray():
    """H1: the electronics box without its lid. Same outside as the simulated box."""
    outer = B(-BX, BX, -BY, BY, Z_BOT, Z_RIM, rz=6.0, rbot=4.5)   # 12-02 exterior: bottom edges R4.5 (was 3)
    inner = B(-BX + WALL_T, BX - WALL_T, -BY + WALL_T, BY - WALL_T, FLOOR, Z_RIM + 1.0, rz=3.5)
    s = D(outer, inner)
    add, cut = [], []
    # lid screw bosses in the four corners (M3 nylon screw from the lid, nut slid in from the side)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * LID_SX, sy * LID_SY
            add.append(C(LID_BOSS_R, (cx, cy, Z_RIM - 15.0), (cx, cy, Z_RIM)))
            # 12-02: 45 deg cone that starts in the corner (touching both walls) and grows to the boss: no floating tip
            # (the old cone tip hung in the air) and it ends above the TMC2209 plugs in the +x +y corner
            ax, ay = sx * (BX - WALL_T - 1.5), sy * (BY - WALL_T - 1.5)
            far = math.hypot(cx - ax, cy - ay) + LID_BOSS_R
            add.append(K(1.5, far, (ax, ay, Z_RIM - 15.0 - (far - 1.5)), (ax, ay, Z_RIM - 15.0)).intersect(
                B(-BX + WALL_T - 0.5, BX - WALL_T + 0.5, -BY + WALL_T - 0.5, BY - WALL_T + 0.5, FLOOR, Z_RIM)).intersect(
                B(cx - 12.0 if sx > 0 else cx - LID_BOSS_R, cx + LID_BOSS_R if sx > 0 else cx + 12.0,
                  cy - 12.0 if sy > 0 else cy - LID_BOSS_R, cy + LID_BOSS_R if sy > 0 else cy + 12.0, FLOOR, Z_RIM)))
            cut.append(C(1.7, (cx, cy, Z_RIM - 13.0), (cx, cy, Z_RIM + 0.1)))
            cut.append(B(cx - 6.5 if sx > 0 else cx - 2.85, cx + 2.85 if sx > 0 else cx + 6.5,
                         cy - 2.85, cy + 2.85, Z_RIM - 9.2, Z_RIM - 6.4))     # nut slot opens toward the inside
    # right wall: pad around the pivot, 4 x M3 for the D-shaft hub (nuts inside), on a 34 mm circle
    add.append(C(21.0, (0, BY - WALL_T - 3.0, ZP), (0, BY - WALL_T + 0.1, ZP)))
    for a in (45, 135, 225, 315):
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 6.0, z), (x, BY + 0.1, z)))
        cut.append(hexnut(x, BY - WALL_T - 3.0 - 0.01, z, "y", 2.6))
    # left wall: 3 x M3 for the trunnion flange (countersunk from outside, nuts inside) and the wire hole
    cut.append(C(6.25, (0, -BY - 0.1, ZP), (0, -BY + WALL_T + 0.1, ZP)))
    for a in (90, 210, 330):
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY - 0.1, z), (x, -BY + WALL_T + 0.1, z)))
    # ledges for the SP16T bridge on both side walls (45 deg below, so they print without support)
    yl = -BY + WALL_T                                    # left wall inside face
    yr = BY - WALL_T                                     # right wall inside face (the pad stands 3 mm out of it)
    # (shelf 4 mm lower than first drawn: a dupont plug (2.5 + 14 mm) on the SP16T header must clear the lid)
    add.append(B(-33.0, 33.0, yl - 0.01, yl + 3.0, -118.9, -116.9))
    add.append(YZ([(yl - 0.01, -118.9), (yl + 3.0, -118.9), (yl - 0.01, -121.9)], -33.0, 33.0))
    add.append(B(-33.0, 33.0, yr - 6.0, yr + 0.01, -118.9, -116.9))
    add.append(YZ([(yr + 0.01, -118.9), (yr - 6.0, -118.9), (yr + 0.01, -124.9)], -33.0, 33.0))
    cut.append(B(-9.5, 9.5, yl - 0.1, yl + 3.1, -125.0, -116.8))           # keep the wire hole free
    # carrier (CM4-IO-BASE-A) standoffs, Pi 4 pattern 58 x 49, board 9 mm above the floor, M2.5 self-tapping
    for x in (-32.5, 25.5):
        for y in (-70.5, -21.5):
            add.append(C(3.0, (x, y, FLOOR - 0.1), (x, y, FLOOR + 9.0)))
            cut.append(C(1.05, (x, y, FLOOR + 2.0), (x, y, FLOOR + 9.1)))
    # Pico H (upside down, pins up) standoffs: holes 11.4 x 47 mm, M2 self-tapping
    for x in (42.8, 54.2):
        for y in (7.0, 54.0):
            add.append(C(2.4, (x, y, FLOOR - 0.1), (x, y, FLOOR + 4.0)))
            cut.append(C(0.8, (x, y, FLOOR + 1.0), (x, y, FLOOR + 4.1)))
    # TMC2209 cradle (module upside down, heatsink in the pocket, pins up)
    cx0, cx1, cy0, cy1 = 39.45, 60.55, 57.95, 74.05
    add.append(B(cx0 - 1.6, cx1 + 1.6, cy0 - 1.6, cy1 + 1.6, FLOOR - 0.1, FLOOR + 11.0))
    cut.append(B(cx0, cx1, cy0, cy1, FLOOR + 10.0, FLOOR + 11.1))                 # PCB seat
    cut.append(B(cx0 + 3.0, cx1 - 3.0, cy0 + 1.5, cy1 - 1.5, FLOOR + 0.8, FLOOR + 10.1))   # heatsink pocket
    cut.append(B(cx0 + 5.0, cx1 - 5.0, cy0 - 2.0, cy1 + 2.0, FLOOR + 2.0, FLOOR + 7.0))    # air slots
    # ADXL345 (GY-291) seat: a flat pad with a rim, taped (VHB) with its x axis along the box x
    add.append(B(4.0, 26.0, 48.0, 66.0, FLOOR - 0.1, FLOOR + 1.5))
    cut.append(B(5.0, 25.0, 49.0, 65.0, FLOOR + 0.8, FLOOR + 1.6))
    # vents: bottom under the CM4, back wall low
    for k in range(6):
        y = -62.0 + 6.0 * k
        cut.append(B(-24.0, 12.0, y - 1.25, y + 1.25, Z_BOT - 1, FLOOR + 0.1))
    for k in range(8):
        y = -52.5 + 15.0 * k
        cut.append(B(-BX - 1, -BX + WALL_T + 0.1, y - 1.5, y + 1.5, -140.0, -126.0))
    s = U(s, *add)
    s = D(s, *cut)
    # 12-02 exterior: emblem on the front face (the side that looks into the room): two rings and a dot, engraved 0.8 mm
    try:
        e = []
        for r0, r1 in ((14.0, 16.0), (7.0, 8.5)):
            e.append(D(C(r1, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)), C(r0, (BX - 1.0, 0, ZP), (BX + 0.7, 0, ZP))))
        e.append(C(3.0, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)))
        s = D(s, *e)
    except Exception:
        pass
    return s


def box_lid():
    """H2: lid; carries the column, the two rails, the three posts and the bundle hole."""
    s = B(-BX, BX, -BY, BY, Z_RIM, Z_TOP, rz=6.0, rtop=2.0)        # 12-02 exterior: top edge R2
    cut = [C(6.15, (0, 0, Z_RIM - 1), (0, 0, Z_TOP + 1))]                       # column tenon
    for y0, y1 in RAILS:
        cut.append(B(-50.15, -39.85, y0 - 0.15, y1 + 0.15, Z_RIM - 1, Z_TOP + 1))
    cut.append(B(-48.5, -41.5, -14.5, -8.0, Z_RIM - 1, Z_TOP + 1))              # cable bundle
    for sx in (-1, 1):
        for sy in (-1, 1):
            cut.append(C(1.7, (sx * LID_SX, sy * LID_SY, Z_RIM - 1), (sx * LID_SX, sy * LID_SY, Z_TOP + 1)))
    for a in (90, 210, 330):                                                     # column sleeve, 38 mm circle
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_RIM - 1), (x, y, Z_TOP + 1)))
    for y in (-24.0, 1.5):                                                       # rail buttress
        cut.append(C(1.7, (-45.0, y, Z_RIM - 1), (-45.0, y, Z_TOP + 1)))
    for i in range(len(POST_PTS)):                                               # post tenons (4 x 4)
        b = post_box(i, "bot", 0.15)
        cut.append(B(b[0], b[1], b[2], b[3], Z_RIM - 1, Z_TOP + 1))
    return D(s, *cut)


def sp16t_bridge():
    """H3: shelf for the SP16T Core Board (60 x 100) at z -114.9, resting on the wall ledges."""
    z0, z1 = -116.9, -114.9
    s = B(-33.0, 33.0, -BY + WALL_T + 0.3, BY - WALL_T - 3.3, z0, z1, rz=2.0)
    s = D(s, B(-24.0, 24.0, -42.0, 42.0, z0 - 1, z1 + 1, rz=4.0))                # air window
    s = D(s, B(-9.5, 9.5, -BY + WALL_T, -BY + WALL_T + 5.0, z0 - 1, z1 + 1))    # wires at the trunnion
    add, cut = [], []
    def span(a, b):
        return (min(a, b), max(a, b))
    for sx in (-1, 1):                                   # corner clips for the board (clear of the SMA ports)
        for sy in (-1, 1):
            xa, xb = span(sx * 30.3, sx * 32.3)
            ya, yb = span(sy * 46.5, sy * 52.3)
            add.append(B(xa, xb, ya, yb, z1 - 0.01, z1 + 4.2))
            xa, xb = span(sx * 26.0, sx * 32.3)
            ya, yb = span(sy * 50.3, sy * 52.3)
            add.append(B(xa, xb, ya, yb, z1 - 0.01, z1 + 4.2))
    for sx in (-1, 1):                                                           # optional M3 holes (board corners)
        for sy in (-1, 1):
            cut.append(C(1.7, (sx * 26.5, sy * 46.5, z0 - 1), (sx * 26.5, sy * 46.5, z1 + 1)))
    s = U(s, *add)
    return D(s, *cut)


def hub_right():
    """H4: D-shaft hub on the right wall; 4 x M3 x 12 into the nuts of the wall pad; M3 set screw on the flat."""
    s = U(C(20.0, (0, BY, ZP), (0, BY + 4.0, ZP)), C(13.0, (0, BY + 4.0, ZP), (0, HUB_FACE, ZP)))
    cut = []
    for a in (45, 135, 225, 315):
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 0.1, z), (x, BY + 4.1, z)))
    # D hole: 8.2 mm round with the flat 3.1 mm above the axis (shaft D8 with 7 mm across the flat), 9.3 mm deep
    dh = D(C(4.1, (0, HUB_FACE + 0.1, ZP), (0, HUB_FACE - 9.3, ZP)),
           B(-5, 5, HUB_FACE - 9.4, HUB_FACE + 0.2, ZP + 3.1, ZP + 5))
    cut.append(dh)
    ys = (BY + 4.0 + HUB_FACE) / 2.0
    cut.append(C(1.3, (0, ys, ZP + 2.5), (0, ys, ZP + 13.1)))                    # M3 x 10 set screw, self-tapping (2.6 mm)
    return D(s, *cut)


def trunnion_left():
    """H5: hollow trunnion on the left wall: the 6 wires (9 V, GND, motor x 4) pass inside it."""
    s = U(C(19.0, (0, -BY, ZP), (0, -BY - 3.0, ZP)), C(9.0, (0, -BY - 3.0, ZP), (0, TRUN_END, ZP)))
    cut = [C(6.25, (0, -BY + 0.1, ZP), (0, TRUN_END - 0.1, ZP))]
    for a in (90, 210, 330):                                                     # M3 countersunk, nuts inside the box
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY + 0.1, z), (x, -BY - 3.1, z)))
        cut.append(K(1.7, 3.2, (x, -BY - 1.5, z), (x, -BY - 3.05, z)))
    # wire slot at the bottom, inside the bearing (wires leave downward into the tower groove). It turns with the head:
    # +-WIRE_SLOT deg still overlaps the fixed groove (+-29 deg at the bearing) by 44 deg at +-40 deg, so the 6 wires
    # are not caught between the slot edge and the groove wall (check.py, part A). Toward the outer end it narrows to
    # +-WIRE_SLOT_TOP in 8 steps (about 48 deg overhang when printed flange down). 12-02 test: Bambu Studio reports a
    # 100-110 deg flat roof as a floating cantilever, not a 90 deg one or this narrowing slot.
    r_out = 10.5                                                                # past the 9 mm shaft over the whole angle

    def sector(half, y0, y1):
        pts = [(0.0, 0.0)] + [(r_out * math.sin(math.radians(a)), -r_out * math.cos(math.radians(a)))
                              for a in (-half + half * i / 11.0 for i in range(23))]
        return XZ([(p[0], ZP + p[1]) for p in pts], min(y0, y1), max(y0, y1))
    ya, yb, yc = WIRE_SLOT_Y
    cut.append(sector(WIRE_SLOT, ya, yb))
    for k in range(8):
        cut.append(sector(WIRE_SLOT + (WIRE_SLOT_TOP - WIRE_SLOT) * (k + 1) / 8.0,
                          yb + (yc - yb) * k / 8.0, yb + (yc - yb) * (k + 1) / 8.0))
    # groove for the clip
    cut.append(D(C(9.5, (0, -91.3, ZP), (0, -93.0, ZP)), C(8.0, (0, -91.4, ZP), (0, -92.9, ZP))))
    return D(s, *cut)


def trunnion_clip():
    """H6: C clip that keeps the trunnion in the left tower."""
    s = D(C(13.0, (0, -91.35, ZP), (0, -92.95, ZP)), C(8.1, (0, -91.0, ZP), (0, -93.3, ZP)))
    return D(s, B(-6.75, 6.75, -94, -90, ZP - 14, ZP))                            # opening (snaps over the 16 mm groove)


def column():
    """H7: column r 9 (unchanged), tenons into the centre strip (r 8) and the lid (r 6), slot for the centre fin."""
    s = U(C(COL_R, (0, 0, Z_TOP), (0, 0, PLATE_Z0)),
          C(8.0, (0, 0, PLATE_Z0), (0, 0, PLATE_Z1)),
          C(6.0, (0, 0, Z_TOP - 8.0), (0, 0, Z_TOP)))
    cut = [B(-1.05, 1.05, -7.15, 7.15, -FIN_Z - 0.3, PLATE_Z1 + 0.1),            # lower half of the centre fin
           C(1.6, (-7, 0, Z_TOP - 5.5), (7, 0, Z_TOP - 5.5))]                    # cross pin below the lid
    return D(s, *cut)


def rails():
    """H8: two cable rails 10 x 1.5, from the lid through the lower plate and the centre strip to the upper plate."""
    return [B(-50.0, -40.0, y0, y1, Z_RIM, UP_Z1) for y0, y1 in RAILS]


def _fin_local():
    """A ring fin before it is placed: radial plate r 52..67, 1.8 thick, 40 long along the element axis (local z).
    Notches mark the film corners (film 9 x 35, centred)."""
    s = B(FIN_R0, FIN_R1, -FIN_T / 2, FIN_T / 2, -FIN_Z, FIN_Z)
    cut = [B(r - 0.4, r + 0.4, -2, 2, FIN_Z - 0.8, FIN_Z + 1) for r in (55.5, 64.5)]
    cut += [B(FIN_R1 - 0.8, FIN_R1 + 1, -2, 2, z - 0.4, z + 0.4) for z in (-17.5, 17.5)]
    return D(s, *cut)


def place_ring(shape, k):
    """Lean a shape built along +x about its radial (x) axis so that its local z leans +-45 deg toward the
    tangent (as ring_pynec elem_slant_deg), lift it to its tier and turn it to element k."""
    v = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -slant(k))
    v = v.translate(cq.Vector(0, 0, tier_z(k)))
    return v.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 22.5 * k)


def _fin_slot(k):
    """Slanted slot of fin k through its plate (0.15 mm clearance on every side)."""
    return place_ring(B(FIN_R0 - 0.15, FIN_R1 + 0.15, -FIN_T / 2 - 0.15, FIN_T / 2 + 0.15, -FIN_Z - 10, FIN_Z + 10), k)


def _common_holes(z0, z1):
    cut = [B(-48.5, -41.5, -14.5, -8.0, z0 - 1, z1 + 1)]                              # cable bundle
    for y0, y1 in RAILS:
        cut.append(B(-50.15, -39.85, y0 - 0.15, y1 + 0.15, z0 - 1, z1 + 1))
    return cut


def upper_plate():
    """H9: upper ring plate r 70, z 36..39: slanted slots for the 8 upper fins (even k, +45 deg), bundle, rails,
    post tenons. The upper-tier cables lie on its top."""
    s = C(PLATE_R, (0, 0, UP_Z0), (0, 0, UP_Z1))
    cut = _common_holes(UP_Z0, UP_Z1) + [_fin_slot(k) for k in range(0, 16, 2)]
    for i in range(len(POST_PTS)):
        b = post_box(i, "top", 0.15)
        cut.append(B(b[0], b[1], b[2], b[3], UP_Z0 - 1, UP_Z1 + 1))
    return D(s, *cut)


def lower_plate():
    """H16: lower ring plate r 70, z -44..-41: slanted slots for the 8 lower fins (odd k, -45 deg), the column
    passes its centre, rests on the post shoulders. The lower-tier cables lie on its top."""
    s = C(PLATE_R, (0, 0, LO_Z0), (0, 0, LO_Z1))
    cut = _common_holes(LO_Z0, LO_Z1) + [_fin_slot(k) for k in range(1, 16, 2)]
    cut.append(C(COL_R + 0.2, (0, 0, LO_Z0 - 1), (0, 0, LO_Z1 + 1)))
    for i in range(len(POST_PTS)):
        b = post_box(i, "up", 0.15)
        cut.append(B(b[0], b[1], b[2], b[3], LO_Z0 - 1, LO_Z1 + 1))
    return D(s, *cut)


def centre_strip():
    """H15: centre strip z -4..-1 (where the old ring plate was): holds the centre fin on the column top; the
    reference cable runs on it along the spine to the bundle."""
    x0, x1, y0, y1 = STRIP
    s = B(x0, x1, y0, y1, PLATE_Z0, PLATE_Z1, rz=4.0)
    cut = [C(8.15, (0, 0, PLATE_Z0 - 1), (0, 0, PLATE_Z1 + 1)),
           B(-1.05, 1.05, -7.15, 7.15, PLATE_Z0 - 1, PLATE_Z1 + 1)] + _common_holes(PLATE_Z0, PLATE_Z1)
    return D(s, *cut)


def fin(k):
    """H10: fin k (0..15 leaning ring fins on their tiers, 16 = upright centre fin in the y-z plane)."""
    if k == 16:
        s = B(-FIN_T / 2, FIN_T / 2, -7.0, 7.0, -FIN_Z, FIN_Z)
        cut = [B(-2, 2, y - 0.4, y + 0.4, FIN_Z - 0.8, FIN_Z + 1) for y in (-4.5, 4.5)]
        return D(s, *cut)
    return place_ring(_fin_local(), k)


def post_box(i, part, grow=0.0):
    """Sections of post i, all flush with its -x face (x0 = x - 3) so that it prints lying on that face:
    'bot' 4 x 4 tenon into the lid, 'low' 6 x 6 lid..lower plate, 'up' 4.5 x 4.5 lower..upper plate, 'top' 3 x 3 tenon."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    w, z0, z1 = {"bot": (4.0, Z_RIM, Z_TOP), "low": (POST_W0, Z_TOP, LO_Z0), "up": (POST_W1, LO_Z0, UP_Z0),
                 "top": (POST_TEN, UP_Z0, UP_Z1)}[part]
    return x0 - grow, x0 + w + grow, y - w / 2 - grow, y + w / 2 + grow, z0, z1


def post(i):
    """H13: post i (3 posts): carries the lower plate on its shoulder (z -44) and the upper plate on its top (z 36)."""
    bs = [post_box(i, p) for p in ("bot", "low", "up", "top")]
    return U(*[B(b[0], b[1], b[2], b[3], b[4], b[5] + (0.01 if j < 3 else 0.0)) for j, b in enumerate(bs)])


def column_sleeve():
    """H11: removable stiffener over the foot of the column, z -88.9..-70 only (keeps 15 mm and more from the films)."""
    s = U(K(18.0, 12.0, (0, 0, Z_TOP), (0, 0, -70.0)), C(23.0, (0, 0, Z_TOP), (0, 0, Z_TOP + 2.5)))
    cut = [C(COL_R + 0.2, (0, 0, Z_TOP - 1), (0, 0, -69))]
    for a in (90, 210, 330):
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_TOP - 1), (x, y, Z_TOP + 3.5)))
        cut.append(C(3.2, (x, y, Z_TOP + 2.5), (x, y, Z_TOP + 12)))               # room for the screw heads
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


def fin_gauge():
    """H14: height gauge: its top is level with the highest corner of a leaning fin (film centre = cable exit height)."""
    h = gauge_height()
    s = B(0, 12, 0, 10, 0, h)
    return D(s, B(5.0, 7.1, -1, 11, 3, h + 1))


# ================================================================ base (does not nod)
def _rr_prism(x0, x1, y0, y1, z0, z1, r):
    """Rounded rectangle in plan (radius r), from z0 to z1."""
    return B(x0, x1, y0, y1, z0, z1, rz=r)


def base_envelope(z0=None, z1=None):
    """12-02 exterior: outside of the base (tray + deck): plan = rounded rectangle R PLAN_R; the front and back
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


def plinth_tray():
    """B1: base tray; battery bay under the head (inside 79.5 x 173.6 x 35 mm), front strip for wires (PD trigger),
    motor cavity at the right end. 12-02 exterior: round plan R18, chamfered grip along the front and back bottom edges,
    engraved name, seats for 8 mm pads."""
    env = base_envelope(PL_Z0, DECK_Z0)
    s = D(env, _tray_cavity())
    zf = PL_Z0 + PL_FLOOR
    add, cut = [], []
    for sx in (-1, 1):                                                           # bay side walls
        x0 = BAY_X if sx > 0 else -BAY_X - 1.6
        add.append(B(x0, x0 + 1.6, PL_Y0 + PL_WALL, BAY_Y1, zf - 0.1, DECK_Z0))
        for y0, y1 in ((PL_Y0 + PL_WALL, -80.0), (72.0, BAY_Y1)):                # cable notches at both ends
            cut.append(B(x0 - 0.1, x0 + 1.7, y0, y1, zf + 6.0, zf + 21.0))
    add.append(B(-BAY_X - 1.6, BAY_X + 1.6, BAY_Y1, BAY_Y1 + 2.0, zf - 0.1, DECK_Z0))    # bay end wall
    for (x, y) in BOSS_PTS:                                                      # deck screw bosses, nut 6 mm below
        add.append(C(4.5, (x, y, zf - 0.1), (x, y, DECK_Z0)))
        cut.append(C(1.7, (x, y, DECK_Z0 - 12.0), (x, y, DECK_Z0 + 0.1)))
        cut.append(B(x - 2.85 if x < 0 else x - 6.0, x + 6.0 if x < 0 else x + 2.85, y - 2.85, y + 2.85,
                     DECK_Z0 - 9.0, DECK_Z0 - 6.3))
    for (x, y) in PEG_PTS:                                                       # wall-bracket peg holes
        add.append(C(7.0, (x, y, zf - 0.1), (x, y, zf + 7.0)))
        cut.append(C(4.2, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + 6.0)))
    for (x, y) in FEET:                                                          # pad seats
        cut.append(C(FOOT_R, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + FOOT_D)))
    cut.append(B(-38.2, 38.2, PL_Y0 - 1, PL_Y0 + PL_WALL + 0.1, zf, DECK_Z0 - 2.0))      # battery door opening
    cut.append(B(-25.2, 25.2, TOWER_R_Y1 - 0.1, PL_Y1 + 1, zf, DECK_Z0 + 0.1))   # end wall opening, closed by B3
    cut.append(B(PL_X - PL_WALL - 0.5, PL_X + 0.5, SW_Y - SW_CUT_Y / 2, SW_Y + SW_CUT_Y / 2,
                 SW_Z - SW_CUT_Z / 2, SW_Z + SW_CUT_Z / 2))                       # power switch (rocker up = on)
    s = U(s, *add).intersect(env)                                                # nothing pokes out of the envelope
    s = D(s, *cut)
    try:                                                                         # name, engraved 0.7 mm in the front face
        zt = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0
        s = D(s, text("DeteCam", 10.0, 1.2, (PL_X - 0.7, 24.75, zt), plane="YZ"))
    except Exception:
        pass
    return s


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


def deck_towers():
    """B2: deck (lid of the tray) with the right drive tower and the left trunnion tower.
    12-02 exterior: round plan R18 with a 2 mm top edge, concave flares at the foot of both towers, smooth left fairing."""
    deck = B(-PL_X, PL_X, PL_Y0, PL_Y1, DECK_Z0, DECK_Z1, rz=PLAN_R, rtop=2.0)
    # right tower: gearbox pocket open to +y (closed by B3), motor cavity below, wall with the shaft hole
    zt, rr = GB_TOP + 2.8, 9.0                         # top of the tower, radius of its rounded top edges
    tr = U(B(-25.0, 25.0, TOWER_R_Y0, TOWER_R_Y1, DECK_Z1 - 0.1, zt - rr),
           B(-25.0 + rr, 25.0 - rr, TOWER_R_Y0, TOWER_R_Y1, zt - rr - 0.01, zt),
           C(rr, (-25.0 + rr, TOWER_R_Y0, zt - rr), (-25.0 + rr, TOWER_R_Y1, zt - rr)),
           C(rr, (25.0 - rr, TOWER_R_Y0, zt - rr), (25.0 - rr, TOWER_R_Y1, zt - rr)),
           B(-25.0, 25.0, 82.0, TOWER_R_Y0 + 1.0, DECK_Z1 - 0.1, GB_BOT - 0.3),        # lower part to the head side
           _flare(25.0, 1, 82.0, TOWER_R_Y1), _flare(-25.0, -1, 82.0, TOWER_R_Y1))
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
    cut.append(B(-20.25, 20.25, GB_PLANE, TOWER_R_Y1 + 1, GB_BOT - 0.3, GB_TOP + 0.8))   # roof is a 40 mm bridge: 0.8 mm for sag
    cut.append(B(-12.5, 12.5, GB_PLANE - 2.7, GB_PLANE + 0.1, ZP - 23.9, ZP + 6.3))
    cut.append(C(5.0, (0, TOWER_R_Y0 - 1, ZP), (0, GB_PLANE + 0.1, ZP)))           # output shaft passes the wall
    # motor cavity (through the deck into the tray)
    cut.append(B(MOTOR_CAV[0], MOTOR_CAV[1], MOTOR_CAV[2], TOWER_R_Y1 + 1, DECK_Z0 - 1, GB_BOT - 0.3 + 0.01))
    # cover screws into the tower walls (nuts from the inside of the pocket walls)
    for (x, z) in ((-22.6, -101.0), (22.6, -101.0), (-22.6, -150.0), (22.6, -150.0)):   # M3 self-tapping
        cut.append(C(1.4, (x, TOWER_R_Y1 - 10.0, z), (x, TOWER_R_Y1 + 0.1, z)))
    # left tower: lower half of the bearing, cap screws (nuts slid in from the front), wire channel into the front strip
    cut.append(C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP)))
    for x in (-16.0, 16.0):
        cut.append(C(1.7, (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP - 14.0), (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP + 0.1)))
        cut.append(B(x - 2.85, x + 2.85, (TOWER_L_Y0 + TOWER_L_Y1) / 2 - 2.85, TOWER_L_Y1 + 0.1, ZP - 9.5, ZP - 6.8))
    # the wire groove is open on the outer face (y = -91): wires and the motor plug are laid in, not threaded
    cut.append(B(-TOWER_GROOVE_X, TOWER_GROOVE_X, TOWER_L_Y0 - 0.1, -84.0, -162.0, ZP - 5.0))
    # horizontal run: its roof rises 45 deg toward the open face so that it prints without a long bridge (12-02)
    cut.append(YZ([(TOWER_L_Y0 - 0.1, -162.0), (-84.0, -162.0), (-84.0, -156.0), (TOWER_L_Y0 - 0.1, -156.0 - (TOWER_L_Y0 - 0.1 + 84.0))],
                  -4.5, 55.0))
    cut.append(B(45.0, 55.0, TOWER_L_Y0 - 0.1, -84.0, DECK_Z0 - 1, -156.0))
    cut.append(B(-25.2, 25.2, TOWER_R_Y1 - 0.01, PL_Y1 + 1, DECK_Z0 - 1, DECK_Z1 + 1))   # room for the cover B3
    # deck screws (countersunk)
    for (x, y) in BOSS_PTS:
        cut.append(C(1.7, (x, y, DECK_Z0 - 1), (x, y, DECK_Z1 + 1)))
        cut.append(K(1.7, 3.3, (x, y, DECK_Z1 - 1.6), (x, y, DECK_Z1 + 0.01)))
    return D(s, *cut)


def tower_cap():
    """B5: upper half of the left tower (pillow-block cap); 2 x M3 x 20 down into nuts in the lower half."""
    s = D(U(B(-22.0, 22.0, TOWER_L_Y0, TOWER_L_Y1, ZP, ZP + 8.0), C(22.0, (0, TOWER_L_Y0, ZP), (0, TOWER_L_Y1, ZP))),
          B(-30, 30, TOWER_L_Y0 - 1, TOWER_L_Y1 + 1, ZP - 30, ZP))
    cut = [C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP))]
    for x in (-16.0, 16.0):
        yc = (TOWER_L_Y0 + TOWER_L_Y1) / 2
        cut.append(C(1.7, (x, yc, ZP - 0.1), (x, yc, ZP + 22.0)))
        cut.append(C(3.0, (x, yc, ZP + 6.0), (x, yc, ZP + 22.0)))                  # screw head counterbore
    return D(s, *cut)


def tower_cover():
    """B3: cover on the open side of the right tower and the motor opening of the tray.
    12-02 exterior: same outline as the tower (round top R9, flares on the deck)."""
    zt, rr = GB_TOP + 2.8, 9.0
    y0, y1 = TOWER_R_Y1, COVER_Y1
    zb = PL_Z0 + PL_FLOOR + 0.2
    s = U(B(-25.0, 25.0, y0, y1, zb, zt - rr),
          B(-25.0 + rr, 25.0 - rr, y0, y1, zt - rr - 0.01, zt),
          C(rr, (-25.0 + rr, y0, zt - rr), (-25.0 + rr, y1, zt - rr)),
          C(rr, (25.0 - rr, y0, zt - rr), (25.0 - rr, y1, zt - rr)),
          _flare(25.0, 1, y0, y1, z_base=DECK_Z1 + 0.15), _flare(-25.0, -1, y0, y1, z_base=DECK_Z1 + 0.15))   # sits on the deck
    cut = []
    for (x, z) in ((-22.6, -101.0), (22.6, -101.0), (-22.6, -150.0), (22.6, -150.0)):
        cut.append(C(1.7, (x, TOWER_R_Y1 - 0.1, z), (x, COVER_Y1 + 0.1, z)))
    for k in range(5):                                                           # vents
        z = -112.0 - 9.0 * k
        cut.append(B(-12.0, 12.0, TOWER_R_Y1 - 0.1, COVER_Y1 + 0.1, z - 1.5, z + 1.5))
    return D(s, *cut)


def battery_door():
    """B4: door at the left end of the tray (friction fit + two bumps, finger notch). 12-02: rounded corners."""
    plate = B(-40.5, 40.5, PL_Y0 - 1.6, PL_Y0, PL_Z0 + 0.5, DECK_Z0 - 0.5)
    try:
        plate = cq.Workplane(obj=plate).edges("|Y").fillet(3.0).val()
    except Exception:
        pass
    s = U(plate, B(-37.9, 37.9, PL_Y0, PL_Y0 + PL_WALL, PL_Z0 + PL_FLOOR + 0.2, DECK_Z0 - 2.3))
    add = [C(0.8, (x, PL_Y0 + PL_WALL - 1.2, DECK_Z0 - 2.3), (x, PL_Y0 + PL_WALL - 1.2, DECK_Z0 - 1.6)) for x in (-25, 25)]
    s = U(s, *add)
    return D(s, B(-12.0, 12.0, PL_Y0 - 2.0, PL_Y0 - 0.8, DECK_Z0 - 9.0, DECK_Z0 - 0.4))


# ================================================================ wall
def wall_bracket():
    """W1: wall bracket. Back on the wall (x = WALL_X), shelf under the base, pegs into the base, holes for two lever
    suction cups (M6 stud), two keyholes for screws / a hook, flat back for removable adhesive strips.
    12-02 exterior: rounded plate and shelf; the front lip follows the base's grip chamfer (1 mm gap)."""
    yc = (PL_Y0 + PL_Y1) / 2.0
    y0, y1 = yc - 55.0, yc + 55.0
    z_shelf = PL_Z0 - 1.0                                   # base stands on its pads (1 mm out)
    dz = -BASE_DROP - BASE_DEEPER                           # every height below follows the lowered base
    plate = B(WALL_X, WALL_X + 6.0, y0, y1, -262.0 + dz, -112.0 + dz)
    try:
        plate = cq.Workplane(obj=plate).edges("|X").fillet(10.0).val()
    except Exception:
        pass
    shelf = U(B(WALL_X, 69.0, y0, y1, z_shelf - 6.0, z_shelf, rz=8.0), B(WALL_X, WALL_X + 14.0, y0, y1, z_shelf - 6.0, z_shelf))
    xl = PL_X - GRIP_C + 1.4                                # lip: parallel to the base chamfer, 1 mm away
    lip = XZ([(xl, z_shelf - 0.01), (69.0, z_shelf - 0.01), (69.0, PL_Z0 + GRIP_C), (xl + GRIP_C + 1.0, PL_Z0 + GRIP_C)],
             y0 + 8.0, y1 - 8.0)
    gus = [XZ([(WALL_X + 5.0, -262.0 + dz), (WALL_X + 5.0, z_shelf - 5.0), (10.0, z_shelf - 5.0)], y, y + 5.0)
           for y in (y0 + 6.0, y1 - 11.0)]
    pegs = [C(3.9, (x, y, z_shelf - 0.1), (x, y, z_shelf + 5.0)) for (x, y) in PEG_PTS]
    s = U(plate, shelf, lip, *gus, *pegs)
    cut = []
    for y in (yc - 30.0, yc + 30.0):                                             # keyholes
        cut.append(C(4.5, (WALL_X - 1, y, -128.0 + dz), (WALL_X + 7, y, -128.0 + dz)))
        cut.append(B(WALL_X - 1, WALL_X + 7, y - 2.25, y + 2.25, -128.0 + dz, -120.0 + dz))
        cut.append(C(2.25, (WALL_X - 1, y, -120.0 + dz), (WALL_X + 7, y, -120.0 + dz)))
    for z in (-140.0 + dz, -250.0 + dz):                                         # suction-cup studs (M6) + nut seat
        cut.append(C(3.3, (WALL_X - 1, yc, z), (WALL_X + 7, yc, z)))
        cut.append(hexnut(WALL_X + 6.0 - 4.0, yc, z, "x", 4.1, af=10.2))
    cut.append(C(2.5, (WALL_X - 1, yc, -118.0 + dz), (WALL_X + 7, yc, -118.0 + dz)))  # lanyard
    return D(s, *cut)


# ================================================================ parts table
PARTS = {
    # name: (builder, group, print turn (axis, deg) applied before dropping onto the bed, count)
    "H1_box_tray": (box_tray, "head", None, 1),
    "H2_box_lid": (box_lid, "head", ("x", 180), 1),
    "H3_sp16t_bridge": (sp16t_bridge, "head", None, 1),
    "H4_hub_right": (hub_right, "head", ("x", 90), 1),
    "H5_trunnion_left": (trunnion_left, "head", ("x", -90), 1),
    "H6_trunnion_clip": (trunnion_clip, "head", ("x", 90), 1),
    "H7_column": (column, "head", ("x", 180), 1),
    "H9_plate_upper": (upper_plate, "head", None, 1),
    "H16_plate_lower": (lower_plate, "head", None, 1),
    "H15_centre_strip": (centre_strip, "head", None, 1),
    "H11_column_sleeve": (column_sleeve, "head", None, 1),
    "H12_rail_buttress": (rail_buttress, "head", None, 1),
    "H14_fin_gauge": (fin_gauge, "tool", None, 1),
    "B1_plinth_tray": (plinth_tray, "base", None, 1),
    "B2_deck_towers": (deck_towers, "base", None, 1),
    "B3_tower_cover": (tower_cover, "base", ("x", -90), 1),
    "B5_tower_cap": (tower_cap, "base", ("x", 90), 1),
    "B4_battery_door": (battery_door, "base", ("x", 90), 1),
    "W1_wall_bracket": (wall_bracket, "wall", ("y", -90), 1),
}


def flat_for_print(shape, turn):
    if turn:
        ax = {"x": cq.Vector(1, 0, 0), "y": cq.Vector(0, 1, 0), "z": cq.Vector(0, 0, 1)}[turn[0]]
        shape = shape.rotate(cq.Vector(0, 0, 0), ax, turn[1])
    bb = shape.BoundingBox()
    return shape.translate(cq.Vector(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def all_world():
    """Every printed part in the world frame at nod 0: {name: shape} (fins and rails expanded)."""
    out = {n: f() for n, (f, g, t, c) in PARTS.items()}
    for i, r in enumerate(rails()):
        out[f"H8_rail_{i + 1}"] = r
    for k in range(17):
        out[f"H10_fin_{k:02d}"] = fin(k)
    for i in range(len(POST_PTS)):
        out[f"H13_post_{i + 1}"] = post(i)
    return out


def export(out_dir=os.path.join(HERE, "stl")):
    os.makedirs(out_dir, exist_ok=True)
    info = {}
    for name, (f, g, turn, cnt) in PARTS.items():
        s = flat_for_print(f(), turn)
        p = os.path.join(out_dir, name + ".stl")
        cq.exporters.export(cq.Workplane(obj=s), p, tolerance=0.02, angularTolerance=0.15)
        bb = s.BoundingBox()
        info[name] = (round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1), round(s.Volume() / 1000.0, 1))
    # rails: both on one plate (flat), fins: 17 on one plate (flat, film side on the bed)
    r1, r2 = rails()
    rr = [flat_for_print(r, ("x", 90)) for r in (r1, r2)]
    rr = cq.Compound.makeCompound([rr[0].translate(cq.Vector(0, -8, 0)), rr[1].translate(cq.Vector(0, 8, 0))])
    cq.exporters.export(cq.Workplane(obj=rr), os.path.join(out_dir, "H8_rails_x2.stl"), tolerance=0.02, angularTolerance=0.15)
    info["H8_rails_x2"] = tuple(round(v, 1) for v in (rr.BoundingBox().xlen, rr.BoundingBox().ylen, rr.BoundingBox().zlen)) + (round(rr.Volume() / 1000, 1),)
    pp = [flat_for_print(post(i), ("y", -90)) for i in range(len(POST_PTS))]   # lying on the flush -x face
    pc = cq.Compound.makeCompound([q.translate(cq.Vector(0, -12.0 + 12.0 * i, 0)) for i, q in enumerate(pp)])
    cq.exporters.export(cq.Workplane(obj=pc), os.path.join(out_dir, "H13_posts_x3.stl"), tolerance=0.02, angularTolerance=0.15)
    info["H13_posts_x3"] = tuple(round(v, 1) for v in (pc.BoundingBox().xlen, pc.BoundingBox().ylen, pc.BoundingBox().zlen)) + (round(pc.Volume() / 1000, 1),)
    fins = []
    for k in range(17):
        s = _fin_local() if k < 16 else fin(16)
        s = flat_for_print(s, ("x", 90) if k < 16 else ("y", 90))
        row, col = divmod(k, 6)
        fins.append(s.translate(cq.Vector(-55 + 22.0 * col, -50 + 48.0 * row, 0)))
    fc = cq.Compound.makeCompound(fins)
    cq.exporters.export(cq.Workplane(obj=fc), os.path.join(out_dir, "H10_fins_x17.stl"), tolerance=0.02, angularTolerance=0.15)
    info["H10_fins_x17"] = tuple(round(v, 1) for v in (fc.BoundingBox().xlen, fc.BoundingBox().ylen, fc.BoundingBox().zlen)) + (round(fc.Volume() / 1000, 1),)
    return info


if __name__ == "__main__":
    for k, v in export().items():
        print(f"{k:22s} {v[0]:6.1f} x {v[1]:6.1f} x {v[2]:6.1f} mm   {v[3]:7.1f} cm3")
