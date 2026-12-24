"""Symbols of the receiver schematics: one symbol per bought module, plus standard symbols of the installed KiCad library.

The sheets split by function (power, control, radio) draw a module in parts, as units of one symbol. The whole-circuit
sheet draws every module in one piece: those symbols end in _one_sheet and have the same pin numbers and names.

Standard symbols (power, Device, Switch, Motor) are read from KICAD7_SYMBOL_DIR, default /usr/share/kicad/symbols.
"""
import os
import re

from .kicad_format import FACE, GU, m, n, q

STD_DIR = os.environ.get("KICAD7_SYMBOL_DIR", "/usr/share/kicad/symbols")

LIB = {}          # lib_id -> {"text": s-expression with %NAME% for the top name, "pins": {number: (unit, x_mm, y_mm)}, "box": {unit: (w, h)}}
CUSTOM = []       # lib_ids of the project library, in order


def module(name, units, numbers=True, ref="A", fs=1.8):
    """Rectangle symbol. units: list of dict(w, left, right, bottom, top, pitch, bh). A pin is (number, name, type) or None."""
    pins, boxes, parts = {}, {}, []
    for k, u in enumerate(units, 1):
        left, right = u.get("left", []), u.get("right", [])
        bottom, top = u.get("bottom", []), u.get("top", [])
        pitch, w, plen = u.get("pitch", 2), u["w"], u.get("pin_len", 2)
        rows = max(len(left), len(right), 1)
        h = u.get("bh", rows * pitch)
        span = rows * pitch
        s = ['(symbol "%s_%d_1"' % (name, k),
             '(rectangle (start %s %s) (end %s %s) (stroke (width 0.3) (type default)) (fill (type background)))'
             % (n(-w / 2), n(h / 2), n(w / 2), n(-h / 2))] + list(u.get("extra", []))

        def pin(num, nm, et, x, y, ang):
            s.append('(pin %s line (at %s %s %d) (length %s) (name %s (effects (font (size %s %s)))) '
                     '(number %s (effects (font (size 1.5 1.5)))))' % (et, n(x), n(y), ang, n(plen), q(nm), m(fs), m(fs), q(num)))
            pins[num] = (k, x * GU, y * GU)

        for i, p in enumerate(left):
            if p:
                pin(p[0], p[1], p[2], -(w / 2 + 2), span / 2 - pitch / 2 - i * pitch, 0)
        for i, p in enumerate(right):
            if p:
                pin(p[0], p[1], p[2], w / 2 + 2, span / 2 - pitch / 2 - i * pitch, 180)
        px = u.get("pin_pitch", 12)
        for i, p in enumerate(bottom):
            pin(p[0], p[1], p[2], (i - (len(bottom) - 1) / 2) * px, -(h / 2 + plen), 90)
        for i, p in enumerate(top):
            pin(p[0], p[1], p[2], (i - (len(top) - 1) / 2) * px, h / 2 + plen, 270)
        s.append(")")
        parts.append("\n".join(s))
        boxes[k] = (w, h)
    return register(name, parts, pins, boxes, numbers, ref)


def register(name, parts, pins, boxes, numbers, ref, corner=False):
    """Add a symbol to the project library. corner: the symbol origin is the top left corner of the body, not its centre."""
    head = '(symbol "%NAME%"' + ("" if numbers else " (pin_numbers hide)") + " (pin_names (offset 1)) (in_bom yes) (on_board yes)\n"
    props = "".join('(property "%s" %s (at 0 0 0) (effects (font (size 1.27 1.27))%s))\n' % (k, q(v), h_)
                    for k, v, h_ in (("Reference", ref, ""), ("Value", name, ""), ("Footprint", "", " hide"), ("Datasheet", "", " hide")))
    lid = "detecam_modules:" + name
    LIB[lid] = {"text": (head + props + "\n".join(parts) + "\n)").replace("(font (size", FACE), "pins": pins, "box": boxes,
                "name": name, "corner": corner}
    CUSTOM.append(lid)
    return lid


