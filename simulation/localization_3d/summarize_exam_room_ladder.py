"""Tables of score_exam_room_ladder.py outputs (plan simulation/계획_2026-12-18_행_가르기_규칙과_U38_사다리.md).   [simulation]

Usage: python3 localization_3d/summarize_exam_room_ladder.py <folder with <head>__<variant>__<scene>.npz>
Prints, for each head and variant, the pair scores (G4 score alt3 overall and per room, every-desk top3, 3-D 0.5 m and 1 m,
horizontal 0.5 m, 3-D error mean / median / 90 % / 95 %, height error median, rows wrong / dropped), then the paired differences
against real2 of the same head and the head gap (XT40W40r_p2 - P0r) of every variant with its change against real2.
95 % intervals: bootstrap over files (room and seed) and, inside each drawn file, over cameras (2,000 draws, seed 0);
per room: over that room's seeds and cameras.
"""
import os
import sys
import glob
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import score_exam_room_ladder as L  # noqa: E402

SCENES = ("exam_s", "lecture_c", "seminar_g")
HEADS = ("XT40W40r_p2", "P0r")
N_BOOT = 2000


def load(folder, head, variant):
    files = sorted(glob.glob(os.path.join(folder, f"{head}__{variant}__*.npz")))
    if not files:
        return None
    recs = [dict(np.load(f, allow_pickle=True)) for f in files]
    r = {k: np.concatenate([x[k] for x in recs]) for k in recs[0]}
    key = np.array([f"{a}|{b}|{c}" for a, b, c in zip(r["scene"], r["seed"], r["cam"])])
    o = np.argsort(key)
    return {k: v[o] for k, v in r.items()}


class Boot:
    """Index draws shared by every paired statistic, so that differences of differences use the same draws."""
    def __init__(self, scene, seed):
        self.scene, self.seed = scene, seed
        self.files = sorted(set(zip(scene, seed)))
        self.members = {f: np.nonzero((scene == f[0]) & (seed == f[1]))[0] for f in self.files}
        self.draws = self._make(self.files)
        self.room_draws = {sc: self._make([f for f in self.files if f[0] == sc]) for sc in SCENES
                           if any(f[0] == sc for f in self.files)}

    def _make(self, files):
        rng = np.random.default_rng(0)
        out = []
        for _ in range(N_BOOT):
            pick = rng.integers(0, len(files), len(files))
            idx = [self.members[files[p]][rng.integers(0, len(self.members[files[p]]), len(self.members[files[p]]))] for p in pick]
            out.append(np.concatenate(idx))
        return out

    def ci(self, x, room=None):
        draws = self.draws if room is None else self.room_draws[room]
        v = np.array([x[d].mean() for d in draws])
        return np.percentile(v, 2.5), np.percentile(v, 97.5)


def pct(x):
    return 100.0 * np.mean(x)


def score_line(r, name):
    e3, eh, ez = r["pair_e3"], r["pair_eh"], r["pair_ez"]
    rooms = " · ".join(f"{pct(r['pair_alt3'][r['scene'] == sc]):5.1f}" for sc in SCENES)
    return (f"| {name} | **{pct(r['pair_alt3']):.1f}** ({rooms}) | {pct(r['pair_top3']):.1f} | {pct(e3 <= 0.5):.1f} | "
            f"{pct(e3 <= 1.0):.1f} | {pct(eh <= 0.5):.1f} | {np.mean(e3):.2f} | {np.median(e3):.2f} | {np.percentile(e3, 90):.2f} | "
            f"{np.percentile(e3, 95):.2f} | {np.median(ez):.2f} | {100 * np.mean(r['row_wrong']):.2f} | "
            f"{100 * np.mean(r['row_dropped']):.2f} |")


def diff_text(B, d):
    lo, hi = B.ci(d)
    rooms = []
    for sc in SCENES:
        m = B.scene == sc
        if sc not in B.room_draws:
            rooms.append("-")
            continue
        rlo, rhi = B.ci(d, sc)
        rooms.append(f"{100 * d[m].mean():+.1f} [{100 * rlo:+.1f}, {100 * rhi:+.1f}]")
    return f"{100 * d.mean():+.1f}%p [{100 * lo:+.1f}, {100 * hi:+.1f}] | " + " | ".join(rooms)


def main():
    folder = sys.argv[1]
    R = {(h, v): load(folder, h, v) for h in HEADS for v in L.VARIANTS}
    R = {k: v for k, v in R.items() if v is not None}
    common = sorted(set.intersection(*[set(r["scene"]) for r in R.values()]))
    if len(common) < len(SCENES):   # a run still going: keep only the rooms every condition has
        print(f"(partial: only rooms present for every condition: {', '.join(common)})")
        R = {k: {kk: vv[np.isin(r["scene"], common)] for kk, vv in r.items()} for k, r in R.items()}
    ref = next(iter(R.values()))
    B = Boot(ref["scene"], ref["seed"])
    for k, r in R.items():
        assert np.array_equal(r["scene"], ref["scene"]) and np.array_equal(r["cam"], ref["cam"]), k
    hdr = ("| 조건 | G4 지표 (exam_s · lecture_c · seminar_g) | 모든 책상 | 3차원 0.5 m 안 | 3차원 1 m 안 | 수평 0.5 m 안 | 평균 (m) | "
           "중앙값 | 90% | 95% | 높이 오차 중앙값 | 행 틀림 % | 행 버림 % |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h in HEADS:
        print(f"\n### {h}: pair, files {len(B.files)}, cameras {len(ref['scene'])}\n")
        print(hdr)
        for v in L.VARIANTS:
            if (h, v) in R:
                print(score_line(R[(h, v)], v))
    print("\n### 짝 차이: 조건 − real2 (같은 머리), G4 지표\n")
    print("| 머리 | 조건 | 세 방 합 | exam_s | lecture_c | seminar_g |\n|---|---|---|---|---|---|")
    for h in HEADS:
        if (h, "real2") not in R:
            continue
        base = R[(h, "real2")]["pair_alt3"].astype(float)
        for v in L.VARIANTS:
            if v != "real2" and (h, v) in R:
                print(f"| {h} | {v} | " + diff_text(B, R[(h, v)]["pair_alt3"].astype(float) - base) + " |")
    print("\n### 머리 차이: XT40W40r_p2 − P0r, G4 지표 (아래 칸: 그 차이가 real2의 차이보다 얼마나 바뀌었나)\n")
    print("| 조건 | 머리 차이 (세 방 합) | exam_s | lecture_c | seminar_g | real2의 머리 차이 대비 변화 |\n|---|---|---|---|---|---|")
    g2 = None
    if ("XT40W40r_p2", "real2") in R and ("P0r", "real2") in R:
        g2 = R[("XT40W40r_p2", "real2")]["pair_alt3"].astype(float) - R[("P0r", "real2")]["pair_alt3"].astype(float)
    for v in L.VARIANTS:
        if ("XT40W40r_p2", v) in R and ("P0r", v) in R:
            g = R[("XT40W40r_p2", v)]["pair_alt3"].astype(float) - R[("P0r", v)]["pair_alt3"].astype(float)
            extra = ""
            if g2 is not None and v != "real2":
                lo, hi = B.ci(g - g2)
                extra = f"{100 * (g - g2).mean():+.1f}%p [{100 * lo:+.1f}, {100 * hi:+.1f}]"
            print(f"| {v} | " + diff_text(B, g) + f" | {extra} |")


if __name__ == "__main__":
    main()
