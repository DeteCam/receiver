"""Pictures of the connectors from straight above, every pin with the wire that goes on it (hardware/images/꽂는_자리_*.jpg).

The parts are the ones drawn for the film; the wires are read from the tables of hardware/배선표.md (2.1 to 2.5 and 4.1), so
nothing is written twice.  In every picture the front of the receiver (the side of the room) is at the bottom.

    xvfb-run -a python make_connector_cards.py
"""
import os
import re

import numpy as np
from PIL import ImageDraw

import make_assembly_video as M
import assembly_overlay as O
import printed_parts as P
import web_viewer_notes as NOTES
from assembly_overlay import SCALE, project
from parts_common import ADXL_PINS, TMC_ROW1, TMC_ROW2, adxl_pin, pico_pin, sp_pin, tmc_pin
from parts_power import PD_SCREWS, wago_port
from power_cable import GAP, JOIN
from scene_items import REN, SCENE
from scene_style import WIRE
from wire_focus import COLOUR_NAME

HERE = os.path.dirname(os.path.abspath(__file__))
DOC, OUT = os.path.join(HERE, "..", "배선표.md"), os.path.join(HERE, "..", "images")
INK, GREY, EDGE = (24, 30, 44), (108, 116, 132), (190, 96, 20)
ITEM = {v[0]: k for k, v in NOTES.WIRES.items()}                # the wire's name in the tables -> its name in the scene
NAMED = {c: tuple(int(255 * x) for x in WIRE[k]) for k, c in COLOUR_NAME.items() if k in WIRE}


def font(size, bold=False):
    return O.font(size / SCALE, bold)


def table(head):
    """The rows of the first table under a heading of the wiring document that starts with head."""
    text = open(DOC, encoding="utf-8").read().split(f"\n### {head} ", 1)[1].split("\n#", 1)[0]
    rows = [[c.strip().strip("*") for c in ln.strip().strip("|").split("|")] for ln in text.splitlines() if ln.startswith("|")]
    return rows[2:]


def colour(wire):
    """(name, RGB) of a wire of the tables, from the wires of the film."""
    c = SCENE[ITEM[wire]].wcol
    return next(COLOUR_NAME[k] for k, v in WIRE.items() if v == c and k in COLOUR_NAME), tuple(int(255 * x) for x in c)


def shot(names, centre, mm):
    """The named parts from straight above, mm across the picture; gives the picture and the drawing pen on it."""
    for n, it in SCENE.items():
        it.actor.SetVisibility(1 if n in names else 0)
    c = REN.GetActiveCamera()
    M.window()
    far = mm * 9.0 / 16.0 / 2.0 / np.tan(np.radians(2.0))
    c.SetFocalPoint(*map(float, centre))
    c.SetPosition(float(centre[0]), float(centre[1]), float(centre[2]) + far)
    c.SetViewUp(-1, 0, 0)
    c.SetViewAngle(4.0)
    c.SetWindowCenter(0, 0)
    REN.ResetCameraClippingRange()
    img = M.grab(True).convert("RGB")
    return img, ImageDraw.Draw(img)


def at(p):
    x, y = project(p)
    return x * SCALE, y * SCALE


def chip(d, x, y, rgb, s=22):
    d.rounded_rectangle([x, y, x + s, y + s], 5, fill=rgb, outline=(70, 76, 90), width=2)


def head(d, title, sub):
    f, g = font(40, True), font(25)
    w = max(d.textlength(title, font=f), d.textlength(sub, font=g))
    d.rounded_rectangle([28, 22, 28 + w + 44, 128], 14, fill=(255, 255, 255), outline=(28, 60, 130), width=3)
    d.text((50, 30), title, font=f, fill=INK)
    d.text((50, 86), sub, font=g, fill=GREY)


