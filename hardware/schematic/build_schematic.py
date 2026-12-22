#!/usr/bin/env python3
"""Write the KiCad 7 schematics of the DeteCam receiver (module-level wiring, no PCB).

The same circuit is drawn twice, because KiCad cannot place one part on two sheets of one project:

  detecam_receiver              one sheet with every module and every wire; one module is one symbol (page 1 of 회로도.pdf)
  detecam_receiver_by_function  the same circuit split by function into power / control / radio sheets, with the tables
                                (pages 2 to 4). TMC2209, CM4 board and SP16T are drawn there as units of one symbol

Pins, wire names and values are those of hardware/배선표.md (sections 2 and 3), the radio chain is
hardware/조립_순서.md section 3 and the antenna-to-port pairs are section 4 of the same file.
Design values, not checked on the real parts.

    python3 build_schematic.py      # writes detecam_receiver.kicad_sch, detecam_receiver_by_function.kicad_sch,
                                    # power/control/radio.kicad_sch, detecam_modules.kicad_sym,
                                    # detecam_title_block.kicad_wks, the two .kicad_pro files, sym-lib-table

Voltages, currents and wire limits written on the sheets come from power_budget.py (same folder).
Standard symbols (power, Device, Switch, Motor) are copied from the installed KiCad library
(KICAD7_SYMBOL_DIR, default /usr/share/kicad/symbols). Coordinates below are in grid units of 2.54 mm.
"""
import json
import os
import re
import uuid

import power_budget as pb

HERE = os.path.dirname(os.path.abspath(__file__))
STD_DIR = os.environ.get("KICAD7_SYMBOL_DIR", "/usr/share/kicad/symbols")
ONE_SHEET, BY_FUNCTION = "detecam_receiver", "detecam_receiver_by_function"
GU = 2.54
NAMESPACE = uuid.UUID("6f0e7c1e-3b8e-4d0a-9a58-0d7e2c2c0001")
_count = [0]
DATE, REV = "2026-12-22", "3"
TITLE_BLOCK = "detecam_title_block.kicad_wks"
FACE = '(font (face "Noto Sans CJK KR") (size'      # the KiCad stroke font has no Hangul


def uid(tag=""):
    _count[0] += 1
    return str(uuid.uuid5(NAMESPACE, "%s-%d" % (tag, _count[0])))


def n(v):
    return ("%.4f" % (v * GU)).rstrip("0").rstrip(".")


def m(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


# ------------------------------------------------------------------ symbol library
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

BANK = module("Power_Bank_USB_C_PD", [dict(w=8, right=[("VBUS", "VBUS", PO), ("CC", "CC", BI), ("GND", "GND", P)])],
              numbers=False, ref="BT")
TRIG = module("USB_PD_Trigger", [dict(w=8, left=[("VBUS", "VBUS", PI), ("CC", "CC", BI), ("GND", "GND", P)],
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

ROOT_UUID = {BY_FUNCTION: str(uuid.uuid5(NAMESPACE, "root")), ONE_SHEET: str(uuid.uuid5(NAMESPACE, "root-one-sheet"))}


# ------------------------------------------------------------------ one sheet
class Sheet:
    def __init__(self, key, name, comment, page, paper="A3", project=BY_FUNCTION, root=False):
        """root: this sheet is the top sheet of its project and is written to <project>.kicad_sch."""
        self.key, self.name, self.comment, self.page, self.paper = key, name, comment, page, paper
        self.project, self.root, top = project, root, ROOT_UUID[project]
        self.sym_uuid = str(uuid.uuid5(NAMESPACE, "sheet-" + key))
        self.uuid = top if root else str(uuid.uuid5(NAMESPACE, "file-" + key))
        self.path = "/" + top if root else "/%s/%s" % (top, self.sym_uuid)
        self.items, self.used, self.placed, self.npwr = [], [], {}, 0

    def tip(self, ref, pin):
        lid, x, y, rot, mirror = self._find(ref, pin)
        _, px, py = LIB[lid]["pins"][pin]
        dx, dy = (-px if mirror else px) / GU, -py / GU
        if rot == 90:
            dx, dy = dy, -dx
        elif rot == 270:
            dx, dy = -dy, dx
        elif rot == 180:
            dx, dy = -dx, -dy
        return (x + dx, y + dy)

    def _find(self, ref, pin):
        for (r, unit), v in self.placed.items():
            if r == ref and LIB[v[0]]["pins"][pin][0] == unit:
                return v
        raise KeyError((ref, pin))

    def sym(self, lid, ref, value, at=None, pin=None, unit=1, rot=0, text="above2", fs=1.8, tx=None, note=None,
            hide_value=False, mirror=False):
        """Place a symbol. pin=(number, (x, y)) puts that pin's tip at (x, y). mirror: flipped left to right (not with rot)."""
        if lid not in self.used:
            self.used.append(lid)
        if pin:
            _, px, py = LIB[lid]["pins"][pin[0]]
            at = (pin[1][0] - (-px if mirror else px) / GU, pin[1][1] + py / GU)
        x, y = at
        self.placed[(ref, unit)] = (lid, x, y, rot, mirror)
        w, h = LIB[lid]["box"].get(unit, (4, 4))
        left, topy = (x, y) if LIB[lid].get("corner") else (x - w / 2, y - h / 2)
        multi = len(LIB[lid]["box"]) > 1
        if text == "above2":                    # reference and value on one line, the note under it
            rp, vp, just = (left, topy - 1.75), (left + 1.4 + 0.62 * (len(ref) + multi), topy - 1.75), "(justify left bottom)"
            if note:
                self.text(note, left, topy - 0.5, 1.5)
        elif text == "above1":
            rp, vp, just = (left, topy - 0.5), (left + 1.2 + 0.62 * len(ref), topy - 0.5), "(justify left bottom)"
        elif text == "right":
            rp, vp, just = (x + 1.2, y - 0.9), (x + 1.2, y + 0.9), "(justify left)"
        elif text == "below2":
            rp, vp, just = (left, topy + h + 1.1), (left, topy + h + 2.3), "(justify left bottom)"
        else:                                   # explicit positions: tx = ((rx, ry), (vx, vy))
            rp, vp, just = tx[0], tx[1], "(justify left bottom)"
        if mirror:                              # KiCad flips the justification of the fields with the symbol
            just = just.replace("left", "right")
        hide_ref = " hide" if ref.startswith("#") else ""
        self.items.append(
            '(symbol (lib_id %s) (at %s %s %d)MIRROR (unit %d) (in_bom yes) (on_board yes) (dnp no)\n  (uuid %s)\n'
            '  (property "Reference" %s (at %s %s FANG) (effects (font (size %s %s) bold) %s%s))\n'
            '  (property "Value" %s (at %s %s FANG) (effects (font (size %s %s)) %s%s))\n'
            '  (property "Footprint" "" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n'
            '  (property "Datasheet" "" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n'
            '  (instances (project %s (path %s (reference %s) (unit %d))))\n)'
            % (q(lid), n(x), n(y), rot, unit, uid(ref), q(ref), n(rp[0]), n(rp[1]), m(fs), m(fs), just, hide_ref,
               q(value), n(vp[0]), n(vp[1]), m(fs), m(fs), just, " hide" if value == "" or hide_value else "",
               n(x), n(y), n(x), n(y), q(self.project), q(self.path), q(ref), unit))
        self.items[-1] = self.items[-1].replace("FANG", "90" if rot in (90, 270) else "0")     # fields of a turned symbol stay level
        self.items[-1] = self.items[-1].replace("MIRROR", " (mirror y)" if mirror else "")

    def power(self, lid, x, y, name_at=None):
        """Power symbol. name_at=(dx, dy): where its name goes from (x, y) when the usual place is taken."""
        self.npwr += 1
        name = lid.split(":")[1]
        ref = ("#FLG%d%02d" if name == "PWR_FLAG" else "#PWR%d%02d") % (self.page, self.npwr)
        if name == "PWR_FLAG":
            tx = ((x, y - 3), (x + 0.6, y - 1.1))
        elif name == "GND":
            tx = ((x, y + 3), (x + 0.8, y + 1.5))
        else:
            tx = ((x, y - 3), (x + 0.5, y - 1.2))
        if name_at:
            tx = (tx[0], (x + name_at[0], y + name_at[1]))
        self.sym(lid, ref, name, at=(x, y), text="xy", tx=tx, fs=1.5, hide_value=(name == "PWR_FLAG"))

    def wire(self, *pts):
        for a, b in zip(pts, pts[1:]):
            self.items.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))'
                              % (n(a[0]), n(a[1]), n(b[0]), n(b[1]), uid("w")))

    def junction(self, x, y):
        self.items.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid %s))' % (n(x), n(y), uid("j")))

    def nc(self, *pts):
        for x, y in pts:
            self.items.append('(no_connect (at %s %s) (uuid %s))' % (n(x), n(y), uid("nc")))

    def label(self, name, x, y, size=1.6):
        self.items.append('(label %s (at %s %s 0) (effects (font (size %s %s)) (justify left bottom)) (uuid %s))'
                          % (q(name), n(x), n(y), m(size), m(size), uid("l")))

    def text(self, s, x, y, size=1.8, bold=False, just="left"):
        self.items.append('(text %s (at %s %s 0) (effects (font (size %s %s)%s) (justify %s bottom)) (uuid %s))'
                          % (q(s), n(x), n(y), m(size), m(size), " bold" if bold else "", just, uid("t")))

    def line(self, a, b, width=0.15):
        self.items.append('(polyline (pts (xy %s %s) (xy %s %s)) (stroke (width %s) (type solid)) (uuid %s))'
                          % (n(a[0]), n(a[1]), n(b[0]), n(b[1]), m(width), uid("p")))

    def table(self, x, y, widths, rows, size=1.5, rh=1.5):
        """Ruled table, one text per cell, the first row bold. Returns the y of its bottom edge."""
        total, bottom = sum(widths), y + len(rows) * rh
        for k in range(len(rows) + 1):
            self.line((x, y + k * rh), (x + total, y + k * rh), 0.3 if k in (0, 1, len(rows)) else 0.1)
        xx = x
        for k in range(len(widths) + 1):
            self.line((xx, y), (xx, bottom), 0.3 if k in (0, len(widths)) else 0.1)
            xx += widths[k] if k < len(widths) else 0
        for r, row in enumerate(rows):
            xx = x
            for c, cell in enumerate(row):
                self.text(cell, xx + 0.4, y + (r + 1) * rh + 0.05, size, bold=(r == 0))    # KiCad leaves room under the glyphs
                xx += widths[c]
        return bottom

    def dash(self, *pts):
        self.items.append('(polyline (pts %s) (stroke (width 0.3) (type dash)) (uuid %s))'
                          % (" ".join("(xy %s %s)" % (n(x), n(y)) for x, y in pts), uid("p")))

    def subsheet(self, sub, x, y, w, h):
        self.items.append(
            '(sheet (at %s %s) (size %s %s) (fields_autoplaced)\n  (stroke (width 0.3) (type solid)) (fill (color 255 255 225 1.0))\n'
            '  (uuid %s)\n  (property "Sheetname" %s (at %s %s 0) (effects (font (size 2.5 2.5) bold) (justify left bottom)))\n'
            '  (property "Sheetfile" %s (at %s %s 0) (effects (font (size 1.6 1.6)) (justify left top)))\n'
            '  (instances (project %s (path %s (page "%d"))))\n)'
            % (n(x), n(y), n(w), n(h), sub.sym_uuid, q(sub.name), n(x), n(y - 0.5), q(sub.key + ".kicad_sch"), n(x), n(y + h + 0.4),
               q(self.project), q("/" + ROOT_UUID[self.project]), sub.page))

    def write(self):
        libs = "\n".join(LIB[lid]["text"].replace("%NAME%", lid) for lid in self.used)
        out = ('(kicad_sch (version 20230121) (generator eeschema)\n(uuid %s)\n(paper %s)\n'
               '(title_block (title "DeteCam 수신기 회로도 (모듈 수준 · 납땜과 PCB 없음)") (date %s) (rev %s) (company "DeteCam")\n'
               ' (comment 1 %s) (comment 2 "설계값이다. 실물로 잇고 잰 값이 아니다. 핀 · 선 이름은 hardware/배선표.md와 같다"))\n'
               '(lib_symbols\n%s\n)\n%s\n%s)\n'
               % (self.uuid, q(self.paper), q(DATE), q(REV), q(self.comment), libs, "\n".join(self.items).replace("(font (size", FACE),
                  '(sheet_instances (path "/" (page "1")))\n' if self.root else ""))
        name = self.project if self.root else self.key
        with open(os.path.join(HERE, name + ".kicad_sch"), "w", encoding="utf-8") as f:
            f.write(out)


