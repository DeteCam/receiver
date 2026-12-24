"""The cards that introduce the parts one by one (P1..P6) and the cards with where to measure a part that does not fit (M1..M6)."""
import math
import re

import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy

from assembly_overlay import INTRO, Pen, font, photo, project, wrap
from assembly_views import cam
from scene_items import SCENE
from scene_style import H, SCALE, W


KIND_COL = {"출력 부품": (45, 110, 200), "산 부품 · 전자": (30, 135, 75), "산 부품 · 무선": (205, 110, 15), "산 부품 · 선": (150, 60, 170),
            "나사 · 너트": (85, 92, 110), "산 부품 · 기타": (20, 125, 135), "안 맞으면 잴 곳": (200, 30, 110)}
DIM_COL = (200, 30, 110)    # dimension lines of the measuring cards (M1..M6)
LIGHT = []                  # the head light (brighter for the cards: one part at a time, seen from the side)
CARD_X0 = 806
WIN_C = (0.383, -0.05)       # the part stands in the left part of the frame, the card on the right




def intro_scene(c):
    """Only the parts of card c, where they sit when the receiver is built (screws pulled out of their holes), and the
    parts around them faint."""
    show, ctx = set(c["items"]), set(c["ctx"]) - set(c["items"])
    for n, it in SCENE.items():
        if n not in show and n not in ctx:
            it.actor.VisibilityOff()
            continue
        it.actor.VisibilityOn()
        tr = vtk.vtkTransform()
        if n in c["pull"] and getattr(it, "axis", None) is not None:
            tr.Translate(*(-it.axis * c["pull"][n]))
        it.actor.SetUserTransform(tr)
        it.actor.GetProperty().SetOpacity(it.base_opacity if n in show else (0.45 if not show else 0.16))
        if it.wire is not None and it.shown != (1.0, 0.0, 0):
            it.mapper.SetInputData(it.pd)
            it.shown = (1.0, 0.0, 0)


def card_box(c):
    """Box of what a card frames: its parts (screws pulled out) or, for a measuring card, its frame items and dimension lines."""
    names = c.get("frame") or c["items"] or c["ctx"]
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for n in names:
        b = np.array(SCENE[n].pd.GetBounds()).reshape(3, 2)
        off = -SCENE[n].axis * c["pull"][n] if n in c["pull"] else np.zeros(3)
        lo, hi = np.minimum(lo, b[:, 0] + off), np.maximum(hi, b[:, 1] + off)
    for dm in c.get("dims", []):
        for k in ("a", "b", "p", "q"):
            lo, hi = np.minimum(lo, dm[k]), np.maximum(hi, dm[k])
    return lo, hi


def card_side(c):
    """The card with its camera on the side that shows the part: the motor with its gearbox from the side of the shaft and the
    plug, as in the seller photo; a fin and a film, thin upright plates, from the face that carries the film."""
    m = None if c.get("dims") or len(c["items"]) != 1 else re.fullmatch(r"(?:H10_fin|film)_(\d\d)", c["items"][0])
    if not c.get("dims") and "gearbox" in c["items"]:
        return dict(c, az=215.0, el=22.0)
    if m:
        fin, film = (vtk_to_numpy(SCENE[k + m.group(1)].pd.GetPoints().GetData()).astype(float) for k in ("H10_fin_", "film_"))
        face = np.linalg.svd(fin - fin.mean(0), full_matrices=False)[2][2]
        face = face * np.sign(face @ (film.mean(0) - fin.mean(0)))
        return dict(c, az=math.degrees(math.atan2(face[1], face[0])) + 30.0)
    return c


def intro_pose(c, u):
    lo, hi = card_box(c)
    ctr = (lo + hi) / 2.0
    r = max(6.0, 0.5 * float(np.linalg.norm(hi - lo)))
    return cam(tuple(ctr), c["az"] + c.get("sweep", 40.0) * (u - 0.5), c["el"], 6.4 * r)


