"""Bought parts as simple solids and boxes, where they sit in the receiver (sizes from maker drawings, data sheets and
photos)."""
import printed_parts as P


def head_rooms():
    """Bought parts in the head box as boxes (design values; CM4-IO-BASE-A from the Waveshare drawing)."""
    F = P.FLOOR
    cx0, cx1, cy0, cy1 = P.CARRIER
    top = F + 9.0 + 1.6
    px = P.TMC_SINGLE[0][0]                         # x of the EN column of the motor driver
    rooms = [("CM4-IO-BASE-A board", (cx0, cx1, cy0, cy1, F + 9.0, top)),
             ("40-pin header", (cx0 + 6.6, cx0 + 58.7, cy1 - 5.5, cy1 - 0.5, top, top + 8.5)),
             (f"CM4 + heat sink (room up to {P.CM4_SINK} mm over the carrier; the sink in use reaches 11 mm)",
              (cx0 + 7.8, cx0 + 64.2, cy1 - 47.3, cy1 - 7.0, top, top + P.CM4_SINK)),
             ("USB-C (power in)", (cx0 - 2.0, cx0 + 6.0, cy1 - 15.3, cy1 - 6.2, top, top + 3.3)),
             # the bought right-angle plug (parts list 43), read on its photos with the 8.25 mm metal shell as the scale:
             # body 16.7 mm deep behind the shell, 12.7 mm wide, 7.6 mm thick, cable arm to +y
             ("USB-C power plug U2 (right-angle)", (cx0 - 2.3 - 16.7, cx0 - 2.0, cy1 - 17.1, cy1 - 4.4, top - 2.2, top + 5.5)),
             ("USB-C power plug U2, its cable arm", (cx0 - 2.3 - 16.6, cx0 - 2.3 - 9.3, cy1 - 4.4, cy1 + 10.8, top - 1.95, top + 5.25)),
             ("DSI / CAM0 / CAM1 sockets", (cx0 + 6.6, cx0 + 58.6, cy0 + 0.5, cy0 + 6.0, top, top + 2.5)),
             ("DISP socket", (cx0 + 0.5, cx0 + 6.0, cy1 - 38.0, cy1 - 17.0, top, top + 2.5)),
             ("4-pin fan header (photos, +-1 mm)", (cx0 + 1.0, cx0 + 5.4, cy1 - 49.1, cy1 - 36.9, top, top + 11.0)),
             ("slide switch", (cx0 + 68.6, cx0 + 73.2, cy0, cy0 + 9.0, top, top + 3.5)),
             ("HDMI", (cx0 + 74.7, cx0 + 89.0, cy0 + 0.5, cy0 + 17.5, top, top + 6.5)),
             ("USB-A (to the Pico)", (cx0 + 68.6, cx0 + 90.0, cy1 - 35.8, cy1 - 20.3, top, top + 16.0)),
             # cable U1 (parts list 32), read on its photos (+-0.5 mm): this plug is 13.8 mm deep, 16.3 wide and 8 thick once it is in
             ("USB-A right-angle plug of U1", (cx0 + 90.0, P.BX - P.WALL_T - 0.05, cy1 - 37.0, cy1 - 19.0, top, top + 16.0)),
             ("RJ45", (cx0 + 65.5, cx0 + 89.6, cy1 - 18.4, cy1 - 0.5, top, top + 13.5)),
             ("Pico H board (upside down)", (38.0, 59.0, 5.0, 56.0, F + P.PICO_SO, F + P.PICO_SO + 1.0)),
             ("Pico pins + dupont plugs", (38.0, 59.0, 5.0, 56.0, F + P.PICO_SO + 1.0, F + P.PICO_SO + 1.0 + 2.5 + 14.0)),
             ("Pico micro-USB socket (under the board, between the holes)", (44.75, 52.25, 3.7, 9.3, F + P.PICO_SO - 2.7, F + P.PICO_SO)),
             ("Pico micro-USB plug of U1 (on its photos 11.2 x 13.1 x 7.8 mm, 4.6 mm of it on the floor side of the socket)",
              (42.9, 54.1, -10.4, 2.7, F + 0.01, F + P.PICO_SO - 1.4 + 3.2)),
             ("TMC2209 PCB in its seat", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, P.TMC_SEAT[2] + 0.4, P.TMC_SEAT[3] - 0.4, F + 10.0, F + 11.6)),
             # no heat sink. Under the upside-down board: the trimmer at the EN/VM end (seller photo: next to the
             # short edge, toward the motor row; the box is drawn larger than the photo shows) and the soldered pin tails
             ("TMC2209 trimmer under the EN/VM end (seller photo, size and place estimated generously)",
              (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[0] + 5.4, P.TMC_SEAT[2] + 2.5, P.TMC_SEAT[2] + 9.0, F + 10.0 - 2.5, F + 10.0)),
             ("TMC2209 soldered pin tails under the motor row", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 58.4, 60.9, F + 10.0 - 2.0, F + 10.0)),
             ("TMC2209 soldered pin tails under the EN row", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 71.1, 73.6, F + 10.0 - 2.0, F + 10.0)),
             # from the photos of the bought driver (P.TMC_SINGLE): the two single pins and their spacer, the EN row
             # with plugs on EN, STEP and DIR only (MS1 .. NC stay free), the capacitors of the chip side
             ("TMC2209 spacer of the two single pins",
              (px - 1.27, px + 1.27, 66.0, 71.08, F + 11.6, F + P.TMC_SPACER_TOP)),
             ("TMC2209 single pin 1, up", (px - 0.35, px + 0.35, 66.92, 67.62, F + 11.6, F + 20.1)),
             ("TMC2209 single pin 2, up", (px - 0.35, px + 0.35, 69.46, 70.16, F + 11.6, F + 20.1)),
             ("TMC2209 motor row + plugs", (P.TMC_SEAT[0] + 0.4, P.TMC_SEAT[1] - 0.4, 58.4, 61.0, F + 11.6, F + 28.1)),
             ("TMC2209 spacers of the EN row", (px - 1.27, px + 19.05, 71.08, 73.62, F + 11.6, F + P.TMC_SPACER_TOP)),
             ("TMC2209 plug on EN", (px - 1.27, px + 1.29, 71.05, 73.62, F + 11.6, F + 28.1)),
             ("TMC2209 free pins MS1 .. NC", (px + 2.19, px + 13.05, 72.0, 72.7, F + 11.6, F + 20.1)),
             ("TMC2209 plugs on STEP and DIR", (px + 13.95, px + 19.05, 71.05, 73.62, F + 11.6, F + 28.1)),
             ("TMC2209 chip and capacitors", (px + 1.49, px + 18.89, 61.2, 71.0, F + 11.6, F + 13.4)),
             ("ADXL345 board on its standoffs", (P.ADXL_BOARD[0], P.ADXL_BOARD[1], P.ADXL_BOARD[2], P.ADXL_BOARD[3], F + P.ADXL_SO, F + P.ADXL_SO + 1.6)),
             ("ADXL345 pins up + plugs", (P.ADXL_BOARD[0], P.ADXL_BOARD[1], P.ADXL_BOARD[2], P.ADXL_BOARD[2] + 3.4, F + P.ADXL_SO + 1.6, F + P.ADXL_SO + 1.6 + 2.5 + 14.0))]
    for (ya, yb), (sx0, sx1) in zip(P.SPLIT_Y, P.SPLIT_XS):
        rooms.append((f"splitter board y {ya:.1f}..{yb:.1f}", (sx0, sx1, ya, yb, P.SPLIT_MID - P.SPLIT_T / 2, P.SPLIT_MID + P.SPLIT_T / 2)))
    # M.2 adapter (broken at 51 mm) and AX210 under the carrier; the adapter tail rests on its post,
    # the AX210 box covers a 2.25..4.2 mm socket and 1 mm more stack than estimated
    u0, v, ln, w = P.M2_U0, P.M2_V, P.M2_LEN, P.M2_W
    ya, yb = cy1 - v - w / 2.0, cy1 - v + w / 2.0
    zt = F + P.M2_POST[4]
    rooms.append(("M.2 adapter (broken at 51 mm), tail on its post", (cx0 + u0 - ln, cx0 + u0, ya, yb, zt, F + 9.0 - 2.25)))
    # microSD socket under the USB-C edge of the carrier (photo of the bought board: 14.5 mm deep, 22.5 .. 38.5 mm from the 40-pin edge) with
    # the card, which sticks out 2.5 mm; it lies over the tail of the adapter
    rooms.append(("microSD socket and card under the USB-C edge", (cx0 - 2.5, cx0 + 14.5, cy1 - 38.5, cy1 - 22.5, F + 9.0 - 1.9, F + 9.0)))
    rooms.append(("AX210 + MHF4 plugs under the adapter", (cx0 + u0 - 42.0, cx0 + u0 - 11.5, ya + 0.25, yb - 0.25, F - 1.3, zt - 2.0 + 1.95)))
    # buck on its pads (seller drawing): body, ears, screw heads, the wires out of the -y side
    bxc, byc = P.BUCK_C
    L, Wb, Hb, Lb, sp = P.BUCK
    zb = F + P.BUCK_PAD
    rooms += [("buck body (46 x 32 x 18)", (bxc - Lb / 2, bxc + Lb / 2, byc - Wb / 2, byc + Wb / 2, zb, zb + Hb)),
              ("buck ears + screw heads", (bxc - L / 2, bxc + L / 2, byc - 7.0, byc + 7.0, zb, zb + P.BUCK_EAR_T + 2.1)),
              ("buck wires (out of the -y side)", (bxc - 12.0, bxc + 12.0, byc - Wb / 2 - 8.0, byc - Wb / 2, zb, zb + 6.0))]
    # the four WAGO 221-412 that join the bare motor wires with cut jumpers, two stacks of two (crush ribs excluded)
    mw, md, mh = P.MWAGO
    rooms += [(f"motor WAGO 221-412, two stacked, stack {i + 1}", (x0 + 0.05, x0 + md - 0.05, P.MWAGO_Y0 + 0.25, P.MWAGO_Y0 + mw - 0.25, F + 0.01, F + 2.0 * mh))
              for i, x0 in enumerate(P.MWAGO_X)]
    return rooms


