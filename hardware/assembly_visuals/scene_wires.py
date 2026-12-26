"""The wires and cables of the assembly scene: the ways they take in the box, through the left axle and in the base, and what
sits on their ends.  Points are world millimetres at nod 0.  Which wire goes where: hardware/배선표.md; the ways themselves are a
suggestion that keeps them clear of the parts (the fixed ways of the RF cables come from hardware/cad)."""
import math

import numpy as np

from bought_parts import TEST_PD_AT
from loose_jumpers import LOOSE, key_shapes
from parts_common import FLOOR, P, XH_AXIS, XH_IN, Z_SHELF, ZP, adxl_pin, pico_pin, sp_pin, sp_ports, tmc_pin
from parts_power import (BUCK_LEADS, CAP_PITCH, CAP_PORTS, MOTOR_NUTS, PD_WIRES, U2_AXIS, cap_axis, motor_nut, usb_pico_ways,
                         wago_entry)
from parts_radio import film_cable_end
from power_cable import R_P1, p1_points, switch_lead, switch_lead_desk, switch_lead_free
from scene_items import SCENE, add, add_wire
from scene_places import DECK_HINGE, G, HEAD_FRONT, OUT_END, PMAP, SP_CTRL, XH_PIN, YS, ring_pt, spine_x
from scene_style import HOUSING, TIE, WIRE
from shapes import merge, polyline_len, soft_box


# the motor cable P4 in the base lies on the floor of the front strip and is tied at the two tie points of the
# tray (printed_parts.TIE_COIL, TIE_P4): 4 wires side by side, its slack coiled round the first tie point (hardware/배선표.md
# 3절, 조립_순서.md F2). Drawn with the length of the cable (sold as 1 m), so the coil shows where the rest goes.
P4_PITCH = 1.1                     # centre distance of the 4 wires lying side by side (drawn r 0.55)
P4_COIL = (61.0, 5.0, 7.0, 9.0)    # coil of the slack: centre x, y, end radius, half the straight; its left straight (x 54)
                                   # lies over the tie block TIE_COIL (the strap runs along x under it)
P4_TURNS = 4                       # turns of the coil (so that the drawn cable is about 1 m: 0.85..0.91 m with 3 turns)
P4_LAYER = 1.15                    # a later turn lies on the one under it
P4_SLOPE = 0.8                     # the cable rises or falls at most this much per mm along its way


MOTOR_DROP_X = -33.0               # the 4 wires go up here, in the pocket of the deck beside the connector of the motor (MOTOR_CONN_X)
MOTOR_CONN = (-26.4, P.MOTOR_BOT + 5.1)      # x where the wires go into its plug, height of its pins


def motor_pin_y(i):
    """y of wire i of the motor cable in the plug of the motor."""
    return P.MOTOR_Y + (i - 1.5) * 2.6


def chaikin(pts, n=3):
    """Corner cutting with the two ends kept (the drawn way of the motor cable between its fixed points)."""
    p = np.asarray(pts, float)
    for _ in range(n):
        q = [p[0]]
        for a, b in zip(p[:-1], p[1:]):
            q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        q.append(p[-1])
        p = np.asarray(q)
    return p


def resample(pts, step=1.0):
    p = np.asarray(pts, float)
    d = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    s = np.linspace(0.0, d[-1], max(2, int(round(d[-1] / step)) + 1))
    return np.column_stack([np.interp(s, d, p[:, k]) for k in range(p.shape[1])])


def p4_centre():
    """Centre line (x, y) of the motor cable on the tray floor: from the drop slot of the deck along the room side of the
    front strip (clear of the PD trigger walls, the S6 bosses and the wall-bracket peg boss), the coil round TIE_COIL,
    on past WAGO E and under the power switch, along x over TIE_P4 and on under the motor to the pocket on its -x side,
    where its connector is (the bought motor)."""
    cx, cy, rr, hl = P4_COIL
    x0 = cx - rr
    a = chaikin([(48.8, -84.0), (53.5, -77.0), (60.3, -66.0), (60.3, -63.0), (61.4, -50.0), (61.4, -21.0), (59.0, -14.0),
                 (x0, cy - hl)])
    coil = []
    for _ in range(P4_TURNS):
        coil += [(x0, y) for y in np.linspace(cy - hl, cy + hl, 19)]
        coil += [(cx + rr * math.cos(t), cy + hl + rr * math.sin(t)) for t in np.linspace(math.pi, 0.0, 23)]
        coil += [(cx + rr, y) for y in np.linspace(cy + hl, cy - hl, 19)]
        coil += [(cx + rr * math.cos(t), cy - hl + rr * math.sin(t)) for t in np.linspace(0.0, -math.pi, 23)]
    coil += [(x0, y) for y in np.linspace(cy - hl, cy + hl, 19)]
    b = chaikin([(x0, cy + hl), (x0, 22.0), (56.0, 29.0), (59.5, 35.0), (59.5, 40.0), (61.0, 47.0), (61.0, 86.0), (60.0, 94.0),
                 (52.0, 102.0), (42.0, 109.5), (37.0, 112.0), (P.TIE_P4[0] - 5.0, P.TIE_P4[1]), (18.0, 112.4), (0.0, 114.0),
                 (-14.0, 116.0), (-22.0, P.MOTOR_Y), (-27.0, P.MOTOR_Y)])
    out = []
    for q in list(resample(a)) + list(resample(coil)) + list(resample(b)):
        if not out or np.linalg.norm(np.subtract(q, out[-1])) > 0.3:
            out.append(np.asarray(q, float))
    return np.asarray(out)