def box(name, w, h, pins, ref="A", fs=1.5, numbers=False, plen=2, extra=()):
    """Rectangle symbol for the one-sheet schematic: the whole module is one symbol and every pin has its own place.
    The origin is the top left corner of the body and positions run right and down, as on the sheet.
    A pin is (number, name, type, side, pos): side L or R with pos down from the top edge, T or B with pos from the left edge."""
    part = ['(symbol "%s_1_1"' % name,
            '(rectangle (start 0 0) (end %s %s) (stroke (width 0.3) (type default)) (fill (type background)))' % (n(w), n(-h))]
    part += list(extra)
    where = {}
    for num, nm, et, side, pos in pins:
        x, y, ang = {"L": (-plen, -pos, 0), "R": (w + plen, -pos, 180), "T": (pos, plen, 270), "B": (pos, -(h + plen), 90)}[side]
        part.append('(pin %s line (at %s %s %d) (length %s) (name %s (effects (font (size %s %s)))) '
                    '(number %s (effects (font (size 1.3 1.3)))))' % (et, n(x), n(y), ang, n(plen), q(nm), m(fs), m(fs), q(num)))
        where[num] = (1, x * GU, y * GU)
    part.append(")")
    return register(name, ["\n".join(part)], where, {1: (w, h)}, numbers, ref, corner=True)


def standard(lib, name):
    """Copy a symbol from the installed KiCad library."""
    text = open(os.path.join(STD_DIR, lib + ".kicad_sym"), encoding="utf-8").read()
    i = text.find('(symbol "%s"' % name)
    depth, j, in_str = 0, i, False
    while True:
        c = text[j]
        if in_str:
            if c == "\\":
                j += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                break
        j += 1
    s = text[i:j + 1]
    pins = {}
    for x, y, num in re.findall(r'\(pin\s+\S+\s+\S+\s*\(at\s+([-\d.]+)\s+([-\d.]+)\s+[-\d.]+\)\s*\(length\s+[-\d.]+\).*?'
                                r'\(number\s+"([^"]*)"', s, re.S):
        pins[num] = (1, float(x), float(y))
    lid = lib + ":" + name
    LIB[lid] = {"text": s.replace('(symbol "%s"' % name, '(symbol "%NAME%"', 1), "pins": pins, "box": {}, "name": name}
    return lid


P, PI, PO, IN, OUT, BI = "passive", "power_in", "power_out", "input", "output", "bidirectional"

# CC is the lowest pin of the two: the power switch and its two Wagos hang under the CC wire and cross nothing
BANK = module("Power_Bank_USB_C_PD", [dict(w=8, right=[("VBUS", "VBUS", PO), ("GND", "GND", P), ("CC", "CC", BI)])],
              numbers=False, ref="BT")
TRIG = module("USB_PD_Trigger", [dict(w=8, left=[("VBUS", "VBUS", PI), ("GND", "GND", P), ("CC", "CC", BI)],
                                      right=[("OUT+", "OUT+", PO), None, ("OUT-", "OUT−", P)])], numbers=False)

def wago(name, holes, up):
    """Lever splicing connector drawn as a small terminal block: numbered holes on one side, the common conductor inside."""
    k = 1 if up else -1
    xs = [(i - (len(holes) - 1) / 2) * 2 for i in range(len(holes))]
    extra = ['(polyline (pts (xy %s %s) (xy %s %s)) (stroke (width 0.6) (type default)) (fill (type none)))'
             % (n(xs[0]), n(0.75 * k), n(xs[-1]), n(0.75 * k))]
    for x, hole in zip(xs, holes):
        extra.append('(polyline (pts (xy %s %s) (xy %s %s)) (stroke (width 0.25) (type default)) (fill (type none)))'
                     % (n(x), n(1.5 * k), n(x), n(0.75 * k)))
        extra.append('(circle (center %s %s) (radius 0.45) (stroke (width 0.25) (type default)) (fill (type outline)))'
                     % (n(x), n(0.75 * k)))
        extra.append('(text %s (at %s %s 0) (effects (font (size 1.6 1.6))))' % (q(hole), n(x), n(-0.55 * k)))
    pins = [(hole, "~", P) for hole in holes]
    return module(name, [dict(w=len(holes) * 2 + 1, bh=3, pin_pitch=2, pin_len=1, extra=extra, **{"top" if up else "bottom": pins})],
                  numbers=False, ref="TB")


