"""Geometry checks of the printed parts (XT40W40 head, 2026-12-02; earlier rules: items A, B, E of the 11-27 exterior
plan, kept in commit f446f4a).  [CAD check, design values]
A  the antenna geometry the simulations use (simulation/localization_3d/head_antenna_nec2.py layout "xrk2j"): film centres, tiers and lean of the
   16 elements, the upright centre film, the box, the pivot; parts that are not the antenna frame keep 15 mm from every
   film; the cables in the tier planes keep clear of the posts; metal (gearbox, motor, power bank) stays below the box
   top and its distance to the films at every nod is reported (11-27 rule: more than 80 mm, see WARN); bought parts
   find their room (hardware/cad/README.md section 3); the wire path of the 6 wires (12-02: a 4 mm bundle goes from the
   hollow trunnion down into the tower groove at both end stops; 12-15: free cross-section of the bore, the groove, the
   run and the drop hole, the motor plug that must pass); the groove cover B8 against the trunnion and the clip; the
   battery door, the wall-bracket pegs, the gearbox roof and the motor cavity (print fixes, 12-15).
B  the head swept from -40 to +40 deg (part pairs every 2 deg, wall and deck every 1 deg) keeps 3 mm from every
   part of the base, except the designed
   bearing / hub interfaces (no overlap, 0.1 mm); on the wall bracket the head keeps 10 mm from the wall plane;
   the power bank top is more than 200 mm under the ring plane.
C  assembly fit at nod 0 (12-02 night, no glue): no two head parts overlap; the films (0.25 mm sheets on the face of
   the fin that looks up) touch no printed part; each fin slides in from above along its axis with its film on, past
   the opened twist ring; the twist rings turn from open to locked without touching a fin; every new plastic screw
   finds a continuous hole and its nut a slot; bought parts in the box and the base find their room (CM4-IO-BASE-A
   per the Waveshare drawing with its plugs, Pico H with its micro-USB plug, TMC2209, ADXL345, WAGO, buck, splitters,
   power bank 70 x 109 x 28 mm, PD trigger, AR marker cards); the SP16T shelf goes in (lowered 4 mm toward +x, slid
   under the lips); the fit gaps that depend on the 0.2 mm layers (12-15).
D  head cover H21 (12-08 exterior, 12-12 skirt): it touches the lid only and keeps 1 mm from every part of the antenna
   frame; its distance to the films is reported (it is a thin shell closer than the 15 mm rule; its effect on the
   antenna responses is computed in simulation/계획_2026-12-08_머리_덮개.md); it slides on from above past the finished head and
   the two soffit strips (H22); the four lid screws N1 (M3 x 15) hold it through its corner bosses and still pass
   their nuts; the lid outline is unchanged; every overhang prints at 45 deg or steeper. (Nod sweep and wall: B.)
E  every STL is closed (watertight) and fits the 256 mm build volume.
F  weight, centre of mass, nod torque against the motor, tip-over on the table, load on the wall bracket
   (hardware/cad/weight_torque_tipover.py; calculated from design values and seller data, nothing measured).
Run: python3 hardware/cad/check_part_geometry.py [A] [B] [C] [D] [E] [F]   (no argument = all; prints a table; exits 1 if a check fails; WARN
lines wait for a decision or a measurement and do not fail). B (the nod sweep) takes most of the time (about 25 min
on 2 cloud cores)."""
import math
import os
import sys
import cadquery as cq
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import printed_parts as P  # noqa: E402
import receiver_geometry as M  # noqa: E402

FAILS, WARNS = [], []
NODS = range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1)


def ok(cond, label, detail, warn=False):
    tag = "ok " if cond else ("WARN" if warn else "FAIL")
    print(f"  [{tag}] {label}: {detail}")
    if not cond:
        (WARNS if warn else FAILS).append(label)


def bbox(s):
    b = s.BoundingBox()
    return np.array([b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax])


def pts(s, tol=0.3):
    v, _ = s.tessellate(tol, 0.3)
    return np.array([[p.x, p.y, p.z] for p in v])


def nod(shape, deg):
    """Turn a head part about the pivot axis (y through z = ZP). + = looks down (top goes to +x), as ring_antenna_nec2."""
    return shape.rotate(cq.Vector(0, 0, P.ZP), cq.Vector(0, 1, P.ZP), deg)


def nod_pts(a, deg):
    t = math.radians(deg)
    x, z = a[:, 0], a[:, 2] - P.ZP
    return np.stack([math.cos(t) * x + math.sin(t) * z, a[:, 1], -math.sin(t) * x + math.cos(t) * z + P.ZP], axis=1)


def film_grids():
    out = []
    for k in range(17):
        g = M.film_corners(k)
        u = np.linspace(0, 1, 7)
        out.append(np.array([g[0] + (g[1] - g[0]) * i + (g[3] - g[0]) * j for i in u for j in np.linspace(0, 1, 15)]))
    return out


def seg_pts(poly, n=60):
    poly = np.asarray(poly, float)
    return np.concatenate([poly[i] + (poly[i + 1] - poly[i]) * np.linspace(0, 1, n)[:, None] for i in range(len(poly) - 1)])



def film_sheet(k, th=0.25, grow=0.0):
    """Film k with its tape as a thin sheet on the face of the fin that looks up (upper fins -t, lower fins +t, centre +x)."""
    if k == 16:
        return P.B(P.FIN_T / 2, P.FIN_T / 2 + th, -4.5 - grow, 4.5 + grow, -17.5 - grow, 17.5 + grow)
    t0, t1 = (-P.FIN_T / 2 - th, -P.FIN_T / 2) if k % 2 == 0 else (P.FIN_T / 2, P.FIN_T / 2 + th)
    return P.place_ring(P.B(55.5 - grow, 64.5 + grow, t0, t1, -17.5 - grow, 17.5 + grow), k)


def fin_axis(k):
    """Unit vector along the element axis (local +w) of ring fin k."""
    a = np.array(P.place_ring(cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple()) - np.array(P.place_ring(cq.Vertex.makeVertex(60.0, 0, 0), k).toTuple())
    return a / np.linalg.norm(a)


PAN_HEAD = (2.75, 2.1)       # pan head radius x height. fit_checks also tries PAN_BIG: the bought nylon screws may have that head
PAN_BIG = (3.0, 2.4)


def screw(p0, d, length, head="pan", nut_at=None, slide=None):
    """A plastic M3 screw: shank r 1.45 from p0 along d (unit) over its length, the head on the other side of p0
    (pan: PAN_HEAD, flat: the 90 deg cone that fills a countersink), a nut (5.5 AF x 2.4) centred at nut_at (mm along d).
    slide: direction (deg, in the plane of the nut) along which the nut was slid into its slot, i.e. its flats lie on
    the slot walls; None: a pressed-in nut in a hex pocket (corners at 30 + 60 k deg, as parts.hexnut)."""
    p0, d = np.asarray(p0, float), np.asarray(d, float)
    shank = P.C(1.45, tuple(p0 + d * (1.4 if head == "flat" else 0.0)), tuple(p0 + d * length))
    if head == "flat":
        hd = P.K(2.85, 1.5, tuple(p0 - d * 0.0), tuple(p0 + d * 1.35))
    else:
        hd = P.C(PAN_HEAD[0], tuple(p0 - d * PAN_HEAD[1]), tuple(p0 - d * 0.0))
    nut = None
    if nut_at is not None:
        c = p0 + d * nut_at
        ax = int(np.argmax(np.abs(d)))
        r = 5.5 / math.sqrt(3.0)
        a0 = 30.0 if slide is None else slide
        pts_ = [(r * math.cos(math.radians(a0 + 60 * k)), r * math.sin(math.radians(a0 + 60 * k))) for k in range(6)]
        plane = {0: "YZ", 1: "XZ", 2: "XY"}[ax]
        nut = cq.Workplane(plane).polyline(pts_).close().extrude(2.4).val()
        off = np.zeros(3)
        off[ax] = -1.2 * (1 if plane != "XZ" else -1)
        nut = nut.translate(cq.Vector(*(c + off)))
    return shank, hd, nut


def head_screws():
    """The plastic screws added on 12-02 night (posts, twist rings, centre-fin pin, shelf, TMC finger, ADXL345)."""
    out = []
    for i in range(len(P.POST_PTS)):
        (fx, fy), (sx, sy), (tx, ty) = P.post_screws(i)
        out.append((f"post {i + 1} foot", screw((fx, fy, P.Z_RIM), (0, 0, 1), 10.0, "flat", 3.0 + 3.9, 0.0)))
        out.append((f"post {i + 1} shoulder", screw((sx, sy, P.LO_Z1), (0, 0, -1), 10.0, "flat", 3.0 + 3.9, 0.0)))
        out.append((f"post {i + 1} head", screw((tx, ty, P.UP_Z1), (0, 0, -1), 10.0, "flat", 3.0 + 3.9, 0.0)))
    for tier in (1, -1):
        zr = P.RING_TOP[tier]
        for a in P.BOSS_A[tier]:
            x, y = P.BOSS_RAD * math.cos(math.radians(a)), P.BOSS_RAD * math.sin(math.radians(a))
            out.append((f"ring {'upper' if tier > 0 else 'lower'} {a:.1f}", screw((x, y, zr - P.RING_T), (0, 0, 1), 10.0, "pan", P.RING_T + 3.8, a)))
    out.append(("centre-fin pin", screw((-8.5, 0, P.CPIN_Z), (1, 0, 0), 20.0, "pan", 17.0 + 1.2)))
    for a in (90, 210, 330):                    # trunnion flange (steel M3 x 12 flat head from outside, nuts inside)
        x, z = 15.0 * math.cos(math.radians(a)), P.ZP + 15.0 * math.sin(math.radians(a))
        sh, _, nut = screw((x, -P.BY + P.WALL_T + 0.05, z), (0, 1, 0), 6.0, "pan", 1.25, 0.0)
        out.append((f"trunnion flange nut {a}", (sh, None, nut)))
    for sx in (-1, 1):                          # 12-03: buck ears (N10); the shelf screws N7 are no longer used
        x = P.BUCK_C[0] + sx * P.BUCK[4] / 2.0
        ztop = P.FLOOR + P.BUCK_PAD + P.BUCK_EAR_T
        out.append((f"buck ear {sx:+d}", screw((x, P.BUCK_C[1], ztop), (0, 0, -1), 10.0, "pan", ztop - (P.FLOOR + 1.19))))
    lx0, ly = P.TMC_LUG
    out.append(("TMC finger", screw((lx0 + 3.5, ly, P.FLOOR + 14.6), (0, 0, -1), 10.0, "pan", 14.6 - 6.4, 90.0)))
    for (hx, hy) in P.ADXL_HOLES:
        out.append((f"ADXL {hx:.1f}", screw((hx, hy, P.FLOOR + P.ADXL_SO + 1.6), (0, 0, -1), 6.0, "pan", P.ADXL_SO + 1.6 + 2.5 - 1.2)))
    for (x, y) in P.cover_wells():              # 12-12: the four lid screws N1 (M3 x 15) through the cover bosses, the lid
        zh = P.Z_TOP + P.COV_SEAT + (PAN_HEAD[0] - 1.7)                          # and the box bosses; head on the 45 deg seat
        out.append((f"N1 lid + cover {x:+.1f},{y:+.1f}", screw((x, y, zh), (0, 0, -1), 15.0, "pan", zh - (P.Z_RIM - 7.8), 0.0)))
    return out


def head_rooms():
    """Bought parts in the head box as boxes (design values; CM4-IO-BASE-A from the Waveshare drawing, 2026-12-02)."""
    F = P.FLOOR
    cx0, cx1, cy0, cy1 = P.CARRIER
    top = F + 9.0 + 1.6
    rooms = [("CM4-IO-BASE-A board", (cx0, cx1, cy0, cy1, F + 9.0, top)),
             ("40-pin header", (cx0 + 6.6, cx0 + 58.7, cy1 - 5.5, cy1 - 0.5, top, top + 8.5)),
             ("CM4 + heat sink (worst case 12.6 mm over the carrier: 3.0 mm stacking, 4 mm parts, pad, 5 mm sink)",
              (cx0 + 7.8, cx0 + 64.2, cy1 - 47.3, cy1 - 7.0, top, top + P.CM4_SINK)),
             ("USB-C (power in)", (cx0 - 2.0, cx0 + 6.0, cy1 - 15.3, cy1 - 6.2, top, top + 3.3)),
             ("USB-C power plug (right-angle, 12-03) + its cable", (-P.BX + P.WALL_T + 0.05, cx0 - 2.0, cy1 - 17.0, cy1 - 4.5, top - 2.0, top + 8.0)),
             ("DSI / CAM0 / CAM1 sockets", (cx0 + 6.6, cx0 + 58.6, cy0 + 0.5, cy0 + 6.0, top, top + 2.5)),
             ("slide switch", (cx0 + 68.6, cx0 + 73.2, cy0, cy0 + 9.0, top, top + 3.5)),
             ("HDMI", (cx0 + 74.7, cx0 + 89.0, cy0 + 0.5, cy0 + 17.5, top, top + 6.5)),
             ("USB-A (to the Pico)", (cx0 + 70.0, cx0 + 90.0, cy1 - 35.8, cy1 - 20.3, top, top + 16.0)),
             ("USB-A angled plug", (cx0 + 90.0, P.BX - P.WALL_T - 0.05, cy1 - 37.0, cy1 - 19.0, top, top + 16.0)),
             ("RJ45", (cx0 + 67.8, cx0 + 89.6, cy1 - 18.4, cy1 - 0.5, top, top + 13.5)),
             ("Pico H board (upside down)", (38.0, 59.0, 5.0, 56.0, F + P.PICO_SO, F + P.PICO_SO + 1.0)),
             ("Pico pins + dupont plugs", (38.0, 59.0, 5.0, 56.0, F + P.PICO_SO + 1.0, F + P.PICO_SO + 1.0 + 2.5 + 14.0)),
             ("Pico micro-USB socket (under the board, between the holes)", (44.75, 52.25, 3.7, 9.3, F + P.PICO_SO - 2.7, F + P.PICO_SO)),
             ("Pico micro-USB plug (over-mould starts 1 mm in front of the socket)", (44.0, 53.0, -16.0, 2.7, F + 0.4, F + P.PICO_SO - 1.4 + 4.0)),
             ("TMC2209 PCB in its seat", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, P.TMC_SEAT[2] + 0.4, P.TMC_SEAT[3] - 0.4, F + 10.0, F + 11.6)),
             # 12-16: no heat sink. Under the upside-down board: the trimmer at the EN/VM end (seller photo: next to the
             # short edge, toward the motor row; the box is drawn larger than the photo shows) and the soldered pin tails
             ("TMC2209 trimmer under the EN/VM end (seller photo, size and place estimated generously)",
              (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[0] + 5.4, P.TMC_SEAT[2] + 2.5, P.TMC_SEAT[2] + 9.0, F + 10.0 - 2.5, F + 10.0)),
             ("TMC2209 soldered pin tails under the motor row", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 58.4, 60.9, F + 10.0 - 2.0, F + 10.0)),
             ("TMC2209 soldered pin tails under the EN row", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 71.1, 73.6, F + 10.0 - 2.0, F + 10.0)),
             ("TMC2209 extra pin + spacer at the VM corner, up (seller photo, estimated)",
              (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[0] + 3.4, 61.0, 65.0, F + 11.6, F + 11.6 + 8.5)),
             ("TMC2209 pin rows + plugs", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 58.4, 61.0, F + 11.6, F + 28.1)),
             ("TMC2209 pin rows + plugs ", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 71.0, 73.6, F + 11.6, F + 28.1)),
             ("ADXL345 board on its standoffs", (P.ADXL_BOARD[0], P.ADXL_BOARD[1], P.ADXL_BOARD[2], P.ADXL_BOARD[3], F + P.ADXL_SO, F + P.ADXL_SO + 1.6)),
             ("ADXL345 pins up + plugs", (P.ADXL_BOARD[0], P.ADXL_BOARD[1], P.ADXL_BOARD[2], P.ADXL_BOARD[2] + 3.4, F + P.ADXL_SO + 1.6, F + P.ADXL_SO + 1.6 + 2.5 + 14.0))]
    for (ya, yb), (sx0, sx1) in zip(P.SPLIT_Y, P.SPLIT_XS):
        rooms.append((f"splitter board y {ya:.1f}..{yb:.1f}", (sx0, sx1, ya, yb, P.SPLIT_Z - P.SPLIT_T / 2, P.SPLIT_Z + P.SPLIT_T / 2)))
    # 12-03 fit re-check: M.2 adapter (broken at 51 mm) and AX210 under the carrier; the adapter tail rests on its post,
    # the AX210 box covers a 2.25..4.2 mm socket and 1 mm more stack than estimated
    u0, v, ln, w = P.M2_U0, P.M2_V, P.M2_LEN, P.M2_W
    ya, yb = cy1 - v - w / 2.0, cy1 - v + w / 2.0
    zt = F + P.M2_POST[4]
    rooms.append(("M.2 adapter (broken at 51 mm), tail on its post", (cx0 + u0 - ln, cx0 + u0, ya, yb, zt, F + 9.0 - 2.25)))
    rooms.append(("AX210 + MHF4 plugs under the adapter", (cx0 + u0 - 42.0, cx0 + u0 - 11.5, ya + 0.25, yb - 0.25, F - 1.3, zt - 2.0 + 1.95)))
    # buck on its pads (seller drawing): body, ears, screw heads, the wires out of the -y side
    bxc, byc = P.BUCK_C
    L, Wb, Hb, Lb, sp = P.BUCK
    zb = F + P.BUCK_PAD
    rooms += [("buck body (46 x 32 x 18)", (bxc - Lb / 2, bxc + Lb / 2, byc - Wb / 2, byc + Wb / 2, zb, zb + Hb)),
              ("buck ears + N10 heads", (bxc - L / 2, bxc + L / 2, byc - 7.0, byc + 7.0, zb, zb + P.BUCK_EAR_T + 2.1)),
              ("buck wires (out of the -y side)", (bxc - 12.0, bxc + 12.0, byc - Wb / 2 - 8.0, byc - Wb / 2, zb, zb + 6.0))]
    return rooms


