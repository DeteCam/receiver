#!/usr/bin/env python3
"""Write the KiCad 7 schematic of the DeteCam receiver (module-level wiring, no PCB).

One module is one symbol. Pins, wire names and values are those of hardware/배선표.md (sections 2 and 3), the radio chain
is hardware/조립_순서.md section 3 and the antenna-to-port pairs are section 4 of the same file.
Design values, not checked on the real parts.

    python3 build_schematic.py      # writes detecam_receiver.kicad_sch, power/control/radio.kicad_sch,
                                    # detecam_modules.kicad_sym, detecam_title_block.kicad_wks,
                                    # detecam_receiver.kicad_pro, sym-lib-table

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
PROJECT = "detecam_receiver"
GU = 2.54
NAMESPACE = uuid.UUID("6f0e7c1e-3b8e-4d0a-9a58-0d7e2c2c0001")
_count = [0]
DATE, REV = "2026-12-22", "2"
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
    head = '(symbol "%NAME%"' + ("" if numbers else " (pin_numbers hide)") + " (pin_names (offset 1)) (in_bom yes) (on_board yes)\n"
    props = "".join('(property "%s" %s (at 0 0 0) (effects (font (size 1.27 1.27))%s))\n' % (k, q(v), h_)
                    for k, v, h_ in (("Reference", ref, ""), ("Value", name, ""), ("Footprint", "", " hide"), ("Datasheet", "", " hide")))
    lid = "detecam_modules:" + name
    LIB[lid] = {"text": (head + props + "\n".join(parts) + "\n)").replace("(font (size", FACE), "pins": pins, "box": boxes,
                "name": name}
    CUSTOM.append(lid)
    return lid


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
    dict(w=18, left=PICO_LEFT, right=PICO_RIGHT),
    dict(w=12, left=[("B1", "VBUS", PI), ("B2", "D−", BI), ("B3", "D+", BI), ("B5", "GND", P)])])
CM4 = module("CM4_IO_BASE_A_with_CM4", [
    dict(w=6, left=[("C_VBUS", "VBUS", PI), None, ("C_GND", "GND", P)]),
    dict(w=12, right=[("A_VBUS", "VBUS", PO), ("A_D-", "D−", BI), ("A_D+", "D+", BI), ("A_GND", "GND", P)]),
    dict(w=14, bh=2.4, right=[("M2", "M.2 (M-key)", BI)])], numbers=False)
SP_HDR_L = [("2L", "CTRL1", IN), ("4R", "CTRL2", IN), ("3R", "CTRL3", IN), ("3L", "CTRL4", IN), ("2R", "CTRL5", IN),
            ("4L", "CTRL6", IN), ("5R", "CTRL7", IN), ("5L", "CTRL8", IN), ("6R", "CTRL9", IN), ("8L", "GND", P)]
SP_HDR_R = [("1L", "+5V", P), ("1R", "+3.3V", P), ("6L", "NC", P), ("7L", "NC", P), ("7R", "NC", P), ("8R", "GND", P)]
SP_PORTS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8", "R1", "R2", "R3", "R4", "L1", "L2", "L3", "L4"]
SP16T = module("SP16T_Core_Board", [
    dict(w=6, left=[("XH+", "+5V", PI), None, ("XH-", "GND", P)]),
    dict(w=16, left=SP_HDR_L, right=SP_HDR_R),
    dict(w=14, pitch=3, left=[(p, "~", P) for p in SP_PORTS], right=[None] * 7 + [("COM", "~", P)])])
ADAPTER = module("Adapter_UFL_SMA", [dict(w=8, bh=1.6, left=[("1", "~", P)], right=[("2", "~", P)])], numbers=False, ref="CP")
ATT = module("Attenuator_SMA_6dB", [dict(w=6, bh=2.4, left=[("1", "~", P)], right=[("2", "~", P)])], numbers=False, ref="AT")
WILK = module("Wilkinson_Divider_2way", [dict(w=8, left=[None, ("S", "S", P), None], right=[("1", "1", P), None, ("2", "2", P)])],
              numbers=False, ref="PS")
WILK_C = module("Wilkinson_Combiner_2way", [dict(w=8, left=[("2", "2", P), None, ("1", "1", P)], right=[None, ("S", "S", P), None])],
                numbers=False, ref="PS")
PIGTAIL = module("Pigtail_SMA_MHF4", [dict(w=6, bh=2.4, left=[("SMA", "~", P)], right=[("MHF4", "~", P)])], numbers=False, ref="W")
AX210 = module("Intel_AX210NGW", [dict(w=10, left=[("ANT_A", "ANT A", P), None, ("ANT_B", "ANT B", P), None, ("M2", "M.2", BI)])],
               numbers=False)
M2ADP = module("M2_Adapter_M_to_AE_key", [dict(w=12, bh=2.4, left=[("M", "M-key", BI)], right=[("AE", "A+E-key", BI)])], numbers=False)

V15, V5, V33, GND, FLAG = (standard("power", x) for x in ("+15V", "+5V", "+3V3", "GND", "PWR_FLAG"))
CAP, SWITCH, MOTOR, ANT = standard("Device", "C_Polarized"), standard("Switch", "SW_SPST"), \
    standard("Motor", "Stepper_Motor_bipolar"), standard("Device", "Antenna")

ROOT_UUID = str(uuid.uuid5(NAMESPACE, "root"))


# ------------------------------------------------------------------ one sheet
class Sheet:
    def __init__(self, key, name, comment, page, paper="A3"):
        self.key, self.name, self.comment, self.page, self.paper = key, name, comment, page, paper
        self.sym_uuid = str(uuid.uuid5(NAMESPACE, "sheet-" + key))
        self.uuid = ROOT_UUID if key == "root" else str(uuid.uuid5(NAMESPACE, "file-" + key))
        self.path = "/" + ROOT_UUID if key == "root" else "/%s/%s" % (ROOT_UUID, self.sym_uuid)
        self.items, self.used, self.placed, self.npwr = [], [], {}, 0

    def tip(self, ref, pin):
        lid, x, y, rot = self._find(ref, pin)
        _, px, py = LIB[lid]["pins"][pin]
        dx, dy = px / GU, -py / GU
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
            hide_value=False):
        """Place a symbol. pin=(number, (x, y)) puts that pin's tip at (x, y)."""
        if lid not in self.used:
            self.used.append(lid)
        if pin:
            _, px, py = LIB[lid]["pins"][pin[0]]
            at = (pin[1][0] - px / GU, pin[1][1] + py / GU)
        x, y = at
        self.placed[(ref, unit)] = (lid, x, y, rot)
        w, h = LIB[lid]["box"].get(unit, (4, 4))
        left, topy = x - w / 2, y - h / 2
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
            rp, vp, just = (left, y + h / 2 + 1.1), (left, y + h / 2 + 2.3), "(justify left bottom)"
        else:                                   # explicit positions: tx = ((rx, ry), (vx, vy))
            rp, vp, just = tx[0], tx[1], "(justify left bottom)"
        hide_ref = " hide" if ref.startswith("#") else ""
        self.items.append(
            '(symbol (lib_id %s) (at %s %s %d) (unit %d) (in_bom yes) (on_board yes) (dnp no)\n  (uuid %s)\n'
            '  (property "Reference" %s (at %s %s FANG) (effects (font (size %s %s) bold) %s%s))\n'
            '  (property "Value" %s (at %s %s FANG) (effects (font (size %s %s)) %s%s))\n'
            '  (property "Footprint" "" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n'
            '  (property "Datasheet" "" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n'
            '  (instances (project %s (path %s (reference %s) (unit %d))))\n)'
            % (q(lid), n(x), n(y), rot, unit, uid(ref), q(ref), n(rp[0]), n(rp[1]), m(fs), m(fs), just, hide_ref,
               q(value), n(vp[0]), n(vp[1]), m(fs), m(fs), just, " hide" if value == "" or hide_value else "",
               n(x), n(y), n(x), n(y), q(PROJECT), q(self.path), q(ref), unit))
        self.items[-1] = self.items[-1].replace("FANG", "90" if rot in (90, 270) else "0")     # fields of a turned symbol stay level

    def power(self, lid, x, y, side="up"):
        self.npwr += 1
        name = lid.split(":")[1]
        ref = ("#FLG%d%02d" if name == "PWR_FLAG" else "#PWR%d%02d") % (self.page, self.npwr)
        if name == "PWR_FLAG":
            tx = ((x, y - 3), (x + 0.6, y - 1.1))
        elif name == "GND":
            tx = ((x, y + 3), (x + 0.8, y + 1.5))
        else:
            tx = ((x, y - 3), (x + 0.5, y - 1.2))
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

    def label(self, name, x, y):
        self.items.append('(label %s (at %s %s 0) (effects (font (size 1.6 1.6)) (justify left bottom)) (uuid %s))'
                          % (q(name), n(x), n(y), uid("l")))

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
               q(PROJECT), q("/" + ROOT_UUID), sub.page))

    def write(self):
        libs = "\n".join(LIB[lid]["text"].replace("%NAME%", lid) for lid in self.used)
        out = ('(kicad_sch (version 20230121) (generator eeschema)\n(uuid %s)\n(paper %s)\n'
               '(title_block (title "DeteCam 수신기 회로도 (모듈 수준 · 납땜과 PCB 없음)") (date %s) (rev %s) (company "DeteCam")\n'
               ' (comment 1 %s) (comment 2 "설계값이다. 실물로 잇고 잰 값이 아니다. 핀 · 선 이름은 hardware/배선표.md와 같다"))\n'
               '(lib_symbols\n%s\n)\n%s\n%s)\n'
               % (self.uuid, q(self.paper), q(DATE), q(REV), q(self.comment), libs, "\n".join(self.items).replace("(font (size", FACE),
                  '(sheet_instances (path "/" (page "1")))\n' if self.key == "root" else ""))
        name = PROJECT if self.key == "root" else self.key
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
    s = Sheet("power", "전원", "2/4 전원: 보조배터리 PD 15 V → 전원 스위치 → 와고 A–B → 벅 5 V → 와고 C–D", 2)
    s.text("1 전원  ·  보조배터리 하나로 모터(15 V)와 컴퓨터(5 V)를 함께 돌린다", 8, 9, 3, True)
    s.text("선 옆 숫자 = 전압 · 보통 전류 / 최대 전류 (보통 = 캡처만, 최대 = 모터가 돌며 캡처).  "
           "모두 계산값 · 판매 표기 · 데이터시트 값이고 실물로 잰 값이 아니다.", 8, 11.6, 1.8)
    top, gnd = 26, 54
    typ, worst = pb.TYPICAL, pb.WORST
    # ---- base: power bank, PD trigger, switch, Wago E
    s.sym(BANK, "BT1", "보조배터리", pin=("VBUS", (15, top)), note="USB-C PD")
    s.text("15 V × 3 A = 45 W까지\n(판매 표기)", 5, 33.6, 1.4)
    s.sym(TRIG, "A1", "USB PD 트리거", pin=("VBUS", (25, top)), note="딥 스위치 15 V")
    s.text("정격 전류 미확인\n단자 번호: 받은 뒤 확인", 27, 33.6, 1.4)
    for y in (top, top + 2, top + 4):
        s.wire((15, y), (25, y))
    s.text("P1 · " + wire_va("P1"), 15.3, 25.5, 1.4)
    s.text("USB-C 케이블 0.3 m\n굵기 · 정격 미확인", 15.3, 33.6, 1.4)
    s.wire((37, top), (43, top))
    s.sym(SWITCH, "S1", "KCD-101A", at=(45, top), text="xy", tx=((42.6, 23.4), (45, 23.4)))
    s.wire((47, top), (51, top))
    s.text("SW2", 38.6, 25.5, 1.4)
    s.text("SW1", 47.5, 25.5, 1.4)
    s.text("SW2 · SW1 (스위치에 달린 선)\n" + wire_va("SW2 · SW1") + "\n스위치 · 선 정격 미확인", 40, 37.6, 1.4)
    s.sym(WAGO2, "TB1", "와고 E (221-412)", pin=("2", (51, top)), text="xy", tx=((49.5, 31.8), (52.4, 31.8)))
    s.wire((51, top), (53, top), (64, top), (66, top))
    s.junction(51, top)
    s.junction(53, top)
    s.power(FLAG, 64, top)
    s.junction(64, top)
    s.text("P2 빨강 22 AWG 65 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P2"), pb.wire_drop("P2")), 53.6, 25.5, 1.4)
    s.wire((37, top + 4), (39, top + 4), (39, gnd), (64, gnd), (66, gnd))
    s.power(FLAG, 64, gnd)
    s.junction(64, gnd)
    s.text("P3 검정 22 AWG 50 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P3"), pb.wire_drop("P3")), 40, 53.5, 1.4)
    s.dash((62, 19.5), (62, 60))
    s.text("속 빈 축", 62.4, 20.6, 1.5)
    s.text("받침 (끄덕이지 않음)", 8, 15, 2.2, True)
    s.text("머리 상자 (±40° 끄덕임)", 63, 15, 2.2, True)
    # ---- 15 V: Wago A (top) and B (bottom), capacitor, motor driver, buck
    holes = lambda x0: [x0 + 2 * k for k in range(5)]
    s.sym(WAGO5, "TB2", "와고 A (+15 V)", pin=("1", (66, top)), text="xy", tx=((64.5, 31.8), (67.4, 31.8)))
    s.text("221-415 · 32 A (데이터시트)", 64.5, 33, 1.4)
    s.sym(WAGO5T, "TB3", "와고 B (GND)", pin=("1", (66, gnd)), text="xy", tx=((64.5, 49.4), (67.4, 49.4)))
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(66)])
        for x in holes(66):
            s.junction(x, y)
    s.sym(CAP, "C1", "100 µF 35 V", at=(78, 40), text="xy", tx=((79.2, 39.4), (79.2, 41.4)))
    s.text("105 ℃ (판매 표기)\nESR 미확인", 79.2, 44.6, 1.3)
    s.wire((74, top), (78, top), (78, 38.5))
    s.wire((78, 41.5), (78, gnd), (74, gnd))
    s.power(V15, 78, top)
    s.power(GND, 78, gnd)
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VM", (86, 38)), unit=1, text="xy", tx=((88, 35.4), (90.5, 35.4)))
    s.text("모터 전원 VM %g~%g V (데이터시트)\n최대 %.2f A (Vref %.2f V, 계산값)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX, pb.I_VM_MAX, pb.VREF_START),
           88, 46, 1.4)
    s.wire((70, top), (70, 22), (86, 22), (86, 38))
    s.wire((86, 42), (86, 58), (70, 58), (70, gnd))
    s.text("L1 · L2 듀폰 선 (28 AWG로 봄, 허용 1.4 A)\n%s · 강하 %.2f V" % (wire_va("L1 · L2"), pb.wire_drop("L1 · L2")), 71, 21.5, 1.4)
    s.text("L2", 71, 57.5, 1.4)
    s.sym(BUCK, "A2", "벅 15 → 5 V 5 A", pin=("IN+", (102, 38)), text="xy", tx=((104, 35.4), (106.5, 35.4)))
    s.text("입력 %g~%g V · 출력 5 V %g A까지\n(판매 표기) 효율 %d~%d %% 가정\n단자 번호: 받은 뒤 확인"
           % (pb.BUCK_IN_MIN, pb.BUCK_IN_MAX, pb.BUCK_A, 100 * pb.EFF_WORST, 100 * pb.EFF_TYPICAL), 104, 47, 1.4)
    s.wire((68, top), (68, 18), (102, 18), (102, 38))
    s.wire((102, 42), (102, 62), (68, 62), (68, gnd))
    s.text("P5 벅 입력선 (벅에 달린 선) · %s · 굵기 미확인" % wire_va("P5"), 73, 17.5, 1.4)
    s.text("P5 (−)", 73, 61.5, 1.4)
    # ---- 5 V: Wago C (top) and D (bottom), SP16T, CM4 board
    s.wire((114, 38), (118, 38), (118, top), (128, top))
    s.wire((114, 42), (118, 42), (118, gnd), (128, gnd))
    s.power(V5, 118, top)
    s.power(GND, 118, gnd)
    s.text("P6 벅 출력선\n%s\n굵기 미확인 · 벅 5 A" % wire_va("P6"), 121, 25.5, 1.4)
    s.text("P6 (−)", 121, 53.5, 1.4)
    s.sym(WAGO5, "TB4", "와고 C (+5 V)", pin=("1", (128, top)), text="xy", tx=((126.5, 31.8), (129.4, 31.8)))
    s.text("221-415", 126.5, 33, 1.4)
    s.sym(WAGO5T, "TB5", "와고 D (GND)", pin=("1", (128, gnd)), text="xy", tx=((126.5, 49.4), (129.4, 49.4)))
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(128)])
        for x in holes(128)[:4]:
            s.junction(x, y)
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("XH+", (140, 38)), unit=1, text="xy", tx=((141.2, 34), (141.2, 35.6)), fs=1.5)
    s.text("XH 전원 단자 +5 V\n전류 미확인\n(0.1 / 0.3 A 가정)", 142, 47, 1.4)
    s.wire((132, top), (132, 22), (140, 22), (140, 38))
    s.wire((140, 42), (140, 58), (132, 58), (132, gnd))
    s.text("X1 XH 2핀 하네스 20 cm · 굵기 미확인\n%s (가정) · XH 커넥터 3 A" % wire_va("X1"), 133, 21.5, 1.4)
    s.text("X1 검정", 133, 57.5, 1.4)
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("C_VBUS", (150, 38)), unit=1, text="xy", tx=((150.8, 34), (150.8, 35.6)), fs=1.5)
    s.text("USB-C 전원 단자\n%g~%g V (데이터시트)\n5 V 2.5 A (보드 위키)" % (pb.CM4_MIN_V, pb.CM4_MAX_V), 150.8, 47, 1.3)
    s.wire((130, top), (130, 18), (150, 18), (150, 38))
    s.wire((150, 42), (150, 62), (130, 62), (130, gnd))
    s.text("U2 ㄱ자 USB-C → 2핀 전원선 20 cm · %s · 판매 표기 2 A · 굵기 미확인" % wire_va("U2"), 131, 17.5, 1.4)
    s.text("U2 검정", 133, 61.5, 1.4)
    # ---- power budget
    s.text("전력 예산 (계산값. 보조배터리 한도 15 V × 3 A = 45 W는 판매 표기)", 8, 68, 1.8, True)
    rows = [["경우", "5 V 쪽 합계", "벅 입력 (효율 가정)", "드라이버 VM", "15 V 합계", "45 W 대비", "여유"]]
    for k, case in enumerate(pb.CASES):
        b = pb.budget(k)
        rows.append([case + ("", " (보통)", " (최대)")[k], "%.2f A · %.1f W" % (b["i5"], b["p5"]),
                     "%.1f W · %.2f A (%d %%)" % (b["p_buck_in"], b["i_buck_in"], round(100 * b["eff"])), "%.2f A" % b["i_vm"],
                     "%.2f A · %.1f W" % (b["i15"], b["p15"]), "%d %%" % round(100 * b["used"]),
                     "%.1f W · %.2f A" % (b["margin_w"], b["margin_a"])])
    bottom = s.table(8, 68.8, [15, 10, 14, 8, 10, 7, 10], rows)
    s.text("5 V 쪽 = CM4 보드(U2) + SP16T(X1). CM4 보통 0.4 · 1.4 A는 데이터시트 보통값, 최대 2.5 A는 보드 전원 규격(Waveshare 위키).\n"
           "SP16T 전류는 미확인이라 0.1 · 0.3 A로 가정. 벅 효율은 판매 글에 없어 90 %% · 85 %%로 가정.\n"
           "VM 최대 %.2f A = Vref %.2f V일 때 두 코일 전류의 합(이보다 클 수 없다). 와고 A–B가 %.1f V로 내려가면 15 V 합계는 %.2f A."
           % (pb.I_VM_MAX, pb.VREF_START, pb.V_AB_MIN, pb.budget(2, pb.V_AB_MIN)["i15"]), 8, bottom + 3.4, 1.4)
    # ---- wires
    s.text("선마다 (보통 = 캡처만, 최대 = 모터가 돌며 캡처. 강하 = 최대 전류에서 선 저항만, 왕복)", 85, 68, 1.8, True)
    rows = [["선", "무엇", "전압", "보통", "최대", "굵기", "허용 전류", "강하"]]
    for name, what, volts, t, mx, awg, length, loop, limit, source in pb.WIRES:
        drop = pb.wire_drop(name)
        rows.append([name, what, "GND" if volts == 0 else "%g V" % volts, amps(t), amps(mx), "%d AWG" % awg if awg else "미확인",
                     limit, "미확인" if drop is None else "%.2f V" % drop])
    bottom2 = s.table(85, 68.8, [7, 25, 5, 6, 6, 7, 12, 6], rows)
    s.text("허용 전류의 7 A · 1.4 A는 구리선 어림표(공기 중 한 가닥)이고 산 선의 정격이 아니다. P3 · P6 · U2 · X1의 GND 가닥에도 같은 전류가 흐른다.",
           85, bottom2 + 1.3, 1.4)
    v24, v28 = pb.cm4_input_voltage(5.0, 24, 2.5), pb.cm4_input_voltage(5.0, 28, 2.5)
    s.text("전압 강하와 여유 (계산값, 접점 저항은 뺌)\n"
           "· P2 + P3: 최대 %.2f A에서 %.2f V → 와고 A–B 약 %.1f V (맞는 범위 %.1f~%.1f V, 배선표 4절)\n"
           "· L1 + L2: %.2f A에서 %.2f V. TMC2209 VM은 %g V까지 내려가도 된다 (데이터시트)\n"
           "· U2 (굵기 미확인): 2.5 A에서 24 AWG면 %.2f V, 28 AWG면 %.2f V가 떨어진다\n"
           "  CM4는 %.2f V 아래로 내려가면 안 된다 (데이터시트) → 벅 출력이 5.0 V면 여유 %.2f~%.2f V\n"
           "· U2는 5 V 2 A로 팔린다. 최대 칸의 2.5 A(보드 전원 규격)는 이보다 0.5 A 크다\n"
           "· 그래서 처음 켤 때 CM4가 바쁜 동안 와고 C–D 전압 · CM4 보드의 5 V · U2 전류를 잰다 (회로_설계.md 3.3절)"
           % (worst["i15"], pb.wire_drop("P2") + pb.wire_drop("P3"), pb.V_PD - pb.wire_drop("P2") - pb.wire_drop("P3"),
              pb.V_AB_MIN, pb.V_AB_MAX, pb.I_VM_MAX, pb.wire_drop("L1 · L2"), pb.TMC_VM_MIN, 5.0 - v24, 5.0 - v28,
              pb.CM4_MIN_V, v28 - pb.CM4_MIN_V, v24 - pb.CM4_MIN_V), 85, 100, 1.5)
    s.text("읽는 법 · 주의\n"
           "· 와고 221은 구멍이 모두 한 도체다 (기호 안의 굵은 선). 구멍 번호는 이 그림에서 붙였고 어느 구멍이든 전기는 같다\n"
           "· C1 다리만 자리가 정해져 있다: 피복 관을 씌워 와고 A · B가 마주 보는 끝 구멍(5번)에 꽂는다 (띠 무늬 = −)\n"
           "· 빈 구멍: 와고 A · B의 4번, 와고 C · D의 4 · 5번\n"
           "· 전원 스위치 S1은 15 V(+)만 끊는다. 꺼도 A1과 SW2에는 15 V가 남는다\n"
           "· 와고 B와 D는 선으로 잇지 않는다. 벅(입력− = 출력−, 추정) · TMC2209 판 · USB로 같은 GND가 된다\n"
           "· P1은 USB-C 케이블의 VBUS · CC · GND만 그렸다 (PD 협상은 CC 선)\n"
           "· 켤 때 C1과 벅 · 드라이버의 입력 콘덴서(합 150~590 µF, 가정)가 한꺼번에 충전된다.\n"
           "  보조배터리 보호가 걸리는지는 계산으로 정할 수 없어 벤치에서 본다 (회로_설계.md 3.5절)\n"
           "· Pico의 5 V는 CM4 보드 USB-A에서(2장), AX210의 3.3 V는 CM4 보드가 M.2 자리에 만든다(3장)", 8, 90, 1.6)
    # ---- ratings
    s.text("정격 확인 (정격 대 실제 값. 근거를 찾지 못한 정격은 미확인으로 두었다. 자세한 표와 출처: 회로_설계.md 3.3절)", 8, 92.3, 1.8, True)
    s.table(8, 92.9, [12, 21, 12.5, 13], [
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
         "%d %% · 2 %%" % round(100 * worst["i_sp16t"] / 3)]], size=1.4, rh=1.4)
    s.text("참조 번호: BT 배터리 · A 모듈 · S 스위치 · TB 와고 · C 콘덴서.  선 이름(P1 · SW1 · L1 · U2 · X1 …)은 배선표 3절의 이름이다.  "
           "A1 · A2 · A4의 단자는 판에 인쇄된 이름만 적었다 (핀 번호: 받은 뒤 확인).", 8, 111.7, 1.5)
    return s


