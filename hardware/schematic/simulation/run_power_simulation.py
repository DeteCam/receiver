#!/usr/bin/env python3
"""Run the ngspice netlists of the receiver's power side and draw the result figures (hardware/회로_설계.md).

Calculated values from a rough model (wires, capacitors, a constant-power buck, a current-limited source), not measurements.
switch_on_inrush.cir is a way the receiver does NOT use (a switch in the 15 V line), switch_on_by_cc.cir is its own way.
The motor current and the 5 V load of load_steps.cir are set from ../power_budget.py.

    python3 run_power_simulation.py     # needs ngspice, numpy, matplotlib and a Korean font (Noto Sans CJK)
    -> ../../images/전원_켤_때_전압과_전류.png, ../../images/전원_모터와_CM4가_움직일_때_전압과_전류.png
"""
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import matplotlib.pyplot as plt                                             # after the path: figure_style picks the backend
import power_budget as pb
from figure_style import AQUA, BLUE, INK, ORANGE, SUB, use_korean_font

IMAGES = os.path.join(HERE, "..", "..", "images")
SIMULATED = "계산값 (ngspice) · 단순화한 모델 · 실물로 잰 값이 아니다"

# Switch-on: three sets of assumptions. None of these values is known for the bought parts.
# ilim A, csrc F, rcable ohm, rsw ohm, esrc1 ohm, cbuck F, esrbuck ohm, ctmc F
# ctmc is the same in all three sets: 100 nF + 100 nF + 1 uF on VM in the MKS TMC2209 V2.0_001 schematic (C3, C5, C7).
INRUSH_CASES = [
    ("순한 쪽", BLUE, dict(ilim=6, csrc="470u", esrsrc=0.03, rcable=0.35, rsw=0.05, esrc1=1.5, cbuck="47u", esrbuck=0.5, ctmc="1.2u")),
    ("가운데", ORANGE, dict(ilim=4, csrc="100u", esrsrc=0.03, rcable=0.2, rsw=0.03, esrc1=0.5, cbuck="220u", esrbuck=0.15, ctmc="1.2u")),
    ("거친 쪽", AQUA, dict(ilim=3.3, csrc="22u", esrsrc=0.03, rcable=0.1, rsw=0.02, esrc1=0.2, cbuck="470u", esrbuck=0.05, ctmc="1.2u")),
]
IDEAL_SOURCE = dict(ilim=1000, rreg=0.001, csrc="10000u")      # what the earlier model assumed: a source without a limit


def run(name, params=None):
    """Run one netlist in a temporary folder (with .param values replaced) and return (ngspice text, data array)."""
    text = open(os.path.join(HERE, name + ".cir"), encoding="utf-8").read()
    for key, value in (params or {}).items():
        text, count = re.subn(r"(?m)^\.param %s=\S+" % key, ".param %s=%s" % (key, value), text)
        if count != 1:
            raise SystemExit("no .param %s in %s.cir" % (key, name))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, name + ".cir")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        out = subprocess.run(["ngspice", "-b", path], cwd=tmp, capture_output=True, text=True)
        data = np.loadtxt(os.path.join(tmp, name + ".txt")) if os.path.exists(os.path.join(tmp, name + ".txt")) else None
    if data is None:
        raise SystemExit("ngspice wrote no data for %s:\n%s" % (name, out.stdout[-2000:] + out.stderr[-2000:]))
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


def span(t, mask):
    """Total time in ms for which mask is true."""
    return float(np.sum(np.diff(t)[mask[:-1]])) if mask.any() else 0.0


def switch_on_by_cc():
    """How the receiver switches on: the switch joins the CC wire and the power bank raises the voltage by itself."""
    print("switch-on through the CC wire, the same three sets of assumptions (calculated):")
    for label, _, params in INRUSH_CASES:
        _, d = run("switch_on_by_cc", {k: v for k, v in params.items() if k != "rsw"})
        t, i_bank, slope = d[:, 0] * 1e3, d[:, 2], d[:, 3]
        print("  %s: VM slope at most %.4f V/us | bank current at most %.1f A, at its limit for %.2f ms"
              % (label, slope.max(), i_bank.max(), span(t, i_bank > 0.98 * params["ilim"])))


