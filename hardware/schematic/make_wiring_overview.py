#!/usr/bin/env python3
"""Draw the wiring overview of the DeteCam receiver: where every module sits and which wire joins it to what.

    python3 make_wiring_overview.py          # writes ../images/배선_한눈에_보기.png

Pins and wire names are those of hardware/배선표.md, the motor numbers come from power_budget.py. Design values, not checked
on the real parts. Needs matplotlib and a Korean font (Noto Sans CJK).
"""
import os

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

import power_budget as pb
from figure_style import AQUA, BLUE, INK, ORANGE, SUB, use_korean_font

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "images", "배선_한눈에_보기.png")
WIDTH, HEIGHT, INCH = 214, 157, 0.07                # drawing units, and the size of one unit in inches

# colour of a line by what it carries (not the colour of the real wire)
KIND = {"15V": ORANGE, "5V": BLUE, "3V3": AQUA, "GND": INK, "SIG": "#7b4fd0", "MOT": "#8c564b", "USB": "#8a8a8a", "RF": "#d6337c"}
LEGEND = [("15V", "15 V"), ("5V", "5 V"), ("3V3", "3.3 V"), ("GND", "GND"), ("SIG", "신호"), ("MOT", "모터 선"),
          ("USB", "USB · M.2"), ("RF", "무선 (동축 케이블)")]
# fill and edge of a block by its role
POWER, CONTROL, HOST, RADIO, JOIN = ("#fff3ea", "#b3541e"), ("#f3effb", "#6a4bb0"), ("#eaf3fd", "#2c5f9e"), \
    ("#fdeef4", "#a8285f"), ("#f1f1ef", "#5f5f5f")
RED, BLACK, YELLOW, GREEN, BLUE_WIRE = "#d62728", "#191919", "#e8b800", "#2e9e4f", "#1f5fd0"      # insulation colours


