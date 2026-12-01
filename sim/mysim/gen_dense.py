"""Ray-traced data for a dense grid of receiver spots in the realistic rooms ("move closer and measure again").
Plan: sim/plan_20261201_3d_best.md, section "추가 1".  Room, cameras, concealment and solver settings are those of
mysim/gen_real.py; only the receiver spots differ:
  x, y every 0.6 m (centred in the room, at least 0.25 m from the walls), heights 0.6 / 1.25 / 1.9 m, kept when a 0.3 m
  cube around the point touches no object and the column down to the floor is free (a stand can be put there).
Output: <root>/dense_<variant>/<scene>_<band>_s<seed>.npy  (same keys as gen_real.py; node_yaw = 0, set at use).
Run: PYTHONHASHSEED=0 python3 mysim/gen_dense.py --scenes motel_a,... --bands 2g4 --seeds 0,1,2"""
import argparse
import os
import sys
import tempfile
import time
import numpy as np
import mitsuba as mi
import sionna.rt as rt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v1_ring"))
sys.path.insert(0, HERE)
import gen_scenes as G  # noqa: E402
import real_scenes as R  # noqa: E402
from real_meta import scene_rng  # noqa: E402

PITCH, HEIGHTS, WALL = 0.6, (0.6, 1.25, 1.9), 0.25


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


def trace(scene_id, band, seed, variant, root, limit=None):
    fc = 2.437e9 if band == "2g4" else 5.220e9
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
        nodes = dense_nodes(dims, boxes)
        if limit:
            nodes = nodes[:limit]
        scene.rx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="dipole", polarization="V")
        scene.tx_array = rt.PlanarArray(num_rows=1, num_cols=1, pattern="iso", polarization="VH")
        for i, p in enumerate(cams):
            scene.add(rt.Receiver(f"c{i}", position=mi.Point3f(*map(float, p)), orientation=mi.Point3f(*map(float, oris[i]))))
        ps = rt.PathSolver()
        parts = []
        chunk = 8
        for c0 in range(0, len(nodes), chunk):
            names = []
            for j in range(c0, min(c0 + chunk, len(nodes))):
                scene.add(rt.Transmitter(f"s{j}", position=mi.Point3f(*map(float, nodes[j]))))
                names.append(f"s{j}")
            paths = ps(scene, synthetic_array=False, max_depth=4, samples_per_src=100000, refraction=True,
                       diffraction=True, edge_diffraction=True, diffuse_reflection=True, max_num_paths_per_src=300000)
            a, tau = paths.cir(out_type="numpy", normalize_delays=False)
            a = a[:, 0, :, :, :, 0]
            tau = tau[:, 0, :, 0, :]
            th = paths.theta_t.numpy()[:, 0, :, 0, :]
            ph = paths.phi_t.numpy()[:, 0, :, 0, :]
            pw = (np.abs(a) ** 2).sum(axis=2)
            k = min(G.KEEP_PATHS, pw.shape[-1])
            idx = np.argsort(-pw, axis=-1)[..., :k]
            take = lambda arr: np.take_along_axis(arr, idx, axis=-1)  # noqa: E731
            part = dict(a=np.stack([take(a[:, :, 0]), take(a[:, :, 1])], axis=2).astype(np.complex64),
                        tau=take(tau).astype(np.float64), th=take(th).astype(np.float32), ph=take(ph).astype(np.float32))
            if k < G.KEEP_PATHS:
                padw = G.KEEP_PATHS - k
                for key in part:
                    pad = [(0, 0)] * (part[key].ndim - 1) + [(0, padw)]
                    part[key] = np.pad(part[key], pad)
            parts.append(part)
            for nm in names:
                scene.remove(nm)
            del paths
    D = dict(scene_id=scene_id, band=band, fc=fc, seed=seed, dims=np.array(dims, dtype=np.float64), nodes=nodes,
             node_yaw=np.zeros(len(nodes)), node_labels=[f"g{j}" for j in range(len(nodes))],
             node_types=["G"] * len(nodes), node_notes=[None] * len(nodes), variant=variant, cams=np.asarray(cams),
             cam_types=types, conceal=conceal, user_reflectors=refl, dense=dict(pitch=PITCH, heights=HEIGHTS, wall=WALL),
             paths={key: np.concatenate([p[key] for p in parts], axis=1) for key in parts[0]})
    od = os.path.join(root, f"dense_{variant}")
    os.makedirs(od, exist_ok=True)
    fp = os.path.join(od, f"{scene_id}_{band}_s{seed}.npy")
    np.save(fp + ".tmp.npy", D, allow_pickle=True)
    os.replace(fp + ".tmp.npy", fp)
    print(f"[RT-dense {variant}] {scene_id:13s} {band} s{seed} | spots {len(nodes)} | {time.time() - t0:6.1f}s", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="nop")
    ap.add_argument("--scenes", default="motel_a,pension_a,restroom_d,fitting_a")
    ap.add_argument("--bands", default="2g4")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--root", default=os.path.join(os.path.dirname(HERE), "data_real"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--count", action="store_true", help="only print the number of spots per room")
    args = ap.parse_args()
    for bd in args.bands.split(","):
        for s in [int(x) for x in args.seeds.split(",")]:
            for sc in args.scenes.split(","):
                if args.count:
                    with tempfile.TemporaryDirectory(prefix="detecam_dense_") as mdir:
                        b, dims, spots, cams, types, refl, boxes, conceal = R.build_real(
                            sc, 2.437e9, scene_rng(sc, s), mdir, args.variant)
                        n = dense_nodes(dims, boxes)
                        print(sc, s, dims, "spots", len(n), "per height", [int(np.sum(np.isclose(n[:, 2], z))) for z in HEIGHTS])
                    continue
                if os.path.exists(os.path.join(args.root, f"dense_{args.variant}", f"{sc}_{bd}_s{s}.npy")):
                    continue
                trace(sc, bd, s, args.variant, args.root, limit=args.limit or None)
    print("RT_DENSE_DONE", args.variant, args.scenes, args.bands, args.seeds, flush=True)
