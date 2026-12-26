"""What is written over the picture: title, caption, labels, the list of the wires being plugged and the photos of new parts.
All places and sizes are given for the layout of 1280 x 720 (scene_style.W, H); Pen draws them on the larger picture."""
import os
import re

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont

from assembly_play import WIRE_FOCUS, WIRE_HOLD, apply, is_pulled, State, stretch_of, wire_events, wires_now
from assembly_steps import STEPS, STRETCH
from scene_items import REN, SCENE
from scene_style import FONT_B, FONT_R, H, HERE, SCALE, W, WIRE
from wire_focus import draw_card, draw_ends, ends_at
import web_viewer_notes as NOTES   # names of the wires and their two ends: one table for the video and the viewer


INTRO = {}                  # code -> dict(title, kind, dur, cards), filled in render() after build()
PHOTOS = {}
FONTS = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(FONT_B if bold else FONT_R, round(size * SCALE), index=1)
    return FONTS[key]


def larger(v):
    """A length, a point or a list of points of the layout, on the picture."""
    return [larger(x) for x in v] if isinstance(v, (list, tuple, np.ndarray)) else SCALE * v


class Pen:
    """ImageDraw on a picture that is SCALE times the layout: takes and gives places, widths and lengths of the layout."""

    def __init__(self, img):
        self.img, self.d = img, ImageDraw.Draw(img, "RGBA")

    def line(self, xy, fill, width=1):
        self.d.line([tuple(p) for p in larger(xy)] if isinstance(xy[0], (list, tuple)) else larger(xy), fill=fill, width=round(SCALE * width))

    def polygon(self, pts, fill):
        self.d.polygon([tuple(p) for p in larger(pts)], fill=fill)

    def ellipse(self, box, fill, outline=None):
        self.d.ellipse(larger(box), fill=fill, outline=outline, width=round(SCALE))

    def rectangle(self, box, fill=None, outline=None):
        self.d.rectangle(larger(box), fill=fill, outline=outline, width=round(SCALE))

    def rounded_rectangle(self, box, r, fill, outline=None, width=1):
        self.d.rounded_rectangle(larger(box), SCALE * r, fill=fill, outline=outline, width=round(SCALE * width))

    def text(self, xy, txt, font, fill):
        self.d.text(tuple(larger(xy)), txt, font=font, fill=fill)

    def textlength(self, txt, font):
        return self.d.textlength(txt, font=font) / SCALE

    def textbbox(self, xy, txt, font):
        return tuple(v / SCALE for v in self.d.textbbox(tuple(larger(xy)), txt, font=font))

    def paste(self, im, x, y):
        """A photo (already as large as it is on the picture) with its corner at (x, y) of the layout."""
        self.img.paste(im, (round(SCALE * x), round(SCALE * y)))


def project(p):
    c = vtk.vtkCoordinate()
    c.SetCoordinateSystemToWorld()
    c.SetValue(*map(float, p))
    x, y = c.GetComputedDoubleDisplayValue(REN)
    return x / SCALE, H - y / SCALE


def wrap(text, fnt, width, draw):
    text = re.sub(r"(\d) (?=(mm|cm|kg|m|g|V|A|N)(?![A-Za-z]))", "\\1\u00a0", text)   # "3 cm" stays on one line
    words, lines, cur = text.split(" "), [], ""
    for w_ in words:
        trial = (cur + " " + w_).strip()
        if draw.textlength(trial, font=fnt) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w_
    lines.append(cur)
    return lines


def lab_point(p, st=None):
    """A label point: world (x, y, z); ("pt", wire, index, dz) for a point of a wire (resolved after build());
    ("on", item, (x, y, z)) for a point that rides on a lifted item."""
    if isinstance(p, tuple) and p and isinstance(p[0], str):
        if p[0] == "on":
            q = np.asarray(p[2], float) + [0.0, 0.0, st.lift.get(p[1], 0.0) if st is not None else 0.0]
            if st is not None and SCENE[p[1]].group == "drive":          # a point on the gearbox or motor (E6)
                q = q + [0.0, st.drive_dy, 0.0]
            return q
        _, n, i, dz = p
        return np.asarray(SCENE[n].wire[i], float) + [0.0, 0.0, dz]
    return np.asarray(p, float)


