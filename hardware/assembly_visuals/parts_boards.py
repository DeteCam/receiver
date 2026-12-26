"""The boards inside the box and what sits on them: CM4-IO-BASE-A, CM4 with its heat sink, the M.2 adapter with the AX210 and
its two pigtails, Pico H, TMC2209 and ADXL345 (GY-291).  See parts_common.py for what a Body is."""
import numpy as np

from parts_common import (ADXL_PINS, BLACK, CARD, CARD_SCREW, CM4, CREAM, CX0, CX1, CY0, CY1, DARK, EDGE_BLUE, EDGE_GREEN, FLOOR, GOLD, HOLE, NYLON, O, P, PIN,
                          SILVER, SINK_AT, SINK_TOP, SOCKETS, TMC_X, TMC_ROW1, TMC_ROW2, X, Z, Z_ADXL, Z_CARRIER, Z_CM4, Z_CTOP, Z_PICO,
                          Z_TMC, adxl_pin, along_x, block, board, Body, Face, frame, hdr40_pin, header, hex_body, jack_mouth,
                          pico_pin, pin, pins, thread, tmc_pin, usb_c_shell)
from shapes import box, cross_recess, cyl, lathe, quad_face, soft_box, tube, with_photo


def fpc(length, n):
    """A flat-cable socket lying along x, its mouth with the dark latch at y = 0, its legs at y = 5.5."""
    p = (length - 5.0) / (n - 1)
    return (Body().add("plastic", CREAM, soft_box(0, length, 1.2, 4.9, 0, 2.0, 0.2))
            .add("plastic", DARK, soft_box(0.2, length - 0.2, 0.0, 1.6, 0.2, 2.6, 0.25))
            .add("metal", SILVER, *[box(2.5 + p * i - 0.16, 2.5 + p * i + 0.16, 4.7, 5.7, 0.0, 0.3) for i in range(n)]))


def usb_a_pair():
    """Two USB-A sockets on top of each other: x out of the mouths (they end at x = 0), y across, z up from the board."""
    b, d, w, h, t = Body(), 18.2, 7.5, 15.99, 0.45
    mouths = [[(-6.6, z), (6.6, z), (6.6, z + 5.7), (-6.6, z + 5.7)] for z in (1.15, 9.05)]
    b.add("metal", SILVER, along_x([(-w, 0.0), (w, 0.0), (w, h), (-w, h)], mouths, -d + 2.0, 0.0), box(-d, -d + 2.0, -w, w, 0.0, h - 0.05))
    for (m, z) in ((0.35, 1.15), (0.35, 9.05)):           # the flared lips of the two mouths and the tongue inside
        b.add("metal", SILVER, *[soft_box(-0.4, m, -5.6, 5.6, zz - t / 2, zz + t / 2, 0.12) for zz in (z - 0.05, z + 5.75)])
        b.add("plastic", (0.93, 0.93, 0.91), box(-d + 2.0, -1.4, -5.6, 5.6, z + 3.3, z + 5.0))
        b.add("metal", GOLD, *[box(-d + 3.0, -2.2, y - 0.5, y + 0.5, z + 3.2, z + 3.32) for y in (-3.5, -1.0, 1.0, 3.5)])
        b.add("matte", HOLE, box(-d + 1.95, -d + 2.3, -6.6, 6.6, z, z + 5.7))
    return b


def rj45():
    """The Ethernet socket, axes as in usb_a_pair(): metal shell, black face with the mouth and its two lights."""
    b, d, w, h = Body(), 21.4, 8.0, 13.4
    b.add("metal", SILVER, along_x([(-w, 0.0), (w, 0.0), (w, h), (-w, h)], [[(-w + 0.4, 0.4), (w - 0.4, 0.4), (w - 0.4, h - 0.4), (-w + 0.4, h - 0.4)]],
                                   -d, 0.0), box(-d, -d + 0.4, -w, w, 0.0, h - 0.05))
    mouth = [(-5.9, 4.9), (-2.9, 4.9), (-2.9, 2.7), (-1.7, 2.7), (-1.7, 1.3), (1.7, 1.3), (1.7, 2.7), (2.9, 2.7), (2.9, 4.9), (5.9, 4.9),
             (5.9, 11.9), (-5.9, 11.9)]
    b.add("plastic", BLACK, along_x([(-w + 0.4, 0.4), (w - 0.4, 0.4), (w - 0.4, h - 0.4), (-w + 0.4, h - 0.4)], [mouth], -13.0, -0.35))
    b.add("matte", HOLE, box(-13.4, -12.9, -6.2, 6.2, 1.0, 12.2))
    b.add("metal", GOLD, *[box(-11.0, -4.0, -3.57 + 1.02 * i - 0.2, -3.57 + 1.02 * i + 0.2, 10.4, 10.6) for i in range(8)])
    b.add("glossy", (0.30, 0.62, 0.32), soft_box(-1.0, -0.15, 3.3, 6.9, 1.0, 4.3, 0.15))
    b.add("glossy", (0.86, 0.66, 0.20), soft_box(-1.0, -0.15, -6.9, -3.3, 1.0, 4.3, 0.15))
    return b