def fit_checks(W):
    print("C. assembly fit at nod 0 (no glue: twist rings, screws, seats)")
    headn = [n for n in W if n.startswith("H")]
    solids = {n: W[n] for n in headn}
    # 1. no two head parts overlap
    bad = []
    bb = {n: bbox(s) for n, s in solids.items()}
    for i, a in enumerate(headn):
        for b in headn[i + 1:]:
            A, Bb = bb[a], bb[b]
            if A[1] < Bb[0] or Bb[1] < A[0] or A[3] < Bb[2] or Bb[3] < A[2] or A[5] < Bb[4] or Bb[5] < A[4]:
                continue
            v = solids[a].intersect(solids[b]).Volume()
            if v > 0.01:
                bad.append(f"{a} x {b} {v:.2f} mm3")
    ok(not bad, "head parts do not overlap (nod 0)", "none of " + str(len(headn)) + " parts" if not bad else "; ".join(bad[:8]))
    # 2. films touch no printed part, and how close the plates come
    films = {k: film_sheet(k) for k in range(17)}
    bad, dpl = [], 1e9
    for k, f in films.items():
        for n, sld in solids.items():
            v = f.intersect(sld).Volume()
            if v > 1e-4:
                bad.append(f"film {k} x {n} {v:.3f}")
        pl = W["H9_plate_upper"] if k % 2 == 0 else W["H16_plate_lower"]
        if k < 16:
            dpl = min(dpl, f.distance(pl))
    ok(not bad, "films (with tape, 0.25 mm) touch no printed part", f"nearest plate {dpl:.2f} mm (film-side pocket 1.5 mm)"
       if not bad else "; ".join(bad[:8]))
    # 3. fins slide in from above along their axis, film on, past the opened twist ring (upper fins: lower level done)
    ringU, ringL = P.lock_ring(1, opened=True), P.lock_ring(-1, opened=True)
    low_stage = [W[n] for n in ("H16_plate_lower", "H7_column", "H8_rail_1", "H8_rail_2", "H2_box_lid", "H11_column_sleeve",
                                "H12_rail_buttress", "H13_post_1", "H13_post_2", "H13_post_3")] + [ringL]
    up_stage = [W[n] for n in ("H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2",
                               "H13_post_1", "H13_post_2", "H13_post_3", "H18_lock_ring_lower", "H10_fin_16")] + [ringU] + \
        [W[f"H10_fin_{k:02d}"] for k in range(1, 16, 2)]
    worst = []
    for k in range(16):
        body = W[f"H10_fin_{k:02d}"].fuse(films[k])
        ax = fin_axis(k)
        stage = up_stage if k % 2 == 0 else low_stage
        hit = 0.0
        for dmm in np.arange(2.0, 42.0, 4.0):
            mv = body.translate(cq.Vector(*(ax * dmm)))
            hit += sum(mv.intersect(o).Volume() for o in stage)
        worst.append(hit)
    ok(max(worst) < 0.01, "fins slide in from above along their axis (film on, ring open)",
       f"swept 2..38 mm, overlap {max(worst):.3f} mm3 (upper fins after the lower level and the centre strip)")
    # 4. twist rings turn from open to locked without touching a fin (pegs slide into the tangential holes)
    hit = 0.0
    for tier in (1, -1):
        rr = P.lock_ring(tier)
        fins = [W[f"H10_fin_{k:02d}"].fuse(films[k]) for k in (range(0, 16, 2) if tier > 0 else range(1, 16, 2))]
        for i in range(0, 9):
            ang = (1.0 if tier > 0 else -1.0) * P.TWIST * i / 8.0
            r = P.rotz(rr, ang)
            hit += sum(r.intersect(f).Volume() for f in fins)
    ok(hit < 0.01, "twist rings turn from open to locked clear of the fins", f"{P.TWIST:.2f} deg ({P.TWIST_MM:.1f} mm at r {P.LOCK_U}), "
       f"9 steps, overlap {hit:.3f} mm3")
    # 5. screws: shank through continuous holes, head and nut clear of the other parts
    # (12-13: once with the 5.5 x 2.1 mm pan head and once with 6.0 x 2.4 mm; the size of the bought nylon heads is not known)
    global PAN_HEAD
    bad = []
    allh = list(solids.values())
    for PAN_HEAD in ((2.75, 2.1), PAN_BIG):
        for name, (shank, hd, nut) in head_screws():
            for piece, what in ((shank, "shank"), (hd, "head"), (nut, "nut")):
                if piece is None:
                    continue
                v = sum(piece.intersect(o).Volume() for o in allh)
                if v > 0.05:
                    bad.append(f"{name} {what} {v:.2f} mm3 (pan head {2 * PAN_HEAD[0]:.1f} x {PAN_HEAD[1]:.1f})")
    PAN_HEAD = (2.75, 2.1)
    ok(not bad, "plastic screws: holes continuous, heads and nuts seated", f"{len(head_screws())} screws (posts 9, rings 6, pin 1, "
       f"trunnion nuts 3, buck 2, finger 1, ADXL 2, lid + cover 4); slid-in nuts with their flats on the slot walls; pan heads tried "
       f"as 5.5 x 2.1 mm and as {2 * PAN_BIG[0]:.1f} x {PAN_BIG[1]:.1f} mm" if not bad else "; ".join(bad[:12]))
    # 6. bought parts in the head box (design values; CM4-IO-BASE-A from the Waveshare drawing, 2026-12-02)
    F = P.FLOOR
    cx0, cx1, cy0, cy1 = P.CARRIER
    rooms = head_rooms()
    hs = [W[n] for n in ("H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H20_tmc_finger", "H7_column", "H4_hub_right", "H5_trunnion_left")]
    shelf = W["H3_sp16t_bridge"]
    bad = []
    for name, b in rooms:
        r = P.B(*b)
        v = sum(r.intersect(o).Volume() for o in hs)
        if v > 0.01:
            bad.append(f"{name} {v:.2f} mm3")
    # the carrier underside (M.2 adapter + AX210) keeps 9 mm free except the four standoffs
    under = P.B(cx0 + 0.5, cx1 - 0.5, cy0 + 0.5, cy1 - 0.5, F + 0.01, F + 8.99)
    so = P.U(*[P.C(3.0, (x, y, F - 0.1), (x, y, F + 9.0)) for (x, y) in P.CARRIER_HOLES],
             P.B(*P.M2_POST[:4], F - 0.1, F + P.M2_POST[4]))                # 12-03: the adapter tail post is meant to be there
    v = under.intersect(W["H1_box_tray"]).Volume() - under.intersect(so).Volume()
    if v > 0.01:
        bad.append(f"carrier underside {v:.2f} mm3")
    ok(not bad, "bought parts in the head box find their room", f"{len(rooms) + 1} rooms (CM4-IO-BASE-A per the Waveshare drawing, "
       f"angled USB-C and USB-A plugs, Pico H, TMC2209 with its trimmer and pin tails, ADXL345, splitters)" if not bad else "; ".join(bad))
    # 12-16: the TMC2209 board rests on the two ribs only (0.05 mm under the board: rib tops, nothing at the ends)
    tx0, tx1, ty0, ty1 = P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, P.TMC_SEAT[2] + 0.4, P.TMC_SEAT[3] - 0.4
    under_b = P.B(tx0, tx1, ty0, ty1, F + 9.95, F + 10.0).intersect(W["H1_box_tray"])
    a_rib = under_b.Volume() / 0.05
    bb_r = bbox(under_b) if a_rib > 0 else (0, 0, 0, 0, 0, 0)
    ok(a_rib > 15.0 and bb_r[0] > tx0 + 5.0 and bb_r[1] < tx1 - 5.0, "TMC2209 board rests on the two ribs (ends free for the trimmer)",
       f"contact {a_rib:.1f} mm2 at x {bb_r[0]:.1f}..{bb_r[1]:.1f} (board x {tx0:.1f}..{tx1:.1f}), y {bb_r[2]:.1f}..{bb_r[3]:.1f}")
    gap_plug = (P.BX - P.WALL_T) - (cx1 + 5.0)
    ok(gap_plug >= 13.0 and (cx0 - 2.0) - (-P.BX + P.WALL_T) >= 22.0, "room for the plugs at both carrier ends",
       f"USB-A face to the wall {gap_plug:.1f} mm (angled plug about 12 mm), USB-C face to the wall "
       f"{(cx0 - 2.0) - (-P.BX + P.WALL_T):.1f} mm (right-angle power plug about 13 mm, cable to the side)")
    # 7. the SP16T shelf goes in: lowered 3.5 mm toward +x (clear of the lips, the RJ45 and the USB-A ports), then slid
    # under the lips. The lips sit 0.3 mm over the plate; lifted 0.4 mm the plate must meet at least 10 mm2 of lip.
    tray = W["H1_box_tray"]
    cm4 = [P.B(*b) for (n, b) in rooms if n.startswith(("RJ45", "USB-A", "HDMI", "slide switch"))]
    hit = 0.0
    for dz in (20.0, 10.0, 4.0, 1.0, 0.0):
        mv = shelf.translate(cq.Vector(3.5, 0, dz))
        hit += mv.intersect(tray).Volume() + sum(mv.intersect(r).Volume() for r in cm4)
    for dx in (3.0, 2.0, 1.0, 0.0):
        mv = shelf.translate(cq.Vector(dx, 0, 0))
        hit += mv.intersect(tray).Volume() + sum(mv.intersect(r).Volume() for r in cm4)
    lipu = tray.intersect(P.B(P.SH_X[0], P.SH_X[0] + 3.5, -80, 80, P.SH_Z1 + 0.05, P.SH_Z1 + 3.0))
    over = shelf.translate(cq.Vector(0, 0, 0.4)).intersect(lipu).Volume()
    ok(hit < 0.01 and over >= 1.0, "SP16T shelf goes in under the lips (the lid then holds its +x end)", f"path overlap {hit:.3f} mm3 (tray and "
       f"CM4 ports); lifted 0.4 mm it meets {over / 0.1:.0f} mm2 of lip (gap 0.3 mm)")
    rf_checks(W, rooms)
    rf_lengths()
    # 12-03: the lid holds the shelf (two pillars 0.2 mm over the plate) and the plate is there under each pillar
    lid = W["H2_box_lid"]
    gaps, under_ = [], []
    for (x, y) in P.SHELF_SCREWS:
        pin = lid.intersect(P.C(P.LID_PIN_R + 0.5, (x, y, P.SH_Z1 - 1.0), (x, y, P.SH_Z1 + 3.0)))
        gaps.append(bbox(pin)[4] - P.SH_Z1)
        ring = P.D(P.C(P.LID_PIN_R, (x, y, P.SH_Z1 - 0.5), (x, y, P.SH_Z1)), P.C(1.7, (x, y, P.SH_Z1 - 1), (x, y, P.SH_Z1 + 1)))
        under_.append(shelf.intersect(ring).Volume() / ring.Volume())
    ok(all(0.1 <= g <= 0.3 for g in gaps) and min(under_) > 0.8, "lid pillars hold the SP16T shelf (no N7 screws)",
       f"pillar ends {', '.join(f'{g:.2f}' for g in gaps)} mm over the plate; plate under the pillars {min(under_) * 100:.0f} %")
    layer_checks(W)


