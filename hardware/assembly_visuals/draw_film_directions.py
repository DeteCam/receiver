"""Which way the film antennas go on the fins, on one picture: the three kinds of fins as they lie on the table (step B1), two wrong
ones, and the numbers of the elements seen from above.  Drawn from the 3D model (fin_table.py), design values.
xvfb-run -a -s "-screen 0 1600x1200x24" python3 hardware/assembly_visuals/draw_film_directions.py
->  hardware/images/필름_안테나_붙이는_방향.png"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

import make_assembly_video as V
from fin_table import BAD_EAR, BAD_FACE, KINDS
from scene_build import build
from scene_items import REN, SCENE
from scene_style import FONT_B, FONT_R, HERE

OUT = os.path.join(HERE, "..", "images", "필름_안테나_붙이는_방향.png")
W, H = 2000, 1530
INK, GREY, LINE = (28, 34, 48), (90, 98, 112), (196, 204, 216)
GREEN, RED, BLUE, ORANGE = (20, 128, 60), (200, 30, 30), (30, 84, 170), (196, 104, 10)
FINE = 2                                                    # the 3D pictures are drawn this much larger and made smaller


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size, index=1)


def model(names, centre, size, scale):
    """The items with these names seen straight from above: centre (x, y) in mm, size in pixels, scale in pixels per mm."""
    for n, it in SCENE.items():
        it.actor.SetVisibility(n in names)
    w, h = size[0] * FINE, size[1] * FINE
    V.SIZE[:] = w, h
    V.window().SetSize(w, h)
    REN.GradientBackgroundOff()
    REN.SetBackground(0.80, 0.85, 0.91)
    c = REN.GetActiveCamera()
    c.ParallelProjectionOn()
    c.SetParallelScale(size[1] / 2.0 / scale)
    c.SetFocalPoint(centre[0], centre[1], 0.0)
    c.SetPosition(centre[0], centre[1], 400.0)
    c.SetViewUp(0.0, 1.0, 0.0)
    REN.ResetCameraClippingRange()
    darker = [round(255.0 * (i / 255.0) ** 1.4) for i in range(256)]              # the lamp right over the film makes its black look grey
    return V.grab().resize(size, Image.LANCZOS).convert("RGB").point(darker * 3)


def label(d, text, at, box, size=25, colour=INK):
    """A name (box: its left and middle) with a line to the point it means."""
    f = font(size, True)
    w = d.textlength(text, font=f)
    x, y = box
    end = (x - 8 if at[0] < x else x + w + 8 if at[0] > x + w else x + w / 2.0, y)
    d.line([end, at], fill=colour, width=3)
    d.ellipse((at[0] - 6, at[1] - 6, at[0] + 6, at[1] + 6), fill=colour, outline="white", width=2)
    d.rounded_rectangle((x - 9, y - size * 0.74, x + w + 9, y + size * 0.74), 8, fill="white", outline=colour, width=2)
    d.text((x, y), text, font=f, fill=colour, anchor="lm")


def card(img, box, head, colour, foot):
    """The frame of one part of the picture, returns the box of what is between its two lines of text."""
    d, (x0, y0, x1, y1) = ImageDraw.Draw(img), box
    d.rounded_rectangle(box, 18, fill="white", outline=colour, width=4)
    d.text((x0 + 24, y0 + 36), head, font=font(32, True), fill=colour, anchor="lm")
    if foot:
        d.text(((x0 + x1) / 2.0, y1 - 31), foot, font=font(26, True), fill=INK, anchor="mm")
    return x0 + 4, y0 + 70, x1 - 4, y1 - 60


def fin_card(img, box, head, colour, foot, names, centre, scale, labels):
    x0, y0, x1, y1 = card(img, box, head, colour, foot)
    img.paste(model(names, centre, (x1 - x0, y1 - y0), scale), (x0, y0))
    d = ImageDraw.Draw(img)

    def px(p):
        return (x0 + x1) / 2.0 + (p[0] - centre[0]) * scale, (y0 + y1) / 2.0 - (p[1] - centre[1]) * scale
    for text, at, where, col in labels:
        label(d, text, px(at), px(where), colour=col)


def ring_card(img, box):
    x0, y0, x1, y1 = card(img, box, "꽂는 자리: 머리를 위에서 본 그림", BLUE, "")
    d, (cx, cy), r = ImageDraw.Draw(img), (x0 + 270, (y0 + y1) / 2.0 + 2), 158
    d.ellipse((cx - r - 40, cy - r - 40, cx + r + 40, cy + r + 40), fill=(238, 242, 248), outline=LINE, width=3)
    for k in range(16):                                     # +x of the CAD (the room) is down in the picture, +y to the right
        a = math.radians(22.5 * k)
        x, y, up = cx + r * math.sin(a), cy + r * math.cos(a), k % 2 == 0
        d.ellipse((x - 26, y - 26, x + 26, y + 26), fill=BLUE if up else "white", outline=BLUE if up else ORANGE, width=5)
        d.text((x, y - 1), str(k), font=font(27, True), fill="white" if up else ORANGE, anchor="mm")
    d.rounded_rectangle((cx - 34, cy - 22, cx + 34, cy + 22), 6, fill=GREEN)
    d.text((cx, cy - 1), "16", font=font(27, True), fill="white", anchor="mm")
    d.text((cx, cy - 86), "뒤(벽 쪽)", font=font(23), fill=GREY, anchor="mm")
    d.text((cx, cy + 66), "앞(방 쪽)", font=font(25, True), fill=RED, anchor="mm")
    d.line((cx, cy + 82, cx, cy + 112), fill=RED, width=7)
    d.polygon([(cx - 13, cy + 106), (cx + 13, cy + 106), (cx, cy + 126)], fill=RED)
    x, y = cx + r + 78, y0 + 42
    for mark, head, text in ((BLUE, "위 판: 짝수 0, 2, 4 … 14", "위 날개 8장"), (ORANGE, "아래 판: 홀수 1, 3, 5 … 15", "아래 날개 8장"),
                             (GREEN, "가운데 띠: 16", "가운데 날개 1장, 필름 면이 앞으로")):
        d.ellipse((x, y - 13, x + 26, y + 13), fill="white" if mark == ORANGE else mark, outline=mark, width=5)
        d.text((x + 40, y), head, font=font(28, True), fill=mark, anchor="lm")
        d.text((x + 40, y + 36), text, font=font(25), fill=INK, anchor="lm")
        y += 88
    d.line((x, y - 22, x1 - 24, y - 22), fill=LINE, width=3)
    for t in ("위 · 아래 날개를 판에 꽂을 때", "· 필름 면이 위로", "· 귀가 바깥쪽으로, 판 윗면에 닿게", "· 케이블은 판 위로, 고리 안쪽으로"):
        d.text((x, y + 12), t, font=font(26, t[0] != "·"), fill=INK, anchor="lm")
        y += 39


def draw():
    img = Image.new("RGB", (W, H), (246, 248, 251))
    d = ImageDraw.Draw(img)
    d.text((40, 58), "필름 안테나 붙이는 방향", font=font(54, True), fill=INK, anchor="lm")
    d.text((W - 40, 64), "구멍 난 끝을 아래로 놓고 내려다본 모습", font=font(28), fill=GREY, anchor="rm")
    x = 40
    for i, t in enumerate(("매끈한 면(출력할 때 맨 위)에 붙이기", "글자가 보이게 붙이기", "케이블은 귀가 없는 쪽으로 빼기")):
        f, t = font(31, True), f"{i + 1}. {t}"
        w = d.textlength(t, font=f)
        d.rounded_rectangle((x, 108, x + w + 44, 168), 30, fill=GREEN)
        d.text((x + 22, 137), t, font=f, fill="white", anchor="lm")
        x += w + 64
    top, mid, low = 192, 868, 1470
    shown = {n: [f"prop_{w}_{n}" for w in ("fin", "film")] for n in KINDS}
    u, lo, m = (KINDS[n][1] for n in ("up", "lo", "mid"))
    fin_card(img, (40, top, 670, mid), "위 날개 8장", BLUE, "귀는 오른쪽, 케이블은 왼쪽, 글자는 위쪽", shown["up"], (u - 9.0, -3.0), 9.4,
             [("글자", (u + 2.0, 12.0), (u + 13.0, 17.0), INK), ("귀", (u + 8.6, 0.8), (u + 14.0, 5.0), INK), ("구멍", (u, -26.0), (u + 11.0, -22.5), INK),
              ("매끈한 면", (u - 5.6, 14.5), (u - 40.0, 22.0), INK), ("케이블", (u - 13.0, -8.0), (u - 40.0, -25.0), GREEN)])
    fin_card(img, (685, top, 1315, mid), "아래 날개 8장", ORANGE, "귀는 왼쪽, 케이블은 오른쪽, 글자는 아래쪽", shown["lo"], (lo + 9.0, -3.0), 9.4,
             [("글자", (lo - 2.0, -12.0), (lo - 22.5, -8.0), INK), ("귀", (lo - 8.6, 0.8), (lo - 19.0, 5.0), INK), ("구멍", (lo, -26.0), (lo + 11.0, -22.5), INK),
              ("잘린 모서리", (lo - 6.8, -29.0), (lo - 22.4, -29.0), ORANGE), ("매끈한 면", (lo + 5.6, 14.5), (lo + 26.0, 22.0), INK),
              ("케이블", (lo + 13.0, -8.0), (lo + 29.0, -25.0), GREEN)])
    fin_card(img, (1330, top, 1960, mid), "가운데 날개 1장", GREEN, "귀는 오른쪽, 케이블은 왼쪽, 글자는 위쪽", shown["mid"], (m - 9.0, -3.0), 9.4,
             [("글자", (m + 2.0, 12.0), (m + 13.0, 17.0), INK), ("귀", (m + 8.2, 0.3), (m + 14.0, 5.0), INK), ("구멍", (m, -24.0), (m + 11.0, -20.5), INK),
              ("매끈한 면", (m - 5.6, 14.5), (m - 40.0, 22.0), INK), ("케이블", (m - 13.0, -8.0), (m - 40.0, -25.0), GREEN)])
    fin_card(img, (40, mid + 18, 500, low), "틀림: 케이블이 귀 쪽", RED, "붙이기 전에 필름을 반 바퀴 돌리기", ["prop_bad_ear", "prop_bad_ear_film", "prop_cross_ear"],
             (BAD_EAR + 9.0, 2.0), 6.9, [("귀", (BAD_EAR + 8.8, 1.2), (BAD_EAR + 17.0, 24.0), RED)])
    fin_card(img, (515, mid + 18, 975, low), "틀림: 오톨도톨한 면", RED, "붙이기 전에 날개를 뒤집기", ["prop_bad_face", "prop_bad_face_film", "prop_cross_face"],
             (BAD_FACE + 9.0, 2.0), 6.9, [("출력판에 닿았던 면", (BAD_FACE + 5.8, 14.0), (BAD_FACE + 8.5, 24.0), RED)])
    ring_card(img, (990, mid + 18, 1960, low))
    d.text((40, 1502), "3D 모델에서 그린 그림입니다. 필름 무늬는 판매 페이지 사진이고, 케이블은 300 mm를 말아 둔 모습입니다.", font=font(23), fill=GREY, anchor="lm")
    img.save(OUT)


if __name__ == "__main__":
    V.SIZE[:] = 1240, 1080
    V.window()
    build()
    draw()
    print("ok")