def hdmi():
    """The HDMI socket, axes as in usb_a_pair(): gold shell."""
    b = Body()
    out = [(-7.5, 5.97), (-7.5, 2.2), (-5.7, 0.35), (5.7, 0.35), (7.5, 2.2), (7.5, 5.97)]
    b.add("metal", GOLD, along_x(out, [[(-7.0, 5.5), (-7.0, 2.4), (-5.5, 0.85), (5.5, 0.85), (7.0, 2.4), (7.0, 5.5)]], -11.5, 0.0),
          box(-12.0, -11.5, -7.5, 7.5, 0.0, 5.9))
    b.add("plastic", BLACK, box(-11.5, -1.6, -6.0, 6.0, 2.6, 3.9))
    b.add("matte", HOLE, box(-11.6, -11.2, -7.0, 7.0, 0.9, 5.5))
    return b


# function of the pins of the 40-pin header, by the colours of its plastic (Waveshare photo)
HDR40 = {n: "green" for n in range(1, 41)}
for colour, numbers in (("yellow", (1, 17)), ("red", (2, 4)), ("black", (6, 9, 14, 20, 25, 30, 34, 39)), ("blue", (27, 28))):
    HDR40.update({n: colour for n in numbers})


def carrier():
    """CM4-IO-BASE-A: both faces with their photo; heights and places of its connectors from the maker's 3-D file."""
    b = Body()
    top = Face("18_IO_BASE_윗면.jpg", (CX0, CY1, Z_CTOP), (CX1, CY1, Z_CTOP), (CX0, CY0, Z_CTOP))
    low = Face("18_IO_BASE_밑면.jpg", (CX1, CY1, Z_CARRIER), (CX0, CY1, Z_CARRIER), (CX1, CY0, Z_CARRIER))
    holes = [(x, y, 1.4) for (x, y) in P.CARRIER_HOLES] + [(x, y, 1.35) for x in (CM4[0] + 3.5, CM4[1] - 3.5) for y in (CM4[2] + 3.5, CM4[3] - 3.5)]
    board(b, P.CARRIER, Z_CARRIER, Z_CTOP, holes, 3.0, EDGE_BLUE, top, low)
    out = np.array([1.0, 0.0, 0.0])                       # the sockets on the short edge open toward the room side (+x)
    b.put(usb_a_pair(), frame((CX0 + 86.9, CY1 - 28.3, Z_CTOP), out))
    b.put(rj45(), frame((CX0 + 87.0, CY1 - 10.3, Z_CTOP), out))
    b.put(hdmi(), frame((CX0 + 86.0, CY1 - 46.9, Z_CTOP), out))
    for pic, (x0, x1, y0, y1), h in (("18_IO_BASE_USB_윗면.jpg", (68.7, 86.9, 20.8, 35.8), 15.99), ("18_IO_BASE_RJ45_윗면.jpg", (65.6, 87.0, 2.3, 18.3), 13.4)):
        z = Z_CTOP + h + 0.02
        q = [(CX0 + x1, CY1 - y1, z), (CX0 + x0, CY1 - y1, z), (CX0 + x0, CY1 - y0, z), (CX0 + x1, CY1 - y0, z)]
        b.photo(pic, with_photo(quad_face(q), q))
    y, z = CY1 - 2.28, Z_CTOP
    q = [(CX0 + 87.0, y, z + 13.4), (CX0 + 65.6, y, z + 13.4), (CX0 + 65.6, y, z), (CX0 + 87.0, y, z)]
    b.photo("18_IO_BASE_RJ45_옆면.jpg", with_photo(quad_face(q), q))
    c = Body()
    usb_c_shell(c, 0.0, 7.3, SILVER, male=False)
    b.put(c, frame((CX0 + 5.3, CY1 - 10.75, Z_CTOP + 1.6), (-1.0, 0.0, 0.0)))
    block(b, top, "plastic", BLACK, 67.0, 70.6, 46.6, 55.5, 0.0, 2.4)
    block(b, top, "metal", SILVER, 66.9, 70.7, 46.5, 55.6, 1.4, 3.5)
    block(b, top, "plastic", BLACK, 67.6, 70.1, 47.1, 53.1, 3.0, 5.5)
    for v0, v1 in ((8.7, 12.0), (42.6, 46.0)):             # the two sockets the CM4 sits on
        block(b, top, "plastic", DARK, 21.6, 44.2, v0, v1, 0.0, 0.5)
        for a in (v0, v1 - 0.9):
            block(b, top, "plastic", DARK, 21.6, 44.2, a, a + 0.9, 0.0, 1.4, 0.15)
        block(b, top, "plastic", DARK, 23.0, 42.8, (v0 + v1) / 2 - 0.35, (v0 + v1) / 2 + 0.35, 0.4, 1.2, 0.1)
        block(b, top, "metal", GOLD, 23.4, 42.4, v0 + 0.95, v0 + 1.05, 0.4, 1.1, 0.02)
        block(b, top, "metal", GOLD, 23.4, 42.4, v1 - 1.05, v1 - 0.95, 0.4, 1.1, 0.02)
    b.put(fpc(23.0, 15), frame((CX0 + 6.6, CY0 + 0.5, Z_CTOP), (1.0, 0.0, 0.0)))        # CAM0, CAM1, the display socket
    b.put(fpc(22.2, 15), frame((CX0 + 36.4, CY0 + 0.5, Z_CTOP), (1.0, 0.0, 0.0)))
    b.put(fpc(21.0, 15), frame((CX0 + 0.5, CY1 - 17.0, Z_CTOP), (0.0, -1.0, 0.0)))
    for n in range(1, 41):
        x, y, _ = hdr40_pin(n)
        header(b, [(x, y)], Z_CTOP, HDR40[n])
    fan = [(CX0 + 2.6, CY1 - 39.1 - 2.54 * i) for i in range(4)]     # 4-pin fan header, 4.4 mm from the corner hole (photos)
    b.add("plastic", CREAM, soft_box(CX0 + 1.0, CX0 + 5.4, CY1 - 48.1, CY1 - 37.9, Z_CTOP, Z_CTOP + 3.2, 0.3),
          soft_box(CX0 + 4.4, CX0 + 5.4, CY1 - 45.9, CY1 - 39.9, Z_CTOP + 2.8, Z_CTOP + 10.5, 0.3))
    b.add("metal", PIN, *[pin((x, y, Z_CTOP + 11.0), 8.5) for (x, y) in fan])
    # what stands on the underside, its photo lifted
    low.raised(b, 19.5, 25.0, 15.5, 37.5, 5.6, BLACK)      # M.2 socket
    low.raised(b, 32.5, 40.5, 7.5, 14.5, 3.0, DARK)        # inductor
    low.raised(b, 70.5, 85.0, 22.5, 38.5, 1.9, SILVER, "metal")                          # microSD socket
    low.raised(b, 31.0, 41.0, 39.5, 43.5, 1.0, BLACK)
    low.raised(b, 0.5, 6.0, 21.0, 35.5, 1.9, CREAM)
    low.raised(b, 0.5, 6.0, 41.0, 53.0, 1.9, CREAM)
    for u, v in ((53.7, 26.7), (66.0, 26.6)):
        b.put(Body().add("metal", SILVER, lathe(O, Z, [(0.0, 2.7), (2.3, 2.7), (2.3, 1.5), (0.2, 1.4)], n=20, ends=False)), low.place(u, v))
    return b


