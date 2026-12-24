"""Step 2c of the simulation: the close measurement on spots a person can really use, furniture tops and wall mounts
only (docs U23).  [simulation]
Spots: real_spots.py.  The next spot is chosen as in run_move_closer.py, except that
  * the first two spots are the room's pre-registered pair, moved to where the unit fits (type P)
  * the close spots are furniture tops (F) and wall mounts (W) instead of the grid of points in the air
  * a wall mount faces away from its wall, a unit on furniture faces the estimate in steps of 45 deg
  * a spot within 0.35 m of the camera is taken by the object the camera is hidden in
  * a third and a fourth close spot are used only while the last one moved the estimate by more than 0.3 m
Results and what they mean: simulation/결과_놓을_수_있는_자리.md

Usage: python3 localization_3d/run_move_closer_real_spots.py <rooms> <condition> <seeds> <cfg> <tag> [options]
       rooms: A | B | C | D | all (without the exam rooms) | room names separated by commas
       condition: design | real2 | design_card | real2_card (_card: the AX210 as measured, with the receiver's rule)
       --close-on F     no wall mount for the close spots (the first two are still the pre-registered pair)
       --first-on F     no wall mount for the first two spots either: the two furniture tops farthest apart, facing the
                        middle of the room; a camera with no unused furniture top left stops there
       --scan-error     what hides a spot from the estimate is taken from a map with the errors of a phone scan
       --close-spots N  measure N close spots for every camera and never stop early.  The spots do not depend on when
                        one stops, so score_real_spots.py --close gives the result of any closing rule up to N spots
Input: <DATA_ROOT>/real_nop/<room>_2g4_s<seed>.npy (raytrace_dense_spots.py --spots real) and
       <DATA_ROOT>/boxes_nop_nocam.npy (make_object_boxes.py nop nocam)
Output: <OUT_ROOT>/<tag>/<cfg>/<room>_2g4_s<seed>.npz (a file that exists is kept and named on the screen)
Environment: NEC_FILES, DATA_ROOT, OUT_ROOT, ENG_CAL_PER_UNIT=1 (one set of calibration errors per unit, as in the
       documents)
Next:  score_real_spots.py"""
import argparse
import os
import sys
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import estimator_engine as E  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers the heads in X.CFG)
import real_spots as PS  # noqa: E402
from run_move_closer import sees  # noqa: E402

BAND = "2g4"
ID0, N_RNG = 3000, 100000       # numbers of the random streams: a spot has the same errors for every camera and order
D_BEST, RANGES, SEP = 0.8, ((0.5, 1.3), (0.3, 2.0), (0.0, 1e9)), np.radians(60.0)
CAM_CLEAR = 0.35                # as realistic_rooms.SPOT_CLEAR
STOP_MOVE, STOP_MIN, STOP_MAX = 0.3, 2, 4       # closing rule: moved less than this (m), fewest and most close spots
FINE = np.arange(-0.25, 0.25 + 1e-9, 0.05)      # fine grid round an estimate (m)


def quant45(a):
    """Direction in steps of 45 deg, 0 .. 7."""
    return int(np.round(a / (np.pi / 4))) % 8


def one_spot(sc, j, yaw, cams):
    """The scene with only spot j, turned to `yaw`, for the cameras `cams`."""
    ps = E.Scene.__new__(E.Scene)
    ps.D, ps.scene_id, ps.band, ps.fc, ps.seed, ps.dims, ps.cams = sc.D, sc.scene_id, sc.band, sc.fc, sc.seed, sc.dims, sc.cams
    ps.nodes, ps.yaw, ps.n_spot, ps.n_cam = sc.nodes[[j]], np.array([yaw]), 1, sc.n_cam
    ps.spot_ids, ps.n_rng = np.array([ID0 + j]), N_RNG
    ps.pair_mask = np.zeros((sc.n_cam, 1), dtype=bool)
    ps.pair_mask[cams, 0] = True
    ps.paths = {k: v[:, [j]] for k, v in sc.paths.items()}
    return ps