MOTOR_HALF = 21.15                      # NEMA17 42.3 mm, taken with square corners (the real corners are chamfered)
# the flat bosses on the face of the gearbox (x, z from the output axis): four round the corners, two in the middle
GB_PADS = ((-13.85, 11.05), (13.85, 11.05), (-13.85, -28.65), (13.85, -28.65), (-5.76, -15.3), (5.76, -15.3))
# the connector of the motor, measured on a photo of the seller with the drawing as the scale (JST PH 6-pin size):
# how far socket + plug stand over the motor side, their half width along y, their height range over the rear end, and the
# room for the bend of the four wires behind the plug
MOTOR_CONN = (8.4, 7.2, (1.7, 8.6), 6.5)


def gearbox_solid():
    """The 5840 worm gearbox in its seat, as on the maker's drawing (dimensions.py, GB_PLANE): body, six flat bosses,
    round boss on both sides, output shaft, the heads of the four lid screws (about 1.8 mm, from a photo)."""
    y0, y1 = P.GB_PLANE + P.GB_PAD, P.GB_PLANE + P.GB_PAD + P.GB_BODY
    parts_ = [P.C(3.9, (x, P.GB_PLANE, P.ZP + z), (x, y0 + 0.1, P.ZP + z)) for (x, z) in GB_PADS]
    parts_ += [P.C(P.GB_HUB_R, (0, P.GB_PLANE - P.GB_HUB, P.ZP), (0, y0 + 0.1, P.ZP)),
               P.C(P.GB_HUB_R, (0, y1 - 0.1, P.ZP), (0, y1 + P.GB_PAD + P.GB_HUB, P.ZP)),
               P.C(4.0, (0, P.GB_SHAFT_END, P.ZP), (0, P.GB_PLANE, P.ZP))]
    parts_ += [P.C(3.0, (x, y0 - 1.8, P.ZP + z), (x, y0 + 0.1, P.ZP + z)) for x in (-17.2, 17.2) for z in (17.3, -34.9)]
    return P.U(P.B(-20.0, 20.0, y0, y1, P.GB_BOT, P.GB_TOP), *parts_)