class Drawing:
    def __init__(self):
        use_korean_font()
        self.fig = plt.figure(figsize=(WIDTH * INCH, HEIGHT * INCH), dpi=150)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, WIDTH)
        self.ax.set_ylim(0, HEIGHT)
        self.ax.axis("off")

    def text(self, x, y, s, size=9.4, color=SUB, ha="center", va="center", bold=False, **more):
        self.ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va, fontweight="bold" if bold else "normal", zorder=6,
                     linespacing=1.4, **more)

    def zone(self, x, y, w, h, title, fill):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.6", fc=fill, ec="#a9a9a4", lw=1.1,
                                         ls="--", zorder=0))
        self.text(x + 1.6, y + h - 2.2, title, 11, "#55554f", ha="left", bold=True)

    def block(self, x, y, w, h, title, role, sub="", title_x=None, title_y=None, sub_y=None):
        """A module. The title sits at the top, the note under it."""
        fill, edge = role
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fill, ec=edge, lw=1.5, zorder=3))
        cx = x + w / 2 if title_x is None else title_x
        ty = y + h - 2.5 if title_y is None else title_y
        self.text(cx, ty, title, 11.5, INK, bold=True)
        if sub:
            self.text(cx, ty - 1.7 if sub_y is None else sub_y, sub, va="top")

    def wire(self, points, kind, lw=2.6, z=2):
        xs, ys = zip(*points)
        self.ax.plot(xs, ys, color=KIND[kind], lw=lw, solid_capstyle="butt", solid_joinstyle="round", zorder=z)

    def pair(self, points, kind):
        """A supply wire and its GND wire side by side. The path has right angles only."""
        for side, k in ((0.55, kind), (-0.55, "GND")):
            shifted = []
            for i, (x, y) in enumerate(points):
                dx = dy = 0
                for a, b in ((i - 1, i), (i, i + 1)):
                    if a >= 0 and b < len(points):
                        ux, uy = points[b][0] - points[a][0], points[b][1] - points[a][1]
                        dx, dy = dx - (uy > 0) + (uy < 0), dy + (ux > 0) - (ux < 0)
                shifted.append((x + side * dx, y + side * dy))
            self.wire(shifted, k)

    def name(self, x, y, s, kind, ha="center", va="center"):
        """Name of a wire, beside the line."""
        self.text(x, y, s, 9.4, KIND[kind], ha=ha, va=va)

    def swatches(self, x, y, rows, step=3.6, column=30):
        """Insulation colour, its name and where the wire goes, in two columns."""
        for i, (color, label) in enumerate(rows):
            cx, cy = x + column * (i // 2), y - step * (i % 2)
            self.ax.plot([cx, cx + 4.5], [cy, cy], color=color, lw=5, solid_capstyle="butt", zorder=5)
            self.text(cx + 5.6, cy, label, 9.8, INK, ha="left")


def base(d):
    """Modules that stay still, and the six wires that go up through the hollow shaft."""
    d.zone(1, 32, 42, 110, "받침 (움직이지 않음)", "#f8f8f6")
    d.block(3, 118, 28, 14, "보조배터리", POWER, "USB PD 15 V · 3 A까지\n20,000 mAh")
    d.block(3, 62, 28, 18, "PD 트리거", POWER, "딥 스위치 15 V\n(1번만 ON)\n출력 나사 단자 + · −")
    d.block(14.5, 107.6, 17, 7.2, "와고 E", JOIN, "221-412")
    d.block(14.5, 93.6, 17, 11, "전원 스위치", POWER, "CC 신호선만\n끊는다")
    d.block(14.5, 83.4, 17, 7.2, "와고 F", JOIN, "221-412")
    d.block(3, 36, 28, 17, "모터 M1", CONTROL, "NEMA17 + 웜 감속기 51 : 1\n라벨 %g A · %g N·m" % (pb.MOTOR_LABEL_A, pb.MOTOR_LABEL_NM))
    # the cable P1: its CC wire is cut in the middle and goes through Wago E, the switch and Wago F
    d.wire([(5.5, 118), (5.5, 80)], "USB", lw=4)
    d.name(7.2, 99, "P1\nUSB-C\n케이블\n(15 V,\nGND)", "USB", ha="left")
    for top, bottom, label in ((118, 114.8, "P1의 CC"), (107.6, 104.6, "SW1"), (93.6, 90.6, "SW2"),
                               (83.4, 80, "P1의 CC")):
        d.wire([(20, top), (20, bottom)], "SIG")
        d.name(21.2, (top + bottom) / 2, label, "SIG", ha="left")
    d.text(17, 57.4, "스위치에 달린 두 선은 CC 신호선이다\n(15 V나 GND에 꽂지 않는다)", 9.4, RED, bold=True)
    d.wire([(31, 76), (35, 76), (35, 90), (46, 90)], "GND")
    d.name(42.3, 92, "P3 검정", "GND", ha="right")
    d.wire([(31, 71), (38.3, 71), (38.3, 84), (46, 84)], "15V")
    d.name(42.3, 86, "P2 빨강", "15V", ha="right")
    d.wire([(31, 44.5), (41.5, 44.5), (41.5, 77), (46, 77)], "MOT")
    d.name(36.2, 46.6, "P4 4가닥", "MOT")
    d.ax.add_patch(FancyBboxPatch((46, 72), 6, 36, boxstyle="round,pad=0,rounding_size=1", fc="#e4e4df", ec="#77776f", lw=1.2, zorder=4))
    d.text(49, 90, "속 빈 축 · 선 6가닥", 10, INK, bold=True, rotation=90)


def head_box(d):
    """Power, control and host modules inside the head box."""
    d.zone(55.5, 32, 157.5, 110, "머리 (−40° · 0° · +40°로 끄덕임)", "#f8f8f6")
    d.zone(57.5, 33, 153.5, 82, "머리 상자 안", "#ffffff")
    # power column
    d.block(60, 96, 23, 9.5, "모터 와고 4개", JOIN, "221-412")
    d.block(60, 78, 23, 14.5, "와고 A · B", JOIN, "A = 15 V · B = GND\n콘덴서 100 µF 35 V")
    d.block(60, 57.5, 23, 12, "벅 (15 → 5 V)", POWER, "출력 %g A까지" % pb.BUCK_A)
    d.block(60, 38.5, 23, 11, "와고 C · D", JOIN, "C = 5 V · D = GND")
    d.wire([(52, 100.7), (60, 100.7)], "MOT")
    d.name(53.8, 102.7, "P4", "MOT")
    d.wire([(52, 90), (60, 90)], "GND")
    d.name(53.8, 92, "P3", "GND")
    d.wire([(52, 84), (60, 84)], "15V")
    d.name(53.8, 86, "P2", "15V")
    d.pair([(71.5, 78), (71.5, 69.5)], "15V")
    d.name(73.3, 73.8, "P5", "15V", ha="left")
    d.pair([(71.5, 57.5), (71.5, 49.5)], "5V")
    d.name(73.3, 53.5, "P6", "5V", ha="left")
    # motor driver and tilt sensor
    d.block(91, 76, 25, 33, "TMC2209", CONTROL, "모터 드라이버")
    d.name(92, 100.7, "2B · 2A · 1A · 1B", "MOT", ha="left")
    d.text(92, 86, "VM · GND", color=KIND["15V"], ha="left")
    d.text(103.5, 80, "Vref %.2f V에서 시작\n상한 %.2f V" % (pb.VREF_START, pb.VREF_LIMIT), 9.8, INK, bold=True)
    d.wire([(83, 100.7), (91, 100.7)], "MOT")
    d.name(87, 104.2, "D19~\nD22", "MOT")
    d.pair([(83, 86), (91, 86)], "15V")
    d.name(87, 88.4, "L1 · L2", "15V")
    d.block(91, 57, 25, 15, "ADXL345", CONTROL, "기울기 센서", title_x=98.6)
    # Pico H: the pins in use, beside the wires that leave them
    d.block(126, 57, 27.5, 52, "Pico H", HOST, "거꾸로 놓음 (핀이 위)")
    d.text(139.75, 78, "핀 번호는\n기판의 1~40")
    for y, pins, there, kind, wire in ((96.5, "핀 15 · 16 · 17", "EN · STEP · DIR", "SIG", "D11~D13"),
                                       (92.5, "핀 36", "VDD", "3V3", "D14"), (88.5, "핀 18", "GND", "GND", "D15"),
                                       (67.5, "핀 19 · 20", "SDA · SCL", "SIG", "D16 · D17"), (63.5, "핀 36", "VCC", "3V3", "D14"),
                                       (59.5, "핀 38", "GND", "GND", "D18")):
        d.wire([(116, y), (126, y)], kind)
        d.name(121, y + 1.6, wire, kind)
        d.name(115, y, there, kind, ha="right")
        d.name(127, y, pins, kind, ha="left")
    for y, pins, there, kind, wire in ((101, "핀 4~7 · 9~12 · 14", "CTRL1~9", "SIG", "D1~D9"), (97, "핀 3", "GND", "GND", "D10")):
        d.wire([(153.5, y), (162.5, y)], kind)
        d.name(158, y + 1.6, wire, kind)
        d.name(152.5, y, pins, kind, ha="right")
        d.name(163.5, y, there, kind, ha="left")
    # CM4 board
    d.block(91, 38.5, 62.5, 12.5, "CM4 보드 (CM4 + CM4-IO-BASE-A)", HOST,
            "40핀 헤더에는 아무것도 꽂지 않는다\n휴대폰과는 내장 BLE로 연결 (측정 중에는 끔)", title_x=119)
    d.name(92, 44, "USB-C", "5V", ha="left")
    d.pair([(83, 44), (91, 44)], "5V")
    d.name(87, 46.4, "U2", "5V")
    d.wire([(147, 51), (147, 57)], "USB")
    d.name(145.8, 54, "U1 (5 V와 명령)", "USB", ha="right")
    d.name(152.5, 58.7, "마이크로 USB", "USB", ha="right")
    d.name(147, 49.4, "USB-A", "USB")
    # 5 V to the switch: under the CM4 board, then up. The M.2 link passes over it
    d.pair([(66, 38.5), (66, 35.6), (158, 35.6), (158, 94), (162.5, 94)], "5V")
    d.text(108, 35.6, "X1", color=KIND["5V"], bbox=dict(fc="white", ec="none", pad=1.6))
    d.ax.plot([155.6, 160.4], [42, 42], color="white", lw=8, solid_capstyle="butt", zorder=2.5)
    d.wire([(153.5, 42), (162.5, 42)], "USB", lw=3, z=2.6)
    d.name(152.5, 42, "M.2", "USB", ha="right")


def radio(d):
    """Radio path: ring elements, switch, attenuators and dividers down to the two terminals of the AX210."""
    ring, reference = 174.75, 201.5                                 # x of the two chains
    d.zone(57.5, 118, 153.5, 20, "고리 (지름 12 cm)", "#ffffff")
    d.text(90, 135.8, "필름 안테나 16개. 숫자는 소자 번호이고 짝수는 위 단, 홀수는 아래 단이다", ha="left")
    bus = 120.6
    for k in range(16):
        x, y, lean = 63 + 6.6 * k, 130.5 if k % 2 == 0 else 125.4, 1 if k % 2 == 0 else -1
        d.ax.plot([x - 1.4, x + 1.4], [y - 1.4 * lean, y + 1.4 * lean], color=INK, lw=3.6, solid_capstyle="round", zorder=4)
        d.wire([(x, y - 1.6), (x, bus)], "RF", lw=1)
        d.text(x - 2.2, y + 0.4, str(k), 9, ha="right")
    d.wire([(63, bus), (ring, bus), (ring, 109.5)], "RF", lw=3)
    d.name(ring + 1.4, 124.6, "필름 케이블 16가닥 (300 mm)\nU.FL–SMA 어댑터 16개", "RF", ha="left")
    d.ax.plot([reference] * 2, [128.5, 134.5], color=INK, lw=4, solid_capstyle="round", zorder=4)
    d.text(reference - 1.6, 132, "기준 안테나 (가운데)", ha="right")
    d.wire([(reference, 128), (reference, 75.5)], "RF", lw=3)
    d.name(reference - 1.2, 100, "기준 안테나\n케이블", "RF", ha="right")
    d.block(162.5, 92, 24.5, 17.5, "SP16T 스위치", RADIO, "포트 16개 중 하나만 이음")
    d.name(163.5, 94, "XH 5 V", "5V", ha="left")
    d.name(186, 94, "공통 포트", "RF", ha="right")
    d.block(162.5, 81.5, 24.5, 7.8, "감쇠기 1 · 6 dB", RADIO, "공통 포트에 바로 끼움")
    d.block(162.5, 67, 24.5, 8.5, "윌킨슨 2", RADIO, "고리 신호와 앵커를 합침")
    d.block(162.5, 53, 24.5, 7.8, "감쇠기 2 · 6 dB", RADIO, "단자 B 피그테일 앞")
    d.block(193.5, 67, 16, 8.5, "윌킨슨 1", RADIO, "둘로 나눔")
    d.block(162.5, 38.5, 47, 8.5, "Intel AX210", HOST, title_x=188.2, title_y=42)
    d.name(163.5, 42, "M.2", "USB", ha="left")
    d.name(ring, 45.4, "단자 B", "RF")
    d.name(reference, 45.4, "단자 A", "RF")
    for top, bottom, label in ((92, 89.3, ""), (81.5, 75.5, "J3 20 cm"), (67, 60.8, "J4 20 cm"), (53, 47, "피그테일 B\n10 cm")):
        d.wire([(ring, top), (ring, bottom)], "RF", lw=3)
        d.name(ring + 1.2, (top + bottom) / 2, label, "RF", ha="left")
    d.wire([(193.5, 71), (187, 71)], "RF", lw=3)
    d.name(190.25, 73, "J2", "RF")
    d.name(190.25, 69, "15 cm", "RF")
    d.wire([(reference, 67), (reference, 47)], "RF", lw=3)
    d.name(reference - 1.2, 57, "J1 15 cm", "RF", ha="right")
    d.name(reference - 1.2, 50, "피그테일 A\n10 cm", "RF", ha="right")


def notes(d):
    """Insulation colours, motor current and how to switch off, under the drawing."""
    def panel(x, w, title):
        d.ax.add_patch(FancyBboxPatch((x, 5), w, 23.5, boxstyle="round,pad=0,rounding_size=1.2", fc="#fbfbf9", ec="#c4c4be", lw=1, zorder=0))
        d.text(x + 2, 25.6, title, 11, INK, ha="left", bold=True)

    panel(1, 66, "모터 선 4가닥 (P4)의 색 짝")
    d.swatches(3, 21, [(BLACK, "검정 = 1A"), (GREEN, "초록 = 1B"), (RED, "빨강 = 2A"), (BLUE_WIRE, "파랑 = 2B")])
    d.text(3, 11, "색 짝은 상품 사진에서 읽은 추정이다. 실물에서 찾은 짝이 우선이다:\nPico로 보아 서로 이어진 두 가닥이 한 코일이고, 1A · 1B 또는 2A · 2B에 꽂는다.",
           ha="left")
    panel(70, 66, "벅에 달린 선 4가닥 (P5 · P6)")
    d.swatches(72, 21, [(RED, "빨강 = 입력 + (와고 A)"), (BLACK, "검정 = 입력 − (와고 B)"), (YELLOW, "노랑 = 출력 + (와고 C)"),
                        (BLACK, "검정 = 출력 − (와고 D)")], column=32)
    d.text(72, 11, "검정이 두 가닥이다.\n벅에 인쇄된 IN(입력) · OUT(출력)으로 구분한다.", ha="left")
    panel(139, 74, "모터 전류 (Vref)와 끄는 순서")
    other = next(a for a in pb.VREF_BY_LABEL if a != pb.MOTOR_LABEL_A)
    line = "모터 라벨 %g A: %.2f V에서 시작, 상한 %.2f V"
    d.text(141, 15.2, "\n".join([line % (pb.MOTOR_LABEL_A, pb.VREF_START, pb.VREF_LIMIT), line % ((other,) + pb.VREF_BY_LABEL[other][1:]),
                                 "끌 때: CM4를 먼저 끄고 30초 뒤에 전원 스위치를 O로 한다",
                                 "책상에서 따로 켤 때: 보조배터리를 먼저, Pico USB를 나중에 (끌 때는 반대로)"]), 9.8, INK, ha="left")
    d.text(1, 2.2, "설계값이다. 실물로 잇고 확인한 그림이 아니다. 핀과 선의 전체 목록은 hardware/배선표.md, 회로가 이렇게 생긴 이유는 "
           "hardware/회로_설계.md에 있다.", 9.4, ha="left")


def draw():
    d = Drawing()
    d.text(1, 153, "배선 한눈에 보기", 18, INK, ha="left", bold=True)
    d.text(42, 152.7, "모듈이 어디에 있고 어떤 선으로 이어지나 (납땜 없이 꽂아서 잇는다)", 11.5, ha="left")
    x = 1.5
    for kind, label in LEGEND:
        d.ax.plot([x, x + 5], [146.4, 146.4], color=KIND[kind], lw=3.4, solid_capstyle="butt")
        d.text(x + 6, 146.4, label, 10, INK, ha="left")
        x += 9.5 + 2.0 * len(label)
    d.text(WIDTH - 1, 152.7, "선 색은 종류를 뜻한다 (실제 피복 색이 아님). 나란한 두 줄은 +와 GND 한 쌍이다", 10, ha="right")
    base(d)
    head_box(d)
    radio(d)
    notes(d)
    return d


if __name__ == "__main__":
    draw().fig.savefig(OUT, facecolor="white")
    print("wrote", os.path.relpath(OUT, HERE))
