"""Step 1 of the simulation: ray-traced paths from every camera to the hand-placed receiver spots of the realistic
rooms (realistic_rooms.py; spots = room_tables.SPOTS: wall hook, furniture top, table height, bathroom).
Variants: base (people as designed) | nop (nobody) | op1 (one operator).  Solver settings: path_tracing.py.
Run:    python3 localization_3d/raytrace_rooms.py --variants nop --scenes A --bands 2g4,5g --seeds 0,1,2
        --scenes: A | B | C | D | all | room names separated by commas
Output: <root>/<variant>/<scene>_<band>_s<seed>.npy  (a file that exists is kept and named on the screen)
Next:   run_room_localization.py; raytrace_dense_spots.py for run_move_closer.py"""
import argparse
import os
import sys
import tempfile
import time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene_builder as G  # noqa: E402
import realistic_rooms as R  # noqa: E402
from path_tracing import trace_links  # noqa: E402
from room_metadata import scene_rng  # noqa: E402


def trace(scene_id, band, seed, variant, out_dir):
    fc = R.BANDS[band]
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="detecam_real_") as mdir:
        rng = scene_rng(scene_id, seed)
        b, dims, spots, cams, types, refl, boxes, conceal = R.build_real(scene_id, fc, rng, mdir, variant)
        oris = [rng.uniform(0, np.pi, 3) for _ in range(len(cams))]
        scene = b.finalize()
        nodes = np.array([s[1:4] for s in spots], dtype=np.float64)
        yaws = np.radians([s[4] for s in spots])
        paths = trace_links(scene, cams, oris, nodes)
    D = dict(scene_id=scene_id, band=band, fc=fc, seed=seed, dims=np.array(dims, dtype=np.float64), nodes=nodes,
             node_yaw=yaws, node_labels=[s[0] for s in spots], node_types=[s[5] for s in spots], node_notes=[None] * len(spots),
             variant=variant, cams=np.asarray(cams), cam_types=types, conceal=conceal, user_reflectors=refl,
             paths=paths)
    os.makedirs(out_dir, exist_ok=True)
    np.save(os.path.join(out_dir, f"{scene_id}_{band}_s{seed}.npy"), D, allow_pickle=True)
    npath = float(np.mean((np.abs(D["paths"]["a"]) ** 2).sum(axis=2) > 1e-24) * G.KEEP_PATHS)
    print(f"[RT-real {variant}] {scene_id:13s} {band} s{seed} | {time.time() - t0:5.1f}s paths/link {npath:.0f}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="nop")
    ap.add_argument("--scenes", default="A")
    ap.add_argument("--bands", default="2g4,5g")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--root", default=os.path.join(os.path.dirname(HERE), "data_real"))
    args = ap.parse_args()
    scenes = R.scenes_of(args.scenes)
    variants = R.known("room variant", args.variants.split(","), R.VARIANTS)
    for var in variants:
        for bd in R.known("band", args.bands.split(","), R.BANDS):
            for sc in scenes:
                for s in [int(x) for x in args.seeds.split(",")]:
                    od = os.path.join(args.root, var)
                    if os.path.exists(os.path.join(od, f"{sc}_{bd}_s{s}.npy")):
                        print("kept (exists)", os.path.join(od, f"{sc}_{bd}_s{s}.npy"), flush=True)
                        continue
                    trace(sc, bd, s, var, od)
    print("RT_REAL_DONE", args.variants, args.scenes, args.bands, args.seeds, flush=True)
