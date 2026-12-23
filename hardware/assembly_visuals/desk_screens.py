"""What is drawn over the pictures of the bench tests: a terminal, the plot of the phase difference, a window of the program
that writes the memory card, and tables.  Places and sizes are those of the 1280 x 720 layout (assembly_overlay.Pen)."""
import math

from PIL import ImageFont

from assembly_overlay import font
from scene_style import FONT_B, FONT_R, SCALE

MONO = 6                                           # Noto Sans Mono CJK KR in the collection of the fonts
INK = {"": (214, 218, 226), "$": (240, 242, 246), "good": (110, 225, 130), "bad": (255, 120, 110), "key": (255, 214, 90), "dim": (140, 146, 160)}
TYPED_PER_S = 38.0
_mono = {}


def mono(size, bold=False):
    if (size, bold) not in _mono:
        _mono[size, bold] = ImageFont.truetype(FONT_B if bold else FONT_R, round(size * SCALE), index=MONO)
    return _mono[size, bold]


def terminal(d, box, title, lines, t, size=15.0):
    """lines: (time, kind, text); kind "$": typed letter by letter, with the prompt given as (time, "$", prompt, text)."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 10, fill=(23, 25, 31, 250), outline=(92, 98, 114, 255), width=1)
    d.rounded_rectangle((x0, y0, x1, y0 + 27), 10, fill=(54, 58, 68, 255))
    d.rectangle((x0, y0 + 14, x1, y0 + 27), fill=(54, 58, 68, 255))
    f = font(14, True)
    d.text(((x0 + x1 - d.textlength(title, font=f)) / 2, y0 + 3), title, font=f, fill=(226, 229, 236, 255))
    for i, c in enumerate(((255, 96, 90), (255, 190, 60), (60, 200, 80))):
        d.ellipse((x1 - 62 + 18 * i, y0 + 8, x1 - 51 + 18 * i, y0 + 19), fill=c + (255,))
    pitch, rows = size * 1.42, []
    for row in lines:
        if t < row[0]:
            break
        if row[1] == "$":
            n = int((t - row[0]) * TYPED_PER_S)
            rows.append((row[2], row[3][:n] + ("" if n > len(row[3]) + 6 else "▌"), "$"))
        else:
            rows.append(("", row[2], row[1]))
    fit = int((y1 - y0 - 27 - 14) / pitch)
    for i, (prompt, text, kind) in enumerate(rows[-fit:]):
        y, x = y0 + 33 + pitch * i, x0 + 12
        if prompt:
            d.text((x, y), prompt, font=mono(size, True), fill=(120, 205, 255, 255))
            x += d.textlength(prompt, font=mono(size, True))
        d.text((x, y), text, font=mono(size, kind in ("good", "bad", "key", "$")), fill=INK[kind] + (255,))


def screen(lines, t0, speed):
    """The lines of a run (first_test_screens.json) at the times of the film: it begins at t0 and runs `speed` times as fast."""
    out = []
    for second, text in lines:
        kind = ("good" if text.startswith("PASS") else "bad" if text.startswith("FAIL") else
                "key" if text.lstrip().startswith(("rate", "spread", "drift", "ports")) else "")
        out.append((t0 + second / speed, kind, text))
    return out


def phase_plot(d, box, points, second, title, limit=5.0, high=20.0, word=None):
    """The phase difference of the packets that came in the first `second` seconds of a minute; the band is the limit."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 10, fill=(255, 255, 255, 248), outline=(150, 160, 180, 255), width=1)
    d.text((x0 + 14, y0 + 6), title, font=font(16, True), fill=(20, 30, 50, 255))
    x = x0 + 26 + d.textlength(title, font=font(16, True))
    d.rectangle((x, y0 + 12, x + 16, y0 + 24), fill=(170, 226, 182, 255), outline=(60, 140, 80, 255))
    d.text((x + 22, y0 + 8), f"±{limit:.0f}° 안이면 합격", font=font(14), fill=(30, 110, 55, 255))
    ax, ay, bx, by = x0 + 52, y0 + 40, x1 - 20, y1 - 30

    def at(s, deg):
        return ax + (bx - ax) * s / 60.0, (ay + by) / 2 - (by - ay) / 2 * max(-high, min(high, deg)) / high
    d.rectangle((*at(0, limit), *at(60, -limit)), fill=(206, 240, 212, 255))
    small = font(13)
    for deg in (-15, -limit, 0, limit, 15):
        x, y = at(0, deg)
        d.line((ax, y, bx, y), fill=(196, 202, 214, 255) if deg else (150, 158, 176, 255), width=1)
        s = f"{deg:+.0f}°" if deg else "0°"
        d.text((x - 8 - d.textlength(s, font=small), y - 10), s, font=small, fill=(70, 80, 100, 255))
    for s in range(0, 61, 10):
        w = f"{s}초"
        d.text((at(s, 0)[0] - d.textlength(w, font=small) / 2, by + 5), w, font=small, fill=(70, 80, 100, 255))
    for s, deg in points:
        if s > second:
            break
        x, y = at(s, deg)
        c = (40, 110, 210, 215) if abs(deg) <= limit * 1.6 else (214, 70, 50, 225)
        d.ellipse((x - 1.7, y - 1.7, x + 1.7, y + 1.7), fill=c)
    if word:
        good = word.startswith("합격")
        f, colour = font(22, True), (24, 130, 60) if good else (200, 50, 40)
        w = d.textlength(word, font=f)
        d.rounded_rectangle((x1 - w - 34, y0 + 5, x1 - 10, y0 + 36), 8, fill=colour + (255,))
        d.text((x1 - w - 22, y0 + 4), word, font=f, fill=(255, 255, 255, 255))