def pick(pos, usable, taken, p, used, close, lo, hi):
    """Next spot for the estimate p: (index or -1, range level 0 .. 3 of RANGES or 4 = none, number of spots in that range
    from which p can be seen).  used = all spots of this camera so far, close = the close ones among them."""
    d = np.linalg.norm(pos[:, :2] - p[None, :2], axis=1)
    free = usable & ~taken
    free[list(used)] = False
    for lv, (a, b) in enumerate(RANGES):
        cand = np.nonzero(free & (d >= a) & (d <= b))[0]
        if len(cand):
            break
    if not len(cand):           # only spots the camera's own object takes are left
        free = usable.copy()
        free[list(used)] = False
        cand, lv = np.nonzero(free)[0], 3
        if not len(cand):
            return -1, 4, 0
    vis = np.zeros(len(cand), dtype=bool)
    for n, c in enumerate(cand):
        out = ~np.all((pos[c][None] >= lo) & (pos[c][None] <= hi), axis=1)      # not the box the spot itself is in
        vis[n] = sees(pos[c], p, lo[out], hi[out])
    if vis.any():
        cand = cand[vis]
    if len(close):
        b = np.arctan2(pos[cand, 1] - p[1], pos[cand, 0] - p[0])
        ok = np.ones(len(cand), dtype=bool)
        for j in close:
            bj = np.arctan2(pos[j, 1] - p[1], pos[j, 0] - p[0])
            ok &= np.abs(np.angle(np.exp(1j * (b - bj)))) >= SEP
        if ok.any():
            cand = cand[ok]
    dz = np.abs(pos[cand, 2] - p[2])
    cand = cand[dz <= dz.min() + 1e-6]
    return int(cand[np.argmin(np.abs(d[cand] - D_BEST))]), lv, int(vis.sum())


class Maps:
    """Added likelihood maps of every camera, and what each camera was measured with (for the fine grid)."""

    def __init__(self, sc, cfg, cond, fixed_yaw, dims_est, nec, cache):
        self.sc, self.cond, self.fixed_yaw, self.dims_est, self.nec = sc, cond, fixed_yaw, dims_est, nec
        self.looks, self.est_kw = cfg["looks"], dict(cfg.get("est") or {})
        self.px, self.pn = cache.setdefault("px", {}), cache.setdefault("pn", {})
        self.grid = E.grid_cart(dims_est)
        self.F = np.zeros((sc.n_cam, len(self.grid)), dtype=np.float32)
        self.seen = [[] for _ in range(sc.n_cam)]       # per camera: (data of the looks, believed spot, believed yaw, df)
        self.n_build = 0

    def measure(self, requests):
        """requests: (camera, spot, 45-degree step, or -1 = the fixed direction of the spot)."""
        groups = {}
        for r, j, q in requests:
            groups.setdefault((j, q), []).append(r)
        for (j, q), rows in sorted(groups.items()):
            rows = np.array(sorted(rows))
            yaw = float(self.fixed_yaw[j]) if q < 0 else q * np.pi / 4
            res = E.eval_maps(one_spot(self.sc, j, yaw, rows), self.nec, self.looks, self.cond, est_kw=self.est_kw,
                              grid=self.grid, pats_x=self.px, pats_np=self.pn)
            self.F[rows] += E.to_np(res["spot_ll"][E.xp.asarray(rows), 0])
            Xs, _, df = res["X"]
            for r in rows:
                self.seen[r].append(([Xl[r, 0] for Xl in Xs], res["pos_est"][0], yaw + res["head_est"][0], df))
            self.n_build += 1
            del res
            E.free_gpu()

    def best(self, rows):
        return self.grid[np.argmax(self.F[rows], axis=1)]

    def fine(self, r, c):
        """grid_estimator.refine_tot for camera r and its own spots, round the point c."""
        ekw, use_disp = E.est_options(self.est_kw)
        pts = c[None] + np.stack(np.meshgrid(FINE, FINE, FINE, indexing="ij"), axis=-1).reshape(-1, 3)
        inside = np.all((pts >= 0.03) & (pts <= self.dims_est - 0.03), axis=1)
        g = E.xp.asarray(np.clip(pts, 0.03, self.dims_est - 0.03))
        tot = np.zeros(len(pts))
        for Xs, node, yaw, df in self.seen[r]:
            for li, look in enumerate(self.looks):
                key, yoff, disp = E.look_parts(look)
                yt = yaw + np.radians(yoff)
                est = E.Est(g, E.look_centre(node, yt, disp if use_disp else None), self.dims_est, self.px[(key, BAND)], yt,
                            df, **ekw)
                tot += E.to_np(est.ll(E.xp.asarray(Xs[li])[None]))[0]
                del est
        tot[~inside] = -1e9
        return pts[np.argmax(tot)]