def hdr40_pins():
    return pins([hdr40_pin(n) for n in range(1, 41)], 7.0)


def cm4():
    """Raspberry Pi CM4 with its photo; the metal can, the processor, the memory and the power chip stand out."""
    b, z = Body(), Z_CM4 + 1.2
    x0, x1, y0, y1 = CM4
    top = Face("17_라즈베리파이_CM4_윗면.jpg", (x0, y1, z), (x1, y1, z), (x0, y0, z))
    board(b, CM4, Z_CM4, z, [(x, y, 1.35) for x in (x0 + 3.5, x1 - 3.5) for y in (y0 + 3.5, y1 - 3.5)], 3.0, EDGE_GREEN, top, (0.07, 0.34, 0.20))
    top.raised(b, 9.0, 19.5, 5.5, 18.5, 1.6, SILVER, "metal")
    top.raised(b, 24.5, 39.5, 15.5, 30.5, 1.2, DARK)
    top.raised(b, 25.3, 38.7, 16.3, 29.7, 2.1, SILVER, "metal", base=1.2)
    top.raised(b, 42.0, 53.0, 15.0, 30.5, 1.0, BLACK)
    top.raised(b, 37.5, 45.0, 2.5, 10.0, 0.9, BLACK)
    top.raised(b, 1.5, 4.5, 7.5, 10.5, 1.1, GOLD, "metal")
    for ya, yb in ((-30.0, -26.7), (-64.0, -60.6)):        # the plugs on its underside
        b.add("plastic", DARK, soft_box(-17.4, 5.2, ya + 0.6, yb - 0.6, Z_CM4 - 0.9, Z_CM4, 0.2))
    return b


