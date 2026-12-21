"""Whole circuit of the receiver on one page: power, control and radio (hardware/회로_설계.md).
Design values, not checked on the real parts. Pin numbers and wire names are those of hardware/배선표.md, the radio path is
hardware/조립_순서.md section 3 and the losses are hardware/안테나_부착과_배선.md section 6.
python3 hardware/assembly_visuals/make_circuit_diagram.py  ->  hardware/images/전체_회로도.png"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch

HERE = os.path.dirname(os.path.abspath(__file__))
FP = fm.FontProperties(fname="/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")
FB = fm.FontProperties(fname="/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")
C = {"15V": "#d62728", "5V": "#e4572e", "3V3": "#ff9f1c", "GND": "#222222", "SIG": "#2f6fd0", "MOT": "#6a3d9a",
     "USB": "#555555", "PCIE": "#8c564b", "RF": "#0e8f84"}
INK, SUB, NOTE = "#13203a", "#33415c", "#5a6478"
RF_FC, RF_EC = "#e6f4f2", "#0e6f66"

X1, Y0, Y1 = 206, -6, 125                      # drawing units: 1 unit = 0.08 inch
fig = plt.figure(figsize=(X1 * 0.08, (Y1 - Y0) * 0.08), dpi=140)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, X1)
ax.set_ylim(Y0, Y1)
ax.axis("off")


def zone(x, y, w, h, text, fc="#f7f8fa"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=2", fc=fc, ec="#9aa3b2", lw=1, ls="--",
                                zorder=0))
    ax.text(x + 1.5, y + h - 1.7, text, ha="left", va="center", fontproperties=FB, fontsize=11.5, color="#555f70", zorder=1)


def blk(x, y, w, h, title, sub="", fc="#eef3fb", ec="#2c4a7a", fs=12, sfs=9, top=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec=ec, lw=1.6, zorder=3))
    if sub or top:
        ax.text(x + w / 2, y + h - 2.3, title, ha="center", va="center", fontproperties=FB, fontsize=fs, color=INK, zorder=4)
        if sub:
            ax.text(x + w / 2, y + (h - 3.6) / 2, sub, ha="center", va="center", fontproperties=FP, fontsize=sfs, color=SUB,
                    linespacing=1.32, zorder=4)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontproperties=FB, fontsize=fs, color=INK, zorder=4)


def line(pts, kind, lw=2.4, z=2):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=C[kind], lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=z)


def lab(x, y, text, kind, ha="center", va="center", fs=8.6):
    ax.text(x, y, text, ha=ha, va=va, fontproperties=FP, fontsize=fs, color=C[kind], zorder=6, linespacing=1.2,
            bbox=dict(fc="white", ec="none", alpha=0.9, pad=0.4))


def hop_v(x, y0, y1, yc, kind, r=1.3, lw=2.4):
    """vertical line from y0 to y1 that jumps (half circle to the right) over a horizontal line at yc"""
    line([(x, y0), (x, yc - r)], kind, lw)
    t = np.linspace(-np.pi / 2, np.pi / 2, 24)
    line(list(zip(x + r * np.cos(t), yc + r * np.sin(t))), kind, lw)
    line([(x, yc + r), (x, y1)], kind, lw)


# ------------------------------------------------------------------ title, legend
ax.text(1, 121.6, "DeteCam 수신기 회로 전체  ·  전원 · 제어 · 무선 (납땜 없이 꽂아서 잇기)", fontproperties=FB, fontsize=18,
        color=INK, va="center")
lx = 1.5
for k, t, w in [("15V", "15 V", 13), ("5V", "5 V", 12), ("3V3", "3.3 V", 13), ("GND", "GND", 13), ("SIG", "신호 (3.3 V)", 19),
                ("MOT", "모터 선", 15), ("USB", "USB", 12), ("PCIE", "M.2 (PCIe)", 18), ("RF", "무선 (동축 · SMA)", 24)]:
    ax.plot([lx, lx + 5], [117.2, 117.2], color=C[k], lw=3.2)
    ax.text(lx + 6, 117.2, t, va="center", fontproperties=FP, fontsize=10.5)
    lx += w
ax.text(X1 - 1, 117.2, "전원선 두 가닥(+ · GND)은 한 줄로 그렸다", ha="right", va="center", fontproperties=FP, fontsize=10,
        color=NOTE)

# ------------------------------------------------------------------ zones
zone(1, 1, 44, 113, "받침 (끄덕이지 않음)")
zone(56, 1, 149, 113, "머리 (±40° 끄덕임)")
zone(58, 92.5, 145, 18, "고리 (상자 위, 지름 12 cm)", fc="#fbfbfd")
zone(58, 3, 145, 87.5, "머리 상자 안", fc="#fbfbfd")

# ------------------------------------------------------------------ base
blk(3, 84, 30, 14, "보조배터리", "밸류엠 PD 45 W · 20,000 mAh\n15 V × 3 A (판매 표기)")
blk(3, 52, 30, 14, "PD 트리거", "딥 스위치 15 V\n출력 + / − 나사 단자", fc="#fdeeee", ec="#a02020")
blk(3, 33, 14, 11, "전원 스위치", "KCD1 로커\n15 V만 끊음", fc="#fff6e0", ec="#a06a00", fs=10.5, sfs=8.4)
blk(20, 33, 13, 11, "와고 E", "2구 221-412", fc="#f0f0f0", ec="#555", fs=10.5, sfs=8.4)
blk(3, 5, 30, 17, "모터", "NEMA17 + 웜 감속기\n(약 51 : 1, 구동 탑 밑 모터 칸)")
line([(18, 83.6), (18, 66.4)], "USB")
lab(18.7, 75, "P1 USB-C ↔ USB-C", "USB", ha="left")
line([(9, 51.6), (9, 44.4)], "15V")
lab(9.7, 48, "SW2 (출력 +)", "15V", ha="left")
line([(17.4, 38.5), (19.6, 38.5)], "15V")
lab(18.5, 31.4, "SW1", "15V", fs=8)
# the six wires that cross the shaft: lanes chosen so that they do not cross (the lowest one takes the right lane)
line([(33.4, 58), (48, 58)], "GND")
lab(40.5, 59.7, "P3 GND (검정)", "GND")
line([(33.4, 38.5), (40, 38.5), (40, 52), (48, 52)], "15V")
lab(44.3, 53.7, "P2 15 V", "15V")
line([(33.4, 13.5), (43, 13.5), (43, 46), (48, 46)], "MOT")
lab(38.2, 15.3, "P4 모터 4가닥", "MOT")
ax.text(18, 27.3, "받침 앞 칸 → 왼쪽 탑 홈 → 축", ha="center", va="center", fontproperties=FP, fontsize=8.6, color=NOTE)

# ------------------------------------------------------------------ hollow shaft
ax.add_patch(FancyBboxPatch((48, 42), 6, 46, boxstyle="round,pad=0.2,rounding_size=1", fc="#e4e6ea", ec="#666", lw=1.2,
                            zorder=5))
ax.text(51, 65, "속 빈 축 (안지름 12.5 mm) · 선 6가닥", ha="center", va="center", rotation=90, fontproperties=FB,
        fontsize=9.8, color="#333", zorder=6)

# ------------------------------------------------------------------ head: power column
blk(61, 63, 20, 17, "와고 A · B", "A = 15 V · B = GND\n100 µF 35 V 콘덴서\n(다리마다 피복 관)", fc="#f0f0f0", ec="#555")
blk(61, 40, 20, 14, "벅 15 → 5 V", "입력 8~36 V\n출력 5 V 5 A", fc="#eaf0fb")
blk(61, 14, 20, 14, "와고 C · D", "C = 5 V · D = GND", fc="#f0f0f0", ec="#555")
line([(54, 68), (60.6, 68)], "15V")
line([(54, 75), (60.6, 75)], "GND")
line([(71, 62.6), (71, 54.4)], "15V")
lab(71.7, 58.5, "P5 15 V · GND", "15V", ha="left")
line([(71, 39.6), (71, 28.4)], "5V")
lab(71.7, 34, "P6 5 V · GND", "5V", ha="left")

# ------------------------------------------------------------------ head: motor driver, sensor, host
blk(89, 60, 20, 28, "TMC2209", "MKS V2.0 · 1/8 스텝\nVref 0.73 V (상한 0.78)\nEN 풀업 20 kΩ\n(켤 때 모터 꺼짐)\n2B · 2A · 1A · 1B ← 모터",
    fc="#f3ecfa", ec="#6a3d9a")
blk(89, 38, 20, 13, "ADXL345", "GY-291 · I2C 0x53\n머리 기울기", fc="#f3ecfa", ec="#6a3d9a")
blk(121, 56, 23, 32, "Pico H", "거꾸로 (핀이 위)\nGP2~GP10 → CTRL1~9\nGP11~13 → EN · STEP · DIR\nGP14 · 15 → SDA · SCL\n3.3 V (핀 36) → TMC · ADXL",
    fc="#eaf6ee", ec="#1d6b3a", sfs=8.8)
blk(89, 4, 55, 27, "CM4 + CM4-IO-BASE-A", "CM4104000 (4 GB, 무선, microSD 부팅)\nUSB-C 전원 단자 ← 5 V (40핀은 쓰지 않음)\n"
    "USB-A → Pico  ·  뒷면 M.2 → AX210\n내장 BLE ↔ 휴대폰 (재는 동안 끔)", fc="#eaf6ee", ec="#1d6b3a")
line([(54, 84), (88.6, 84)], "MOT")
lab(86.6, 85.8, "P4 → 2B · 2A · 1A · 1B", "MOT", ha="right")
line([(81.4, 67), (88.6, 67)], "15V")
lab(85, 65.2, "L1 · L2", "15V", fs=8)
line([(81.4, 21), (88.6, 21)], "5V")
lab(85, 22.9, "U2", "5V", fs=8)
line([(120.6, 80), (109.4, 80)], "SIG")
lab(115, 81.8, "EN · STEP · DIR", "SIG", fs=8)
line([(120.6, 74), (109.4, 74)], "3V3")
lab(115, 75.8, "3.3 V (VDD)", "3V3", fs=8)
line([(120.6, 68), (109.4, 68)], "GND")
lab(115, 69.8, "GND", "GND", fs=8)
line([(125, 55.6), (125, 44.5), (109.4, 44.5)], "SIG")
lab(117.2, 46.2, "SDA · SCL\n3.3 V · GND", "SIG", fs=8, va="bottom")
line([(139, 31.4), (139, 55.6)], "USB")
lab(138.3, 44, "U1 ㄱ자 USB\n(전원 · 명령)", "USB", ha="right", fs=8)

# ------------------------------------------------------------------ head: radio column (x 152 .. 202)
RX = 167                                        # axis of the ring chain (switch, attenuators, Wilkinson 2, chain B)
AX = 193.5                                      # axis of the reference chain (Wilkinson 1, chain A)
blk(152.5, 64, 29, 24, "SP16T 스위치", "포트 16개 ← 고리 소자\n공통 포트 → 감쇠기 1\nXH 5 V · CTRL은 3.3 V만\n17상태 (모두 끔 + 16)",
    fc=RF_FC, ec=RF_EC)
blk(155, 51, 24, 8.5, "감쇠기 1 · 6 dB", "앵커를 고리 성분보다 세게", fc=RF_FC, ec=RF_EC, fs=10.5, sfs=8.3)
blk(155, 35, 24, 10, "윌킨슨 2", "합치기 (고리 + 앵커)", fc=RF_FC, ec=RF_EC, fs=10.5, sfs=8.5)
blk(155, 21.5, 24, 8.5, "감쇠기 2 · 6 dB", "체인 B를 체인 A보다 약하게", fc=RF_FC, ec=RF_EC, fs=10.5, sfs=8.3)
blk(186, 35, 15, 10, "윌킨슨 1", "나누기", fc=RF_FC, ec=RF_EC, fs=10.5, sfs=8.5)
blk(152.5, 4, 49, 12.5, "Intel AX210 (M.2 2230)", fc=RF_FC, ec=RF_EC, fs=11, top=True)
ax.text(RX, 9.6, "체인 B ← 고리 + 앵커", ha="center", va="center", fontproperties=FP, fontsize=8.8, color=SUB, zorder=4)
ax.text(AX, 9.6, "체인 A ← 기준", ha="center", va="center", fontproperties=FP, fontsize=8.8, color=SUB, zorder=4)
ax.text(177, 6.3, "두 단자의 CSI → M.2 → CM4", ha="center", va="center", fontproperties=FP, fontsize=8.4, color=NOTE, zorder=4)
line([(RX, 63.6), (RX, 59.9)], "RF", lw=3)
lab(RX + 0.8, 61.8, "공통 포트", "RF", ha="left", fs=8)
line([(RX, 50.6), (RX, 45.4)], "RF", lw=3)
lab(RX + 0.8, 48, "J3 20 cm", "RF", ha="left", fs=8)
line([(RX, 34.6), (RX, 30.4)], "RF", lw=3)
lab(RX + 0.8, 32.5, "합친 단자", "RF", ha="left", fs=8)
line([(RX, 21.1), (RX, 16.9)], "RF", lw=3)
lab(RX + 0.8, 19, "J4 20 cm + 피그테일", "RF", ha="left", fs=8)
line([(185.6, 40), (179.4, 40)], "RF", lw=3)
lab(182.5, 42.4, "J2 15 cm", "RF", fs=7.0)
line([(AX, 34.6), (AX, 16.9)], "RF", lw=3)
lab(AX - 0.7, 25.6, "J1 15 cm\n+ 피그테일", "RF", ha="right", fs=8)
# reference antenna cable from the ring centre down to Wilkinson 1
line([(AX, 100.8), (AX, 45.4)], "RF", lw=3)
lab(AX + 0.7, 70, "기준 케이블\n약 21 cm", "RF", ha="left", fs=8)
# 5 V to the SP16T XH terminal: under the host board, up between the host and the radio column (hop over the M.2 link)
line([(71, 13.6), (71, 1.8), (147.8, 1.8)], "5V")
hop_v(147.8, 1.8, 70, 10.5, "5V")
line([(147.8, 70), (152.1, 70)], "5V")
lab(110, 1.8, "X1 5 V · GND → SP16T XH 단자", "5V")
# M.2 link host -> AX210 (the adapter sits under the host board)
line([(144.4, 10.5), (152.1, 10.5)], "PCIE", lw=3.2)
lab(145.9, 12.6, "M.2", "PCIE", fs=7.4)
# control lines to the switch
line([(144.4, 80), (152.1, 80)], "SIG")
lab(148.2, 82.2, "CTRL1~9\n+ GND", "SIG", fs=7.4, va="bottom")

# ------------------------------------------------------------------ ring: 16 film antennas in two rows and the reference
xs_up = [64 + 11.2 * k for k in range(8)]
xs_lo = [69.6 + 11.2 * k for k in range(8)]
BUS = 95.4
for k in range(8):
    for xc, yc, s, n in ((xs_up[k], 104.2, 1, 2 * k), (xs_lo[k], 98.8, -1, 2 * k + 1)):
        ax.plot([xc - 1.4, xc + 1.4], [yc - 1.4 * s, yc + 1.4 * s], color=INK, lw=3.4, solid_capstyle="round", zorder=4)
        ax.text(xc - 2.1, yc + 0.5, str(n), ha="right", va="center", fontproperties=FP, fontsize=8, color=SUB, zorder=4)
        line([(xc, yc - 1.5), (xc, BUS)], "RF", lw=1.0)
line([(xs_up[0], BUS), (RX, BUS), (RX, 88.4)], "RF", lw=3)
ax.text(87, 108.8, "필름 안테나 16개 · 짝수 = 위 단 (+45° 기움), 홀수 = 아래 단 (−45° 기움), 숫자는 소자 번호", ha="left",
        va="center", fontproperties=FP, fontsize=9, color=SUB)
ax.text(152.5, 101.2, "필름 케이블 16가닥 (300 mm, U.FL)\n→ U.FL–SMA 어댑터 → 포트 16개", ha="left", va="center",
        fontproperties=FP, fontsize=8.4, color=C["RF"], linespacing=1.25)
ax.plot([AX, AX], [101.0, 106.2], color="#1d6b3a", lw=3.6, solid_capstyle="round", zorder=4)
ax.text(AX - 1.5, 103.6, "기준 안테나\n(고리 가운데, 세움)", ha="right", va="center", fontproperties=FP, fontsize=8.4,
        color="#1d6b3a", linespacing=1.25)

# ------------------------------------------------------------------ footer
ax.text(1, -2.0, "무선 손실 (계산값): 고리 소자 → 체인 B 21.5 dB (2.4 GHz) · 26.2 dB (5 GHz), 기준 안테나 → 체인 A 5.8 · 8.5 dB, "
        "앵커 경로 15.8 · 20.1 dB. 수신 쪽 증폭기는 없다.", fontproperties=FP, fontsize=9.4, color=NOTE, va="center")
ax.text(1, -4.6, "설계값 · 실물로 확인 전  ·  핀 번호와 선 목록은 hardware/배선표.md, 무선 길은 조립_순서.md 3절, 손실은 "
        "안테나_부착과_배선.md 6절, 설계 까닭은 회로_설계.md", fontproperties=FP, fontsize=9.4, color=NOTE, va="center")

out = os.path.join(HERE, "..", "images", "전체_회로도.png")
fig.savefig(out, facecolor="white")
print("wrote", out)