def progress(img, step, t, idx, n_steps):
    """How far the film is: the bar at the bottom.  Drawn apart, because a picture in which nothing else moves is used again."""
    d = Pen(img)
    f = (idx + min(1.0, t / step["dur"])) / n_steps
    d.rectangle((24, H - 22, W - 24, H - 16), fill=(210, 215, 225, 255))
    d.rectangle((24, H - 22, 24 + (W - 48) * f, H - 16), fill=(45, 110, 200, 255))
    return img


CARE_F, CARE_DY = 19, 27                                      # letters and rows of the amber box
CARE_X = (150.0, W - 40.0)                                    # its rows run from here to here, beside the tag


def care_rows(lines, d):
    """The lines of care_notes in rows of [(x, words), ...]: two short lines that follow each other share a row, and the
    second ones stand under each other when all of them have the room."""
    f = font(CARE_F, True)
    wd, room = [d.textlength(s, font=f) + 14 for s in lines], CARE_X[1] - CARE_X[0]
    rows, i = [], 0
    while i < len(lines):
        two = i + 1 < len(lines) and wd[i] + 30 + wd[i + 1] <= room
        rows.append((i, i + 1) if two else (i,))
        i += len(rows[-1])
    second = [r for r in rows if len(r) == 2]
    x2 = CARE_X[0] + 30 + max((wd[r[0]] for r in second), default=0.0)
    same = all(x2 + wd[r[1]] <= CARE_X[1] for r in second)
    return [[(CARE_X[0] if j == 0 else x2 if same else CARE_X[0] + wd[r[0]] + 30, lines[k]) for j, k in enumerate(r)]
            for r in rows]


def below(step, d=None):
    """What stands under the picture of a step: (lines of the caption, top of its box, rows of the amber box, top of that
    box).  Without care notes the two tops are the same."""
    if "_below" not in step:
        d = d or Pen(Image.new("RGB", (8, 8)))
        # 2 ~ 3 and M3 × 10 stay on one line
        text = re.sub(r" ([~×]) ", "\u00a0\\1\u00a0", step["text"]).replace(" · ", "\u00a0· ")
        lines = wrap(text, font(22), W - 120, d)
        rows = care_rows(step.get("care") or (), d)
        y_cap = H - 40 - (18 + 32 * len(lines))
        step["_below"] = lines, y_cap, rows, y_cap - (20 + CARE_DY * len(rows) if rows else 0)
    return step["_below"]


def care_box(d, rows, y0):
    """The amber box over the caption: what to mind in this step, there as long as the step lasts."""
    f, ft = font(CARE_F, True), font(17, True)
    y1 = y0 + 14 + CARE_DY * len(rows)
    d.rounded_rectangle((24, y0, W - 24, y1), 10, fill=(255, 243, 208, 244), outline=(205, 125, 15, 255), width=2)
    wd = d.textlength("꼭 지킬 것", font=ft)
    d.rounded_rectangle((34, y0 + 8, 34 + wd + 20, y0 + 7 + CARE_DY), 7, fill=(200, 105, 5, 255))
    d.text((44, y0 + 8), "꼭 지킬 것", font=ft, fill=(255, 255, 255, 255))
    for j, row in enumerate(rows):
        for x, s in row:
            y = y0 + 7 + CARE_DY * j
            d.ellipse((x, y + 10, x + 6, y + 16), fill=(200, 105, 5, 255))
            d.text((x + 14, y), s, font=f, fill=(70, 35, 0, 255))


