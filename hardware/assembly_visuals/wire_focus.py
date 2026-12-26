"""The steps that plug electric wires (assembly_play.WIRE_FOCUS) show one wire at a time.  The wire being plugged keeps its colour
and is seen even where a board covers it, round its two ends the picture stays as it is, and all the rest steps back.  The
camera goes to that wire, and one large card says which wire it is, where it goes from and to, and what it is made of."""
import math
import re

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFilter
from vtk.util.numpy_support import vtk_to_numpy

from assembly_play import WIRE_FOCUS, WIRE_HOLD, ease, wire_groups, wires_now
from scene_items import REN, SCENE
from scene_style import H, SCALE, W, WIRE
import web_viewer_notes as NOTES

PALE = (238, 241, 246)        # what the rest of the picture is mixed with ...
PALE_F = 0.62                 # ... and how much of it
SPOT_R, SPOT_EDGE = 74.0, 22.0          # the round places at the two ends of the wire that stay as they are (px of the layout)
UNDER = 0.55                  # how strongly a wire shows through what covers it
HALO = 2.6                    # the white rim round the wire (px of the layout)
GLIDE = 0.55                  # the camera takes this long to the next wire (s)
NEAREST = 185.0               # the camera never comes closer than this (mm)
PX_AT_1MM = (H / 2.0) / math.tan(math.radians(15.0))       # layout px of 1 mm at a distance of 1 mm (view angle 30 deg)
CARD_Y0, CARD_H = 84.0, 74.0  # the card of the wire, under the title
COLOUR_NAME = {"red": "빨강", "black": "검정", "orange": "주황", "yellow": "노랑", "green": "초록", "blue": "파랑", "white": "흰색",
               "purple": "보라", "grey": "회색", "brown": "갈색"}
# the leads of one plug go in together: what the card says for them
PLUGS = {("pw_xh", "pw_xhg"): ("X1", "와고 C(+) · D(−)", "안테나 스위치의 흰 전원 소켓", "XH2.54 2핀 하네스 20 cm"),
         ("pw_usbc", "pw_usbcg"): ("U2", "CM4 보드 USB-C (미리 꽂음)", "빨강은 와고 C, 검정은 와고 D", "ㄱ자 USB-C 전원선 20 cm"),
         ("xp4_0", "xp4_1", "xp4_2", "xp4_3"): ("P4 네 가닥", "모터 와고 4개 (미리 이음)", "왼쪽 벽의 구멍 밖으로", "모터 케이블")}


def base(n):
    return re.sub(r"_(park|loose|tail)$", "", n)


def words_of(step, names):
    """(name, from, to, what it is, colours) of the wire, or of the leads of one plug, for the card."""
    cols = [SCENE[n].wcol for n in names]
    key = tuple(sorted(base(n) for n in names))
    if key in PLUGS:
        lab, a, b, cable = PLUGS[key]
        if key[0] == "pw_xh" and names[0].endswith("_park"):
            b = "다른 끝은 C10에서"
    else:
        lab, a, b, cable = NOTES.WIRES[base(names[0])]
        lab += " " + next((COLOUR_NAME[k] for k, v in WIRE.items() if v == cols[0] and k in COLOUR_NAME), "")
        back = any(op[0] == "grow_back" and op[1] in names for op in step["ops"])
        if names[0].endswith("_park"):
            b = "다른 끝은 C10에서" if base(names[0]).startswith("dup_sp") else "왼쪽 벽의 구멍 밖으로"
        elif back:                                          # plugged at the other end on the desk
            a, b = (b, a) if base(names[0]).startswith("dup_") else (b, a)
            a += " (미리 꽂음)"
    cable = cable.split(". ")[0].split(", '")[0]
    return lab.strip(), a, b, cable if len(cable) <= 34 else cable[:33] + "…", cols


def curve_of(n):
    return np.asarray(SCENE[n].curve, float)


def room(y_top):
    """The part of the picture that is free for the wire: under its card, over the notes (layout px)."""
    return 70.0, CARD_Y0 + CARD_H + 44.0, W - 70.0, y_top - 26.0


def view_of(step, names, view, y_top, place):
    """(position, focal point) of the camera for this wire: the direction of the step's own view, so near that the wire fills
    the free part of the picture.  place: where a point of the head stands now."""
    pos, foc = (np.asarray(v, float) for v in view)
    back = pos - foc
    far = np.linalg.norm(back)
    back /= far
    right = np.cross((0.0, 0.0, 1.0), back)
    right /= np.linalg.norm(right)
    up = np.cross(back, right)
    pts = np.concatenate([[place(q, n) for q in curve_of(n)] for n in names])
    u, v = pts @ right, pts @ up
    mid = pts.mean(axis=0)
    mid = mid + right * ((u.min() + u.max()) / 2.0 - mid @ right) + up * ((v.min() + v.max()) / 2.0 - mid @ up)
    x0, y0, x1, y1 = room(y_top)
    d = PX_AT_1MM * max((np.ptp(u) + 14.0) / (x1 - x0), (np.ptp(v) + 14.0) / (y1 - y0))
    d = min(max(d, NEAREST), max(far, NEAREST))
    first = place(curve_of(names[0])[0], names[0])
    for way, px in ((right, x1 - x0), (up, y1 - y0)):       # a wire too long for the picture: its first end stays in it
        half, off = px * d / PX_AT_1MM / 2.0 - 12.0, (first - mid) @ way
        mid = mid + way * (off - float(np.clip(off, -half, half)))
    return mid + back * d, mid


