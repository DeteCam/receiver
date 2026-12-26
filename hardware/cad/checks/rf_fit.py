"""Section C, RF: connectors, adapters, attenuators, pigtail ends and the six cables fit into the closed head box."""
import math

import cadquery as cq
import numpy as np

import printed_parts as P
from checks.common import bbox, ok


def _chain(p0, u, pieces):
    """Cylinders (u0, u1, r) along the unit vector u from p0 (the jack's root at the board edge)."""
    p0, u = np.asarray(p0, float), np.asarray(u, float)
    return [P.C(r, tuple(p0 + u * u0), tuple(p0 + u * u1)) for (u0, u1, r) in pieces]


def _ra_plug(m, u, h):
    """Right-angle SMA plug (parts list 7) on the jack whose end face is at m: nut, neck, square body, shrink tube along h."""
    m, u, h = (np.asarray(v, float) for v in (m, u, h))
    w = P.RA_W / 2.0
    pl = cq.Plane(origin=tuple(m), xDir=tuple(u), normal=tuple(np.cross(u, h)))
    return P.U(*_chain(m, u, [P.RA_NUT, P.RA_NECK]), P.B(P.RA_BODY[0], P.RA_BODY[1], -w, w, -w, w).moved(cq.Location(pl)),
               *_chain(m + u * P.RA_AT, h, [(w - 0.1,) + P.RA_TUBE]))


def pigtail_end(name, plug=True, loose=0.0):
    """One pigtail end in its slot: hex flange behind the wall, washer and nut in front of it, attenuator 2 on B, plug.
    loose: how far the nut is turned back (it stays on the thread while the end is put in)."""
    (x, hz, yj), key = {"A": (P.PIG_A, "J1b"), "B": (P.PIG_B, "J4b")}[name]
    z, yf = P.FLOOR + hz, yj + P.PIG_THREAD
    yw = yf - P.PIG_WALL
    out = _chain((x, yf + 0.01, z), (0, 1, 0), P.PIG_BACK[:3])
    out += [P.C(3.18, (x, yj, z), (x, yf + 0.02, z)), P.C(P.PIG_NUT[2], (x, yw - P.PIG_NUT[0] - P.PIG_NUT[1] - loose, z), (x, yw - 0.01 - loose, z))]
    if name == "B":
        out += _chain((x, yj + P.SMA_JACK[1], z), (0, -1, 0), [P.ATT_HEX, P.ATT_BODY, P.ATT_END])
    if plug:
        out.append(_ra_plug(*P.rf_plugs()[key]))
    return P.U(*out)


def _adapter(p0, u):
    """Edge jack at p0 with the SMA-U.FL adapter and its U.FL plug (the thin cable leaves the plug sideways, here upward)."""
    p0, u = np.asarray(p0, float), np.asarray(u, float)
    q = p0 + u * (P.SMA_UFL[0] + 1.5)
    return P.U(*_chain(p0, u, [P.SMA_JACK, P.SMA_ADP_HEX, P.SMA_ADP_BACK, P.SMA_UFL]), P.C(0.6, tuple(q), tuple(q + [0, 0, 6.0])))


def shelf_load():
    """What is lowered into the box together with the shelf H3: SP16T, its 16 adapters, attenuator 1 and the J3 plug."""
    out = [("SP16T board", P.B(P.SP_X[0], P.SP_X[1], -P.SP_Y, P.SP_Y, P.SP_Z0, P.SP_Z0 + 1.6))]
    ports = [((P.SP_X[0], y, P.SP_ZM), (-1, 0, 0)) for y in P.SP_PORTS_B]
    ports += [((x, sg * P.SP_Y, P.SP_ZM), (0, sg, 0)) for x in P.SP_PORTS_S for sg in (-1, 1)]
    for p0, u in ports:
        out.append((f"SP16T port at {p0[0]:.0f},{p0[1]:.0f} + adapter + U.FL plug", _adapter(p0, u)))
    # the J3 plug lies toward -y: pointing up, its cable would leave 8 mm under the lid, a 7 mm bend for RG316
    out.append(("SP16T common + 6 dB attenuator 1 + right-angle plug (J3)",
                P.U(*_chain((P.SP_X[1], 0.0, P.SP_ZM), (1, 0, 0), [P.SMA_JACK, P.ATT_HEX, P.ATT_BODY, P.ATT_END]), _ra_plug(*P.rf_plugs()["J3a"]))))
    top = P.SP_Z0 + 1.6
    out.append(("dupont plugs on the SP16T header + 3 mm to bend the wires", P.B(P.SP_HDR_X - 2.6, P.SP_HDR_X + 2.6, -10.3, 10.3, top, top + 16.5 + 3.0)))
    out.append(("SP16T +5 V socket (XH, side entry) + its plug", P.B(P.SP_X[1] - 7.5, P.SP_X[1] + 5.0, P.SP_PWR_Y - 4.0, P.SP_PWR_Y + 4.0, top, top + 6.5)))
    return out


