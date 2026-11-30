"""Legacy rotating plate on the new rooms in 3D (plan sim/plan_20261130_3d_heads.md, addition 3 B).  [simulation]
Same plate model as plate_pos.py / plan_20261126_plate.md: receiver-legacy sim/rt, tilt18 whole-curve matching against
the device reference curves with the polarisation fitted, 100 packets/s, SNR 30 dB, pose error 5 cm / 3 deg, the
device standing still for every camera of a spot.  Here it runs on the data_real/nop paths at every receiver spot of
real_scenes.SPOTS and is scored on the same fine 3D grid as the heads (cart 0.25 m, 16 heights).  The per-spot score
maps are stored like exp_real's ll_all (max-normalised float16 + ll_max), so analyze_3d.py reads them in 'one' mode.
Usage: python3 mysim/plate_real.py <scenes> <seeds> <out pkl>"""
import os
import sys
import time
import pickle
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import plate_eval as PE  # noqa: E402
import plate_pos as PP  # noqa: E402
import my_eval as E  # noqa: E402

R, K = PE.R, PE.K
ROOT = "/opt/detecam/sim"
Z16 = tuple(float(v) for v in np.linspace(0.04, 0.98, 16))


def templates_c(pat, Xdev, frames):
    """plate_pos.templates, frame by frame, kept only as centred float32 templates (pol, N, B) and their squared
    norms (pol, N) to save memory (the float64 stack of 18 frames is ~1.4 GB on a fine grid)."""
    out = []
    for yaw, tilt in frames:
        d, th_hat, ph_hat = R.sph_v(Xdev - R.antenna_pos(yaw, tilt))
        g = pat.world(yaw, R.frame(yaw, tilt), d, th_hat, ph_hat)
        g = 0.5 * (g + np.roll(g, -1, 0))
        T = np.stack([10 * np.log10(np.abs(a * g[:, :, 0] + b * g[:, :, 1]) ** 2 + 1e-30) for a, b in R.POLS])  # [pol, 72, N]
        Tc = (T - T.mean(1, keepdims=True)).astype(np.float32)
        del T, g
        out.append((np.ascontiguousarray(Tc.transpose(0, 2, 1)), (Tc ** 2).sum(1)))
    return out


def score_batch(pre, curves_all):
    """plate_pos.score for many cameras at once (same result): gain = 2 al m.Tc - al^2 |Tc|^2 with
    al = clip(m.Tc / |Tc|^2, 0, 1.2), summed over frames, best polarisation.  A frame where a camera's curve has empty
    bins uses the original masked form (templates centred again over the filled bins)."""
    n_cam = len(curves_all)
    P, N, B = pre[0][0].shape
    sp = np.zeros((n_cam, P, N), np.float32)
    for f, (TcT, nT) in enumerate(pre):
        lv = np.stack([curves_all[c][f][1] for c in range(n_cam)]).astype(np.float64)
        full = np.isfinite(lv).all(1)
        if full.any():
            m = lv[full] - lv[full].mean(1, keepdims=True)                      # (c, B)
            dot = (TcT.reshape(P * N, B) @ m.T.astype(np.float32)).reshape(P, N, -1).transpose(2, 0, 1)
            al = np.clip(dot / np.maximum(nT, 1e-9)[None], 0.0, 1.2)
            sp[full] += 2 * al * dot - al * al * nT[None]
        for c in np.where(~full)[0]:
            ok = np.isfinite(lv[c])
            if ok.sum() < 36:
                continue
            mm = lv[c, ok] - lv[c, ok].mean()
            Tk = TcT[:, :, ok].astype(np.float64)                               # (pol, N, b)
            Tk = Tk - Tk.mean(2, keepdims=True)
            a2 = np.clip(np.einsum("pnb,b->pn", Tk, mm) / np.maximum((Tk ** 2).sum(2), 1e-9), 0.0, 1.2)
            sp[c] += ((mm ** 2).sum() - ((mm[None, None, :] - a2[:, :, None] * Tk) ** 2).sum(2)).astype(np.float32)
    return sp.max(1) / 160.0


def run_scene(sc, seed, pat, frames):
    D = np.load(os.path.join(ROOT, "data_real", "nop", f"{sc}_2g4_s{seed}.npy"), allow_pickle=True).item()
    cams = np.asarray(D["cams"], float)
    dims = np.asarray(D["dims"], float)
    nodes = np.asarray(D["nodes"], float)
    grid = E.grid_cart(dims, step=0.25, zfracs=Z16)
    P = D["paths"]
    n_cam, n_sp = len(cams), len(nodes)
    LL = np.zeros((n_cam, n_sp, len(grid)), np.float16)
    LLmax = np.zeros((n_cam, n_sp), np.float32)
    npos_est = np.zeros_like(nodes)
    o = PE.origin(frames)
    for n in range(n_sp):
        node = nodes[n]
        rs = np.random.default_rng(PE.crc("platereal", sc, seed, n))
        head = float(rs.uniform(0, 360))
        base = node - R.rotz(o, head)
        pose = (base + rs.normal(0, 0.05, 3) * np.array([1, 1, 0.5]), head + rs.normal(0, 3.0))
        npos_est[n] = pose[0] + R.rotz(o, pose[1])
        pre = templates_c(pat, K.to_dev(grid, pose), frames)
        curves_all = []
        for r in range(n_cam):
            rng = np.random.default_rng(PE.crc("platereal", sc, seed, n, r))
            pr = (P["a"][r, n, 0], P["a"][r, n, 1], P["tau"][r, n], P["th"][r, n], P["ph"][r, n])
            w = PE.WallWorld(rng, pr, node, cams[r], D["fc"], frames, pat)
            w.head, w.base = head, base                     # the device stands still for every camera of the spot
            curves = []
            for y, t in frames:
                tt, C, rec = w.packets(y, t)
                curves.append(R.power_curve(tt, C, rec))
            curves_all.append(curves)
        S = score_batch(pre, curves_all)
        for r in range(n_cam):
            LLmax[r, n] = float(S[r].max())
            LL[r, n] = (S[r] - S[r].max()).astype(np.float16)
    meta = dict(cams=cams, nodes=nodes, dims=tuple(float(v) for v in dims), cam_types=list(D["cam_types"]))
    out = {"PLATE": dict(ll_all=LL, ll_max=LLmax, grid=grid.astype(np.float32), node_pos_est=npos_est.astype(np.float32))}
    return meta, out


def main():
    scenes = sys.argv[1].split(",")
    seeds = [int(x) for x in sys.argv[2].split(",")]
    outp = sys.argv[3] if os.path.isabs(sys.argv[3]) else os.path.join(ROOT, "results", sys.argv[3])
    pat = R.Pattern()
    frames = R.PLANS["tilt18"]
    t0 = time.time()
    for s in seeds:
        for sc in scenes:
            key = (sc, "2g4", s)
            if os.path.exists(outp):
                with open(outp, "rb") as f:
                    if key in pickle.load(f):
                        continue
            meta, out = run_scene(sc, s, pat, frames)
            E._save_merged(outp, key, meta, out)
            print(f"[{time.time() - t0:7.0f}s] {sc:12s} s{s} plate done", flush=True)
    print("PLATE_REAL_DONE", scenes, seeds, flush=True)


if __name__ == "__main__":
    main()