def change_times(step):
    """The times at which something written on the picture of a step comes or goes: between two of them, with the camera and
    the parts at rest, the picture stays the same."""
    ts = {1.3}                                                # the card of this step's parts
    for lab in step["labels"]:
        opt = lab[2] if len(lab) > 2 and isinstance(lab[2], dict) else {}
        ts |= {opt.get("t0", 0.6), opt.get("t1", 1e9)}
    for j, n in enumerate(step.get("note") or []):
        ts.add(n[0] if isinstance(n, tuple) else 1.5 + 0.75 * (j + 1))
    if not step.get("intro"):
        for t0, t1, _ in wire_events(step):
            ts |= {t0, t1, t1 + WIRE_HOLD}
        ts |= {r[0] for r in wire_list(step)}
    for c in INTRO[step["code"]]["cards"] if step.get("intro") else []:
        ts |= {c["t0"]} | {dm["t0"] for dm in c.get("dims", [])}
    ts |= {op[1] for op in step["ops"] if op[0] == "review"} | set(step.get("changes", ()))
    return sorted(ts)


def overlay(img, step, t, head_pos=None, st=None):
    d = Pen(img)
    # title
    ft, fb = font(30, True), font(22)
    tw = d.textlength(step["title"], font=ft)
    d.rounded_rectangle((24, 20, 24 + tw + 36, 74), 12, fill=(255, 255, 255, 228), outline=(40, 70, 120, 255), width=2)
    d.text((42, 26), step["title"], font=ft, fill=(20, 30, 50, 255))
    # instruction
    lines, y_cap, rows, y_top = below(step, d)
    d.rounded_rectangle((24, y_cap, W - 24, H - 34), 12, fill=(255, 255, 255, 232), outline=(200, 205, 215, 255),
                        width=1)
    for i, ln in enumerate(lines):
        d.text((44, y_cap + 8 + 32 * i), ln, font=fb, fill=(25, 30, 40, 255))
    if rows:                                                  # what to mind (care_notes)
        care_box(d, rows, y_top)
    one = step["code"] in WIRE_FOCUS and not step.get("intro") and wires_now(step, t) is not None      # one wire at a time
    if st is not None and wire_events(step) and not one:      # what the wire colours mean, in every step that lays a wire
        wire_legend(d, y_top)
    # labels: (text, point[, "base" | options]); options t0 / t1 (when shown), tag (a small chip on the point), base
    fl, ftag = font(18, True), font(16, True)
    i = 0
    boxes = []                                                # where the labels stand (the card of this step's parts keeps off them)
    placed = []
    later = []                                                # where the labels that come later in the step will stand
    rv = next((op for op in step["ops"] if op[0] == "review"), None)
    for lab in ([] if one or (rv is not None and t > rv[1]) else step["labels"]):     # none beside the wire being plugged or
        # while the camera goes round the box
        txt, p = lab[0], lab[1]
        opt = lab[2] if len(lab) > 2 else {}
        if isinstance(opt, str):
            opt = dict(base=opt == "base")
        shown = opt.get("t0", 0.6) <= t < opt.get("t1", 1e9)
        if not shown and (t >= opt.get("t0", 0.6) or "_pcard" in step or opt.get("tag")):
            continue                                          # gone, or the card of the parts already has its place
        q = lab_point(p, st)
        if head_pos is not None and not opt.get("base"):     # base labels do not move with the head
            q = head_pos(q)
        if opt.get("n") is not None and np.dot(opt["n"], np.array(REN.GetActiveCamera().GetPosition()) - q) <= 0.0:
            continue                                          # a port that faces away from the camera
        x, y = project(q)
        if not shown:                                         # not drawn yet; the card of the parts keeps off it (F10: the
            lw = d.textlength(txt, font=fl)                   # card came at 1.3 s and covered the label that came at 1.6 s)
            lx = x - 40 - lw if (x + 40 + lw + 12 > W or opt.get("side") == "left") else x + 40
            later += [(lx - 6, y - 98, lx + lw + 8, y - 20), (x - 12, y - 12, x + 12, y + 12)]
            continue
        if opt.get("tag"):
            lw = d.textlength(txt, font=ftag)
            d.ellipse((x - 2.5, y - 2.5, x + 2.5, y + 2.5), fill=(180, 30, 90, 255))
            d.rounded_rectangle((x - lw / 2 - 5, y - 27, x + lw / 2 + 5, y - 6), 5, fill=(255, 255, 255, 235), outline=(180, 30, 90, 255), width=1)
            d.text((x - lw / 2, y - 27), txt, font=ftag, fill=(120, 15, 60, 255))
            boxes.append((x - lw / 2 - 5, y - 27, x + lw / 2 + 5, y + 4))
            continue
        lx, ly = x + 40, y - 46 - 26 * (i % 3)
        i += 1
        lw = d.textlength(txt, font=fl)
        if lx + lw + 12 > W or opt.get("side") == "left":    # keep the label on the screen
            lx = x - 40 - lw
        for _ in range(4):                                    # not on top of a label drawn before: one row higher
            if not any(lx - 6 < b[2] and lx + lw + 8 > b[0] and ly < b[3] and ly + 26 > b[1] for b in placed):
                break
            ly -= 30
        placed.append((lx - 6, ly, lx + lw + 8, ly + 26))
        d.line((x, y, lx, ly + 12), fill=(30, 60, 120, 230), width=2)
        d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(30, 60, 120, 255))
        d.rounded_rectangle((lx - 6, ly, lx + lw + 8, ly + 26), 6, fill=(255, 250, 225, 238), outline=(30, 60, 120, 255), width=1)
        d.text((lx + 1, ly + 1), txt, font=fl, fill=(20, 25, 35, 255))
        boxes += [(lx - 6, ly, lx + lw + 8, ly + 26), (x - 12, y - 12, x + 12, y + 12)]
    y_right, right = 100, W
    if step.get("note") and not one:                          # a check list on the right: strings one by one, or (time, text)
        fn = font(22, True)
        k = int(min(len(step["note"]), max(0, (t - 1.5) / 0.75)))
        shown = [n[1] for n in step["note"] if t >= n[0]] if isinstance(step["note"][0], tuple) else step["note"][:k]
        y0 = 100
        every = [n[1] if isinstance(n, tuple) else n for n in step["note"]]
        wn = max(300.0, max(d.textlength(s, font=fn) for s in every) + 28)     # as wide as the longest line
        for j, s in enumerate(shown):
            d.rounded_rectangle((W - 30 - wn, y0 + 40 * j, W - 30, y0 + 40 * j + 34), 8, fill=(255, 255, 255, 235),
                                outline=(40, 140, 80, 255), width=2)
            d.text((W - 16 - wn, y0 + 40 * j + 3), s, font=fn, fill=(20, 90, 40, 255))
        y_right = y0 + 40 * len(step["note"]) + 8
    elif wire_list(step) and not one:                         # the wires of this step, each one added when it is in
        fn = font(17, True)
        rows = wire_list(step)
        wd = max(d.textlength(s, font=fn) for _, s, _ in rows) + 46
        # the 15 rows of C9 begin beside the title and end above the colour legend
        y0 = 100 if len(rows) <= 12 or 60 + tw > W - 30 - wd else 28
        pitch = min(31.0, (y_top - 44 - y0) / len(rows))
        for j, (t1, s, c) in enumerate(rows):
            if t < t1:
                continue
            yy, hr = y0 + pitch * j, min(27.0, pitch + 1)
            d.rounded_rectangle((W - 30 - wd, yy, W - 30, yy + hr), 7, fill=(255, 255, 255, 236), outline=(40, 140, 80, 255), width=2)
            d.rounded_rectangle((W - 30 - wd + 8, yy + hr / 2 - 5.5, W - 30 - wd + 26, yy + hr / 2 + 5.5), 3, fill=rgb255(c),
                                outline=(60, 60, 60, 255))
            d.text((W - 30 - wd + 34, yy + hr / 2 - 12.5), s, font=fn, fill=(20, 90, 40, 255))
        y_right, right = y0 + pitch * len(rows) + 8, W - 30 - wd
    if one:
        if st is not None:
            draw_card(d, font, step, t)
            draw_ends(d, font, wire_ends(step, t, st, head_pos), boxes, y_top)
        return img
    cards = part_rows(d, step, t)                             # the card first finds its place: the wire labels keep off it
    if cards:
        card_place(step, cards, y_right, y_top - (44 if wire_events(step) else 8), boxes + later)
    if st is not None and wire_events(step):
        wire_overlay(d, step, t, head_pos, st, boxes + ([step["_pcard"]] if cards else []), right)
    if cards:
        part_card(d, step["_pcard"], cards)
    return img


