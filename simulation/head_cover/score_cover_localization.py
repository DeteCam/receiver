"""Step 4 of the cover calculation: tables and verdict of the runs of run_cover_localization.py.   [simulation]
The scores are those of localization_3d/score_3d_error.py (3-D error, one-spot azimuth / elevation error, paired
difference with a room-level bootstrap, 2000 draws); this file only lays the numbers out as Markdown tables and applies
the verdict that was fixed before the runs (simulation/결과_머리_덮개.md).

Usage: python score_cover_localization.py <cond design|real2n> <cfg,cfg,...>
       cfg = <signal>__<estimator>, e.g. F12e__F12e; the reference BASE__BASE is always added
Input: <OUT_ROOT, default simulation/results3d_cover>/<cond>/<cfg>/*.npz; stops when one of the folders is empty"""
import os
import sys
import numpy as np

SIMC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # simulation/
sys.path.insert(0, os.path.join(SIMC, "localization_3d"))
import score_3d_error as A  # noqa: E402
from room_tables import NAME_KO  # noqa: E402

ROOT = os.environ.get("OUT_ROOT") or os.path.join(SIMC, "results3d_cover")
REF = "BASE__BASE"
NAMES = {"BASE__BASE": "기준 (덮개 없음)",
         "F12e__F12e": "덮개 · 보정함", "F12e__BASE": "덮개 · 보정 안 함",
         "F16he__F16he": "불리한 덮개 · 보정함", "F16he__BASE": "불리한 덮개 · 보정 안 함",
         "F08e__F08e": "얇은 덮개(0.8 mm) · 보정함", "F08e__BASE": "얇은 덮개(0.8 mm) · 보정 안 함",
         "F12em__F12em": "덮개(17 전원 모형) · 보정함", "F12em__BASE": "덮개(17 전원 모형) · 보정 안 함",
         "F12__F12": "덮개(고치기 전 모형) · 보정함", "F12__BASE": "덮개(고치기 전 모형) · 보정 안 함",
         "F16h__F16h": "불리한 덮개(고치기 전 모형) · 보정함", "F16h__BASE": "불리한 덮개(고치기 전 모형) · 보정 안 함"}


def verdict(diff, lo, hi):
    if diff >= -2.0 and lo <= 0.0 <= hi:
        return "차이 없음"
    if diff < -2.0 and hi < 0.0:
        return "나빠짐"
    return "판정 보류"


def winloss(rows, ref, g="four", thr=0.5):
    """Cameras that moved into (win) or out of (loss) the radius, and the exact two-sided sign test (McNemar)."""
    import math
    a = {(r["sc"], r["seed"], r["cam"]): r[f"e3_{g}"] <= thr for r in rows}
    b = {(r["sc"], r["seed"], r["cam"]): r[f"e3_{g}"] <= thr for r in ref}
    k = sorted(set(a) & set(b))
    w = sum(1 for c in k if a[c] and not b[c])
    lo = sum(1 for c in k if b[c] and not a[c])
    n = w + lo
    pv = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(0, min(w, lo) + 1)) / 2.0 ** n) if n else 1.0
    return w, lo, pv


def keyset(rows):
    return {(r["sc"], r["seed"]) for r in rows}


def restrict(rows, keys):
    return [r for r in rows if (r["sc"], r["seed"]) in keys]


def line(name, rows, g):
    e = np.array([r[f"e3_{g}"] for r in rows])
    return (f"| {name} | {len(keyset(rows))} | {len(e)} | {100 * np.mean(e <= 0.3):.1f} | {100 * np.mean(e <= 0.5):.1f} | {100 * np.mean(e <= 1.0):.1f} | "
            f"{e.mean():.3f} | {np.median(e):.3f} | {np.percentile(e, 90):.3f} | {np.percentile(e, 95):.3f} |")


def worst(rows, g="four"):
    rooms = sorted({r["sc"] for r in rows})
    pr = {s: 100 * np.mean([r[f"e3_{g}"] <= 0.5 for r in rows if r["sc"] == s]) for s in rooms}
    w = min(rooms, key=lambda s: pr[s])
    return w, pr[w], pr