def heatsink():
    """The heat sink that the professor gave, as on photos of the board: bright aluminium, 14.1 x 14.1 x 5.3 mm, seven thin fins
    along the board, on the processor with its own white pad."""
    b, (xm, ym), a, h, t = Body(), SINK_AT, 14.1 / 2.0, 5.3, 0.6
    colour, z0 = (0.84, 0.85, 0.86), SINK_TOP - h
    b.add("metal", colour, soft_box(xm - a, xm + a, ym - a, ym + a, z0, z0 + 1.1, 0.12))
    for y in np.linspace(ym - a, ym + a - t, 7):
        b.add("metal", colour, soft_box(xm - a, xm + a, y, y + t, z0 + 0.5, SINK_TOP, 0.12))
    return b.add("matte", (0.94, 0.94, 0.92), box(xm - a, xm + a, ym - a, ym + a, Z_CM4 + 3.3, z0))


def wireless_card():
    """The AX210NGW, its label with the two antenna sockets looking down."""
    b, (x, y, z) = Body(), CARD
    face = Face("08_AX210_윗면.jpg", (x, y, z), (x, y - 22.0, z), (x + 30.0, y, z))
    board(b, (x, x + 30.0, y - 22.0, y), z, z + 0.8, [], 0.0, EDGE_GREEN, (0.06, 0.30, 0.19), face)
    b.add("metal", GOLD, lathe((x + 0.02, y - 11.0, z - 0.02), (0, 0, 1), [(0.0, 1.9), (0.84, 1.9)], n=20, ends=False))
    face.raised(b, 0.6, 21.3, 3.7, 25.2, 1.2, SILVER, "metal")
    for at in SOCKETS.values():
        b.add("metal", GOLD, lathe(at, (0, 0, -1), [(0.0, 1.15), (0.35, 1.15), (0.35, 0.9), (0.9, 0.9), (0.9, 0.7), (0.1, 0.7)], n=18, ends=False),
              lathe(at, (0, 0, -1), [(0.0, 0.2), (0.8, 0.2)], n=8))
    return b


def ax210():
    """The M.2 adapter (broken at its second row of holes) plugged into the socket under the carrier, and the AX210 hanging
    under it."""
    b, zt = Body(), FLOOR + P.M2_POST[4]
    xa, xb = CX0 + P.M2_U0 - P.M2_LEN, CX0 + P.M2_U0
    ya, yb = CY1 - P.M2_V - P.M2_W / 2.0, CY1 - P.M2_V + P.M2_W / 2.0
    low = Face("19_M2어댑터_소켓면.jpg", (xb, yb, zt), (xa, yb, zt), (xb, ya, zt))
    board(b, (xa, xb, ya, yb), zt, zt + 0.8, [(*CARD_SCREW, 1.7)], 0.0, (0.06, 0.06, 0.07), (0.055, 0.055, 0.065), low)
    low.raised(b, 8.5, 14.0, 0.4, 22.1, 3.4, (0.20, 0.23, 0.28))
    low.raised(b, 44.5, 49.0, 2.0, 6.5, 2.6, CREAM)
    b.add("metal", SILVER, lathe((*CARD_SCREW, zt), (0, 0, -1), [(0.0, 2.6), (2.0, 2.6), (2.0, 1.5), (0.0, 1.5)], n=20, ends=False))
    return b.put(wireless_card())