def rf_parts():
    """The RF parts in the head box as solids (bought parts; sizes read on the seller photos, see SMA_JACK .. RA_TUBE
    in rf_cabling.py): SP16T board + 17 SMA jacks, 16 SMA-U.FL adapters with their U.FL plugs, attenuator 1 + the J3 plug on
    the common port, the plugs on the control header, the jacks of the two splitters with the reference adapter (W1 sum) and the
    right-angle jumper plugs, the two pigtail ends on the floor (attenuator 2 on B)."""
    out, plugs = shelf_load(), P.rf_plugs()
    (w1a, w1b), (w2a, w2b) = P.SPLIT_Y
    (x10, x11), (x20, x21) = P.SPLIT_XS
    z = P.SPLIT_JACK
    out.append(("W1 sum + reference adapter + U.FL plug", _adapter((x11, (w1a + w1b) / 2, z), (1, 0, 0))))
    for key, x0, y, sx in (("J1a", x10, w1a + P.SPLIT_PORT, -1), ("J2a", x10, w1b - P.SPLIT_PORT, -1), ("J2b", x20, w2b - P.SPLIT_PORT, -1),
                           ("J3b", x20, w2a + P.SPLIT_PORT, -1), ("J4a", x21, (w2a + w2b) / 2, 1)):
        out.append((f"splitter port at {x0:.0f},{y:.1f} + right-angle plug {key}", P.U(*_chain((x0, y, z), (sx, 0, 0), [P.SMA_JACK]), _ra_plug(*plugs[key]))))
    for name in "AB":
        out.append((f"pigtail {name} in its slot" + (" + attenuator 2" if name == "B" else "") + f" + right-angle plug ({'J1' if name == 'A' else 'J4'})",
                    pigtail_end(name)))
    return out


def rf_checks(W, rooms):
    """The RF parts must not touch the printed head parts (box walls and lid included) or another bought part."""
    printed = [W[n] for n in ("H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H7_column", "H20_tmc_finger", "H4_hub_right",
                              "H5_trunnion_left", "H25_column_clip")]
    rp = rf_parts()
    others = [(n, P.B(*b)) for (n, b) in rooms]
    bad = []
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
            if v > 0.01 and not (n1 == "SP16T board" and n2.startswith(("SP16T", "dupont"))):
                bad.append(f"{n1} x {n2} {v:.2f} mm3")
    gaps = {n: W["H1_box_tray"].distance(sol) for (n, sol) in rp if "attenuator 1" in n or "port at" in n}
    near = min(gaps, key=gaps.get)
    ok(not bad and gaps[near] >= 0.8, "RF parts in the head box (SP16T with 16 adapters, attenuators, right-angle plugs, pigtail ends)",
       f"{len(rp)} pieces clear of the printed parts and of each other; nearest connector of the shelf and the splitters to the box "
       f"{gaps[near]:.2f} mm ({near})" if not bad else "; ".join(bad[:10]))
    # the shelf goes straight down with everything on it, past the lid bosses, the ridges of the rest blocks, the ports of
    # the carrier and the plugs of the Pico and the driver. The pigtail ends are already in their slots, their cables bent away
    tray = W["H1_box_tray"]
    load = [W["H3_sp16t_bridge"]] + [sol for (n, sol) in shelf_load() if not n.startswith(("dupont", "SP16T +5"))]
    still = [tray, W["H20_tmc_finger"], pigtail_end("A", plug=False), pigtail_end("B", plug=False)]
    still += [o for (n, o) in others if not n.startswith("splitter")]
    hit = {}
    for dz in (40.0, 30.0, 20.0, 12.0, 6.0, 3.0, 1.0, 0.5, 0.0):
        v = sum(a.translate(cq.Vector(0, 0, dz)).intersect(b).Volume() for a in load for b in still)
        if v > 0.01:
            hit[dz] = round(v, 2)
    ends = [P.SH_X[0], P.SH_X[1]]
    slack = [ends[0] - bbox(tray.intersect(P.B(ends[0] - 1.3, ends[0], -75.5, -71.0, P.SH_Z0 + 0.1, P.SH_Z0 + 0.5)))[1],
             bbox(tray.intersect(P.B(ends[1], ends[1] + 1.3, -75.5, -71.0, P.SH_Z0 + 0.1, P.SH_Z0 + 0.5)))[0] - ends[1]]
    ok(not hit and all(0.2 <= g <= 0.4 for g in slack), "SP16T shelf with its adapters and the J3 plug goes straight down onto its four rest blocks",
       f"no contact from 40 mm up to the seat; play along x {slack[0]:.2f} / {slack[1]:.2f} mm at the ridges" if not hit else f"contact {hit} (height: mm3)")


