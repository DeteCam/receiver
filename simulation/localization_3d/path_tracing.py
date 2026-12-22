"""Ray tracing between the cameras and the receiver spots of one room, shared by raytrace_rooms.py and
raytrace_dense_spots.py.  Not a program: trace_links() turns a finished scene, the camera positions and orientations and
the spots into the path table that is stored.

Solver: Sionna RT PathSolver, up to 4 bounces, refraction, diffraction, diffuse reflection, 100000 samples per source.
The strongest scene_builder.KEEP_PATHS paths of every link are kept.  Two runs of the same scene give slightly
different paths.
"""
import numpy as np
import mitsuba as mi
import sionna.rt as rt

import scene_builder as G


def trace_links(scene, cams, oris, nodes):
    """paths dict (camera, spot, ..., path): a (theta- and phi-polarised at the spot), tau, th, ph."""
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
    return {key: np.concatenate([p[key] for p in parts], axis=1) for key in parts[0]}