def snap_plug(nm):
    """The gold MHF4 plug of pigtail A (on the socket with a 2 on the card) or B (with a 1); its cable leaves toward -x."""
    x, y, z = SOCKETS[nm]
    return Body().add("metal", GOLD, lathe((x, y, z - 1.15), (0, 0, 1), [(0.0, 0.9), (0.12, 1.05), (0.9, 1.05), (1.1, 0.95)], n=20),
                      cyl((x - 0.7, y, z - 0.6), (x - 2.4, y, z - 0.6), 0.55, 10))


def pigtails():
    """The two MHF4 - SMA pigtails: thin black coax with their plugs on the AX210 and the soft shrink tube at the other end."""
    b = pig_plugs()
    _, _, (_, c1, _), (_, d1, rd) = P.PIG_BACK
    for nm in "AB":
        way = np.asarray(P.rf_cable(nm), float)
        s = np.concatenate([[0.0], np.linalg.norm(np.diff(way, axis=0), axis=1).cumsum()])
        b.add("plastic", BLACK, tube(way, P.PIG_CABLE_R + 0.05, 10), tube(way[s <= d1 - c1], rd, 14))
    return b


def pig_plugs():
    """Only their plugs on the AX210, for the time their coax bends (C3b: scene_wires.pigtail_ways)."""
    return Body().put(snap_plug("A")).put(snap_plug("B"))


def adapter_tail():
    """The end of the M.2 adapter that is snapped off at its second row of holes (51 mm from the gold fingers)."""
    b, zt, x1 = Body(), FLOOR + P.M2_POST[4], CX0 + P.M2_U0 - P.M2_LEN - 0.4
    ym, half = CY1 - P.M2_V, P.M2_W / 2.0
    dark = (0.055, 0.055, 0.065)
    board(b, (x1 - 29.0, x1, ym - half, ym + half), zt, zt + 0.8, [(x1 - 9.0, ym, 1.7), (x1 - 26.0, ym, 1.7)], 0.0, (0.06, 0.06, 0.07), dark, dark)
    return b


def microsd():
    """The microSD card in its socket under the USB-C edge of the CM4 board; its end stands 2.5 mm out of that edge."""
    x1, z = CX0 + 12.5, Z_CARRIER - 1.4
    return Body().add("plastic", BLACK, soft_box(x1 - 15.0, x1, CY1 - 36.0, CY1 - 25.0, z, z + 0.8, 0.2))


def pigtail_jack():
    """The bulkhead SMA jack at the end of a pigtail: x out of the jack (origin at its end face), z any way round."""
    b, t = Body(), P.PIG_THREAD
    (_, a1, ra), (_, b1, rb), (_, c1, rc), (_, _, rd) = P.PIG_BACK
    b.add("metal", GOLD, lathe(O, X, thread(-t, -0.75, 3.17) + [(-0.35, 2.9)], n=28, ends=False), hex_body(-t - a1, -t, ra),
          hex_body(-t - b1, -t - a1 + 0.05, rb, 0.3), lathe(O, X, [(-t - b1 - 1.6, 1.75), (-t - b1 + 0.05, 1.75)], n=16))
    b.add("plastic", BLACK, lathe(O, X, [(-t - c1 - 0.4, rd - 0.35), (-t - c1, rd), (-t - c1 + 0.8, rc), (-t - b1 - 0.8, rc)], n=16, angle=60.0))
    w = -t + P.PIG_WALL                                   # the wall of the holder, then the star washer and the nut
    g, m, rn = P.PIG_NUT
    b.add("metal", GOLD, lathe(O, X, [(w, 3.3), (w, 4.75), (w + g, 4.75), (w + g, 3.3)], n=24, ends=False), hex_body(w + g, w + g + m, rn, 0.35))
    jack_mouth(b, 0.0, GOLD)
    return b


def pig_sma(nm):
    """The SMA end of pigtail A or B in its slot of the holder."""
    px, hz, yj = P.PIG_A if nm == "A" else P.PIG_B
    return Body().put(pigtail_jack(), frame((px, yj, FLOOR + hz), (0.0, -1.0, 0.0)))


