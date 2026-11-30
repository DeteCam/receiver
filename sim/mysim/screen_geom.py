"""Stage 1 of sim/plan_20261130_3d_heads.md, addition 1: ideal geometry screening.  [simulation, no room]
Identical elements (their common pattern cancels), positions only.  One plane wave, element/reference ratios known up
to one complex factor per pose (same assumption as the estimator).  Per direction:
  * sqrt(CRB) of elevation and of azimuth arc (deg) at an SNR of 20 dB per element (relative numbers),
  * PSL: largest normalised correlation with any direction at least 15 deg away (ambiguity / sidelobe) -- the rule
    metric fixed in the plan; at 2.4 GHz it mostly measures the width of the main lobe of a 1-lambda head,
  * PSLlm: highest LOCAL maximum of the correlation more than 20 deg from the truth (true secondary peak; local maxima
    on a near-uniform Fibonacci grid of 8000 directions, 8 nearest neighbours) -- added after the first run,
  * mirror: correlation with the up/down mirror direction (same azimuth, opposite elevation), |el| >= 10 deg.
Several poses (nod) add their Fisher information; their correlations are combined as the root mean square.
Usage: python3 mysim/screen_geom.py [out txt]"""
import sys
import numpy as np

C0 = 299.792458  # mm * GHz
SNR = 100.0       # 20 dB per element (relative scale only)
BANDS = (("2g4", 2.437), ("5g", 5.22))


def ring(n, d, z=0.0, rot_deg=0.0):
    a = np.radians(rot_deg) + 2 * np.pi * np.arange(n) / n
    return np.stack([d / 2 * np.cos(a), d / 2 * np.sin(a), np.full(n, float(z))], axis=1)


def zigzag(d, dz, n=16):
    p = ring(n, d)
    p[:, 2] = np.where(np.arange(n) % 2 == 0, dz, -dz)
    return p


def roty(p, deg):
    t = np.radians(deg)
    R = np.array([[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]])
    return p @ R.T


def vgrid(nx, nz, s):
    xs = (np.arange(nx) - (nx - 1) / 2) * s
    zs = (np.arange(nz) - (nz - 1) / 2) * s
    X, Z = np.meshgrid(xs, zs, indexing="ij")
    return np.stack([X.ravel(), np.zeros(X.size), Z.ravel()], axis=1)