def rgb255(c, a=255):
    return tuple(int(round(255 * v)) for v in c) + (a,)


WIRE_ENDS = ("C8a", "C8b", "C9", "C10b")    # steps whose wires get a label on both ends and a list on the right
LEGEND = [("빨강 15 V · 5 V", [WIRE["red"]]), ("주황 3.3 V", [WIRE["orange"]]), ("검정 GND", [WIRE["black"]]),
          ("그 밖의 색과 D1 ~ D10 띠: 신호선", [WIRE["green"], WIRE["blue"], WIRE["purple"]]), ("검정 · 갈색 동축: RF (안테나 케이블 · 점퍼)", [WIRE["coax"], WIRE["rg316"]])]


def wire_name(n):
    """(label, end a, end b) of an electric wire from web_viewer_notes.WIRES, or None (antenna cables and the parts of the
    6 wires that are only threaded or pressed in have their own labels in their steps)."""
    w = NOTES.WIRES.get(re.sub(r"_(park|loose|tail)$", "", n))
    if w is None or n.endswith(("_lo", "_drop", "_end")) or SCENE[n].wcol is None:
        return None
    return w[0], w[1], w[2]


def loose_text(kind, n):
    """The words for a wire whose first end waits for a later step (name_loose, web_viewer_notes.LOOSE_TEXT)."""
    base = n[:-len("_loose")]
    lab, a, b = NOTES.WIRES[base][:3]
    later = next((s["code"] for s in STEPS for op in s["ops"] if op[0] == "show_at" and base in op[1]), NOTES.LOOSE_STEP[base])
    return NOTES.LOOSE_TEXT[kind].format(label=lab, a=a, b=b, step=later, at=NOTES.LOOSE_AT[base])