# ------------------------------------------------------------------ sheet 1: power
def amps(a):
    return "%.0f mA" % (1000 * a) if a < 0.0095 else "%.2f A" % a


def va(volts, typical, top):
    """Text beside a wire: voltage, typical current / maximum current."""
    return "%s · %s / %s" % ("GND" if volts == 0 else "%g V" % volts, "%.2f" % typical if typical >= 0.0095 else amps(typical),
                             amps(top))


WIRE = {w[0]: w for w in pb.WIRES}


def wire_va(name):
    w = WIRE[name]
    return va(w[2], w[3], w[4])


def build_power():
    """Power runs left to right along the top rail (15 V, after the buck 5 V) and comes back along the bottom rail (GND).
    A Wago is drawn with its rail running on to the right: every wire that leaves the Wago is one branch of that rail, and
    the text beside each hole names the wire that goes into it."""
    s = Sheet("power", "전원", "2/4 전원: 보조배터리 PD 15 V → 전원 스위치 → 와고 A–B → 벅 5 V → 와고 C–D", 2)
    s.text("전원  ·  보조배터리 하나로 모터(15 V)와 컴퓨터(5 V)를 함께 돌린다", 8, 9, 3, True)
    s.text("선 옆 숫자 = 전압 · 보통 전류 / 최대 전류 (보통 = 캡처만, 최대 = 모터가 돌며 캡처).  "
           "모두 계산값 · 판매 표기 · 데이터시트 값이고 실물로 잰 값이 아니다.", 8, 11.6, 1.8)
    top, gnd = 24, 50                   # the two rails
    mid = (top + gnd) // 2 - 2          # supply pin of every load, its ground pin is 4 below
    xa, xb, xc, xd, xe, xf = 86, 101, 115, 123, 134, 146    # branches: A4, A2 input, A2 output, Wago C-D hole 1, A7, A6
    typ, worst = pb.TYPICAL, pb.WORST
    holes = lambda x0: [x0 + 2 * k for k in range(5)]

    def rail(y, *xs):
        """Horizontal wire through xs, with a junction dot at every point between its two ends."""
        s.wire(*[(x, y) for x in xs])
        for x in xs[1:-1]:
            s.junction(x, y)

    def load(x):
        """Branch of one load: from the top rail down into its supply pin, from its ground pin down to the bottom rail."""
        s.wire((x, top), (x, mid), (x + 1, mid))
        s.wire((x + 1, mid + 4), (x, mid + 4), (x, gnd))

    def plugged(x0, y, names):
        """Beside each hole of a Wago: the wire that goes into it."""
        for k, name in enumerate(names):
            s.text(name, x0 + 2 * k, y, 1.3, just="")           # no left or right: centred on the hole

    # ---- base: power bank, PD trigger, switch, Wago E
    s.text("받침 (끄덕이지 않음)", 8, top - 7.5, 2.2, True)
    s.sym(BANK, "BT1", "보조배터리", pin=("VBUS", (18, top)), note="USB-C PD")
    s.text("15 V × 3 A = 45 W까지\n(판매 표기)", 8, top + 7.6, 1.4)
    s.sym(TRIG, "A1", "USB PD 트리거", pin=("VBUS", (27, top)), note="딥 스위치 15 V")
    s.text("정격 전류 미확인\n단자 번호: 받은 뒤 확인", 29, top + 7.6, 1.4)
    for y in (top, top + 2, top + 4):
        s.wire((18, y), (27, y))
    s.text("P1 · " + wire_va("P1"), 18.3, top - 0.5, 1.4)
    s.text("USB-C 케이블 0.3 m\n굵기 · 정격 미확인", 18.3, top + 7.6, 1.4)
    s.wire((39, top), (43, top))
    s.sym(SWITCH, "S1", "KCD-101A", at=(45, top), text="xy", tx=((42.6, top - 2.6), (45, top - 2.6)))
    s.text("SW2", 40.2, top - 0.5, 1.4)
    s.text("SW1", 47.7, top - 0.5, 1.4)
    s.text("SW2 · SW1\n(스위치에 달린 선)\n" + wire_va("SW2 · SW1") + "\n스위치 · 선 정격 미확인", 40.6, top + 5.0, 1.4)
    s.sym(WAGO2, "TB1", "와고 E (221-412)", pin=("2", (51, top)), text="xy", tx=((49.5, top + 7.3), (52.4, top + 7.3)))
    plugged(51, top + 5.4, ("SW1", "P2"))
    s.text("P2 빨강 22 AWG 65 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P2"), pb.wire_drop("P2")), 53.6, top - 0.5, 1.4)
    s.wire((39, top + 4), (40, top + 4), (40, gnd))
    s.text("P3 검정 22 AWG 50 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P3"), pb.wire_drop("P3")), 40.6, gnd - 0.5, 1.4)
    s.dash((62, top - 5.5), (62, gnd + 3.5))
    s.text("속 빈 축", 62.4, top - 4.4, 1.5)
    # ---- 15 V: Wago A (top) and B (bottom), capacitor, motor driver, buck input
    s.text("머리 상자 (±40° 끄덕임)", 63, top - 7.5, 2.2, True)
    rail(top, 47, 51, 53, 64, *holes(66), 78, xa, xb)
    rail(gnd, 40, 64, *holes(66), 78, xa, xb)
    s.power(FLAG, 64, top)
    s.power(FLAG, 64, gnd)
    s.sym(WAGO5, "TB2", "와고 A (+15 V)", pin=("1", (66, top)), text="xy", tx=((64.5, top + 7.3), (67.4, top + 7.3)))
    plugged(66, top + 5.4, ("P2", "P5", "L1", "빈", "C1"))
    s.text("221-415 · 32 A (데이터시트)", 64.5, top + 8.5, 1.4)
    s.sym(WAGO5T, "TB3", "와고 B (GND)", pin=("1", (66, gnd)), text="xy", tx=((64.5, gnd - 5.9), (67.4, gnd - 5.9)))
    plugged(66, gnd - 4.45, ("P3", "P5", "L2", "빈", "C1"))
    c1 = (top + gnd) / 2
    s.sym(CAP, "C1", "100 µF 35 V", at=(78, c1), text="xy", tx=((79.2, c1 - 0.6), (79.2, c1 + 1.4)))
    s.text("105 ℃ (판매 표기)\nESR 미확인", 79.2, c1 + 4.6, 1.3)
    s.wire((78, top), (78, c1 - 1.5))
    s.wire((78, c1 + 1.5), (78, gnd))
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VM", (xa + 1, mid)), unit=1, text="xy", tx=((xa + 3, mid - 3.8), (xa + 3, mid - 2.4)),
          fs=1.5)
    s.text("모터 전원 VM %g~%g V\n(데이터시트)\n최대 %.2f A (Vref %.2f V, 계산값)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX, pb.I_VM_MAX, pb.VREF_START),
           xa + 3, mid + 8.7, 1.4)
    load(xa)
    s.text("L1 · L2 듀폰 선\n(28 AWG로 봄, 허용 1.4 A)\n%s · 강하 %.2f V" % (wire_va("L1 · L2"), pb.wire_drop("L1 · L2")), xa + 0.6, top + 3.5, 1.4)
    s.text("L2", xa + 0.6, gnd - 0.6, 1.4)
    s.sym(BUCK, "A2", "벅 15 → 5 V 5 A", pin=("IN+", (xb + 1, mid)), text="xy", tx=((xb + 3, mid - 2.6), (xb + 5.5, mid - 2.6)))
    s.text("입력 %g~%g V · 출력 5 V %g A까지\n(판매 표기) 효율 %d~%d %% 가정\n단자 번호: 받은 뒤 확인"
           % (pb.BUCK_IN_MIN, pb.BUCK_IN_MAX, pb.BUCK_A, 100 * pb.EFF_WORST, 100 * pb.EFF_TYPICAL), xb + 3, mid + 8.7, 1.4)
    load(xb)
    s.junction(xb, top)
    s.junction(xb, gnd)
    s.power(V15, xb, top)
    s.power(GND, xb, gnd)
    s.text("P5 벅 입력선 (벅에 달린 선)\n%s\n굵기 미확인" % wire_va("P5"), xb + 0.6, top + 3.5, 1.4)
    s.text("P5 (−)", xb + 0.6, gnd - 0.6, 1.4)
    # ---- 5 V: buck output, Wago C (top) and D (bottom), SP16T, CM4 board
    s.wire((xb + 13, mid), (xc, mid), (xc, top))
    s.wire((xb + 13, mid + 4), (xc, mid + 4), (xc, gnd))
    rail(top, xc, *holes(xd), xe, xf)
    rail(gnd, xc, *holes(xd), xe, xf)
    s.junction(xc, top)
    s.junction(xc, gnd)
    s.power(V5, xc, top, name_at=(-1.9, -1.2))
    s.power(GND, xc, gnd)
    s.text("P6 벅 출력선\n%s\n굵기 미확인 · 벅 5 A" % wire_va("P6"), xc + 0.9, top - 0.5, 1.4)
    s.text("P6 (−)", xc + 0.9, gnd - 0.5, 1.4)
    s.sym(WAGO5, "TB4", "와고 C (+5 V)", pin=("1", (xd, top)), text="xy", tx=((xd - 1.5, top + 7.3), (xd + 1.4, top + 7.3)))
    plugged(xd, top + 5.4, ("P6", "U2", "X1", "빈", "빈"))
    s.text("221-415", xd - 1.5, top + 8.5, 1.4)
    s.sym(WAGO5T, "TB5", "와고 D (GND)", pin=("1", (xd, gnd)), text="xy", tx=((xd - 1.5, gnd - 5.9), (xd + 1.4, gnd - 5.9)))
    plugged(xd, gnd - 4.45, ("P6", "U2", "X1", "빈", "빈"))
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("XH+", (xe + 1, mid)), unit=1, text="xy", tx=((xe + 3, mid - 3.8), (xe + 3, mid - 2.4)),
          fs=1.5)
    s.text("XH 전원 단자 +5 V\n전류 미확인\n(0.1 / 0.3 A 가정)", xe + 3, mid + 8.7, 1.4)
    load(xe)
    s.text("X1 XH 2핀 하네스 20 cm\n%s (가정)\n굵기 미확인 · XH 커넥터 3 A" % wire_va("X1"), xe + 0.6, top + 3.5, 1.4)
    s.text("X1 검정", xe + 0.6, gnd - 0.6, 1.4)
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("C_VBUS", (xf + 1, mid)), unit=1, text="xy", tx=((xf + 3, mid - 3.8), (xf + 3, mid - 2.4)),
          fs=1.5)
    s.text("USB-C 전원 단자\n%g~%g V (데이터시트)\n5 V 2.5 A (보드 위키)" % (pb.CM4_MIN_V, pb.CM4_MAX_V), xf + 3, mid + 8.5, 1.3)
    load(xf)
    s.text("U2 ㄱ자 USB-C → 2핀 전원선 20 cm\n%s\n판매 표기 2 A · 굵기 미확인" % wire_va("U2"), xf + 0.6, top + 3.5, 1.4)
    s.text("U2 검정", xf + 0.6, gnd - 0.6, 1.4)
    # ---- left column: power budget, how to read, ratings
    xl, xr, y0 = 8, 85, gnd + 11
    s.text("전력 예산 (계산값. 보조배터리 한도 15 V × 3 A = 45 W는 판매 표기)", xl, y0, 1.8, True)
    rows = [["경우", "5 V 쪽 합계", "벅 입력 (효율 가정)", "드라이버 VM", "15 V 합계", "45 W 대비", "여유"]]
    for k, case in enumerate(pb.CASES):
        b = pb.budget(k)
        rows.append([case + ("", " (보통)", " (최대)")[k], "%.2f A · %.1f W" % (b["i5"], b["p5"]),
                     "%.1f W · %.2f A (%d %%)" % (b["p_buck_in"], b["i_buck_in"], round(100 * b["eff"])), "%.2f A" % b["i_vm"],
                     "%.2f A · %.1f W" % (b["i15"], b["p15"]), "%d %%" % round(100 * b["used"]),
                     "%.1f W · %.2f A" % (b["margin_w"], b["margin_a"])])
    bottom = s.table(xl, y0 + 0.8, [15, 10, 14, 8, 10, 7, 10], rows)
    s.text("5 V 쪽 = CM4 보드(U2) + SP16T(X1). CM4 보통 0.4 · 1.4 A는 데이터시트 보통값, 최대 2.5 A는 보드 전원 규격(Waveshare 위키).\n"
           "SP16T 전류는 미확인이라 0.1 · 0.3 A로 가정. 벅 효율은 판매 글에 없어 90 %% · 85 %%로 가정.\n"
           "VM 최대 %.2f A = Vref %.2f V일 때 두 코일 전류의 합(이보다 클 수 없다). 와고 A–B가 %.1f V로 내려가면 15 V 합계는 %.2f A."
           % (pb.I_VM_MAX, pb.VREF_START, pb.V_AB_MIN, pb.budget(2, pb.V_AB_MIN)["i15"]), xl, bottom + 3.4, 1.4)
    s.text("읽는 법 · 주의", xl, bottom + 7.5, 1.8, True)
    s.text("· 와고 221은 구멍이 모두 한 도체다 (기호 안의 굵은 선). 구멍 번호는 이 그림에서 붙였고 어느 구멍이든 전기는 같다\n"
           "· 와고 기호 옆에 작게 적은 선 이름(P2 · P5 · L1 …)은 그 구멍에 꽂는 선이다\n"
           "· 와고 A · B · C · D의 오른쪽 가로선은 그 와고의 도체를 길게 그린 것이고, 거기서 갈라진 세로선이 구멍에 꽂는 선이다\n"
           "· C1 다리만 자리가 정해져 있다: 피복 관을 씌워 와고 A · B가 마주 보는 끝 구멍(5번)에 꽂는다 (띠 무늬 = −)\n"
           "· 빈 구멍: 와고 A · B의 4번, 와고 C · D의 4 · 5번\n"
           "· 전원 스위치 S1은 15 V(+)만 끊는다. 꺼도 A1과 SW2에는 15 V가 남는다\n"
           "· 와고 B와 D는 선으로 잇지 않는다. 벅(입력− = 출력−, 추정) · TMC2209 판 · USB로 같은 GND가 된다\n"
           "· P1은 USB-C 케이블의 VBUS · CC · GND만 그렸다 (PD 협상은 CC 선)\n"
           "· 켤 때 C1과 벅 · 드라이버의 입력 콘덴서(합 150~570 µF, 가정)가 한꺼번에 충전된다. 보조배터리 보호가 걸리는지,\n"
           "  드라이버 전원이 권고(1 V/µs)보다 빨리 오르는지(계산 1.3~4.3 V/µs)는 벤치에서 잰다 (회로_설계.md 3.5절)\n"
           "· Pico의 5 V는 CM4 보드 USB-A에서(제어 장), AX210의 3.3 V는 CM4 보드가 M.2 자리에 만든다(무선 장)", xl, bottom + 19.8, 1.6)
    s.text("정격 확인 (정격 대 실제 값. 근거를 찾지 못한 정격은 미확인으로 두었다. 자세한 표와 출처: 회로_설계.md 3.3절)", xl, bottom + 23.9, 1.8, True)
    s.table(xl, bottom + 24.7, [14, 25, 16.5, 18.5], [
        ["부품", "정격 (근거)", "실제 값 (최대, 계산값)", "여유 · 판정"],
        ["보조배터리 BT1", "15 V × 3 A = 45 W (판매 표기)", "%.2f A · %.1f W" % (worst["i15"], worst["p15"]),
         "%.2f A · %.1f W 남음" % (worst["margin_a"], worst["margin_w"])],
        ["P1 케이블 · PD 트리거 A1", "전류 정격 미확인", "15 V · %.2f A" % worst["i15"], "판정 못 함 → 받은 뒤 확인"],
        ["전원 스위치 S1 · 달린 선", "미확인 (같은 꼴 KCD1 일반 자료: AC 250 V 6 A, DC 정격 없음)", "DC 15 V · %.2f A" % worst["i15"],
         "판정 못 함 → 받은 뒤 확인"],
        ["와고 221-415 · 221-412", "IEC 450 V · 32 A, UL 600 V · 20 A (데이터시트)", "%.2f A (A · B · E) · %.2f A (C · D)" % (worst["i15"], worst["i5"]),
         "IEC의 %d %% 아래 · UL 20 A의 %d %%" % (100 * worst["i5"] / 32 + 1, round(100 * worst["i5"] / 20))],
        ["22 AWG 실리콘선 P2 · P3", "7 A (어림표, 공기 중 한 가닥. 산 선의 정격은 미확인)", "%.2f A" % worst["i15"],
         "어림표의 %d %%" % round(100 * worst["i15"] / 7)],
        ["콘덴서 C1 100 µF 35 V", "35 V (판매 표기). 리플 전류 · ESR 미확인", "15 V (맞는 범위의 위 끝 %.1f V)" % pb.V_AB_MAX,
         "전압 %d %% 아래 · 리플은 판정 못 함" % (100 * pb.V_AB_MAX / 35 + 1)],
        ["TMC2209 A4", "VM %g~%g V · 코일 2 A RMS (데이터시트)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX), "15 V · 코일 %.2f A RMS" % pb.I_MOTOR_RMS,
         "전압 %d %% · 전류 %d %%" % (round(100 * 15 / pb.TMC_VM_MAX), round(100 * pb.I_MOTOR_RMS / 2))],
        ["벅 A2", "입력 %g~%g V · 출력 %g A (판매 표기)" % (pb.BUCK_IN_MIN, pb.BUCK_IN_MAX, pb.BUCK_A), "15 V · 출력 %.2f A" % worst["i5"],
         "출력의 %d %%" % round(100 * worst["i5"] / pb.BUCK_A)],
        ["U2 전원선 → CM4 보드 A6", "선 5 V 2 A (판매 표기) · 보드 5 V 2.5 A (위키)", "보통 %.2f A · 최대 %.2f A" % (typ["i_board"], worst["i_board"]),
         "최대 칸은 선 표기를 %.1f A 넘음" % (worst["i_board"] - 2)],
        ["XH 하네스 X1 · Pico 3V3(OUT)", "XH 3 A · 3V3 권장 300 mA 아래 (JST · Pico 데이터시트)", "%.2f A (가정) · 약 5 mA (추정)" % worst["i_sp16t"],
         "%d %% · 2 %%" % round(100 * worst["i_sp16t"] / 3)]])
    # ---- right column: wires, voltage drop, reference designators
    s.text("선마다 (보통 = 캡처만, 최대 = 모터가 돌며 캡처. 강하 = 최대 전류에서 선 저항만, 왕복)", xr, y0, 1.8, True)
    rows = [["선", "무엇", "전압", "보통", "최대", "굵기", "허용 전류", "강하"]]
    for name, what, volts, t, mx, awg, length, loop, limit, source in pb.WIRES:
        drop = pb.wire_drop(name)
        rows.append([name, what, "GND" if volts == 0 else "%g V" % volts, amps(t), amps(mx), "%d AWG" % awg if awg else "미확인",
                     limit, "미확인" if drop is None else "%.2f V" % drop])
    bottom = s.table(xr, y0 + 0.8, [7, 25, 5, 6, 6, 7, 12, 6], rows)
    s.text("허용 전류의 7 A · 1.4 A는 구리선 어림표(공기 중 한 가닥)이고 산 선의 정격이 아니다. P3 · P6 · U2 · X1의 GND 가닥에도 거의 같은 전류가 돌아온다.",
           xr, bottom + 1.3, 1.4)
    v24, v28 = pb.cm4_input_voltage(5.0, 24, 2.5), pb.cm4_input_voltage(5.0, 28, 2.5)
    s.text("전압 강하와 여유 (계산값, 접점 저항은 뺌)", xr, bottom + 5.4, 1.8, True)
    s.text("· P2 + P3: 최대 %.2f A에서 %.2f V → 와고 A–B 약 %.1f V (맞는 범위 %.1f~%.1f V, 배선표 4절)\n"
           "· L1 + L2: %.2f A에서 %.2f V. TMC2209 VM은 %g V까지 내려가도 된다 (데이터시트)\n"
           "· U2 (굵기 미확인): 2.5 A에서 24 AWG면 %.2f V, 28 AWG면 %.2f V가 떨어진다\n"
           "  CM4는 %.2f V 아래로 내려가면 안 된다 (데이터시트) → 벅 출력이 5.0 V면 여유 %.2f~%.2f V\n"
           "· U2는 5 V 2 A로 팔린다. 최대 칸의 2.5 A(보드 전원 규격)는 이보다 0.5 A 크다\n"
           "· 그래서 처음 켤 때 CM4가 바쁜 동안 와고 C–D 전압 · CM4 보드의 5 V · U2 전류를 잰다 (회로_설계.md 3.3절)"
           % (worst["i15"], pb.wire_drop("P2") + pb.wire_drop("P3"), pb.V_PD - pb.wire_drop("P2") - pb.wire_drop("P3"),
              pb.V_AB_MIN, pb.V_AB_MAX, pb.I_VM_MAX, pb.wire_drop("L1 · L2"), pb.TMC_VM_MIN, 5.0 - v24, 5.0 - v28,
              pb.CM4_MIN_V, v28 - pb.CM4_MIN_V, v24 - pb.CM4_MIN_V), xr, bottom + 12.3, 1.6)
    s.text("참조 번호: BT 배터리 · A 모듈 · S 스위치 · TB 와고 · C 콘덴서.\n"
           "선 이름(P1 · SW1 · L1 · U2 · X1 …)은 배선표 3절의 이름이다.\n"
           "A1 · A2 · A4의 단자는 판에 인쇄된 이름만 적었다 (핀 번호: 받은 뒤 확인).", xr, bottom + 18.3, 1.6)
    return s