def heads():
    H = {}
    f120 = ring(16, 120)
    H["F120"] = dict(poses=[f120], front=False)
    H["F120N"] = dict(poses=[roty(f120, -20), f120, roty(f120, 20)], front=False, motor=True)
    for dz in (25, 40, 60):
        H[f"Z{dz}"] = dict(poses=[zigzag(120, dz)], front=False)
    for dz in (40, 60):
        H[f"C{dz}"] = dict(poses=[np.vstack([ring(8, 120, -dz), ring(8, 120, dz)])], front=False)
    H["T40"] = dict(poses=[np.vstack([ring(8, 120, -40), ring(8, 70, 40, 22.5)])], front=False)
    H["D3"] = dict(poses=[np.vstack([ring(8, 120, -40), ring(6, 80, 10, 30), ring(2, 30, 50)])], front=False)
    hor = ring(8, 120, 0, 22.5)
    b = np.radians(22.5 + 45 * np.arange(8))
    ver = np.stack([60 * np.cos(b), np.zeros(8), 60 * np.sin(b)], axis=1)
    H["X8"] = dict(poses=[np.vstack([hor, ver])], front=False)
    # buildable X8 for the NEC dipole proxy: vertical-ring elements moved 10 mm out / in alternately so that no two
    # vertical dipoles share a line (stage-2 table d120_16x8)
    rj = 60.0 + np.where(np.arange(8) % 2 == 0, 10.0, -10.0)
    verj = np.stack([rj * np.cos(b), np.zeros(8), rj * np.sin(b)], axis=1)
    H["X8j"] = dict(poses=[np.vstack([hor, verj])], front=False)
    mast = np.stack([np.zeros(4), np.zeros(4), np.array([-60.0, -20, 20, 60])], axis=1)
    H["M4"] = dict(poses=[np.vstack([ring(12, 120), mast])], front=False)
    v44 = vgrid(4, 4, 40.0)
    H["V44w"] = dict(poses=[v44], front=True)       # on a wall, facing +y
    H["V44t"] = dict(poses=[v44], front=False)      # same head standing on a table
    xs = np.arange(8) * 25.0
    L = np.vstack([np.stack([xs, np.zeros(8), np.zeros(8)], axis=1),
                   np.stack([np.zeros(8), np.zeros(8), 25.0 + np.arange(8) * 25.0], axis=1)])
    L -= L.mean(axis=0)
    H["L8w"] = dict(poses=[L], front=True)
    H["F120T45"] = dict(poses=[roty(f120, 45)], front=False)
    # addition 2 (research-derived, 2026-11-30 22:40): multi-level rings, wall-parallel ring, manual flip, 32 elements
    r4 = ring(16, 120); r4[:, 2] = np.array([-40.0, 5.0, -22.0, 40.0] * 4)
    H["R4L"] = dict(poses=[r4], front=False)
    bitrev = [0, 8, 4, 12, 2, 10, 6, 14, 1, 9, 5, 13, 3, 11, 7, 15]
    hl = ring(16, 120); hl[:, 2] = np.linspace(-40.0, 40.0, 16)[bitrev]
    H["HEL16"] = dict(poses=[hl], front=False)
    a16 = 2 * np.pi * np.arange(16) / 16
    vring = np.stack([60 * np.cos(a16), np.zeros(16), 60 * np.sin(a16)], axis=1)   # ring parallel to a wall (x-z)
    H["F120Vw"] = dict(poses=[vring], front=True)
    H["FLIP"] = dict(poses=[f120, vring], front=False)                               # flat, then stood up by hand
    r4o = ring(16, 180, 0.0, 11.25); r4o[:, 2] = np.array([22.0, -5.0, 40.0, -40.0] * 4)
    H["R4L32"] = dict(poses=[np.vstack([r4, r4o])], front=False)
    a16b = np.radians(11.25 + 22.5 * np.arange(16))
    rjj = 60.0 + np.where(np.arange(16) % 2 == 0, 12.0, -12.0)
    H["X16j"] = dict(poses=[np.vstack([ring(16, 120), np.stack([rjj * np.cos(a16b), np.zeros(16), rjj * np.sin(a16b)], axis=1)])],
                     front=False)
    H["S1616"] = dict(poses=[np.vstack([ring(16, 120, 40.0), ring(16, 120, -40.0, 11.25)])], front=False)
    return H


def unit(az, el):
    return np.stack([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)], axis=-1)


def steer(P, U, k):
    return np.exp(1j * k * (U @ P.T))  # (dirs, N)


def min_spacing(P):
    d = np.linalg.norm(P[:, None, :] - P[None, :, :], axis=2)
    d[np.diag_indices(len(P))] = np.inf
    return d.min()


def crb(poses, az, el, k):
    U = unit(az, el)
    du_az = np.stack([-np.cos(el) * np.sin(az), np.cos(el) * np.cos(az), np.zeros_like(az)], axis=-1)
    du_el = np.stack([-np.sin(el) * np.cos(az), -np.sin(el) * np.sin(az), np.cos(el)], axis=-1)
    J = np.zeros(az.shape + (2, 2))
    for P in poses:
        a = steer(P, U, k)                                  # (M, N)
        D = np.stack([1j * k * (du_az @ P.T) * a, 1j * k * (du_el @ P.T) * a], axis=-1)  # (M, N, 2)
        N = P.shape[0]
        proj = np.einsum("mn,mnk->mk", a.conj(), D) / N      # a^H D / N
        PD = D - a[..., None] * proj[:, None, :]
        J += 2 * SNR * np.real(np.einsum("mnk,mnl->mkl", D.conj(), PD))
    out = np.full(az.shape + (2,), 90.0)
    for i in range(len(az)):
        try:
            Ci = np.linalg.inv(J[i])
            v = np.sqrt(np.clip(np.diag(Ci), 0, None))
            out[i] = np.degrees([v[0] * np.cos(el[i]), v[1]])
        except np.linalg.LinAlgError:
            pass
    return np.minimum(out, 90.0)


def corr(poses, U1, U2, k):
    acc = 0.0
    for P in poses:
        A1 = steer(P, U1, k)
        A2 = steer(P, U2, k)
        acc = acc + (np.abs(A1.conj() @ A2.T) / P.shape[0]) ** 2
    return np.sqrt(acc / len(poses))