# ------------------------------------------------------------------ sheet 2: control
def build_control():
    s = Sheet("control", "제어", "3/4 제어: CM4 보드 USB → Pico H → SP16T 제어선 · TMC2209 · ADXL345 · 모터", 3)
    s.text("2 제어  ·  CM4가 순서를 정하고 Pico H가 스위치 · 모터 · 기울기 센서를 다룬다 (신호는 모두 3.3 V)", 8, 9, 3, True)
    row = lambda i: 35 + 2 * i
    s.sym(PICO, "A3", "Raspberry Pi Pico H", pin=("4", (72, row(0))), unit=1, note="거꾸로 놓음 · 핀 번호는 기판의 1~40")
    for p in PICO_LEFT:
        s.nc(s.tip("A3", p[0]))
    # USB from the host
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("A_VBUS", (27, 19)), unit=2, note="USB-A (아래 단자)")
    s.sym(PICO, "A3", "Raspberry Pi Pico H", pin=("B1", (43, 19)), unit=2, note="마이크로 USB 단자 (B1 · B2 · B3 · B5)")
    for i, name in enumerate(("U1_VBUS", "U1_D-", "U1_D+", None)):
        s.wire((27, 19 + 2 * i), (35, 19 + 2 * i), (43, 19 + 2 * i))
        if name:
            s.label(name, 29, 19 + 2 * i)
    s.wire((35, 25), (35, 26))
    s.junction(35, 25)
    s.power(GND, 35, 26)
    s.text("U1 ㄱ자 USB-A ↔ 마이크로 USB 25 cm (전원 + 명령)\n"
           "VBUS %s (Pico 데이터시트 보통값) · 굵기 미확인" % wire_va("U1"), 13, 31.6, 1.5)
    # SP16T control header
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("2L", (98, row(0))), unit=2, note="제어 헤더 2 × 8 · 핀 번호 = 줄, 왼쪽 L / 오른쪽 R")
    for i in range(10):
        s.wire((72, row(i)), (90, row(i)), (98, row(i)))
        if i < 9:
            s.label("D%d" % (i + 1), 78, row(i))
    s.text("D10", 78, row(9) - 0.3, 1.6)
    s.junction(90, row(9))
    s.power(GND, 90, row(9))
    s.nc(*[s.tip("A7", p[0]) for p in SP_HDR_R])
    s.text("D1~D10: 듀폰 암–암 20 cm\nD11~D18: 10 cm", 122, 46, 1.5)
    # TMC2209
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VIO", (98, row(12))), unit=2, note="1/8 스텝 · Vref 0.73 V (상한 0.78 V) · 모터 출력")
    for i, name in ((12, None), (13, "D11"), (14, "D12"), (15, "D13"), (16, None)):
        s.wire((72, row(i)), (90, row(i)), (98, row(i)))
        if name:
            s.label(name, 78, row(i))
    s.text("D14", 78, row(12) - 0.3, 1.6)
    s.text("D15", 78, row(16) - 0.3, 1.6)
    s.junction(90, row(12))
    s.power(V33, 90, row(12))
    s.junction(90, row(16))
    s.power(GND, 90, row(16))
    s.nc(*[s.tip("A4", p) for p in ("MS1", "MS2", "PDN", "CLK")])
    # motor
    s.sym(MOTOR, "M1", "NEMA17 웜기어 스텝 모터 (감속비 51)", at=(142, row(14) + 1), text="xy", tx=((145.5, 62), (133, 69.6)))
    t = {k: s.tip("A4", k) for k in ("2B", "2A", "1A", "1B")}
    p = {k: s.tip("M1", k) for k in "1234"}
    s.wire(t["1A"], p["3"])
    s.wire(t["1B"], p["4"])
    s.wire(t["2A"], p["1"])
    s.wire(t["2B"], (p["2"][0], t["2B"][1]), p["2"])
    for k in ("2B", "2A", "1A", "1B"):
        s.label("P4_" + k, 120, t[k][1])
    s.dash((131, 54), (131, 67))
    s.text("속 빈 축", 128.6, 53.4, 1.5)
    s.text("P4 모터 선 4가닥 (판매 케이블, 약 72 cm 씀)\nM1은 받침의 구동 탑 밑에 있다", 133, 73.5, 1.5)
    # ADXL345
    s.sym(ADXL, "A5", "ADXL345 GY-291", pin=("SDA", (98, row(22))), unit=1, text="xy", tx=((120, 79.6), (120, 81.4)))
    s.text("I2C 주소 0x53", 120, 83.2, 1.5)
    for i, name in ((22, "D16"), (23, "D17"), (24, None)):
        s.wire((72, row(i)), (90, row(i)), (98, row(i)))
        if name:
            s.label(name, 78, row(i))
    s.text("D18", 78, row(24) - 0.3, 1.6)
    s.junction(90, row(24))
    s.power(GND, 90, row(24))
    s.wire((94, row(21)), (98, row(21)))
    s.power(V33, 94, row(21))
    s.nc(*[s.tip("A5", p) for p in ("CS", "SDO", "INT1", "INT2")])
    s.text("D14는 Y 갈래 점퍼(암 1 → 암 2, 주황)다: Pico 핀 36 → A4 VDD(VIO)와 A5 VCC. 그림에서는 +3V3 기호 둘로 나타냈다.\n"
           "D14: %s (추정. ADXL345 0.14 mA는 데이터시트) · Pico 3V3(OUT)에서 꺼내는 전류는 300 mA 아래를 권장 (Pico 데이터시트)"
           % wire_va("D14"), 100, 92.5, 1.5)
    s.text("전압 · 주의\n"
           "· Pico GP 핀 · SP16T CTRL · TMC2209 EN · STEP · DIR · ADXL345 SDA · SCL에는 3.3 V 신호만 간다\n"
           "· GP2~GP10 → CTRL1~9는 9선을 한 번에 바꾼다 (gpio_put_masked, 마스크 0x7FC)\n"
           "· SP16T 헤더의 +5V · +3.3V 핀은 비운다 (전원은 XH 단자로만, 1장)\n"
           "· EN: 낮음 = 모터 켜짐. 판에 EN–VIO 20 kΩ 풀업이 있어 펌웨어 전 약 2.4~2.6 V (계산값)\n"
           "· MS1 · MS2 · PDN(UART) · CLK는 비워 둔다 → 1/8 마이크로스텝, 칩 안 시계\n"
           "· ADXL345의 CS · SDO · INT1 · INT2는 비워 둔다 (0x53이 안 보이면 CS를 3.3 V, SDO를 GND에)\n"
           "· 모터 선은 드라이버에 전원이 있을 때 빼거나 꽂지 않는다. 한 코일이 1A · 1B, 다른 코일이 2A · 2B\n"
           "· CM4 보드 40핀 헤더는 쓰지 않는다 (위 선반까지 14.0 mm라 듀폰 커넥터가 들어가지 않음)\n"
           "· A4(TMC2209 판) · A5(GY-291)의 단자는 판에 인쇄된 이름만 적었다. 핀 번호는 받은 뒤 확인한다", 8, 95, 1.6)
    s.text("신호 전압 (보내는 쪽과 받는 쪽이 맞는가. 데이터시트 값과 미확인을 나누어 적음)", 8, 97.4, 1.8, True)
    s.table(8, 98, [17, 20, 37, 26], [
        ["신호 (선)", "보내는 쪽", "받는 쪽: 문턱 · 견디는 전압", "풀업 · 풀다운 → 판정"],
        ["CTRL1~9 (D1~D9)", "Pico GP2~GP10 · 3.3 V 출력", "SP16T: 문턱 · 견디는 전압 미확인 (3.3 V 제어로 씀)", "미확인 → 3.3 V로만, 5 V 금지"],
        ["EN · STEP · DIR (D11~D13)", "Pico GP11~GP13 · 3.3 V 출력", "TMC2209: 문턱 약 0.44 · 0.56 × VIO = 1.5 · 1.8 V (VIO 3.3 V)",
         "EN 판 풀업 20 kΩ · DIR 칩 풀다운 → 충분"],
        ["SDA · SCL (D16 · D17)", "Pico GP14 · GP15 (I2C1)", "ADXL345: 높음 ≥ 2.31 V · 낮음 ≤ 0.99 V, 견디는 전압 3.9 V",
         "풀업 필요 (판의 풀업 미확인) → 5 V 금지"],
        ["VDD(VIO) · VCC (D14)", "Pico 3V3(OUT) · 권장 300 mA 아래", "TMC2209 VIO 3.3~5 V · ADXL345 VS 2.0~3.6 V", "3.3 V 전원 → 맞다"],
        ["U1 VBUS", "CM4 보드 USB-A 5 V", "Pico VBUS 5 V ± 10 %", "5 V 전원 → 맞다"]])
    s.text("5 V를 넣으면 안 되는 핀: Pico의 GP 핀 전부 · SP16T CTRL1~9 · ADXL345의 모든 핀 · TMC2209 EN · STEP · DIR (VIO가 3.3 V이므로).",
           8, 108.7, 1.6, True)
    s.text("참조 번호: A3 Pico H · A4 TMC2209 · A5 ADXL345 · A6 CM4 보드 · A7 SP16T · M1 모터.  넷 이름 D1~D17 · P4 · U1은 배선표 3절의 선 이름이다.",
           8, 110.5, 1.6)
    return s


