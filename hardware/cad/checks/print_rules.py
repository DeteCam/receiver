"""What the printer needs: fit gaps on the 0.2 mm layers and plastic beside the loaded screws (C), print fixes of the
base that change a fit (A), closed STL files (E)."""
import math
import os

import trimesh

import printed_parts as P
from checks.common import CAD, bbox, ok

SCREW_EDGE = 3.0            # plastic beside a loaded M3 screw hole, mm


def _layers_inside(z0, z1, h=0.2):
    """How many printed layers (height h, sampled at mid height as a slicer does) lie inside the print-z range z0..z1."""
    z0, z1 = min(z0, z1), max(z0, z1)
    return sum(1 for k in range(int(z1 / h) + 2) if z0 - 1e-9 < (k + 0.5) * h < z1 + 1e-9)


def layer_checks(W):
    """Fit gaps that are made by 0.2 mm layers. A face that does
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
       f"(45 deg fillet {P.SPLIT_FILLET} mm in the corner)")
    # snap edge of the shelf clips over the SP16T board (shelf printed as it lies: print z = z - SH_Z0)
    zt = P.SP_Z0 + 1.6
    e0 = zt + P.CLIP_GAP - P.SH_Z0
    ok(on_grid(e0) and P.CLIP_GAP >= 0.2, "SP16T clips: snap edge on a layer boundary over the board",
       f"underside of the edge at print z {e0:.1f}, {P.CLIP_GAP:.1f} mm over the top of a 1.6 mm board")
    # clip groove of the trunnion (printed flange down: print z = -BY - y) against the clip H6
    g0, g1 = -P.BY - P.CLIP_GROOVE[0], -P.BY - P.CLIP_GROOVE[1]
    n = _layers_inside(g0, g1)
    clip_t = W["H6_trunnion_clip"].intersect(P.B(9.5, 10.5, -100.0, -80.0, P.ZP - 0.5, P.ZP + 0.5)).Volume()   # thickness through a 1 x 1 mm column
    ok(n * 0.2 >= clip_t + 0.2 - 1e-6, "clip groove of the trunnion as printed against the clip H6",
       f"groove y {P.CLIP_GROOVE[0]}..{P.CLIP_GROOVE[1]} = print z {g0:.2f}..{g1:.2f} = {n} layers = {n * 0.2:.1f} mm, clip {clip_t:.1f} mm "
       f"({(n * 0.2 - clip_t) / 2.0:.2f} mm each side)")


def screw_edge_checks(W):
    """A screw hole too near an edge leaves a thin wall, and the pull of the screw splits it along the print layers. The
    steel M3 screws that carry the head or the tower cover need SCREW_EDGE mm of plastic all round. In the tower walls
    of B2 this holds on the side of the nuts that takes the pull, and away from the gearbox, whose pocket is near."""
    def flange(r, angles):
        return [(r * math.cos(math.radians(a)), P.ZP + r * math.sin(math.radians(a))) for a in angles]

    # part, radius of the hole, y range without countersinks, centres (x, z), outer side only
    rows = (("H4_hub_right", 1.7, P.BY, P.BY + 4.0, flange(17.0, P.HUB_SCREW_DEG), False),
            ("H5_trunnion_left", 1.7, -P.BY - 1.4, -P.BY, flange(15.0, P.TRUN_SCREW_DEG), False),
            ("B3_tower_cover", 1.7, P.TOWER_R_Y1, P.COVER_Y1, P.COVER_PTS, False),
            ("B2_deck_towers", 1.7, P.COVER_NUT[1], P.TOWER_R_Y1, P.COVER_PTS, True))
    thin = []
    for name, r, y0, y1, holes, outer in rows:
        for x, z in holes:
            a, b = (x, y0 + 0.05, z), (x, y1 - 0.05, z)
            ring = P.D(P.C(r + SCREW_EDGE, a, b), P.C(r + 0.02, a, b))
            if outer:
                near, far = x + math.copysign(r, x), math.copysign(40.0, x)
                ring = ring.intersect(P.B(min(near, far), max(near, far), y0, y1, z - 10.0, z + 10.0))
            full = W[name].intersect(ring).Volume() / ring.Volume()
            if full < 0.999:
                thin.append(f"{name} ({x:.1f}, {z:.1f}) only {full * 100:.1f} % full")
    ok(not thin, f"at least {SCREW_EDGE:.0f} mm of plastic beside the loaded M3 screws",
       "; ".join(thin) if thin else ", ".join(f"{n[:2]} {len(h)}" for n, _, _, _, h, _ in rows) + " holes")


def base_fix_checks(W):
    """Shapes of the base that are made for the print and change a fit: battery door, wall-bracket pegs."""
    tray, deck, door, wb = W["B1_plinth_tray"], W["B2_deck_towers"], W["B4_battery_door"], W["W1_wall_bracket"]
    over = tray.intersect(P.B(-38.0, 38.0, P.PL_Y0 - 0.5, P.PL_Y0 + P.PL_WALL + 0.5, P.DECK_Z0 - 3.0, P.DECK_Z0 + 1.0)).Volume()
    bar = bbox(door.intersect(P.B(-20.0, 20.0, P.PL_Y0 + 0.2, P.PL_Y0 + P.PL_WALL - 0.2, P.DECK_Z0 - 4.0, P.DECK_Z0 + 2.0)))
    v1, v2 = door.intersect(tray).Volume(), door.intersect(deck).Volume()
    press = bbox(door)[5] - P.DECK_Z0
    ok(over < 0.01 and v1 < 0.01 and abs(P.DECK_Z0 - bar[5] - P.DOOR_GAP) < 0.01 and abs(press - P.DOOR_BUMP) < 0.01 and 0.3 <= v2 <= 4.0,
       "battery door B4 under the deck (no bridge strip over the door opening)",
       f"tray material over the opening {over:.2f} mm3; the door bar ends {P.DECK_Z0 - bar[5]:.2f} mm under the "
       f"deck underside, its two bumps press {press:.2f} mm on it (overlap with B2 {v2:.2f} mm3, with B1 {v1:.3f} mm3)")
    bad, sect, gap, rib_v, rib_top, floor = 0.0, 0.0, 1e9, 1e9, 1e9, 1e9
    e = P.PEG_TIP + P.PEG_H + P.PEG_SLOT_C * math.sqrt(2.0)                      # slot face: d + h = e (d toward -x)
    for (x, y) in P.PEG_PTS:
        rib_box = P.B(x - P.PEG_TIP - P.PEG_H - 1.0, x - P.PEG_TIP + 0.45, y - P.PEG_RIB_T / 2 - 0.01, y + P.PEG_RIB_T / 2 + 0.01,
                      P.PL_Z0 - 0.5, P.PL_Z0 + 6.0)
        peg = wb.intersect(P.B(x - 6.0, x + 6.0, y - 6.0, y + 6.0, P.PL_Z0 + 0.3, P.PL_Z0 + 5.5)).cut(rib_box)
        bad += peg.cut(P.C(4.2 - 0.09, (x, y, P.PL_Z0 - 1.0), (x, y, P.PL_Z0 + 7.0))).Volume()
        sect = peg.intersect(P.B(x - 6.0, x + 6.0, y - 6.0, y + 6.0, P.PL_Z0 + 1.0, P.PL_Z0 + 2.0)).Volume()
        # the 45 deg rib under the tip line, and its slot in the tray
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
       f"(round: {math.pi * P.PEG_R ** 2:.1f}); all of it inside r 4.11 of the r 4.2 hole; W1 x B1 {vt:.3f} mm3. A 45 deg rib "
       f"({P.PEG_RIB_T} mm, {rib_v:.1f} mm3) under the tip line up to its free end ({rib_top:.2f} mm over the shelf) in a slot of the "
       f"tray; nearest W1 to B1 over the shelf {gap:.2f} mm, tray floor over the slot at least 1.9 mm ({floor * 100:.0f} % filled)")


def _stl_volumes(name, W):
    """Volumes (mm3) of the parts that the STL file has to hold."""
    fins = {"H10a_fins_upper_x8": range(0, 16, 2), "H10b_fins_lower_x8": range(1, 16, 2), "H10c_fin_centre": (16,)}
    if name in fins:
        return [W[f"H10_fin_{k:02d}"].Volume() for k in fins[name]]
    same = [s.Volume() for n, s in W.items() if n.startswith(name.split("_")[0] + "_")]
    return same or [P.PARTS[name][0]().Volume()]                                 # the gauge T1 is a tool, not in W


def stl_files(W):
    """Every file is closed and fits the printer, and it holds its parts: one body for each part (two parts that lie on each other
    print as one), with the volume of the CAD part."""
    print("E. STL files")
    sd = os.path.join(CAD, "stl")
    for f in sorted(os.listdir(sd)):
        if not f.endswith(".stl"):
            continue
        m = trimesh.load(os.path.join(sd, f), force="mesh")
        ext = m.bounds[1] - m.bounds[0]
        got = sorted(b.volume for b in m.split(only_watertight=False))
        want = sorted(_stl_volumes(f[:-4], W))
        same = len(got) == len(want) and all(abs(a - b) <= 0.005 * b for a, b in zip(got, want))
        ok(m.is_watertight and max(ext) <= 256.0 and same, f, f"watertight {m.is_watertight}, {ext[0]:.0f} x {ext[1]:.0f} x {ext[2]:.0f} mm, "
           f"{len(m.faces)} triangles, {len(got)} of {len(want)} parts, {sum(got) / 1000.0:.2f} cm3 (CAD {sum(want) / 1000.0:.2f})")