def wire_list(step):
    """Rows (time, text, colour) of the list on the right of a wiring step: one row for every wire, shown once it is in."""
    if "_wlist" not in step:
        rows = []
        if step["code"] in WIRE_ENDS:
            for t0, t1, n in wire_events(step):
                w = wire_name(n)
                if w is None:
                    continue
                if n.endswith("_loose"):                      # laid in this step, the plug on its first end in a later one
                    s = "✓ " + loose_text("row", n)
                    rows.append((t1, re.sub(r" \([^)]*\)", "", s) if len(s) > 40 else s, SCENE[n].wcol))
                    continue
                if n.startswith("xp4_") and n.endswith("_park"):       # the four wires of the motor cable: one row
                    if n != "xp4_3_park":
                        continue
                    s = "✓ P4 네 가닥 · 왼쪽 벽 구멍 밖으로"
                elif n.endswith("_park"):                     # only its first end is plugged in this step
                    s = f"✓ {w[0]} · {w[1]}"
                elif any(op[0] == "swap" and op[2] == n for op in step["ops"]):
                    s = f"✓ {w[0]} → {w[2]}"
                else:
                    s = f"✓ {w[0]} · {w[1]} → {w[2]}"
                if len(s) > 40:
                    s = re.sub(r" \([^)]*\)", "", s)
                rows.append((t1, s, SCENE[n].wcol))
        step["_wlist"] = rows
    return step["_wlist"]