def camera(step, t, view, wc, y_top, place):
    """(view, window centre) at time t: the step's own before its first wire and after its last one, else that of the wire
    being plugged; it glides from one to the next."""
    groups = wire_groups(step)
    if step["code"] not in WIRE_FOCUS or not groups or t < groups[0][0]:
        return view, wc
    x0, y0, x1, y1 = room(y_top)
    mine = np.array([1.0 - (x0 + x1) / W, (y0 + y1) / H - 1.0])
    key = ("_wviews", round(float(y_top)))
    if key not in step:
        step[key] = [(np.asarray(view[0], float), np.asarray(view[1], float), np.asarray(wc, float))] + \
            [(*view_of(step, g[2], view, y_top, place), mine) for g in groups]
    stops = step[key]
    end = groups[-1][1] + WIRE_HOLD
    i = sum(g[0] <= t for g in groups)
    if t >= end:
        a, b, f = stops[-1], stops[0], ease((t - end) / GLIDE)
    else:
        a, b, f = stops[i - 1], stops[i], ease((t - groups[i - 1][0]) / GLIDE)
    pos, foc, w = ((1.0 - f) * p + f * q for p, q in zip(a, b))
    return (pos, foc), w


# ------------------------------------------------------------------ the picture

SHAPE = []                    # the second window: the wire alone, white on black, and its depth


def shape_window():
    if not SHAPE:
        ren, rw = vtk.vtkRenderer(), vtk.vtkRenderWindow()
        rw.SetOffScreenRendering(1)
        rw.SetMultiSamples(0)
        rw.SetSize(round(W * SCALE), round(H * SCALE))
        ren.SetBackground(0.0, 0.0, 0.0)
        rw.AddRenderer(ren)
        SHAPE.extend((ren, rw))
    return SHAPE


def depth(rw):
    w, h = rw.GetSize()
    z = vtk.vtkFloatArray()
    rw.GetZbufferData(0, 0, w - 1, h - 1, z)
    return vtk_to_numpy(z).reshape(h, w)[::-1]


def wire_shape(names):
    """Depth of the wires alone, seen by the camera of the scene (1 = nothing there)."""
    ren, rw = shape_window()
    ren.RemoveAllViewProps()
    for n in names:
        m, a = vtk.vtkPolyDataMapper(), vtk.vtkActor()
        m.SetInputData(SCENE[n].mapper.GetInput())
        m.ScalarVisibilityOff()
        a.SetMapper(m)
        a.GetProperty().LightingOff()
        a.SetUserTransform(SCENE[n].actor.GetUserTransform())
        ren.AddActor(a)
    ren.SetActiveCamera(REN.GetActiveCamera())
    rw.Render()
    return depth(rw)


