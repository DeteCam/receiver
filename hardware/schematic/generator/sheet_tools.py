"""One schematic sheet: places symbols, wires, labels, notes and tables, and writes the .kicad_sch file."""
import os
import uuid

from .kicad_format import FACE, GU, NAMESPACE, m, n, q, uid
from .symbol_library import LIB

OUT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))       # hardware/schematic
ONE_SHEET, BY_FUNCTION = "detecam_receiver", "detecam_receiver_by_function"  # the two KiCad projects
DATE, REV = "2026-12-23", "4"
ROOT_UUID = {BY_FUNCTION: str(uuid.uuid5(NAMESPACE, "root")), ONE_SHEET: str(uuid.uuid5(NAMESPACE, "root-one-sheet"))}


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
        with open(os.path.join(OUT_DIR, name + ".kicad_sch"), "w", encoding="utf-8") as f:
            f.write(out)