def intro_card(img, c, i, n):
    d = Pen(img)
    x0, y0, x1, pad = CARD_X0, 92, W - 24, 22
    col = KIND_COL.get(c["kind"], (45, 110, 200))
    tw = x1 - x0 - 2 * pad
    ops, y = [], y0 + pad
    ops.append(("chip", y))
    y += 46
    fn = font(28, True)
    for ln in wrap(c["name"], fn, tw, d)[:3]:
        ops.append(("text", (x0 + pad, y), ln, fn, (20, 30, 50, 255)))
        y += 37
    y += 4
    ops.append(("text", (x0 + pad, y), "수량  " + c["count"], font(20, True), (60, 70, 90, 255)))
    y += 36
    ops.append(("text", (x0 + pad, y), "용도", font(18, True), col + (255,)))
    y += 27
    fu = font(21)
    for ln in wrap(c["use"], fu, tw, d)[:4]:
        ops.append(("text", (x0 + pad, y), ln, fu, (25, 30, 40, 255)))
        y += 30
    y += 8
    fs = font(17)
    for lab, key in (("출력", "plate"), ("크기", "size")):
        if c.get(key):
            for ln in wrap(f"{lab}  " + c[key] + (" (설계값)" if key == "size" else ""), fs, tw, d)[:2]:
                ops.append(("text", (x0 + pad, y), ln, fs, (80, 88, 105, 255)))
                y += 24
    if c["photo"]:
        y += 10
        ph = int(max(96, min(150, 590 - pad - 24 - y)))
        ops.append(("photos", y, ph))
        y += ph + 26
    y1 = y + pad - 6
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=(255, 255, 255, 242), outline=col + (255,), width=2)
    for op in ops:
        if op[0] == "chip":
            fk = font(18, True)
            kw = d.textlength(c["kind"], font=fk)
            d.rounded_rectangle((x0 + pad, op[1], x0 + pad + kw + 20, op[1] + 30), 8, fill=col + (255,))
            d.text((x0 + pad + 10, op[1] + 2), c["kind"], font=fk, fill=(255, 255, 255, 255))
            cnt = f"{i + 1} / {n}"
            cw = d.textlength(cnt, font=font(18))
            d.text((x1 - pad - cw, op[1] + 4), cnt, font=font(18), fill=(90, 100, 120, 255))
        elif op[0] == "text":
            d.text(op[1], op[2], font=op[3], fill=op[4])
        else:
            yy, ph = op[1], op[2]
            xs = x0 + pad
            for pth in c["photo"][:2]:
                im = photo(pth, ph)
                d.paste(im, xs, yy)
                wd, hg = im.width / SCALE, im.height / SCALE
                d.rectangle((xs - 1, yy - 1, xs + wd, yy + hg), outline=(200, 205, 215, 255))
                xs += wd + 12
            d.text((x0 + pad, yy + ph + 4), "판매 페이지 사진", font=font(15), fill=(120, 125, 140, 255))
    return img


def text_at(d, xy, txt, fnt, fill):
    """Text whose box (not its baseline) starts at xy."""
    l_, t_, _, _ = d.textbbox((0, 0), txt, font=fnt)
    d.text((xy[0] - l_, xy[1] - t_), txt, font=fnt, fill=fill)


def measure_card(img, c, i, n):
    """The card beside a part to measure (M1..M6): what to measure, numbered like the lines on the part, the print
    plate drawn around it, and what to do when the part is different. The letters get smaller until the card fits above
    the caption."""
    d = Pen(img)
    x0, y0, x1, pad = CARD_X0, 92, W - 24, 20
    col = KIND_COL.get(c["kind"], DIM_COL)
    tw = x1 - x0 - 2 * pad
    ymax = H - 40 - (18 + 32 * 2) - 12

    def layout(sz):
        ops, y = [("chip", y0 + pad)], y0 + pad + 42
        fn = font(sz + 6, True)
        for ln in wrap(c["name"], fn, tw, d)[:2]:
            ops.append(("text", (x0 + pad, y), ln, fn, (20, 30, 50, 255)))
            y += sz + 13
        fh, fb_ = font(sz - 2, True), font(sz)
        for head, lines in (("잴 곳", c["what"]), ("영향 받는 판", [c["aff"]]), ("다르면", [c["fix"]])):
            y += 8
            ops.append(("text", (x0 + pad, y), head, fh, col + (255,)))
            y += sz + 6
            for item in lines:
                for ln in wrap(item, fb_, tw, d):
                    ops.append(("text", (x0 + pad, y), ln, fb_, (25, 30, 40, 255)))
                    y += round(sz * 1.42)
                y += 3
        return ops, y + pad - 8

    for sz in (20, 19, 18, 17, 16):
        ops, y1 = layout(sz)
        if y1 <= ymax:
            break
    d.rounded_rectangle((x0, y0, x1, y1), 14, fill=(255, 255, 255, 242), outline=col + (255,), width=2)
    for op in ops:
        if op[0] == "chip":
            fk = font(18, True)
            kw = d.textlength(c["kind"], font=fk)
            d.rounded_rectangle((x0 + pad, op[1], x0 + pad + kw + 20, op[1] + 30), 8, fill=col + (255,))
            d.text((x0 + pad + 10, op[1] + 2), c["kind"], font=fk, fill=(255, 255, 255, 255))
            cnt = f"{i + 1} / {n}"
            cw = d.textlength(cnt, font=font(18))
            d.text((x1 - pad - cw, op[1] + 4), cnt, font=font(18), fill=(90, 100, 120, 255))
        else:
            d.text(op[1], op[2], font=op[3], fill=op[4])
    return img