def main(cond, cfgs):
    data = {c: A.collect(os.path.join(ROOT, cond, c)) for c in [REF] + [c for c in cfgs if c != REF]}
    ref = data[REF]
    nref = len(keyset(ref))
    print(f"조건 {cond}. 기준 파일 {nref}개(방 {len({r['sc'] for r in ref})}개, 카메라 {len(ref)}대). 모두 계산값.\n")
    for g, title in (("four", "4자리 (주 지표)"), ("pair", "2자리"), ("all", "모든 자리")):
        if not ref or f"e3_{g}" not in ref[0]:
            continue
        print(f"#### {title}\n")
        print("| 구성 | 파일 | 카메라 | 0.3 m 안 % | 0.5 m 안 % | 1 m 안 % | 평균 m | 중앙값 m | 90% m | 95% m | 0.5 m 안 비율의 짝 차이 %p (95% 구간) | 판정 | 가장 나쁜 방 (0.5 m 안 %) |")
        print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        w, wv, _ = worst(ref, g)
        print(line(NAMES[REF], ref, g) + f" | | {NAME_KO[w]} {wv:.1f} |")
        for c, rows in data.items():
            if c == REF or not rows:
                continue
            m, lo, hi, n = A.boot_diff(rows, ref, f"e3_{g}")
            full = keyset(rows) == keyset(ref)
            w, wv, _ = worst(rows, g)
            vd = verdict(m, lo, hi) if g == "four" else ""
            print(line(NAMES.get(c, c) + ("" if full else " (일부 파일)"), rows, g) + f" {m:+.1f} ({lo:+.1f}, {hi:+.1f}) | {vd} | {NAME_KO[w]} {wv:.1f} |")
            if not full:
                print(line("└ 같은 파일의 기준", restrict(ref, keyset(rows)), g) + " | | |")
        print()
    print("#### 0.5 m 안팎이 바뀐 카메라 (4자리, 기준과 같은 카메라끼리)\n")
    print("| 구성 | 안으로 들어온 카메라(승) | 밖으로 나간 카메라(패) | 부호 검정 p |")
    print("|---|---|---|---|")
    for c, rows in data.items():
        if c != REF and rows:
            w, lo, pv = winloss(rows, ref)
            print(f"| {NAMES.get(c, c)} | {w} | {lo} | {pv:.3f} |")
    print()
    print("#### 한 자리 방향 오차 (4자리 조합의 자리마다, 도)\n")
    print("| 구성 | 방위각 평균 | 중앙값 | 90% | 95% | 고각 평균 | 중앙값 | 90% | 95% |")
    print("|---|---|---|---|---|---|---|---|---|")
    for c, rows in data.items():
        if not rows:
            continue
        az = np.concatenate([r["az"] for r in rows]); el = np.concatenate([r["el"] for r in rows])
        print(f"| {NAMES.get(c, c)}{'' if keyset(rows) == keyset(ref) else ' (일부 파일)'} | {az.mean():.2f} | {np.median(az):.2f} | {np.percentile(az, 90):.2f} | {np.percentile(az, 95):.2f} | "
              f"{el.mean():.2f} | {np.median(el):.2f} | {np.percentile(el, 90):.2f} | {np.percentile(el, 95):.2f} |")
    print("\n#### 방별 (4자리, 3차원 0.5 m 안 %, 괄호는 기준과의 차이)\n")
    cs = [c for c in data if c != REF and data[c]]
    print("| 방 | 기준 | " + " | ".join(NAMES.get(c, c) for c in cs) + " |")
    print("|---|---|" + "---|" * len(cs))
    _, _, pref = worst(ref)
    per = {c: worst(data[c])[2] for c in cs}
    nseed = {c: {s: len({r["seed"] for r in data[c] if r["sc"] == s}) for s in per[c]} for c in cs}
    for s in sorted(pref):
        cells = []
        for c in cs:
            if s in per[c]:
                same = restrict(ref, {(s, k) for k in {r["seed"] for r in data[c] if r["sc"] == s}})
                b = 100 * np.mean([r["e3_four"] <= 0.5 for r in same])
                cells.append(f"{per[c][s]:.1f} ({per[c][s] - b:+.1f}){'' if nseed[c][s] == 3 else f' [시드 {nseed[c][s]}개]'}")
            else:
                cells.append("")
        print(f"| {NAME_KO[s]} (`{s}`) | {pref[s]:.1f} | " + " | ".join(cells) + " |")
    print("\n#### 시드별 (4자리, 3차원 0.5 m 안 %)\n")
    print("| 구성 | " + " | ".join(f"시드 {k}" for k in sorted({r['seed'] for r in ref})) + " |")
    print("|---|" + "---|" * len({r['seed'] for r in ref}))
    for c, rows in data.items():
        if rows:
            print(f"| {NAMES.get(c, c)} | " + " | ".join(
                (f"{100 * np.mean([r['e3_four'] <= 0.5 for r in rows if r['seed'] == k]):.1f}" if any(r['seed'] == k for r in rows) else "")
                for k in sorted({r['seed'] for r in ref})) + " |")


if __name__ == "__main__":
    if len(sys.argv) < 3 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2].split(","))