def _layers_inside(z0, z1, h=0.2):
    """How many printed layers (height h, sampled at mid height as a slicer does) lie inside the print-z range z0..z1."""
    z0, z1 = min(z0, z1), max(z0, z1)
    return sum(1 for k in range(int(z1 / h) + 2) if z0 - 1e-9 < (k + 0.5) * h < z1 + 1e-9)


def layer_checks(W):
    """12-15 (print fixes GC-12, GC-07, MECH-03, GC-10): fit gaps that are made by 0.2 mm layers. A face that does
    not lie on a layer boundary moves by up to half a layer in the print, so these are placed on the grid."""
    on_grid = lambda z: abs(z / 0.2 - round(z / 0.2)) < 1e-6        # noqa: E731
    # splitter guide groove in the lid (printed upside down: print z = Z_TOP - z)
    g0, g1 = P.Z_TOP - (P.SPLIT_Z + P.SPLIT_G), P.Z_TOP - (P.SPLIT_Z - P.SPLIT_G)
    n = _layers_inside(g0, g1)
    lid = W["H2_box_lid"]
    (ya, yb) = P.SPLIT_Y[0]
    jaw = lid.intersect(P.B(P.SPLIT_XS[0][0] - 10.0, P.SPLIT_XS[0][1] + 10.0, ya - 2.5, ya + 2.0, P.SPLIT_Z - 4.0, P.SPLIT_Z + 4.0))
    hang = 0.0                                                      # widest flat face that looks down in the print (= up in the world)
    for f in jaw.Faces():
        nrm = f.normalAt()
        if nrm.z > 0.999 and abs(f.Center().z - (P.SPLIT_Z - P.SPLIT_G)) < 0.01:
            fb = f.BoundingBox()
            hang = max(hang, fb.ymax - fb.ymin)
    ok(on_grid(g0) and on_grid(g1) and n * 0.2 >= P.SPLIT_T + 0.4 and hang <= 1.05, "splitter guide groove on the 0.2 mm layers (lid upside down)",
       f"groove print z {g0:.1f}..{g1:.1f} = {n} layers = {n * 0.2:.1f} mm for the {P.SPLIT_T} mm board; the jaw hangs {hang:.2f} mm flat "
       f"(45 deg fillet {P.SPLIT_FILLET} mm in the corner; it hung 1.9 mm)")
    # snap edge of the shelf clips over the SP16T board (shelf printed as it lies: print z = z - SH_Z0)
    zt = P.SP_Z0 + 1.6
    e0 = zt + P.CLIP_GAP - P.SH_Z0
    ok(on_grid(e0) and P.CLIP_GAP >= 0.2, "SP16T clips: snap edge on a layer boundary over the board",
       f"underside of the edge at print z {e0:.1f}, {P.CLIP_GAP:.1f} mm over the top of a 1.6 mm board (was 0.05 mm: one layer lower "
       f"it pressed on the board)")
    # clip groove of the trunnion (printed flange down: print z = -BY - y) against the clip H6
    g0, g1 = -P.BY - P.CLIP_GROOVE[0], -P.BY - P.CLIP_GROOVE[1]
    n = _layers_inside(g0, g1)
    clip_t = W["H6_trunnion_clip"].intersect(P.B(9.5, 10.5, -100.0, -80.0, P.ZP - 0.5, P.ZP + 0.5)).Volume()   # thickness through a 1 x 1 mm column
    ok(n * 0.2 >= clip_t + 0.2 - 1e-6, "clip groove of the trunnion as printed against the clip H6",
       f"groove y {P.CLIP_GROOVE[0]}..{P.CLIP_GROOVE[1]} = print z {g0:.2f}..{g1:.2f} = {n} layers = {n * 0.2:.1f} mm, clip {clip_t:.1f} mm "
       f"({(n * 0.2 - clip_t) / 2.0:.2f} mm each side; it printed 1.6 mm wide, no gap)")

def _chain(p0, u, pieces):
    """Cylinders (u0, u1, r) along the unit vector u from p0 (the jack's root at the board edge)."""
    p0, u = np.asarray(p0, float), np.asarray(u, float)
    return [P.C(r, tuple(p0 + u * u0), tuple(p0 + u * u1)) for (u0, u1, r) in pieces]


def _ra_housing(p0, u, h, at=7.5, length=10.0, half=3.5):
    """Body of a right-angle SMA plug: from the plug axis at u = at, 'length' along the unit vector h, 2 x half wide."""
    p0, u, h = np.asarray(p0, float), np.asarray(u, float), np.asarray(h, float)
    c0 = p0 + u * at
    c1 = c0 + h * length
    lo = np.minimum(c0, c1) - half * (1 - np.abs(h))
    hi = np.maximum(c0, c1) + half * (1 - np.abs(h))
    return P.B(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])


def rf_parts():
    """12-03: the RF parts in the head box as solids (bought parts, design values from the seller photos):
    SP16T board + 17 SMA jacks, 16 SMA-U.FL adapters with their U.FL plugs, the 6 dB attenuator + right-angle jumper plug
    on the common port, the dupont plugs on the control header, the jacks of the two splitters with the reference
    adapter (W1 sum) and the right-angle jumper plugs (W1 and W2 splits, W2 sum)."""
    out = []
    jack, hx, back, ufl = P.SMA_JACK, P.SMA_ADP_HEX, P.SMA_ADP_BACK, P.SMA_UFL
    cable = (ufl[1], ufl[1] + 2.0, 1.2)
    out.append(("SP16T board", P.B(P.SP_X[0], P.SP_X[1], -P.SP_Y, P.SP_Y, P.SP_Z0, P.SP_Z0 + 1.6)))
    ports = [((P.SP_X[0], y, P.SP_ZM), (-1, 0, 0)) for y in P.SP_PORTS_B]
    ports += [((x, sg * P.SP_Y, P.SP_ZM), (0, sg, 0)) for x in P.SP_PORTS_S for sg in (-1, 1)]
    for p0, u in ports:
        out.append((f"SP16T port at {p0[0]:.0f},{p0[1]:.0f} + adapter + U.FL plug", P.U(*_chain(p0, u, [jack, hx, back, ufl, cable]))))
    pc, uc = (P.SP_X[1], 0.0, P.SP_ZM), (1, 0, 0)
    # 12-12: the J3 plug lies toward -y (it pointed up: its cable then left 8 mm under the lid, a 7 mm bend for RG316)
    out.append(("SP16T common + 6 dB attenuator 1 + right-angle plug (J3)", P.U(*_chain(pc, uc, [jack, P.ATT_HEX, P.ATT_BODY, P.RA_PLUG]),
                                                                       _ra_housing(pc, uc, (0, -1, 0), at=P.RA_AT, length=11.0))))
    top = P.SP_Z0 + 1.6
    out.append(("dupont plugs on the SP16T header + 3 mm to bend the wires", P.B(P.SP_HDR_X - 2.6, P.SP_HDR_X + 2.6, -10.3, 10.3, top, top + 16.5 + 3.0)))
    (w1a, w1b), (w2a, w2b) = P.SPLIT_Y
    (x10, x11), (x20, x21) = P.SPLIT_XS
    z = P.SPLIT_Z
    ra = (3.5, 11.5, 4.6)
    out.append(("W1 sum + reference adapter + U.FL plug", P.U(*_chain((x11, (w1a + w1b) / 2, z), (1, 0, 0), [jack, hx, back, ufl, cable]))))
    # 12-03: the W1 split plugs turn toward -y (J1 and J2 run toward W2 and the pigtail holder). 12-12: the W2 plug of J2
    # (the port nearer to W1) turns toward +y, so that J2 runs straight in and needs no U-turn
    for (x0, y, h) in ((x10, w1a + 9.0, (0, -1, 0)), (x10, w1b - 9.0, (0, -1, 0)), (x20, w2b - 9.0, (0, 1, 0)), (x20, w2a + 9.0, (0, -1, 0))):
        p0 = (x0, y, z)
        out.append((f"splitter port x {x0 - 9.5:.0f} y {y:.1f} + right-angle plug", P.U(*_chain(p0, (-1, 0, 0), [jack, ra]),
                                                                                     _ra_housing(p0, (-1, 0, 0), h))))
    p0 = (x21, (w2a + w2b) / 2, z)
    out.append(("W2 sum + 6 dB attenuator 2 + right-angle plug (J4)", P.U(*_chain(p0, (1, 0, 0), [jack, P.ATT_HEX, P.ATT_BODY, P.RA_PLUG]),
                                                                       _ra_housing(p0, (1, 0, 0), (0, -1, 0), at=P.RA_AT, length=11.0))))
    # 12-03: the two pigtail ends in their holder (SMA-K bulkhead: hex body 8 mm, crimp, 10 mm thread, nut on the 3 mm top)
    F = P.FLOOR
    gt = P.PIG_BLOCK[4]
    for name, yb in zip(("A", "B"), P.PIG_Y):
        x = P.PIG_X
        body = P.U(P.B(x - 4.62, x + 4.62, yb - 4.0, yb + 4.0, F + gt - 6.0, F + gt - 3.0),
                   P.C(2.0, (x, yb, F + 3.0), (x, yb, F + gt - 6.0)),
                   P.C(0.6, (x, yb, F + 2.4), (x + 10.0, yb, F + 2.4)),
                   P.C(3.15, (x, yb, F + gt - 3.0), (x, yb, F + gt + 7.0)))
        nut = P.C(4.6, (x, yb, F + gt + 0.01), (x, yb, F + gt + 2.5))
        plug = P.U(P.C(4.6, (x, yb, F + gt + 2.6), (x, yb, F + gt + 9.0)),
                   _ra_housing((x, yb, F + gt - 2.5), (0, 0, 1), (1, 0, 0), at=8.5 + 2.5, length=10.0))
        out.append((f"pigtail {name} end in the holder + nut + right-angle plug ({'J1' if name == 'A' else 'J4'})", P.U(body, nut, plug)))
    return out