def step_back(img, step, t, main, ends):
    """The picture with everything but the wire being plugged stepping back.  main: the window the picture came from (it still
    holds its depth); ends: where the two ends of the wire are (layout px)."""
    now = wires_now(step, t)
    if step["code"] not in WIRE_FOCUS or not now:
        return img
    zs = depth(main)
    zw = wire_shape(now)
    there = zw < 1.0
    seen = there & (zw <= zs + 4e-4)
    pale = Image.blend(img, Image.new("RGB", img.size, PALE), PALE_F)
    k = 4                                                    # the round places: drawn small, their soft edge too
    small = Image.new("L", (img.width // k, img.height // k), 0)
    d = ImageDraw.Draw(small)
    for x, y in ends:
        r = SPOT_R * SCALE / k
        x, y = x * SCALE / k, y * SCALE / k
        d.ellipse((x - r, y - r, x + r, y + r), fill=235)
    out = Image.composite(img, pale, small.filter(ImageFilter.GaussianBlur(SPOT_EDGE * SCALE / k / 2.0)).resize(img.size, Image.BILINEAR))
    shape = Image.fromarray((there * 255).astype(np.uint8))
    rim = shape.filter(ImageFilter.MaxFilter(2 * round(HALO * SCALE) + 1))
    out = Image.composite(Image.new("RGB", img.size, (255, 255, 255)), out, rim.point(lambda v: v * 200 // 255))
    col = SCENE[sorted(now)[0]].wcol
    under = Image.blend(out, Image.new("RGB", img.size, tuple(round(255 * c) for c in col)), UNDER)
    out = Image.composite(under, out, shape)
    return Image.composite(img, out, Image.fromarray((seen * 255).astype(np.uint8)))


# ------------------------------------------------------------------ the words

def ends_at(step, t, project, place, risen):
    """[(text, (x, y))] of the ends of the wire being plugged, on the picture: the end that is plugged now comes last.  A wire
    that still stands up at its other end has one.  risen(name, last end?): how far that end is lifted now (mm)."""
    names = sorted(wires_now(step, t) or ())
    if step["code"] not in WIRE_FOCUS or not names:         # the other wires (antenna cables, P2, P3 ...) have no card of words
        return []
    _, a, b, _, _ = words_of(step, names)
    pts = [np.mean([place(curve_of(n)[k] + [0.0, 0.0, risen(n, k == -1)], n) for n in names], axis=0) for k in (0, -1)]
    if names[0].endswith("_park"):
        return [(a, project(pts[0]))]
    if any(op[0] == "grow_back" and op[1] in names for op in step["ops"]):
        return [(a, project(pts[1])), (b, project(pts[0]))]
    return [(a, project(pts[0])), (b, project(pts[1]))]


def draw_card(d, font, step, t):
    """The one large card under the title: which wire goes in now, from where to where, and which of how many it is."""
    groups = wire_groups(step)
    i = sum(g[0] <= t for g in groups) - 1
    lab, a, b, cable, cols = words_of(step, sorted(groups[i][2]))
    fs, fb, fm = font(16, True), font(25, True), font(17)
    head = f"지금 잇는 선 {i + 1} / {len(groups)}"
    y = CARD_Y0
    wh = d.textlength(head, font=fs)
    line = f"{a}  →  {b}"
    top = wh + 20 + 14 + 30 * len(cols) + 8 + d.textlength(lab, font=fb) + 18 + d.textlength(cable, font=fm)
    wd = max(top, d.textlength(line, font=fb)) + 32
    d.rounded_rectangle((24, y, 24 + wd, y + CARD_H), 12, fill=(255, 255, 255, 244), outline=(205, 120, 20, 255), width=3)
    d.rounded_rectangle((34, y + 8, 34 + wh + 20, y + 34), 7, fill=(205, 120, 20, 255))
    d.text((44, y + 9), head, font=fs, fill=(255, 255, 255, 255))
    x = 34 + wh + 34
    for c in cols:
        d.rounded_rectangle((x, y + 12, x + 26, y + 30), 5, fill=tuple(round(255 * v) for v in c) + (255,), outline=(50, 50, 50, 255), width=1)
        x += 30
    d.text((x + 6, y + 3), lab, font=fb, fill=(20, 30, 50, 255))
    d.text((x + 24 + d.textlength(lab, font=fb), y + 10), cable, font=fm, fill=(95, 100, 115, 255))
    d.text((38, y + 36), line, font=fb, fill=(150, 70, 0, 255))
    # one square for every wire of the step, in its colour: those that are in are filled
    n = len(groups)
    x, sq = W - 30.0 - 22.0 * n, 16.0
    for j, g in enumerate(groups):
        c = tuple(round(255 * v) for v in SCENE[g[2][0]].wcol)
        grown = 4.0 if j == i else 0.0
        d.rounded_rectangle((x - grown, y - grown, x + sq + grown, y + sq + grown), 4, fill=c + (255,) if j <= i else (255, 255, 255, 200),
                            outline=(205, 120, 20, 255) if j == i else (110, 115, 125, 255), width=3 if j == i else 1)
        x += 22.0


def draw_ends(d, font, ends, avoid, y_top):
    """A ring on each end of the wire and its name beside it, clear of each other and of the card."""
    f = font(20, True)
    left = min(range(len(ends)), key=lambda k: ends[k][1][0]) if len(ends) > 1 else (0 if ends[0][1][0] < W / 2 else -1)
    taken = list(avoid) + [(x - 20, y - 20, x + 20, y + 20) for _, (x, y) in ends]
    for k, (s, (x, y)) in enumerate(ends):
        r = 17.0
        d.d.ellipse([SCALE * v for v in (x - r, y - r, x + r, y + r)], outline=(255, 255, 255, 255), width=round(6 * SCALE))
        d.d.ellipse([SCALE * v for v in (x - r, y - r, x + r, y + r)], outline=(225, 110, 0, 255), width=round(3.2 * SCALE))
        lw = d.textlength(s, font=f) + 18
        spots = [(q, y + dy) for dy in (-46, 18, -84, 56, -122, 94, 132) for q in ((x - 30 - lw, x + 30) if k == left else (x + 30, x - 30 - lw))]
        spots = [(min(max(8.0, u), W - 8.0 - lw), v) for u, v in spots]
        free = [(u, v) for u, v in spots if 166.0 <= v and v + 30 <= y_top - 6
                and not any(u < b[2] and u + lw > b[0] and v < b[3] and v + 30 > b[1] for b in taken)]
        u, v = (free or spots)[0]
        taken.append((u, v, u + lw, v + 30))
        d.line((x + (r if u > x else -r) * 0.8, y + (r if v > y else -r) * 0.6, u if u > x else u + lw, v + 15), fill=(225, 110, 0, 255), width=2)
        d.rounded_rectangle((u, v, u + lw, v + 30), 7, fill=(255, 244, 222, 250), outline=(225, 110, 0, 255), width=2)
        d.text((u + 9, v + 1), s, font=f, fill=(60, 30, 0, 255))
