"""Tables of score_exam_room_desks.py outputs (npz files), one command each.  Output: tables on the screen.   [simulation]

  table    summarize_exam_room_scores.py table [--detail] <label>=<npz or glob> [...]
           errors and desk scores of every spot group, over the three rooms and per room.  --detail adds the breakdowns by
           camera type, by distance to the spots and by the direct-path power share (reads the spots from DATA_ROOT/base)
  ladder   summarize_exam_room_scores.py ladder <folder with <head>__<cond>__<scene>.npz>
           --pair-only runs: pair scores of every head and condition, the paired differences against real2 of the same
           head, and the gap between the two heads with its change against real2 (markdown tables; the real2 files of
           a head are needed for its differences; heads and conditions: HEADS below, signal_model.EXAM_CONDITIONS)
  compare  summarize_exam_room_scores.py compare [--groups pair,four] <label>=<A npz or glob>,<B npz or glob> [...]
           A minus B, camera by camera, for each spot group.  The last line applies the rule fixed before the head
           comparison to the pair desk score (alt3): one side is better when the mean difference is +3.0 %p or more, the
           lower end of the interval is above 0 and it is higher in 3 of 3 rooms; otherwise the two cannot be told
           apart.  It is printed only when both inputs hold all 9 files (3 rooms x 3 seeds)
95 % intervals: bootstrap over files (room and seed) and, inside each drawn file, over cameras (2,000 draws, seed 0); per room:
over that room's seeds and cameras.  Several npz files matched by one glob are joined; cameras are matched by (scene, seed,
cam), and in "compare" cameras present in only one input are dropped and counted.
"""
import glob
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from room_tables import EXAM as SCENES, known  # noqa: E402
from signal_model import EXAM_CONDITIONS as CONDITIONS  # noqa: E402

DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
GROUPS = ("single", "pair", "four", "all", "low", "front_furniture")
TYPES = ("chest", "glasses", "pencil_case", "desk")
HEADS = ("XT40W40r_p2", "P0r")
N_BOOT = 2000
GAIN, ROOMS_NEEDED, FILES_FULL = 3.0, 3, 9
_spots = {}


def load(spec):
    """Join the npz files that match a glob, sorted by (scene, seed, cam); returns the columns, the keys and the file count."""
    files = sorted(glob.glob(spec))
    if not files:
        raise SystemExit(f"no file matches {spec}")
    recs = [dict(np.load(f, allow_pickle=True)) for f in files]
    r = {k: np.concatenate([x[k] for x in recs]) for k in recs[0]}
    key = np.array([f"{a}|{b}|{c}" for a, b, c in zip(r["scene"], r["seed"], r["cam"])])
    o = np.argsort(key)
    return {k: v[o] for k, v in r.items()}, key[o], len(files)


class Boot:
    """Index draws shared by every statistic of one comparison, so that differences of differences use the same draws."""
    def __init__(self, scene, seed):
        self.scene = scene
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


# ---- table -----------------------------------------------------------------------------------------------------
def spots(scene, seed):
    if (scene, seed) not in _spots:
        d = np.load(os.path.join(DATA_ROOT, "base", f"{scene}_2g4_s{seed}.npy"), allow_pickle=True).item()
        _spots[(scene, seed)] = (np.asarray(d["nodes"], float), np.asarray(d["cams"], float))
    return _spots[(scene, seed)]


def line(r, g, m, name):
    """One table line: 3-D (and horizontal) error and the desk scores of spot group g over the cameras in mask m."""
    e3, eh, ez = r[f"{g}_e3"][m], r[f"{g}_eh"][m], r[f"{g}_ez"][m]
    return (f"{name} n {m.sum():3d} | 3D<=0.5 {pct(e3 <= 0.5):5.1f} 3D<=1.0 {pct(e3 <= 1.0):5.1f} horiz<=0.5 {pct(eh <= 0.5):5.1f} "
            f"3D mean {np.mean(e3):.2f} median {np.median(e3):.2f} p90 {np.percentile(e3, 90):.2f} p95 {np.percentile(e3, 95):.2f} "
            f"|dz| median {np.median(ez):.2f} | top3 {pct(r[f'{g}_top3'][m]):5.1f} top1 {pct(r[f'{g}_top1'][m]):5.1f} "
            f"alt3 {pct(r[f'{g}_alt3'][m]):5.1f} alt1 {pct(r[f'{g}_alt1'][m]):5.1f}")


