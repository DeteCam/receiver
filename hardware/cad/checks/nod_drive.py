"""Section A, nod drive: gearbox seat, right bearing, set screws, bias cord with its pulleys and spring, ball plungers,
left bearing."""
import math

import cadquery as cq

import printed_parts as P
from checks.common import bbox, nod, ok
from checks.bought_parts import GB_PADS, MOTOR_HALF, gearbox_solid, motor_cable_rooms


def _tube(points, r):
    """Thin tube along a polyline: cylinders between the points (list of solids)."""
    return [P.C(r, a, b) for a, b in zip(points[:-1], points[1:]) if math.dist(a, b) > 1e-6]


def _dist(segs, solid):
    return min(s.distance(solid) for s in segs)


def drive_checks(W):
    """The nod drive must not rattle. The output shaft rests in the right bearing of the tower wall, the gearbox
    body is held by four crush ribs, and two set screws in steel nuts clamp the D shaft in the hub H4."""
    b2, h4 = W["B2_deck_towers"], W["H4_hub_right"]
    # (1) right bearing: nothing inside the bore, full material under the shaft over the bearing length, D flat on top
    y1 = P.GB_PLANE - P.GB_HUB - 0.2 - P.SHAFT_BRG_CH
    bore = b2.intersect(P.C(P.SHAFT_BRG_R - 0.01, (0, P.TOWER_R_Y0 - 0.1, P.ZP), (0, P.GB_PLANE + 0.1, P.ZP))).Volume()
    under = b2.intersect(P.B(-1.0, 1.0, P.TOWER_R_Y0, y1, P.ZP - P.SHAFT_BRG_R - 0.4, P.ZP - P.SHAFT_BRG_R - 0.02)).Volume()
    full = 2.0 * (y1 - P.TOWER_R_Y0) * 0.38
    flat_edge = 90.0 - math.degrees(math.acos(3.0 / 4.0)) - P.NOD_MAX     # D8 with 7 mm across the flat
    ok(bore < 0.001 and under > 0.999 * full and flat_edge > 0.0, "output shaft rests in the right bearing (tower wall)",
       f"bore {2 * P.SHAFT_BRG_R:.1f} mm for the D8 shaft ({P.SHAFT_BRG_R - 4.0:.1f} mm on the radius), {y1 - P.TOWER_R_Y0:.1f} mm long "
       f"(y {P.TOWER_R_Y0:.1f}..{y1:.1f}, {P.SHAFT_BRG_CH} mm entry chamfer), 45 deg pointed top; the flat stays {flat_edge:.1f} deg or more over "
       f"the horizontal at +-{P.NOD_MAX:.0f} deg, so the round part carries the load")
    # (2) the gearbox (body, flat bosses, round boss, lid screws and shaft as on the maker's drawing) touches B2 only
    # at the four ribs and with its flat bosses on the wall; elsewhere the side gap is kept
    body = gearbox_solid()
    ov_all = b2.intersect(body).Volume()
    ov_rib = sum(b2.intersect(body.intersect(P.B(-21.0, 21.0, P.GB_PLANE, P.GB_PLANE + 31.0, z - 1.0, z + 1.0))).Volume()
                 for z in P.GB_RIB_Z)
    inter = 20.0 - (P.GB_POCKET_X - P.GB_RIB_H)
    want = 4 * (inter ** 2 + P.GB_RIB_FLAT * inter) * (P.GB_RIB_Y[1] - P.GB_PLANE - P.GB_PAD)
    gap = max(b2.intersect(P.B(min(sx * 20.001, sx * 20.24), max(sx * 20.001, sx * 20.24), 100.0, 120.0,
                               P.ZP - 20.0, P.ZP + 5.0)).Volume() for sx in (-1, 1))       # between the ribs
    ok(ov_all - ov_rib < 0.01 and 0.9 * want <= ov_rib <= 1.2 * want and gap < 0.001,
       "gearbox body held by the pocket crush ribs", f"two ribs per side wall at z {P.GB_RIB_Z[0]:.1f} / {P.GB_RIB_Z[1]:.1f}, "
       f"y {P.GB_RIB_Y[0]:.0f}..{P.GB_RIB_Y[1]:.0f} with a lead-in to {P.GB_RIB_Y[2]:.0f}, {P.GB_RIB_FLAT} mm flat top {inter:.2f} mm into the body "
       f"({ov_rib:.2f} mm3 of designed overlap, {ov_all - ov_rib:.3f} mm3 anywhere else); between the ribs the walls keep "
       f"{P.GB_POCKET_X - 20.0:.2f} mm, 0.3 mm under the body, {P.GB_ROOF_GAP} mm under the roof. Measure the body width on "
       f"receipt (README section 8)")
    # (2b) the seat. The four corner bosses stand on full wall, the round boss, the two middle bosses and the lid
    # screws stay free of it, and the shaft ends inside the bore of the hub
    seat = min(b2.intersect(P.C(3.8, (x, P.GB_PLANE - 0.5, P.ZP + z), (x, P.GB_PLANE - 0.01, P.ZP + z))).Volume()
               for (x, z) in GB_PADS[:4]) / (math.pi * 3.8 ** 2 * 0.49)
    hub_ = P.C(P.GB_HUB_R, (0, P.GB_PLANE - P.GB_HUB, P.ZP), (0, P.GB_PLANE + 0.05, P.ZP))
    mid = P.U(*[P.C(3.9, (x, P.GB_PLANE, P.ZP + z), (x, P.GB_PLANE + 1.0, P.ZP + z)) for (x, z) in GB_PADS[4:]])
    d_hub, d_mid = b2.distance(hub_), b2.distance(mid)
    bore_end = P.HUB_FACE - bbox(h4.intersect(P.B(-1.0, 1.0, P.BY - 5.0, P.HUB_FACE + 0.5, P.ZP - 1.0, P.ZP + 1.0)))[3] \
        if h4.intersect(P.B(-1.0, 1.0, P.BY - 5.0, P.HUB_FACE + 0.5, P.ZP - 1.0, P.ZP + 1.0)).Volume() > 0.01 else 9.3
    engaged, tip = P.HUB_FACE - P.GB_SHAFT_END, P.GB_SHAFT_END - (P.HUB_FACE - bore_end)
    ok(seat > 0.95 and d_hub >= 0.15 and d_mid >= 0.5 and engaged >= 8.5 and tip >= 0.2,
       "gearbox seated as on the maker's drawing (Wl5840)", f"the four corner bosses rest on the wall face y {P.GB_PLANE:.1f} "
       f"({seat * 100:.0f} % backed), the round boss ({2 * P.GB_HUB_R:.1f} mm, {P.GB_HUB} mm over them) keeps {d_hub:.2f} mm in its recess, the "
       f"middle bosses {d_mid:.2f} mm; the shaft ends at y {P.GB_SHAFT_END:.1f}: {engaged:.1f} mm of it in the hub, {tip:.1f} mm before the end of "
       f"the bore")
    # (3) set screws of the hub: an M3 x 12 from above on the flat, an M3 x 10 from the front on the round part. Each goes through
    # a steel nut in the hub. A tight screw pulls its nut on the plastic between the slot and the outside of the boss (r 13)
    ys, boss_r = (P.BY + 4.0 + P.HUB_FACE) / 2.0, 13.0
    screws = {"upper": (90.0, 12.0, 3.0), "front": (P.HUB_FRONT_DEG, 10.0, 4.0)}      # angle, length, shaft face r
    hk, hr = 2.1, 2.8                                                                # pan head M3: height, radius (ISO 7045 max)
    heads, spare, back = {}, {}, {}
    for n, (ang, ln, rs) in screws.items():
        a = math.radians(ang)
        u = (math.cos(a), math.sin(a))
        at = lambda r, u=u: (r * u[0], ys, P.ZP + r * u[1])                          # noqa: E731
        spare[n] = rs - (boss_r - ln)                                                # how far the screw could still go in
        heads[n] = P.C(hr, at(rs + ln), at(rs + ln + hk))                            # its tip sits on the shaft
        wall = P.D(P.C(2.7, at(P.SET_NUT[1] + 0.05), at(boss_r - 0.4)), P.C(1.72, at(P.SET_NUT[1]), at(boss_r)))
        back[n] = h4.intersect(wall).Volume() / wall.Volume()
    s1 = [P.C(hr, (17.0 * math.cos(math.radians(a)), P.BY + 4.0, P.ZP + 17.0 * math.sin(math.radians(a))),
              (17.0 * math.cos(math.radians(a)), P.BY + 4.0 + hk, P.ZP + 17.0 * math.sin(math.radians(a)))) for a in P.HUB_SCREW_DEG]
    d_s1 = min(h.distance(s) for h in heads.values() for s in s1)
    base = [W[n] for n in ("B2_deck_towers", "B3_tower_cover", "B5_tower_cap", "B1_plinth_tray")]
    d_base = min(nod(h, deg).distance(b) for h in heads.values() for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10) for b in base)
    gauge = P.TOWER_R_Y0 - P.HUB_FACE                                                # hub face to the tower wall (gauge T1)
    ok(min(spare.values()) >= 0.8 and min(back.values()) > 0.999 and boss_r - P.SET_NUT[1] >= 4.0 and d_s1 >= 1.0 and d_base >= gauge,
       "set screws of the hub clamp the D shaft", "; ".join(f"{n} one M3 x {screws[n][1]:.0f} at {screws[n][0]:.0f} deg: {spare[n]:.1f} mm to "
       f"spare" for n in screws) + f"; {boss_r - P.SET_NUT[1]:.1f} mm of full plastic outside their nuts; heads {d_s1:.1f} mm from the hub screws and "
       f"{d_base:.2f} mm or more from the base at every nod (the heads stay inside the hub face, which keeps {gauge:.1f} mm to the "
       f"tower wall)")
    # (4) a screwdriver (5 mm) reaches the front one straight at nod 0; the upper one is reported (between the box and the tower)
    reach = {}
    for n, (ang, ln, rs) in screws.items():
        a = math.radians(ang)
        r0 = rs + ln + hk
        tool = P.C(2.5, (r0 * math.cos(a), ys, P.ZP + r0 * math.sin(a)), (150.0 * math.cos(a), ys, P.ZP + 150.0 * math.sin(a)))
        reach[n] = sorted((round(tool.intersect(s).Volume(), 1), k) for k, s in W.items()
                          if k != "H4_hub_right" and tool.intersect(s).Volume() > 0.01)
    ok(not reach["front"], "screwdriver path to the front set screw (straight)", "free over 150 mm at nod 0" if not reach["front"] else
       f"hits {reach['front']}")
    print("         the upper one from straight above: " + ("free over 150 mm" if not reach["upper"] else
          "in the way (mm3): " + ", ".join(f"{k} {v}" for v, k in reach["upper"]) + " (a slanted driver between the box and the tower "
          "wall, as in the assembly guide F8)"))


