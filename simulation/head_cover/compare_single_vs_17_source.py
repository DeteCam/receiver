"""compare_single_vs_17_source.py: the single-source cover table (F12e) and the 17-source table (F12em) on the same files (seed 0).   [simulation]
Usage: python compare_single_vs_17_source.py [cond=design]"""
import importlib.util
import os
import sys
import numpy as np

_sp = importlib.util.spec_from_file_location("cover_analyze", os.path.join(os.path.dirname(os.path.abspath(__file__)), "score_cover_localization.py"))
_m = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(_m)
A, ROOT, REF, winloss = _m.A, _m.ROOT, _m.REF, _m.winloss


def main(cond="design"):
    data = {c: [r for r in A.collect(os.path.join(ROOT, cond, c)) if r["seed"] == 0]
            for c in (REF, "F12e__F12e", "F12e__BASE", "F12em__F12em", "F12em__BASE")}
    ref = data[REF]
    print(f"seed 0 only: {len({(r['sc'], r['seed']) for r in ref})} files, {len(ref)} cameras")
    print("| 구성 | 4자리 0.5 m 안 % | 짝 차이 %p (95% 구간) | 2자리 짝 차이 | 모든 자리 짝 차이 | 승 / 패 (p) |")
    print("|---|---|---|---|---|---|")
    print(f"| 기준 | {100 * np.mean([r['e3_four'] <= 0.5 for r in ref]):.1f} | | | | |")
    for c in ("F12e__F12e", "F12e__BASE", "F12em__F12em", "F12em__BASE"):
        rows = data[c]
        cells = []
        for g in ("four", "pair", "all"):
            m, lo, hi, n = A.boot_diff(rows, ref, f"e3_{g}")
            cells.append(f"{m:+.1f} ({lo:+.1f}, {hi:+.1f})")
        w, l, pv = winloss(rows, ref)
        print(f"| {_m.NAMES.get(c, c)} | {100 * np.mean([r['e3_four'] <= 0.5 for r in rows]):.1f} | {cells[0]} | {cells[1]} | {cells[2]} | {w} / {l} ({pv:.3f}) |")


if __name__ == "__main__":
    main(*sys.argv[1:])
