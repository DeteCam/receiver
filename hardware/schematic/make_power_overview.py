#!/usr/bin/env python3
"""Draw the power overview of the DeteCam receiver and print the voltage and current tables of 회로_설계.md section 3.

    python3 make_power_overview.py            # writes ../images/전원_한눈에_보기.png
    python3 make_power_overview.py --tables   # also prints the tables as Markdown

Numbers come from power_budget.py: calculated values, seller's figures, datasheet figures and assumptions.
Nothing was measured on the real parts. Needs matplotlib and a Korean font (Noto Sans CJK).
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch

import power_budget as pb

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "images", "전원_한눈에_보기.png")
BLUE, ORANGE, AQUA, INK, SUB = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
RAIL = {15: ORANGE, 5: BLUE, 3.3: AQUA}


def korean_font():
    names = {f.name for f in fm.fontManager.ttflist}
    for name in ("Noto Sans CJK KR", "Noto Sans KR", "NanumGothic", "Malgun Gothic"):
        if name in names:
            return name
    raise SystemExit("no Korean font found (install fonts-noto-cjk)")


def amps(a):
    return "%.0f mA" % (1000 * a) if a < 0.0095 else "%.2f A" % a


def draw():
    plt.rcParams["font.family"] = korean_font()
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(13.5, 7.4), dpi=150)
    ax.set_xlim(0, 135)
    ax.set_ylim(0, 74)
    ax.axis("off")
    t, w = pb.TYPICAL, pb.WORST

    def box(x, y, bw, bh, title, lines):
        ax.add_patch(FancyBboxPatch((x, y), bw, bh, boxstyle="round,pad=0,rounding_size=1.2", fc="#f6f6f4", ec=INK, lw=1.2))
        ax.text(x + bw / 2, y + bh - 2.2, title, ha="center", va="center", color=INK, fontsize=10.5, fontweight="bold")
        ax.text(x + bw / 2, y + (bh - 3.6) / 2, lines, ha="center", va="center", color=SUB, fontsize=8.6, linespacing=1.35)

    def flow(a, b, volts, typical, top, dy=1.6, ha="center", note=""):
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=RAIL[volts], lw=3, shrinkA=0, shrinkB=0))
        x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        label = "%g V\n보통 %s\n최대 %s%s" % (volts, amps(typical), amps(top), note)
        if a[1] == b[1]:
            ax.text(x, y + dy, label, ha="center", va="bottom" if dy > 0 else "top", color=INK, fontsize=8.6, linespacing=1.25)
        else:
            ax.text(x + dy, y, label, ha="left" if dy > 0 else "right", va="center", color=INK, fontsize=8.6, linespacing=1.25)

    top_y, mid_y, low_y = 50, 27, 5
    # 15 V row
    box(2, top_y, 19, 14, "보조배터리 BT1", "USB PD 15 V\n한도 3 A · 45 W\n(판매 표기)")
    box(33, top_y, 19, 14, "PD 트리거 A1\n전원 스위치 S1", "\n정격 전류 미확인")
    box(64, top_y, 19, 14, "와고 A · B\n콘덴서 C1", "\n머리 상자 안\n15 V 나눔")
    box(95, top_y, 19, 14, "모터 드라이버 A4", "TMC2209 VM\n%g~%g V (데이터시트)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX))
    box(118, top_y, 15, 14, "스텝 모터 M1", "코일 전류\n%.2f A (RMS) × 2" % pb.I_MOTOR_RMS)
    flow((21, top_y + 7), (33, top_y + 7), 15, t["i15"], w["i15"])
    flow((52, top_y + 7), (64, top_y + 7), 15, t["i15"], w["i15"])
    flow((83, top_y + 7), (95, top_y + 7), 15, pb.I_VM[1], pb.I_VM_MAX)
    ax.annotate("", xy=(118, top_y + 7), xytext=(114, top_y + 7), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.5))
    ax.text(58, top_y - 1.2, "P2 · P3: 속 빈 축, 22 AWG", ha="center", va="top", color=SUB, fontsize=8.2)
    # 5 V row
    box(64, mid_y, 19, 14, "벅 A2", "15 → 5 V\n한도 5 A (판매 표기)\n효율 %d~%d %% 가정" % (100 * pb.EFF_WORST, 100 * pb.EFF_TYPICAL))
    box(95, mid_y, 19, 14, "CM4 보드 A6", "입력 %g~%g V\n(CM4 데이터시트)\n전원 규격 5 V 2.5 A" % (pb.CM4_MIN_V, pb.CM4_MAX_V))
    box(118, mid_y, 15, 14, "AX210 A8", "M.2 자리의 3.3 V\n(보드가 만듦)\n전류 미확인")
    flow((73.5, top_y), (73.5, mid_y + 14), 15, t["i_buck_in"], w["i_buck_in"], dy=1.5)
    flow((83, mid_y + 7), (95, mid_y + 7), 5, t["i_board"], w["i_board"])
    ax.annotate("", xy=(118, mid_y + 7), xytext=(114, mid_y + 7), arrowprops=dict(arrowstyle="-|>", color=AQUA, lw=3))
    ax.text(62, mid_y + 7, "벅 출력은 와고 C · D에서 둘로 나뉜다\n합계: 보통 %s · 최대 %s" % (amps(t["i5"]), amps(w["i5"])), ha="right", va="center",
            color=SUB, fontsize=8.6, linespacing=1.3)
    # bottom row
    box(60, low_y, 19, 14, "SP16T 스위치 A7", "XH 단자 5 V\n전류 미확인 (가정)")
    box(93, low_y, 19, 14, "Pico H A3", "USB 5 V를 받아\n3V3(OUT) 3.3 V를 냄\n권장 300 mA 아래 (데이터시트)")
    box(121, low_y, 13, 14, "TMC2209 VIO\nADXL345 VCC", "\n신호 전원")
    ax.plot([89, 89], [mid_y + 7, low_y + 7], color=BLUE, lw=3, solid_capstyle="butt")
    ax.plot([89], [mid_y + 7], marker="o", ms=7, color=BLUE)
    ax.annotate("", xy=(79, low_y + 7), xytext=(89.2, low_y + 7), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=3, shrinkA=0, shrinkB=0))
    ax.text(87.6, (low_y + 14 + mid_y) / 2, "5 V (X1)\n보통 %s\n최대 %s (가정)" % (amps(t["i_sp16t"]), amps(w["i_sp16t"])), ha="right",
            va="center", color=INK, fontsize=8.6, linespacing=1.25)
    flow((102.5, mid_y), (102.5, low_y + 14), 5, 0.09, 0.10, dy=1.5, note="\n(USB-A, U1)")
    flow((112, low_y + 7), (121, low_y + 7), 3.3, 0.002, 0.005)
    # legend and footnote
    for k, (volts, name) in enumerate(((15, "15 V (USB PD)"), (5, "5 V (벅 출력)"), (3.3, "3.3 V"))):
        ax.plot([3, 9], [20 - 3.2 * k, 20 - 3.2 * k], color=RAIL[volts], lw=3)
        ax.text(10.5, 20 - 3.2 * k, name, ha="left", va="center", color=INK, fontsize=9.5)
    ax.text(3, 23.2, "선 색 = 전압", ha="left", va="center", color=INK, fontsize=9.5, fontweight="bold")
    ax.text(3, 8.5, "보통 = 캡처만\n최대 = 모터가 돌며 캡처", ha="left", va="top", color=SUB, fontsize=8.6, linespacing=1.3)
    ax.set_title("전원 한눈에 보기: 어디에 몇 V가 가고 전류가 얼마나 흐르나", loc="left", color=INK, fontsize=14, fontweight="bold")
    fig.text(0.012, 0.012, "계산값 · 판매 표기 · 데이터시트 값 · 가정이며 실물로 잰 값이 아니다. 가장 나쁜 경우 보조배터리에서 %.2f A · %.1f W "
             "(한도 45 W의 %d %%)." % (w["i15"], w["p15"], round(100 * w["used"])), color=SUB, fontsize=9)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.93, bottom=0.05)
    fig.savefig(OUT, facecolor="white")
    print("wrote", os.path.relpath(OUT, HERE))


def tables():
    print("| 경우 | 5 V 쪽 합계 | 벅 효율(가정) | 벅 입력 | 모터 드라이버 VM | 15 V 합계 (보조배터리) | 45 W 대비 | 여유 |")
    print("|---|---|---|---|---|---|---|---|")
    for k, case in enumerate(pb.CASES):
        b = pb.budget(k)
        print("| %s | %.2f A · %.1f W | %d % | %.1f W · %.2f A | %.2f A · %.1f W | %.2f A · %.1f W | %d % | %.1f W · %.2f A |".replace("% |", "%% |") % (
            case, b["i5"], b["p5"], round(100 * b["eff"]), b["p_buck_in"], b["i_buck_in"], b["i_vm"], b["p_vm"], b["i15"], b["p15"],
            round(100 * b["used"]), b["margin_w"], b["margin_a"]))
    print()
    print("| 선 | 무엇 | 전압 | 보통 전류 | 최대 전류 | 굵기 | 허용 전류 | 허용 전류의 근거 | 최대 전류에서 강하 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, what, volts, typ, top, awg, length, loop, limit, source in pb.WIRES:
        drop = pb.wire_drop(name)
        print("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            name, what, "GND" if volts == 0 else "%g V" % volts, amps(typ), amps(top), "%d AWG" % awg if awg else "미확인", limit, source,
            "미확인" if drop is None else "%.3f V" % drop))
    print()
    print("| 벅 출력 (와고 C–D) | U2 굵기 | 1.49 A일 때 보드 쪽 전압 | 2.5 A일 때 보드 쪽 전압 | 4.75 V까지 여유 (2.5 A) |")
    print("|---|---|---|---|---|")
    for v in (5.0, 5.1, 5.2):
        for gauge in (24, 28):
            lo, hi = pb.cm4_input_voltage(v, gauge, 1.49), pb.cm4_input_voltage(v, gauge, 2.5)
            print("| %.1f V | %d AWG로 봄 | %.2f V | %.2f V | %+.2f V |" % (v, gauge, lo, hi, hi - pb.CM4_MIN_V))


if __name__ == "__main__":
    draw()
    if "--tables" in sys.argv:
        tables()