def motor_cable_rooms(zf):
    """Room the motor cable P4 takes in the base: the plug on the side of the motor (sx -1: toward the back, as on the
    photos of the bought set; +1: a motor mounted the other way round), the bend of the wires behind it, down through the
    pocket to the tray floor, along the floor under the motor through the tie point TIE_P4 and on to the front strip
    (x 41 and more), where the slack is coiled and tied (TIE_COIL). Boxes x0, x1, y0, y1, z0, z1."""
    out, (h, w, (z0, z1), bend) = {}, MOTOR_CONN
    yt = P.TIE_P4[1]
    for sx in (-1, 1):
        def bx(a, b):
            return min(sx * a, sx * b), max(sx * a, sx * b)
        xe = MOTOR_HALF + h + bend
        plug = (*bx(MOTOR_HALF, MOTOR_HALF + h), P.MOTOR_Y - w, P.MOTOR_Y + w, P.MOTOR_BOT + z0, P.MOTOR_BOT + z1)
        drop = (*bx(MOTOR_HALF + 2.0, xe), P.MOTOR_Y - 5.5, P.MOTOR_Y + 5.5, zf, P.MOTOR_BOT + z1 - 1.0)
        run = (min(drop[0], P.TIE_P4[0] - 4.0), max(drop[1], P.TIE_P4[0] + 4.0), yt - 4.0, P.MOTOR_Y + 5.5, zf, zf + 8.0)
        out[sx] = {"plug": plug, "drop": drop, "floor run": run,
                   "to the front strip": (P.TIE_P4[0] - 4.0, P.BAY_X + 12.0, yt - 6.0, yt + 6.0, zf, zf + 8.0)}
    return out


def motor_box():
    """Body of the NEMA17 motor under the gearbox: x0, x1, y0, y1, z0, z1."""
    return (-MOTOR_HALF, MOTOR_HALF, P.MOTOR_Y - MOTOR_HALF, P.MOTOR_Y + MOTOR_HALF, P.MOTOR_BOT, P.GB_BOT)


def power_bank_box():
    """Power bank on the bay floor at the door end, ports toward the door: x0, x1, y0, y1, z0, z1."""
    zf = P.PL_Z0 + P.PL_FLOOR
    return (-P.BANK[0] / 2, P.BANK[0] / 2, P.BANK_Y0, P.BANK_Y0 + P.BANK[1], zf, zf + P.BANK[2])