def wire_legend(d, y_cap):
    """What the wire colours mean (hardware/배선표.md 0절), in a strip above the instruction."""
    fl = font(15, True)
    x = 24 + 12
    wd = sum(d.textlength(s, font=fl) + 16 * len(cs) + 22 for s, cs in LEGEND) + 58
    d.rounded_rectangle((24, y_cap - 36, 24 + wd, y_cap - 7), 8, fill=(255, 255, 255, 226), outline=(200, 205, 215, 255), width=1)
    d.text((x, y_cap - 33), "선 색", font=fl, fill=(70, 80, 100, 255))
    x += d.textlength("선 색", font=fl) + 14
    for s, cs in LEGEND:
        for c in cs:
            d.rounded_rectangle((x, y_cap - 27, x + 13, y_cap - 16), 3, fill=rgb255(c), outline=(60, 60, 60, 255))
            x += 16
        d.text((x + 2, y_cap - 33), s, font=fl, fill=(25, 30, 40, 255))
        x += d.textlength(s, font=fl) + 22


def wire_place(n, st, head_pos):
    """Where a point of wire n is drawn now."""
    lift = np.array([0.0, 0.0, st.lift.get(n, 0.0)])
    return (lambda q: head_pos(q + lift)) if head_pos is not None and SCENE[n].group == "head" else (lambda q: q + lift)


def wire_ends(step, t, st, head_pos):
    """[(name, (x, y))] of the two ends of the wire being plugged, where they are on the picture (wire_focus.ends_at); none in a
    step that does not show one wire at a time (the antenna cables have no row in web_viewer_notes.WIRES)."""
    if step["code"] not in WIRE_FOCUS:
        return []

    def risen(n, last):
        return stretch_of(st, n) if n in STRETCH and last == STRETCH[n][1] else 0.0
    return ends_at(step, t, project, lambda q, n: wire_place(n, st, head_pos)(np.asarray(q, float)), risen)