def bias_checks(W):
    """The bias cord that keeps the worm gear on one flank at every nod (drum ring H23 on the hub, pulley 1
    and pulley 2 (623VV) under the deck, extension spring in the back strip of the tray). Its path is clear of every
    printed part, of the motor at both of its places and of every wire of the base; the forces on the drum close on its
    own material; the seats of the bearings, the plungers, the V bearing and the gap gauge are as designed."""
    zf = P.PL_Z0 + P.PL_FLOOR
    rc = P.CORD_D / 2.0
    hn = [n for n in W if n.startswith("H")]
    bn = [n for n in W if n.startswith("B")]
    drum = W["H23_drum"]
    # (1) the cord at every nod against every printed part (on the drum it lies in the groove: (2)). Under the drum the
    # path does not move with the nod (only its end at the spring does), so the base parts are taken once with the
    # longest path and the head parts that come near it at every 10 deg
    def near(s, segs, grow=15.0):
        a, b = bbox(s), None
        for g in segs:
            bb = bbox(g)
            b = bb if b is None else (min(b[0], bb[0]), max(b[1], bb[1]), min(b[2], bb[2]), max(b[3], bb[3]), min(b[4], bb[4]), max(b[5], bb[5]))
        return not (a[1] < b[0] - grow or a[0] > b[1] + grow or a[3] < b[2] - grow or a[2] > b[3] + grow or a[5] < b[4] - grow or a[4] > b[5] + grow)

    def path_segs(deg):
        segs = []
        for name, pts_ in P.cord_path(deg):
            if name == "drum":
                continue
            if name == "drop":
                pts_ = [(pts_[0][0], pts_[0][1], P.ZP - 6.5), pts_[1]]      # the first 6.5 mm still run inside the groove
            segs += _tube(pts_, rc)
        return segs
    worst = (1e9, "", 0)
    low = path_segs(-40)
    for n in bn:
        if near(W[n], low):
            d = _dist(low, W[n])
            if d < worst[0]:
                worst = (d, n, 0)
    top = [s_ for s_ in low if bbox(s_)[5] > P.DECK_Z1]
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10):
        for n in hn:
            if n == "H23_drum":                         # the cord leaves its groove at a tangent: overlap checked in (2)
                continue
            s_ = nod(W[n], deg)
            if near(s_, top, 5.0):
                d = _dist(top, s_)
                if d < worst[0]:
                    worst = (d, n, deg)
    ok(worst[0] >= 1.5, "bias cord clear of every printed part (nod -40..+40 every 10 deg)",
       f"from the groove of the drum H23 down to pulley 1, along the deck to pulley 2 and back to the spring: nearest part "
       f"{worst[1]} {worst[0]:.2f} mm (" + (f"head part at {worst[2]:+d} deg" if worst[1].startswith("H") else "base part, longest path (-40 deg)")
       + "; need 1.5)")
    # (2) on the drum: in the corner of the floor and the 45 deg roof, the wrap and the knot
    v_in = 0.0
    for deg in (-40, 0, 40):
        arc = dict(P.cord_path(deg))["drum"]
        drop = dict(P.cord_path(deg))["drop"]          # the whole drop, from the tangent point down past the rim
        for s in _tube(arc, rc - 0.01) + _tube(drop, rc - 0.01):
            v_in += s.intersect(nod(drum, deg)).Volume()
    wrap = {deg: 180.0 - (P.DRUM_ARC[0] - deg) for deg in (-40, 0, 40)}
    knot = P.C(1.2, (P.CORD_R * math.cos(math.radians(P.DRUM_ARC[0] - 3.0)), P.CORD_Y - 0.0, P.ZP + P.CORD_R * math.sin(math.radians(P.DRUM_ARC[0] - 3.0))),
               (P.CORD_R * math.cos(math.radians(P.DRUM_ARC[0] - 0.05)), P.CORD_Y, P.ZP + P.CORD_R * math.sin(math.radians(P.DRUM_ARC[0] - 0.05))))
    d_knot = 1e9
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10):
        kk = nod(knot, deg)
        for n in hn + bn:
            if n == "H23_drum":
                continue
            s_ = nod(W[n], deg) if n in hn else W[n]
            if near(s_, [kk], 5.0):
                d_knot = min(d_knot, kk.distance(s_))
    slit = drum.intersect(P.B(-30, 30, P.SLIT[1] + 0.05, P.SLIT[2] - 0.05, -150, -80)).intersect(
        P.sector(P.DRUM_ARC[0] - 0.5, P.DRUM_ARC[0] + P.DRUM_END + 0.5, 80, 90)).intersect(
        P.D(P.C(P.DRUM_R[1] + 1, (0, 80, P.ZP), (0, 90, P.ZP)), P.C(P.SLIT[0] + 0.05, (0, 79, P.ZP), (0, 91, P.ZP)))).Volume()
    ok(v_in < 0.01 and min(wrap.values()) >= 20.0 and d_knot >= 1.0 and slit < 0.001,
       "bias cord on the drum H23: groove, wrap, slit and knot",
       f"the cord touches the groove floor r {P.GROOVE_R} and its 45 deg roof without entering the drum, and leaves it at a tangent "
       f"without touching the rims ({v_in:.3f} mm3); wrap "
       + ", ".join(f"{w:.0f} deg at {d:+d}" for d, w in wrap.items()) + f" (need 20); slit {P.SLIT[2] - P.SLIT[1]:.1f} mm "
       f"from r {P.SLIT[0]} to the rim is open ({slit:.3f} mm3 left in it); the stopper knot (2.4 mm) on the {P.DRUM_ARC[0]:.0f} deg face keeps "
       f"{d_knot:.1f} mm from every other part at every nod")
    # (3) forces on the drum: cord pull T down at the tangent (world 180 deg), key force at KEY_DEG; the bore reaction
    # must point into the ring's own arc (not into its opening), with margin
    r_key = (13.0 + P.KEY_R) / 2.0
    marg, fk = 1e9, P.CORD_R / r_key
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 5):
        pk = math.radians(P.KEY_DEG - deg)
        rx, rz = -fk * math.sin(pk), 1.0 + fk * math.cos(pk)
        a = (math.degrees(math.atan2(rz, rx)) + deg) % 360.0             # head frame
        marg = min(marg, a - P.DRUM_ARC[0], P.DRUM_ARC[1] - a)
    ok(marg >= 20.0, "bias forces close on the drum's own arc (no pull into the opening)",
       f"key at {P.KEY_DEG:.0f} deg takes {fk:.2f} T; the reaction of the boss stays {marg:.0f} deg or more inside the arc "
       f"{P.DRUM_ARC[0]:.0f}..{P.DRUM_ARC[1]:.0f} deg at every nod (need 20)")
    # (4) the key, the pockets for the hub screws and the set screws
    h4 = W["H4_hub_right"]
    s1 = [P.C(2.8, (17.0 * math.cos(math.radians(a)), P.BY + 4.0, P.ZP + 17.0 * math.sin(math.radians(a))),
              (17.0 * math.cos(math.radians(a)), P.BY + 4.0 + 2.1, P.ZP + 17.0 * math.sin(math.radians(a)))) for a in P.HUB_SCREW_DEG]
    ys = (P.BY + 4.0 + P.HUB_FACE) / 2.0
    s2 = [P.C(2.8, (r0 * math.cos(math.radians(a)), ys, P.ZP + r0 * math.sin(math.radians(a))),
              ((r0 + 2.1) * math.cos(math.radians(a)), ys, P.ZP + (r0 + 2.1) * math.sin(math.radians(a))))
          for a, r0 in ((90.0, 3.0 + 12.0), (P.HUB_FRONT_DEG, 4.0 + 10.0))]
    d_s1 = min(drum.distance(h) for h in s1)
    d_s2 = min(drum.distance(h) for h in s2)
    kb = P.about_axis(P.B(13.0, P.KEY_R, P.BY + 4.0, P.HUB_FACE, P.ZP - P.KEY_W / 2.0, P.ZP + P.KEY_W / 2.0), P.KEY_DEG)
    ok(drum.intersect(h4).Volume() < 0.001 and 0.1 <= drum.distance(kb) <= 0.2 and d_s1 >= 0.2 and d_s2 >= 2.0,
       "drum H23 on the hub: key, pockets, set screws free",
       f"bore r {P.DRUM_R[0]} on the r 13 boss, key notch {drum.distance(kb):.2f} mm from the rib at {P.KEY_DEG:.0f} deg on each side "
       f"(the cord pull keeps it on one face); heads of the hub screws {d_s1:.2f} mm from their pockets, of the set screws {d_s2:.1f} mm from the ring "
       f"(they stay in its opening, the hex key reaches them)")
    # (5) the motor, the motor cable (plug toward the back or the front) and the wires of the base
    drop = _tube(dict(P.cord_path(0))["drop"], rc)
    d_mot = _dist(drop, P.B(-MOTOR_HALF, MOTOR_HALF, P.MOTOR_Y - MOTOR_HALF, P.MOTOR_Y + MOTOR_HALF, P.MOTOR_BOT, P.GB_BOT))
    system = []
    for deg in (-40, 40):
        for name, pts_ in P.cord_path(deg):
            if name != "drum":
                system += _tube(pts_, rc)
    x1, y1_, z1 = P.PUL1
    x2, y2_ = P.PUL2
    brg1 = P.C(P.PUL_D / 2.0, (x1, P.PUL_Y - P.PUL_B / 2.0, z1), (x1, P.PUL_Y + P.PUL_B / 2.0, z1))
    brg2 = P.C(P.PUL_D / 2.0, (x2, y2_, P.CORD_Z - P.PUL_B / 2.0), (x2, y2_, P.CORD_Z + P.PUL_B / 2.0))
    od = P.SPRING[0] / 2.0
    spring = {deg: P.C(od, (P.SPRING_X, P.ANCHOR_Y[0] + 4.0, P.CORD_Z), (P.SPRING_X, P.spring_hook_y(deg), P.CORD_Z)) for deg in (-40, 40)}
    system += [brg1, brg2] + list(spring.values())
    rooms = motor_cable_rooms(zf)
    d_cab = {sx: min(_dist(system, P.B(*b)) for b in r.values()) for sx, r in rooms.items()}
    strip = P.B(P.BAY_X + 1.6, P.PL_X - P.PL_WALL, P.PL_Y0 + P.PL_WALL, P.PL_Y1 - P.PL_WALL, zf, P.DECK_Z0)
    d_strip = _dist(system, strip)
    ok(d_mot >= 1.5 and min(d_cab.values()) >= 8.0 and d_strip >= 40.0,
       "bias cord, pulleys and spring away from the motor and from every wire of the base",
       f"cord to the motor body (42.3 mm square, square corners taken) {d_mot:.1f} mm"
       "; cord, bearings and spring to the room of the motor cable P4 (plug, drop, floor run through the tie point, on to the front strip) "
       + ", ".join(f"{d:.1f} mm (plug toward the {'back' if sx < 0 else 'front'})" for sx, d in d_cab.items()) +
       f" (need 8); to the front strip with P1, P2, P3, SW1, SW2, the PD trigger "
       f"and WAGO E {d_strip:.0f} mm. The motor cable drops at y {rooms[-1]['drop'][2]:.0f} or more and crosses to the +x side on the floor under the "
       f"motor; every other wire of the base stays on the +x side, the bias parts on the -x side (back strip, y {P.PUL1_CHEEK_Y1:.0f} or less)")
    # (6) spring and bearings in their seats
    b1, b2 = W["B1_plinth_tray"], W["B2_deck_towers"]
    d_spr = min(min(s.distance(W[n]) for n in bn if n != "B1_plinth_tray") for s in spring.values())
    body = {deg: P.C(od, (P.SPRING_X, P.ANCHOR_Y[0] + 6.0, P.CORD_Z), (P.SPRING_X, P.spring_hook_y(deg), P.CORD_Z)) for deg in (-40, 40)}
    d_spr1 = min(s.distance(b1) for s in body.values())
    hook_gap = P.PUL2[1] - P.PUL2_POST_R - P.spring_hook_y(40)
    ring1 = P.D(brg1, P.C(2.6, (x1, 80, z1), (x1, 95, z1)))
    ring2 = P.D(brg2, P.C(2.6, (x2, y2_, -230), (x2, y2_, -200)))
    v_b = sum(b.intersect(b1).Volume() + b.intersect(b2).Volume() for b in (brg1, brg2))
    d_ring = min(ring1.distance(b1), ring2.distance(b1), brg1.distance(b2), brg2.distance(b2))
    ok(v_b < 0.001 and brg1.distance(b1) < 0.001 and brg2.distance(b1) < 0.001 and d_ring >= 0.25 and d_spr1 >= 1.0 and d_spr >= 1.0
       and hook_gap >= 3.0 and P.spring_stretch(40) <= 0.8 * 43.3,
       "pulleys (623VV) and the spring in their seats",
       f"both bearings rest on 4.6 mm collars (inner ring only), outer rings {d_ring:.2f} mm or more from B1 / B2; spring body "
       f"(OD {P.SPRING[0]:.0f}) {d_spr1:.1f} mm from the tray and {d_spr:.1f} mm from the deck and the other base parts; its near hook "
       f"stops {hook_gap:.1f} mm before the post of pulley 2 at +40 deg; stretch {P.spring_stretch(40):.1f} mm at +40 deg "
       f"(80 % of the 43.3 mm limit of the reference spring: {0.8 * 43.3:.1f})")
    # (7) screws of the bias seats: length in the plastic, and the way in for the driver with the deck off
    yh = P.BAY_Y1 - P.PUL1_BOSS
    grip1 = (yh + 12.0) - (P.PUL_Y + P.PUL_B / 2.0 + 0.3)
    zc2 = P.CORD_Z - P.PUL_B / 2.0
    grip2 = (zc2 - 0.3) - ((P.CORD_Z + P.PUL_B / 2.0 + 0.5) - 10.0)       # M3 x 10 pan (parts list 25: 3 of the 5 used)
    grip3 = 10.0 - (0.8 + P.SPRING[1])
    tool1 = P.C(2.5, (x1, yh - 0.5, z1), (x1, yh - 90.0, z1))
    tool2 = P.C(3.0, (x2, y2_, P.CORD_Z + P.PUL_B / 2.0 + 3.0), (x2, y2_, P.DECK_Z0 + 60.0))
    tool3 = P.C(3.0, (P.SPRING_X, P.ANCHOR_Y[0], P.ANCHOR_TOP + 4.0), (P.SPRING_X, P.ANCHOR_Y[0], P.DECK_Z0 + 60.0))
    v_t = tool1.intersect(b1).Volume() + tool2.intersect(b1).Volume() + tool3.intersect(b1).Volume()
    ok(min(grip1, grip2, grip3) >= 4.0 and v_t < 0.01, "screws of the pulleys and the spring anchor",
       f"pulley 1: M3 x 12 countersunk from the bay side, {grip1:.1f} mm of thread in the cheek; pulley 2: M3 x 10 pan + washer from "
       f"above, {grip2:.1f} mm in the post; anchor: M3 x 10 pan + large washer over the hook, {grip3:.1f} mm in the block; "
       f"with the deck off a driver reaches all three straight (overlap {v_t:.2f} mm3)")
    # (8) ball plungers in the hub: through holes, steel nuts behind them, and a flat track for the balls on the tower wall
    track = 0.0
    for a in P.PLUNGER_DEG:
        seg = P.D(P.C(P.PLUNGER_R + 1.25, (0, P.TOWER_R_Y0 + 0.01, P.ZP), (0, P.TOWER_R_Y0 + 0.2, P.ZP)),
                  P.C(P.PLUNGER_R - 1.25, (0, P.TOWER_R_Y0 - 1, P.ZP), (0, P.TOWER_R_Y0 + 1, P.ZP))).intersect(
            P.sector(a - P.NOD_MAX - 3.0, a + P.NOD_MAX + 3.0, P.TOWER_R_Y0 - 1, P.TOWER_R_Y0 + 1))
        track += seg.intersect(b2).Volume() / seg.Volume()
    hole = sum(h4.intersect(P.C(P.PLUNGER_HOLE - 0.05, (P.PLUNGER_R * math.cos(math.radians(a)), P.BY - 0.5, P.ZP + P.PLUNGER_R * math.sin(math.radians(a))),
                                (P.PLUNGER_R * math.cos(math.radians(a)), P.HUB_FACE + 0.5, P.ZP + P.PLUNGER_R * math.sin(math.radians(a))))).Volume()
               for a in P.PLUNGER_DEG)
    seats = [P.plunger_seat(a) for a in P.PLUNGER_DEG]
    others = [P.set_screw_seat(90.0, 2.5, ys), P.set_screw_seat(P.HUB_FRONT_DEG, 3.5, ys), P.C(4.1, (0, P.HUB_FACE - 9.3, P.ZP), (0, P.HUB_FACE, P.ZP))]
    others += [P.C(1.7, (x, P.BY, z), (x, P.BY + 4.0, z)) for x, z in ((17.0 * math.cos(math.radians(a)), P.ZP + 17.0 * math.sin(math.radians(a)))
                                                                      for a in P.HUB_SCREW_DEG)]
    thin = min(s.distance(o) for s in seats for o in others)                   # plastic left between the seats of the nuts
    rim = 13.0 - P.PLUNGER_R - P.PLUNGER_HOLE                                  # ... and outside the hole of the body
    nuts = [P.about_axis(P.hexnut(P.PLUNGER_R, P.BY + 0.1, P.ZP, "y", 4.0, af=8.0), a) for a in P.PLUNGER_DEG]
    v_nut = sum(n.intersect(h4).Volume() for n in nuts)
    d_drum = min(n.translate(cq.Vector(0, P.PLUNGER_NUT[1] - 4.1, 0)).distance(drum) for n in nuts)   # nut pushed in to the end
    thread = P.BY + 4.0 - (P.HUB_FACE - P.PLUNGER_L)                           # of the nut on a body that ends at the hub face
    proud = max(0.0, P.PLUNGER_L_MAX - (P.HUB_FACE - P.BY))                    # end of the longest body over the hub face
    ok(hole < 0.01 and v_nut < 0.01 and d_drum >= 0.15 and thin >= 0.75 and rim > 1.19 and thread >= 2.0 and track / len(P.PLUNGER_DEG) > 0.999
       and P.GAUGE_T - proud >= 0.5, "ball plungers in the hub (axial play)",
       f"two M5 at r {P.PLUNGER_R}, {P.PLUNGER_DEG[0]:.0f} / {P.PLUNGER_DEG[1]:.0f} deg in {2 * P.PLUNGER_HOLE:.1f} mm through holes, a body of "
       f"{P.PLUNGER_L_MAX:.0f} mm stands {proud:.2f} mm out of the hub face and {P.GAUGE_T - proud:.2f} mm off the tower wall (need 0.5), "
       f"{rim:.1f} mm of plastic outside the hole; steel M5 nuts in the back face find their room and stay {d_drum:.2f} mm off the drum, {thread:.2f} mm of the body in the nut (the ball "
       f"presses with 7 N), {thin:.2f} mm or more to the next seat; the balls run on a flat, solid part of the tower wall over +-{P.NOD_MAX:.0f} deg "
       f"({track / len(P.PLUNGER_DEG) * 100:.1f} %). Set from the back before the hub goes on the box (assembly guide C11)")
    # (9) left V bearing and the plunger in the cap. The wire slot of the trunnion turns with the head, so on each flat the
    # contact line (fixed, at r 9.0) runs over full material only beside the slot: measured with a thin probe 0.2 mm
    # inside the surface (r 8.8, probe r 0.15), split at the middle of the bearing (y -87) into the end on the box side
    # (-87..-83) and the outer end (-91..-87). Both ends must carry on both flats at every nod, so the axis cannot tip
    h5, b5 = W["H5_trunnion_left"], W["B5_tower_cap"]
    ym = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
    rp = 0.15
    contact, ends = {}, 1e9
    for deg in range(-int(P.NOD_MAX), int(P.NOD_MAX) + 1, 10):
        tr = nod(h5, deg)
        lens = []
        for sx in (-1, 1):
            a = math.radians(-90.0 + sx * P.V_HALF)
            px, pz = 8.8 * math.cos(a), P.ZP + 8.8 * math.sin(a)
            part = [tr.intersect(P.C(rp, (px, y0, pz), (px, y1, pz))).Volume() / (math.pi * rp * rp)
                    for y0, y1 in ((P.TOWER_L_Y0, ym), (ym, P.TOWER_L_Y1))]
            lens.append(part)
            ends = min(ends, *part)
        contact[deg] = lens
    v_v = h5.intersect(b2).Volume()
    d_v = h5.distance(b2)
    gx = abs(9.0 * math.cos(math.radians(-90.0 + P.V_HALF)))
    capv = b5.intersect(P.C(P.PLUNGER_HOLE - 0.05, (0, ym, P.ZP + 9.3), (0, ym, P.ZP + 23.0))).Volume()
    nut = P.hexnut(0, ym, P.ZP + P.CAP_NUT[1] - 4.0, "z", 4.0, af=8.0)         # the push of the ball holds it against the top
    capv += nut.intersect(b5).Volume()
    d_nut = min(nut.distance(W[n]) for n in ("H5_trunnion_left", "H6_trunnion_clip", "B2_deck_towers"))
    worst9 = min(contact.items(), key=lambda kv: min(sum(v) for v in kv[1]))
    ok(v_v < 0.001 and d_v < 0.01 and gx >= P.TOWER_GROOVE_X + 1.0 and ends >= 0.4
       and min(sum(v) for lens in contact.values() for v in lens) >= 1.5 and capv < 0.01 and d_nut >= 0.4,
       "left bearing: trunnion in the V of B2, pressed by the plunger in the cap B5",
       f"two flats at +-{P.V_HALF:.0f} deg tangent to r 9.0 (the trunnion touches them, {v_v:.3f} mm3 overlap), contact lines at x +-{gx:.1f} "
       f"outside the wire groove (+-{P.TOWER_GROOVE_X}). The wire slot turns over the lines, so each flat carries on two pieces "
       f"{P.TOWER_L_Y1 - P.TOWER_L_Y0 - 1.0:.0f} mm apart (box side / outer end); shortest piece {ends:.1f} mm (need 0.4, and 1.5 on each flat), "
       f"least contact at {worst9[0]:+d} deg: " + " and ".join(f"{v[1]:.1f} + {v[0]:.1f} mm" for v in worst9[1])
       + f", at 0 deg: " + " and ".join(f"{v[1]:.1f} + {v[0]:.1f} mm" for v in contact[0])
       + f". The hole in the cap is open from the top to the bore (the ball presses the trunnion top; set from above with a hex key), and its "
       f"steel M5 nut fills the slot across the cap, {d_nut:.2f} mm from the axle, its ring and the tower")
    # (10) gap gauge T1 between the hub face and the tower wall (nod 0), clear of the balls and the upper set screw, and it comes out upward
    t1 = P.gap_gauge()
    balls = [P.C(1.25, (P.PLUNGER_R * math.cos(math.radians(a)), P.HUB_FACE, P.ZP + P.PLUNGER_R * math.sin(math.radians(a))),
                 (P.PLUNGER_R * math.cos(math.radians(a)), P.HUB_FACE + 1.3, P.ZP + P.PLUNGER_R * math.sin(math.radians(a)))) for a in P.PLUNGER_DEG]
    v_g = sum(t1.intersect(W[n]).Volume() for n in W)
    d_g = (t1.distance(h4), t1.distance(b2))
    d_gb = min(t1.distance(b) for b in balls + s2)
    v_up = sum(t1.translate(cq.Vector(0, 0, dz)).intersect(W[n]).Volume() for dz in (10.0, 30.0, 60.0) for n in W)
    ok(v_g < 0.001 and max(d_g) < 0.001 and d_gb >= 1.0 and v_up < 0.001, "gap gauge T1 (tool for F8)",
       f"{P.GAUGE_T} mm strip touches the hub face and the tower wall at x -11..-5 ({v_g:.3f} mm3 overlap), {d_gb:.1f} mm from the plunger balls "
       f"and the head of the set screw, and comes out straight up")