def table(args):
    detail = "--detail" in args
    for arg in [a for a in args if a != "--detail"]:
        label, spec = arg.split("=", 1)
        r, _, nfiles = load(spec)
        scene = r["scene"]
        print(f"===== {label}  files {nfiles}  cameras {len(scene)}")
        w = max(len(g) for g in GROUPS)
        for g in [g for g in GROUPS if f"{g}_e3" in r]:
            print(line(r, g, np.ones(len(scene), bool), f"{g:{w}s}"))
            for sc in SCENES:
                m = scene == sc
                if m.any():
                    print(line(r, g, m, f"  {sc:{w - 2}s}"))
        if not detail:
            continue
        d_front, d_four = [], []
        for sc, sd, c in zip(r["scene"], r["seed"], r["cam"]):
            nodes, cams = spots(str(sc), int(sd))
            dd = np.linalg.norm(nodes[:4, :2] - cams[int(c)][:2], axis=1)
            d_front.append(dd[:2].min())
            d_four.append(dd.min())
        d_front, d_four = np.array(d_front), np.array(d_four)
        print("  -- by camera type")
        for t in TYPES:
            m = r["type"] == t
            print(f"     {t:12s} n {m.sum():3d} | pair 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} top3 {pct(r['pair_top3'][m]):5.1f} "
                  f"alt3 {pct(r['pair_alt3'][m]):5.1f} |dz| {np.median(r['pair_ez'][m]):.2f} | four 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} "
                  f"top3 {pct(r['four_top3'][m]):5.1f}")
        print("  -- pair, by horizontal distance to the nearer front spot")
        for lo, hi in ((0, 3), (3, 5), (5, 99)):
            m = (d_front >= lo) & (d_front < hi)
            if m.any():
                print(f"     {lo}-{hi} m n {m.sum():3d} | 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} horiz {pct(r['pair_eh'][m] <= 0.5):5.1f} "
                      f"top3 {pct(r['pair_top3'][m]):5.1f} alt3 {pct(r['pair_alt3'][m]):5.1f}")
        print("  -- four, by horizontal distance to the nearest corner spot")
        for lo, hi in ((0, 3), (3, 5), (5, 99)):
            m = (d_four >= lo) & (d_four < hi)
            if m.any():
                print(f"     {lo}-{hi} m n {m.sum():3d} | 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} horiz {pct(r['four_eh'][m] <= 0.5):5.1f} "
                      f"top3 {pct(r['four_top3'][m]):5.1f}")
        print("  -- by the best direct-path power share over the four corner spots")
        for lo, hi in ((0, 0.1), (0.1, 0.3), (0.3, 1.01)):
            m = (r["los"] >= lo) & (r["los"] < hi)
            if m.any():
                print(f"     {lo}-{hi} n {m.sum():3d} | four 3D<=0.5 {pct(r['four_e3'][m] <= 0.5):5.1f} pair 3D<=0.5 {pct(r['pair_e3'][m] <= 0.5):5.1f} "
                      f"pair top3 {pct(r['pair_top3'][m]):5.1f}")


# ---- ladder ----------------------------------------------------------------------------------------------------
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


