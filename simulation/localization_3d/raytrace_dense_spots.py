"""Step 1b of the simulation: ray-traced paths to the receiver spots the close measurement can choose from.
Room, cameras, concealment and solver settings are those of raytrace_rooms.py; only the receiver spots differ:
  --spots grid  points in the air for run_move_closer.py: x, y every 0.6 m (centred in the room, at least 0.25 m from the
                walls), heights 0.6 / 1.25 / 1.9 m, kept when a 0.3 m cube around the point touches no object and the
                column down to the floor is free
  --spots real  furniture tops and wall mounts for run_move_closer_real_spots.py (rules: real_spots.py)
Output: <root>/dense_<variant>/<scene>_<band>_s<seed>.npy for the grid, <root>/real_<variant>/... for the real spots
        (same keys as raytrace_rooms.py; node_yaw = 0, set at use).
        A file that exists is kept and named on the screen.  --limit n (a quick test with the first n spots) writes
        <scene>_<band>_s<seed>_first<n>.npy, which no other script reads.
Run:    PYTHONHASHSEED=0 python3 localization_3d/raytrace_dense_spots.py --scenes motel_a,... --bands 2g4 --seeds 0,1,2
        [--spots real]
        --scenes: A | B | C | D | all | room names separated by commas"""
import argparse
import os
import sys
import tempfile
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_builder as G  # noqa: E402
import real_spots  # noqa: E402
import realistic_rooms as R  # noqa: E402
from path_tracing import trace_links  # noqa: E402
from room_metadata import scene_rng  # noqa: E402

PITCH, HEIGHTS, WALL = 0.6, R.DENSE_HEIGHTS, 0.25
FOLDER = {"grid": "dense", "real": "real"}


def dense_nodes(dims, boxes):
    L, W, H = dims
    solid = [bx for bx in boxes if bx[2] != "body"]
    axis = lambda S: S / 2 + (np.arange(int(np.floor((S - 2 * WALL) / PITCH)) + 1)  # noqa: E731
                              - (int(np.floor((S - 2 * WALL) / PITCH))) / 2) * PITCH
    off = np.array([(dx, dy, dz) for dx in (-0.15, 0.0, 0.15) for dy in (-0.15, 0.0, 0.15) for dz in (-0.15, 0.0, 0.15)])
    out = []
    for z in HEIGHTS:
        if z > H - 0.3:
            continue
        for x in axis(L):
            for y in axis(W):
                p = np.array([x, y, z])
                if any(G._inside_any(p + o, solid, margin=0.0) for o in off):
                    continue
                if any(G._inside_any(np.array([x, y, zz]), solid, margin=0.05) for zz in np.arange(0.15, z, 0.1)):
                    continue
                out.append(p)
    return np.array(out, dtype=np.float64)


def spots_of(kind, scene_id, dims, boxes):
    return dense_nodes(dims, boxes) if kind == "grid" else real_spots.spots_for(scene_id)["pos"]


def trace(scene_id, band, seed, variant, root, kind="grid", limit=None):
    fc = R.BANDS[band]
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="detecam_dense_") as mdir:
        rng = scene_rng(scene_id, seed)
        b, dims, spots, cams, types, refl, boxes, conceal = R.build_real(scene_id, fc, rng, mdir, variant)
        oris = [rng.uniform(0, np.pi, 3) for _ in range(len(cams))]
        ref = os.path.join(root, variant, f"{scene_id}_{band}_s{seed}.npy")
        if os.path.exists(ref):                               # same cameras as the stored file of the hand-placed spots
            D0 = np.load(ref, allow_pickle=True).item()
            assert np.allclose(D0["cams"], cams, atol=1e-9), "cameras differ from the stored file"
        scene = b.finalize()
        nodes = spots_of(kind, scene_id, dims, boxes)
        if limit:
            nodes = nodes[:limit]
        paths = trace_links(scene, cams, oris, nodes)
    D = dict(scene_id=scene_id, band=band, fc=fc, seed=seed, dims=np.array(dims, dtype=np.float64), nodes=nodes,
             node_yaw=np.zeros(len(nodes)), node_labels=[f"g{j}" for j in range(len(nodes))],
             node_types=["G"] * len(nodes), node_notes=[None] * len(nodes), variant=variant, cams=np.asarray(cams),
             cam_types=types, conceal=conceal, user_reflectors=refl, paths=paths)
    if kind == "grid":
        D["dense"] = dict(pitch=PITCH, heights=HEIGHTS, wall=WALL)
    od = os.path.join(root, f"{FOLDER[kind]}_{variant}")
    os.makedirs(od, exist_ok=True)
    fp = os.path.join(od, f"{scene_id}_{band}_s{seed}{f'_first{limit}' if limit else ''}.npy")
    np.save(fp + ".tmp.npy", D, allow_pickle=True)
    os.replace(fp + ".tmp.npy", fp)
    print(f"[RT-{FOLDER[kind]} {variant}] {scene_id:13s} {band} s{seed} | spots {len(nodes)} | {time.time() - t0:6.1f}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--spots", default="grid", choices=tuple(FOLDER))
    ap.add_argument("--variant", default="nop")
    ap.add_argument("--scenes", default="motel_a,pension_a,restroom_d,fitting_a")
    ap.add_argument("--bands", default="2g4")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--root", default=os.path.join(os.path.dirname(HERE), "data_real"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--count", action="store_true", help="only print the number of spots per room")
    args = ap.parse_args()
    scenes = R.scenes_of(args.scenes)
    R.known("room variant", args.variant, R.VARIANTS)
    for bd in R.known("band", args.bands.split(","), R.BANDS):
        for s in [int(x) for x in args.seeds.split(",")]:
            for sc in scenes:
                if args.count:
                    with tempfile.TemporaryDirectory(prefix="detecam_dense_") as mdir:
                        b, dims, spots, cams, types, refl, boxes, conceal = R.build_real(
                            sc, 2.437e9, scene_rng(sc, s), mdir, args.variant)
                        n = spots_of(args.spots, sc, dims, boxes)
                        print(sc, s, dims, "spots", len(n), "per height",
                              {float(z): int(c) for z, c in zip(*np.unique(np.round(n[:, 2], 2), return_counts=True))})
                    continue
                fp = os.path.join(args.root, f"{FOLDER[args.spots]}_{args.variant}", f"{sc}_{bd}_s{s}.npy")
                if os.path.exists(fp) and not args.limit:
                    print("kept (exists)", fp, flush=True)
                    continue
                trace(sc, bd, s, args.variant, args.root, args.spots, limit=args.limit or None)
    print("RT_DENSE_DONE", args.spots, args.variant, args.scenes, args.bands, args.seeds, flush=True)