WAGO2 = wago("Wago_221_412", ["2", "1"], True)
WAGO5 = wago("Wago_221_415", ["1", "2", "3", "4", "5"], True)
WAGO5T = wago("Wago_221_415_holes_down", ["1", "2", "3", "4", "5"], False)
BUCK = module("Buck_5V_5A", [dict(w=8, left=[("IN+", "IN+", PI), None, ("IN-", "IN−", P)],
                                  right=[("OUT+", "OUT+", PO), None, ("OUT-", "OUT−", P)])], numbers=False)
TMC = module("MKS_TMC2209_V2", [
    dict(w=8, left=[("VM", "VM", PI), None, ("GND_M", "GND", P)]),
    dict(w=16, left=[("VIO", "VDD(VIO)", PI), ("EN", "EN", IN), ("STEP", "STEP", IN), ("DIR", "DIR", IN), ("GND_L", "GND", P)],
         right=[("2B", "2B", OUT), ("2A", "2A", OUT), ("1A", "1A", OUT), ("1B", "1B", OUT), ("MS1", "MS1", IN), ("MS2", "MS2", IN),
                ("PDN", "PDN(UART)", BI), ("CLK", "CLK", IN)])], numbers=False)
ADXL = module("GY_291_ADXL345", [dict(w=14, left=[("VCC", "VCC", PI), ("SDA", "SDA", BI), ("SCL", "SCL", IN), ("GND", "GND", P)],
                                      right=[("CS", "CS", IN), ("SDO", "SDO", BI), ("INT1", "INT1", OUT), ("INT2", "INT2", OUT)])],
              numbers=False)
PICO_RIGHT = [("4", "GP2", BI), ("5", "GP3", BI), ("6", "GP4", BI), ("7", "GP5", BI), ("9", "GP6", BI), ("10", "GP7", BI),
              ("11", "GP8", BI), ("12", "GP9", BI), ("14", "GP10", BI), ("3", "GND", P), None, None,
              ("36", "3V3(OUT)", PO), ("15", "GP11", BI), ("16", "GP12", BI), ("17", "GP13", BI), ("18", "GND", P),
              None, None, None, None, None, ("19", "GP14", BI), ("20", "GP15", BI), ("38", "GND", P)]
PICO_LEFT = [("1", "GP0", BI), ("2", "GP1", BI), ("8", "GND", P), ("13", "GND", P), ("21", "GP16", BI), ("22", "GP17", BI),
             ("23", "GND", P), ("24", "GP18", BI), ("25", "GP19", BI), ("26", "GP20", BI), ("27", "GP21", BI), ("28", "GND", P),
             ("29", "GP22", BI), ("30", "RUN", IN), ("31", "GP26_ADC0", BI), ("32", "GP27_ADC1", BI), ("33", "AGND", P),
             ("34", "GP28_ADC2", BI), ("35", "ADC_VREF", P), ("37", "3V3_EN", IN), ("39", "VSYS", P), ("40", "VBUS", P)]
PICO = module("RaspberryPi_Pico_H", [
    dict(w=18, left=[("B1", "VBUS", PI), ("B2", "D−", BI), ("B3", "D+", BI), ("B5", "GND", P), None] + PICO_LEFT,
         right=PICO_RIGHT)])
CM4 = module("CM4_IO_BASE_A_with_CM4", [
    dict(w=6, left=[("C_VBUS", "VBUS", PI), None, ("C_GND", "GND", P)]),
    dict(w=12, right=[("A_VBUS", "VBUS", PO), ("A_D-", "D−", BI), ("A_D+", "D+", BI), ("A_GND", "GND", P)]),
    dict(w=8, bh=2.4, left=[("M2", "M.2", BI)])], numbers=False)
SP_HDR_L = [("2L", "CTRL1", IN), ("4R", "CTRL2", IN), ("3R", "CTRL3", IN), ("3L", "CTRL4", IN), ("2R", "CTRL5", IN),
            ("4L", "CTRL6", IN), ("5R", "CTRL7", IN), ("5L", "CTRL8", IN), ("6R", "CTRL9", IN), ("8L", "GND", P)]