# ------------------------------------------------------------------ sheet 2: control
def build_control():
    s = Sheet("control", "제어", "3/4 제어: CM4 보드 USB → Pico H → SP16T 제어선 · TMC2209 · ADXL345 · 모터", 3)
    s.text("제어  ·  CM4가 순서를 정하고 Pico H가 스위치 · 모터 · 기울기 센서를 다룬다 (신호는 모두 3.3 V)", 8, 9, 3, True)
    row = lambda i: 18 + 2 * i
    # Pico H in the middle: USB from the host comes in on the left, the pins in use go out on the right
    s.sym(PICO, "A3", "Raspberry Pi Pico H", pin=("4", (72, row(0))), note="거꾸로 놓음 · 핀 번호는 기판의 1~40")
    s.text("마이크로 USB 단자", 57, row(1.5) + 0.45, 1.3)
    for p in PICO_LEFT:
        s.nc(s.tip("A3", p[0]))
    # USB from the host
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("A_VBUS", (22, row(0))), unit=2, note="USB-A (아래 단자)")
    for i, name in enumerate(("U1_VBUS", "U1_D-", "U1_D+")):
        s.wire((22, row(i)), (50, row(i)))
        s.label(name, 24, row(i))
    s.wire((22, row(3)), (36, row(3)), (50, row(3)))
    s.junction(36, row(3))
    s.power(GND, 36, row(3))
    s.text("U1 ㄱ자 USB-A ↔ 마이크로 USB 25 cm (전원 + 명령)\n"
           "VBUS %s (Pico 데이터시트 보통값) · 굵기 미확인" % wire_va("U1"), 8, row(3) + 6.6, 1.5)
    # SP16T control header, TMC2209 and ADXL345: signal wires carry a net label
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("2L", (98, row(0))), unit=2, note="제어 헤더 2 × 8 · 핀 번호 = 줄, 왼쪽 L / 오른쪽 R")
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VIO", (98, row(12))), unit=2, note="1/8 스텝 · Vref 0.73 V (상한 0.78 V) · 모터 출력")
    s.sym(ADXL, "A5", "ADXL345 GY-291", pin=("SDA", (98, row(22))), unit=1, text="xy",
          tx=((120, row(22) + 0.6), (122.64, row(22) + 0.6)))
    s.text("기울기 센서 · I2C 주소 0x53", 120, row(22) + 1.85, 1.5)
    for i, name in [(k, "D%d" % (k + 1)) for k in range(9)] + [(13, "D11"), (14, "D12"), (15, "D13"), (22, "D16"), (23, "D17")]:
        s.wire((72, row(i)), (98, row(i)))
        s.label(name, 78, row(i))
    # 3.3 V and ground wires: the power symbol names the net, so the wire name is plain text
    for i, name, rail in ((9, "D10", GND), (12, "D14", V33), (16, "D15", GND), (24, "D18", GND)):
        s.wire((72, row(i)), (90, row(i)), (98, row(i)))
        s.junction(90, row(i))
        s.power(rail, 90, row(i))
        s.text(name, 78, row(i) - 0.3, 1.6)
    s.wire((90, row(21)), (98, row(21)))
    s.power(V33, 90, row(21))
    s.text("D14", 95, row(21) - 0.3, 1.6)
    s.nc(*[s.tip("A7", p[0]) for p in SP_HDR_R])
    s.nc(*[s.tip("A4", p) for p in ("MS1", "MS2", "PDN", "CLK")])
    s.nc(*[s.tip("A5", p) for p in ("CS", "SDO", "INT1", "INT2")])
    s.text("D1~D10: 듀폰 암–암 20 cm\nD11~D18: 10 cm", 122, row(5.5), 1.5)
    # motor
    s.sym(MOTOR, "M1", "NEMA17 웜기어 스텝 모터 (감속비 51)", at=(142, row(14) + 1), text="xy",
          tx=((133, row(17) + 0.6), (135.64, row(17) + 0.6)))
    t = {k: s.tip("A4", k) for k in ("2B", "2A", "1A", "1B")}
    p = {k: s.tip("M1", k) for k in "1234"}
    s.wire(t["1A"], p["3"])
    s.wire(t["1B"], p["4"])
    s.wire(t["2A"], p["1"])
    s.wire(t["2B"], (p["2"][0], t["2B"][1]), p["2"])
    for k in ("2B", "2A", "1A", "1B"):
        s.label("P4_" + k, 120, t[k][1])
    s.dash((131, row(9.5)), (131, row(16)))
    s.text("속 빈 축", 128.6, row(9.5) - 0.6, 1.5)
    s.text("P4 모터 선 4가닥 (판매 케이블). 드라이버 쪽 맨 끝은 머리 상자 안에서\n와고 221-412 4개로 듀폰 점퍼 D19~D22와 이어 드라이버에 꽂는다\nM1은 받침의 구동 탑 밑에 있다", 133, row(19) + 0.5, 1.5)
    s.text("D14는 Y 갈래 점퍼(암 1 → 암 2, 주황)다: Pico 핀 36 → A4 VDD(VIO)와 A5 VCC. 그림에서는 +3V3 기호 둘로 나타냈다.\n"
           "D14: %s (추정. ADXL345 0.14 mA는 데이터시트) · Pico 3V3(OUT)에서 꺼내는 전류는 300 mA 아래를 권장 (Pico 데이터시트)"
           % wire_va("D14"), 100, row(24) + 6.5, 1.5)
    # notes and the signal level table under the circuit
    y = 88.4
    s.text("전압 · 주의\n"
           "· Pico GP 핀 · SP16T CTRL · TMC2209 EN · STEP · DIR · ADXL345 SDA · SCL에는 3.3 V 신호만 간다\n"
           "· GP2~GP10 → CTRL1~9는 9선을 한 번에 바꾼다 (gpio_put_masked, 마스크 0x7FC)\n"
           "· SP16T 헤더의 +5V · +3.3V 핀은 비우고 테이프로 막는다 (전원은 XH 단자로만, 전원 장)\n"
           "· EN: 낮음 = 모터 켜짐. 판에 EN–VIO 20 kΩ 풀업이 있어 펌웨어 전 약 2.4~2.6 V (계산값. 칩 안 풀다운이 있으면 약 2.1 V까지)\n"
           "· MS1 · MS2 · PDN(UART) · CLK는 비워 둔다 → 1/8 마이크로스텝, 칩 안 시계\n"
           "· ADXL345의 CS · SDO · INT1 · INT2는 비워 둔다 (0x1D가 보이면 그 주소. 둘 다 안 보이면 CS를 3.3 V, SDO를 GND에)\n"
           "· 모터 선은 드라이버에 전원이 있을 때 빼거나 꽂지 않는다. 한 코일이 1A · 1B, 다른 코일이 2A · 2B\n"
           "· CM4 보드 40핀 헤더는 쓰지 않는다 (위 선반까지 14.0 mm라 듀폰 커넥터가 들어가지 않음)\n"
           "· A4(TMC2209 판) · A5(GY-291)의 단자는 판에 인쇄된 이름만 적었다. 핀 번호는 받은 뒤 확인한다\n"
           "· Pico H의 핀은 실물 순서가 아니라 쓰는 곳끼리 모아 그렸다. 실물 순서는 전체 회로도(회로도.pdf 1쪽)에 있다", 8, y, 1.6)
    s.text("신호 전압 (보내는 쪽과 받는 쪽이 맞는가. 데이터시트 값과 미확인을 나누어 적음)", 8, y + 2.9, 1.8, True)
    bottom = s.table(8, y + 3.5, [16, 19, 32, 23], [
        ["신호 (선)", "보내는 쪽", "받는 쪽: 문턱 · 견디는 전압", "풀업 · 풀다운 → 판정"],
        ["CTRL1~9 (D1~D9)", "Pico GP2~GP10 · 3.3 V 출력", "SP16T: 문턱 · 견디는 전압 미확인 (3.3 V 제어로 씀)", "미확인 → 3.3 V로만, 5 V 금지"],
        ["EN · STEP · DIR (D11~D13)", "Pico GP11~GP13 · 3.3 V 출력", "TMC2209: 문턱 약 0.44 · 0.56 × VIO = 1.5 · 1.8 V (VIO 3.3 V)",
         "EN 판 풀업 20 kΩ · DIR 칩 풀다운 → 충분"],
        ["SDA · SCL (D16 · D17)", "Pico GP14 · GP15 (I2C1)", "ADXL345: 높음 ≥ 2.31 V · 낮음 ≤ 0.99 V, 견디는 전압 3.9 V",
         "풀업 필요 (판의 풀업 미확인) → 5 V 금지"],
        ["VDD(VIO) · VCC (D14)", "Pico 3V3(OUT) · 권장 300 mA 아래", "TMC2209 VIO 3.3~5 V · ADXL345 VS 2.0~3.6 V", "3.3 V 전원 → 맞다"],
        ["U1 VBUS", "CM4 보드 USB-A 5 V", "Pico VBUS 5 V ± 10 %", "5 V 전원 → 맞다"]])
    s.text("5 V를 넣으면 안 되는 핀: Pico의 GP 핀 전부 · SP16T CTRL1~9 · ADXL345의 모든 핀 · TMC2209 EN · STEP · DIR (VIO가 3.3 V이므로).",
           8, bottom + 2.1, 1.6, True)
    s.text("참조 번호: A3 Pico H · A4 TMC2209 · A5 ADXL345 · A6 CM4 보드 · A7 SP16T · M1 모터.  "
           "A4B · A6B · A7B의 B는 한 모듈을 여러 장에 나누어 그린 조각 가운데 둘째라는 표시다 (A는 전원 장, C는 무선 장에 있다).\n"
           "선 옆 이름 D1~D18 · P4 · U1은 배선표 3절의 선 이름이다 (D10 · D15 · D18은 GND 넷, D14는 +3V3 넷의 선).  "
           "× 표는 비워 두는 핀, 점은 선이 이어진 곳이다.", 8, 110.5, 1.6)
    return s