def wire_overlay(d, step, t, head_pos, st, avoid=(), right=W):
    """The name of the wire being plugged, under the title, and (in the steps of WIRE_ENDS) a label on each of its
    two ends.  An end label moves a row up or down when it would stand on a label of the step (avoid: their boxes) or on
    the label of the other end, and it ends left of the list of the wires (right)."""
    avoid = list(avoid)
    ev = [e for e in wire_events(step) if e[0] <= t < e[1] + WIRE_HOLD and wire_name(e[2])]
    if not ev:
        return
    n = max(ev, key=lambda e: e[0])[2]                        # the one that started last
    it = SCENE[n]
    lab, a, b = wire_name(n)
    fb, fc = font(20, True), font(15, True)
    txt = f"{lab} · {a} → {b}" if not n.endswith("_park") or is_pulled(step, n) else f"{lab} · {a}  (다른 끝 {b}: 나중에)"
    if n.endswith("_loose"):
        txt = loose_text("chip", n)
    if n.startswith("xp4_") and n.endswith("_park"):          # joined on the desk: here its plug goes out of the box
        txt = f"{lab} · {a}에 미리 이은 선: 왼쪽 벽 구멍 밖으로"
    if any(op[0] == "grow_back" and op[1] == n for op in step["ops"]):
        txt = f"{lab} · {a}  (다른 끝 {b}: 미리 꽂음)"
    cw = d.textlength("지금 꽂는 선", font=fc)
    tw = d.textlength(txt, font=fb)
    d.rounded_rectangle((24, 84, 24 + cw + tw + 78, 120), 10, fill=(255, 255, 255, 238), outline=(205, 120, 20, 255), width=2)
    d.rounded_rectangle((32, 90, 32 + cw + 16, 114), 6, fill=(205, 120, 20, 255))
    d.text((40, 91), "지금 꽂는 선", font=fc, fill=(255, 255, 255, 255))
    d.rounded_rectangle((32 + cw + 26, 95, 32 + cw + 48, 109), 4, fill=rgb255(it.wcol), outline=(60, 60, 60, 255))
    d.text((32 + cw + 58, 87), txt, font=fb, fill=(20, 30, 50, 255))
    if step["code"] not in WIRE_ENDS:
        return
    ends = [(a, it.curve[0], 0), (b, it.curve[-1], 1)]
    if n.endswith("_loose"):                                  # its first end is not plugged yet: say when it will be
        ends[0] = (loose_text("end", n), it.curve[0], 0)
    if n.endswith("_park"):
        ends = ends[:1]
    elif any(op[0] == "swap" and op[2] == n for op in step["ops"]):
        ends = ends[1:]
    pts = []
    for s, q, at in ends:
        q = np.array(q, float) + [0.0, 0.0, st.lift.get(n, 0.0)]
        if n in STRETCH and bool(at) == STRETCH[n][1]:
            q = q + [0.0, 0.0, stretch_of(st, n)]
        if head_pos is not None and it.group == "head":
            q = head_pos(q)
        pts.append((s, project(q)))
    left = min(range(len(pts)), key=lambda i: pts[i][1][0]) if len(pts) > 1 else (0 if pts[0][1][0] < W / 2 else -1)
    fe = font(17, True)
    for i, (s, (x, y)) in enumerate(pts):
        lw = d.textlength(s, font=fe)
        sides = [min(max(8, q), right - lw - 16) for q in (x - 34 - lw, x + 34)]
        lx, ly = sides[0 if i == left else 1], max(126, y - 62 if i == left else y - 34)
        for qx, dy in ((q, dy) for q in (lx, sum(sides) - lx) for dy in (0, -32, 32, -64, 64, -96, 96)):
            if ly + dy >= 126 and not any(qx - 7 < b[2] and qx + lw + 8 > b[0] and ly + dy < b[3] and ly + dy + 27 > b[1]
                                          for b in avoid):
                lx, ly = qx, ly + dy
                break
        avoid.append((lx - 7, ly, lx + lw + 8, ly + 27))
        d.line((x, y, lx + (lw if lx + lw < x else 0), ly + 13), fill=(205, 120, 20, 255), width=2)
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=(205, 120, 20, 255), outline=(255, 255, 255, 255))
        d.rounded_rectangle((lx - 7, ly, lx + lw + 8, ly + 27), 6, fill=(255, 244, 222, 244), outline=(205, 120, 20, 255), width=2)
        d.text((lx, ly + 1), s, font=fe, fill=(60, 30, 0, 255))


STEP_PARTS = {}             # code -> [(name, photo, kind)]: bought parts put in for the first time in that step (render())


def step_parts():
    """Plays the steps once without drawing and notes, for every bought part that has a photo (the cards of P3..P6),
    the step in which its first item comes into the picture."""
    owner, again, done, seen, out = {}, {}, set(), set(), {}
    for v in INTRO.values():
        for c in v["cards"]:
            if c.get("photo") and not c.get("dims"):
                for n in c["items"]:
                    owner.setdefault(n, c)
                again.update({n: c for n in c.get("again", ())})
    owner["prop_film_up"] = owner.get("film_00")              # A3 shows the film on a fin that lies on the table (fin_table.py)
    saved = {n: it.actor.GetProperty().GetOpacity() for n, it in SCENE.items()}
    st = State()
    for step in STEPS:
        if step.get("intro") or any(op[0] == "show_final" for op in step["ops"]):
            continue
        apply(st, step["dur"] + 1.0, step, None)
        st.nod = 0.0
        for n in SCENE:
            c = owner.get(n) or owner.get(re.sub(r"_(park|loose|lo|drop|tail|end)$", "", n))
            if n in st.visible and n not in seen and n in again:
                c = again[n]
                done.discard(id(c))
            if n in st.visible and n not in seen and c is not None and id(c) not in done:
                done.add(id(c))
                out.setdefault(step["code"], []).append((c["name"], c["photo"][0], c["kind"]))
        seen |= st.visible
    for n, it in SCENE.items():
        it.actor.GetProperty().SetOpacity(saved[n])
        it.actor.VisibilityOff()
    return out