def stack(d, x, y, lines, rgb, width):
    """A column of short lines under one another, centred on x, with the colour of the wire at its top."""
    f = font(23, True)
    h = 34 + 29 * len(lines) + 8
    d.rounded_rectangle([x - width / 2, y, x + width / 2, y + h], 8, fill=(255, 255, 255), outline=EDGE, width=2)
    d.rounded_rectangle([x - width / 2 + 6, y + 7, x + width / 2 - 6, y + 29], 5, fill=rgb, outline=(70, 76, 90), width=2)
    for i, s in enumerate(lines):
        d.text((x, y + 48 + 29 * i), s, font=f if i < 2 else font(20), fill=INK, anchor="mm")
    return h


def side(d, p, x, y, text, rgb, left, strong=True):
    """One line of text beside a pin at p, its box starting (or ending, when left) at x, and the line to the pin."""
    f = font(28, strong)
    w = d.textlength(text, font=f) + (46 if rgb else 24)
    x0 = x - w if left else x
    if rgb:
        d.line([p, (x, y)], fill=EDGE, width=3)
        d.ellipse([p[0] - 11, p[1] - 11, p[0] + 11, p[1] + 11], outline=EDGE, width=4)
    d.rounded_rectangle([x0, y - 23, x0 + w, y + 23], 9, fill=(255, 255, 255), outline=EDGE if rgb else (200, 204, 214), width=2)
    if rgb:
        chip(d, x0 + 11, y - 11, rgb)
    d.text((x0 + (40 if rgb else 12), y), text, font=f if rgb else font(24), fill=INK if rgb else GREY, anchor="lm")


def pico():
    pins = {}
    for w, pin, name, to, place in table("2.1"):
        pins[int(pin)] = (w, ["스위치"] + place.split())
    for w, pin, name, to, _ in table("2.2"):
        pins[int(pin)] = (w, ["드라이버", re.sub(r"\(.*", "", to)])
    for w, pin, name, to in table("2.3"):
        pins[int(pin)] = (w, ["드라이버", "+ 센서"] if int(pin) in pins else ["센서", to])
    img, d = shot(["pico", "pico_pins"], (48.5, 30.5, pico_pin(1)[2]), 55.0)
    head(d, "Pico: 핀이 위로 오게 뒤집힌 모습", "상자에서 내려다본 그림. 아래가 상자 앞(방 쪽), 왼쪽이 USB 단자. 이름이 없는 핀은 비워 둔다")
    for n in range(1, 41):
        x, y = at(pico_pin(n))
        up = n <= 20
        d.text((x, y + (-62 if up else 62)), str(n), font=font(26, n in pins), fill=INK if n in pins else GREY, anchor="mm")
        if n in pins:
            w, to = pins[n]
            cn, rgb = colour(w)
            d.ellipse([x - 17, y - 17, x + 17, y + 17], outline=EDGE, width=5)
            h = 34 + 29 * (2 + len(to)) + 8
            y0 = y + 40 if up else y - 40 - h
            d.line([(x, y + (17 if up else -17)), (x, y0 if up else y0 + h)], fill=EDGE, width=3)
            stack(d, x, y0, [w, cn] + to, rgb, 84)
    return "Pico", img


