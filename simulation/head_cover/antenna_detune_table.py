"""E3 table of simulation/계획_2026-12-08_머리_덮개.md from the outputs of antenna_detune_fdtd.py.   [simulation, order-of-magnitude estimate]
For every case against its reference ("none", or "fin" for the cases that include the fin):
  - shift of the half-wave resonance of the strip without a gap (Harminv pole), in % of the frequency,
  - the frequency scaling that maps the fed strip's impedance curve onto the reference curve (least squares, 2.0-4.5 GHz),
  - the change of the feed reactance at 2437 MHz.
Usage: python antenna_detune_table.py [out_e3]"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_e3")
KO = {"none": "띠만", "fin": "띠 + 날개(지금 머리에 이미 있는 것)",
      "side5.5": "옆 판 5.5 mm, 1.2 mm", "side15": "옆 판 15 mm, 1.2 mm", "side5.5h16": "옆 판 5.5 mm, 1.6 mm · εr 3.2",
      "side15h16": "옆 판 15 mm, 1.6 mm · εr 3.2", "side6.7": "옆벽 6.7 mm, 1.2 mm", "bevel4.4": "깎은 면 4.4 mm, 0.8 mm",
      "roof6.8": "지붕 6.8 mm, 1.2 mm", "fin+side6.7": "날개 + 옆벽 6.7 mm", "fin+bevel4.4": "날개 + 깎은 면 4.4 mm",
      "fin+roof6.8": "날개 + 지붕 6.8 mm", "fin+cover": "날개 + 옆벽 · 깎은 면 · 지붕 (설계안)",
      "fin+coverh": "날개 + 옆벽 · 깎은 면 · 지붕 (불리한 쪽: 1.6 mm · εr 3.2)"}
ORDER = ["fin", "side5.5", "side15", "side5.5h16", "side15h16", "side6.7", "bevel4.4", "roof6.8", "fin+side6.7", "fin+bevel4.4",
         "fin+roof6.8", "fin+cover", "fin+coverh"]


def load(c):
    p = os.path.join(D, c + ".npz")
    if not os.path.exists(p):
        return None
    d = np.load(p)
    m = d["modes"]
    m = m[(m[:, 0] > 2.5) & (m[:, 0] < 5.0)]
    pole = m[np.argmax(m[:, 2])] if len(m) else None
    return dict(f=d["f_ghz"], z=d["z"], pole=pole)


def scaling(a, b, lo=2.0, hi=4.5):
    """delta that minimises sum |Z_a(f) - Z_b(f (1 + delta))|^2: the curve of a is the curve of b moved down by delta."""
    f = a["f"]
    m = (f >= lo) & (f <= hi)
    best = None
    for dl in np.linspace(-0.03, 0.08, 2201):
        zb = np.interp(f[m] * (1 + dl), b["f"], b["z"].real) + 1j * np.interp(f[m] * (1 + dl), b["f"], b["z"].imag)
        e = float(np.sum(np.abs(a["z"][m] - zb) ** 2))
        if best is None or e < best[0]:
            best = (e, dl)
    return best[1]


def main():
    base = {"none": load("none"), "fin": load("fin")}
    j = int(np.argmin(np.abs(base["none"]["f"] - 2.437)))
    for k, b in base.items():
        if b is not None:
            print(f"{KO[k]}: 틈 없는 띠의 반파장 공진 {b['pole'][0]:.4f} GHz (Q {b['pole'][1]:.2f}, Harminv 오차 {b['pole'][3]:.1e}), "
                  f"급전한 띠의 Z(2437 MHz) = {b['z'][j].real:.1f} {b['z'][j].imag:+.1f}j Ω")
    print()
    print("| 경우 | 견준 기준 | 공진 이동 % (틈 없는 띠) | 임피던스 곡선 이동 % (급전한 띠) | 2437 MHz 리액턴스 변화 Ω | 2437 MHz로 옮긴 이동 MHz (두 값) |")
    print("|---|---|---|---|---|---|")
    for c in ORDER:
        a = load(c)
        ref = "fin" if c.startswith("fin+") else "none"
        b = base[ref]
        if a is None or b is None:
            continue
        s1 = 100 * (a["pole"][0] / b["pole"][0] - 1) if a["pole"] is not None else float("nan")
        s2 = -100 * scaling(a, b)
        dx = a["z"][j].imag - b["z"][j].imag
        print(f"| {KO[c]} | {KO[ref].split('(')[0].strip()} | {s1:+.2f} | {s2:+.2f} | {dx:+.2f} | {s1 * 24.37:+.1f} / {s2 * 24.37:+.1f} |")


if __name__ == "__main__":
    main()