def p4_drape(c, nr, zf0, z_start):
    """z of the centre line: on the floor (or on a tie block, or on the cable P1, where any of the 4 wires is over it), a later
    pass on top of an earlier one, never steeper than P4_SLOPE, starting at the drop end (z_start)."""
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    half = 1.5 * P4_PITCH + 0.55
    base = np.full(len(c), zf0 + 0.55)
    for tx, ty in (P.TIE_COIL, P.TIE_P4):
        on = np.zeros(len(c), bool)
        for i in range(4):
            w = c + (i - 1.5) * P4_PITCH * nr
            on |= (np.abs(w[:, 0] - tx) < 4.5 + 1.15) & (np.abs(w[:, 1] - ty) < 4.5 + 1.15)   # clear of the block edge
        base[on] = zf0 + 3.4 + 0.55
    p1, reach = p1_points(), R_P1 + 0.55
    for i in range(4):
        w = c + (i - 1.5) * P4_PITCH * nr
        d = np.linalg.norm(w[:, None, :] - p1[None, :, :2], axis=2)
        top = np.where(d < reach, p1[None, :, 2] + np.sqrt(np.maximum(reach ** 2 - d ** 2, 0.0)), -1e9)
        base = np.maximum(base, top.max(axis=1))
    z = base.copy()
    for _ in range(20):                                  # each pass can lift a turn one layer; stop when nothing moves
        prev = z.copy()
        tgt = base.copy()
        for i in range(len(c)):
            j = np.nonzero(s < s[i] - 12.0)[0]
            if len(j):
                near = j[np.linalg.norm(c[j] - c[i], axis=1) < 2.0 * half + 0.2]
                if len(near):
                    tgt[i] = max(tgt[i], z[near].max() + P4_LAYER)
        tgt[0] = z_start
        z = tgt.copy()
        for i in range(1, len(c)):
            z[i] = max(z[i], z[i - 1] - P4_SLOPE * (s[i] - s[i - 1]))
        for i in range(len(c) - 2, -1, -1):
            z[i] = max(z[i], z[i + 1] - P4_SLOPE * (s[i + 1] - s[i]))
        z[0] = z_start
        if np.abs(z - prev).max() < 1e-6:
            break
    return z