def ladder(args):
    R = {(h, v): os.path.join(args[0], f"{h}__{v}__*.npz") for h in HEADS for v in CONDITIONS}
    R = {k: load(spec)[0] for k, spec in R.items() if glob.glob(spec)}
    if not R:
        raise SystemExit(f"no <head>__<cond>__<scene>.npz in {args[0]}\nheads: {', '.join(HEADS)}\nconditions: {', '.join(CONDITIONS)}")
    unread = [os.path.basename(f) for f in sorted(glob.glob(os.path.join(args[0], "*.npz")))
              if tuple(os.path.basename(f).split("__")[:2]) not in R]
    if unread:
        print(f"(not read, unknown head or condition in the file name: {', '.join(unread)})")
    common = sorted(set.intersection(*[set(r["scene"]) for r in R.values()]))
    if len(common) < len(SCENES):   # a run still going: keep only the rooms every condition has
        print(f"(partial: only rooms present for every condition: {', '.join(common)})")
        R = {k: {kk: vv[np.isin(r["scene"], common)] for kk, vv in r.items()} for k, r in R.items()}
    ref = next(iter(R.values()))
    B = Boot(ref["scene"], ref["seed"])
    for k, r in R.items():
        assert np.array_equal(r["scene"], ref["scene"]) and np.array_equal(r["cam"], ref["cam"]), k
    print("G4 지표 = 진짜 책상이 가장 의심되는 책상 3곳 안에 든 비율(%). 한 칸씩 띄어 앉은 줄의 책상끼리만 비교한다(alt3).")
    print("모든 책상 = 같은 비율을 모든 책상 가운데서 구한 것(top3).")
    hdr = ("| 조건 | G4 지표 (exam_s · lecture_c · seminar_g) | 모든 책상 | 3차원 0.5 m 안 | 3차원 1 m 안 | 수평 0.5 m 안 | 평균 (m) | "
           "중앙값 | 90% | 95% | 높이 오차 중앙값 | 체인 구분이 틀린 패킷 % | 체인 구분에서 버린 패킷 % |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h in HEADS:
        print(f"\n### {h}: pair, files {len(B.files)}, cameras {len(ref['scene'])}\n")
        print(hdr)
        for v in CONDITIONS:
            if (h, v) in R:
                print(score_line(R[(h, v)], v))
    print("\n### 짝 차이: 조건 − real2 (같은 머리), G4 지표\n")
    print("| 머리 | 조건 | 세 방 합 | exam_s | lecture_c | seminar_g |\n|---|---|---|---|---|---|")
    for h in HEADS:
        if (h, "real2") not in R:
            print(f"| {h} | real2 파일이 없어 차이를 구하지 못했다 | | | | |")
            continue
        base = R[(h, "real2")]["pair_alt3"].astype(float)
        for v in CONDITIONS:
            if v != "real2" and (h, v) in R:
                print(f"| {h} | {v} | " + diff_text(B, R[(h, v)]["pair_alt3"].astype(float) - base) + " |")
    print("\n### 머리 차이: XT40W40r_p2 − P0r, G4 지표 (아래 칸: 그 차이가 real2의 차이보다 얼마나 바뀌었나)\n")
    print("| 조건 | 머리 차이 (세 방 합) | exam_s | lecture_c | seminar_g | real2의 머리 차이 대비 변화 |\n|---|---|---|---|---|---|")
    g2 = None
    if not any(("P0r", v) in R and ("XT40W40r_p2", v) in R for v in CONDITIONS):
        print("| 두 머리를 같은 조건으로 돌린 파일이 없어 차이를 구하지 못했다 | | | | | |")
    if ("XT40W40r_p2", "real2") in R and ("P0r", "real2") in R:
        g2 = R[("XT40W40r_p2", "real2")]["pair_alt3"].astype(float) - R[("P0r", "real2")]["pair_alt3"].astype(float)
    for v in CONDITIONS:
        if ("XT40W40r_p2", v) in R and ("P0r", v) in R:
            g = R[("XT40W40r_p2", v)]["pair_alt3"].astype(float) - R[("P0r", v)]["pair_alt3"].astype(float)
            extra = ""
            if g2 is not None and v != "real2":
                lo, hi = B.ci(g - g2)
                extra = f"{100 * (g - g2).mean():+.1f}%p [{100 * lo:+.1f}, {100 * hi:+.1f}]"
            print(f"| {v} | " + diff_text(B, g) + f" | {extra} |")


# ---- compare ---------------------------------------------------------------------------------------------------
def compare_pair(label, spec_a, spec_b, groups):
    (a, ka, _), (b, kb, _) = load(spec_a), load(spec_b)
    common = np.intersect1d(ka, kb)
    ma, mb = np.isin(ka, common), np.isin(kb, common)
    dropped = (int((~ma).sum()), int((~mb).sum()))
    a, b = {k: v[ma] for k, v in a.items()}, {k: v[mb] for k, v in b.items()}
    assert np.array_equal(a["scene"], b["scene"]) and np.array_equal(a["seed"], b["seed"]) and np.array_equal(a["cam"], b["cam"])
    B = Boot(a["scene"], a["seed"])
    print(f"=== {label}: A {spec_a} minus B {spec_b}")
    print(f"    files {len(B.files)}  cameras {len(a['scene'])}  dropped (only in A, only in B) {dropped}   [simulation]")
    verdict = None
    for g in groups:
        if f"{g}_e3" not in a or f"{g}_e3" not in b:
            print(f"  {g}: not in both inputs")
            continue
        rows = [("alt3", a[f"{g}_alt3"].astype(float), b[f"{g}_alt3"].astype(float)),
                ("top3", a[f"{g}_top3"].astype(float), b[f"{g}_top3"].astype(float)),
                ("3D<=0.5 m", (a[f"{g}_e3"] <= 0.5).astype(float), (b[f"{g}_e3"] <= 0.5).astype(float)),
                ("3D<=1.0 m", (a[f"{g}_e3"] <= 1.0).astype(float), (b[f"{g}_e3"] <= 1.0).astype(float))]
        for name, xa, xb in rows:
            d = xa - xb
            lo, hi = B.ci(d)
            per, up, down = [], 0, 0
            for sc in SCENES:
                if sc not in B.room_draws:
                    per.append(f"{sc} -")
                    continue
                m = a["scene"] == sc
                rlo, rhi = B.ci(d, sc)
                up, down = up + int(d[m].mean() > 0), down + int(d[m].mean() < 0)
                per.append(f"{sc} {100 * d[m].mean():+5.1f} [{100 * rlo:+5.1f},{100 * rhi:+5.1f}]")
            print(f"  {g:5s} {name:10s} A {100 * xa.mean():5.1f}  B {100 * xb.mean():5.1f}  A-B {100 * d.mean():+5.1f} %p "
                  f"[{100 * lo:+5.1f},{100 * hi:+5.1f}] | " + " | ".join(per) + f" | rooms A higher {up}, B higher {down}")
            if g == "pair" and name.startswith("alt3"):
                verdict = (100 * d.mean(), 100 * lo, 100 * hi, up, down)
        print(f"  {g:5s} 3-D error median (m)  A {np.median(a[f'{g}_e3']):.2f}  B {np.median(b[f'{g}_e3']):.2f}   "
              f"mean  A {np.mean(a[f'{g}_e3']):.2f}  B {np.mean(b[f'{g}_e3']):.2f}")
    if verdict is not None:
        m, lo, hi, up, down = verdict
        if len(B.files) < FILES_FULL or dropped != (0, 0):
            out = f"not judged (partial: files {len(B.files)}/{FILES_FULL})"
        elif m >= GAIN and lo > 0 and up >= ROOMS_NEEDED:
            out = "A is better"
        elif -m >= GAIN and hi < 0 and down >= ROOMS_NEEDED:
            out = "B is better"
        else:
            out = "cannot tell them apart"
        print(f"  rule (pair desk score alt3): mean {m:+.1f} %p, interval [{lo:+.1f},{hi:+.1f}], "
              f"rooms A higher {up}/3, B higher {down}/3 -> {out}")


def compare(args):
    groups = ["pair"]
    if args and args[0] == "--groups":
        groups, args = known("group", args[1].split(","), GROUPS), args[2:]
    if not args:
        raise SystemExit(__doc__)
    for arg in args:
        label, spec = arg.split("=", 1)
        spec_a, spec_b = spec.split(",")
        compare_pair(label, spec_a, spec_b, groups)


COMMANDS = {"table": table, "ladder": ladder, "compare": compare}


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        raise SystemExit(__doc__)
    COMMANDS[sys.argv[1]](sys.argv[2:])


if __name__ == "__main__":
    main()