CARD_W, CARD_PHOTO = 300, 66                                  # the card of the parts: its width, the side of a photo


def part_rows(d, step, t):
    """What the card of the parts shows at t, [(lines of the name, photo)], or [] while there is no card.  It comes once
    the camera has arrived (1.3 s).  Two parts at most in a step that labels the ends of its wires (C9 would have three,
    and the third one covered the labels of the ends in WAGO A); there it is gone when the wires begin, unless they
    begin with the step."""
    ends = step["code"] in WIRE_ENDS
    first = min((e[0] for e in wire_events(step)), default=0.0)
    if t < 1.3 or (ends and first > 3.0 and t >= first):
        return []
    return [(wrap(nm, font(16, True), CARD_W - CARD_PHOTO - 34, d)[:3], pth)
            for nm, pth, _ in STEP_PARTS.get(step["code"], [])[:2 if ends else 3]]


def card_place(step, rows, y0, y_max, avoid=()):
    """Where the card stands, once for the whole step (step["_pcard"], its box): on the right under the check list, or, when
    it does not fit there or would cover a label (avoid: their boxes), on the left under the title, else in a bottom corner."""
    if "_pcard" in step:
        return
    hgt = 34 + (CARD_PHOTO + 10) * len(rows) + 16

    def covered(c):
        if c[1] + hgt > y_max or (c[0] > W / 2 and c[1] < y0):         # over the instruction, or on the list on the right
            return 1e9
        return sum(max(0.0, min(c[0] + CARD_W, b[2]) - max(c[0], b[0])) * max(0.0, min(c[1] + hgt, b[3]) - max(c[1], b[1]))
                   for b in avoid)
    right = W - 30 - CARD_W
    cands = [(right, y0), (24, 130 if wire_events(step) else 86), (right, y_max - hgt), (24, y_max - hgt)]
    best = min(cands, key=covered)
    x, y = best if covered(best) < 1e9 else cands[1]
    step["_pcard"] = (x, y, x + CARD_W, y + hgt)


def part_card(d, box, rows):
    """A small card with the photo and the name of each bought part that is put in for the first time in this step."""
    fn, fh, fs = font(16, True), font(15, True), font(12)
    x0, y0 = box[:2]
    d.rounded_rectangle(box, 10, fill=(255, 255, 255, 240), outline=(30, 135, 75, 255), width=2)
    d.text((x0 + 12, y0 + 6), "이번 단계 부품", font=fh, fill=(30, 135, 75, 255))
    y = y0 + 32
    for lines, pth in rows:
        im = photo(pth, CARD_PHOTO)
        d.paste(im, x0 + 12, y)
        d.rectangle((x0 + 11, y - 1, x0 + 12 + im.width / SCALE, y + im.height / SCALE), outline=(200, 205, 215, 255))
        for j, ln in enumerate(lines):
            d.text((x0 + 12 + CARD_PHOTO + 10, y + 1 + 21 * j + (10 if len(lines) == 1 else 0)), ln, font=fn,
                   fill=(20, 30, 50, 255))
        y += CARD_PHOTO + 10
    d.text((x0 + 12, y - 4), "사진: 판매 페이지 사진 (우리 부품 사진이 아님)", font=fs, fill=(120, 125, 140, 255))


def photo(path, size):
    key = (path, size)
    if key not in PHOTOS:
        im = Image.open(os.path.join(HERE, "web_viewer", path)).convert("RGB")
        im.thumbnail((round(SCALE * size),) * 2, Image.LANCZOS)
        PHOTOS[key] = im
    return PHOTOS[key]