def rf_lengths():
    """12-03: cable lengths (calculated, routes as polylines round the parts; mm). Pigtails 10 cm: about 77 mm of cable
    between the MHF4 plug and the SMA body. RG316 jumpers: cable = nominal length - 2 x 12 mm of right-angle plug."""
    F = P.FLOOR
    (w1a, w1b), (w2a, w2b) = P.SPLIT_Y
    (x10, x11), (x20, x21) = P.SPLIT_XS
    z = P.SPLIT_Z
    ex = lambda x0, y: (x0 - 7.5, y - 10.0, z)                   # exit of a right-angle plug turned to -y
    w1p = [ex(x10, w1a + 9.0), ex(x10, w1b - 9.0)]
    w2p = [(x20 - 7.5, w2b - 9.0 + 10.0, z), ex(x20, w2a + 9.0)]   # 12-12: the J2 plug on W2 points to +y
    att1 = (P.SP_X[1] + P.RA_AT, -11.0, P.SP_ZM)
    att2 = (x21 + P.RA_AT, (w2a + w2b) / 2 - 11.0, z)
    hold = [(P.PIG_X + 10.0, yb, F + P.PIG_BLOCK[4] + 8.5) for yb in P.PIG_Y]
    cx0, cy1 = P.CARRIER[0], P.CARRIER[3]
    mhf = [(cx0 + P.M2_U0 - 41.0, cy1 - P.M2_V + s * 4.5, F + 1.5) for s in (1, -1)]
    routes = {
        "J1 W1 split -> pigtail A (RA-RA 15 cm)": (150.0, [w1p[0], (-40.0, -12.0, z - 2.0), (-40.5, -40.0, z - 6.0), (-41.0, P.PIG_Y[0], hold[0][2]), hold[0]]),
        "J2 W1 split -> W2 split (RA-RA 15 cm)": (150.0, [w1p[1], (-41.0, 10.0, z), w2p[0]]),
        "J3 attenuator 1 -> W2 split (RA-RA 20 cm)": (200.0, [att1, (40.0, -12.0, z - 2.0), (0.0, -30.0, z - 6.0), (-38.0, -60.0, z - 6.0), (-50.0, -60.0, z - 2.0), w2p[1]]),
        "J4 attenuator 2 -> pigtail B (RA-RA 20 cm)": (200.0, [att2, (52.0, -62.0, z - 4.0), (0.0, -66.0, z - 8.0), (-40.0, -70.0, hold[1][2] + 6.0), hold[1]]),
        "pigtail A, AX210 -> holder (10 cm)": (77.0 + 24.0, [mhf[0], (-30.0, -50.0, F + 1.5), (-44.0, P.PIG_Y[0], F + 2.4), (P.PIG_X, P.PIG_Y[0], F + 4.0)]),
        "pigtail B, AX210 -> holder (10 cm)": (77.0 + 24.0, [mhf[1], (-30.0, -52.0, F + 1.5), (-44.0, P.PIG_Y[1], F + 2.4), (P.PIG_X, P.PIG_Y[1], F + 4.0)]),
    }
    res = []
    for k, (nominal, pts_) in routes.items():
        p = np.asarray(pts_, float)
        L = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum()) * 1.1     # +10 % for the bends
        res.append((k, nominal - 24.0, L))
    worst = min(c - L for (k, c, L) in res)
    ok(worst >= 10.0, "RF cable lengths reach (routes x 1.1)", "; ".join(f"{k}: need {L:.0f} of {c:.0f}" for (k, c, L) in res))
    # 12-12: RG316 bend radius (data sheets: 15 mm fixed, 25 mm if flexed often). The cables themselves are not drawn in
    # CAD. What can be said from the plug places: (1) no plug may send its cable straight at a wall closer than the
    # bend radius; (2) a jumper between two plugs that face each other has to store its spare length in one bulge
    # (four arcs of radius R: span = 4 R sin a, length = 4 R a).
    def bulge(span, length):
        lo, hi = 1e-3, math.pi - 1e-3
        for _ in range(60):
            mid = (lo + hi) / 2.0
            lo, hi = (mid, hi) if math.sin(mid) / mid > span / length else (lo, mid)
        return length / (4.0 * lo)
    j2 = bulge(abs(w1p[1][1] - w2p[0][1]), 150.0 - 24.0)                 # W1 plug toward -y, W2 plug toward +y
    walls = {"J3 at attenuator 1 (toward -y)": abs(att1[1] - (-P.BY + P.WALL_T)),
             "J4 at attenuator 2 (toward -y)": abs(att2[1] - (-P.BY + P.WALL_T)),
             "J1 at W1 (toward -y)": abs(w1p[0][1] - (-P.BY + P.WALL_T))}
    near = min(walls, key=walls.get)
    ok(j2 >= 15.0 and walls[near] >= 15.0 + 1.3, "RG316 jumpers: room for the 15 mm bend radius (the cables are not drawn in CAD)",
       f"cable exits to the wall they point at: " + ", ".join(f"{k} {v:.0f} mm" for k, v in walls.items()) +
       f"; J2 (15 cm) between plugs that face each other stores its spare length in a bulge of about R {j2:.0f} mm. "
       f"Turn the W2 plug of J2 toward W1, never fold a jumper", warn=True)
    return res


def rf_checks(W, rooms):
    """12-03: the RF parts must not touch the printed head parts (box walls and lid included) or another bought part."""
    printed = [W[n] for n in ("H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H7_column", "H20_tmc_finger", "H4_hub_right",
                              "H5_trunnion_left")]
    rp = rf_parts()
    others = [(n, P.B(*b)) for (n, b) in rooms]
    bad, near = [], 1e9
    for name, sol in rp:
        v = sum(sol.intersect(o).Volume() for o in printed)
        if v > 0.01:
            bad.append(f"{name} x printed {v:.2f} mm3")
        for (n2, o) in others:
            if name.startswith("splitter") or name.startswith("W"):
                if n2.startswith("splitter board"):
                    continue                                    # its own board
            v = sol.intersect(o).Volume()
            if v > 0.01:
                bad.append(f"{name} x {n2} {v:.2f} mm3")
    for i, (n1, s1) in enumerate(rp):
        for n2, s2 in rp[i + 1:]:
            v = s1.intersect(s2).Volume()
            if v > 0.01 and not (n1 == "SP16T board" and n2.startswith("SP16T")) and not (n1 == "SP16T board" and n2.startswith("dupont")):
                bad.append(f"{n1} x {n2} {v:.2f} mm3")
    wall = min(W["H1_box_tray"].distance(sol) for (n, sol) in rp if "attenuator" in n or "port at" in n)
    ok(not bad, "RF parts in the head box (SP16T with 16 adapters, attenuator + right-angle plug, splitter plugs, header plugs)",
       f"{len(rp)} pieces clear of the printed parts and of each other; nearest SP16T connector to the box {wall:.1f} mm"
       if not bad else "; ".join(bad[:10]))

def _free_section(axis, at, box, solids, th=0.02):
    """Free cross-section (mm2) and its bounding box: a slab of the box, th thick along the axis at 'at', minus the solids."""
    b = list(box)
    i = {"x": 0, "y": 2, "z": 4}[axis]
    b[i], b[i + 1] = at - th / 2.0, at + th / 2.0
    slab = P.B(*b)
    for o in solids:
        slab = slab.cut(o)
    return slab.Volume() / th, bbox(slab)


def _turn_corner(a, b, t):
    """Longest rigid bar of thickness t that turns the corner from a passage a wide into a passage b wide."""
    return min(a / math.cos(q) + b / math.sin(q) - t / (math.sin(q) * math.cos(q)) for q in (math.radians(d / 4.0) for d in range(20, 341)))


# the 6 wires that cross the trunnion, each counted as a square of its outer diameter:
# P2, P3 (22 AWG silicone, 1.7 mm), motor x 4 (1.3 mm)
WIRES_MM2 = 2 * 1.7 ** 2 + 4 * 1.3 ** 2
WIRES_NEED = math.ceil(WIRES_MM2 / 0.40)  # 32 mm2: every part of the path is given 1 / 0.40 times the wires (fill 40 %)
BUNDLE = (4.0, 4.0)                      # the 6 wires as one bundle (12-02: 4 mm round), taken as a 4 x 4 mm square
MOTOR_PLUG = (13.9, 4.5, 6.0)            # 6-pin housing of the motor cable (JST PH series value, not confirmed for this motor)


def wire_path_checks(W):
    """12-15: the wires between the head and the base. Path: bore of the hollow trunnion, slot in its wall (turns with
    the head), groove under the left bearing, horizontal run in the fairing, drop hole through the deck into the front
    strip of the tray. The cover B8 closes the open face with 1.5 mm plugs; the wires lie behind them."""
    b2, b8, h5, h6 = W["B2_deck_towers"], W["B8_groove_cover"], W["H5_trunnion_left"], W["H6_trunnion_clip"]
    need = WIRES_NEED
    yp = P.TOWER_L_Y0 + P.B8_PLUG                                  # inner face of the cover plugs
    yi = (yp, P.TOWER_L_Y1 - 0.01)                                 # behind the plugs, inside the left tower
    rz0, rz1 = P.WIRE_RUN_Z
    xm = (P.WIRE_DROP_X[0] + P.WIRE_DROP_X[1]) / 2.0
    parts = [("groove under the bearing", "z", (P.ZP - 14.0 + rz1) / 2.0, (-12.0, 12.0) + yi + (0, 0), (b2, b8)),
             ("horizontal run", "x", (P.TOWER_GROOVE_X + P.WIRE_DROP_X[0]) / 2.0, (0, 0) + yi + (rz0 - 6.0, rz1 + 12.0), (b2, b8)),
             ("drop to the deck", "z", (rz0 + P.DECK_Z1) / 2.0, (xm - 10.0, xm + 10.0) + yi + (0, 0), (b2, b8)),
             ("hole through the deck plate (no plug there)", "z", (P.DECK_Z0 + P.DECK_Z1) / 2.0,
              (xm - 10.0, xm + 10.0, P.TOWER_L_Y0 - 2.0, P.TOWER_L_Y1 - 0.01, 0, 0), (b2, b8))]
    disc = P.C(8.9, (0, -82.01, P.ZP), (0, -81.99, P.ZP)).cut(h5)   # bore of the trunnion, between the box wall and the slot
    bore = 2.0 * math.sqrt(disc.Volume() / 0.02 / math.pi)
    res = [("bore of the trunnion", disc.Volume() / 0.02, bore, bore)]
    for name, axis, at, box, solids in parts:
        a, b = _free_section(axis, at, box, solids)
        sides = sorted(v for v in (b[1] - b[0], b[3] - b[2], b[5] - b[4]) if v > 0.1)
        res.append((name, a, sides[0], sides[1]))
    worst = min(res, key=lambda r: r[1])
    ok(all(r[1] >= need and r[2] >= 5.0 for r in res), f"wire path: free cross-section for the 6 wires ({WIRES_MM2:.1f} mm2 as squares, fill 40 %)",
       "; ".join(f"{n} {a:.1f} mm2 ({s0:.1f} x {s1:.1f})" for (n, a, s0, s1) in res) + f"; need {need} mm2 and 5 mm on the narrow "
       f"side, behind the {P.B8_PLUG} mm plugs of B8; smallest: {worst[0]}")
    # The slot in the trunnion wall is a short window (2.75 mm of wall), and it turns with the head while the groove
    # under it does not. Its free area is taken straight down: the part of the plan (x, y) where a vertical line from
    # the axis into the groove meets nothing (the horizontal sections every 0.25 mm, laid over each other), behind the
    # cover plug. The hard check is the 12-02 one: the 6 wires as a 4 mm bundle go straight down from the bore into the
    # groove at nod 0 and at both end stops, touching neither the trunnion, the tower nor the cover.
    local = P.B(-14.0, 14.0, P.TOWER_L_Y0 - 3.0, P.TOWER_L_Y1 + 3.0, P.ZP - 20.0, P.ZP + 12.0)
    b2l, b8l = b2.intersect(local), b8.intersect(local)
    slot, fits = {}, {}
    yc = (P.WIRE_SLOT_Y[0] + yp) / 2.0
    for deg in (0, int(P.NOD_MAX), -int(P.NOD_MAX)):
        tr = nod(h5, deg).intersect(local)
        down = P.B(-P.TOWER_GROOVE_X - 0.3, P.TOWER_GROOVE_X + 0.3, yp, P.GROOVE_Y1, -0.5, 0.5)       # the plan, as a 1 mm plate
        for k in range(49):
            z = P.ZP - 0.25 * k
            for o in (tr, b2l, b8l):
                sect = o.intersect(P.B(-12.0, 12.0, yp - 1.0, P.GROOVE_Y1 + 1.0, z - 0.005, z + 0.005))
                for sol in sect.Solids():                # each piece of the section as a prism through the plate
                    if sol.Volume() < 1e-6:
                        continue
                    f = max(sol.Faces(), key=lambda f_: abs(f_.normalAt().z) * f_.Area())
                    prism = cq.Solid.extrudeLinear(f, cq.Vector(0, 0, 3.0))
                    down = down.cut(prism.translate(cq.Vector(0, 0, -bbox(prism)[4] - 1.5)))
        slot[deg] = down.Volume() / 1.0
        free = []
        for i in range(-45, 46):
            x = i / 10.0
            probe = P.B(x - BUNDLE[0] / 2.0, x + BUNDLE[0] / 2.0, yc - BUNDLE[1] / 2.0, yc + BUNDLE[1] / 2.0, P.ZP - 16.0, P.ZP - 4.0)
            if tr.intersect(probe).Volume() < 0.01 and b2l.intersect(probe).Volume() < 0.01 and b8l.intersect(probe).Volume() < 0.01:
                free.append(x)
        fits[deg] = free
    ok(all(fits.values()), "6 wires from the hollow trunnion into the tower groove at nod 0 and at both end stops",
       f"slot +-{P.WIRE_SLOT:.0f} deg (+-{P.WIRE_SLOT_TOP:.0f} at the outer end), groove x +-{P.TOWER_GROOVE_X}; a {BUNDLE[0]} x {BUNDLE[1]} mm "
       f"bundle goes straight down with its centre at " + ", ".join(
           f"{d:+d} deg x {min(f):.1f}..{max(f):.1f}" if f else f"{d:+d} deg nowhere" for d, f in fits.items()))
    play = min((max(f) - min(f)) if f else -1.0 for f in fits.values())
    ok(min(slot.values()) >= need and play >= 1.0, "wire slot in the trunnion wall: free area for the 6 wires (short window, turns with the head)",
       "straight down from the bore into the groove: " +
       ", ".join(f"{a:.1f} mm2 at {d:+d} deg (fill {100.0 * WIRES_MM2 / a:.0f} %)" for d, a in slot.items()) +
       f"; rule {need} mm2 (groove {2 * P.TOWER_GROOVE_X:.0f} x {P.GROOVE_Y1 - yp:.1f} mm behind the plug). "
       f"The bundle has {play:.1f} mm of side play at the end stops. At the first assembly nod the head by "
       f"hand to both stops with all wires in and see that the slot edge does not squeeze them", warn=True)
    # plugs that have to pass (cover B8 off: the groove, the run and the drop are open at the face, wires are laid in)
    win = (bore * math.sin(math.radians(P.WIRE_SLOT)), abs(P.WIRE_SLOT_Y[2] - P.WIRE_SLOT_Y[0]))     # slot window at the bore surface
    hole = (res[4][3], res[4][2])
    turn_m = _turn_corner(bore, win[1], MOTOR_PLUG[1])
    ok(math.hypot(MOTOR_PLUG[2], MOTOR_PLUG[1]) < bore - 1.0 and MOTOR_PLUG[2] <= win[0] - 1.0 and turn_m >= MOTOR_PLUG[0] + 1.0
       and MOTOR_PLUG[2] <= hole[0] - 1.0 and MOTOR_PLUG[1] <= hole[1] - 1.0,
       "motor plug passes the bore, the slot and the deck hole lengthwise",
       f"bore dia {bore:.1f} mm, slot window {win[0]:.1f} x {win[1]:.1f} mm, deck hole {hole[0]:.1f} x {hole[1]:.1f} mm; motor plug "
       f"{MOTOR_PLUG[0]} x {MOTOR_PLUG[1]} x {MOTOR_PLUG[2]:.0f} mm with its long side along the path: up to {turn_m:.1f} mm turns "
       f"(plug size is a series value: measure on arrival)", warn=True)
    # groove cover B8: its plugs press into the groove (ribs only), it keeps clear of the trunnion at every nod and its
    # tongue stands in the opening of the clip H6, so the clip does not turn with the head
    v_ribs = b8.intersect(b2).Volume()
    d_tr, v_tr = 1e9, 0.0
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10):
        tr = nod(h5, deg).intersect(local)
        v_tr += b8l.intersect(tr).Volume()
        d_tr = min(d_tr, b8l.distance(tr))
    d_clip = b8.distance(h6)
    gx = P.TOWER_GROOVE_X
    plug = bbox(b8.intersect(P.B(-gx, gx, P.TOWER_L_Y0 + 0.5, P.TOWER_L_Y0 + P.B8_PLUG + 1.0, -129.5, -128.5)))    # between the ribs
    ok(v_tr < 0.01 and d_tr >= 0.5 and 0.5 <= d_clip <= 1.0 and 1.0 <= v_ribs <= 12.0 and abs((plug[1] - plug[0]) - (2 * gx - 0.2)) < 0.01
       and abs(plug[3] - (P.TOWER_L_Y0 + P.B8_PLUG)) < 0.01,
       "groove cover B8: presses into the groove, clear of the trunnion, keyed in the clip opening",
       f"plug {plug[1] - plug[0]:.1f} mm wide in the {2 * gx:.0f} mm groove, {P.B8_PLUG} mm deep, crush ribs overlap {v_ribs:.1f} mm3; "
       f"trunnion at nod -40..+40: overlap {v_tr:.3f} mm3, nearest {d_tr:.2f} mm (the old cover ended inside the shaft: 16.8 mm3); "
       f"tongue x +-{P.B8_TONGUE_X} in the clip opening x +-6.75: {d_clip:.2f} mm")