# ------------------------------------------------------------------ sheet 3: radio
PORT_OF_ELEMENT = {0: "B3", 2: "B4", 14: "B2", 4: "B5", 12: "B1", 6: "B6", 1: "B7", 10: "B8", 15: "R1", 8: "R2", 3: "R3", 13: "R4",
                   5: "L1", 11: "L2", 7: "L3", 9: "L4"}


def build_radio():
    s = Sheet("radio", "무선", "4/4 무선: 고리 소자 16개 → SP16T → 체인 B, 기준 안테나 → 체인 A", 4)
    s.text("무선  ·  고리 소자 16개를 하나씩 골라, 같은 패킷에서 기준 안테나와 견준다 (50 Ω 동축 · SMA)", 8, 9, 3, True)
    element_of = {v: k for k, v in PORT_OF_ELEMENT.items()}
    # ---- ring elements -> adapters -> switch ports: one row per port down the left side, the signal runs left to right
    row = lambda j: 23.5 + 5 * j
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("B1", (23, row(0))), unit=3, text="xy", tx=((26, 26.6), (26, 28.4)))
    s.text("포트 이름 = 기판 위 자리", 26, 30, 1.4)
    for j, port in enumerate(SP_PORTS):
        y, e = row(j), element_of[port]
        s.sym(ANT, "AE%d" % (e + 1), "소자 %d (%s 단)" % (e, "위" if e % 2 == 0 else "아래"), at=(8, y), rot=90, text="xy",
              tx=((9.5, y - 2.05), (16.5, y - 2.05)), fs=1.5)     # a turned symbol right-justifies its fields
        s.sym(ADAPTER, "CP%d" % (e + 1), "", pin=("1", (12, y)), text="xy", tx=((14.5, y + 0.4), (14.5, y + 0.4)), fs=1.3)
        s.wire((10, y), (12, y))
        s.wire((21, y), (23, y))
    s.text("필름 안테나 Molex 146153-9300 (케이블 300 mm, U.FL)", 7, 18.2, 1.5)
    s.text("CP: U.FL–SMA 어댑터", 14, 19.9, 1.5)
    # ---- ring path (chain B): common port -> attenuator 1 -> J3 -> Wilkinson 2 -> J4 -> attenuator 2 -> pigtail -> AX210
    com, xp, xw = s.tip("A7", "COM"), 68, 97
    s.sym(ATT, "AT1", "6 dB", pin=("1", (com[0] + 2, com[1])), note="감쇠기 1")
    s.wire(com, (com[0] + 2, com[1]))
    s.sym(WILK_C, "PS2", "윌킨슨 2", pin=("1", (xp, com[1])), note="합치기")
    s.wire((com[0] + 12, com[1]), (xp, com[1]))
    s.label("J3", xp - 10, com[1])
    y2 = com[1] - 2
    s.sym(ATT, "AT2", "6 dB", pin=("1", (xw - 12, y2)), note="감쇠기 2")
    s.wire((xp + 12, y2), (xw - 12, y2))
    s.label("J4", xp + 14, y2)
    s.sym(PIGTAIL, "W2", "피그테일 10 cm", pin=("SMA", (xw, y2)), text="above1")
    s.wire((xw - 2, y2), (xw, y2))
    s.sym(AX210, "A8", "Intel AX210NGW", pin=("ANT_B", (xw + 12, y2)), note="M.2 2230")
    s.wire((xw + 10, y2), (xw + 12, y2))
    # ---- reference path (chain A): Wilkinson 1 sits above and to the left of Wilkinson 2, so J2 is a short step down
    ya, yr = y2 - 10, y2 - 8
    s.sym(WILK, "PS1", "윌킨슨 1", pin=("2", (xp - 5, yr + 2)), note="나누기")
    s.sym(ADAPTER, "CP17", "", pin=("2", (xp - 19, yr)), text="xy", tx=((xp - 25.5, yr + 0.4), (xp - 25.5, yr + 0.4)), fs=1.3)
    s.wire((xp - 19, yr), (xp - 17, yr))
    s.sym(ANT, "AE17", "기준 안테나 (고리 가운데, 세움)", at=(xp - 30, yr - 5), text="xy",
          tx=((xp - 28.8, yr - 5.2), (xp - 28.8, yr - 3.6)), fs=1.5)
    s.wire((xp - 30, yr - 3), (xp - 30, yr), (xp - 28, yr))
    s.sym(PIGTAIL, "W1", "피그테일 10 cm", pin=("SMA", (xw, ya)), text="above1")
    s.wire((xp - 5, ya), (xw, ya))
    s.label("J1", xp + 12, ya)
    s.wire((xw + 10, ya), (xw + 12, ya))
    s.wire((xp - 5, yr + 2), (xp - 2, yr + 2), (xp - 2, y2 - 2), (xp, y2 - 2))
    s.label("J2", xp - 4.5, yr + 2)
    # ---- host: AX210 -> M.2 adapter -> CM4 board, the end of the signal path at the right edge
    m2 = s.tip("A8", "M2")
    s.sym(M2ADP, "A9", "M.2 어댑터", pin=("AE", (m2[0] + 6, m2[1])), note="M키 자리에 꽂는 A키 소켓 어댑터 (51 mm로 끊어 씀)")
    s.wire(m2, (m2[0] + 6, m2[1]))
    s.label("M2_AE", m2[0] + 0.5, m2[1])
    am = s.tip("A9", "M")
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("M2", (am[0] + 5, am[1])), unit=3, text="xy",
          tx=((am[0] + 7, am[1] - 4.9), (am[0] + 7, am[1] - 3.3)))
    s.text("뒷면 M.2 자리", am[0] + 7, am[1] - 1.7, 1.5)
    s.wire(am, (am[0] + 5, am[1]))
    s.label("M2_M", am[0] + 0.5, am[1])
    s.text("M.2 자리는 접점이 여러 개지만 한 줄로 줄여 그렸다 (PCIe 1레인 + 3.3 V, AX210의 3.3 V는 CM4 보드가 만든다).", am[0] + 17, com[1] + 3.5, 1.5,
           just="right")
    s.text("경로 손실 (계산값 · 추정, 안테나_부착과_배선.md 6절)\n"
           "· 고리 소자 → 체인 B: 21.5 dB (2.4 GHz) · 26.2 dB (5 GHz)\n"
           "· 기준 안테나 → 체인 A: 5.8 dB (2.4 GHz) · 8.5 dB (5 GHz)\n"
           "· 앵커 (기준 안테나 → PS1 → J2 → PS2 → J4 → AT2 → 체인 B): 15.8 dB (2.4 GHz) · 20.1 dB (5 GHz)\n"
           "· A8의 ANT A = 체인 A (기준), ANT B = 체인 B (고리 소자 하나 + 앵커)", 41, 70, 1.8)
    s.text("읽는 법 · 주의\n"
           "· AT1은 SP16T 공통 포트에, AT2는 피그테일 W2의 끝(체인 B 바로 앞)에 끼운다. 수신 쪽 증폭기는 없다\n"
           "· J1 · J2는 RG316 ㄱ자–ㄱ자 15 cm, J3 · J4는 20 cm (반지름 15 mm보다 급하게 굽히지 않는다. 자리가 좁은 J1 · J2는 12~14 mm)\n"
           "· 체인 A · B를 AX210의 어느 MHF4 단자에 달지는 벤치에서 두 단자를 견준 뒤 정한다\n"
           "· 소자와 포트의 짝은 조립_순서.md 4절의 표다. 포트 이름 B1~B8 · R1~R4 · L1~L4는 기판 위 자리이고,\n"
           "  기판에 인쇄된 채널 번호(CH1~16)와의 짝은 받은 뒤에 확인한다 (미확인)", 99, 71.2, 1.8)
    s.text("참조 번호: AE 안테나 · CP 어댑터 · AT 감쇠기 · PS 분배기 · W 피그테일 · A7 SP16T · A8 AX210 · A9 M.2 어댑터 · A6 CM4 보드.  넷 이름 J1~J4는 점퍼 이름이다.",
           8, 110.5, 1.8)
    return s


