"""The power parts: buck converter, WAGO levers, the capacitor C1, the USB plugs, power bank, PD trigger and the power switch.
See parts_common.py for what a Body is."""
import math

import numpy as np

from parts_common import (BLACK, CX0, CY1, EDGE_BLUE, FLOOR, HOLE, P, SILVER, STEEL, X, Z, Z_CTOP, Z_PICO, along_x, block, board, Body, Face,
                          frame, lettering, pillow, relief_rings, surface_polydata, usb_a_shell, usb_c_shell)
from shapes import box, cross_recess, flat_face, lathe, moved, plate, quad_face, rounded, soft_box, with_photo


def buck():
    """Potted 5 V buck converter: glossy black body with its label, two ears with open slots; the wires leave toward -y."""
    b, (cx, cy) = Body(), P.BUCK_C
    long, w, h, body, pitch = P.BUCK
    z0 = FLOOR + P.BUCK_PAD
    z1 = z0 + h
    b.add("glossy", BLACK, soft_box(cx - body / 2, cx + body / 2, cy - w / 2, cy + w / 2, z0, z1, 0.6))
    q = [(cx - body / 2 + 0.7, cy + w / 2 - 0.7, z1 + 0.02), (cx + body / 2 - 0.7, cy + w / 2 - 0.7, z1 + 0.02),
         (cx + body / 2 - 0.7, cy - w / 2 + 0.7, z1 + 0.02), (cx - body / 2 + 0.7, cy - w / 2 + 0.7, z1 + 0.02)]
    f = [(cx - body / 2, cy + w / 2, z1), (cx + body / 2, cy + w / 2, z1), (cx + body / 2, cy - w / 2, z1), (cx - body / 2, cy - w / 2, z1)]
    b.photo("15_벅변환기_윗면.jpg", with_photo(quad_face(q), f))
    for s in (-1.0, 1.0):                                 # an ear: a tongue with a slot open at its end
        xe, xs = long / 2.0 - body / 2.0, pitch / 2.0 - body / 2.0
        arc = [(xs + 2.2 * math.cos(a), 2.2 * math.sin(a)) for a in np.radians(np.linspace(90, 270, 13))]
        tongue = [(-0.3, -7.0), (xe - 1.5, -5.6), (xe, -4.6), (xe, -2.2)] + arc[::-1] + [(xe, 2.2), (xe, 4.6), (xe - 1.5, 5.6), (-0.3, 7.0)]
        ear = Body().add("glossy", BLACK, plate(tongue, [], 0.0, P.BUCK_EAR_T))
        b.put(ear, frame((cx + s * body / 2.0, cy, z0), (s, 0.0, 0.0)))
    for dx in BUCK_LEADS:                                 # the potting round the four wires
        b.add("glossy", BLACK, lathe((cx + dx, cy - w / 2 + 0.2, FLOOR + 6.0), (0, -1, 0), [(0.0, 2.0), (0.9, 1.7), (1.6, 1.2)], n=16, angle=60.0))
    return b


BUCK_LEADS = (-8.0, -4.0, 4.0, 8.0)            # wires of the buck from the left: + in (red), - in, - out (black), + out (yellow)
ORANGE = (0.95, 0.36, 0.09)