def _surface_distance(points, solids, reach=4.0):
    """Distance from each point to the nearest surface of the solids (mm, at most reach)."""
    import trimesh
    tri = []
    for s in solids:
        v, t = s.tessellate(0.05, 0.2)
        tri.append(np.array([[p.x, p.y, p.z] for p in v])[np.array(t)])
    tri = np.concatenate(tri)
    lo, hi = tri.min(axis=1) - reach, tri.max(axis=1) + reach
    out = np.full(len(points), reach)
    for i, p in enumerate(points):
        near = tri[((p >= lo) & (p <= hi)).all(axis=1)]
        if len(near):
            q = trimesh.triangles.closest_point(near, np.broadcast_to(p, (len(near), 3)))
            out[i] = min(reach, float(np.linalg.norm(q - p, axis=1).min()))
    return out


def cable_checks(W, rooms):
    """The RF cables of the head box with their real lengths (P.RF_CABLES, one possible lay with the lid closed), and the
    way in for the two pigtail ends. A cable may touch a part but not run through it; the points are 0.5 mm apart, so a cable
    that crossed a surface would have a point closer to it than its own radius."""
    printed = [W[n] for n in ("H1_box_tray", "H2_box_lid", "H3_sp16t_bridge", "H7_column", "H20_tmc_finger", "H4_hub_right", "H5_trunnion_left",
                              "H25_column_clip")]
    f = P.FLOOR
    # what hangs or lies in the way besides the RF parts: five nuts and screw tips under the lid, the 17 antenna cables that come
    # down through the lid, the WAGO 221-415 on the floor
    under = list(P.BUTTRESS_PTS) + [(19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))) for a in (90, 210, 330)]
    loose = [P.C(3.2, (x, y, P.Z_RIM - 2.4), (x, y, P.Z_RIM)) for (x, y) in under]
    loose += [P.C(1.5, (x, y, P.Z_TOP - 7.5), (x, y, P.Z_RIM)) for (x, y) in under]
    loose.append(P.C(2.6, (P.G[0], P.G[1], f + 31.0), (P.G[0], P.G[1], P.Z_RIM)))
    loose.append(P.B(*P.BUNDLE, P.Z_RIM - 3.0, P.Z_RIM))                         # they leave the lid anywhere in its hole
    loose += [P.B(x0, x0 + P.WAGO_W, y0, y0 + P.WAGO_D, f, f + P.WAGO_H) for (x0, y0, _) in P.WAGO_POS.values()]
    parts = [s for (_, s) in rf_parts()] + [P.B(*b) for (n, b) in rooms if not n.startswith("splitter")]
    parts += [P.B(*b) for (n, b) in rooms if n.startswith("splitter")] + loose
    line, r_min, gaps, off = {}, {}, {}, {}
    for name in P.RF_CABLES:
        p = P.rf_cable(name)
        line[name] = p
        rc = P.RG316_R if name.startswith("J") else P.PIG_CABLE_R
        s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        off[name] = s[-1] - P.RF_CABLES[name][0]
        a, b, c = p[:-6:2], p[3:-3:2], p[6::2]                                   # circle through points 1.5 mm apart
        ab, bc, ca = (np.linalg.norm(u, axis=1) for u in (b - a, c - b, a - c))
        r_min[name] = float((ab * bc * ca / np.maximum(2.0 * np.linalg.norm(np.cross(b - a, c - a), axis=1), 1e-9)).min())
        mid = p[(s > 4.0) & (s < s[-1] - 4.0)]                                   # its own plugs hold both ends
        gaps[name] = float(_surface_distance(mid, printed + parts).min()) - rc
    names = list(line)
    pair = {}
    for i, n1 in enumerate(names):
        for n2 in names[i + 1:]:
            rr = sum(P.RG316_R if n.startswith("J") else P.PIG_CABLE_R for n in (n1, n2))
            pair[f"{n1}-{n2}"] = float(min(np.linalg.norm(line[n2] - q, axis=1).min() for q in line[n1])) - rr
    tight = min(pair, key=pair.get)
    ok(all(abs(v) <= 4.0 for v in off.values()) and min(gaps.values()) >= 0.0 and pair[tight] >= 0.0,
       "RF cables fit into the closed box with their real lengths",
       "; ".join(f"{n} {P.RF_CABLES[n][0]:.0f} mm ({off[n]:+.1f}), {gaps[n]:.2f} mm to the nearest part" for n in names)
       + f"; closest pair {tight} {pair[tight]:.2f} mm (one possible lay, calculated)")
    # bend radius: RG316 data sheet of HUBER+SUHNER: 15 mm once, 25 mm if bent again and again
    j = {n: r for n, r in r_min.items() if n.startswith("J")}
    ok(min(j.values()) >= 15.0, "RG316 jumpers: bend radius of 15 mm (data sheet, bent once)",
       ", ".join(f"{n} {r:.1f}" for n, r in j.items()) + " mm. J2 joins two plugs 67 mm apart and has 124 mm of cable: one loop of about 13 mm "
       "is the widest there is; never fold it", warn=True)
    pig = {n: r for n, r in r_min.items() if not n.startswith("J")}
    ok(min(pig.values()) >= 5.0, "pigtail cables turn gently behind and under the carrier", ", ".join(f"{n} {r:.1f}" for n, r in pig.items()) + " mm (0.81 mm coax)")
    # the way in: A straight down; B down 3 mm in front of its seat and 7.5 mm nearer to the middle, at 10 mm over
    # it toward the corner, under the band of the back wall and the lid boss, then down. The nut is turned back 1 mm
    way = {"A": [(0.0, 0.5, h) for h in (60.0, 45.0, 30.0, 20.0, 12.0, 8.0, 5.0, 2.5, 0.0)],
           "B": [(3.0, 8.0, h) for h in (60.0, 45.0, 30.0, 20.0, 15.0, 10.0)] + [(2.0, 5.5, 10.0), (1.0, 3.0, 10.0)]
                + [(0.0, 0.5, h) for h in (10.0, 7.5, 5.0, 2.5, 0.0)]}
    still = [W["H1_box_tray"]] + [P.B(*b) for (n, b) in rooms if not n.startswith(("splitter", "USB-C power plug"))]
    hit = {}
    for name, steps in way.items():
        end = pigtail_end(name, loose=1.0)
        other = [pigtail_end("A" if name == "B" else "B")]
        for (dx, dy, dz) in steps:
            v = sum(end.translate(cq.Vector(dx, dy, dz)).intersect(o).Volume() for o in still + other)
            if v > 0.01:
                hit[f"{name} {dx:.1f}/{dy:.1f}/{dz:.1f}"] = round(v, 2)
    ok(not hit, "the two pigtail ends (attenuator 2 and the J4 plug already on B) go into their slots",
       "A straight down; B down 3 mm in front of its seat and 7.5 mm nearer to the middle, at 10 mm over it into the "
       "corner, then down; no contact" if not hit else f"contact {hit} (forward/right/height: mm3)")