# ------------------------------------------------------------------ the one-sheet schematic: every module and every wire
def build_full():
    """Power along the top (left to right), the radio path in the middle (antennas to the host), control below it
    (host to Pico H, then back to the switch, the motor driver and the tilt sensor)."""
    s = Sheet("full", "전체", "1/4 전체 회로도: 모든 모듈과 선 (위 전원 · 가운데 무선 · 아래 제어)", 1, project=ONE_SHEET, root=True)
    s.text("DeteCam 수신기 전체 회로도  ·  모든 모듈과 선 (모듈 수준: 납땜 · PCB 없이 기성 모듈을 선으로 꽂아 잇는다)", 6, 9.2, 3, True)
    typ, worst = pb.TYPICAL, pb.WORST
    small = 1.3

    # ---- power: power bank, PD trigger, switch, Wago E | hollow shaft | Wago A-B, capacitor, buck, Wago C-D
    top, gnd = 17, 29
    s.text("전원", 6, 12.4, 2, True)
    s.text("보조배터리 하나로 모터(15 V)와 컴퓨터(5 V)를 함께 돌린다", 10.5, 12.4, 1.5, True)
    s.sym(BANK, "BT1", "보조배터리", pin=("VBUS", (19, top)), note="USB-C PD 15 V · 3 A", fs=1.6)
    s.sym(TRIG, "A1", "USB PD 트리거", pin=("VBUS", (27, top)), note="딥 스위치 15 V", fs=1.6)
    for y in (top, top + 2, top + 4):
        s.wire((19, y), (27, y))
    s.text("P1 · " + wire_va("P1"), 19.2, top - 0.4, small)
    s.wire((39, top), (43, top))
    s.sym(SWITCH, "S1", "KCD-101A", at=(45, top), text="xy", tx=((42.8, top - 2.6), (44.8, top - 2.6)), fs=1.6)
    s.text("SW2", 39.6, top - 0.4, small)
    s.text("SW1", 47.6, top - 0.4, small)
    s.sym(WAGO2, "TB1", "와고 E", pin=("2", (51, top)), text="xy", tx=((49.5, top + 5.6), (52.2, top + 5.6)), fs=1.6)
    s.wire((47, top), (51, top), (53, top), (65, top), (68, top))
    for x in (51, 53, 65):
        s.junction(x, top)
    s.power(FLAG, 65, top)
    s.text("P2 · " + wire_va("P2"), 53.6, top - 0.4, small)
    s.wire((39, top + 4), (41, top + 4), (41, gnd), (65, gnd), (68, gnd))
    s.junction(65, gnd)
    s.power(FLAG, 65, gnd)
    s.text("P3 · " + wire_va("P3"), 42, gnd + 1.4, small)
    s.dash((63, 12.6), (63, gnd + 3))
    s.text("속 빈 축", 63.4, 13.4, small)
    s.text("받침 (끄덕이지 않음)", 62.5, gnd + 3, 1.5, True, just="right")
    s.text("머리 상자 (±40° 끄덕임)", 63.6, gnd + 3, 1.5, True)
    holes = lambda x0: [x0 + 2 * k for k in range(5)]
    s.sym(WAGO5, "TB2", "와고 A (+15 V)", pin=("1", (68, top)), text="xy", tx=((66.5, top + 5.6), (69.2, top + 5.6)), fs=1.6)
    s.sym(WAGO5T, "TB3", "와고 B (GND)", pin=("1", (68, gnd)), text="xy", tx=((66.5, gnd - 4.5), (69.2, gnd - 4.5)), fs=1.6)
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(68)])
        for x in holes(68):
            s.junction(x, y)
    s.sym(CAP, "C1", "100 µF 35 V", at=(80, 23), text="xy", tx=((81.2, 22.5), (81.2, 24.1)), fs=1.4)
    s.wire((76, top), (80, top), (84, top), (88, top))
    s.wire((80, top), (80, 21.5))
    s.wire((80, 24.5), (80, gnd))
    s.wire((76, gnd), (80, gnd), (84, gnd), (86, gnd))
    for x in (80, 84):
        s.junction(x, top)
        s.junction(x, gnd)
    s.power(V15, 84, top)
    s.power(GND, 84, gnd)
    s.sym(BUCK, "A2", "벅 15 → 5 V", pin=("IN+", (88, top)), note="출력 5 V · %g A까지" % pb.BUCK_A, fs=1.6)
    s.wire((88, top + 4), (86, top + 4), (86, gnd))
    s.text("P5 입력 %s\nP6 출력 %s" % (wire_va("P5"), wire_va("P6")), 88.3, top + 9, small)
    s.sym(WAGO5, "TB4", "와고 C (+5 V)", pin=("1", (106, top)), text="xy", tx=((104.5, top + 5.6), (107.2, top + 5.6)), fs=1.6)
    s.sym(WAGO5T, "TB5", "와고 D (GND)", pin=("1", (106, gnd)), text="xy", tx=((104.5, gnd - 4.5), (107.2, gnd - 4.5)), fs=1.6)
    s.wire((100, top), (106, top))
    s.wire((100, top + 4), (102, top + 4), (102, gnd), (106, gnd))
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(106)])
        s.wire((114, y), (118, y))
        for x in holes(106):
            s.junction(x, y)
    s.power(V5, 118, top)
    s.power(GND, 118, gnd)
    s.text("전원 요약 (계산값 · 판매 표기 · 데이터시트 값이고 실물로 잰 값이 아니다. 표와 근거는 2쪽)", 123, 14.6, 1.5, True)
    s.text("· 보조배터리 15 V: 보통 %.2f A · 최대 %.2f A = %.1f W (한도 %g A · %g W의 %d %%)\n"
           "· 벅 5 V 출력: 최대 %.2f A (한도 %g A) = CM4 보드 %.2f A + SP16T %.2f A (가정)\n"
           "· 모터 드라이버 VM: 최대 %.2f A (Vref %.2f V) · 3.3 V (Pico 3V3 OUT): 약 5 mA (추정)\n"
           "· 선 옆 숫자 = 전압 · 보통 / 최대 전류 (보통 = 캡처만, 최대 = 모터가 돌며 캡처)\n"
           "· 와고에 꽂는 선  A: P2 · P5 · L1 · C1    B: P3 · P5 · L2 · C1    E: SW1 · P2\n"
           "　　　　　　　　C: P6 · U2 · X1    D: P6 · U2 · X1  (빈 구멍은 2쪽)\n"
           "· S1은 15 V(+)만 끊는다. 와고 B와 D는 선으로 잇지 않는다:\n"
           "　벅(입력− = 출력−, 추정) · TMC2209 판 · USB로 같은 GND가 된다"
           % (typ["i15"], worst["i15"], worst["p15"], pb.BANK_A, pb.BANK_W, round(100 * worst["used"]),
              worst["i5"], pb.BUCK_A, worst["i_board"], worst["i_sp16t"], pb.I_VM_MAX, pb.VREF_START), 123, 23.4, 1.4)

    # ---- radio: ring elements, SP16T, attenuator 1, Wilkinson 2, attenuator 2, pigtail, AX210 | reference antenna above
    sx, sy = 44, 41
    s.sym(SP16T_1, "A7", "SP16T Core Board", at=(sx, sy), text="xy", tx=((sx + 8, sy + 4.4), (sx + 8, sy + 6.3)), fs=1.8)
    s.text("무선 포트 16 → 공통 1", sx + 8, sy + 8, 1.3)
    s.text("제어 헤더에서 비우는 핀", sx + 25.5, sy + 10.9, 1.2, just="right")
    s.text("제어 헤더 2 × 8 (핀 번호 = 줄 · 왼쪽 L / 오른쪽 R)", sx + 5, sy + 23.3, 1.2)
    element_of = {v: k for k, v in PORT_OF_ELEMENT.items()}
    for j, port in enumerate(SP_PORTS):
        y, e = sy + 1.5 + 1.5 * j, element_of[port]
        s.sym(ANT_1, "AE%d" % (e + 1), "소자 %d (%s 단)" % (e, "위" if e % 2 == 0 else "아래"), pin=("1", (25, y)), text="xy",
              tx=((11, y + 0.3), (15, y + 0.3)), fs=small)
        s.sym(ADAPTER_1, "CP%d" % (e + 1), "", pin=("1", (27, y)), text="xy", tx=((29.4, y + 0.3), (29.4, y + 0.3)), fs=1.2)
        s.wire((25, y), (27, y))
        s.wire((35, y), (sx - 2, y))
    s.text("무선", 6, sy - 4.4, 2, True)
    s.text("50 Ω 동축 · SMA. 고리 소자 16개를 하나씩 골라 같은 패킷에서 기준 안테나와 견준다", 10.5, sy - 4.4, 1.5, True)
    s.text("고리 소자 16개 · 필름 안테나 Molex 146153-9300", 11, sy - 1.6, small)
    s.text("CP: U.FL–SMA 어댑터", 27, sy - 0.4, 1.2)
    s.wire((sx + 4, sy - 2), (sx + 4, sy - 3))
    s.power(V5, sx + 4, sy - 3)
    s.text("X1 · %s (가정)" % wire_va("X1"), sx + 4.6, sy - 1.9, 1.2)
    xh = s.tip("A7", "XH-")
    s.power(GND, *xh)
    s.text("X1", xh[0] - 1.6, xh[1] - 0.4, 1.2)
    com = s.tip("A7", "COM")
    s.sym(ATT, "AT1", "6 dB", pin=("1", (75, com[1])), text="above1", fs=1.5)
    s.wire(com, (75, com[1]))
    s.sym(WILK_C, "PS2", "윌킨슨 2", pin=("1", (91, com[1])), text="above1", fs=1.5)
    s.wire((85, com[1]), (91, com[1]))
    s.label("J3", 86.6, com[1], 1.4)
    y2, ya = com[1] - 2, com[1] - 6
    s.sym(ATT, "AT2", "6 dB", pin=("1", (109, y2)), text="above1", fs=1.5)
    s.wire((103, y2), (109, y2))
    s.label("J4", 104.6, y2, 1.4)
    s.sym(PIGTAIL, "W2", "피그테일 10 cm", pin=("SMA", (121, y2)), text="above1", fs=1.4)
    s.wire((119, y2), (121, y2))
    s.sym(AX210_1, "A8", "Intel AX210NGW", at=(135, y2 - 6), text="xy", tx=((139, y2 - 2.2), (139, y2 - 0.5)), fs=1.5)
    s.text("M.2 2230", 139, y2 + 1, 1.2)
    s.wire((131, y2), (133, y2))
    s.sym(ANT_1, "AE17", "기준 안테나 (고리 가운데 · 세움)", pin=("1", (62, ya - 5)), text="xy",
          tx=((51.5, ya - 6.2), (54, ya - 6.2)), fs=small)
    s.sym(ADAPTER_1, "CP17", "", pin=("1", (64, ya - 5)), text="xy", tx=((66.2, ya - 4.7), (66.2, ya - 4.7)), fs=1.2)
    s.wire((62, ya - 5), (64, ya - 5))
    s.sym(WILK, "PS1", "윌킨슨 1", pin=("S", (75, ya - 5)), text="above1", fs=1.5)
    s.wire((72, ya - 5), (75, ya - 5))
    s.sym(PIGTAIL, "W1", "피그테일 10 cm", pin=("SMA", (121, ya)), text="above1", fs=1.4)
    s.wire((87, ya - 7), (119, ya - 7), (119, ya), (121, ya))
    s.label("J1", 100, ya - 7, 1.4)
    s.wire((131, ya), (133, ya))
    s.wire((87, ya - 3), (89, ya - 3), (89, y2 - 2), (91, y2 - 2))
    s.label("J2", 89, y2 - 3.2, 1.4)
    s.text("체인 A (ANT A) = 기준 안테나,  체인 B (ANT B) = 고리 소자 하나 + 앵커(기준 → PS1 → J2 → PS2)\n"
           "경로 손실 2.4 GHz (계산값 · 추정): 고리 → 체인 B 21.5 dB · 기준 → 체인 A 5.8 dB · 앵커 15.8 dB\n"
           "J1 · J2는 RG316 15 cm, J3 · J4는 20 cm. 어느 MHF4 단자가 체인 A · B인지는 벤치에서 정한다 (4쪽)", 75, com[1] + 8.2, 1.4)

    # ---- host: AX210 -> M.2 adapter -> CM4 board, USB to Pico H
    m2 = s.tip("A8", "M2")
    s.sym(M2ADP_1, "A9", "M.2 어댑터", at=(m2[0] - 5, m2[1] + 2), text="xy", tx=((m2[0] - 4.4, m2[1] + 3.75), (m2[0] - 2.6, m2[1] + 3.75)),
          fs=small)
    s.wire(m2, (m2[0], m2[1] + 1))
    s.text("A+E키", m2[0] + 0.5, m2[1] + 1.3, 1.2)
    s.text("M키 (51 mm로 끊어 씀)", m2[0] + 0.5, m2[1] + 6.2, 1.2)
    hx, hy = m2[0] - 22, m2[1] + 8.5
    s.sym(CM4_1, "A6", "CM4-IO-BASE-A + CM4", at=(hx, hy), text="xy", tx=((hx + 8, hy + 3.4), (hx + 8, hy + 5.3)), fs=1.6)
    s.wire((m2[0], m2[1] + 5.5), (m2[0], hy - 2))
    s.text("USB-A (아래 단자)", hx + 0.5, hy + 8.5, 1.2)
    s.text("USB-C 전원 단자 · %g~%g V" % (pb.CM4_MIN_V, pb.CM4_MAX_V), hx + 27.5, hy + 8.5, 1.2, just="right")
    cv, cg = s.tip("A6", "C_VBUS"), s.tip("A6", "C_GND")
    s.wire(cv, (cv[0] + 2, cv[1]))
    s.power(V5, cv[0] + 2, cv[1])
    s.wire(cg, (cg[0] + 2, cg[1]))
    s.power(GND, cg[0] + 2, cg[1])
    s.text("U2", cv[0] + 0.2, cv[1] - 0.4, 1.2)
    s.text("U2", cg[0] + 0.2, cg[1] - 0.4, 1.2)
    s.text("U2 · " + wire_va("U2"), cv[0] - 3, hy - 0.6, 1.2)

    # ---- control: Pico H in the middle, wires run left to the switch header, the motor driver and the tilt sensor
    px, py = 82, hy
    s.sym(PICO_1, "A3", "Raspberry Pi Pico H", at=(px, py), text="xy", tx=((px + 1.2, py + 2.8), (px + 1.2, py + 4.6)), fs=1.6)
    s.text("거꾸로 놓음 · 핀 번호는 기판의 1~40", px + 1.2, py + 6, 1.2)
    s.text("마이크로 USB", px + 10.4, py + 7.8, 1.2)
    used = ("3", "4", "5", "6", "7", "9", "10", "11", "12", "14", "15", "16", "17", "18", "19", "20", "36", "38")
    s.nc(*[s.tip("A3", str(k)) for k in range(1, 41) if str(k) not in used])
    for i, name in enumerate(("U1_VBUS", "U1_D-", "U1_D+", None)):
        a, b = s.tip("A3", ("B1", "B2", "B3", "B5")[i]), s.tip("A6", ("A_VBUS", "A_D-", "A_D+", "A_GND")[i])
        if name:
            s.wire(a, b)
            s.label(name, a[0] + 1.5, a[1], small)
        else:
            s.wire(a, (a[0] + 10, a[1]), b)
            s.junction(a[0] + 10, a[1])
            s.power(GND, a[0] + 10, a[1])
    s.text("U1 ㄱ자 USB-A ↔ 마이크로 USB 25 cm · VBUS %s" % wire_va("U1"), px + 21, py - 0.4, 1.2)
    for pin, hdr, name in (("3", "8L", None), ("4", "2L", "D1"), ("5", "4R", "D2"), ("6", "3R", "D3"), ("7", "3L", "D4"),
                           ("9", "2R", "D5"), ("10", "4L", "D6"), ("11", "5R", "D7"), ("12", "5L", "D8"), ("14", "6R", "D9")):
        a, b = s.tip("A3", pin), s.tip("A7", hdr)
        s.wire(a, (b[0], a[1]), b)
        if name:
            s.label(name, px - 6.5, a[1], small)
        else:                                   # D10 joins the Pico ground to the header ground
            s.text("D10", px - 6.5, a[1] - 0.3, small)
            s.wire(b, (b[0] + 3, b[1]))
            s.junction(*b)
            s.power(GND, b[0] + 3, b[1])
    s.nc(*[s.tip("A7", p) for p in ("1L", "1R", "6L", "7L", "7R", "8R")])
    for pin, k in (("36", V33), ("38", GND)):
        a = s.tip("A3", pin)
        x = a[0] + (7 if k == V33 else 3)
        s.wire(a, (x, a[1]))
        s.power(k, x, a[1])
        s.text("D14" if k == V33 else "D18", a[0] + 1.2, a[1] - 0.4, 1.2)
    tx0, ty0 = 28, py + pico_row(15) - 3
    s.sym(TMC_1, "A4", "MKS TMC2209 V2.0", at=(tx0, ty0), text="xy", tx=((tx0 + 4.6, ty0 + 5), (tx0 + 4.6, ty0 + 6.7)), fs=1.5)
    s.text("1/8 스텝 · Vref %.2f V" % pb.VREF_START, tx0 + 4.6, ty0 + 8.1, 1.2)
    for pin, name, to in (("15", "D11", "EN"), ("16", "D12", "STEP"), ("17", "D13", "DIR"), ("18", None, "GND_L")):
        a, b = s.tip("A3", pin), s.tip("A4", to)
        if name:
            s.wire(a, b)
            s.label(name, px - 6.5, a[1], small)
        else:
            s.wire(b, (b[0] + 3, b[1]), a)
            s.junction(b[0] + 3, b[1])
            s.power(GND, b[0] + 3, b[1])
            s.text("D15", px - 6.5, a[1] - 0.3, small)
    s.nc(*[s.tip("A4", p) for p in ("MS1", "MS2", "PDN", "CLK")])
    vm, vio, gm = s.tip("A4", "VM"), s.tip("A4", "VIO"), s.tip("A4", "GND_M")
    s.power(V15, *vm)
    s.power(V33, *vio)
    s.power(GND, *gm)
    s.text("L1", vm[0] - 1.6, vm[1] + 1.4, 1.2)
    s.text("D14", vio[0] + 0.4, vio[1] + 1.4, 1.2)
    s.text("L2", gm[0] - 1.6, gm[1] - 0.4, 1.2)
    s.text("L1 · L2 · " + wire_va("L1 · L2"), tx0 + 6, vm[1] - 2.6, 1.2)
    mx, my = 15, ty0 + 7.5
    s.sym(MOTOR, "M1", "NEMA17 웜기어 스텝 모터 (감속비 51)", at=(mx, my), mirror=True, text="xy",
          tx=((mx - 5, my + 3.6), (mx - 5, my + 5.2)), fs=1.4)
    t = {k: s.tip("A4", k) for k in ("2B", "2A", "1A", "1B")}
    p = {k: s.tip("M1", k) for k in "1234"}
    s.wire(t["1A"], p["3"])
    s.wire(t["1B"], p["4"])
    s.wire(t["2A"], (p["1"][0], t["2A"][1]), p["1"])
    s.wire(t["2B"], (p["2"][0], t["2B"][1]), p["2"])
    for k in ("2B", "2A", "1A", "1B"):
        s.label("P4_" + k, 22.4, t[k][1], 1.2)
    s.dash((22, ty0 - 0.5), (22, ty0 + 10.5))
    s.text("속 빈 축", 19.2, ty0 - 0.8, small)
    ax0, ay0 = 58, py + pico_row(19) - 3
    s.sym(ADXL_1, "A5", "ADXL345 GY-291", at=(ax0, ay0), text="xy", tx=((ax0, ay0 + 9), (ax0 + 1.8, ay0 + 9)), fs=1.5)
    s.text("기울기 센서 · I2C 주소 0x53", ax0, ay0 + 10.3, 1.2)
    for pin, name, to in (("19", "D16", "SDA"), ("20", "D17", "SCL")):
        a, b = s.tip("A3", pin), s.tip("A5", to)
        s.wire(a, b)
        s.label(name, px - 6.5, a[1], small)
    vc, gd = s.tip("A5", "VCC"), s.tip("A5", "GND")
    s.wire(vc, (vc[0] + 2, vc[1]))
    s.power(V33, vc[0] + 2, vc[1])
    s.wire(gd, (gd[0] + 2, gd[1]))
    s.power(GND, gd[0] + 2, gd[1])
    s.text("D14", vc[0] + 0.2, vc[1] - 0.4, 1.2)
    s.text("D18", gd[0] + 0.2, gd[1] - 0.4, 1.2)
    s.nc(*[s.tip("A5", p) for p in ("CS", "SDO", "INT1", "INT2")])
    s.text("제어", 6, sy + 32, 2, True)
    s.text("신호는 모두 3.3 V다. GP 핀 · CTRL1~9 · EN · STEP · DIR · SDA · SCL에 5 V를 넣지 않는다", 10.5, sy + 32, 1.5, True)
    s.text("· D1~D9: Pico GP2~GP10 → SP16T CTRL1~9 (9선을 한 번에 바꾼다) · D10: GND\n"
           "· D11~D13: EN · STEP · DIR (EN 낮음 = 모터 켜짐) · D15: GND\n"
           "· D16 · D17: I2C1 SDA · SCL → ADXL345 (기울기 센서)\n"
           "· D14 (3.3 V, Y 갈래 점퍼): Pico 핀 36 → A4 VDD(VIO)와 A5 VCC · %s\n"
           "· D18: Pico 핀 38 GND → A5 GND\n"
           "· D1~D10은 듀폰 암–암 20 cm, D11~D18은 10 cm. P4는 모터 선 4가닥(와고 221-412 4개로 듀폰 점퍼 D19~D22와 이음)\n"
           "· Pico의 5 V는 CM4 보드 USB-A에서(U1), AX210의 3.3 V는 CM4 보드가 M.2 자리에 만든다" % wire_va("D14"),
           7, sy + 39.6, 1.4)

    # ---- how to read
    s.text("읽는 법", 112, 84.2, 1.8, True)
    s.text("· 모듈 하나가 기호 하나다. 모듈 안쪽 회로는 그리지 않았다. 핀 · 선 이름은 hardware/배선표.md와 같다\n"
           "· 위 띠는 전원(왼쪽 → 오른쪽), 가운데는 무선 신호(안테나 → AX210 → CM4 보드), 아래는 제어다.\n"
           "　제어는 CM4 보드에서 Pico H를 거쳐 스위치 · 모터 쪽으로 되돌아가므로 오른쪽 → 왼쪽으로 읽는다\n"
           "· +15V · +5V · +3V3 · GND 기호는 같은 이름끼리 한 넷이다. 먼 전원선은 선을 긋지 않고 이 기호로 이었고,\n"
           "　기호 옆 글(L1 · L2 · U2 · X1 · D14 · D18)이 그 전원선의 이름이다\n"
           "· × 표는 비워 두는 핀, 점은 선이 이어진 곳이다. 교차하는 선은 없다\n"
           "· 속 빈 축(파선)을 건너는 선은 6가닥: P2 · P3 · P4(4가닥)\n"
           "· 참조 번호: A 모듈 · AE 안테나 · AT 감쇠기 · BT 배터리 · C 콘덴서 · CP 어댑터 · M 모터 ·\n"
           "　PS 분배기(윌킨슨) · S 스위치 · TB 와고 · W 피그테일\n"
           "· 기능별로 나눈 그림과 표: 2쪽 전원(전력 예산 · 선마다 전류 · 정격) · 3쪽 제어(신호 전압) · 4쪽 무선(경로 손실)\n"
           "· 설계값이며 실물로 잇고 확인한 것이 아니다. 배선표와의 대조: check_netlist_against_wiring.py",
           112, 96.4, 1.4)
    return s