def switch():
    by = {place: w for w, pin, name, to, place in table("2.1")}
    img, d = shot(["sp16t", "sp16t_sma", "sp_pins"], (sp_pin(4, "L")[0] - 1.3, sp_pin(4, "L")[1] + 1.3, sp_pin(1, "L")[2]), 33.0)
    head(d, "안테나 스위치: 제어 헤더 8줄 × 2", "상자에서 내려다본 그림. 아래가 상자 앞(방 쪽)이고 왼쪽 열, 위가 오른쪽 열. 왼쪽 끝이 1줄")
    for row, left, right in table("4.1"):
        for s, name, sg in (("L", left, 1), ("R", right, -1)):
            x, y = at(sp_pin(int(row), s))
            w = by.get(f"{row}줄 {'왼쪽' if s == 'L' else '오른쪽'}")
            y0 = y + sg * 60
            if w:
                cn, rgb = colour(w)
                pin = re.search(r"\d+번", NOTES.WIRES[ITEM[w]][1]).group(0)
                h = 34 + 29 * 5 + 8
                d.line([(x, y + sg * 17), (x, y0)], fill=EDGE, width=3)
                d.ellipse([x - 17, y - 17, x + 17, y + 17], outline=EDGE, width=5)
                stack(d, x, y0 if sg > 0 else y0 - h, [w, cn, name, "Pico", pin], rgb, 128)
            else:
                shut = "막음" in name
                t = ["막음", name.split("(")[0]] if shut else ["비움"] if "비어" in name else ["비움", name]
                d.rounded_rectangle([x - 56, y0 - (0 if sg > 0 else 34 * len(t) + 8), x + 56, y0 + (34 * len(t) + 8 if sg > 0 else 0)], 8,
                                    fill=(255, 226, 222) if shut else (244, 245, 248), outline=(200, 60, 50) if shut else (200, 204, 214), width=2)
                for i, s_ in enumerate(t):
                    d.text((x, (y0 if sg > 0 else y0 - 34 * len(t) - 8) + 22 + 34 * i), s_, font=font(23, shut), fill=(170, 40, 30) if shut else GREY,
                           anchor="mm")
        x, _ = at(sp_pin(int(row), "L"))
        d.text((x, 172), f"{row}줄", font=font(30, True), fill=(28, 60, 130), anchor="mm")
    return "안테나_스위치", img


def driver():
    to = {}
    for w, pin, name, pn, _ in table("2.2"):
        to["GND_L" if "VDD 옆" in pn else pn] = (w, f"Pico {pin}번")
    for g, v, w, c, end in table("2.4"):
        if "TMC2209" in end:
            to["GND_M" if "VM 옆" in end else "VM"] = (w, f"와고 {g}")
    for w, pn, c, _ in table("2.5"):
        to[pn] = (w, f"모터 와고 {pn}")
    img, d = shot(["tmc", "tmc_pins"], ((tmc_pin("EN")[0] + tmc_pin("DIR")[0]) / 2.0, 66.0, tmc_pin("EN")[2]), 46.0)
    head(d, "모터 드라이버(TMC2209)", "상자에서 내려다본 그림. 아래가 상자 앞(방 쪽), 오른쪽이 상자 오른쪽 벽")
    for r, left in ((TMC_ROW2, True), (TMC_ROW1, False)):
        for pn in r:
            p = at(tmc_pin(pn))
            nm = {"GND_L": "GND (VDD 옆)", "GND_M": "GND (VM 옆)"}.get(pn, pn)
            x = p[0] + (-150 if left else 150)
            if pn in to:
                w, end = to[pn]
                cn, rgb = colour(w)
                side(d, p, x, p[1], f"{nm}: {w} {cn}, {end}", rgb, left)
            else:
                side(d, p, x, p[1], f"{nm}: 비움", None, left)
    return "모터_드라이버", img


def tilt():
    to = {pn: (w, pin) for w, pin, name, pn in table("2.3")}
    img, d = shot(["adxl", "adxl_pins"], (15.0, 57.0, adxl_pin("SDA")[2]), 46.0)
    head(d, "기울기 센서(ADXL345)", "상자에서 내려다본 그림. 아래가 상자 앞(방 쪽)")
    for pn in ADXL_PINS:
        p = at(adxl_pin(pn))
        if pn in to:
            w, pin = to[pn]
            cn, rgb = colour(w)
            side(d, p, p[0] - 150, p[1], f"{pn}: {w} {cn}, Pico {pin}번" + (" (Y 갈래)" if w == "D14" else ""), rgb, True)
        else:
            side(d, p, p[0] - 150, p[1], f"{pn}: 비움", None, True)
    return "기울기_센서", img