def disks(d, box, t, t_menu, t_pick, t_write, t_done):
    """The window "디스크 이미지 복구" of the Disks program, and the bar while it writes.  Words as in its Korean translation."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 12, fill=(250, 250, 251, 252), outline=(150, 156, 170, 255), width=1)
    d.rounded_rectangle((x0, y0, x1, y0 + 38), 12, fill=(234, 235, 238, 255))
    d.rectangle((x0, y0 + 24, x1, y0 + 38), fill=(234, 235, 238, 255))
    f, b, s = font(16), font(16, True), font(14)
    d.text((x0 + 16, y0 + 7), "디스크", font=b, fill=(30, 34, 44, 255))
    ink, grey, blue = (30, 34, 44, 255), (110, 116, 130, 255), (36, 104, 206, 255)
    rows = [("512 GB 디스크", "노트북 (고르지 않습니다)", False), ("32 GB 드라이브", "새 microSD 카드", True)]
    for i, (name, what, mine) in enumerate(rows):
        y = y0 + 50 + 56 * i
        if mine:
            d.rounded_rectangle((x0 + 10, y - 4, x0 + 196, y + 46), 8, fill=(208, 226, 252, 255), outline=blue, width=2)
        d.text((x0 + 22, y), name, font=b, fill=ink)
        d.text((x0 + 22, y + 21), what, font=s, fill=blue if mine else grey)
    px = x0 + 214
    d.line((px - 8, y0 + 38, px - 8, y1 - 2), fill=(214, 217, 224, 255), width=1)
    if t < t_menu:
        d.text((px + 6, y0 + 54), "오른쪽 위 메뉴 (점 세 개)", font=s, fill=grey)
        for i in range(3):
            d.ellipse((x1 - 26, y0 + 12 + 6 * i, x1 - 22, y0 + 16 + 6 * i), fill=ink)
        return
    if t < t_pick:
        d.rounded_rectangle((x1 - 258, y0 + 42, x1 - 10, y0 + 122), 8, fill=(255, 255, 255, 255), outline=(180, 186, 200, 255), width=1)
        d.rounded_rectangle((x1 - 252, y0 + 80, x1 - 16, y0 + 114), 6, fill=(208, 226, 252, 255))
        d.text((x1 - 242, y0 + 50), "디스크 이미지 만들기…", font=f, fill=ink)
        d.text((x1 - 242, y0 + 84), "디스크 이미지 복구…", font=b, fill=blue)
        return
    d.text((px + 6, y0 + 50), "디스크 이미지 복구", font=font(18, True), fill=ink)
    for i, (k, v) in enumerate((("복구할 이미지", "2026-04-13-raspios-trixie-arm64-lite.img.xz"), ("대상", "32 GB 드라이브 (microSD)"))):
        y = y0 + 86 + 54 * i
        d.text((px + 6, y), k, font=s, fill=grey)
        d.rounded_rectangle((px + 6, y + 21, x1 - 18, y + 46), 6, fill=(240, 241, 244, 255), outline=(204, 208, 216, 255), width=1)
        d.text((px + 14, y + 23), v, font=s, fill=ink)
    y = y0 + 204
    if t < t_write:
        d.rounded_rectangle((x1 - 150, y, x1 - 18, y + 34), 8, fill=(200, 48, 44, 255))
        d.text((x1 - 134, y + 5), "복구 시작…", font=b, fill=(255, 255, 255, 255))
        return
    part = min(1.0, (t - t_write) / (t_done - t_write))
    d.rounded_rectangle((px + 6, y + 8, x1 - 18, y + 22), 7, fill=(222, 226, 233, 255))
    d.rounded_rectangle((px + 6, y + 8, px + 6 + max(14, (x1 - 24 - px) * part), y + 22), 7, fill=(36, 130, 220, 255) if part < 1 else (40, 160, 80, 255))
    words = "다 구웠습니다. 카드를 뺐다가 다시 꽂습니다" if part >= 1 else f"굽는 중 {100 * part:.0f}%"
    d.text((px + 6, y + 28), words, font=b, fill=(30, 130, 60, 255) if part >= 1 else ink)


def two_waves(d, box, t, lag=70.0):
    """The same wave as each of the two antennas gets it: the second one a little later."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 10, fill=(255, 255, 255, 248), outline=(150, 160, 180, 255), width=1)
    d.text((x0 + 14, y0 + 8), "두 안테나가 받은 같은 전파", font=font(18, True), fill=(20, 30, 50, 255))
    ax, bx, period = x0 + 96, x1 - 20, 168.0
    for k, (name, colour) in enumerate((("안테나 1", (30, 100, 210)), ("안테나 2", (225, 95, 20)))):
        ym = y0 + 92 + 100 * k
        d.text((x0 + 14, ym - 13), name, font=font(17, True), fill=colour + (255,))
        d.line((ax, ym, bx, ym), fill=(205, 210, 220, 255), width=1)
        pts = [(x, ym - 33 * math.sin(2 * math.pi * ((x - ax - k * lag) / period - 0.35 * t))) for x in range(int(ax), int(bx) + 1, 3)]
        d.line(pts, fill=colour + (255,), width=3)
    # the same place of the wave on both lines, as it runs to the right
    xa = ax + 40 + (period * 0.35 * t + 0.25 * period) % period
    if xa + lag < bx - 4:
        for x, k, colour in ((xa, 0, (30, 100, 210)), (xa + lag, 1, (225, 95, 20))):
            d.line((x, y0 + 52 + 100 * k, x, y0 + 262), fill=colour + (200,), width=2)
        d.line((xa, y0 + 254, xa + lag, y0 + 254), fill=(170, 30, 90, 255), width=4)
    d.text((x0 + 14, y0 + 268), "두 선의 어긋난 만큼이 위상 차입니다", font=font(17, True), fill=(170, 30, 90, 255))


def table(d, box, title, rows, t, every=0.9, first=0.6):
    """rows: (colour, word, what to do), one after another."""
    x0, y0, x1, y1 = box
    d.rounded_rectangle(box, 12, fill=(255, 255, 255, 248), outline=(150, 160, 180, 255), width=1)
    d.text((x0 + 20, y0 + 12), title, font=font(21, True), fill=(20, 30, 50, 255))
    high = (y1 - y0 - 56) / len(rows)
    for i, (colour, word, todo) in enumerate(rows):
        if t < first + every * i:
            break
        y = y0 + 50 + high * i
        d.line((x0 + 14, y - 3, x1 - 14, y - 3), fill=(222, 226, 233, 255), width=1)
        f = font(18, True)
        w = d.textlength(word, font=f)
        d.rounded_rectangle((x0 + 20, y + 7, x0 + 40 + w, y + 37), 8, fill=colour + (255,))
        d.text((x0 + 30, y + 8), word, font=f, fill=(255, 255, 255, 255))
        for j, line in enumerate(todo.split("\n")):
            d.text((x0 + 292, y + 2 + 25 * j + (0 if "\n" in todo else 8)), line, font=font(18), fill=(30, 36, 48, 255))