def screen(h, k):
    poses = h["poses"]
    az_t, el_t = np.meshgrid(np.radians(np.arange(0, 360, 10)), np.radians(np.arange(-60, 86, 5)), indexing="ij")
    az_t, el_t = az_t.ravel(), el_t.ravel()
    if h["front"]:
        keep = np.sin(az_t) * np.cos(el_t) > 0.17     # in front of the wall (at least 10 deg off the wall plane)
        az_t, el_t = az_t[keep], el_t[keep]
    s = crb(poses, az_t, el_t, k)
    azc, elc = np.meshgrid(np.radians(np.arange(0, 360, 2)), np.radians(np.arange(-88, 89, 2)), indexing="ij")
    Uc = unit(azc.ravel(), elc.ravel())
    if h["front"]:
        Uc = Uc[Uc[:, 1] > 0]
    Ut = unit(az_t, el_t)
    psl = np.empty(len(az_t))
    for i0 in range(0, len(az_t), 64):
        sl = slice(i0, i0 + 64)
        C = corr(poses, Ut[sl], Uc, k)
        far = (Ut[sl] @ Uc.T) < np.cos(np.radians(15))
        psl[sl] = np.where(far, C, 0).max(axis=1)
    mir_mask = np.abs(el_t) >= np.radians(10)
    Um = unit(az_t[mir_mask], -el_t[mir_mask])
    mir = np.array([corr(poses, Ut[mir_mask][i:i + 1], Um[i:i + 1], k)[0, 0] for i in range(mir_mask.sum())])
    return dict(el=np.degrees(el_t), s_az=s[:, 0], s_el=s[:, 1], psl=psl, mir=mir, psl_lm=psl_local(h, k, Ut))


def fib_dirs(n=8000):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    r = np.sqrt(1 - z * z)
    a = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([r * np.cos(a), r * np.sin(a), z], axis=1)


def psl_local(h, k, Ut):
    from scipy.spatial import cKDTree
    Uc = fib_dirs()
    if h["front"]:
        Uc = Uc[Uc[:, 1] > 0]
    nb = cKDTree(Uc).query(Uc, k=9)[1][:, 1:]
    out = np.empty(len(Ut))
    for i0 in range(0, len(Ut), 64):
        sl = slice(i0, i0 + 64)
        C = corr(h["poses"], Ut[sl], Uc, k)                  # (m, nc)
        is_max = (C[:, :, None] >= C[:, nb]).all(axis=2)
        far = (Ut[sl] @ Uc.T) < np.cos(np.radians(20))
        out[sl] = np.where(is_max & far, C, 0).max(axis=1)
    return out


def fmt(x):
    return f"{np.median(x):6.2f} {np.percentile(x, 90):6.2f}"


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else None
    lines = ["# stage 1 ideal geometry screening [simulation, no room, identical elements, SNR 20 dB/element]",
             "# head band | minsp_mm | el_sd med p90 | az_arc_sd med p90 | el_sd by band: |el|<=15  15<el<=45  el>45  el<-15"
             " | PSL med p90 | frac PSL>0.95 | mirror med | mirror p90 frac>0.9 | PSLlm med p90 frac>0.9"]
    only = sys.argv[2].split(",") if len(sys.argv) > 2 else None
    for name, h in heads().items():
        if only and name not in only:
            continue
        for band, f in BANDS:
            k = 2 * np.pi * f / C0
            r = screen(h, k)
            el = r["el"]
            groups = [np.abs(el) <= 15, (el > 15) & (el <= 45), el > 45, el < -15]
            gtxt = "  ".join(f"{np.median(r['s_el'][g]):6.2f}" if g.any() else "   -  " for g in groups)
            mir = f"{np.median(r['mir']):5.3f}" if len(r["mir"]) else "  -  "
            mir2 = (f"{np.percentile(r['mir'], 90):5.3f} {100 * np.mean(r['mir'] > 0.9):5.1f} %" if len(r["mir"]) else "  -  ")
            lm = r["psl_lm"]
            lmt = f"{np.median(lm):5.3f} {np.percentile(lm, 90):5.3f} {100 * np.mean(lm > 0.9):5.1f} %"
            lines.append(f"{name:8s} {band:3s} | {min_spacing(h['poses'][0]):5.1f} | {fmt(r['s_el'])} | {fmt(r['s_az'])} | "
                         f"{gtxt} | {fmt(r['psl'])} | {100 * np.mean(r['psl'] > 0.95):5.1f} % | {mir} | {mir2} | {lmt}"
                         + ("  [motor]" if h.get("motor") else "") + ("  [front half-space]" if h["front"] else ""))
            print(lines[-1], flush=True)
    if out:
        open(out, "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