def lever_nut(n, w):
    """WAGO 221 with n poles, w mm wide: x along the poles, the wires go in at y = 18.6 (d), z up.  Clear housing with the
    metal inside, orange levers over the half where the wires go in."""
    b, d, h = Body(), P.WAGO_D, P.WAGO_H
    p = w / n
    b.add("clear", (0.93, 0.95, 0.97), soft_box(0, w, 0, d, 0, h - 1.7, 0.5), soft_box(0, w, 0, 1.6, h - 1.9, h - 0.4, 0.4))
    b.add("clear", (0.93, 0.95, 0.97), *[soft_box(p * k - 0.4, p * k + 0.4, 1.4, d - 0.6, h - 1.9, h - 0.4, 0.2) for k in range(1, n)])
    b.add("clear", (0.93, 0.95, 0.97), soft_box(0, 0.8, 1.4, d - 0.6, h - 1.9, h - 0.4, 0.2), soft_box(w - 0.8, w, 1.4, d - 0.6, h - 1.9, h - 0.4, 0.2))
    b.add("metal", SILVER, soft_box(1.0, w - 1.0, 5.2, 6.6, 0.8, 5.4, 0.2), soft_box(1.0, w - 1.0, 5.2, 13.0, 0.8, 1.3, 0.15))
    for k in range(n):
        x = p * (k + 0.5)
        hw = p / 2.0 - 0.45
        b.add("metal", STEEL, moved(soft_box(x - 1.7, x + 1.7, -4.2, 4.2, -0.2, 0.2, 0.1), ("x", -24.0), ("t", 0.0, 10.0, 3.7)))
        tip = [(x + hw, d - 10.3), (x + hw, d - 1.7), (x + hw - 0.5, d - 0.7), (x + hw - 1.6, d - 0.2), (x - hw + 1.6, d - 0.2),
               (x - hw + 0.5, d - 0.7), (x - hw, d - 1.7), (x - hw, d - 10.3)]
        b.add("plastic", ORANGE, plate(tip, [], h - 1.75, h - 0.12), soft_box(x - hw + 0.2, x + hw - 0.2, d - 10.1, d - 1.5, h - 0.4, h, 0.2),
              *[soft_box(x + s * hw - 0.45, x + s * hw + 0.45, 3.4, d - 9.6, h - 1.9, h - 0.7, 0.15) for s in (-1, 1)])
        b.add("plastic", (0.78, 0.80, 0.82), lathe((x, d + 0.02, 3.5), (0, 1, 0), [(0.0, 2.45), (0.0, 1.75)], n=20, ends=False),
              lathe((x, d + 0.02, 3.5), (0, 1, 0), [(0.0, 1.75), (-2.5, 1.45)], n=20, ends=False))
        b.add("matte", (0.10, 0.10, 0.11), lathe((x, d - 2.4, 3.5), (0, 1, 0), [(0.0, 1.47), (0.0, 0.01)], n=20, ends=False))
    m = p * (n // 2 + 0.5)
    for t, y, s in (("WAGO", d - 5.0, 1.25), ("221", d - 7.6, 1.45)):
        b.put(lettering(t, s, (0.16, 0.08, 0.05)), frame((m, y, h + 0.02), (0.92, 0.39, 0.0) if n == 2 else (1.0, 0.0, 0.0)))
    return b


def wago(name):
    x0, y0, sg = P.WAGO_POS[name]
    at = frame((x0, y0, FLOOR), (1, 0, 0)) if sg > 0 else frame((x0 + P.WAGO_W, y0 + P.WAGO_D, FLOOR), (-1, 0, 0))
    return Body().put(lever_nut(5, P.WAGO_W), at)


def wago_port(w, k):
    """Top of lever k (0..4) of WAGO w; the wire enters at the entry face (+y for A..C, -y for D)."""
    x0, y0, sg = P.WAGO_POS[w]
    return np.array([x0 + 3.0 + 6.0 * k, y0 + P.WAGO_D / 2.0, FLOOR + P.WAGO_H + 0.6])


def wago_entry(w, k):
    x0, y0, sg = P.WAGO_POS[w]
    return np.array([x0 + 3.0 + 6.0 * k, y0 + P.WAGO_D + 0.5 if sg > 0 else y0 - 0.5, FLOOR + 3.5])


# the four WAGO 221-412 that join the bare wires of the motor cable to the jumpers D19..D22 of the TMC2209 stand two by
# two in the pockets beside the buck (printed_parts.MWAGO*), their wires toward the room (+x): 2B under 2A at the back, 1B under
# 1A in front
MOTOR_NUTS = {"2B": (0, 0), "2A": (0, 1), "1B": (1, 0), "1A": (1, 1)}          # phase -> (pocket, layer)


def motor_nut(phase):
    """One of the four: Body, the two places where its wires go in (world)."""
    i, k = MOTOR_NUTS[phase]
    x, y, z = P.MWAGO_X[i] + 0.1, P.MWAGO_Y0 + P.MWAGO[0] / 2.0, FLOOR + k * P.WAGO_H
    at = frame((x, y + 6.6, z), (0, -1, 0))               # the poles along -y, the wires go in toward +x
    ports = [np.array([x + P.WAGO_D + 0.5, y + 6.6 - 13.2 * (j + 0.5) / 2.0, z + 3.5]) for j in (0, 1)]
    return Body().put(lever_nut(2, 13.2), at), ports


# the capacitor C1 lies on the floor in front of the facing end ports of WAGO A (+ leg, port 4) and
# WAGO B (- leg, port 0), 8.8 mm apart; its short legs wear sleeves cut from the leftover 22 AWG black wire, so only the
# 11 mm inside the WAGO is bare (hardware/배선표.md 2.4절). Can drawn 8 x 13 mm, leg pitch 3.5 mm (size not measured)
CAP_R, CAP_L, CAP_GAP, CAP_PITCH = 4.0, 13.0, 7.0, 3.5     # can radius, length, can bottom to the WAGO entry face, leg pitch
CAP_PORTS = (("A", 4), ("B", 0))                            # + leg, - leg (stripe)


def cap_axis():
    """(x, y, z) of the middle of C1's leg end (can bottom) on its axis; the can lies along +y, the legs point to -y."""
    (wa, ka), (wb, kb) = CAP_PORTS
    xa, xb = wago_entry(wa, ka)[0], wago_entry(wb, kb)[0]
    return np.array([(xa + xb) / 2.0, P.WAGO_POS[wa][1] + P.WAGO_D + CAP_GAP, FLOOR + CAP_R])


def cap():
    c, r = cap_axis(), CAP_R
    b = Body().add("glossy", BLACK, lathe(c, (0, 1, 0), [(0.0, r - 0.7), (0.0, r - 0.35), (0.5, r), (1.7, r), (2.1, r - 0.45), (2.5, r - 0.45), (2.9, r),
                                                         (CAP_L - 0.5, r), (CAP_L, r - 0.45), (CAP_L, r - 0.8)], n=32, ends=False))
    b.add("plastic", (0.20, 0.20, 0.21), lathe(c, (0, 1, 0), [(0.05, r - 0.6), (0.05, 0.01)], n=24, ends=False))
    b.add("metal", SILVER, lathe(c, (0, 1, 0), [(CAP_L - 0.1, r - 0.75), (CAP_L - 0.1, 0.01)], n=24, ends=False),
          *[box(c[0] - a, c[0] + a, c[1] + CAP_L - 0.12, c[1] + CAP_L - 0.05, c[2] - d, c[2] + d) for a, d in ((2.4, 0.12), (0.12, 2.4))])
    return b


def cap_stripe():
    """The grey stripe with the minus signs, on the side of the - leg (WAGO B)."""
    c, r = cap_axis(), CAP_R + 0.03
    a = np.radians(np.linspace(-34.0, 34.0, 11))
    p = np.array([(c[0] + r * math.cos(t), y, c[2] + r * math.sin(t)) for y in (c[1] + 3.0, c[1] + CAP_L - 0.6) for t in a])
    n = np.array([(math.cos(t), 0.0, math.sin(t)) for _ in (0, 1) for t in a])
    k = len(a)
    tri = [q for i in range(k - 1) for q in ((i, k + i + 1, i + 1), (i, k + i, k + i + 1))]
    b = Body().add("plastic", (0.74, 0.76, 0.78), surface_polydata(p, n, np.array(tri)))
    b.add("matte", BLACK, *[box(c[0] + r - 0.02, c[0] + r + 0.04, y - 0.9, y + 0.9, c[2] - 0.25, c[2] + 0.25) for y in (c[1] + 5.0, c[1] + 10.0)])
    return b


# ---------------------------------------------------------------- USB plugs
def usb_a_angled():
    """An angled USB-A plug: x into the socket, origin at its mouth; the cable leaves toward -y."""
    b = Body()
    usb_a_shell(b, -0.5, 11.4, 6.0, 2.25)
    return b.add("plastic", BLACK, soft_box(-12.5, 0.0, -7.5, 7.5, -4.2, 4.2, 0.9), relief_rings((-6.3, -7.3, 0.0), (0, -1, 0), 2.9, 4))


USB_A_AT = frame((51.0, CY1 - 28.3, Z_CTOP + 4.0), (-1.0, 0.0, 0.0))       # the lower USB-A socket of the CM4 board


def usb_plug_a():
    """U1, the angled USB-A end in the lower socket of the CM4 board; its cable leaves toward +y."""
    return Body().put(usb_a_angled(), USB_A_AT)


def usb_micro_angled():
    """An angled micro-USB plug, as usb_a_angled()."""
    b = Body()
    shell = [(-3.4, 0.9), (-3.4, -0.15), (-2.6, -0.9), (2.6, -0.9), (3.4, -0.15), (3.4, 0.9)]
    b.add("metal", SILVER, along_x(shell, [[(-3.1, 0.62), (-3.1, -0.05), (-2.45, -0.62), (2.45, -0.62), (3.1, -0.05), (3.1, 0.62)]], -0.5, 5.4))
    b.add("matte", HOLE, box(0.0, 5.1, -2.5, 2.5, -0.55, 0.55))
    return b.add("plastic", BLACK, soft_box(-11.5, 0.0, -4.0, 4.0, -3.3, 3.3, 0.8), relief_rings((-7.0, -3.8, 0.0), (0, -1, 0), 2.6, 4))


def usb_plug_micro():
    """U1, the angled micro-USB end under the upside-down Pico; its cable leaves toward +x."""
    return Body().put(usb_micro_angled(), frame((48.5, 2.5, Z_PICO - 1.4), (0.0, 1.0, 0.0)))


def usb_pico_way():
    """U1 between its plugs."""
    return [(57.0, -4.5, Z_PICO - 1.4), (60.0, -5.5, FLOOR + 4.8), (62.0, -11.0, FLOOR + 6.0), (62.0, -20.0, FLOOR + 9.5),
            (59.0, -27.0, Z_CTOP + 3.8), (57.3, -31.0, Z_CTOP + 4.0), (57.3, -34.0, Z_CTOP + 4.0)]


U2_AXIS = np.array([CX0 - 15.25, CY1 + 10.8, Z_CTOP + 1.65])      # where the cable of U2 leaves its strain relief (+y)


def usbc_plug():
    """U2, the right-angle USB-C plug in the power socket of the CM4 board; its cable leaves toward +y over WAGO A."""
    b, m = Body(), (CX0 - 2.3, CY1 - 10.75, Z_CTOP + 1.6)
    c = Body()
    usb_c_shell(c, -0.5, 6.6)
    b.put(c, frame(m, X))
    x0, z = CX0 - 19.0, Z_CTOP + 1.65
    b.add("plastic", BLACK, soft_box(x0, CX0 - 2.3, CY1 - 17.1, CY1 - 4.4, z - 3.85, z + 3.85, 1.2),
          soft_box(x0 + 0.15, x0 + 7.35, CY1 - 6.0, CY1 + 1.2, z - 3.6, z + 3.6, 0.9),
          relief_rings((U2_AXIS[0], CY1 + 1.0, z), (0, 1, 0), 3.5, 5, 1.95))
    return b


SLEEVE = (0.52, 0.55, 0.78)                    # the violet anodised sleeves of the cable P1


def p1_elbow():
    """The elbow end of P1 (USB-C to USB-C): x into the socket (origin at its mouth), the cable leaves toward +z."""
    b = Body()
    usb_c_shell(b, -0.8, 6.4)
    b.add("plastic", BLACK, soft_box(-3.6, -0.6, -4.9, 4.9, -3.1, 3.1, 0.8))
    b.add("cast", SLEEVE, lathe((-7.6, 0, 0), Z, [(-6.6, 3.5), (-6.1, 4.1), (15.5, 4.1), (16.0, 3.8)], n=32, angle=40.0))
    b.add("plastic", BLACK, relief_rings((-7.6, 0, 15.8), Z, 3.1, 5, 1.9))
    return b


def p1_straight():
    """The straight end of P1: x into the socket (origin at its mouth), the cable leaves toward -x."""
    b = Body()
    usb_c_shell(b, -0.8, 6.4)
    b.add("plastic", BLACK, soft_box(-3.0, -0.5, -5.2, 5.2, -3.0, 3.0, 0.8))
    b.add("cast", SLEEVE, along_x(rounded(-5.5, 5.5, -3.3, 3.3, 3.2, 6), [], -17.5, -2.8))
    b.add("plastic", BLACK, relief_rings((-17.3, 0, 0), (-1, 0, 0), 3.0, 4, 1.9))
    return b


# ---------------------------------------------------------------- the base
Z_BASE = P.PL_Z0 + P.PL_FLOOR                  # floor of the base tray


def bank():
    """The power bank in its bay: its photo on top, its three sockets at the door end (-y)."""
    w, d, h = P.BANK
    y0, z0 = P.BANK_Y0, Z_BASE
    b = pillow(-w / 2, w / 2, y0, y0 + d, z0, z0 + h, 7.0, 4.0, "plastic", (0.085, 0.085, 0.09))
    top = Face("21_보조배터리_20000mAh_윗면.jpg", (w / 2, y0, z0 + h + 0.03), (-w / 2, y0, z0 + h + 0.03), (w / 2, y0 + d, z0 + h + 0.03))
    q = Body()
    m = rounded(3.4, w - 3.4, -d + 3.4, -3.4, 4.0, 6)
    q.photo(top.picture, with_photo(flat_face(m, [], 0.0, True), [(0, 0, 0), (w, 0, 0), (w, -d, 0), (0, -d, 0)]))
    b.put(q, top.place())
    out = (0.0, -1.0, 0.0)
    for x in BANK_PORTS[:2]:                              # two USB-C sockets
        c = Body()
        usb_c_shell(c, -6.5, 0.12, STEEL, male=False)
        b.put(c, frame((x, y0, z0 + h / 2.0), out))
    a = Body()                                             # USB-A with the orange tongue of the fast ports
    a.add("metal", STEEL, along_x(rounded(-6.8, 6.8, -3.1, 3.1, 0.6, 3), [rounded(-6.4, 6.4, -2.7, 2.7, 0.4, 3)], -7.0, 0.12))
    a.add("matte", HOLE, box(-7.0, -0.7, -6.4, 6.4, -2.7, 2.7))
    a.add("plastic", (0.96, 0.45, 0.08), box(-6.0, -0.25, -5.4, 5.4, 0.2, 2.0))
    b.put(a, frame((BANK_PORTS[2], y0, z0 + h / 2.0), out))
    b.add("plastic", (0.16, 0.16, 0.17), soft_box(w / 2 - 0.3, w / 2 + 0.7, y0 + 14.0, y0 + 24.0, z0 + h / 2 - 2.0, z0 + h / 2 + 2.0, 0.4))
    return b


BANK_PORTS = (21.0, 3.5, -17.5)                # x of the sockets of the bank: USB-C, USB-C, USB-A (from the seller photo)


def bank_port(i=0):
    """Mouth of socket i of the bank in its bay."""
    return np.array([BANK_PORTS[i], P.BANK_Y0, Z_BASE + P.BANK[2] / 2.0])


PD_X0, PD_Y0 = P.PD_ROOM[0] + 0.5, P.PD_ROOM[2] + 0.5       # 44.0, -49.5: corner of the PD trigger board, USB-C end
PD_Z1 = Z_BASE + 3.1                                         # its upper face (it stands on its pin tips)


def _pd_faces():
    x0, x1, y0, y1 = PD_X0, PD_X0 + 11.0, PD_Y0, PD_Y0 + 28.0
    return (Face("14_PD트리거_윗면.jpg", (x0, y0, PD_Z1), (x0, y1, PD_Z1), (x1, y0, PD_Z1)),
            Face("14_PD트리거_밑면.jpg", (x0, y1, PD_Z1 - 1.6), (x0, y0, PD_Z1 - 1.6), (x1, y1, PD_Z1 - 1.6)))


PD_GREEN = (0.22, 0.62, 0.27)
PD_PORT = np.array([PD_X0 + 5.5, PD_Y0 - 1.0, PD_Z1 + 1.65])                    # mouth of its USB-C socket (it opens toward -y)
PD_SCREWS = [np.array([PD_X0 + v, PD_Y0 + 24.0, PD_Z1 + 10.0]) for v in (2.9, 8.1)]      # - and + screw of its output
PD_WIRES = [np.array([PD_X0 + v, PD_Y0 + 28.2, PD_Z1 + 3.0]) for v in (2.9, 8.1)]        # where the wires go in (+y)


def pdtrig():
    """USB-C PD trigger: metal USB-C socket at one end, green screw terminal at the other (the DIP switch is dip())."""
    b = Body()
    top, low = _pd_faces()
    board(b, (PD_X0, PD_X0 + 11.0, PD_Y0, PD_Y0 + 28.0), PD_Z1 - 1.6, PD_Z1, [], 0.0, EDGE_BLUE, top, low)
    c = Body()
    usb_c_shell(c, -7.4, 0.0, SILVER, male=False)
    b.put(c, frame(PD_PORT, (0.0, -1.0, 0.0)))
    s = [(20.0, 0.0), (28.2, 0.0), (28.2, 8.2), (26.4, 10.0), (20.0, 10.0)]              # side of the terminal: the edge over the wires is cut off
    t = Body().add("plastic", PD_GREEN, along_x(s, [], 0.2, 10.8))
    b.put(t, frame((PD_X0, PD_Y0, PD_Z1), X))
    for (x, y, z), w in zip(PD_SCREWS, PD_WIRES):
        b.add("matte", (0.10, 0.28, 0.12), lathe((x, y, z + 0.02), Z, [(0.0, 2.35), (0.0, 0.01)], n=22, ends=False))
        b.add("metal", SILVER, lathe((x, y, z - 0.35), Z, [(0.0, 1.95), (0.42, 1.9), (0.5, 1.7)], n=22))
        b.add("matte", HOLE, cross_recess((x, y, z + 0.17), Z, 1.45, 0.03))
        b.add("matte", (0.05, 0.14, 0.06), box(w[0] - 1.7, w[0] + 1.7, w[1] - 0.05, w[1] + 0.02, w[2] - 2.0, w[2] + 2.2))
        b.add("metal", STEEL, box(w[0] - 1.45, w[0] + 1.45, w[1] - 0.03, w[1] + 0.04, w[2] - 1.9, w[2] - 1.3))
    return b


def dip():
    """The red DIP switch of the PD trigger, set to 15 V as on the table of the seller page: 1 on, 2 and 3 off."""
    b = Body()
    top, _ = _pd_faces()
    top.raised(b, 8.2, 18.0, 0.35, 10.6, 3.4, (0.78, 0.10, 0.16))
    for i, u in enumerate((9.55, 12.2, 14.9)):
        block(b, top, "plastic", (0.70, 0.30, 0.33), u, u + 1.35, 3.95, 7.55, 3.3, 3.45, 0.05)
        v = 4.0 if i == 0 else 5.95
        block(b, top, "plastic", (0.96, 0.96, 0.95), u + 0.05, u + 1.3, v, v + 1.55, 3.4, 4.35, 0.15)
    return b


def wago_e():
    x0, x1, y0, y1 = P.WAGO_E
    return Body().put(lever_nut(2, 13.2), frame(((x0 + x1) / 2.0 + 6.6, y0 + P.WAGO_D, Z_BASE), (-1.0, 0.0, 0.0)))


def pswitch():
    """The power switch in the front wall of the base: black frame, red rocker (its photo) in the OFF position."""
    b = Body()
    x, y, z = P.PL_X, P.SW_Y, P.SW_Z
    b.add("plastic", BLACK, soft_box(x - 0.1, x + 2.0, y - 7.5, y + 7.5, z - 10.5, z + 10.5, 0.7),
          soft_box(x - P.PL_WALL - 13.0, x, y - 6.2, y + 6.2, z - 9.4, z + 9.4, 0.4),
          *[box(x - P.PL_WALL - 6.0, x - P.PL_WALL - 0.1, y - 3.0, y + 3.0, *sorted((z + s * 9.4, z + s * 10.6))) for s in (-1, 1)])
    b.add("matte", HOLE, box(x + 1.99, x + 2.03, y - 5.9, y + 5.9, z - 8.0, z + 8.0))
    xs = ((x + 2.5, z - 7.5), (x + 3.0, z), (x + 6.0, z + 7.5))          # rocker, seen from the side: the ON half stands out
    face = [(x + 2.0, y - 5.5, z + 7.5), (x + 2.0, y + 5.5, z + 7.5), (x + 2.0, y + 5.5, z - 7.5), (x + 2.0, y - 5.5, z - 7.5)]
    for (xa, za), (xb, zb) in zip(xs[:-1], xs[1:]):
        b.photo("41_전원스위치_시소.jpg", with_photo(quad_face([(xb, y - 5.5, zb), (xb, y + 5.5, zb), (xa, y + 5.5, za), (xa, y - 5.5, za)]), face))
    red = (0.70, 0.13, 0.08)
    side = Body().add("plastic", red, plate([(x + 1.0, z - 7.5), (x + 2.49, z - 7.5), (x + 2.99, z), (x + 5.99, z + 7.5), (x + 1.0, z + 7.5)], [], -5.5, 5.5))
    return b.put(side, frame((0.0, y, 0.0), X, (0.0, -1.0, 0.0)))


def pswitch_tabs():
    """Its two leads leave through black shrink tubes."""
    x, y, z = P.PL_X - P.PL_WALL - 13.0, P.SW_Y, P.SW_Z
    return Body().add("plastic", BLACK, *[lathe((x + 0.5, y + s * 2.6, z - s * 4.0), (-1, 0, 0), [(0.0, 2.1), (4.5, 1.9), (8.5, 1.3)], n=16, angle=60.0) for s in (-1, 1)])