def first_two(pos, typ, dims, on_furniture):
    """(spot, 45-degree step or -1) of the first two spots."""
    if not on_furniture:
        return [(0, -1), (1, -1)]                       # the pre-registered pair comes first in the list of spots
    f = np.nonzero(typ == "F")[0]
    far = np.linalg.norm(pos[f][:, None, :2] - pos[f][None, :, :2], axis=2)
    two = np.unravel_index(np.argmax(np.round(far, 6)), far.shape)
    return [(int(f[i]), quant45(np.arctan2(dims[1] / 2 - pos[f[i], 1], dims[0] / 2 - pos[f[i], 0]))) for i in two]


def run_one(room, seed, cond_name, name, data, boxes, out_dir, nec, cache, close_on, first_on, scan_error, close_spots):
    t0 = time.time()
    cfg, sc, S = X.CFG[name], E.Scene(data), PS.spots_for(room)
    assert np.allclose(S["pos"], sc.nodes), "spots of the ray-traced file differ from real_spots.py"
    pos, typ, nc = S["pos"], S["typ"], sc.n_cam
    cond = E.cond_params(cond_name, BAND)
    cond.update(cfg.get("cond") or {})
    sc.spot_ids, sc.n_rng = ID0 + np.arange(sc.n_spot), N_RNG
    maps = Maps(sc, cfg, cond, S["yaw"], sc.pose(cond, len(cfg["looks"]), "v2")[0], nec, cache)
    lo, hi = PS.scan_map(room, seed) if scan_error else boxes[(room, seed)]
    usable = np.isin(typ, list(close_on))
    taken = np.linalg.norm(sc.cams[:, None] - pos[None], axis=2) < CAM_CLEAR
    ar = np.arange(nc)
    most = close_spots or STOP_MAX
    est, ref = np.zeros((most + 1, nc, 3)), np.full((most + 1, nc, 3), np.nan)
    spot, level, nvis = (np.full((most + 1, nc), -1) for _ in range(3))
    first = first_two(pos, typ, sc.dims, first_on == "F")
    maps.measure([(r, j, q) for j, q in first for r in ar])
    est[0] = maps.best(ar)
    used, close = [{j for j, _ in first} for _ in ar], [[] for _ in ar]
    active, n_close = np.ones(nc, dtype=bool), np.full(nc, most)
    for k in range(1, most + 1):
        est[k], ref[k] = est[k - 1], ref[k - 1]         # a camera that has stopped keeps its last estimate
        requests = []
        for r in np.nonzero(active)[0]:
            p = est[k - 1, r]
            j, level[k, r], nvis[k, r] = pick(pos, usable, taken[r], p, used[r], close[r], lo, hi)
            if j < 0:                                   # nothing left to stand on
                n_close[r], active[r] = k - 1, False
                continue
            spot[k, r] = j
            used[r].add(j)
            close[r].append(j)
            free_yaw = np.isnan(S["yaw"][j])
            requests.append((r, j, quant45(np.arctan2(p[1] - pos[j, 1], p[0] - pos[j, 0])) if free_yaw else -1))
        rows = np.nonzero(active)[0]
        if not len(rows):
            continue
        maps.measure(requests)
        est[k, rows] = maps.best(rows)
        if k >= STOP_MIN:
            for r in rows:
                ref[k, r] = maps.fine(r, est[k, r])
            if not close_spots:
                stop = rows[np.linalg.norm(est[k, rows] - est[k - 1, rows], axis=1) <= STOP_MOVE]
                n_close[stop], active[stop] = k, False
    dist = np.where(spot >= 0, np.linalg.norm(pos[spot] - sc.cams[None], axis=2), np.nan)
    out = dict(cams=sc.cams, spots=pos, typ=typ.astype(str), dims=sc.dims, scene=room, band=BAND, seed=seed, cfg=name,
               cond=cond_name, close_on=close_on, first_on=first_on, est_pair=est[0].astype(np.float32), kst=n_close,
               level=level, nvis=nvis, spot=spot, first=np.array(first), dist=dist, n_build=maps.n_build)
    for k in range(most + 1):
        out[f"est_pair_{k}"] = est[k].astype(np.float32)
        if k >= STOP_MIN:
            out[f"ref_pair_{k}"] = ref[k].astype(np.float32)
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(out_dir, f"{room}_{BAND}_s{seed}.npz")
    np.savez(fp + ".tmp.npz", **out)
    os.replace(fp + ".tmp.npz", fp)
    share = lambda p: 100 * np.mean(np.linalg.norm(p - sc.cams, axis=1) <= 0.5)  # noqa: E731
    last = "all spots" if close_spots else "closing rule"
    return (f"[{time.time() - t0:6.1f}s] {name} {room:12s} {BAND} s{seed} | 3D<=0.5 m % first two {share(est[0]):5.1f}  "
            f"+1 {share(est[1]):5.1f}  +2 {share(ref[2]):5.1f}  {last} {share(ref[n_close, ar]):5.1f} "
            f"({2 + n_close.mean():.2f} spots)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("rooms")
    ap.add_argument("cond")
    ap.add_argument("seeds")
    ap.add_argument("cfg")
    ap.add_argument("tag")
    ap.add_argument("--close-on", default="FW", choices=("FW", "F"))
    ap.add_argument("--first-on", default="P", choices=("P", "F"))
    ap.add_argument("--scan-error", action="store_true")
    ap.add_argument("--close-spots", type=int, default=0, choices=range(0, 9), metavar="N")
    a = ap.parse_args()
    rooms = R.known("room with real spots", R.scenes_of(a.rooms, exam=False), [s for s in R.REAL_SCENES if s not in R.EXAM])
    R.known("condition", a.cond, E.CONDITIONS)
    R.known("head configuration", a.cfg, X.CFG)
    data_root = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
    out_dir = os.path.join(os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d"), a.tag, a.cfg)
    jobs = []
    for room in rooms:
        for s in [int(v) for v in a.seeds.split(",")]:
            fp = os.path.join(out_dir, f"{room}_{BAND}_s{s}.npz")
            if os.path.exists(fp):
                print("kept (exists)", fp, flush=True)
            else:
                jobs.append((room, s, os.path.join(data_root, "real_nop", f"{room}_{BAND}_s{s}.npy")))
    X.stop_if_missing([j[2] for j in jobs], "make them with raytrace_dense_spots.py --spots real")
    boxes = os.path.join(data_root, "boxes_nop_nocam.npy")
    X.stop_if_missing([] if a.scan_error else [boxes], "make it with make_object_boxes.py nop nocam")
    boxes = None if a.scan_error else np.load(boxes, allow_pickle=True).item()
    nec, cache = X.load_nec(), {}
    for room, s, data in jobs:
        print(run_one(room, s, a.cond, a.cfg, data, boxes, out_dir, nec, cache, a.close_on, a.first_on, a.scan_error,
                      a.close_spots), flush=True)
    print("REAL_SPOTS_DONE", a.tag, a.cfg, a.close_on, a.first_on, flush=True)


if __name__ == "__main__":
    main()
