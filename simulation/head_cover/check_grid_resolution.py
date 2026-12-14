"""Grid check of plan correction 4 (simulation/계획_2026-12-08_머리_덮개.md): the design cover F12e, upper-tier line source,
2 mm grid (resolution 0.5 px/mm) against 1.33 mm grid (0.75 px/mm).   [simulation]
Usage: python check_grid_resolution.py [case=F12e] [elem=up] [src=line]"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")


def load(name):
    d = np.load(os.path.join(OUT, name))
    return d["eth"], d["eph"]


def main(case="F12e", elem="up", src="line"):
    th = np.radians(np.arange(0, 181, 5))
    band = (th >= np.radians(30 - 1e-6)) & (th <= np.radians(150 + 1e-6))
    w = (np.sin(th)[None, :] * np.ones((144, 1)))[:, band]
    rows = {}
    for tag, suf in (("2 mm", ""), ("1.33 mm", "_r0.75")):
        a, b = load(f"{case}_{elem}_{src}{suf}.npz")
        a0, b0 = load(f"FREE_{elem}_{src}{suf}.npz")
        sa, sb = (a - a0)[:, band], (b - b0)[:, band]
        a0, b0 = a0[:, band], b0[:, band]
        p0 = np.abs(a0) ** 2 + np.abs(b0) ** 2
        ps = np.abs(sa) ** 2 + np.abs(sb) ** 2
        rel = 10 * np.log10(np.sum(ps * w) / np.sum(p0 * w))
        ratio = (np.conj(a0) * (a0 + sa) + np.conj(b0) * (b0 + sb)) / p0
        strong = p0 >= 0.1 * p0.max()
        ph = np.degrees(np.angle(ratio[strong]))
        am = 20 * np.log10(np.abs(ratio[strong]))
        rows[tag] = dict(rel=rel, ph_rms=np.sqrt(np.mean(ph ** 2)), ph_p95=np.percentile(np.abs(ph), 95), ph_max=np.abs(ph).max(),
                         am_rms=np.sqrt(np.mean(am ** 2)), am_p95=np.percentile(np.abs(am), 95), s=(sa, sb), f0=(a0, b0), ratio=ratio, strong=strong)
        r = rows[tag]
        print(f"{case} {elem} {src} grid {tag:8s}: scattered/direct {rel:6.2f} dB | co-pol phase change RMS {r['ph_rms']:5.2f} / p95 {r['ph_p95']:5.2f} / max {r['ph_max']:5.2f} deg"
              f" | co-pol level change RMS {r['am_rms']:4.2f} / p95 {r['am_p95']:4.2f} dB")
    c, f = rows["2 mm"], rows["1.33 mm"]
    # the far fields of the two grids may differ by one common complex factor (source discretisation): remove it with the free-space fields
    k = np.sum((np.conj(c["f0"][0]) * f["f0"][0] + np.conj(c["f0"][1]) * f["f0"][1]) * w) / np.sum((np.abs(c["f0"][0]) ** 2 + np.abs(c["f0"][1]) ** 2) * w)
    d0 = np.sqrt(np.sum((np.abs(f["f0"][0] - k * c["f0"][0]) ** 2 + np.abs(f["f0"][1] - k * c["f0"][1]) ** 2) * w) / np.sum((np.abs(f["f0"][0]) ** 2 + np.abs(f["f0"][1]) ** 2) * w))
    ds = np.sqrt(np.sum((np.abs(f["s"][0] - k * c["s"][0]) ** 2 + np.abs(f["s"][1] - k * c["s"][1]) ** 2) * w) / np.sum((np.abs(f["s"][0]) ** 2 + np.abs(f["s"][1]) ** 2) * w))
    both = c["strong"] & f["strong"]
    q = (c["ratio"] / f["ratio"])[both]
    print(f"common factor between the grids (free space): |k| {abs(k):.4f}, angle {np.degrees(np.angle(k)):+.2f} deg; free-space pattern difference after the factor {100 * d0:.2f} % RMS")
    print(f"scattered field, 2 mm against 1.33 mm: difference {100 * ds:.1f} % RMS of the scattered field ({20 * np.log10(ds):.1f} dB), level difference {c['rel'] - f['rel']:+.2f} dB")
    print(f"co-pol change of the cover, 2 mm against 1.33 mm, direction by direction: phase difference RMS {np.sqrt(np.mean(np.degrees(np.angle(q)) ** 2)):.2f} deg (max {np.abs(np.degrees(np.angle(q))).max():.2f}),"
          f" level difference RMS {np.sqrt(np.mean((20 * np.log10(np.abs(q))) ** 2)):.3f} dB (max {np.abs(20 * np.log10(np.abs(q))).max():.3f})")


if __name__ == "__main__":
    main(*sys.argv[1:])
