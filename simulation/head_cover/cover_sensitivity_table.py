"""Markdown table of the E1 cases that are finished (simulation/계획_2026-12-08_머리_덮개.md, section 2).   [simulation]
Usage: python cover_sensitivity_table.py [line|point|edge]        (COVER_OUT=out5g for the 5 GHz estimate)"""
import io
import os
import re
import sys
import contextlib
import numpy as np
import make_cover_tables as T

KO = {"F12e": "**F12e 설계안** (안 반지름 72.5, 벽 1.2, εr 2.75)", "F16he": "F16he 불리한 쪽 (벽 1.6, εr 3.2)", "F08e": "F08e 얇은 벽 (벽 0.8)",
      "F16e": "F16e 두꺼운 벽 (벽 1.6)", "F20e": "F20e 더 두꺼운 벽 (벽 2.0)", "F12he": "F12he 유전율 높은 쪽 (벽 1.2, εr 3.2)",
      "W12e": "W12e 15 mm 규칙을 지키는 큰 덮개 (안 반지름 81.0, 벽 1.2)", "FR": "FR 덮개 없이 고리 판 2장 + 날개 16장만",
      "FR+F12e": "FR+F12e 고리 판 · 날개 + 덮개",
      "F12": "(처음 방식) F12 (72.5, 벽 1.2)", "F16h": "(처음 방식) F16h (72.5, 벽 1.6, εr 3.2)", "F08": "(처음 방식) F08 (72.5, 벽 0.8)",
      "T08": "(처음 방식) T08 (71.5, 벽 0.8)", "T12": "(처음 방식) T12 처음 치수 (71.5, 벽 1.2)", "T16": "(처음 방식) T16 (71.5, 벽 1.6)",
      "T20": "(처음 방식) T20 (71.5, 벽 2.0)", "T12h": "(처음 방식) T12h (71.5, 벽 1.2, εr 3.2)", "T16h": "(처음 방식) T16h (71.5, 벽 1.6, εr 3.2)",
      "W12": "(처음 방식) W12 (81.0, 벽 1.2)", "FR+T12": "(처음 방식) FR+T12 판 · 날개 + 덮개", "T12s": "(처음 방식) T12s 처음 치수 + 가운데 기둥(버린 안)"}


def main(kind="line"):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        T.metrics(kind)
    rows, rel = {}, {}
    for ln in buf.getvalue().splitlines():
        m = re.match(r"^(\S+)\s+(up|lo|ref)\s+\|\s+(-?[\d.]+)\s+\|\s+([+-][\d.]+)\s+\|\s+([\d.]+) /\s+([\d.]+) /\s+([\d.]+)\s+\|\s+([\d.]+) /\s+([\d.]+)", ln)
        if m:
            rows[(m.group(1), m.group(2))] = [float(x) for x in m.groups()[2:]]
        m = re.match(r"^(\S+)\s+element / reference: phase RMS\s+([\d.]+) deg \(mean\s+([+-][\d.]+), sd\s+([\d.]+), p95\s+([\d.]+), max\s+([\d.]+)\) \| level sd\s+([\d.]+) dB \(mean\s+([+-][\d.]+), p95\s+([\d.]+)\)", ln)
        if m:
            rel[m.group(1)] = [float(x) for x in m.groups()[1:]]
    print(f"전원 모형: {kind}")
    print("| 경우 (안 반지름 mm, 벽 mm) | 산란 / 직접 dB (위 · 아래 · 기준) | 기준 대비 위상 변화 ° (표준편차 / 95% / 최대) | 기준 대비 세기 변화 dB (표준편차 / 95%) |")
    print("|---|---|---|---|")
    for c in T.ALL:
        if c in rel:
            r = rel[c]
            print(f"| {KO.get(c, c)} | {rows[(c, 'up')][0]:.1f} · {rows[(c, 'lo')][0]:.1f} · {rows[(c, 'ref')][0]:.1f} | {r[2]:.2f} / {r[3]:.2f} / {r[4]:.2f} | {r[5]:.2f} / {r[7]:.2f} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "line")