def box(d, x, y, title, rows, aim, right=False):
    """The wires of one lever connector: a title, one line for every wire, and a line from the box to the connector at aim."""
    f, g = font(30, True), font(26)
    w = max([d.textlength(title, font=f)] + [38 + d.textlength(t, font=g) for t, _ in rows]) + 36
    h = 58 + 38 * len(rows) + 8
    d.line([(x if right else x + w, y + h / 2), aim], fill=EDGE, width=4)
    d.ellipse([aim[0] - 9, aim[1] - 9, aim[0] + 9, aim[1] + 9], fill=EDGE)
    d.rounded_rectangle([x, y, x + w, y + h], 12, fill=(255, 255, 255), outline=EDGE, width=3)
    d.text((x + 18, y + 30), title, font=f, fill=INK, anchor="lm")
    for i, (t, rgb) in enumerate(rows):
        yy = y + 76 + 38 * i
        if rgb:
            chip(d, x + 18, yy - 11, rgb)
        d.text((x + (50 if rgb else 18), yy), t, font=g, fill=INK, anchor="lm")


def lists():
    """Lever connector -> (voltage, its lines), from table 2.4."""
    out = {}
    for g, v, w, c, end in table("2.4"):
        end = end.split(". ")[0].replace("TMC2209", "모터 드라이버").replace("SP16T", "안테나 스위치")
        name = w if c in w or "P1" in w else f"{w} {c}"
        out.setdefault(g, (v, []))[1].append((f"{name}: {end}", NAMED.get(c)))
    return out


def power():
    to = lists()
    img, d = shot(["wago_A", "wago_B", "wago_C", "wago_D", "buck", "buck_in", "buck_in_g", "buck_out", "buck_out_g", "cap", "cap_stripe", "pw_cap", "pw_capg"],
                  (-19.0, 26.0, wago_port("A", 0)[2]), 200.0)
    head(d, "와고 A ~ D와 벅", "상자에서 내려다본 그림. 아래가 상자 앞(방 쪽). 콘덴서 말고는 어느 구멍이나 된다")
    for i, w in enumerate("ABC"):
        v, rows = to[w]
        p = at(wago_port(w, 2) - [0, P.WAGO_D / 2.0, 0])
        box(d, 40, 190 + 290 * i, f"와고 {w}  {v}", rows, p)
    v, rows = to["D"]
    box(d, 1330, 740, f"와고 D  {v}", rows, at(wago_port("D", 2) + [0, P.WAGO_D / 2.0, 0]), True)
    box(d, 1330, 260, "벅에 달린 선", [("빨강: 입력+ (15 V), 와고 A", NAMED["빨강"]), ("검정(입력 쪽): 와고 B", NAMED["검정"]),
                                 ("노랑: 출력+ (5 V), 와고 C", NAMED["노랑"]), ("검정(출력 쪽): 와고 D", NAMED["검정"])],
        at(SCENE["buck_out_g"].curve[0]), True)
    return "와고_A_B_C_D와_벅", img


def base():
    to = lists()
    img, d = shot(["pdtrig", "dip", "usbc_cable"], (62.0, -36.0, PD_SCREWS[0][2]), 128.0)
    head(d, "PD 트리거와 와고 E · F", "받침에서 내려다본 그림. 아래가 받침 앞(방 쪽)")
    ends = {w: end for g, v, w, c, end in table("2.4") if g in "AB"}
    for w, g, p, sg in (("P2", "A", PD_SCREWS[1], "+"), ("P3", "B", PD_SCREWS[0], "−")):
        cn, rgb = colour(w)
        q = at(p)
        side(d, q, 700, q[1] + (90 if sg == "+" else -90), f"{ends[w]}: {w} {cn}, 와고 {g}", rgb, True)
    for w, s, y in (("F", -1.0, 640), ("E", 1.0, 700)):
        v, rows = to[w]
        m = at([JOIN[0], JOIN[1] + s * (GAP / 2.0 + P.WAGO_D / 2.0), PD_SCREWS[0][2]])
        box(d, 40 if w == "F" else 1240, y + 60, f"와고 {w}  {v}", rows, m, w == "E")
    return "PD_트리거와_와고_E_F", img


CARDS = [pico, switch, driver, tilt, power, base]


def main():
    M.prepare()
    for card in CARDS:
        name, img = card()
        path = os.path.join(OUT, f"꽂는_자리_{name}.jpg")
        img.save(path, quality=88, subsampling=0, optimize=True)
        print(os.path.relpath(path, HERE), os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()