def base_fix_checks(W, zf):
    """12-15: print fixes of the base that change a fit (GC-06 battery door, GC-04 wall-bracket pegs)."""
    tray, deck, door, wb = W["B1_plinth_tray"], W["B2_deck_towers"], W["B4_battery_door"], W["W1_wall_bracket"]
    over = tray.intersect(P.B(-38.0, 38.0, P.PL_Y0 - 0.5, P.PL_Y0 + P.PL_WALL + 0.5, P.DECK_Z0 - 3.0, P.DECK_Z0 + 1.0)).Volume()
    bar = bbox(door.intersect(P.B(-20.0, 20.0, P.PL_Y0 + 0.2, P.PL_Y0 + P.PL_WALL - 0.2, P.DECK_Z0 - 4.0, P.DECK_Z0 + 2.0)))
    v1, v2 = door.intersect(tray).Volume(), door.intersect(deck).Volume()
    press = bbox(door)[5] - P.DECK_Z0
    ok(over < 0.01 and v1 < 0.01 and abs(P.DECK_Z0 - bar[5] - P.DOOR_GAP) < 0.01 and abs(press - P.DOOR_BUMP) < 0.01 and 0.3 <= v2 <= 4.0,
       "battery door B4 under the deck (no bridge strip over the door opening)",
       f"tray material over the opening {over:.2f} mm3 (was a 76.4 mm bridge, 2 mm high); the door bar ends {P.DECK_Z0 - bar[5]:.2f} mm under the "
       f"deck underside, its two bumps press {press:.2f} mm on it (overlap with B2 {v2:.2f} mm3, with B1 {v1:.3f} mm3)")
    bad, sect, gap, rib_v, rib_top, floor = 0.0, 0.0, 1e9, 1e9, 1e9, 1e9
    e = P.PEG_TIP + P.PEG_H + P.PEG_SLOT_C * math.sqrt(2.0)                      # slot face: d + h = e (d toward -x)
    for (x, y) in P.PEG_PTS:
        rib_box = P.B(x - P.PEG_TIP - P.PEG_H - 1.0, x - P.PEG_TIP + 0.45, y - P.PEG_RIB_T / 2 - 0.01, y + P.PEG_RIB_T / 2 + 0.01,
                      P.PL_Z0 - 0.5, P.PL_Z0 + 6.0)
        peg = wb.intersect(P.B(x - 6.0, x + 6.0, y - 6.0, y + 6.0, P.PL_Z0 + 0.3, P.PL_Z0 + 5.5)).cut(rib_box)
        bad += peg.cut(P.C(4.2 - 0.09, (x, y, P.PL_Z0 - 1.0), (x, y, P.PL_Z0 + 7.0))).Volume()
        sect = peg.intersect(P.B(x - 6.0, x + 6.0, y - 6.0, y + 6.0, P.PL_Z0 + 1.0, P.PL_Z0 + 2.0)).Volume()
        # 12-16: the 45 deg rib under the tip line, and its slot in the tray
        rib = wb.intersect(rib_box).intersect(P.B(x - 20, x + 20, y - 20, y + 20, P.PL_Z0 + 0.01, P.PL_Z0 + 6.0))
        rib_v = min(rib_v, rib.Volume())
        rb = bbox(rib)
        rib_top = min(rib_top, rb[5] - P.PL_Z0)                                  # rib reaches the free end of the peg
        near = P.B(x - 12.0, x + 6.0, y - 6.0, y + 6.0, P.PL_Z0 + 0.05, P.PL_Z0 + 6.0)
        gap = min(gap, wb.intersect(near).distance(tray.intersect(near)))
        for d in (7.0, 8.0, 9.0):                                                # tray floor left over the slot
            h = e - d
            col = tray.intersect(P.B(x - d - 0.05, x - d + 0.05, y - 1.1, y + 1.1, P.PL_Z0 + h + 0.01, P.PL_Z0 + h + 1.91)).Volume()
            floor = min(floor, col / (0.1 * 2.2 * 1.9))
    vt = wb.intersect(tray).Volume()
    rib_ok = rib_v >= 15.0 and abs(rib_top - P.PEG_H) < 0.01 and gap >= P.PEG_SLOT_C - 0.01 and floor > 0.99
    ok(bad < 0.01 and vt < 0.01 and sect >= 35.0 and rib_ok, "wall-bracket pegs (teardrop section) fit the peg holes of the tray",
       f"peg r {P.PEG_R}, on its print-down side two 45 deg faces to a tip {P.PEG_TIP} mm from the axis, section {sect:.1f} mm2 "
       f"(round: {math.pi * P.PEG_R ** 2:.1f}); all of it inside r 4.11 of the r 4.2 hole; W1 x B1 {vt:.3f} mm3. 12-16: a 45 deg rib "
       f"({P.PEG_RIB_T} mm, {rib_v:.1f} mm3) under the tip line up to its free end ({rib_top:.2f} mm over the shelf) in a slot of the "
       f"tray; nearest W1 to B1 over the shelf {gap:.2f} mm, tray floor over the slot at least 1.9 mm ({floor * 100:.0f} % filled)")


def main():
    secs = set(a.upper() for a in sys.argv[1:]) or {"A", "B", "C", "D", "E", "F"}
    W = P.all_world()
    films = film_grids()
    allfilm = np.concatenate(films)
    if "A" in secs:
        section_a(W, films, allfilm)
    if "B" in secs:
        section_b(W)
    if "C" in secs:
        fit_checks(W)
    if "D" in secs:
        section_d(W, films, allfilm)
    if "E" in secs:
        section_e()
    if "F" in secs:
        section_f()
    print("WARN:", WARNS if WARNS else "none")
    print("FAILED:", FAILS if FAILS else "none")
    return 1 if FAILS else 0


