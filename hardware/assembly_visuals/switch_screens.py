"""The pictures on the parts of the switch test (breadboard, displays) and what is drawn over the pictures of its film: the way of
the signal, the window that copies the firmware, the wires, the levels of the control pins and the loss of the ports.  Places
and sizes over the pictures are those of the 1280 x 720 layout (assembly_overlay.Pen)."""
import math

from PIL import Image, ImageDraw, ImageFont

from assembly_overlay import font
from scene_style import FONT_B
from switch_parts import BREAD, PITCH, hole

INK, SOFT, LINE = (30, 36, 48, 255), (96, 104, 122, 255), (150, 160, 180, 255)
GREEN, AMBER, RED, BLUE = (32, 135, 70, 255), (205, 120, 20, 255), (200, 52, 42, 255), (36, 104, 206, 255)


# ---------------------------------------------------------------- on the parts
def breadboard_face(k=10):
    """The top of the breadboard, k pixels per mm (0.6 mm of its edge are left out)."""
    a, w = BREAD[0] - 1.2, BREAD[1] - 1.2
    img = Image.new("RGB", (round(a * k), round(w * k)), (243, 243, 240))
    d = ImageDraw.Draw(img)

    def at(x, y):
        return (x + a / 2) * k, (w / 2 - y) * k
    d.rectangle((0, at(0, 1.4)[1], a * k, at(0, -1.4)[1]), fill=(206, 206, 202))
    d.line((0, at(0, 1.4)[1], a * k, at(0, 1.4)[1]), fill=(170, 170, 166), width=4)
    for y, c in ((25.2, (40, 90, 200)), (18.2, (210, 40, 40)), (-18.2, (40, 90, 200)), (-25.2, (210, 40, 40))):
        d.line((*at(-79, y), *at(79, y)), fill=c, width=6)
    spots = [hole(c, r)[:2] for c in range(63) for r in "abcdefghij"]
    spots += [((c - 24.5 + (c // 5 - 4.5)) * PITCH, y) for c in range(50) for y in (23.0, 20.4, -20.4, -23.0)]
    for x, y in spots:
        u, v = at(x, y)
        d.rounded_rectangle((u - 7.5, v - 7.5, u + 7.5, v + 7.5), 3, fill=(200, 200, 196))
        d.rectangle((u - 4.5, v - 4.5, u + 4.5, v + 4.5), fill=(26, 26, 28))
    f = ImageFont.truetype(FONT_B, 22, index=1)
    for c in (0, 9, 19, 29, 39, 49, 59):
        for y in (16.6, -16.6):
            u, v = at((c - 31) * PITCH, y)
            s = str(c + 1)
            d.text((u - d.textlength(s, font=f) / 2, v - 15), s, font=f, fill=(120, 120, 124))
    return img


def supply_face(volts="", amps="", limit=""):
    """The front of the power supply; without values it is off."""
    img = Image.new("RGB", (696, 816), (58, 62, 72))
    d = ImageDraw.Draw(img)
    big, small = ImageFont.truetype(FONT_B, 118, index=6), ImageFont.truetype(FONT_B, 40, index=1)
    d.rounded_rectangle((24, 24, 672, 380), 18, fill=(12, 13, 16))
    for y, value, unit, c in ((30, volts, "V", (255, 92, 72)), (196, amps, "A", (92, 240, 130))):
        d.text((580, y + 78), unit, font=small, fill=c if value else (60, 62, 68))
        d.text((556 - d.textlength(value, font=big), y), value, font=big, fill=c)
    if limit:
        d.text((44, 330), f"전류 제한 {limit} A", font=ImageFont.truetype(FONT_B, 32, index=1), fill=(250, 210, 90))
    for x, words in ((180, "전류"), (516, "전압")):
        d.text((x - d.textlength(words, font=small) / 2, 398), words, font=small, fill=(225, 228, 234))
    for x, words in ((160, "−"), (334, "+")):
        d.text((x - 14, 760), words, font=small, fill=(225, 228, 234))
    return img


def meter_face(value, unit, note=""):
    img = Image.new("RGB", (560, 420), (176, 190, 166))
    d = ImageDraw.Draw(img)
    big, small = ImageFont.truetype(FONT_B, 190, index=6), ImageFont.truetype(FONT_B, 58, index=1)
    d.text((440 - d.textlength(value, font=big), 96), value, font=big, fill=(20, 24, 22))
    d.text((452, 236), unit, font=small, fill=(20, 24, 22))
    d.text((24, 16), note, font=small, fill=(20, 24, 22))
    return img


# ---------------------------------------------------------------- over the picture
def reading(d, box, title, value, unit, colour):
    """What the multimeter shows, large."""
    card(d, box, title)
    x0, y0, x1, y1 = box
    f = font(56, True)
    d.text((x0 + 22, (y0 + y1) / 2 - 24), value, font=f, fill=(*colour[:3], 255))
    d.text((x0 + 34 + d.textlength(value, font=f), (y0 + y1) / 2 + 4), unit, font=font(26, True), fill=SOFT)


def card(d, box, title=None):
    d.rounded_rectangle(box, 12, fill=(255, 255, 255, 248), outline=LINE, width=1)
    if title:
        d.text((box[0] + 18, box[1] + 9), title, font=font(19, True), fill=INK)


def signal_way(d, box, t):
    """The two halves of the signal: straight to port 2, and through the switch to port 1."""
    x0, y0, x1, y1 = box
    card(d, box, "신호가 가는 길")
    f, b = font(16), font(17, True)

    def part(x, y, w, words, colour, under=None):
        d.rounded_rectangle((x - w / 2, y - 21, x + w / 2, y + 21), 8, fill=(*colour[:3], 34), outline=colour, width=2)
        d.text((x - d.textlength(words, font=b) / 2, y - 13), words, font=b, fill=colour)
        if under:
            d.text((x - d.textlength(under, font=f) / 2, y + 24), under, font=f, fill=SOFT)
    top, low, mid = y0 + 78, y0 + 214, y0 + 146
    xs = {"antenna": x0 + 62, "half": x0 + 186, "middle": x0 + 322, "end": x1 - 74}
    ways = {"top": ([(xs["antenna"] + 40, mid), (xs["half"], mid), (xs["half"], top), (xs["end"], top)], BLUE),
            "low": ([(xs["antenna"] + 40, mid), (xs["half"], mid), (xs["half"], low), (xs["end"], low)], AMBER)}
    for pts, colour in ways.values():
        d.line(pts, fill=colour, width=4)
    for k, (pts, colour) in enumerate(ways.values()):                   # what runs along the way
        long = [math.dist(a, c) for a, c in zip(pts, pts[1:])]
        for i in range(4):
            s = (150.0 * t + i * sum(long) / 4) % sum(long)
            for a, c, n in zip(pts, pts[1:], long):
                if s <= n:
                    x, y = a[0] + (c[0] - a[0]) * s / n, a[1] + (c[1] - a[1]) * s / n
                    r = 8.0 if x < xs["half"] + 1 and y == mid else 6.5 if x < xs["middle"] else 4.0 if not k else 5.5
                    d.ellipse((x - r, y - r, x + r, y + r), fill=colour, outline=(255, 255, 255, 255))
                    break
                s -= n
    white = (255, 255, 255, 255)
    for x, y, w in ((xs["antenna"], mid, 84), (xs["half"], mid, 84), (xs["middle"], top, 104), (xs["middle"], low, 104), (xs["end"], top, 112), (xs["end"], low, 112)):
        d.rounded_rectangle((x - w / 2, y - 21, x + w / 2, y + 21), 8, fill=white)
    part(xs["antenna"], mid, 84, "안테나", GREEN)
    part(xs["half"], mid, 84, "분배기", INK)
    d.text((xs["half"] + 50, mid - 12), "신호를 반씩 나눔", font=f, fill=SOFT)
    part(xs["middle"], top, 104, "감쇠기 2개", BLUE, "일부러 12 dB 약하게")
    part(xs["middle"], low, 104, "스위치", AMBER, "여기서 얼마나 잃나")
    part(xs["end"], top, 112, "AX210 단자 2", BLUE)
    part(xs["end"], low, 112, "AX210 단자 1", AMBER)
    d.text((x0 + 18, y1 - 32), "두 단자의 세기를 견주면 스위치에서 잃은 양만 남습니다", font=b, fill=(170, 30, 90, 255))


def copy_window(d, box, t, t_drive, t_copy, t_done):
    """The drive RPI-RP2 of the Pico: the firmware is copied to it, and it goes away by itself."""
    x0, y0, x1, y1 = box
    if t < t_drive:
        return
    gone = t >= t_done
    card(d, box)
    d.rounded_rectangle((x0, y0, x1, y0 + 36), 12, fill=(234, 235, 238, 255))
    d.rectangle((x0, y0 + 22, x1, y0 + 36), fill=(234, 235, 238, 255))
    d.text((x0 + 16, y0 + 6), "파일", font=font(16, True), fill=INK)
    left = x0 + 168
    d.line((left, y0 + 36, left, y1 - 2), fill=(214, 217, 224, 255), width=1)
    for i, (words, on) in enumerate((("내려받기", False), ("RPI-RP2", True))):
        y = y0 + 50 + 38 * i
        if on and gone:
            continue
        if on:
            d.rounded_rectangle((x0 + 8, y - 4, left - 8, y + 27), 7, fill=(208, 226, 252, 255))
        d.text((x0 + 20, y), words, font=font(16, on), fill=BLUE if on else INK)
    if gone:
        d.text((left + 20, y0 + 64), "드라이브가 저절로 사라졌습니다", font=font(18, True), fill=GREEN)
        d.text((left + 20, y0 + 94), "Pico가 새 펌웨어로 다시 켜진 것입니다", font=font(16), fill=INK)
        return
    for i, name in enumerate(("INDEX.HTM", "INFO_UF2.TXT") + (("detecam_head.uf2",) if t >= t_copy else ())):
        y = y0 + 52 + 36 * i
        new = i == 2
        d.rounded_rectangle((left + 18, y, left + 36, y + 22), 3, fill=(220, 224, 232, 255) if not new else (170, 226, 182, 255), outline=LINE, width=1)
        d.text((left + 48, y - 1), name, font=font(16, new), fill=GREEN if new else SOFT)
    if t >= t_copy:
        part, y = min(1.0, (t - t_copy) / (t_done - t_copy - 0.3)), y1 - 34
        d.rounded_rectangle((left + 18, y, x1 - 20, y + 12), 6, fill=(222, 226, 233, 255))
        d.rounded_rectangle((left + 18, y, left + 18 + max(12, (x1 - 38 - left) * part), y + 12), 6, fill=GREEN)


def wire_list(d, box, rows, n):
    """rows: (colour, Pico pin, name, through, pin of the switch); the first n are plugged."""
    x0, y0, x1, y1 = box
    card(d, box)
    b, f = font(15, True), font(15)
    at = [x0 + 40, x0 + 100, x0 + 160, x0 + 226]
    for x, words in zip(at, ("핀", "이름", "거침", "SP16T 헤더")):
        d.text((x, y0 + 8), words, font=b, fill=SOFT)
    high = (y1 - y0 - 40) / len(rows)
    for i, (colour, *words) in enumerate(rows):
        y, on = y0 + 34 + high * i, i < n
        d.line((x0 + 10, y, x1 - 10, y), fill=(222, 226, 233, 255), width=1)
        c = tuple(round(255 * v) for v in colour) + (255,)
        d.rounded_rectangle((x0 + 12, y + high / 2 - 5, x0 + 32, y + high / 2 + 5), 4, fill=c if on else (226, 229, 235, 255), outline=(120, 126, 140, 255), width=1)
        for x, w in zip(at, words):
            d.text((x, y + high / 2 - 11), w, font=b if on and x in (at[0], at[3]) else f, fill=INK if on else (170, 176, 188, 255))


def pin_levels(d, box, title, levels):
    """The header as it lies, with the level of every control line.  levels: {(row, side): (name, True: H, False: L)}."""
    x0, y0, x1, y1 = box
    card(d, box, title)
    b, xm = font(15, True), (x0 + x1) / 2
    high = (y1 - y0 - 48) / 8
    for row in range(1, 9):
        for side, s in (("L", -1), ("R", 1)):
            x, y = xm + s * 17, y0 + 44 + high * (row - 0.5)
            name, on = levels.get((row, side), ("", None))
            c = (250, 200, 40, 255) if row == 1 else (70, 74, 84, 255) if on is None else RED if on else (160, 168, 184, 255)
            d.rounded_rectangle((x - 13, y - high / 2 + 2, x + 13, y + high / 2 - 2), 4, fill=c)
            if on is not None:
                w = "H" if on else "L"
                d.text((x - d.textlength(w, font=b) / 2, y - 11), w, font=b, fill=(255, 255, 255, 255))
            w = d.textlength(name, font=b)
            d.text((x - 24 - w if s < 0 else x + 24, y - 11), name, font=b, fill=RED if on else SOFT)


def loss_bars(d, box, ports, now=None):
    """ports: [(number, loss dB, isolation dB)] that were measured; now: the port that is being measured."""
    x0, y0, x1, y1 = box
    card(d, box, "포트마다 잃은 양 (dB, 예시)")
    ax, ay, bx, by, high = x0 + 46, y0 + 50, x1 - 16, y1 - 32, 8.0

    def level(v):
        return by - (by - ay) * v / high
    for lo, hi, c in ((0.0, 5.4, (206, 240, 212, 255)), (5.4, 7.4, (252, 232, 196, 255)), (7.4, high, (250, 214, 208, 255))):
        d.rectangle((ax, level(hi), bx, level(lo)), fill=c)
    small, b = font(13), font(13, True)
    for v in (0, 2, 4, 6, 8):
        d.text((ax - 10 - d.textlength(str(v), font=small), level(v) - 10), str(v), font=small, fill=SOFT)
    for v, words, c in ((5.4, "합격은 5.4까지", GREEN), (7.4, "반품은 7.4부터", RED)):
        d.line((ax, level(v), bx, level(v)), fill=c, width=1)
        d.text((x1 - 22 - d.textlength(words, font=b), level(v) - (19 if v < 6 else 0)), words, font=b, fill=c)
    wide, done = (bx - ax) / 16.0, {n: (loss, isolation) for n, loss, isolation in ports}
    for n in range(1, 17):
        x = ax + wide * (n - 0.5)
        words = str(n)
        d.text((x - d.textlength(words, font=b if n == now else small) / 2, by + 5), words, font=b if n == now else small, fill=RED if n == now else SOFT)
        if n in done:
            d.rounded_rectangle((x - 0.32 * wide, level(done[n][0]), x + 0.32 * wide, by), 3, fill=BLUE)


def switching(d, box, t, every=1.0, late=0.05):
    """The strength at port 1 while the switch goes to and fro."""
    x0, y0, x1, y1 = box
    card(d, box, "단자 1의 세기 (예시)")
    ax, bx, up, down = x0 + 20, x1 - 20, y0 + 66, y1 - 40
    pts, span = [], 5.0
    for i in range(int(bx - ax) + 1):
        s = t - span + span * i / (bx - ax)
        if s >= 0.0:
            on = int((s - late) / every) % 2 == 0 if s >= late else False
            pts.append((ax + i, up if on else down))
    d.line((ax, down + 14, bx, down + 14), fill=(205, 210, 220, 255), width=1)
    if len(pts) > 1:
        d.line(pts, fill=BLUE, width=4)
    d.text((ax, y1 - 28), "켤 때마다 바로 바뀌는지 봅니다. 10 ms보다 빠르면 합격입니다", font=font(15), fill=INK)