SP_HDR_R = [("1L", "+5V", P), ("1R", "+3.3V", P), ("6L", "NC", P), ("7L", "NC", P), ("7R", "NC", P), ("8R", "GND", P)]
SP_PORTS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "R1", "R2", "R3", "R4", "L1", "L2", "L3", "L4"]
SP16T = module("SP16T_Core_Board", [
    dict(w=6, left=[("XH+", "+5V", PI), None, ("XH-", "GND", P)]),
    dict(w=16, left=SP_HDR_L, right=SP_HDR_R),
    dict(w=10, pitch=2.5, bh=80, left=[None] + [x for p in SP_PORTS for x in ((p, "~", P), None)],
         right=[None] * 14 + [("COM", "~", P)])])      # ports 5 apart, the common port between B7 and B8
ADAPTER = module("Adapter_UFL_SMA", [dict(w=5, bh=1.6, left=[("1", "~", P)], right=[("2", "~", P)])], numbers=False, ref="CP")
ATT = module("Attenuator_SMA_6dB", [dict(w=6, bh=2.4, left=[("1", "~", P)], right=[("2", "~", P)])], numbers=False, ref="AT")
WILK = module("Wilkinson_Divider_2way", [dict(w=8, left=[None, ("S", "S", P), None], right=[("1", "1", P), None, ("2", "2", P)])],
              numbers=False, ref="PS")
WILK_C = module("Wilkinson_Combiner_2way", [dict(w=8, left=[("2", "2", P), None, ("1", "1", P)], right=[None, ("S", "S", P), None])],
                numbers=False, ref="PS")
PIGTAIL = module("Pigtail_SMA_MHF4", [dict(w=6, bh=2.4, left=[("SMA", "~", P)], right=[("MHF4", "~", P)])], numbers=False, ref="W")
AX210 = module("Intel_AX210NGW", [dict(w=6, pitch=5, left=[("ANT_A", "ANT A", P), None, ("ANT_B", "ANT B", P)],
                                       right=[None, ("M2", "M.2", BI), None])], numbers=False)
M2ADP = module("M2_Adapter_M_to_AE_key", [dict(w=11, bh=2.4, left=[("AE", "A+E-key", BI)], right=[("M", "M-key", BI)])], numbers=False)


# ---- symbols of the one-sheet schematic: the same parts with the same pin numbers and names, each module drawn whole
PICO_PIN = {p[0]: p for p in PICO_LEFT + PICO_RIGHT if p}
SP_HDR = {p[0]: p for p in SP_HDR_L + SP_HDR_R}


def pico_row(k):
    """Row of pin k (1 to 20) under the top edge of the body, as seen from above. Pin 41 - k is on the same row on the other side."""
    return 9 + 1.5 * (k - 1) + (3 if k >= 15 else 0) + (3 if k >= 19 else 0)


PICO_1 = box("RaspberryPi_Pico_H_one_sheet", 18, 45,
             [(str(k), PICO_PIN[str(k)][1], PICO_PIN[str(k)][2], "L", pico_row(k)) for k in range(1, 21)]
             + [(str(41 - k), PICO_PIN[str(41 - k)][1], PICO_PIN[str(41 - k)][2], "R", pico_row(k)) for k in range(1, 21)]
             + [("B1", "VBUS", PI, "R", 1.5), ("B2", "D−", BI, "R", 3), ("B3", "D+", BI, "R", 4.5), ("B5", "GND", P, "R", 6)],
             numbers=True)
SP16T_1 = box("SP16T_Core_Board_one_sheet", 26, 27,
              [(port, "~", P, "L", 1.5 + 1.5 * j) for j, port in enumerate(SP_PORTS)]
              + [("COM", "~", P, "R", 7)]
              + [(num, SP_HDR[num][1], P, "R", 12 + 1.5 * j) for j, num in enumerate(("1L", "1R", "6L", "7L", "7R", "8R"))]
              + [("XH+", "+5V", PI, "T", 4), ("XH-", "GND", P, "B", 2)]
              + [(num, SP_HDR[num][1], SP_HDR[num][2], "B", 6 + 2 * j)
                 for j, num in enumerate(("6R", "5L", "5R", "4L", "2R", "3L", "3R", "4R", "2L", "8L"))],
              numbers=True)
