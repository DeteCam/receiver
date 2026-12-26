"""Section C: the head goes together at nod 0 without glue: overlaps, films, fins, twist rings, screws, seats."""
import math
from functools import partial

import cadquery as cq
import numpy as np

import printed_parts as P
from checks.common import bbox, film_sheet, ok


def fin_axis(k):
    """Unit vector along the element axis (local +w) of ring fin k."""
    a = np.array(P.place_ring(cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple()) - np.array(P.place_ring(cq.Vertex.makeVertex(60.0, 0, 0), k).toTuple())
    return a / np.linalg.norm(a)


PAN_HEAD = (2.75, 2.1)       # pan head radius x height. antenna_frame also tries PAN_BIG: the bought nylon screws may have that head
PAN_BIG = (3.0, 2.4)


def _screw(p0, d, length, head="pan", nut_at=None, slide=None, pan=PAN_HEAD):
    """A plastic M3 screw: shank r 1.45 from p0 along d (unit) over its length, the head on the other side of p0
    (pan: radius x height, flat: the 90 deg cone that fills a countersink), a nut (5.5 AF x 2.4) centred at nut_at (mm along d).
    slide: direction (deg, in the plane of the nut) along which the nut was slid into its slot, i.e. its flats lie on
    the slot walls; None: a pressed-in nut in a hex pocket (corners at 30 + 60 k deg, as parts.hexnut)."""
    p0, d = np.asarray(p0, float), np.asarray(d, float)
    shank = P.C(1.45, tuple(p0 + d * (1.4 if head == "flat" else 0.0)), tuple(p0 + d * length))
    if head == "flat":
        hd = P.K(2.85, 1.5, tuple(p0 - d * 0.0), tuple(p0 + d * 1.35))
    else:
        hd = P.C(pan[0], tuple(p0 - d * pan[1]), tuple(p0 - d * 0.0))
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


def head_screws(pan=PAN_HEAD):
    """The screws of the antenna frame, the lid and the small boards (the others: screw_rooms.py); pan: size of their pan heads."""
    screw = partial(_screw, pan=pan)
    out = []
    for i in range(len(P.POST_PTS)):
        (fx, fy), _, (tx, ty) = P.post_screws(i)
        out.append((f"post {i + 1} foot", screw((fx, fy, P.Z_RIM), (0, 0, 1), 10.0, "flat", 3.0 + 3.9, 0.0)))
        out.append((f"post {i + 1} head", screw((tx, ty, P.UP_Z1), (0, 0, -1), 10.0, "flat", 3.0 + 3.9, 0.0)))
    for tier in (1, -1):
        zr = P.RING_TOP[tier]
        for a in P.BOSS_A[tier]:
            x, y = P.BOSS_RAD * math.cos(math.radians(a)), P.BOSS_RAD * math.sin(math.radians(a))
            out.append((f"ring {'upper' if tier > 0 else 'lower'} {a:.1f}", screw((x, y, zr - P.RING_T), (0, 0, 1), 10.0, "pan", P.RING_T + 3.8, a)))
    out.append(("centre-fin pin", screw((-8.5, 0, P.CPIN_Z), (1, 0, 0), 20.0, "pan", 17.0 + 1.2)))
    for a in P.TRUN_SCREW_DEG:                  # trunnion flange (steel M3 x 10 flat head from outside, nuts inside)
        x, z = 15.0 * math.cos(math.radians(a)), P.ZP + 15.0 * math.sin(math.radians(a))
        sh, _, nut = screw((x, -P.BY + P.WALL_T - P.TRUN_NUT + 0.05, z), (0, 1, 0), 7.0, "pan", 1.25)    # in its hexagon (hexnut)
        out.append((f"trunnion flange nut {a:.0f}", (sh, None, nut)))
    for sx in (-1, 1):                          # buck ears
        x = P.BUCK_C[0] + sx * P.BUCK[4] / 2.0
        ztop = P.FLOOR + P.BUCK_PAD + P.BUCK_EAR_T
        out.append((f"buck ear {sx:+d}", screw((x, P.BUCK_C[1], ztop), (0, 0, -1), 10.0, "pan", ztop - (P.FLOOR + 1.19))))
    lx0, ly = P.TMC_LUG
    out.append(("TMC finger", screw((lx0 + 3.5, ly, P.FLOOR + 14.6), (0, 0, -1), 10.0, "pan", 14.6 - 6.4, 90.0)))
    for (hx, hy) in P.ADXL_HOLES:
        out.append((f"ADXL {hx:.1f}", screw((hx, hy, P.FLOOR + P.ADXL_SO + 1.6), (0, 0, -1), 6.0, "pan", P.ADXL_SO + 1.6 + 2.5 - 1.2)))
    for (x, y) in P.cover_wells():              # the four lid screws (M3 x 15) through the cover bosses, the lid
        zh = P.Z_TOP + P.COV_SEAT + (pan[0] - 1.7)                          # and the box bosses; head on the 45 deg seat
        out.append((f"lid + cover {x:+.1f},{y:+.1f}", screw((x, y, zh), (0, 0, -1), 15.0, "pan", zh - (P.Z_RIM - 7.8), 0.0)))
    return out


def antenna_frame(W):
    """Head parts, films, fins, twist rings and plastic screws."""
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
    posts = [n for n in headn if n.startswith("H13")]
    low_stage = [W[n] for n in ("H16_plate_lower", "H7_column", "H8_rail_1", "H8_rail_2", "H2_box_lid", "H11_column_sleeve",
                                "H12_rail_buttress", *posts)] + [ringL]
    up_stage = [W[n] for n in ("H9_plate_upper", "H16_plate_lower", "H15_centre_strip", "H7_column", "H8_rail_1", "H8_rail_2",
                               *posts, "H18_lock_ring_lower", "H10_fin_16")] + [ringU] + \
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
        rr = P.lock_ring(tier, crush=False)            # the crush of the pegs is checked in G
        fins = [W[f"H10_fin_{k:02d}"].fuse(films[k]) for k in (range(0, 16, 2) if tier > 0 else range(1, 16, 2))]
        for i in range(0, 9):
            ang = (1.0 if tier > 0 else -1.0) * P.TWIST * i / 8.0
            r = P.rotz(rr, ang)
            hit += sum(r.intersect(f).Volume() for f in fins)
    ok(hit < 0.01, "twist rings turn from open to locked clear of the fins", f"{P.TWIST:.2f} deg ({P.TWIST_MM:.1f} mm at r {P.LOCK_U}), "
       f"9 steps, overlap {hit:.3f} mm3")
    # 5. screws: shank through continuous holes, head and nut clear of the other parts
    # (once with the 5.5 x 2.1 mm pan head and once with 6.0 x 2.4 mm; the size of the bought nylon heads is not known)
    bad = []
    allh = list(solids.values())
    for pan in (PAN_HEAD, PAN_BIG):
        for name, (shank, hd, nut) in head_screws(pan):
            for piece, what in ((shank, "shank"), (hd, "head"), (nut, "nut")):
                if piece is None:
                    continue
                v = sum(piece.intersect(o).Volume() for o in allh)
                if v > 0.05:
                    bad.append(f"{name} {what} {v:.2f} mm3 (pan head {2 * pan[0]:.1f} x {pan[1]:.1f})")
    ok(not bad, "small screws of the head: holes continuous, heads and nuts seated", f"{len(head_screws())} screws (posts 6, rings 6, pin 1, "
       f"trunnion nuts 3, buck 2, finger 1, ADXL 2, lid + cover 4); slid-in nuts with their flats on the slot walls; pan heads tried "
       f"as 5.5 x 2.1 mm and as {2 * PAN_BIG[0]:.1f} x {PAN_BIG[1]:.1f} mm" if not bad else "; ".join(bad[:12]))


def head_box_parts(W, rooms):
    """Bought parts in the head box (rooms: bought_parts.head_rooms()), the seat of the motor driver, the plugs of the carrier."""
    F = P.FLOOR
    cx0, cx1, cy0, cy1 = P.CARRIER
    hs = [W[n] for n in ("H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H20_tmc_finger", "H7_column", "H4_hub_right", "H5_trunnion_left")]
    bad = []
    for name, b in rooms:
        r = P.B(*b)
        v = sum(r.intersect(o).Volume() for o in hs)
        if v > 0.01:
            bad.append(f"{name} {v:.2f} mm3")
    # the carrier underside (M.2 adapter + AX210) keeps 9 mm free except the four standoffs
    under = P.B(cx0 + 0.5, cx1 - 0.5, cy0 + 0.5, cy1 - 0.5, F + 0.01, F + 8.99)
    foot = P.CARRIER_POST[1] + P.CARRIER_POST[2] - P.CARRIER_NUT[1]                    # radius at the nut
    so = P.U(*[P.C(foot, (x, y, F - 0.1), (x, y, F + 9.0)) for (x, y) in P.CARRIER_HOLES],
             P.B(*P.M2_POST[:4], F - 0.1, F + P.M2_POST[4]),                # the adapter tail post is meant to be there ...
             P.B(P.M2_POST[0], P.M2_STOP[0], *P.M2_POST[2:4], F - 0.1, F + P.M2_STOP[1]))        # ... and its ridge
    v = under.intersect(W["H1_box_tray"]).Volume() - under.intersect(so).Volume()
    if v > 0.01:
        bad.append(f"carrier underside {v:.2f} mm3")
    ok(not bad, "bought parts in the head box find their room", f"{len(rooms) + 1} rooms (CM4-IO-BASE-A per the Waveshare drawing, "
       f"angled USB-C and USB-A plugs, Pico H, TMC2209 with its trimmer and pin tails, ADXL345, splitters)" if not bad else "; ".join(bad))
    # the TMC2209 board rests on the two ribs only (0.05 mm under the board: rib tops, nothing at the ends)
    tx0, tx1, ty0, ty1 = P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, P.TMC_SEAT[2] + 0.4, P.TMC_SEAT[3] - 0.4
    under_b = P.B(tx0, tx1, ty0, ty1, F + 9.95, F + 10.0).intersect(W["H1_box_tray"])
    a_rib = under_b.Volume() / 0.05
    bb_r = bbox(under_b) if a_rib > 0 else (0, 0, 0, 0, 0, 0)
    ok(a_rib > 15.0 and bb_r[0] > tx0 + 5.0 and bb_r[1] < tx1 - 5.0, "TMC2209 board rests on the two ribs (ends free for the trimmer)",
       f"contact {a_rib:.1f} mm2 at x {bb_r[0]:.1f}..{bb_r[1]:.1f} (board x {tx0:.1f}..{tx1:.1f}), y {bb_r[2]:.1f}..{bb_r[3]:.1f}")
    gap_plug = (P.BX - P.WALL_T) - (cx1 + 5.0)
    gap_c = (cx0 - 2.0) - (-P.BX + P.WALL_T)
    gap_m = (P.BX - P.WALL_T) - 54.1
    ok(gap_plug >= 13.8 and gap_m >= 6.0 + 1.75 and gap_c >= 16.7 + 6.65 + 0.5, "room for the plugs at both carrier ends",
       f"USB-A face to the wall {gap_plug:.1f} mm (plug of U1 13.8 mm: it goes in before the board goes into the box), micro-USB plug of U1 "
       f"to the wall {gap_m:.1f} mm (its 3.5 mm cable turns on r 6 mm without the ribbed neck), USB-C face to the wall {gap_c:.1f} mm "
       f"(right-angle power plug: body 16.7 mm behind the shell, 23.35 mm with the 6.65 mm shell while it is pushed in)")


def lid_pillars(W):
    """The four pillars of the lid hold the SP16T shelf down, and the plate is there under each of them."""
    lid, shelf = W["H2_box_lid"], W["H3_sp16t_bridge"]
    gaps, under_ = [], []
    for (x, y) in P.SHELF_PINS:
        pin = lid.intersect(P.C(P.LID_PIN_R + 0.5, (x, y, P.SH_Z1 - 1.0), (x, y, P.SH_Z1 + 3.0)))
        gaps.append(bbox(pin)[4] - P.SH_Z1)
        ring = P.D(P.C(P.LID_PIN_R, (x, y, P.SH_Z1 - 0.5), (x, y, P.SH_Z1)), P.C(1.7, (x, y, P.SH_Z1 - 1), (x, y, P.SH_Z1 + 1)))
        under_.append(shelf.intersect(ring).Volume() / ring.Volume())
    ok(all(0.05 <= P.SHELF_BUMP - g <= 0.3 for g in gaps) and min(under_) > 0.8, "lid pillars hold the SP16T shelf (no N7 screws)",
       f"pillar ends {', '.join(f'{g:.2f}' for g in gaps)} mm over the plate, pads of {P.SHELF_BUMP} mm on it under them; plate under the "
       f"pillars {min(under_) * 100:.0f} %")
