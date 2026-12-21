#!/usr/bin/env python3
"""Run the ngspice netlists of the receiver's power side and draw the result figures (hardware/회로_설계.md section 3).

Calculated values from a rough model (wires, capacitors, a constant-power buck), not measurements.

    python3 run_power_simulation.py     # needs ngspice, numpy, matplotlib and a Korean font (Noto Sans CJK)
    -> ../../images/전원_켤_때_전압과_전류.png, ../../images/전원_모터와_CM4가_움직일_때_전압과_전류.png
"""
import os
import subprocess
import tempfile

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

HERE = os.path.dirname(os.path.abspath(__file__))
IMAGES = os.path.join(HERE, "..", "..", "images")
BLUE, ORANGE, AQUA, INK, SUB = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
SIMULATED = "계산값 (ngspice) · 선 · 콘덴서 · 정전력 벅만 넣은 어림 모델 · 실물로 잰 값이 아니다"


def korean_font():
    names = {f.name for f in fm.fontManager.ttflist}
    for name in ("Noto Sans CJK KR", "Noto Sans CJK JP", "Noto Sans KR", "NanumGothic", "Malgun Gothic", "AppleGothic"):
        if name in names:
            return name
    raise SystemExit("no Korean font found (install fonts-noto-cjk)")


def run(name):
    with tempfile.TemporaryDirectory() as tmp:
        out = subprocess.run(["ngspice", "-b", os.path.join(HERE, name + ".cir")], cwd=tmp, capture_output=True, text=True)
        data = np.loadtxt(os.path.join(tmp, name + ".txt")) if os.path.exists(os.path.join(tmp, name + ".txt")) else None
    return out.stdout, data


def style(ax, ylabel):
    ax.set_ylabel(ylabel, color=INK)
    ax.grid(True, color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b0b0b0")
    ax.tick_params(colors=SUB)


def figure(t, v_ab, v_vm, i, x0, x1, title, xlabel, notes, i_limit, legend, out):
    k = (t >= x0) & (t <= x1)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.4), dpi=150, sharex=True, gridspec_kw={"height_ratios": [1, 1]})
    a1.plot(t[k], v_ab[k], color=BLUE, lw=2, label="와고 A–B 사이 전압")
    a1.plot(t[k], v_vm[k], color=ORANGE, lw=2, label="TMC2209 VM 단자 전압")
    a1.legend(loc=legend, frameon=False, labelcolor=INK)
    style(a1, "전압 (V)")
    a1.set_title(title, loc="left", color=INK, fontsize=13, fontweight="bold")
    a2.plot(t[k], i[k], color=AQUA, lw=2)
    if i_limit:
        a2.axhline(3.0, color=SUB, lw=1.2, ls="--")
        a2.text(x1, 3.0, "보조배터리 · PD 트리거 한도 3 A (판매 표기) ", ha="right", va="bottom", color=SUB, fontsize=9)
    style(a2, "15 V 선 전류 (A)")
    a2.set_xlabel(xlabel, color=INK)
    for ax, x, y, s, dx in notes:
        (a1 if ax == 1 else a2).annotate(s, xy=(x, y), xytext=(dx, 9), textcoords="offset points", color=INK, fontsize=9,
                                         arrowprops=dict(arrowstyle="-", color=SUB, lw=0.8))
    fig.text(0.01, 0.01, SIMULATED, color=SUB, fontsize=9, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print("wrote", os.path.relpath(out, HERE))


def main():
    plt.rcParams["font.family"] = korean_font()
    plt.rcParams["axes.unicode_minus"] = False
    text, d = run("power_on_and_load")
    print("\n".join(line for line in text.splitlines() if " = " in line and "from=" in line or "at=" in line or "t_14v" in line))
    t, v_ab, v_vm, i = d[:, 0] * 1e3, d[:, 1], d[:, 2], d[:, 4]
    on = (t >= 1.0) & (t <= 3.0)
    ip, tp = i[on].max(), t[on][i[on].argmax()]
    over = on & (i > 3.0)
    t_over = (t[over].max() - t[over].min()) if over.any() else 0.0
    print("inrush peak %.1f A at %.3f ms after switch-on, above 3 A for %.2f ms, VM maximum %.2f V" % (ip, tp - 1.0, t_over, v_vm.max()))
    figure(t - 1.0, v_ab, v_vm, i, -0.05, 0.6, "전원 스위치를 켤 때: 15 V가 올라오는 모양과 돌입 전류", "스위치를 켠 뒤 시간 (ms)",
           [(2, tp - 1.0, ip, "가장 클 때 %.0f A (전원을 15 V + 0.15 Ω으로 본 상한)" % ip, 10)], True, "lower right",
           os.path.join(IMAGES, "전원_켤_때_전압과_전류.png"))
    m = (t >= 20.0) & (t <= 30.0)
    b = (t >= 50.0) & (t <= 58.0)
    figure(t, v_ab, v_vm, i, 15.0, 60.0, "모터와 CM4가 전류를 끌 때: 15 V 쪽 전압 강하", "시간 (ms)",
           [(1, 25.0, v_vm[m].min(), "모터 약 1.03 A: VM %.2f V" % v_vm[m].min(), 8),
            (1, 54.0, v_vm[b].min(), "모터 + CM4 최대: VM %.2f V" % v_vm[b].min(), -150),
            (2, 45.0, i[(t > 44.9) & (t < 45.1)].mean(), "CM4 최대 (5 V 2.5 A): %.2f A" % i[(t > 46) & (t < 49)].mean(), -60),
            (2, 54.0, i[(t > 53.9) & (t < 54.1)].mean(), "둘 다: %.2f A" % i[(t > 55) & (t < 57)].mean(), 8)], False, "lower center",
           os.path.join(IMAGES, "전원_모터와_CM4가_움직일_때_전압과_전류.png"))
    text, _ = run("en_pin_levels")
    print("\n".join(line for line in text.splitlines() if "pull-down" in line or "v(en)" in line or "Pico off" in line))


if __name__ == "__main__":
    main()