TMC_1 = box("MKS_TMC2209_V2_one_sheet", 16, 15,
            [("2B", "2B", OUT, "L", 1.5), ("2A", "2A", OUT, "L", 3), ("1A", "1A", OUT, "L", 6.5), ("1B", "1B", OUT, "L", 8.5),
             ("EN", "EN", IN, "R", 3), ("STEP", "STEP", IN, "R", 4.5), ("DIR", "DIR", IN, "R", 6), ("GND_L", "GND", P, "R", 7.5),
             ("MS1", "MS1", IN, "R", 9), ("MS2", "MS2", IN, "R", 10.5), ("PDN", "PDN(UART)", BI, "R", 12),
             ("CLK", "CLK", IN, "R", 13.5), ("VM", "VM", PI, "T", 4), ("VIO", "VDD(VIO)", PI, "T", 12), ("GND_M", "GND", P, "B", 4)])
ADXL_1 = box("GY_291_ADXL345_one_sheet", 12, 7.5,
             [("CS", "CS", IN, "L", 1.5), ("SDO", "SDO", BI, "L", 3), ("INT1", "INT1", OUT, "L", 4.5), ("INT2", "INT2", OUT, "L", 6),
              ("VCC", "VCC", PI, "R", 1.5), ("SDA", "SDA", BI, "R", 3), ("SCL", "SCL", IN, "R", 4.5), ("GND", "GND", P, "R", 6)])
CM4_1 = box("CM4_IO_BASE_A_with_CM4_one_sheet", 28, 7.5,
            [("A_VBUS", "VBUS", PO, "L", 1.5), ("A_D-", "D−", BI, "L", 3), ("A_D+", "D+", BI, "L", 4.5), ("A_GND", "GND", P, "L", 6),
             ("C_VBUS", "VBUS", PI, "R", 1.5), ("C_GND", "GND", P, "R", 4.5), ("M2", "M.2", BI, "T", 22)])
AX210_1 = box("Intel_AX210NGW_one_sheet", 12, 10, [("ANT_A", "ANT A", P, "L", 2), ("ANT_B", "ANT B", P, "L", 6), ("M2", "M.2", BI, "B", 6)])
M2ADP_1 = box("M2_Adapter_M_to_AE_key_one_sheet", 10, 2.5, [("AE", "~", BI, "T", 5), ("M", "~", BI, "B", 5)], plen=1)
ADAPTER_1 = box("Adapter_UFL_SMA_one_sheet", 5, 1, [("1", "~", P, "L", 0.5), ("2", "~", P, "R", 0.5)], ref="CP", plen=1.5)


def small_antenna():
    """Antenna for rows 1.5 grid units apart: the feed pin on the right, the element opening to the left."""
    g = "(stroke (width 0.25) (type default)) (fill (type none))"
    part = "\n".join(['(symbol "Antenna_one_sheet_1_1"',
                      "(polyline (pts (xy -1.9 1.1) (xy 0.3 0) (xy -1.9 -1.1)) %s)" % g,
                      "(polyline (pts (xy -1.9 0) (xy 1.27 0)) %s)" % g,
                      '(pin passive line (at 2.54 0 180) (length 1.27) (name "~" (effects (font (size 1.27 1.27)))) '
                      '(number "1" (effects (font (size 1.27 1.27)))))', ")"])
    return register("Antenna_one_sheet", [part], {"1": (1, 2.54, 0.0)}, {1: (2, 1)}, False, "AE")


ANT_1 = small_antenna()

V15, V5, V33, GND, FLAG = (standard("power", x) for x in ("+15V", "+5V", "+3V3", "GND", "PWR_FLAG"))
CAP, SWITCH, MOTOR, ANT = standard("Device", "C_Polarized"), standard("Switch", "SW_SPST"), \
    standard("Motor", "Stepper_Motor_bipolar"), standard("Device", "Antenna")