# ------------------------------------------------------------------ sheet 3: radio
PORT_OF_ELEMENT = {0: "B3", 2: "B4", 14: "B2", 4: "B5", 12: "B1", 6: "B6", 1: "B7", 10: "B8", 15: "R1", 8: "R2", 3: "R3", 13: "R4",
                   5: "L1", 11: "L2", 7: "L3", 9: "L4"}


def build_radio():
    s = Sheet("radio", "무선", "4/4 무선: 고리 소자 16개 → SP16T → 체인 B, 기준 안테나 → 체인 A", 4)
    s.text("3 무선  ·  고리 소자 16개를 하나씩 골라, 같은 패킷에서 기준 안테나와 견준다 (50 Ω 동축 · SMA)", 8, 9, 3, True)
    element_of = {v: k for k, v in PORT_OF_ELEMENT.items()}
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("B1", (60, 20)), unit=3, text="xy", tx=((62, 14.2), (62, 15.8)))
    s.text("포트 이름 = 기판 위 자리", 62, 17.6, 1.4)
    for j, port in enumerate(SP_PORTS):
        y, e = 20 + 3 * j, element_of[port]
        s.sym(ANT, "AE%d" % (e + 1), "소자 %d (%s 단)" % (e, "위" if e % 2 == 0 else "아래"), at=(28, y), rot=90, text="xy",
              tx=((9.5, y + 0.35), (21, y + 0.35)), fs=1.5)     # a turned symbol right-justifies its fields
        s.sym(ADAPTER, "CP%d" % (e + 1), "", pin=("1", (36, y)), text="xy", tx=((38, y - 0.95), (38, y)), fs=1.3)
        s.wire((30, y), (36, y))
        s.wire((48, y), (60, y))
    s.text("필름 안테나 Molex 146153-9300 (케이블 300 mm, U.FL)", 8, 16.6, 1.5)
    s.text("CP: U.FL–SMA 어댑터", 37, 16.6, 1.5)
    # ring path
    com = s.tip("A7", "COM")
    s.sym(ATT, "AT1", "6 dB", pin=("1", (82, com[1])), note="감쇠기 1")
    s.wire(com, (82, com[1]))
    s.sym(WILK_C, "PS2", "윌킨슨 2", pin=("1", (100, com[1])), note="합치기")
    s.wire((92, com[1]), (100, com[1]))
    s.label("J3", 93.5, com[1])
    y2 = com[1] - 2
    s.sym(ATT, "AT2", "6 dB", pin=("1", (114, y2)), note="감쇠기 2")
    s.wire((112, y2), (114, y2))
    s.sym(PIGTAIL, "W2", "피그테일 10 cm", pin=("SMA", (132, y2)), text="above1")
    s.wire((124, y2), (132, y2))
    s.label("J4", 125, y2)
    s.sym(AX210, "A8", "Intel AX210NGW", pin=("ANT_B", (144, y2)), note="M.2 2230")
    s.wire((142, y2), (144, y2))
    # reference path
    s.sym(ANT, "AE17", "기준 안테나 (고리 가운데, 세움)", at=(92, 26), rot=90, text="xy", tx=((92, 22.2), (92, 23.9)), fs=1.5)
    s.sym(ADAPTER, "CP17", "", pin=("1", (98, 26)), text="xy", tx=((100, 25.05), (100, 26)), fs=1.3)
    s.wire((94, 26), (98, 26))
    s.sym(WILK, "PS1", "윌킨슨 1", pin=("S", (112, 26)), note="나누기")
    s.wire((110, 26), (112, 26))
    ya = y2 - 4
    s.sym(PIGTAIL, "W1", "피그테일 10 cm", pin=("SMA", (132, ya)), text="above1")
    s.wire((124, 24), (128, 24), (128, ya), (132, ya))
    s.label("J1", 128, 31)
    s.wire((142, ya), (144, ya))
    s.wire((124, 28), (126, 28), (126, 32), (96, 32), (96, com[1] - 4), (100, com[1] - 4))
    s.label("J2", 104, 32)
    # M.2
    s.sym(M2ADP, "A9", "M.2 어댑터", pin=("AE", (118, 62)), note="M키 → A+E키 (51 mm로 끊어 씀)")
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("M2", (96, 62)), unit=3, note="뒷면 M.2 자리")
    s.wire((96, 62), (102, 62))
    s.wire((144, y2 + 4), (130, y2 + 4), (130, 62), (118, 62))
    s.label("M2_AE", 130, 55)
    s.label("M2_M", 97, 62)
    s.text("M.2 자리는 접점이 여러 개지만 한 줄로 줄여 그렸다 (PCIe 1레인 + 3.3 V, AX210의 3.3 V는 CM4 보드가 만든다).", 80, 67, 1.5)
    s.text("경로 손실 (계산값 · 추정, 안테나_부착과_배선.md 6절)\n"
           "· 고리 소자 → 체인 B: 21.5 dB (2.4 GHz) · 26.2 dB (5 GHz)\n"
           "· 기준 안테나 → 체인 A: 5.8 dB (2.4 GHz) · 8.5 dB (5 GHz)\n"
           "· 앵커 (기준 안테나 → PS1 → J2 → PS2 → AT2 → 체인 B): 15.8 dB (2.4 GHz) · 20.1 dB (5 GHz)\n"
           "· A8의 ANT A = 체인 A (기준), ANT B = 체인 B (고리 소자 하나 + 앵커)", 80, 82, 1.8)
    s.text("읽는 법 · 주의\n"
           "· AT1은 SP16T 공통 포트에, AT2는 윌킨슨 2의 합친 단자에 바로 끼운다. 수신 쪽 증폭기는 없다\n"
           "· J1 · J2는 RG316 ㄱ자–ㄱ자 15 cm, J3 · J4는 20 cm (반지름 15 mm보다 급하게 굽히지 않는다)\n"
           "· 체인 A · B를 AX210의 어느 MHF4 단자에 달지는 벤치에서 두 단자를 견준 뒤 정한다\n"
           "· 소자와 포트의 짝은 조립_순서.md 4절의 표다. 포트 이름 B1~B8 · R1~R4 · L1~L4는 기판 위 자리이고,\n"
           "  기판에 인쇄된 채널 번호(CH1~16)와의 짝은 받은 뒤에 확인한다 (미확인)", 80, 96, 1.8)
    s.text("참조 번호: AE 안테나 · CP 어댑터 · AT 감쇠기 · PS 분배기 · W 피그테일 · A7 SP16T · A8 AX210 · A9 M.2 어댑터 · A6 CM4 보드.  넷 이름 J1~J4는 점퍼 이름이다.",
           8, 110.5, 1.8)
    return s