def draw_dims(img, c, t):
    """The dimension lines of a measuring card (measure_cards.py) on the picture of the part: thin extension lines from
    the part, the line with an arrow head at each end (outside, pointing in, when the line is short) and its words in a box
    beside the middle of the line, on the side away from the middle of the part."""
    d = Pen(img)
    lo, hi = card_box(dict(c, dims=[]))
    mid_part = np.array(project((lo + hi) / 2.0))
    col = DIM_COL + (255,)
    fl = font(19, True)
    for dm in c["dims"]:
        if t < dm["t0"]:
            continue
        a, b, p, q = (np.array(project(dm[k])) for k in ("a", "b", "p", "q"))
        for s_, e_ in ((a, p), (b, q)):
            v = e_ - s_
            L = float(np.linalg.norm(v))
            if L > 3.0:
                u_ = v / L
                d.line([tuple(s_ + 2.0 * u_), tuple(e_ + 5.0 * u_)], fill=DIM_COL + (210,), width=1)
        v = q - p
        L = float(np.linalg.norm(v))
        u_ = v / L if L > 1e-6 else np.array([1.0, 0.0])
        nrm = np.array([-u_[1], u_[0]])
        ah, aw = 10.0, 4.0
        if L >= 2.4 * ah:
            d.line([tuple(p), tuple(q)], fill=col, width=2)
            heads = ((p, -u_), (q, u_))
        else:
            d.line([tuple(p - 18.0 * u_), tuple(q + 18.0 * u_)], fill=col, width=2)
            heads = ((p, u_), (q, -u_))
        for tip, dr in heads:
            base = tip - dr * ah
            d.polygon([tuple(tip), tuple(base + nrm * aw), tuple(base - nrm * aw)], fill=col)
        txt = dm["t"]
        l_, t_, r_, b_ = d.textbbox((0, 0), txt, font=fl)
        bw, bh = r_ - l_ + 16, b_ - t_ + 10
        m = (p + q) / 2.0
        side = nrm if np.dot(m - mid_part, nrm) >= 0.0 else -nrm
        cx, cy = m + side * (abs(side[0]) * bw / 2.0 + abs(side[1]) * bh / 2.0 + 5.0)
        cx = min(max(cx, bw / 2.0 + 4), W - bw / 2.0 - 4)
        d.rounded_rectangle((cx - bw / 2.0, cy - bh / 2.0, cx + bw / 2.0, cy + bh / 2.0), 6, fill=(255, 255, 255, 240), outline=col, width=2)
        text_at(d, (cx - bw / 2.0 + 8, cy - bh / 2.0 + 5), txt, fl, (130, 10, 60, 255))
    return img


def intro_card_at(step, t):
    cards = INTRO[step["code"]]["cards"]
    ci = max([j for j, c in enumerate(cards) if c["t0"] <= t + 1e-9] or [0])
    c = cards[ci]
    return ci, c, min(1.0, max(0.0, (t - c["t0"]) / max(1e-6, c["t1"] - c["t0"])))
