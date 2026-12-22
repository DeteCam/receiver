"""Paired comparison of two score_exam_room_desks.py outputs, camera by camera (plan
simulation/계획_2026-12-22_평평한_고리와_지금_머리_비교.md, bundle E).   [simulation]

Usage: python3 localization_3d/compare_exam_room_heads.py [--groups pair,four] <label>=<A npz or glob>,<B npz or glob> [...]
  Prints A - B for each spot group (default: pair = the two front-wall spots): the G4 score (alt3), the every-desk score (top3)
  and the 3-D 0.5 m and 1 m shares, over the three rooms and per room, with 95 % intervals, then the 3-D error medians.
  Intervals: bootstrap over files (room and seed) and, inside each drawn file, over cameras (2,000 draws, seed 0); per room:
  over that room's seeds and cameras.  This is the rule of plan 2026-12-18 section 3 (the Boot class of
  summarize_exam_room_ladder.py, copied here so that this script does not load the estimator).
  The last line applies the rule fixed in plan 2026-12-22 section 5 to the pair G4 score: one side is better when the mean
  difference is +3.0 %p or more, the lower end of the interval is above 0 and it is higher in 3 of 3 rooms; otherwise the two
  cannot be told apart.  It is printed only when both inputs hold all 9 files (3 rooms x 3 seeds).
  Several npz files matched by one glob are joined (runs split by EXAM_SCENES / EXAM_SEEDS).  Cameras are matched by
  (scene, seed, cam); cameras present in only one input are dropped and counted.
"""
import sys
import glob
import numpy as np

SCENES = ("exam_s", "lecture_c", "seminar_g")
N_BOOT = 2000
GAIN, ROOMS_NEEDED, FILES_FULL = 3.0, 3, 9


def load(spec):
    files = sorted(glob.glob(spec))
    if not files:
        raise SystemExit(f"no file matches {spec}")
    recs = [dict(np.load(f, allow_pickle=True)) for f in files]
    r = {k: np.concatenate([x[k] for x in recs]) for k in recs[0]}
    key = np.array([f"{a}|{b}|{c}" for a, b, c in zip(r["scene"], r["seed"], r["cam"])])
    o = np.argsort(key)
    return {k: v[o] for k, v in r.items()}, key[o]


class Boot:
    """Index draws shared by every statistic of one comparison (same draws as summarize_exam_room_ladder.Boot)."""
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


def compare(label, spec_a, spec_b, groups):
    (a, ka), (b, kb) = load(spec_a), load(spec_b)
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
        rows = [("alt3 (G4)", a[f"{g}_alt3"].astype(float), b[f"{g}_alt3"].astype(float)),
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
        print(f"  rule (plan 2026-12-22 section 5, pair G4 score): mean {m:+.1f} %p, interval [{lo:+.1f},{hi:+.1f}], "
              f"rooms A higher {up}/3, B higher {down}/3 -> {out}")


def main():
    args = sys.argv[1:]
    groups = ["pair"]
    if args and args[0] == "--groups":
        groups, args = args[1].split(","), args[2:]
    if not args:
        raise SystemExit(__doc__)
    for arg in args:
        label, spec = arg.split("=", 1)
        spec_a, spec_b = spec.split(",")
        compare(label, spec_a, spec_b, groups)


if __name__ == "__main__":
    main()