def switch_on():
    """If the switch closed the 15 V line: mild, middle and harsh assumptions for the first milliseconds."""
    rows, curves = [], []
    for label, color, params in INRUSH_CASES:
        _, d = run("switch_on_inrush", params)
        t, v_bank, v_trig, v_ab, v_vm, i_sw, i_bank, slope = (d[:, k] for k in range(8))
        t = (t - 1e-3) * 1e3
        on = t >= 0
        _, ideal = run("switch_on_inrush", dict(params, **IDEAL_SOURCE))
        farads = lambda s: float(s[:-1]) * 1e-6
        c_load = 100e-6 + farads(params["cbuck"]) + farads(params["ctmc"])
        back = t[on & (v_trig >= 14.25) & (t > t[on][np.argmin(v_trig[on])])]
        rows.append(dict(label=label, c_load=c_load * 1e6, charge=c_load * 15 * 1e3, energy=0.5 * c_load * 225 * 1e3,
                         i_peak=i_sw[on].max(), i_ideal=ideal[:, 5].max(), v_bank_min=v_bank[on].min(), v_trig_min=v_trig[on].min(),
                         t_below=span(t, on & (v_trig < 14.25)), t_back=float(back[0]) if len(back) else float("nan"),
                         t_limit=span(t, on & (i_bank > 0.98 * params["ilim"])), t_over3=span(t, on & (i_sw > 3.0)),
                         slope=slope[on].max(), params=params))
        curves.append((label, color, t, v_trig, v_ab, i_sw))
    print("switch-on, three sets of assumptions (calculated):")
    for r in rows:
        print("  %s: load capacitors %.0f uF, charge %.1f mC, energy %.0f mJ | switch current peak %.0f A (ideal source %.0f A), "
              "above 3 A for %.2f ms | bank output minimum %.1f V, trigger input minimum %.1f V, below 14.25 V for %.2f ms, "
              "back at %.2f ms | bank at its limit for %.2f ms | VM slope at most %.2f V/us"
              % (r["label"], r["c_load"], r["charge"], r["energy"], r["i_peak"], r["i_ideal"], r["t_over3"], r["v_bank_min"],
                 r["v_trig_min"], r["t_below"], r["t_back"], r["t_limit"], r["slope"]))
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.8), dpi=150, sharex=True)
    for label, color, t, v_trig, v_ab, i_sw in curves:
        k = (t >= -0.2) & (t <= 6.0)
        a1.plot(t[k], v_trig[k], color=color, lw=2, label=label)
        a2.plot(t[k], i_sw[k], color=color, lw=2, label=label)
    a1.axhline(14.25, color=SUB, lw=1.2, ls="--")
    a1.text(5.95, 13.95, "15 V의 −5% (14.25 V)", ha="right", va="top", color=SUB, fontsize=9,
            bbox=dict(fc="white", ec="none", pad=1))
    a1.legend(loc="lower right", frameon=False, labelcolor=INK, title="가정한 값의 묶음")
    style(a1, "PD 트리거 입력 전압 (V)")
    a1.set_title("스위치로 15 V를 바로 이었다면: 가정에 따라 달라지는 범위 (수신기는 이렇게 켜지 않는다)", loc="left",
                 color=INK, fontsize=13, fontweight="bold")
    a2.axhline(3.0, color=SUB, lw=1.2, ls="--")
    a2.text(6.0, 3.07, "보조배터리 정격 3 A (판매 표기) ", ha="right", va="bottom", color=SUB, fontsize=9)
    style(a2, "스위치를 지나는 전류 (A)")
    a2.set_xlabel("스위치를 켠 뒤 시간 (ms)", color=INK)
    for r, (label, color, t, v_trig, v_ab, i_sw) in zip(rows, curves):
        a2.annotate("%s: 가장 클 때 %.0f A" % (label, r["i_peak"]), xy=(t[np.argmax(i_sw)], r["i_peak"]), xytext=(14, -2),
                    textcoords="offset points", color=INK, fontsize=9, va="center",
                    arrowprops=dict(arrowstyle="-", color=SUB, lw=0.8))
    fig.text(0.01, 0.01, SIMULATED + " · 세 줄 모두 가정이며 보조배터리의 보호 동작은 모델에 없다", color=SUB, fontsize=9,
             ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    out = os.path.join(IMAGES, "전원_켤_때_전압과_전류.png")
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print("wrote", os.path.relpath(out, HERE))
    return rows


def load_steps():
    text, d = run("load_steps", dict(i_motor="%.3f" % pb.I_VM_MAX, p_capture="%.2f" % pb.TYPICAL["p_buck_in"],
                                     p_full="%.2f" % pb.WORST["p_buck_in"]))
    print("\n".join(line for line in text.splitlines() if " = " in line and ("from=" in line or "at=" in line)))
    t, v_ab, v_vm, i = d[:, 0] * 1e3, d[:, 1], d[:, 2], d[:, 4]
    k = (t >= 5.0) & (t <= 60.0)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.4), dpi=150, sharex=True)
    a1.plot(t[k], v_ab[k], color=BLUE, lw=2, label="와고 A–B 사이 전압")
    a1.plot(t[k], v_vm[k], color=ORANGE, lw=2, label="TMC2209 VM 단자 전압")
    a1.legend(loc="lower left", frameon=False, labelcolor=INK)
    style(a1, "전압 (V)")
    a1.set_title("모터와 CM4 보드가 전류를 끌 때: 15 V 쪽 전압 강하", loc="left", color=INK, fontsize=13, fontweight="bold")
    a2.plot(t[k], i[k], color=AQUA, lw=2)
    a2.axhline(3.0, color=SUB, lw=1.2, ls="--")
    a2.text(60.0, 3.07, "보조배터리 정격 3 A (판매 표기) ", ha="right", va="bottom", color=SUB, fontsize=9)
    style(a2, "15 V 선 전류 (A)")
    a2.set_xlabel("시간 (ms)", color=INK)
    a2.set_ylim(0, 3.4)
    m, b = (t >= 20.0) & (t <= 30.0), (t >= 50.0) & (t <= 58.0)
    mean = lambda lo, hi, y: y[(t > lo) & (t < hi)].mean()
    notes = [(a1, 25.0, v_vm[m].min(), "모터 약 %.2f A: VM %.2f V" % (pb.I_VM_MAX, v_vm[m].min()), 8, -24),
             (a1, 54.0, v_vm[b].min(), "모터 + CM4 보드 최대: VM %.2f V" % v_vm[b].min(), -190, 4),
             (a2, 12.0, mean(10, 19, i), "캡처만: %.2f A" % mean(10, 19, i), 0, 12),
             (a2, 45.0, mean(46, 49, i), "CM4 보드 최대 (5 V %.1f A): %.2f A" % (pb.WORST["i5"], mean(46, 49, i)), -150, 14),
             (a2, 54.0, mean(55, 57, i), "둘 다: %.2f A" % mean(55, 57, i), -80, 10)]
    for ax, x, y, s, dx, dy in notes:
        ax.annotate(s, xy=(x, y), xytext=(dx, dy), textcoords="offset points", color=INK, fontsize=9,
                    arrowprops=dict(arrowstyle="-", color=SUB, lw=0.8))
    fig.text(0.01, 0.01, SIMULATED + " · 전원을 15 V + 0.15 Ω으로 둔 가정", color=SUB, fontsize=9, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.035, 1, 1))
    out = os.path.join(IMAGES, "전원_모터와_CM4가_움직일_때_전압과_전류.png")
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print("wrote", os.path.relpath(out, HERE))


def main():
    use_korean_font()
    switch_on()
    switch_on_by_cc()
    load_steps()
    text, _ = subprocess.run(["ngspice", "-b", os.path.join(HERE, "en_pin_levels.cir")], capture_output=True, text=True,
                             cwd=tempfile.gettempdir()).stdout, None
    print("\n".join(line for line in text.splitlines() if "pull-down" in line or "v(en)" in line or "Pico off" in line))


if __name__ == "__main__":
    main()
