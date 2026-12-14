"""compare_cover_pair.py <case> <baseline> <elem> [src=line]: scattered / direct of one source, <case> against <baseline>   [simulation]
(COVER_OUT=out5g for 5500 MHz).  Used to look at single elements before all three of a case are finished."""
import os
import sys
import numpy as np
import make_cover_tables as T


def main(case, base, elem, kind="line"):
    th = np.radians(np.arange(0, 181, 5))
    band = (th >= np.radians(30 - 1e-6)) & (th <= np.radians(150 + 1e-6))
    w = (np.sin(th)[None, :] * np.ones((144, 1)))[:, band]
    a, b = T.load(case, elem, kind)
    a0, b0 = T.load(base, elem, kind)
    sa, sb, a0, b0 = (a - a0)[:, band], (b - b0)[:, band], a0[:, band], b0[:, band]
    p0 = np.abs(a0) ** 2 + np.abs(b0) ** 2
    rel = 10 * np.log10(np.sum((np.abs(sa) ** 2 + np.abs(sb) ** 2) * w) / np.sum(p0 * w))
    ratio = (np.conj(a0) * (a0 + sa) + np.conj(b0) * (b0 + sb)) / p0
    strong = p0 >= 0.1 * p0.max()
    ph, am = np.degrees(np.angle(ratio[strong])), 20 * np.log10(np.abs(ratio[strong]))
    print(f"{case:8s} against {base:8s} {elem:3s} {kind}: scattered/direct {rel:6.1f} dB | co-pol phase change RMS {np.sqrt(np.mean(ph ** 2)):5.2f} (sd {ph.std():5.2f}) / p95 {np.percentile(np.abs(ph), 95):5.2f} deg"
          f" | level RMS {np.sqrt(np.mean(am ** 2)):4.2f} / p95 {np.percentile(np.abs(am), 95):4.2f} dB")


if __name__ == "__main__":
    main(*sys.argv[1:])