# ------------------------------------------------------------------ root of the by-function sheets
def build_root(subs):
    s = Sheet("root", "Top", "차례: 기능별로 나눈 세 장 (전원 · 제어 · 무선). 전체 회로도는 detecam_receiver.kicad_sch", 1, paper="A4", root=True)
    s.text("DeteCam 수신기 회로도  ·  기능별로 나눈 세 장의 차례 (전원 · 제어 · 무선)", 8, 10, 3, True)
    s.text("이 장은 회로를 기능별로 나누어 그린 프로젝트(detecam_receiver_by_function)의 차례다. 상자 하나가 한 장이고, KiCad에서 상자를 두 번 누르면 그 장이 열린다.\n"
           "모든 모듈과 선이 한 장에 이어진 전체 회로도는 다른 프로젝트 detecam_receiver.kicad_sch에 있다. "
           "회로도.pdf는 그 전체 회로도(1쪽)와 아래 세 장(2~4쪽)을 묶은 것이다.", 10, 14.3, 1.8)
    top, h = 20.5, 14
    for i, sub in enumerate(subs):
        s.subsheet(sub, 10 + 34 * i, top, 28, h)
        s.text("회로도.pdf %d쪽" % (i + 2), 11 + 34 * i, top + 3.1, 2, True)
    for i, t in enumerate(("보조배터리 PD 15 V\n→ 전원 스위치 → 속 빈 축\n→ 와고 A · B (15 V)\n→ 벅 → 와고 C · D (5 V)",
                           "CM4 보드 USB-A → Pico H\n→ SP16T CTRL1~9\n→ TMC2209 EN · STEP · DIR → 모터\n→ ADXL345 (I2C 0x53)",
                           "고리 소자 16 → SP16T\n→ 감쇠기 1 → 윌킨슨 2\n→ 감쇠기 2 → AX210 체인 B\n기준 안테나 → 윌킨슨 1 → 체인 A")):
        s.text(t, 11 + 34 * i, top + h - 2.3, 1.6)
    # between two boxes: the modules drawn in parts on both sheets and the net that both sheets have
    for i, (modules, net) in enumerate((("A4 · A6 · A7", "GND 넷"), ("A6 · A7", ""))):
        x = 38 + 34 * i
        s.line((x, top + h / 2), (x + 6, top + h / 2), 0.4)
        s.text(modules, x + (1.05 if i == 0 else 1.8), top + h / 2 - 0.6, 1.3)
        if net:
            s.text(net, x + 1.85, top + h / 2 + 1.5, 1.3)
    s.text("처음 보는 순서\n"
           "① 전체 회로도(회로도.pdf 1쪽)에서 모듈이 어떻게 이어지는지 본다\n"
           "② 전원 장(2쪽): 왼쪽 보조배터리에서 오른쪽으로 읽는다. 선 옆 숫자는 전압 · 보통 / 최대 전류, 아래 표는 전력 예산과 선마다의 전류\n"
           "③ 제어 장(3쪽): 왼쪽 CM4 보드에서 Pico H를 거쳐 오른쪽으로 읽는다. 아래 표는 신호 전압\n"
           "④ 무선 장(4쪽): 왼쪽 안테나에서 오른쪽 AX210으로 읽는다", 10, 46.9, 1.8)
    s.text("장 사이에 이어지는 것\n"
           "· 선은 장 안에서 끝난다. 장과 장은 나누어 그린 모듈(아래 표)과 GND 넷으로 이어지고, 위 상자 사이의 글이 그 모듈과 넷이다\n"
           "· 전원 기호는 같은 이름끼리 한 넷이다 (전역 넷). +15V · +5V는 전원 장, +3V3은 제어 장, GND는 전원 장과 제어 장에 있다\n"
           "· 축(속 빈 축)을 건너는 선은 6가닥: P2(15 V) · P3(GND) · P4(모터 4가닥)", 10, 55.85, 1.8)
    s.table(10, 56.55, [13, 15, 15, 12], [
        ["나누어 그린 모듈", "전원 장", "제어 장", "무선 장"],
        ["A4 TMC2209", "A4A: VM · GND", "A4B: 신호 · 모터", "없음"],
        ["A6 CM4 보드", "A6A: USB-C 전원", "A6B: USB-A", "A6C: M.2"],
        ["A7 SP16T", "A7A: XH 전원", "A7B: 제어 헤더", "A7C: 무선 포트"]])
    s.text("읽는 법\n"
           "· 모듈 하나가 기호 하나다. 모듈 안쪽 회로는 그리지 않았다\n"
           "· 핀 번호 · 핀 이름 · 선 이름은 hardware/배선표.md와 같다 (check_netlist_against_wiring.py로 대조)\n"
           "· 설계값이며 실물로 잇고 확인한 것이 아니다", 10, 71.9, 1.8)
    w, t = pb.WORST, pb.TYPICAL
    s.text("전원 흐름 (전압 · 최대 전류, 계산값)\n"
           "보조배터리 15 V · %.2f A (한도 3 A) → S1 → 와고 A–B\n"
           "　→ TMC2209 VM 15 V · %.2f A → 모터 코일 %.2f A (RMS)\n"
           "　→ 벅 15 V · %.2f A → 5 V · %.2f A (한도 5 A) → 와고 C–D\n"
           "　　→ CM4 보드 5 V · %.2f A → Pico 5 V · 0.10 A → 3.3 V · 5 mA\n"
           "　　→ SP16T 5 V · %.2f A (가정)\n"
           "그림: hardware/images/전원_한눈에_보기.png · 표: hardware/회로_설계.md 3.3절"
           % (w["i15"], pb.I_VM_MAX, pb.I_MOTOR_RMS, w["i_buck_in"], w["i5"], w["i_board"], w["i_sp16t"]), 70, 58.5, 1.6)
    return s