def section_a(W, films, allfilm):
    print("A. antenna geometry (sim layout xrk2j via receiver_geometry.py), clearances, metal")
    err_c, err_a = 0.0, 0.0
    for k in range(16):
        phi = 2 * math.pi * k / 16
        want_c = np.array([60 * math.cos(phi), 60 * math.sin(phi), 40.0 if k % 2 == 0 else -40.0])
        sl = math.radians(45.0 if k % 2 == 0 else -45.0)
        t = np.array([-math.sin(phi), math.cos(phi), 0.0])
        want_a = math.cos(sl) * np.array([0, 0, 1.0]) + math.sin(sl) * t
        c = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 0), k).toTuple()
        e = P.place_ring(cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple()
        err_c = max(err_c, float(np.linalg.norm(np.array(c) - want_c)))
        err_a = max(err_a, float(np.linalg.norm((np.array(e) - np.array(c)) - want_a)))
        g = M.film_corners(k)
        err_c = max(err_c, float(np.linalg.norm(g.mean(axis=0) - want_c)))
    ok(err_c < 0.01 and err_a < 1e-3, "16 elements", f"film centres r 60 at z +-40 (max error {err_c:.3f} mm), "
       f"long axis +-45 deg in the tangential plane (max error {err_a:.4f})")
    fb = np.array([bbox(W[f"H10_fin_{k:02d}"]) for k in range(16)])
    up, lo = fb[0::2], fb[1::2]
    ok(np.all(up[:, 4] < P.UP_Z0) and np.all(up[:, 5] > P.UP_Z1) and np.all(lo[:, 4] < P.LO_Z0) and np.all(lo[:, 5] > P.LO_Z1)
       and np.all(up[:, 4] > P.RING_TOP[1] + 1.0) and np.all(lo[:, 4] > P.RING_TOP[-1] + 1.0), "fins through their own plates",
       f"upper fins z {up[:, 4].min():.2f}..{up[:, 5].max():.2f}, lower fins z {lo[:, 4].min():.2f}..{lo[:, 5].max():.2f}; "
       f"tails {up[:, 4].min() - P.RING_TOP[1]:.2f} / {lo[:, 4].min() - P.RING_TOP[-1]:.2f} mm over the twist rings")
    ear = []
    for k in range(16):
        e = P.place_ring(P.B(P.EAR_U[0], P.EAR_U[1], -P.FIN_T / 2, P.FIN_T / 2, P.EAR_W0, P.EAR_W1), k)
        ear.append(bbox(e)[4] - (P.UP_Z1 if k % 2 == 0 else P.LO_Z1))
    ok(max(abs(v) for v in ear) < 0.01, "fin ears rest on the plate tops (height stop)", f"lowest ear point - plate top: "
       f"{min(ear):+.3f}..{max(ear):+.3f} mm")
    cf = bbox(W["H10_fin_16"])
    ok(np.allclose(cf, [-0.9, 0.9, -7, 9.5, P.CFIN_TAIL, 20], atol=0.05), "centre fin (reference, upright at the centre)",
       f"{np.round(cf, 2).tolist()} (12-02 night: 8 mm longer tail for the pin, ear on +y)")
    for n, z0, z1, tier in (("H9_plate_upper", P.UP_Z0, P.UP_Z1, 1), ("H16_plate_lower", P.LO_Z0, P.LO_Z1, -1)):
        b = bbox(W[n])
        disc = bbox(W[n].intersect(P.B(-80, 80, -80, 80, z0 - 0.001, z1 + 1.0)))
        ok(abs(b[1] - M.PLATE_R) < 0.05 and abs(disc[4] - z0) < 0.05 and abs(b[5] - z1) < 0.05 and abs(b[4] - P.RING_TOP[tier]) < 0.05, n,
           f"r {b[1]:.2f}, disc z {disc[4]:.2f}..{b[5]:.2f}, 3 bosses down to the twist ring at z {b[4]:.2f}")
    col = W["H7_column"]
    cb = bbox(col)
    ok(cb[4] <= M.Z_TOP and abs(cb[5] + 1) < 0.05, "column", f"z {cb[4]:.1f}..{cb[5]:.1f} (lid to the centre strip)")
    for i, (y0, y1) in enumerate(P.RAILS):
        rb = bbox(W[f"H8_rail_{i + 1}"])
        ok(np.allclose(rb[:4], [P.RAIL_X[0], P.RAIL_X[1], y0, y1], atol=0.05) and rb[4] <= M.Z_TOP and abs(rb[5] - P.UP_Z1) < 0.05,
           f"rail {i + 1}", f"x {rb[0]:.1f}..{rb[1]:.1f}, y {rb[2]:.2f}..{rb[3]:.2f}, z {rb[4]:.1f}..{rb[5]:.1f}")
    tray, lid = bbox(W["H1_box_tray"]), bbox(W["H2_box_lid"])
    env = [min(tray[0], lid[0]), max(tray[1], lid[1]), min(tray[2], lid[2]), max(tray[3], lid[3]), min(tray[4], lid[4]), max(tray[5], lid[5])]
    mb = [M.BOX[0], M.BOX[1], M.BOX[2], M.BOX[3], M.Z_BOT, M.Z_TOP]
    ok(np.allclose(env, mb, atol=0.05), "box outside (top 88.9 mm under the centre plane = sim xrk2j)", f"{np.round(env, 2).tolist()}")
    ok(abs(P.ZP - M.PIVOT[2]) < 1e-6, "pivot", f"z {P.ZP:.3f} (model {M.PIVOT[2]:.3f}), axis y through x = 0")
    hb, tb = bbox(W["H4_hub_right"]), bbox(W["H5_trunnion_left"])
    ok(abs((hb[4] + hb[5]) / 2 - P.ZP) < 0.05 and abs((hb[0] + hb[1]) / 2) < 0.05 and abs((tb[4] + tb[5]) / 2 - P.ZP) < 0.05,
       "hub and trunnion on the pivot axis", f"hub z {(hb[4] + hb[5]) / 2:.2f}, trunnion z {(tb[4] + tb[5]) / 2:.2f}")
    frame = {"H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2",
             "H17_lock_ring_upper", "H18_lock_ring_lower"} | \
        {f"H10_fin_{k:02d}" for k in range(17)} | {f"H13_post_{i + 1}" for i in range(len(P.POST_PTS))}
    worst = []
    for n, s in W.items():
        if n in frame or n == "H21_head_cover" or P.PARTS.get(n, (None, ""))[1] in ("tool", "base", "wall"):
            continue                                   # the cover: section D and simulation/계획_2026-12-08_머리_덮개.md
        a = pts(s)
        d = np.min(np.linalg.norm(a[:, None, :] - allfilm[None, ::3, :], axis=2))
        worst.append((n, d))
    bad = [w for w in worst if w[1] < 15.0]
    near = min(worst, key=lambda w: w[1])
    ok(not bad, "head parts that are not the antenna frame keep 15 mm from the films (the cover H21: see D)",
       f"nearest {near[0]} {near[1]:.1f} mm" if not bad else ", ".join(f"{n} {d:.1f} mm" for n, d in bad))
    # cables in the tier planes (on the plate tops) against the posts
    cab = [seg_pts(M.rib(k)) for k in range(16)] + [seg_pts(M.spine(1)), seg_pts(M.spine(-1)), seg_pts(M.ref_cable())]
    dmin = 1e9
    for i in range(len(P.POST_PTS)):
        pp = pts(W[f"H13_post_{i + 1}"], 0.2)
        for c in cab:
            dmin = min(dmin, float(np.min(np.linalg.norm(pp[:, None, :] - c[None, :, :], axis=2))))
    ok(dmin >= 0.55 + 2.0, "posts clear of the cable paths", f"min {dmin:.1f} mm from a cable centre line (cable r 0.55)")
    # Molex application specification AS-1461530100: route the cable 5 mm or more from the film edge. A cable must start
    # at its own film, so its first 5 mm are left out; every other film counts along the whole cable
    grid = np.linspace(0.0, 1.0, 30)

    def film_pts(k):
        c = np.array(M.film_corners(k, 0.0), float)
        return np.array([c[0] + a * (c[1] - c[0]) + b * (c[3] - c[0]) for a in grid for b in grid])

    fp = {k: film_pts(k) for k in range(17)}
    d_own, d_other = 1e9, 1e9
    fine = [seg_pts(M.rib(k), 400) for k in range(16)] + [seg_pts(M.spine(1), 400), seg_pts(M.spine(-1), 400), seg_pts(M.ref_cable(), 400)]
    for k, c in enumerate(fine):
        own = k if k < 16 else (16 if k == 18 else None)
        run = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        for j in range(17):
            dj = np.min(np.linalg.norm(c[:, None, :] - fp[j][None, :, :], axis=2), axis=1)
            if j == own:
                d_own = min(d_own, float(dj[run >= 5.0].min()))
            else:
                d_other = min(d_other, float(dj.min()))
    ok(d_own >= 5.0 and d_other >= 5.0, "cables 5 mm or more from the film edges (Molex application specification)",
       f"own film after the first 5 mm of cable: {d_own:.1f} mm; films of other elements: {d_other:.1f} mm")
    # metal: gearbox, motor, power bank
    gearbox = (-20.0, 20.0, P.GB_PLANE, P.GB_PLANE + 35.8, P.GB_BOT, P.GB_TOP)
    motor = (-21.0, 21.0, 97.65, 139.65, P.MOTOR_BOT, P.GB_BOT)
    zf = P.PL_Z0 + P.PL_FLOOR
    # power bank (parts list 21, ValueM PD 45W prime 20,000 mAh, ordered 12-02): 70 x 109 x 28 mm (seller picture),
    # on the bay floor at the door end, ports toward the door
    bank = (-P.BANK[0] / 2, P.BANK[0] / 2, P.BANK_Y0, P.BANK_Y0 + P.BANK[1], zf, zf + P.BANK[2])
    for name, b in (("gearbox", gearbox), ("motor", motor), ("power bank", bank)):
        corners = np.array([[x, y, z] for x in np.linspace(b[0], b[1], 5) for y in np.linspace(b[2], b[3], 5)
                            for z in np.linspace(b[4], b[5], 7)])
        dmin, at = 1e9, 0
        for deg in range(-40, 41, 5):
            g = nod_pts(allfilm, deg)
            d = float(np.min(np.linalg.norm(g[:, None, :] - corners[None, :, :], axis=2)))
            if d < dmin:
                dmin, at = d, deg
        ok(b[5] < M.Z_TOP, f"metal: {name} below the box top", f"top z {b[5]:.1f}")
        ok(dmin > 80.0, f"metal: {name} to the films (11-27 rule 80 mm)", f"nearest film {dmin:.0f} mm at {at:+d} deg", warn=True)
    ok(bank[5] <= -200.0, "power bank 200 mm or more under the ring plane", f"top z {bank[5]:.1f}")
    bay = (-P.BAY_X, P.BAY_X, P.PL_Y0 + P.PL_WALL, P.BAY_Y1, zf, P.DECK_Z0)
    bk = P.B(*bank)
    hit = sum(bk.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B6_bank_sleeve", "B4_battery_door", "B2_deck_towers"))
    sl = bbox(W["B6_bank_sleeve"])
    pegs = P.PL_Y0 + P.PL_WALL + (P.BANK_Y0 - 0.4 - (P.PL_Y0 + P.PL_WALL))
    # 12-15: also the sleeve itself (no overlap with the tray, the door or the deck) and the play of the bank along y
    v6 = sum(W["B6_bank_sleeve"].intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B4_battery_door", "B2_deck_towers"))
    stop = bbox(W["B6_bank_sleeve"].intersect(P.B(-30.0, 30.0, bank[3], bank[3] + 3.5, zf + 11.0, zf + 19.0)))
    play = (bank[2] - pegs) + (stop[2] - bank[3]) + (bay[3] - sl[3])
    ok(hit < 0.01 and bank[0] - bay[0] >= 0.5 and bay[1] - bank[1] >= 0.5 and bank[2] >= bay[2] + 10.0 and bank[5] <= bay[5] - 3.0
       and v6 < 0.01 and bay[3] - bank[3] >= 5.0 and 0.2 <= bay[3] - sl[3] <= 0.4 and play <= 1.6,
       "power bank fits the bay with its sleeve (B6) and the door pegs",
       f"bank {P.BANK[0]:.0f} x {P.BANK[1]:.0f} x {P.BANK[2]:.0f} mm, bay inside {bay[1] - bay[0]:.1f} x {bay[3] - bay[2]:.1f} x "
       f"{bay[5] - bay[4]:.1f}; {bank[2] - bay[2]:.1f} mm for the USB-C plug at the door end, {bay[5] - bank[5]:.1f} mm over the top; "
       f"door pegs end at y {pegs:.1f} (bank {bank[2]:.1f}); {bay[3] - bank[3]:.1f} mm behind the bank, filled by the stop bar, the "
       f"legs and the end bar of B6 (B6 ends {bay[3] - sl[3]:.1f} mm from the bay end wall; play of the bank along y {play:.1f} mm); "
       f"overlap bank {hit:.3f} mm3, sleeve {v6:.3f} mm3")
    # motor connector (NEMA17 side plug, about 16 x 8 x 10 mm): the worm axis position on the 5840 box is not on the
    # seller drawing we saw, so the motor centre may sit anywhere from y 109.9 (centred on the box) to 118.65
    room = []
    for yc in (109.9, 118.65):
        room.append(max((yc - 21.0) - P.MOTOR_CAV[2], P.MOTOR_CAV[3] - (yc + 21.0)))
    ok(min(room) >= 9.0, "motor plug has room on one side (turn the motor on its flange)",
       f"free space beside the motor along y: {room[0]:.1f} mm (centred) / {room[1]:.1f} mm (offset); "
       f"along x only {P.MOTOR_CAV[1] - 21.0:.1f} mm, so the plug must face +y or -y")
    # power switch (12-02): the room behind the front wall must be empty (no boss, bay wall, cavity wall in it)
    sw = P.B(P.PL_X - P.PL_WALL - P.SW_BODY[0], P.PL_X - P.PL_WALL - 0.05, P.SW_Y - P.SW_BODY[1] / 2, P.SW_Y + P.SW_BODY[1] / 2,
             P.SW_Z - P.SW_BODY[2] / 2, P.SW_Z + P.SW_BODY[2] / 2)
    hit = sum(sw.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover"))
    inside = sw.cut(P._tray_cavity()).Volume()
    ok(hit < 1.0 and inside < 1.0, "power switch room behind the front wall",
       f"{P.SW_BODY[0]:.0f} x {P.SW_BODY[1]:.0f} x {P.SW_BODY[2]:.0f} mm free inside the tray at y {P.SW_Y:.0f} "
       f"(overlap {hit:.2f} mm3, outside the cavity {inside:.2f} mm3); cut-out {P.SW_CUT_Y} x {P.SW_CUT_Z} mm in a {P.PL_WALL} mm wall")
    # 12-02 night: every loose part has a printed seat (no tape); here the room it needs must be free of other features.
    # WAGO 221-412 13.2 x 18.6 x 8.4 mm (12-12: data sheet width, the pocket is 13.3) and 221-415 30 x 18.6 x 8.4 mm. 12-03: the PD trigger (seller
    # text 11 x 28 mm) and the buck (seller drawing 63 x 32 x 18 mm) with the room round them.
    zf = P.PL_Z0 + P.PL_FLOOR
    base_parts = ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover", "B6_bank_sleeve")
    loose = [
        ("WAGO E (221-412, 13.2 mm wide) in its pocket (crush ribs excluded)", [(P.WAGO_E[0] + 0.25, P.WAGO_E[1] - 0.25, P.WAGO_E[2], P.WAGO_E[3], zf + 0.01, zf + 8.4)], base_parts, True),
        ("PD trigger (11 x 28 mm + USB-C, seller text 12-03) between its walls, on its pin tips, terminal 10 mm high",
         [(P.PD_ROOM[0], P.PD_ROOM[1], P.PD_ROOM[2], P.PD_ROOM[3], zf + 0.01, zf + 14.0)], base_parts, True),
        ("P1 straight USB-C plug (25 mm) + its bend to the door-end notch",
         [(P.PD_C[0] - 6.0, P.PD_C[0] + 6.0, P.PD_ROOM[2] - 25.0, P.PD_ROOM[2], zf + 0.5, zf + 11.0),
          (P.BAY_X + 1.7, 50.0, -91.0, P.PD_ROOM[2] - 25.0, zf + 6.0, zf + 11.0)], base_parts, True),
        ("head floor: WAGO A..D (221-415, 30 x 18.6 x 8.4 mm) in their pockets (crush ribs excluded)",
         [(x0 + 0.25, x0 + P.WAGO_W - 0.25, y0, y0 + P.WAGO_D, P.FLOOR + 0.01, P.FLOOR + P.WAGO_H) for (x0, y0, sg) in P.WAGO_POS.values()],
         ("H1_box_tray",), False),
        ("head floor: wire band in front of the WAGO entries (15 mm)",
         [(x0, x0 + P.WAGO_W, y0 + P.WAGO_D + 0.6, y0 + P.WAGO_D + 15.0, P.FLOOR + 1.01, P.FLOOR + 10.0) if sg > 0 else
          (x0, x0 + P.WAGO_W, y0 - 9.0, y0 - 0.6, P.FLOOR + 1.01, P.FLOOR + 10.0) for (x0, y0, sg) in P.WAGO_POS.values()],
         ("H1_box_tray",), False),
        ("head floor: room round the buck on its pads (seller drawing 63 x 32 x 18 mm, 0.75 mm or more each side)",
         [(P.BUCK_ROOM[0], P.BUCK_ROOM[1], P.BUCK_ROOM[2], P.BUCK_ROOM[3], P.FLOOR + P.BUCK_PAD + 0.01, P.FLOOR + P.BUCK_PAD + P.BUCK[2] + 1.0)],
         ("H1_box_tray", "H3_sp16t_bridge"), False),
    ]
    for label, boxes, solids, in_base in loose:
        hit, out = 0.0, 0.0
        for b in boxes:
            sb = P.B(*b)
            hit += sum(sb.intersect(W[n]).Volume() for n in solids)
            out += sb.cut(P._tray_cavity()).Volume() if in_base else 0.0
        b = np.array(boxes)
        ok(hit < 0.01 and out < 0.01, label, f"x {b[:, 0].min():.1f}..{b[:, 1].max():.1f}, y {b[:, 2].min():.1f}..{b[:, 3].max():.1f}, "
           f"h {b[0, 5] - b[0, 4]:.1f} mm (overlap {hit:.3f} mm3)")
    fl = [(abs(x) + P.FOOT_SEAT_R, abs(y)) for (x, y) in P.FEET]
    seat_in = all(P.base_envelope().intersect(P.C(P.FOOT_SEAT_R, (x, y, P.PL_Z0 - 0.5), (x, y, P.PL_Z0 + 0.3))).Volume()
                  > 0.999 * math.pi * P.FOOT_SEAT_R ** 2 * 0.3 for (x, y) in P.FEET)
    ok(max(f[0] for f in fl) <= P.PL_X - P.GRIP_C and seat_in, "rubber feet (screw-on, 18 x 10 mm)",
       f"feet {2 * P.FOOT_SEAT_R - 0.6:.0f} mm (room {2 * P.FOOT_SEAT_R:.1f} mm, on the flat bottom, no recess) at x +-{abs(P.FEET[0][0]):.0f}, "
       f"y {P.FEET[0][1]:.0f} / {P.FEET[2][1]:.0f}: outer edge x "
       f"{max(f[0] for f in fl):.1f} inside the flat bottom (x {P.PL_X - P.GRIP_C:.0f}), all inside the plan")
    # AR markers (12-02 night): two cards in holders on the front face, seen from the room side
    win = []
    for y in P.MARK_Y:
        h = P.MARK_CARD / 2.0
        ray = P.B(P.PL_X + 2.1, 400.0, y - h + 1.0, y + h - 1.0, P.MARK_Z - h + 1.0, P.MARK_Z + h - 1.0)
        win.append(sum(ray.intersect(W[n]).Volume() for n in ("B1_plinth_tray", "B2_deck_towers", "B3_tower_cover", "W1_wall_bracket")))
    hb = bbox(P.marker_holder(P.MARK_Y[0]))
    ok(max(win) < 0.01 and hb[4] >= P.PL_Z0 + P.GRIP_C and hb[5] <= P.DECK_Z0, "AR marker holders on the front face",
       f"2 cards {P.MARK_CARD:.0f} x {P.MARK_CARD:.0f} mm, {P.MARK_Y[1] - P.MARK_Y[0]:.0f} mm apart, z {hb[4]:.1f}..{hb[5]:.1f} "
       f"inside the flat band; nothing in front of the windows (also on the wall bracket)")
    ok(gearbox[0] >= -20.25 and gearbox[1] <= 20.25 and gearbox[4] >= P.GB_BOT - 0.3 and gearbox[5] <= P.GB_TOP + 0.3,
       "gearbox fits the tower pocket", "58 x 40 profile + 0.3 mm")
    # 12-15 (GC-01): the motor as a solid at both places it may have (centred on the gearbox / 8.75 mm toward +y) against
    # the printed parts round it. The old cavity top was a flat ledge that cut 18.3 mm3 into the top corners of the motor
    mot = [P.B(-21.0, 21.0, yc - 21.0, yc + 21.0, P.MOTOR_BOT, P.GB_BOT) for yc in (109.9, 118.65)]
    hitm = max(sum(m.intersect(W[n]).Volume() for n in ("B2_deck_towers", "B1_plinth_tray", "B3_tower_cover")) for m in mot)
    dm = min(m.distance(W["B2_deck_towers"]) for m in mot)
    ok(motor[4] >= P.PL_Z0 + P.PL_FLOOR and motor[0] >= P.MOTOR_CAV[0] and motor[1] <= P.MOTOR_CAV[1]
       and motor[2] >= P.MOTOR_CAV[2] and motor[3] <= P.MOTOR_CAV[3] and hitm < 0.01 and dm >= 1.0,
       "NEMA17 fits the motor cavity", f"bottom {motor[4]:.2f} over the floor {P.PL_Z0 + P.PL_FLOOR:.2f}; the 42 x 42 x 48 mm body at "
       f"both possible places overlaps no printed part ({hitm:.2f} mm3), nearest face of B2 {dm:.2f} mm (the cavity top is a 45 deg "
       f"slope from z {P.MOTOR_CAV_Z[0]:.3f} to {P.MOTOR_CAV_Z[1]:.3f})")
    roof = bbox(W["B2_deck_towers"].intersect(P.B(-5.0, 5.0, 110.0, 120.0, P.GB_TOP, P.GB_TOP + 10.0)))
    tops = (bbox(W["B2_deck_towers"])[5], bbox(W["B3_tower_cover"])[5])
    ok(abs(roof[4] - P.GB_TOP - P.GB_ROOF_GAP) < 0.01 and P.GB_ROOF_GAP >= 1.2 and abs(tops[0] - tops[1]) < 0.01,
       "gearbox pocket roof (a 40.5 mm bridge) has room to sag", f"{roof[4] - P.GB_TOP:.2f} mm over the gearbox (was 0.8), roof "
       f"{roof[5] - roof[4]:.2f} mm thick; tower top z {tops[0]:.3f}, its cover B3 {tops[1]:.3f}")
    wire_path_checks(W)
    base_fix_checks(W, zf)

    # printed base parts (PLA, not in the simulation) against the films at every nod: the 12-02 exterior must not
    # bring plastic closer than the 11-27/12-02 base did (right tower top, 40 mm or more)
    bp = np.concatenate([pts(W[n], 0.6) for n in ("B2_deck_towers", "B3_tower_cover", "B5_tower_cap", "B1_plinth_tray")])
    dmin, at = 1e9, 0
    for deg in range(-40, 41, 5):
        g = nod_pts(allfilm[::2], deg)
        d = float(np.min(np.linalg.norm(g[:, None, :] - bp[None, ::2, :], axis=2)))
        if d < dmin:
            dmin, at = d, deg
    ok(dmin >= 40.0, "printed base parts to the films (plastic, 12-02 exterior)", f"nearest {dmin:.0f} mm at {at:+d} deg (need 40)")



def section_b(W):
    print(f"B. nod sweep -{P.NOD_MAX:.0f}..+{P.NOD_MAX:.0f} deg against the base (pairs every 2 deg) and the wall (every 1 deg)")
    head = {"box": P.B(-P.BX, P.BX, -P.BY, P.BY, P.Z_BOT, P.Z_TOP, rz=6.0, rbot=4.5),
            "hub": W["H4_hub_right"], "trunnion": W["H5_trunnion_left"], "clip": W["H6_trunnion_clip"],
            "plate_up": W["H9_plate_upper"], "plate_lo": W["H16_plate_lower"], "strip": W["H15_centre_strip"],
            "sleeve": W["H11_column_sleeve"], "buttress": W["H12_rail_buttress"], "column": W["H7_column"],
            "ring_up": W["H17_lock_ring_upper"], "ring_lo": W["H18_lock_ring_lower"]}
    for k in range(17):
        head[f"fin{k}"] = W[f"H10_fin_{k:02d}"]
    head["bundle"] = P.C(3.0, (P.G[0], P.G[1], P.TIER_DZ), (P.G[0], P.G[1], P.Z_TOP))
    head["dome"] = W["H21_head_cover"]              # 12-08: head cover
    base = {"deck_towers": W["B2_deck_towers"], "tray": W["B1_plinth_tray"], "cover": W["B3_tower_cover"],
            "door": W["B4_battery_door"], "bracket": W["W1_wall_bracket"], "cap": W["B5_tower_cap"],
            "groove_cover": W["B8_groove_cover"]}
    # 12-15: the groove cover B8 ends 0.6 mm under the trunnion shaft (designed gap, like a bearing). The clip H6 is in
    # the head list although it stays with the base: the tongue of B8 stands in its opening (section A), so it does not
    # turn with the head; turning it here with the head only makes the pairs with the tower and the cap stricter
    iface = {("trunnion", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("trunnion", "cap"), ("clip", "cap"),
             ("trunnion", "groove_cover")}
    near = {("trunnion", "deck_towers"), ("clip", "deck_towers"), ("hub", "deck_towers"), ("box", "deck_towers"),
            ("trunnion", "groove_cover"), ("box", "groove_cover"),
            ("trunnion", "cap"), ("clip", "cap"), ("box", "cap"), ("box", "tray"), ("box", "cover"), ("hub", "cover"),
            ("box", "bracket"), ("plate_up", "bracket"), ("plate_lo", "bracket"), ("bundle", "bracket"),
            ("plate_up", "deck_towers"), ("plate_lo", "deck_towers"), ("plate_up", "cap"), ("plate_lo", "cap"),
            ("plate_up", "cover"), ("plate_lo", "cover"), ("ring_up", "bracket"), ("ring_lo", "bracket"),
            ("ring_lo", "deck_towers"), ("ring_lo", "cap"), ("ring_lo", "cover")}
    for k in range(16):
        near |= {(f"fin{k}", "bracket"), (f"fin{k}", "deck_towers"), (f"fin{k}", "cap"), (f"fin{k}", "cover")}
    near |= {("dome", "bracket"), ("dome", "deck_towers"), ("dome", "cap"), ("dome", "cover"), ("dome", "tray"), ("dome", "door")}
    res = {}
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 2):
        moved = {n: nod(s, deg) for n, s in head.items()}
        for (hn, bn) in near:
            d = moved[hn].distance(base[bn])
            if (hn, bn) not in res or d < res[(hn, bn)][0]:
                res[(hn, bn)] = (d, deg)
    shown = 0
    for (hn, bn), (d, deg) in sorted(res.items(), key=lambda kv: kv[1][0]):
        lim = 0.1 if (hn, bn) in iface else 3.0
        if d < lim or shown < 12:
            ok(d >= lim, f"{hn} vs {bn}", f"min {d:.2f} mm at {deg:+d} deg (need {lim})")
            shown += 1
    print(f"         ({len(res)} pairs checked every 2 deg, the 12 nearest shown)")
    xmin, at = 1e9, None
    for deg in NODS:
        for n, s in head.items():
            a = nod_pts(pts(s, 0.5), deg)
            if a[:, 0].min() < xmin:
                xmin, at = a[:, 0].min(), (n, deg)
    ok(xmin - P.WALL_X >= 10.0, "head vs wall plane", f"min {xmin - P.WALL_X:.1f} mm ({at[0]} at {at[1]:+d} deg), wall at x {P.WALL_X}")
    zlow = 1e9
    for deg in NODS:
        a = nod_pts(pts(head["box"], 0.3), deg)
        zlow = min(zlow, a[:, 2].min())
    ok(zlow - P.DECK_Z1 >= 3.0, "box over the deck", f"lowest box point {zlow:.1f}, deck top {P.DECK_Z1} -> {zlow - P.DECK_Z1:.1f} mm")
    ztop = max(bbox(s)[5] for n, s in W.items() if not n.startswith(("W1",)))
    print(f"         overall: x {-P.PL_X:.0f}..{P.PL_X:.0f}, y {P.PL_Y0:.1f}..{P.PL_Y1:.1f}, z {P.PL_Z0 - 10.0:.1f}..{ztop:.1f} mm "
          f"= {ztop - P.PL_Z0 + 10.0:.1f} mm high (nod 0, rubber feet 10 mm)")



def section_d(W, films, allfilm):
    print("D. head cover H21 with its soffit strips H22 (12-08 exterior, 12-12 skirt)")
    cov, lid = W["H21_head_cover"], W["H2_box_lid"]
    strips = [W["H22_cover_soffit"], W["H22_cover_soffit_back"]]
    plain = P.head_cover("round")          # same skirt, bosses and inside (r 72.5) as the ribbed style (faster to test)
    cb = bbox(cov)
    zs = P.Z_TOP + P.COV_SK_H
    ok(abs(cb[4] - P.Z_TOP) < 0.01 and abs(cb[5] - (P.COV_ROOF_IN + P.COV_ROOF)) < 0.01, "cover size",
       f"stands on the lid top z {cb[4]:.1f}, roof z {cb[5]:.1f} ({cb[5] - cb[4]:.1f} mm high), drum wall to r "
       f"{P.COV_R_IN + P.COV_WALL:.1f} (ribs to {P.COV_R_IN + P.COV_WALL + P.COV_RIB_H / 2.0:.2f}), skirt {P.COV_SK_H:.0f} mm high, foot "
       f"{cb[1] - cb[0]:.1f} x {cb[3] - cb[2]:.1f} mm; {cov.Volume() / 1000.0 * 1.24:.0f} g of PLA at 1.24 g/cm3 (all of it wall)")
    lb = bbox(lid)
    ok(np.allclose(lb[:4], [-P.BX, P.BX, -P.BY, P.BY], atol=0.05) and abs(lb[5] - P.Z_TOP) < 0.05,
       "lid outline unchanged (box outside as in the simulations)",
       f"x {lb[0]:.2f}..{lb[1]:.2f}, y {lb[2]:.2f}..{lb[3]:.2f}, top z {lb[5]:.2f}; only four blind holes for the strip pins were added")
    # the foot covers the whole lid and nothing of the cover is inside the drum bore
    over = lid.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 0.5, P.Z_TOP + 0.01)).cut(
        P.B(-P.COV_SK_X, P.COV_SK_X, -P.COV_SK_Y, P.COV_SK_Y, P.Z_TOP - 1.0, P.Z_TOP + 1.0, rz=P.COV_SK_R)).Volume()
    inside = plain.intersect(P.C(P.COV_R_IN - 0.01, (0, 0, P.Z_TOP - 1.0), (0, 0, 50.0))).Volume()    # the top bevel starts at z 51.7
    ok(over < 0.01 and inside < 0.01, "foot outline covers the lid; nothing of the cover inside r 72.5",
       f"lid outside the foot outline {over:.3f} mm3 (foot {2 * P.COV_SK_X:.0f} x {2 * P.COV_SK_Y:.1f} mm, R {P.COV_SK_R}: "
       f"{P.COV_SK_X - P.BX:.1f} mm over the front and back of the box, {P.COV_SK_Y - P.BY:.1f} mm over its sides); "
       f"cover inside the bore {inside:.3f} mm3")
    # touches the lid only; where it stands
    v = cov.intersect(lid).Volume()
    foot = plain.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 0.01, P.Z_TOP + 0.05))
    flat = P.B(-P.BX + 2.0, P.BX - 2.0, -P.BY + 2.0, P.BY - 2.0, P.Z_TOP - 1, P.Z_TOP + 1, rz=4.0)   # the flat top inside the R2 edge
    on = foot.intersect(flat).Volume() / 0.05
    boss = sum(foot.intersect(P.C(P.COV_BOSS_R, (x, y, P.Z_TOP - 1), (x, y, P.Z_TOP + 1))).intersect(flat).Volume() for (x, y) in P.cover_wells()) / 0.05
    ok(v < 0.01 and cov.distance(lid) < 0.01 and boss > 4 * 25.0, "cover stands on the lid (contact, no overlap)",
       f"overlap {v:.3f} mm3; {on:.0f} mm2 of its foot lie on the flat lid top, {boss:.0f} mm2 of that under the four screw bosses")
    frame = ["H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2", "H17_lock_ring_upper",
             "H18_lock_ring_lower", "H11_column_sleeve", "H12_rail_buttress"] + [f"H10_fin_{k:02d}" for k in range(17)] + \
        [f"H13_post_{i + 1}" for i in range(len(P.POST_PTS))]
    d = {n: plain.distance(W[n]) for n in frame}
    n0 = min(d, key=d.get)
    ok(d[n0] >= 1.0, "cover keeps 1 mm from every part of the antenna frame", f"nearest {n0} {d[n0]:.2f} mm; fins "
       f"{min(v for n, v in d.items() if 'fin' in n):.2f}, ring plates {min(d['H9_plate_upper'], d['H16_plate_lower']):.2f} mm")
    sheets = [film_sheet(k) for k in range(17)]
    df = [plain.distance(f) for f in sheets]
    skirt = plain.intersect(P.B(-90, 90, -90, 90, P.Z_TOP - 1.0, zs))
    ds = min(skirt.distance(f) for f in sheets[1:16:2])
    ok(min(df) >= 4.0, "cover to the films (reported; closer than the 15 mm rule, see simulation/계획_2026-12-08_머리_덮개.md)",
       f"upper films {min(df[0:16:2]):.1f} mm, lower films {min(df[1:16:2]):.1f} mm, centre film {df[16]:.1f} mm; the skirt "
       f"(below z {zs:.1f}) keeps {ds:.1f} mm from the lower films, farther than the straight drum of 12-08 did there")
    cab = [seg_pts(M.rib(k)) for k in range(16)] + [seg_pts(M.spine(1)), seg_pts(M.spine(-1)), seg_pts(M.ref_cable())]
    cp = pts(plain, 0.4)
    dc = min(float(np.min(np.linalg.norm(cp[:, None, :] - c[None, :, :], axis=2))) for c in cab)
    ok(dc >= 2.0, "cover clear of the cable paths", f"min {dc:.1f} mm from a cable centre line")
    # soffit strips: on the lid, pins in the blind holes, under the relief of the foot, clear of everything else
    bad, hold = [], []
    others = {n: W[n] for n in frame}
    for i, s in enumerate(strips):
        for n, o in list(others.items()) + [("lid", lid), ("cover", cov)]:
            vv = s.intersect(o).Volume()
            if vv > 0.01:
                bad.append(f"strip {i} x {n} {vv:.2f} mm3")
        sb = bbox(s)
        # centre of gravity over the flat lid top, and how much of the arc the foot of the cover holds down
        c = s.Center()
        up = s.translate(cq.Vector(0, 0, 0.4)).intersect(plain).Volume() / 0.2          # 0.2 mm play, so 0.2 mm of overlap
        hold.append((abs(c.x), up, sb))
    dl = min(s.distance(W["H12_rail_buttress"]) for s in strips)
    ok(not bad and all(h[0] < P.BX - 2.0 for h in hold) and all(h[1] > 40.0 for h in hold) and dl >= 0.5,
       "soffit strips H22 (front and back crescents)",
       f"no overlap with the lid, the cover or the frame; centre of gravity at x +-{hold[0][0]:.1f} (flat lid top to {P.BX - 2.0:.1f}); "
       f"lifted 0.4 mm they meet {hold[0][1]:.0f} / {hold[1][1]:.0f} mm2 of the cover foot; {dl:.1f} mm from the rail buttress"
       if not bad else "; ".join(bad))
    # slides on from above past the finished head (films on) and the two strips
    others = [W[n] for n in frame] + sheets + [lid] + strips
    hit, steps = 0.0, [1.3] + list(np.arange(8.0, 157.0, 7.0))
    for dz in steps:
        mv = plain.translate(cq.Vector(0, 0, float(dz)))
        hit += sum(mv.intersect(o).Volume() for o in others)
    ok(hit < 0.01, "cover slides on from above (finished head, films on, strips on the lid)",
       f"lifted {steps[0]}..{steps[-1]:.0f} mm in {len(steps)} steps, overlap {hit:.3f} mm3; nothing of the cover is inside r {P.COV_R_IN}")
    # the lid screws N1 (M3 x 15) with the cover under their heads
    seat = P.COV_SEAT + (2.75 - 1.7)                       # head underside above the lid top (5.5 mm head; a 6 mm head sits 0.25 higher)
    past = [15.0 - s_ - (P.LID_T + 6.4 + 2.4 + 0.4) for s_ in (seat, seat + 0.25)]   # thread past a nut that still lies on the slot floor
    rim = (P.COV_R_IN + P.COV_WALL + P.COV_RIB_H / 2.0 + P.COV_SK_H) - (math.hypot(P.LID_SX, P.LID_SY) + P.COV_WELL_R) - (P.COV_SEAT + 1.5)
    ok(min(past) >= 0.5 and rim >= 2.4 + 0.5, "lid screws N1 (M3 x 15) hold cover + lid",
       f"head seat {seat:.2f} mm over the lid top: the thread ends {past[0]:.2f} mm past the nut ({past[1]:.2f} mm with a 6 mm head); "
       f"the well is {rim:.1f} mm deep at its lowest edge (head 2.1..2.4 mm high stays below the surface); screwdriver straight from "
       f"above, {math.hypot(P.LID_SX, P.LID_SY) - P.COV_R_IN - P.COV_WALL - P.COV_RIB_H / 2.0:.1f} mm outside the drum")
    # printing: upside down on the roof; steepest overhangs
    ok(P.NOD_MAX <= 45.0, "cover prints on its roof without supports", f"top bevel leans {P.NOD_MAX:.0f} deg from the vertical; the skirt, "
       f"the foot lip under the eaves, the bosses that grow out of the skirt and the screw seats are 45 deg; the strip reliefs are open "
       f"to the top of the print (limit 45)")