def motor_tails(zf0, z_start):
    """The 4 wires of P4 on the tray floor (wire i = bmot{i}, i = 0 on the -x side at the drop slot), each from just after
    the drop end to the pocket beside the motor, and the two cable ties round them."""
    c = p4_centre()
    t = np.gradient(c, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    nr = np.column_stack([t[:, 1], -t[:, 0]])            # right of the way (wire 0 on the left = -x at the start)
    z = p4_drape(c, nr, zf0, z_start)
    wires = []
    for i in range(4):
        o = (i - 1.5) * P4_PITCH
        w = np.column_stack([c + o * nr, z])
        y = motor_pin_y(i)
        w = list(w[2:]) + [(MOTOR_DROP_X + 1.5, y, zf0 + 0.8), (MOTOR_DROP_X, y, zf0 + 4.0), (MOTOR_DROP_X, y, P.DECK_Z0 - 6.0)]
        wires.append(np.asarray(w, float))
    ties = {}
    # TIE_P4: the strap through the tunnel along y, round the cable that runs along x on the block
    tx, ty = P.TIE_P4
    ztop = max(z[(np.abs(c[:, 0] - tx) < 2.0) & (np.abs(c[:, 1] - ty) < 3.0)]) + 0.55 + 0.6
    ties["tie_p4"] = [(tx, ty - 5.2, zf0 + 1.4), (tx, ty + 5.2, zf0 + 1.4), (tx, ty + 5.2, ztop), (tx, ty - 5.2, ztop),
                      (tx, ty - 5.2, zf0 + 1.4)]
    tx, ty = P.TIE_COIL
    ztop = max(z[(np.abs(c[:, 0] - tx) < 2.0) & (np.abs(c[:, 1] - ty) < 3.0)]) + 0.55 + 0.6
    ties["tie_coil"] = [(tx - 5.2, ty, zf0 + 1.4), (tx + 5.2, ty, zf0 + 1.4), (tx + 5.2, ty, ztop), (tx - 5.2, ty, ztop),
                        (tx - 5.2, ty, zf0 + 1.4)]
    return wires, ties


UFL_LANE = -107.1                  # height of the antenna cables in the box: under the plugs and rails on the lid, over the SP16T's jacks


# where each antenna cable goes down through the hole of the bundle: x, and y from the spine line. The lower ones that come from the
# front bend over the front edge of the hole, 7 and 9 over its back edge; the middle stays free for the upper ones and the reference
DROP = {15: (-39.9, 0.0), 1: (-39.9, 1.3), 13: (-39.9, -1.3), 3: (-39.9, 2.6), 11: (-39.9, -2.6), 5: (-41.1, 1.9), 7: (-49.5, 0.8), 9: (-49.5, -0.8),
        0: (-43.0, 0.9), 14: (-43.0, -0.9), 2: (-44.6, 1.7), 16: (-44.6, 0.0), 12: (-44.6, -1.7), 4: (-46.2, 1.9), 10: (-46.2, -1.9),
        6: (-46.6, 0.6), 8: (-47.6, -0.7)}


def antenna_cables():
    """Film -> spine in its tier plane -> bundle -> box -> port of the SP16T (cable layout "back2" of the simulation)."""
    ports, zs = sp_ports(), Z_SHELF + 0.8
    for k in range(17):
        zt = 0.0 if k == 16 else P.tier_z(k)           # the cable lies on its plate (upper +40, lower -40, centre 0)
        gx, gy = DROP[k][0], YS + DROP[k][1]
        if k == 16:
            pts = [film_cable_end(k), (0.0, YS, 0.0)]
        else:
            x, y = ring_pt(k, 53.0)
            pts = [film_cable_end(k), (spine_x(k), gy, zt)]        # from the solder of the film, over the plate to the spine
            if k % 2 and spine_x(k) < -40.0:           # the lower plate: the bundle lies between two rails, open toward +x and -x
                pts[1:] = [(-52.5 if x < -40.0 else -34.5, YS + math.copysign(8.5, y), zt)]
        if k % 2:                                      # down over the front or the back edge of the hole in the lower plate
            pts += [(gx + (3.0 if gx > G[0] else -2.4), gy, zt), (gx, gy, zt - 3.6)]
        else:
            pts += [(gx, gy, zt), (gx, gy, zt - 1.0)]
        pts += [(gx, gy, P.Z_TOP - 4.0), (G[0] + 0.5 * (k % 4), YS, UFL_LANE + 3.0)]
        if k < 16:                                     # the plug snaps on along the axis of the adapter, the cable leaves upward
            (p, d) = ports[PMAP[k]]
            d = np.array([d[0], d[1], 0.0])
            tip = np.array([p[0], p[1], zs]) + (P.SMA_UFL[1] + 0.4) * d
            pts += [(tip[0] * 0.6 + G[0] * 0.4, tip[1] * 0.6 + YS * 0.4, UFL_LANE), tuple(tip + 0.6 * d + [0, 0, 6.0]), tuple(tip + 0.3 * d + [0, 0, 1.0])]
        else:
            d = np.array([1.0, 0.0, 0.0])
            y = (P.SPLIT_Y[0][0] + P.SPLIT_Y[0][1]) / 2.0
            pts += [(-41, 14, -96.0), (-28, 30, -95.0), (30, 31, -95.0), (47, 33, -95.4), (P.SPLIT_XS[0][1] + P.SMA_UFL[1] + 1.2, y + 2.0, P.SPLIT_JACK + 0.6)]
        add_wire(f"ufl_{k:02d}", pts, WIRE["coax"], r=0.55, group="head", k=0.55, ends=(None, "ufl"), plug=-d)


def jumpers():
    """The SMA jumpers J1..J4 where the CAD has them: J1 splitter 1 - pigtail A, J2 splitter 1 - splitter 2, J3 attenuator 1 -
    splitter 2, J4 splitter 2 - attenuator 2 on pigtail B.  Their plugs are bought parts (bought_parts.JUMPER_PLUGS).
    jumperN_park: J1, J3 and J4 with one end loose, until the lid comes (loose_jumpers.py)."""
    look = dict(r=P.RG316_R, group="head", ends=(None, None))
    for i in range(1, 5):
        add_wire(f"jumper{i}", P.rf_cable(f"J{i}", 3.0), WIRE["rg316"], **look)
    for n in LOOSE:
        keys = key_shapes(n)
        add_wire(f"{n}_park", keys[0], WIRE["rg316"], k=0.0, **look).keys = keys


SP_LANE = -109.4                   # height of the control wires over the board of the SP16T (its parts end at -110, the lid rails at -106)
UNDER_SHELF = P.SH_Z0 - 1.2        # height of a wire that passes under the SP16T shelf (its underside is SH_Z0, -119.0)


def signal_wires():
    """The Dupont wires in the box: Pico -> SP16T, TMC2209, ADXL345."""
    dup = []
    # D1..D10 are ten strands of the 40-strand ribbon, torn off in one piece at its black end: the order of the colours is the
    # order of the pins on the Pico (black on pin 3, white on 4 ... brown on 14; hardware/배선표.md 1.1).  Only there red and
    # orange are signals.  Every Dupont end leaves its 14 mm housing 8 mm above the pin top, so the wire goes straight up that far
    cols = ["white", "grey", "purple", "blue", "green", "yellow", "orange", "red", "brown"]
    up = np.array([0.0, 0.0, 9.0])
    dd = ("dupont", "dupont")
    pico_sp = [(4, 1), (5, 2), (6, 3), (7, 4), (9, 5), (10, 6), (11, 7), (12, 8), (14, 9)]
    for i, (pn, ct) in enumerate(pico_sp):
        a = pico_pin(pn)
        b = sp_pin(*SP_CTRL[ct])
        dup.append((f"dup_sp{ct}", a, b, cols[i]))
    dup.append(("dup_spgnd", pico_pin(3), sp_pin(8, "L"), "black"))
    for i, (nm, a, b, c) in enumerate(dup):                  # flat over the SP16T, under the rails of the lid and the column
        over = np.array([0.0, 0.0, 9.9 if b[0] < -27.5 else 8.7])          # the outer row passes over the plugs of the inner row
        z = SP_LANE + 1.1 * (i % 3)
        pts = [a, a + up, [34.0, 0.92 * a[1] + 1.0, z - 2.0], [17.0, 0.45 * a[1] + 0.3 * b[1] + 4.0, z], [-9.0, 0.8 * b[1] + 1.5, z + 0.8],
               [-20.0, b[1], -98.6 + (0.9 if b[0] < -27.5 else 0.0)], b + over, b]
        add_wire(nm, pts, WIRE[c], r=0.65, group="head", ends=dd)
        f = (a[1] - 26.05) / 2.54                             # standing up in a loose fan (a row of colours), the far plug free
        park = [a, a + up, a + [-1.5, 0.5 * f, 23], a + [-3.5, 1.3 * f, 38]]
        add_wire(nm + "_park", park, WIRE[c], r=0.65, group="head", ends=dd)
    tmc_w = [("dup_en", 15, "EN", "purple"), ("dup_step", 16, "STEP", "grey"), ("dup_dir", 17, "DIR", "white"),
             ("dup_tgnd", 18, "GND_L", "black")]             # four strands of the 10 cm ribbon in one piece, on pins side by side
    for nm, pn, tp, c in tmc_w:
        a, b = pico_pin(pn), tmc_pin(tp)
        add_wire(nm, [a, a + up, [(a[0] + b[0]) / 2 - 3, (a[1] + b[1]) / 2, b[2] + 12.5], b + up, b], WIRE[c], 0.65, "head", ends=dd)
    # D11..D15 are on the TMC2209 before it goes into the box (C5); their other ends stand up until C8
    for i, (nm, tp, c) in enumerate([(w[0], w[2], w[3]) for w in tmc_w] + [("dup_3v3", "VDD", "orange")]):
        b = tmc_pin(tp)
        add_wire(nm + "_park", [b + [-4.0 - 1.5 * i, -8.0 + 1.2 * i, 44.0 + i], b + [-1.5, -2.5, 26.0], b + up, b], WIRE[c], 0.65, "head", ends=dd)
    a, b1, b2 = pico_pin(36), tmc_pin("VDD"), adxl_pin("VCC")
    y = a + [-4, 0, 15]
    low = np.array([0.0, 0.0, 9.3])                          # the plugs on the tilt sensor stand 4 mm under the shelf
    add_wire("dup_3v3", [a, a + up, y, b1 + up, b1], WIRE["orange"], 0.65, "head", ends=dd)
    add_wire("dup_3v3b", [y, (45.0, 20.5, -112.8), (36.0, 28.0, -115.5), (28.5, 34.5, UNDER_SHELF), (15.0, 45.0, UNDER_SHELF - 0.4), b2 + low, b2],
             WIRE["orange"], 0.65, "head", ends=(None, "dupont"))
    for nm, pn, ap, c in [("dup_sda", 19, "SDA", "green"), ("dup_scl", 20, "SCL", "blue"), ("dup_agnd", 38, "GND", "black")]:
        a, b = pico_pin(pn), adxl_pin(ap)
        if nm == "dup_agnd":
            way = [(48.0, 17.0, -113.5), (36.0, 25.5, -115.5), (27.5, 32.0, UNDER_SHELF), (12.0, 44.0, UNDER_SHELF - 0.4)]
        else:
            way = [(a[0] - 5.0, a[1], UNDER_SHELF + 1.3), (29.0, (a[1] + b[1]) / 2, UNDER_SHELF)]
        add_wire(nm, [a, a + up] + way + [b + low, b], WIRE[c], 0.65, "head", ends=dd)


def fz(x, y, dz):
    """A point dz above the floor of the box."""
    return np.array([x, y, FLOOR + dz])


def into(w, k):
    """The last two points of a wire that ends in port k of WAGO w (it enters level)."""
    e = wago_entry(w, k)
    return [e + [0, 3.0 * P.WAGO_POS[w][2], 0.3], e]


def follow(it, reach, at_end=True):
    """Lets only the last `reach` mm of a wire before its end follow the part in which it is plugged; the rest stays where it lies."""
    s = polyline_len(it.curve)
    u = np.clip(1.0 - (s[-1] - s if at_end else s) / reach, 0.0, 1.0)
    it.sw = u * u * (3.0 - 2.0 * u)


def pigtail_ways():
    """The thin coax of the two pigtails while their SMA ends go into the slots of the holder and the CM4 board is still in
    the hand (C3b): pigtails_lo is A, pigtails_out B, pigtails_on B with its end held PIG_ASIDE beside the slot.  Their last point is
    on the AX210 and rides with the board (assembly_steps.STRETCH).  While B goes in, the board is held BOARD_FWD to the front, off the
    slot (pigtails_on, pigtails_fwd_on); pigtails_mid_on is half way back."""
    for name, nm, aside, fwd in (("pigtails_lo", "A", (0.0, 0.0), 0.0), ("pigtails_out", "B", (0.0, 0.0), 0.0), ("pigtails_on", "B", PIG_ASIDE, BOARD_FWD),
                                 ("pigtails_fwd_on", "B", (0.0, 0.0), BOARD_FWD), ("pigtails_mid_on", "B", (0.0, 0.0), BOARD_FWD / 2.0)):
        pts = np.asarray(P.rf_cable(nm), float)[::3].copy()
        s = polyline_len(pts)
        u = np.clip(1.0 - s / 35.0, 0.0, 1.0)
        pts[:, :2] += np.outer(u * u * (3.0 - 2.0 * u), aside)
        pts[:, 0] += s / s[-1] * fwd
        it = add_wire(name, pts, (0.05, 0.05, 0.06), P.PIG_CABLE_R + 0.05, "head")
        s = polyline_len(it.curve)
        it.sw = s / s[-1]                                                       # evenly: the coax gets as little longer as it can


PIG_ASIDE = (3.0, 8.0)              # B is let down this far to the front and to the right of its slot, round the corner post
BOARD_FWD = 15.0                    # the board over the box is held this far to the front meanwhile: the plug of U2 hides the slot


def power_wires():
    """USB and power in the box.  Laid so that they do not tangle (hardware/배선표.md 2.4 says which port, not which way;
    these ways are a suggestion): the four leads of the buck lie on the floor of the alley between the WAGO row and the buck, the
    two wires to the TMC2209 run above them, U2 comes over WAGO A and B."""
    down, rest = usb_pico_ways()
    follow(add_wire("usb_pico", down, WIRE["black"], 1.75, "head", ends=(None, None)), 80.0, at_end=False)
    fwd = SCENE["usb_pico"].curve.copy()                                    # ... while the board is held BOARD_FWD to the front (C3b):
    u = np.clip(1.0 - polyline_len(fwd) / 34.0, 0.0, 1.0)                   # only what is over the rim of the box goes with its plug
    fwd[:, 0] += u * u * (3.0 - 2.0 * u) * BOARD_FWD
    follow(add_wire("usb_pico_fwd_on", fwd[::2], WIRE["black"], 1.75, "head", ends=(None, None)), 80.0, at_end=False)
    follow(add_wire("usb_pico_end", rest, WIRE["black"], 1.75, "head", ends=(None, None)), 50.0)
    red, blk, bare = WIRE["red"], WIRE["black"], (None, "strip")
    # the bought buck: red + in, black - in, black - out, yellow + out, 5 mm apart in the middle of its long side
    x, y = P.BUCK_C[0], P.BUCK_C[1] - P.BUCK[1] / 2.0 + 0.5
    x_in, x_ing, x_outg, x_out = (x + d for d in BUCK_LEADS)
    add_wire("buck_in", [fz(x_in, y, 6), fz(x_in - 0.3, 24.6, 6.5), fz(-47.0, 16.0, 6.5), fz(-53.5, 9.5, 5.0)] + into("A", 1),
             red, 0.9, "head", ends=bare)
    add_wire("buck_in_g", [fz(x_ing, y, 6), fz(x_ing + 0.5, 24.8, 8.5), fz(-29.5, 23.5, 11.0), fz(-24.5, 18.0, 10.0), fz(-21.0, 10.5, 5.5)]
             + into("B", 1), blk, 0.9, "head", ends=bare)
    # the two output leads cross once: yellow goes over black
    add_wire("buck_out", [fz(x_out, y, 6), fz(-23.2, 23.5, 7.4), fz(-18.0, 20.0, 7.4), fz(-9.0, 17.8, 5.0), fz(-2.0, 17.0, 4.5), fz(4.0, 13.8, 4.5),
                          fz(6.1, 9.5, 4.0)] + into("C", 0), WIRE["yellow"], 0.9, "head", ends=bare)
    add_wire("buck_out_g", [fz(x_outg, y, 6), fz(x_outg + 0.6, 24.6, 3.6), fz(-22.0, 22.9, 3.0), fz(-12.0, 22.8, 3.4), fz(1.0, 22.8, 4.0),
                            fz(5.5, 22.8, 4.0)] + into("D", 0), blk, 0.9, "head", ends=bare)
    up = np.array([0.0, 0.0, 9.0])
    bv, bg = tmc_pin("VM"), tmc_pin("GND_M")
    e = wago_entry("A", 2)
    add_wire("pw_vm", [e, e + [0, 3, 0.5], fz(-45.5, 11.0, 9.0), fz(-38.0, 13.8, 12.5), fz(-10.0, 13.8, 12.5), fz(22.0, 13.8, 12.5),
                       fz(32.3, 14.8, 12.5), fz(35.2, 19.5, 12.0), fz(35.2, 42.0, 12.0), fz(35.8, 53.0, 15.0), fz(37.8, 58.6, 24.0),
                       bv + up, bv], red, 0.7, "head", ends=("strip", "dupont"))
    e = wago_entry("B", 2)
    add_wire("pw_vmg", [e, e + [0, 3, 0.5], fz(-13.0, 9.8, 8.5), fz(-7.0, 11.0, 12.5), fz(22.0, 11.0, 12.5), fz(33.8, 11.8, 12.5),
                        fz(36.9, 16.0, 12.0), fz(36.9, 42.0, 12.0), fz(37.3, 51.0, 14.5), fz(40.0, 56.0, 23.0), bg + up, bg],
             blk, 0.7, "head", ends=("strip", "dupont"))
    for nm, b, c, d in (("pw_vm_park", bv, red, 0.0), ("pw_vmg_park", bg, blk, 2.5)):       # L1, L2: on the TMC2209 from C5 on
        add_wire(nm, [b + [-10.0 - d, -14.0 - d, 47.0], b + [-3.0, -5.0, 30.0], b + up, b], c, 0.7, "head", ends=("strip", "dupont"))
    # U2: the bought right-angle USB-C plug lets its cable go toward +y over WAGO A; its two wires go on over WAGO A and B
    u = U2_AXIS
    add_wire("pw_usbc", [u + [0.8, 0, 0.2], fz(u[0] + 1.0, -3.6, 12.3), fz(-48.0, -1.6, 11.6), fz(-30.0, -3.0, 11.0), fz(-4.0, -3.0, 11.0),
                         fz(1.4, 2.6, 10.8), fz(5.0, 9.6, 9.6), fz(10.9, 10.4, 7.0)] + into("C", 1), red, 0.8, "head", ends=bare)
    for nm, dx, c in (("pw_usbc_park", 0.8, red), ("pw_usbcg_park", -0.8, blk)):           # ... from C3 to C9 they stand up out of the way
        add_wire(nm, [u + [dx, 0, 0.2], u + [1.2 * dx, 8.0, 1.5], u + [3.0 + 2.0 * dx, 15.0, 9.0], u + [6.0 + 3.0 * dx, 19.0, 21.0],
                      u + [8.0 + 4.0 * dx, 20.0, 34.0]], c, 0.8, "head", ends=bare)
    add_wire("pw_usbcg", [u + [-0.8, 0, -0.2], fz(u[0] - 0.6, -2.4, 12.1), fz(-49.0, 0.4, 11.4), fz(-30.0, -1.1, 10.9), fz(-4.0, -1.1, 10.9),
                          fz(0.2, 4.4, 10.6), fz(4.2, 12.6, 9.6), fz(9.0, 17.6, 8.4), fz(12.4, 21.8, 5.2)] + into("D", 1), blk, 0.8, "head",
             ends=bare)
    cap0, zs = cap_axis(), Z_SHELF
    # C1's legs in their sleeves (1.6 mm, from the leftover black 22 AWG wire) from the can straight into the facing
    # end ports: + to WAGO A port 4 (B-side end), - (stripe) to WAGO B port 0 (A-side end)
    for nm, sg, (w, k) in zip(("pw_cap", "pw_capg"), (-1.0, 1.0), CAP_PORTS):
        e = wago_entry(w, k)
        lx = cap0[0] + sg * CAP_PITCH / 2.0
        add_wire(nm, [(lx, cap0[1] + 0.5, cap0[2]), (lx, cap0[1] - 1.5, cap0[2]), (e[0], e[1] + 1.5, e[2]), e], WIRE["black"], 0.8, "head",
                 k=0.5, ends=bare)
    # X1 to the XH socket of the SP16T at its seller-photo place (XH_Y): the red wire turns back over WAGO C (its
    # ports face +y), the black one comes straight from WAGO D; both pass under the two wires to the TMC2209 and under
    # attenuator 1, climb beside the +x edge of the shelf (clear of the shelf while it is lowered 3.5 mm further to +x, C10b)
    # over the tall sockets of the CM4 board, and the plug goes in sideways, toward -x.  + is the far pin of the two (XH_PIN),
    # so the red wire crosses over the black one on the way up
    xz = zs + 1.6 + XH_AXIS
    xm = P.SP_X[1] - XH_IN                                     # mouth of the socket
    for nm, w, k, c, low, up, park in [
            ("pw_xh", "C", 3, "red", [fz(24.3, 10.2, 7.5), fz(24.9, 7.4, 11.4), fz(26.5, 0.0, 13.2), fz(29.5, -8.0, 18.2)],
             [(31.5, -14.5, -115.4), (32.8, -19.0, -112.6), (33.0, -25.0, xz - 1.0), (30.0, -30.2, xz)],
             [(31.5, -14.5, -116.0), (32.2, -20.5, -110.0), (33.4, -23.5, -103.5)]),
            ("pw_xhg", "D", 3, "black", [fz(25.6, 18.0, 4.3), fz(26.6, 12.0, 5.1), fz(27.7, 5.0, 9.2), fz(28.6, -1.0, 12.7), fz(31.3, -8.5, 18.2)],
             [(33.2, -14.5, -116.4), (32.2, -19.5, -115.4), (31.2, -23.5, xz - 3.2), (28.6, -27.2, xz - 0.8)],
             [(33.2, -14.5, -116.0), (34.2, -20.0, -110.0), (35.6, -22.5, -103.5)])]:
        e = wago_entry(w, k)
        sg = P.WAGO_POS[w][2]
        low = [e, e + [0, 3 * sg, 0.3]] + low
        y = XH_PIN[nm]
        add_wire(nm, low + up + [(xm + 3.5, y, xz), (xm - 2.5, y, xz)], WIRE[c], 0.7, "head", ends=("strip", "xh"))
        add_wire(nm + "_park", low + park, WIRE[c], 0.7, "head", ends=("strip", "xh"))
    # P2 and P3 are plugged in C9 with the other power wires, while every WAGO can be reached
    # (from C10b on the shelf with the SP16T covers WAGO B and four of the five ports of WAGO C).  So they lie under the shelf:
    # side by side over the heat sink of the CM4 (its top is 21.6 mm over the floor) where the shelf has its big window, under the
    # solid strip of the plate by the wall (underside 23.65) and through the hole in the wall.  Until the hollow trunnion is on
    # (C12) their free ends stick out of that hole (x9v_park, xgnd_park); the trunnion is threaded over them and they leave
    # through its slot
    for name, w, k, dx, c in (("x9v", "A", 0, -1.1, red), ("xgnd", "B", 3, 1.1, blk)):      # port 0 of B is the capacitor's (C1 -)
        e = wago_entry(w, k)
        way = [e, e + [0, 3, 0.3], e + [0.1, 4.3, 4.5], e + [1.5, 2.4, 9.5], fz(dx + SINK_LANE, -14.0, 21.6)]
        add_wire(name, way + through_wall(dx, False), c, 0.9, "head", ends=("strip", None))
        add_wire(name + "_park", way + through_wall(dx, True), c, 0.9, "head", ends=("strip", "strip"))


SINK_LANE = -4.6                    # x of the middle of the six wires over the heat sink: under the big window of the shelf


def through_wall(dx, park):
    """From the heat sink of the CM4 through the hole in the left wall: out of the hole (park, C9), or through the hollow
    trunnion and down out of its slot (from C12 on)."""
    way = [fz(dx + SINK_LANE, -27.0, 22.6), fz(dx + SINK_LANE, -52.0, 22.6), fz(dx, -65.0, 22.5), fz(dx, -71.0, 22.5), fz(dx, -77.5, 23.2)]
    if park:
        return way + [fz(dx * 1.1, -88.0, 22.6), fz(dx * 1.4, -99.0, 21.4)]
    return way + [np.array([dx * 0.6, -84.5, ZP - 3.5]), OUT_END + [dx * 0.45, 0, 0]]


# the motor cable P4 ends in bare wires; four WAGO 221-412 beside the buck join each of them to a Dupont jumper that was
# cut at one end (D19..D22, hardware/배선표.md 2.5).  Order of the four: 2B 2A 1A 1B (the pins of the TMC2209 from VM on)
MOTOR_PHASES = ("2B", "2A", "1A", "1B")
MOTOR_COLOURS = ("blue", "red", "black", "green")            # of the motor cable (assumed: seller drawing, not seen on the bought cable)
JUMPER_COLOURS = ("blue", "purple", "white", "green")        # of D19..D22 (free choice, but never red, orange or black)


def motor_wires():
    """D19..D22 from the TMC2209 to the WAGO 221-412 (xmot0..3; _loose: their free ends lie beside the TMC2209 until the first
    power test is done) and the motor cable P4 from there through the left axle (xp4_0..3; _park: before the axle is on)."""
    for i, phase in enumerate(MOTOR_PHASES):
        for_p4, for_d = motor_nut(phase)[1]
        back = MOTOR_NUTS[phase][0] == 0                     # the two at the back: their wires go over the two in front
        c = WIRE[JUMPER_COLOURS[i]]
        a = tmc_pin(phase)

        def nut_end(q, side):                                # the last points of a wire that goes into a WAGO at q, from the room side
            if back:
                return [fz(-12.0, q[1] + side, 19.4 + 0.6 * (i % 2)), fz(-34.5, q[1] + side, 19.0 + 0.6 * (i % 2)),
                        np.array([-40.3, q[1], max(q[2] + 4.0, FLOOR + 9.0)]), q + [3.0, 0, 0.3], q]
            return [q + [7.0, side, 1.2], q + [3.0, 0, 0.3], q]
        lane, by = 67.0 + 1.5 * i, 60.6 + 1.35 * i           # by: past the block of the tray that carries the shelf (y 66 and up)
        add_wire(f"xmot{i}", [a, a + [0, 0, 9.0], (a[0] - 5.0, 61.0 + 1.2 * i, a[2] + 11.0), (31.0, by, FLOOR + 22.0), (18.0, by, FLOOR + 21.0), (6.0, lane, FLOOR + 19.5)]
                 + nut_end(for_d, 0.6), c, 0.65, "head", ends=(None, "strip"))
        x, y = LOOSE_X0 + 2.7 * i, LOOSE_Y0
        add_wire(f"xmot{i}_loose", [(x, y + 6.0, FLOOR + 1.4), (x, y + 14.0, FLOOR + 1.4), (x - 0.4, y + 15.0, FLOOR + 3.2),
                                    (x - 4.0, 61.6 + 0.4 * i, FLOOR + 8.0 + i), (18.0, by, FLOOR + 12.0 + i), (6.0, lane, FLOOR + 14.0 + i)] + nut_end(for_d, 0.6), c, 0.65, "head",
                 ends=(None, "strip"))
        # P4: over the buck and the heat sink, two wires on each side of P2 and P3
        dx = (-4.5, -3.2, 3.2, 4.5)[i]
        q = for_p4
        if back:
            way = [q, q + [3.0, 0, 0.3], np.array([-39.4, q[1] - 1.0, FLOOR + 17.0]), fz(-36.0, 57.5, 22.3), fz(-24.0 + 2.0 * i, 40.0, 22.3)]
        else:
            way = [q, q + [3.0, 0, 0.3], np.array([-10.5, q[1] - 1.0, FLOOR + 16.0 + i]), fz(-10.0, 58.0, 22.0), fz(-9.0 + 2.0 * i, 40.0, 22.4)]
        way += [fz(dx * 1.4 - 4.4, 16.0, 21.6), fz(dx + SINK_LANE, -14.0, 22.4)]
        mc = WIRE[MOTOR_COLOURS[i]]
        add_wire(f"xp4_{i}", way + through_wall(dx, False), mc, 0.55, "head", ends=("strip", None))
        add_wire(f"xp4_{i}_park", way + through_wall(dx, True), mc, 0.55, "head", ends=("strip", None))
    pins, zb = [tmc_pin(p) for p in MOTOR_PHASES], tmc_pin("2B")[2] - 6.0          # the four single Dupont housings of D19..D22
    add("motor_plug_tmc", merge(*[soft_box(q[0] - 1.25, q[0] + 1.25, q[1] - 1.25, q[1] + 1.25, zb, zb + 14.0, 0.2) for q in pins]), HOUSING, group="head")
    add("motor_plug_tmc_loose", merge(*[soft_box(LOOSE_X0 + 2.7 * i - 1.25, LOOSE_X0 + 2.7 * i + 1.25, LOOSE_Y0, LOOSE_Y0 + 14.0, FLOOR + 0.15,
                                                 FLOOR + 2.65, 0.2) for i in range(4)]), HOUSING, group="head")
    add_wire("tie_bundle", [(-48, -16, -100), (-41, -16, -100), (-41, -6, -100), (-48, -6, -100), (-48, -16, -100)], TIE, 0.6, "head")


LOOSE_X0, LOOSE_Y0 = 26.82, 47.8               # where the housings of D19..D22 lie on the floor beside the TMC2209 (C7 to C14), between
                                               # the lip of the Pico and the frame


def base_wires():
    """The wires from the head through the left tower and the front strip of the base to the switch, the PD trigger and the motor."""
    # base: each of the 6 wires is drawn in parts, so that the steps can lay them one part at a time (E/F order of
    # hardware/조립_순서.md): name = groove part (from the trunnion slot down the tower groove, along the run, into the
    # drop slot of the deck, F4), name_lo = loose part while the head stands on the table in front of the base (F1-F3),
    # name_drop = through the drop hole of the deck into the front strip (F1), name_tail = along the front strip to its
    # end (F2), bmot*_end = the motor cable's last part up the motor cavity to the motor (F6)
    zf0 = P.PL_Z0 + P.PL_FLOOR                         # wires run inside the tray's front strip, under the deck
    hx, hz = HEAD_FRONT

    # the 6 wires side by side: x in the tower groove and the drop slot (gx), place (y, z) in the run (2 rows of 3, between
    # the plugs of the groove cover B8 at y -89.5 and the inner wall at y -84)
    gx = {"b9v": -3.4, "bgnd": -1.5, "bmot0": 0.0, "bmot1": 1.2, "bmot2": 2.4, "bmot3": 3.6}
    run = {"b9v": (-88.5, -161.0), "bgnd": (-86.6, -161.0), "bmot0": (-84.7, -161.2), "bmot1": (-88.7, -158.9),
           "bmot2": (-87.3, -158.9), "bmot3": (-85.9, -158.9)}
    hy, hz0 = DECK_HINGE[1], DECK_HINGE[2]               # centre of the drop hole in the deck plate
    slant = np.array([0.0, math.sin(math.radians(50.0)), -math.cos(math.radians(50.0))])   # 50 deg from vertical: the wire
    # passes the hole on this line, so it goes through the hole both with the deck flat and with the deck stood up (F2, F3)
    zt = P.PL_Z0 + 23.0                                # under the hole: above the USB-C cable P1 and the PD trigger

    def groove(nm, dx):
        ry, rz = run[nm]
        return [OUT_END + [dx, 0, 0], (dx, -87.5, -150), (dx, ry, rz), (50 + dx, ry, rz), (50 + dx, -87.5, P.DECK_Z1 + 6.0),
                (50 + dx, hy, hz0)]

    def loose(dx):
        h = np.array([50 + dx, hy, hz0])
        return [OUT_END + [hx + 0.3 * dx, 0, hz], (hx - 4 + dx, -93.0, ZP - 21.0 + hz), (hx - 30, -101 + 0.6 * dx, P.PL_Z0 - 6.0),
                (88, -101 + 0.6 * dx, P.PL_Z0 - 4.0), (50 + dx, -101 + 0.6 * dx, P.DECK_Z1 - 18.0), (50 + dx, -98.5, P.DECK_Z1 + 5.0),
                h - 6.0 * slant, h]

    def drop(dx):
        h = np.array([50 + dx, hy, hz0])
        return [h, h + 5.0 * slant, (47 + dx, -84, zt)]

    def base_wire(name, tail, color, r, end=None):
        dx = gx[name]
        add_wire(name, groove(name, dx), color, r, k=0.25, ends=(None, None))     # in the printed groove: straight runs
        add_wire(name + "_lo", loose(dx), color, r, ends=(None, None))
        add_wire(name + "_drop", drop(dx), color, r, k=0.4, ends=(None, None))
        add_wire(name + "_tail", [(47 + dx, -84, zt)] + tail, color, r, k=0.5, ends=(None, end))
    # in the front strip: P2 (red) and P3 (black) over the PD trigger into its + and - screws; the motor cable over P1 and the floor
    # on the room side of the strip, past the bay end wall to the motor end of the tray (no wire passes through a part)
    pd_minus, pd_plus = PD_WIRES                       # where the wires enter the green terminal of the PD trigger (its +y face)
    base_wire("b9v", [(45.2, -77, zf0 + 23.0), (49.6, -65, zf0 + 22.4), (51.0, -50, zf0 + 19.6), (51.6, -30, zf0 + 17.4), (52.2, -14, zf0 + 14.5),
                      pd_plus + [0, 4, 1.2], pd_plus],
              WIRE["red"], 0.9, "strip")
    # the two leads of the switch are signal wires: SW1 (black) to WAGO E and SW2 (red) to WAGO F, on the CC wire of P1
    for k, (name, colour) in enumerate((("bsw_a", "black"), ("bsw_b", "red"))):
        add_wire(name, switch_lead(k), WIRE[colour], 0.8, k=0.9, ends=(None, "strip"))
        add_wire(name + "_out", switch_lead_desk(k), WIRE[colour], 0.8, k=0.9, ends=(None, "strip"))     # as joined on the desk (E2, E3)
        add_wire(name + "_park", switch_lead_free(k), WIRE[colour], 0.8, k=0.9, ends=(None, "strip"))    # ... and pulled out of its WAGO
    base_wire("bgnd", [(45.6, -70, zf0 + 18.2), (45.6, -52, zf0 + 17.4), (45.4, -30, zf0 + 17.0), (46.0, -14, zf0 + 14.5), pd_minus + [0, 4, 1.2], pd_minus],
              WIRE["black"], 0.9, "strip")
    # the motor cable on the floor, its slack coiled round TIE_COIL, tied there and at TIE_P4 (motor_tails)
    p4_wires, p4_ties = motor_tails(zf0, zt)
    for i in range(4):
        y, (xc, zc) = motor_pin_y(i), MOTOR_CONN
        base_wire(f"bmot{i}", [tuple(q) for q in p4_wires[i]], WIRE[MOTOR_COLOURS[i]], 0.55)
        it = add_wire(f"bmot{i}_end", [(MOTOR_DROP_X, y, P.DECK_Z0 - 6.0), (MOTOR_DROP_X, y, zc - 3.5), (MOTOR_DROP_X + 2.0, y, zc), (xc, y, zc)],
                      WIRE[MOTOR_COLOURS[i]], 0.55, k=0.5, ends=(None, "ph"))
        # the plug goes with the motor (F6, F7): what stands over the deck follows it, the rest stays in the pocket
        it.sw, it.sdir = np.clip((it.curve[:, 2] - (P.DECK_Z1 + 0.6)) / (zc - 0.3 - (P.DECK_Z1 + 0.6)), 0.0, 1.0), np.array([0.0, 1.0, 0.0])
        it.sw[-2:] = 1.0
    for nm, pts in p4_ties.items():
        add_wire(nm, pts, TIE, 0.6)


def test_wires():
    """The first power test (C14): the PD trigger on the table joined to P2 and P3."""
    minus, plus = (np.asarray(q) + TEST_PD_AT for q in PD_WIRES)
    for name, q, dx, c in (("test_9v", plus, 1.1, "red"), ("test_gnd", minus, -1.1, "black")):
        add_wire(name, [q, q + [0, 4.0, 0.5], (dx * 1.4, -103.0, P.Z_BOT + 5.0), (dx, -95.0, -131.0), OUT_END + [dx * 0.45, 0, 0]], WIRE[c], 0.9,
                 ends=("strip", None))