def write_project(name, root, subs):
    with open(os.path.join(HERE, name + ".kicad_pro"), "w", encoding="utf-8") as f:
        json.dump({"meta": {"filename": name + ".kicad_pro", "version": 1},
                   "schematic": {"legacy_lib_dir": "", "legacy_lib_list": [], "page_layout_descr_file": TITLE_BLOCK},
                   "sheets": [[root.uuid, ""]] + [[s.sym_uuid, s.name] for s in subs], "text_variables": {}}, f, indent=2,
                  ensure_ascii=False)
        f.write("\n")


def main():
    subs = [build_power(), build_control(), build_radio()]
    index = build_root(subs)
    full = build_full()
    for s in subs + [index, full]:
        s.write()
    with open(os.path.join(HERE, "detecam_modules.kicad_sym"), "w", encoding="utf-8") as f:
        f.write("(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n"
                + "\n".join(LIB[lid]["text"].replace("%NAME%", LIB[lid]["name"]) for lid in CUSTOM) + "\n)\n")
    with open(os.path.join(HERE, "sym-lib-table"), "w", encoding="utf-8") as f:
        f.write('(sym_lib_table\n  (lib (name "detecam_modules")(type "KiCad")(uri "${KIPRJMOD}/detecam_modules.kicad_sym")'
                '(options "")(descr "DeteCam receiver module symbols"))\n)\n')
    face = '(font (face "Noto Sans CJK KR") (size %s %s)%s)'
    with open(os.path.join(HERE, TITLE_BLOCK), "w", encoding="utf-8") as f:      # frame and a title block with Korean labels
        f.write('(kicad_wks (version 20220228) (generator pl_editor)\n'
                '  (setup (textsize 1.5 1.5)(linewidth 0.15)(textlinewidth 0.15)\n'
                '  (left_margin 10)(right_margin 10)(top_margin 10)(bottom_margin 10))\n'
                '  (rect (name "") (start 0 0 ltcorner) (end 0 0) (repeat 2) (incrx 2) (incry 2))\n'
                '  (rect (name "") (start 130 30) (end 2 2))\n'
                '  (line (name "") (start 130 8) (end 2 8))\n  (line (name "") (start 130 14) (end 2 14))\n'
                '  (line (name "") (start 130 20) (end 2 20))\n'
                '  (tbtext "${COMMENT2}" (name "") (pos 128 25) %s)\n'
                '  (tbtext "제목: ${TITLE}" (name "") (pos 128 17) %s)\n'
                '  (tbtext "장: ${COMMENT1}" (name "") (pos 128 11) %s)\n'
                '  (tbtext "날짜: ${ISSUE_DATE}    판: ${REVISION}    종이: ${PAPER}    그린 곳: ${COMPANY}"'
                ' (name "") (pos 128 5) %s)\n)\n'
                % (face % ("1.5", "1.5", ""), face % ("2", "2", " bold"), face % ("1.6", "1.6", ""), face % ("1.5", "1.5", "")))
    write_project(BY_FUNCTION, index, subs)
    write_project(ONE_SHEET, full, [])
    print("wrote schematic files in", os.path.relpath(HERE))


if __name__ == "__main__":
    main()