# ------------------------------------------------------------------ root
def build_root(subs):
    s = Sheet("root", "Top", "1/4 전체: 전원 · 제어 · 무선 세 장의 차례", 1, paper="A4")
    s.text("DeteCam 수신기 회로도  ·  모듈 수준 (납땜 · PCB 없이 기성 모듈을 선으로 꽂아 잇는다)", 8, 10, 3, True)
    for i, sub in enumerate(subs):
        s.subsheet(sub, 10 + 34 * i, 18, 28, 16)
        s.text(("1 전원", "2 제어", "3 무선")[i], 11 + 34 * i, 21.2, 2.5, True)
    for i, t in enumerate(("보조배터리 PD 15 V\n→ 전원 스위치 → 속 빈 축\n→ 와고 A · B (15 V)\n→ 벅 → 와고 C · D (5 V)",
                           "CM4 보드 USB-A → Pico H\n→ SP16T CTRL1~9\n→ TMC2209 EN · STEP · DIR → 모터\n→ ADXL345 (I2C 0x53)",
                           "고리 소자 16 → SP16T\n→ 감쇠기 1 → 윌킨슨 2\n→ 감쇠기 2 → AX210 체인 B\n기준 안테나 → 윌킨슨 1 → 체인 A")):
        s.text(t, 11 + 34 * i, 31, 1.6)
    for i in range(2):
        x = 38 + 34 * i
        s.items.append('(polyline (pts (xy %s %s) (xy %s %s)) (stroke (width 0.4) (type solid)) (uuid %s))'
                       % (n(x), n(26), n(x + 6), n(26), uid("p")))
    s.text("전원 넷", 38.6, 25.4, 1.3)
    s.text("전원 넷", 72.6, 25.4, 1.3)
    s.text("처음 보는 순서\n"
           "① 이 장에서 세 장이 무엇을 그렸는지 본다\n"
           "② 1 전원: 왼쪽 보조배터리에서 오른쪽으로 읽는다. 선 옆 숫자는 전압 · 보통 / 최대 전류, 아래 표는 전력 예산과 선마다의 전류\n"
           "③ 2 제어: 가운데 Pico H에서 오른쪽으로 읽는다. 아래 표는 신호 전압      ④ 3 무선: 왼쪽 안테나에서 오른쪽 AX210으로 읽는다", 10, 44.5, 1.8)
    s.text("시트 사이 신호\n"
           "· 전원 넷 +15V · +5V · +3V3 · GND는 전원 기호로 세 장에 이어진다 (전역 넷)\n"
           "· 모듈 A4(TMC2209) · A6(CM4 보드) · A7(SP16T)은 여러 장에 나누어 그렸다:\n"
           "   A4: 1장 VM · GND, 2장 신호 · 모터      A6: 1장 USB-C 전원, 2장 USB-A, 3장 M.2\n"
           "   A7: 1장 XH 전원, 2장 제어 헤더, 3장 무선 포트\n"
           "· 축(속 빈 축)을 건너는 선은 6가닥: P2(15 V) · P3(GND) · P4(모터 4가닥)", 10, 54.5, 1.8)
    s.text("읽는 법\n"
           "· 모듈 하나가 기호 하나다. 모듈 안쪽 회로는 그리지 않았다\n"
           "· 핀 번호 · 핀 이름 · 선 이름은 hardware/배선표.md와 같다 (check_netlist_against_wiring.py로 대조)\n"
           "· 설계값이며 실물로 잇고 확인한 것이 아니다", 10, 62.5, 1.8)
    w, t = pb.WORST, pb.TYPICAL
    s.text("전원 흐름 (전압 · 최대 전류, 계산값)\n"
           "보조배터리 15 V · %.2f A (한도 3 A) → S1 → 와고 A–B\n"
           "　→ TMC2209 VM 15 V · %.2f A → 모터 코일 %.2f A (RMS)\n"
           "　→ 벅 15 V · %.2f A → 5 V · %.2f A (한도 5 A) → 와고 C–D\n"
           "　　→ CM4 보드 5 V · %.2f A → Pico 5 V · 0.10 A → 3.3 V · 5 mA\n"
           "　　→ SP16T 5 V · %.2f A (가정)\n"
           "그림: hardware/images/전원_한눈에_보기.png · 표: hardware/회로_설계.md 3.3절"
           % (w["i15"], pb.I_VM_MAX, pb.I_MOTOR_RMS, w["i_buck_in"], w["i5"], w["i_board"], w["i_sp16t"]), 10, 74.5, 1.6)
    return s


def main():
    subs = [build_power(), build_control(), build_radio()]
    for s in subs + [build_root(subs)]:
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
                '  (tbtext "날짜: ${ISSUE_DATE}    판: ${REVISION}    종이: ${PAPER}    쪽: ${#} / ${##}    그린 곳: ${COMPANY}"'
                ' (name "") (pos 128 5) %s)\n)\n'
                % (face % ("1.5", "1.5", ""), face % ("2", "2", " bold"), face % ("1.6", "1.6", ""), face % ("1.5", "1.5", "")))
    with open(os.path.join(HERE, PROJECT + ".kicad_pro"), "w", encoding="utf-8") as f:
        json.dump({"meta": {"filename": PROJECT + ".kicad_pro", "version": 1},
                   "schematic": {"legacy_lib_dir": "", "legacy_lib_list": [], "page_layout_descr_file": TITLE_BLOCK},
                   "sheets": [[ROOT_UUID, ""]] + [[s.sym_uuid, s.name] for s in subs], "text_variables": {}}, f, indent=2,
                  ensure_ascii=False)
        f.write("\n")
    print("wrote schematic files in", os.path.relpath(HERE))


if __name__ == "__main__":
    main()