def section_e():
    print("E. STL files")
    import trimesh
    sd = os.path.join(HERE, "stl")
    for f in sorted(os.listdir(sd)):
        if not f.endswith(".stl"):
            continue
        m = trimesh.load(os.path.join(sd, f), force="mesh")
        ext = m.bounds[1] - m.bounds[0]
        ok(m.is_watertight and max(ext) <= 256.0, f, f"watertight {m.is_watertight}, {ext[0]:.0f} x {ext[1]:.0f} x {ext[2]:.0f} mm, "
           f"{len(m.faces)} triangles")


def section_f():
    import weight_torque_tipover as PH
    r = PH.report(out=lambda s: print(s if s.startswith("F.") else "      " + s.strip()))
    mv, jam = r["motor"][0.35]
    ok(mv >= 3.0 * r["torque_max"], "nod motor against the weight of the head (driver at 0.35 A rms)",
       f"about {mv:.2f} N m moving against {r['torque_max']:.3f} N m of gravity torque at the end stops ({mv / r['torque_max']:.1f} x; need 3 x); "
       f"head {r['head_kg'] * 1000:.0f} g, its centre of mass {r['head_com'][2] - P.ZP:+.1f} mm above the axis. Whether the worm holds "
       f"with the power off is a seller statement: bench test")
    worst = min(min(v[1] for v in r[f"tip_{d}"].values()) for d in (0, 40, -40))
    wv = min(v[2] for v in r["variants"].values())
    ok(worst >= 25.0 and wv >= 25.0, "stands without tipping (table, any nod)",
       f"tips first at {worst:.1f} deg of table slope ({wv:.1f} deg in the least favourable variant; need 25; a 10 deg tilt is the usual "
       f"product test); a push of {min(min(v[2] for v in r[f'tip_{d}'].values()) for d in (0, 40, -40)):.1f} N at the very top starts to tip it")
    jam40 = r["motor"][0.4][1]
    ok(jam40 <= 2.45, "driver current limit keeps a jam below the gearbox rating", f"at 0.40 A rms a jam gives at most {jam40:.2f} N m "
       f"(seller: 2.45 N m instantaneous); set the driver to 0.3..0.4 A rms", warn=True)
    w, mom, pull = r["wall"]
    ok(pull <= 60.0, "wall bracket: pull on the upper suction cup", f"about {pull:.0f} N with {w / 2:.1f} N along the wall on each cup "
       f"(total {w / PH.G0:.2f} kg, moment {mom:.2f} N m); the cups' rating is not on the seller page, so the safety line stays", warn=True)
    tot = r["printed_g"] * PH.RHO_MATTE / PH.RHO_PROFILE
    ok(tot <= 950.0, "filament for the receiver without the wall bracket", f"{r['printed_g']:.0f} g at 1.24 g/cm3, about {tot:.0f} g if the "
       f"matte PLA is 1.31 g/cm3 (bracket {r['bracket_g']:.0f} g more): one 1 kg roll is not enough", warn=True)


if __name__ == "__main__":
    sys.exit(main())