def pico():
    """Pico H upside down: its underside looks up, with the black frame of its pin headers."""
    b, z0, z1 = Body(), Z_PICO, Z_PICO + 1.0
    top = Face("10_Pico_H_밑면.jpg", (59.0, 56.0, z1), (59.0, 5.0, z1), (38.0, 56.0, z1))
    board(b, (38.0, 59.0, 5.0, 56.0), z0, z1, [(x, y, 1.05) for x in (42.8, 54.2) for y in (7.0, 54.0)], 0.6, EDGE_GREEN, top, (0.05, 0.36, 0.22))
    header(b, [pico_pin(n)[:2] for n in range(1, 41)], z1, "black")
    for y0, y1 in ((48.6, 51.6), (27.75, 33.25), (9.4, 12.4)):
        b.add("plastic", BLACK, soft_box(40.6, 56.4, y0, y1, z1, z1 + 2.5, 0.2))
    c = Body()                                             # below: the USB socket, the chip, the button and the debug socket
    c.add("metal", SILVER, soft_box(44.75, 52.25, 3.7, 9.3, z0 - 2.7, z0, 0.35))
    c.add("matte", HOLE, box(45.4, 51.6, 3.62, 3.9, z0 - 2.3, z0 - 0.6))
    c.add("plastic", BLACK, soft_box(45.0, 52.0, 25.5, 32.5, z0 - 0.9, z0, 0.1))
    c.add("plastic", NYLON, soft_box(43.2, 46.6, 14.6, 19.2, z0 - 1.9, z0, 0.2))      # on the side of pins 1 to 20
    c.add("plastic", CREAM, soft_box(45.4, 51.6, 51.5, 55.8, z0 - 2.9, z0, 0.2))
    return b.put(c)


def pico_pins():
    return pins([pico_pin(n) for n in range(1, 41)], 7.0)


TMC_BOARD = (TMC_X - 9.89, TMC_X + 9.82, 58.58, 73.42)


def tmc():
    """MKS TMC2209 V2.0: the side with the chip looks up; the trimmer is on the other side."""
    b, z0, z1 = Body(), Z_TMC, Z_TMC + 1.6
    x0, x1, y0, y1 = TMC_BOARD
    top = Face("12_TMC2209_칩면.jpg", (x0, y1, z1), (x1, y1, z1), (x0, y0, z1))
    low = Face("12_TMC2209_가변저항면.jpg", (x0, y0, z0), (x1, y0, z0), (x0, y1, z0))
    board(b, TMC_BOARD, z0, z1, [], 0.0, (0.07, 0.07, 0.08), top, low)
    header(b, [tmc_pin(n)[:2] for n in TMC_ROW1] + list(P.TMC_SINGLE), z1, "green")
    header(b, [tmc_pin(n)[:2] for n in TMC_ROW2], z1, "black")
    top.raised(b, 8.1, 13.0, 4.5, 9.8, 0.9, BLACK)
    b.put(Body().add("plastic", NYLON, soft_box(0.1, 3.4, -7.0, -3.4, 0.0, 0.9, 0.15))
          .add("metal", SILVER, lathe((1.75, -5.2, 0.0), Z, [(0.9, 1.35), (1.35, 1.35), (1.5, 1.1)], n=20))
          .add("matte", HOLE, cross_recess((1.75, -5.2, 1.5), Z, 0.8, 0.04)), low.place())
    return b


def tmc_pins():
    z = tmc_pin("VM")[2]
    return pins([tmc_pin(n) for n in TMC_ROW1 + TMC_ROW2] + [(x, y, z) for (x, y) in P.TMC_SINGLE], 7.0)


def adxl():
    """GY-291 board with the ADXL345: its photo on both faces, the chip and the yellow capacitor stand out."""
    b, z0, z1 = Body(), Z_ADXL, Z_ADXL + 1.6
    x0, x1, y0, y1 = P.ADXL_BOARD
    top = Face("13_ADXL345_기울기센서_윗면.jpg", (x1, y0, z1), (x0, y0, z1), (x1, y1, z1))
    low = Face("13_ADXL345_기울기센서_밑면.jpg", (x0, y0, z0), (x1, y0, z0), (x0, y1, z0))
    board(b, P.ADXL_BOARD, z0, z1, [(x, y, 1.6) for (x, y) in P.ADXL_HOLES], 0.0, EDGE_BLUE, top, low)
    header(b, [adxl_pin(n)[:2] for n in ADXL_PINS], z1, "black")
    top.raised(b, 7.7, 12.0, 6.9, 10.2, 1.0, BLACK)
    top.raised(b, 8.4, 11.8, 12.0, 13.8, 1.6, (0.85, 0.55, 0.12))
    return b


def adxl_pins():
    return pins([adxl_pin(n) for n in ADXL_PINS], 7.0)
