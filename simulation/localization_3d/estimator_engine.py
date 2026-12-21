"""Fast 3-D evaluation engine for the switched-ring study (plan simulation/계획_2026-12-01_3차원_최선_구조.md).   [simulation]

Why: the 2026-11-30 3-D runs (exp_real.py + analyze_3d.py) keep every look's map of a fine 3-D grid in memory and on
disk (13 GB of results) and take hours on two cores.  This module does the same computation
  * with the SAME signal synthesiser (synthesize_csi.synth_risk, bit-identical to channel_sim.synthesize_ring_csi when the
    risk switches are off) and the SAME random streams as my_eval.eval_file ("legacy" mode), and
  * with the SAME estimator mathematics as estimators.RingMapEstimator, written for an array backend (CuPy on a GPU,
    NumPy otherwise) and batched over cameras,
and adds things the old harness could not do:
  * rng_mode "v2": receiver pose errors are drawn per spot (they no longer depend on how many looks a head takes), and
    one device's calibration residual is shared by all looks of the same camera / spot (in the old "nod" runs every
    look drew a fresh residual, which flatters heads that take more looks)
  * a polarimetric steering model (theta- and phi-polarised response of every element; pol = 0 | 1 | 2)
  * local refinement of the fused estimate on a fine grid (below the 0.25 m step)
  * compact outputs (estimates, per-spot peaks, optional float16 spot maps)

The estimator still only sees the synthesised observation and what a user can know (room box, receiver pose with
errors, the antenna table); it never reads the ray paths (AGENTS.md 5.1 #1).

The modules named above and in the comments below (exp_real.py, analyze_3d.py, my_eval.py, estimators.py,
exp_final.py, channel_sim.py) are the 2026-11 harness this engine was checked against.  They were removed on
2026-12-13; commit f446f4a has them.
"""
import os
import sys
import time
import zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from antenna_pattern_3d import make_pattern  # noqa: E402
from synthesize_csi import draw_cal, synth_risk  # noqa: E402

C0 = 299792458.0
xp = np
GPU = False
if os.environ.get("ENG_GPU", "1") == "1":
    try:
        import cupy as _cp
        _cp.zeros(1)
        xp = _cp
        GPU = True
    except Exception:      # no CuPy / no device: NumPy path (same numbers up to rounding)
        xp = np


def to_np(a):
    return a.get() if GPU and hasattr(a, "get") else np.asarray(a)


def crc(*a):
    return zlib.crc32(repr(a).encode()) & 0x7FFFFFFF


def make_df(bw_hz):
    k = 16 if bw_hz <= 20e6 else (24 if bw_hz <= 40e6 else 32)
    return np.linspace(-0.45 * bw_hz, 0.45 * bw_hz, k)


def grid_cart(dims_est, step=0.25, zfracs=None):
    """my_eval.grid_cart with the 2026-11-30 fine grid as default (xy 0.25 m, 16 height layers 4..98 %)."""
    if zfracs is None:
        zfracs = np.linspace(0.04, 0.98, 16)
    L, W, H = dims_est
    xs = np.arange(0.15, L - 0.10, step)
    ys = np.arange(0.15, W - 0.10, step)
    zs = np.array(zfracs, dtype=np.float64) * H
    XX, YY, ZZ = np.meshgrid(xs, ys, zs, indexing="ij")
    return np.stack([XX.ravel(), YY.ravel(), ZZ.ravel()], axis=1).astype(np.float64)


class YawPat:
    """Antenna table turned about the vertical axis (same as my_eval.YawPat)."""
    def __init__(self, p, yaw):
        self.p, self.yaw = p, float(yaw)
        self.n_elem = p.n_elem

    def element_responses(self, th, ph, aV=None, aH=None):
        if aV is None:
            return self.p.element_responses(th, np.asarray(ph) - self.yaw)
        return self.p.element_responses(th, np.asarray(ph) - self.yaw, aV, aH)


class RotPat:
    """Antenna table of a head whose true orientation is Rz(yaw) Ry(pitch) Rx(roll): pitch / roll are the levelling
    error of the unit (and the error of the nod angle), which the estimator does not know.  The arriving direction is
    turned into the head frame; the small turn of the polarisation basis (about 2 % in amplitude for 1 degree) is
    neglected."""
    def __init__(self, p, yaw, pitch=0.0, roll=0.0):
        self.p, self.n_elem = p, p.n_elem
        cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
        Rz = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]])
        Ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]])
        Rx = np.array([[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]])
        self.Rt = (Rz @ Ry @ Rx).T

    def element_responses(self, th, ph, aV=None, aH=None):
        th = np.asarray(th, dtype=np.float64)
        ph = np.asarray(ph, dtype=np.float64)
        u = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], axis=0)
        uh = np.tensordot(self.Rt, u, axes=(1, 0))
        th2 = np.arccos(np.clip(uh[2], -1.0, 1.0))
        ph2 = np.arctan2(uh[1], uh[0])
        if aV is None:
            return self.p.element_responses(th2, ph2)
        return self.p.element_responses(th2, ph2, aV, aH)


class NearPat:
    """Spherical wave fronts for the synthesis (plan "추가 8"): every path is taken to come from a point at distance
    L = c * delay in its arrival direction u, both seen from the spot.  A nod moves the whole head rigidly, so the head
    is looked at from its own ring centre `cen` (the look's displacement turned by the true orientation): the source
    sits at w = L u - cen, in the direction u' = w / |w| at the distance L' = |w|.  Element n at q_n from the ring centre
    (room axes) answers with its far-field envelope at u', the phase -k (|L' u' - q_n| - L) and the amplitude
    L / |L' u' - q_n|; both are relative to the wave at the spot, which carries the path's amplitude and delay, so the
    plane-wave factor exp(j k u.d) of synth_looks is not applied on top.  The path's field vector stays fixed in space
    and is written in the (theta, phi) basis of u'.
    2026-12-22: until then the envelope was read at u (the direction seen from the spot) for every look, so the
    parallax between the looks was in the element positions but not in the envelopes, and the data carried only about
    two thirds of it (simulation/계획_2026-12-22_평평한_고리와_지금_머리_비교.md, section 2).  A look without a
    displacement is computed exactly as before.
    Still simplified: inside the head every element's envelope is the one of the ring centre's direction u', not of
    the direction seen from the element itself (up to 7 degrees apart at 0.5 m), as in the estimator's own spherical
    steering (PatX.resp).
    Wraps the turned pattern (RotPat / YawPat); the paths handed over by the synthesis (a subset of the link's paths)
    are matched to their lengths by direction."""
    def __init__(self, p, d, fc, th_all, ph_all, L_all, Rt, disp=None):
        self.p, self.n_elem = p, p.n_elem
        self.k0 = 2.0 * np.pi * float(fc) / C0
        xyz = d.get("elem_xyz_m")
        if xyz is None:
            xyz = np.hstack([np.asarray(d["elem_xy_m"]), np.zeros((self.n_elem, 1))])
        ref = np.asarray(d.get("ref_xyz_m", [0.0, 0.0, float(d["ref_dz_m"])]), dtype=np.float64)
        Rt = np.asarray(Rt, dtype=np.float64)
        self.q = np.vstack([np.asarray(xyz, dtype=np.float64), ref[None, :]]) @ Rt     # from the ring centre, room axes (N + 1, 3)
        sh = None if disp is None else np.asarray(disp, dtype=np.float64)
        self.cen = None if sh is None or not np.any(sh) else sh @ Rt                   # ring centre of this look from the spot
        self.th_all = np.asarray(th_all, dtype=np.float64)
        self.ph_all = np.asarray(ph_all, dtype=np.float64)
        self.L_all = np.maximum(np.asarray(L_all, dtype=np.float64), 0.05)

    def element_responses(self, th, ph, aV=None, aH=None):
        if aV is None:
            return self.p.element_responses(th, ph)
        th_in, ph_in = th, ph
        th = np.asarray(th, dtype=np.float64).ravel()
        ph = np.asarray(ph, dtype=np.float64).ravel()
        dph = np.abs((ph[:, None] - self.ph_all[None, :] + np.pi) % (2.0 * np.pi) - np.pi)
        L = self.L_all[np.argmin(np.abs(th[:, None] - self.th_all[None, :]) + dph, axis=1)][None, :]
        st, ct, sp, cp = np.sin(th), np.cos(th), np.sin(ph), np.cos(ph)
        u = np.stack([st * cp, st * sp, ct], axis=0)                                               # (3, P)
        if self.cen is None:
            g, r = self.p.element_responses(th_in, ph_in, aV, aH)
            L2 = L
        else:
            w = L * u - self.cen[:, None]                                                          # source from the ring centre
            L2 = np.maximum(np.sqrt(np.sum(w ** 2, axis=0)), 1e-3)[None, :]
            u = w / L2
            th2, ph2 = np.arccos(np.clip(u[2], -1.0, 1.0)), np.arctan2(u[1], u[0])
            aV, aH = np.asarray(aV).ravel(), np.asarray(aH).ravel()
            ex = aV * (ct * cp) - aH * sp                                                          # field vector, room axes
            ey = aV * (ct * sp) + aH * cp
            ez = -aV * st
            st2, ct2, sp2, cp2 = np.sin(th2), np.cos(th2), np.sin(ph2), np.cos(ph2)
            shp = np.shape(th_in)
            g, r = self.p.element_responses(th2.reshape(shp), ph2.reshape(shp),
                                            (ex * (ct2 * cp2) + ey * (ct2 * sp2) - ez * st2).reshape(shp),
                                            (ey * cp2 - ex * sp2).reshape(shp))
        uq = self.q @ u                                                                            # (N + 1, P)
        dist = np.sqrt(np.maximum(L2 ** 2 - 2.0 * L2 * uq + np.sum(self.q ** 2, axis=1)[:, None], 1e-6))
        c = np.exp(-1j * self.k0 * (dist - (L - uq))) * (L / dist)
        return g * c[:-1].reshape(g.shape), r * c[-1].reshape(np.shape(r))


class PatX:
    """NEC table on the array backend; same interpolation as antenna_pattern_3d.NEC3DArrayPattern (geometric phase stripped
    before the bilinear interpolation).  resp() returns the theta- and phi-polarised responses."""
    def __init__(self, d, fc):
        self.k0 = 2.0 * np.pi * float(fc) / C0
        self.n_elem = int(len(d["eth"]))
        xyz = d.get("elem_xyz_m")
        if xyz is None:
            xyz = np.hstack([np.asarray(d["elem_xy_m"]), np.zeros((self.n_elem, 1))])
        xyz = np.asarray(xyz, dtype=np.float64)
        ref = np.asarray(d.get("ref_xyz_m", [0.0, 0.0, float(d["ref_dz_m"])]), dtype=np.float64)
        th = np.radians(np.arange(0, 181, 5))
        ph = np.radians(np.arange(0, 360, 5))
        ux = np.sin(th)[None, :] * np.cos(ph)[:, None]
        uy = np.sin(th)[None, :] * np.sin(ph)[:, None]
        uz = np.cos(th)[None, :] * np.ones((72, 1))
        nom = np.exp(1j * self.k0 * (xyz[:, 0, None, None] * ux + xyz[:, 1, None, None] * uy + xyz[:, 2, None, None] * uz))
        nom_ref = np.exp(1j * self.k0 * (ref[0] * ux + ref[1] * uy + ref[2] * uz))
        self.env = xp.asarray(np.stack([np.asarray(d["eth"]) / nom, np.asarray(d["eph"]) / nom]).astype(np.complex64))   # (2, N, 72, 37)
        self.ref_env = xp.asarray(np.stack([np.asarray(d["ref_eth"]) / nom_ref,
                                            np.asarray(d["ref_eph"]) / nom_ref]).astype(np.complex64))                # (2, 72, 37)
        self.xyz = xp.asarray(xyz)
        self.ref = xp.asarray(ref)

    def resp(self, th, ph, dist=None):
        """th, ph: backend arrays (G,).  Returns E (2, N + 1, G): [theta-pol, phi-pol] x [elements..., reference].
        dist (G,): distance of the source; when given the wave front is spherical (see NearPat)."""
        a = (xp.degrees(ph) % 360.0) / 5.0
        i0 = xp.floor(a).astype(xp.int32) % 72
        fa = (a - xp.floor(a)).astype(xp.float32)
        i1 = (i0 + 1) % 72
        b = xp.clip(xp.degrees(th) / 5.0, 0.0, 36.0 - 1e-6)
        j0 = xp.floor(b).astype(xp.int32)
        fb = (b - j0).astype(xp.float32)
        j1 = j0 + 1

        def bil(F):
            return ((F[..., i0, j0] * (1.0 - fa) + F[..., i1, j0] * fa) * (1.0 - fb)
                    + (F[..., i0, j1] * (1.0 - fa) + F[..., i1, j1] * fa) * fb)
        u = xp.stack([xp.sin(th) * xp.cos(ph), xp.sin(th) * xp.sin(ph), xp.cos(th)], axis=0)      # (3, G)
        if dist is None:
            geo = xp.exp(1j * self.k0 * (self.xyz @ u)).astype(xp.complex64)                       # (N, G)
            geo_ref = xp.exp(1j * self.k0 * (self.ref @ u)).astype(xp.complex64)                   # (G,)
        else:
            Ld = xp.maximum(xp.asarray(dist, dtype=xp.float64), 0.05)[None, :]
            q = xp.concatenate([self.xyz, self.ref[None, :]], axis=0)                              # (N + 1, 3)
            dq = xp.sqrt(xp.maximum(Ld ** 2 - 2.0 * Ld * (q @ u) + xp.sum(q ** 2, axis=1)[:, None], 1e-6))
            gq = (xp.exp(-1j * self.k0 * (dq - Ld)) * (Ld / dq)).astype(xp.complex64)
            geo, geo_ref = gq[:-1], gq[-1]
        el = bil(self.env) * geo[None]                                                             # (2, N, G)
        rf = bil(self.ref_env) * geo_ref[None]                                                     # (2, G)
        return xp.concatenate([el, rf[:, None, :]], axis=1)


def _mirror(g, ax, val):
    o = g.copy()
    o[:, ax] = 2.0 * val - o[:, ax]
    return o


class Est:
    """estimators.RingMapEstimator (exact manifold, reference row included, Huber + Student-t) on the backend.
    pol: 0 = theta-polarised steering only (the 2026-11 estimator)
         1 = the direct path gets a second column (phi-polarised response)
         2 = every image path gets both columns
    The image list, weights, regularisation and the likelihood are unchanged."""
    def __init__(self, grid, node_pos_est, dims_est, pat, yaw_total, df_hz, refl_wall=0.50, second_order=True,
                 lam=0.08, huber_delta=0.35, tc_step_ns="auto", pol=0, n_eff=10.0, w_vis=0.72, robust_huber=True,
                 pol_lam=1.0, selfref=False, near=False):
        g = xp.asarray(grid, dtype=xp.float64)
        self.C = int(g.shape[0])
        node = xp.asarray(node_pos_est, dtype=xp.float64)
        self.df = xp.asarray(df_hz, dtype=xp.float64)
        self.lam, self.huber_delta, self.robust = float(lam), float(huber_delta), bool(robust_huber)
        self.n_eff, self.w_vis = float(n_eff), float(w_vis)
        self.selfref = bool(selfref)
        L, W, H = [float(v) for v in dims_est]
        planes = [(0, 0.0), (0, L), (1, 0.0), (1, W), (2, H), (2, 0.0)]
        imgs = [g] + [_mirror(g, ax, val) for ax, val in planes]
        rhos = [1.0] + [refl_wall] * 6
        if second_order:
            for i in range(6):
                for j in range(i + 1, 6):
                    if planes[i][0] == planes[j][0]:
                        continue
                    imgs.append(_mirror(_mirror(g, *planes[i]), *planes[j]))
                    rhos.append(refl_wall * refl_wall)
        R = len(imgs)
        M = pat.n_elem + 1
        d0 = xp.maximum(xp.linalg.norm(g - node[None, :], axis=1), 0.15)
        Sv = xp.zeros((self.C, R, M), dtype=xp.complex64)
        Sh = xp.zeros((self.C, R, M), dtype=xp.complex64) if pol else None
        dt = xp.zeros((self.C, R), dtype=xp.float64)
        w = xp.zeros((self.C, R), dtype=xp.float64)
        for i, gi in enumerate(imgs):
            v = gi - node[None, :]
            d = xp.maximum(xp.linalg.norm(v, axis=1), 0.15)
            U = v / d[:, None]
            th = xp.arccos(xp.clip(U[:, 2], -1.0, 1.0))
            ph = xp.arctan2(U[:, 1], U[:, 0]) - float(yaw_total)
            E = pat.resp(th, ph, d if near else None)       # near: spherical wave from the candidate / its image
            Sv[:, i, :] = E[0].T
            if not (pol == 0 or (pol == 1 and i > 0)):
                Sh[:, i, :] = E[1].T
            dt[:, i] = (d - d0) / C0
            w[:, i] = (rhos[i] * d0 / d) ** 2
        if pol == 0:
            S, dts, ws = Sv, dt, w
            self.nlos_idx = np.arange(1, R)
        elif pol == 1:
            S = xp.concatenate([Sv, Sh[:, :1, :]], axis=1)
            dts = xp.concatenate([dt, dt[:, :1]], axis=1)
            ws = xp.concatenate([w, w[:, :1] * pol_lam], axis=1)
            self.nlos_idx = np.arange(1, R)
        else:
            S = xp.concatenate([Sv, Sh], axis=1)
            dts = xp.concatenate([dt, dt], axis=1)
            ws = xp.concatenate([w, w * pol_lam], axis=1)
            self.nlos_idx = np.concatenate([np.arange(1, R), np.arange(R + 1, 2 * R)])
        self.R = int(S.shape[1])
        # columns of the direct path (theta-pol, and phi-pol if modelled): used by the self-referencing option
        self.dir_cols = [0] if pol == 0 else ([0, R] if pol == 2 else [0, self.R - 1])
        Fq = xp.exp(-2j * np.pi * self.df[None, None, :] * dts[:, :, None]).astype(xp.complex64)
        Gs = xp.matmul(S.conj(), S.transpose(0, 2, 1))
        Gf = xp.matmul(Fq.conj(), Fq.transpose(0, 2, 1))
        G = (Gs * Gf).astype(xp.complex64)
        del Gs, Gf
        if tc_step_ns == "auto":
            bw = float(self.df.max() - self.df.min()) if self.df.size > 1 else 20e6
            tc_step = min(8e-9, 0.16 / max(bw, 1.0))
        else:
            tc_step = float(tc_step_ns) * 1e-9
        tc = xp.arange(-40e-9, 40e-9 + 1e-12, tc_step)
        self.Ftc = xp.exp(2j * np.pi * self.df[:, None] * tc[None, :]).astype(xp.complex64)
        self.inv_all = self._build_inv(G, ws, np.arange(self.R))
        self.inv_nlos = self._build_inv(G, ws, self.nlos_idx)
        self.S_conj = xp.ascontiguousarray(S.conj()).reshape(self.C * self.R, M)
        self.Fq_conj = xp.ascontiguousarray(Fq.conj()).reshape(self.C * self.R, -1)
        del S, Fq, G

    def _build_inv(self, G, w, idx):
        n = len(idx)
        ix = xp.asarray(idx)
        Gi = G[:, ix][:, :, ix]
        wi = w[:, ix]
        tr = xp.real(xp.trace(Gi, axis1=1, axis2=2)) / max(n, 1)
        reg = (self.lam * tr)[:, None] / xp.maximum(wi, 1e-4)
        Greg = Gi + reg[:, :, None] * xp.eye(n, dtype=xp.complex64)[None]
        return xp.linalg.inv(Greg).astype(xp.complex64)

    def _score(self, b, inv, xn2):
        sol = xp.matmul(inv[None], b)
        q = xp.real(xp.sum(b.conj() * sol, axis=2))                       # (B, C, T)
        return xp.clip(q.max(axis=2) / (xn2[:, None] + 1e-30), 0.0, 0.999)

    def ll(self, X):
        """X: (B, M, K) backend complex64 -> log-likelihood maps (B, C) float32."""
        B = X.shape[0]
        Xu = X
        if self.robust:
            col = xp.linalg.norm(X, axis=1)                                # (B, K)
            med = xp.median(col, axis=1) + 1e-12
            thr = med * (1.0 + self.huber_delta * 3.0)
            scale = xp.where(col > thr[:, None], thr[:, None] / (col + 1e-12), 1.0).astype(xp.float32)
            Xu = X * scale[:, None, :]
        xn2 = xp.sum(xp.abs(Xu) ** 2, axis=(1, 2)).astype(xp.float32)
        b = xp.matmul(self.S_conj[None], Xu)                               # (B, C*R, K)
        if self.selfref:
            # self-referencing: for every candidate, each subcarrier is turned by the phase of the signal beamformed
            # on that candidate's direct path (the stronger polarisation column), instead of trusting the phase of the
            # reference antenna alone
            b4 = b.reshape(B, self.C, self.R, -1)
            y = b4[:, :, self.dir_cols[0], :]
            if len(self.dir_cols) > 1:
                y2 = b4[:, :, self.dir_cols[1], :]
                pick = (xp.sum(xp.abs(y2) ** 2, axis=2) > xp.sum(xp.abs(y) ** 2, axis=2))[:, :, None]
                y = xp.where(pick, y2, y)
            ph = xp.conj(y) / (xp.abs(y) + 1e-20)
            b = (b4 * ph[:, :, None, :]).reshape(B, self.C * self.R, -1)
            del b4, y, ph
        b *= self.Fq_conj[None]
        b = xp.matmul(b, self.Ftc).reshape(B, self.C, self.R, -1)          # (B, C, R, T)
        s1 = self._score(b, self.inv_all, xn2)
        if len(self.nlos_idx) == self.R - 1 and self.nlos_idx[0] == 1:
            s0 = self._score(b[:, :, 1:, :], self.inv_nlos, xn2)
        else:
            s0 = self._score(b[:, :, xp.asarray(self.nlos_idx), :], self.inv_nlos, xn2)
        del b
        nu = 6.0
        l1 = -0.5 * (nu + 1.0) * xp.log(1.0 + (2.0 * self.n_eff / nu) * xp.maximum(1.0 - s1, 5e-3))
        l0 = -0.5 * (nu + 1.0) * xp.log(1.0 + (2.0 * self.n_eff / nu) * xp.maximum(1.0 - s0, 5e-3))
        out = xp.logaddexp(np.log(self.w_vis) + l1, np.log(1.0 - self.w_vis) + l0)
        return out.astype(xp.float32)


# ---------------------------------------------------------------------------------------------------------------
DEFAULT_COND = dict(snr_db=16.5, anchor_alpha=0.67, cal_phase_deg=4.5, cal_amp_db=0.4, dyn_frac=0.0, n_sweep=10,
                    sig_xy=0.05, sig_z=0.025, sig_head=1.5, sig_dims=(0.15, 0.15, 0.075), synth_kw=None, bw_hz=20e6,
                    # strengthened conditions (2026-12-01, rng_mode "v2" only; switch off one by one for the ladder)
                    sig_tilt=1.0,      # levelling error of the unit: pitch and roll, 1 sigma each (deg)
                    sig_nod=0.5,       # error of each look's nod angle (deg)
                    use_disp=True,     # a nod moves the ring centre (the axis is under the ring): path phases change
                    cal_share=True,    # one device: the calibration residual is the same in all looks of a camera / spot
                    cal_per_unit=False)  # one receiver: the same residual at every spot and for every camera as well
#                                       (2026-12-22; off = every camera / spot pair draws its own, as all results so far)
ANCHOR_H4 = {"2g4": (0.67, 0.35, 16.5), "5g": (0.56, 0.285, 15.0)}     # exp_final.ANCHOR["H4"]: alpha, g, chain-A SNR
REAL2_KW = dict(order_model="rss", order_proc="naive", sw_pad_db=6.0,
                agc=dict(mode="indep", step_db=2.0, ph_sig_deg=7.0, amp_sig_db=0.3, lvl_jit_db=2.0, raw=True, fix="table"),
                p_mis=0.05, mis_guard=True, agg="trim", leak_db=-30.0, alpha_err_deg=6.0, alpha_err_db=0.5)


def cond_params(cond, band, exam=False):
    """exp_real.cond_cfg for rooms outside exam rooms ("design": nobody; "real2": one operator + hardware risks)."""
    alpha, g, snr = ANCHOR_H4[band]
    c = dict(DEFAULT_COND, anchor_alpha=alpha, snr_db=snr)
    c["dyn_frac"] = 0.35 if exam else 0.0
    if cond == "real2":
        c.update(snr_db=snr - 4.0, cal_phase_deg=8.0, cal_amp_db=0.6, sig_xy=0.08, sig_z=0.04, sig_head=3.0, n_sweep=6,
                 synth_kw=dict(REAL2_KW), dyn_frac=(0.35 if exam else 0.20), sig_tilt=2.0, sig_nod=1.0)
    elif cond != "design":
        raise ValueError(cond)
    if os.environ.get("ENG_CAL_PER_UNIT") == "1":
        c["cal_per_unit"] = True
    return c


class Scene:
    """One ray-traced file + the receiver-side knowledge with its errors."""
    def __init__(self, path):
        D = np.load(path, allow_pickle=True).item()
        self.D = D
        self.scene_id, self.band, self.fc, self.seed = D["scene_id"], D["band"], float(D["fc"]), int(D["seed"])
        self.dims = np.asarray(D["dims"], dtype=np.float64)
        self.nodes = np.asarray(D["nodes"], dtype=np.float64)
        self.cams = np.asarray(D["cams"], dtype=np.float64)
        self.yaw = np.asarray(D["node_yaw"], dtype=np.float64) if "node_yaw" in D else np.zeros(len(self.nodes))
        self.paths = D["paths"]
        self.n_spot, self.n_cam = len(self.nodes), len(self.cams)
        # random streams are keyed by spot_ids; n_rng (when set) replaces the spot count in the signal stream key so
        # that a spot's noise does not depend on which other spots are evaluated; pair_mask (n_cam, n_spot) limits
        # the work to the marked camera / spot pairs (used for the dense grid of 'move closer' spots)
        self.spot_ids, self.n_rng, self.pair_mask = np.arange(self.n_spot), None, None

    def pose(self, cond, n_look, rng_mode):
        """Estimated room size, spot positions and headings.  legacy: the draws of my_eval.eval_file (they depend on
        the number of looks); v2: one stream per spot."""
        n = self.n_spot
        sd = np.array(cond["sig_dims"])
        if rng_mode == "legacy":
            rp = np.random.default_rng(crc("pose", self.scene_id, self.seed))
            z_dims = rp.standard_normal(3)
            z_pos = rp.standard_normal((n * n_look, 3))
            z_head = rp.standard_normal(n * n_look)
            z_pos, z_head = z_pos[:n], z_head[:n]
        else:
            z_dims = np.random.default_rng(crc("dims2", self.scene_id, self.seed)).standard_normal(3)
            z_pos = np.zeros((n, 3))
            z_head = np.zeros(n)
            for i in range(n):
                r = np.random.default_rng(crc("pose2", self.scene_id, self.seed, int(self.spot_ids[i])))
                z_pos[i] = r.standard_normal(3)
                z_head[i] = r.standard_normal()
        dims_est = np.maximum(self.dims + z_dims * sd, [2.0, 2.0, 1.8])
        pos_est = self.nodes + z_pos * np.array([cond["sig_xy"], cond["sig_xy"], cond["sig_z"]])
        head_est = np.radians(z_head * cond["sig_head"])
        return dims_est, pos_est, head_est

    def tilt_err(self, cond, n_look, rng_mode):
        """True pitch / roll of each spot's unit (rad) and each look's nod-angle error (rad); zero in legacy mode."""
        n = self.n_spot
        pitch, roll, nodd = np.zeros(n), np.zeros(n), np.zeros((n, n_look))
        if rng_mode != "legacy":
            for i in range(n):
                r = np.random.default_rng(crc("tilt2", self.scene_id, self.seed, int(self.spot_ids[i])))
                z = r.standard_normal(2)
                pitch[i], roll[i] = np.radians(cond["sig_tilt"]) * z[0], np.radians(cond["sig_tilt"]) * z[1]
                for li in range(n_look):
                    nodd[i, li] = np.radians(cond["sig_nod"]) * np.random.default_rng(
                        crc("nod2", self.scene_id, self.seed, int(self.spot_ids[i]), li)).standard_normal()
        return pitch, roll, nodd


def pair_scene(scd, spot_of_cam, yaw_of_cam, id_offset=1000, n_rng=100000):
    """A scene in which spot i is camera i's own spot of the dense file scd (one camera per spot, facing yaw_of_cam).
    Random streams are keyed by the dense spot number, so a pair gives the same data whatever else is evaluated."""
    ps = Scene.__new__(Scene)
    nc = scd.n_cam
    j = np.asarray(spot_of_cam, dtype=np.int64)
    ps.D, ps.scene_id, ps.band, ps.fc, ps.seed = scd.D, scd.scene_id, scd.band, scd.fc, scd.seed
    ps.dims, ps.cams = scd.dims, scd.cams
    ps.nodes, ps.yaw = scd.nodes[j], np.asarray(yaw_of_cam, dtype=np.float64)
    ps.n_spot, ps.n_cam = nc, nc
    ps.spot_ids, ps.n_rng, ps.pair_mask = id_offset + j, n_rng, np.eye(nc, dtype=bool)
    ar = np.arange(nc)
    ps.paths = {}
    for k, v in scd.paths.items():
        o = np.zeros((nc, nc) + v.shape[2:], dtype=v.dtype)
        o[ar, ar] = v[ar, j]
        ps.paths[k] = o
    return ps


def look_parts(look):
    """A look is (table key, yaw offset deg) or (table key, yaw offset deg, displacement of the ring centre in the
    head frame (x = facing direction), metres)."""
    key, yoff = look[0], look[1]
    disp = np.asarray(look[2], dtype=np.float64) if len(look) > 2 and look[2] is not None else None
    return key, float(yoff), disp


def est_options(est_kw):
    """Estimator keywords split into those of Est and the switch look_disp (2026-12-22): True puts every look's
    steering model at the ring centre of that look (look_centre) instead of the spot position for all looks.
    Off by default: the plane-wave synthesis has no parallax between the looks, so its data match the unshifted model.
    Switch it on together with the spherical-wave synthesis (cond near; head_config.py) and on the real unit."""
    kw = dict(est_kw or {})
    return kw, bool(kw.pop("look_disp", False))


def look_centre(pos_est, yaw_total, disp):
    """Ring centre of a look as the estimator believes it: the estimated spot position plus the look's designed
    displacement (head frame, see look_parts) turned by the believed heading.  The true levelling and nod errors of
    the synthesis are not read."""
    if disp is None:
        return pos_est
    c, s = np.cos(yaw_total), np.sin(yaw_total)
    return pos_est + np.array([c * disp[0] - s * disp[1], s * disp[0] + c * disp[1], disp[2]])


def synth_looks(sc, nec_db, looks, cond, rng_mode, pats_np):
    """Observations X[look][cam, spot] (M, K) and per-link stats[look][cam, spot] = (direct-path power share, sign
    accuracy, kept packets with the wrong reference row, packets dropped by the row rule; the last two since 2026-12-18).
    Random streams: crc("sig", scene, band, seed, cam, look * n_spot + spot)  (= my_eval's node numbering)."""
    n, nc = sc.n_spot, sc.n_cam
    df = make_df(cond["bw_hz"])
    k0 = 2.0 * np.pi * sc.fc / C0
    dyn_std = 45.0 if sc.band == "2g4" else 90.0
    skw = dict(n_sweep=cond["n_sweep"], dyn_frac=cond["dyn_frac"], dyn_std_deg=dyn_std, cal_phase_deg=cond["cal_phase_deg"],
               cal_amp_db=cond["cal_amp_db"], snr_db=cond["snr_db"] + cond.get("snr_boost_db", 0.0), flip_mode="sign_anchor", anchor_alpha=cond["anchor_alpha"],
               agg_mode="conj", include_ref=True, weight_by_ref_amp=True, **(cond["synth_kw"] or {}))
    a, tau, th, ph = sc.paths["a"], sc.paths["tau"], sc.paths["th"], sc.paths["ph"]
    if cond.get("los_only"):
        # diagnosis only (an oracle no receiver has): every path except the direct one is removed
        dd = np.linalg.norm(sc.cams[:, None, :] - sc.nodes[None, :, :], axis=2)
        keep = np.abs(tau - dd[:, :, None] / C0) < 0.08e-9
        a = a * keep[:, :, None, :]
    v2 = rng_mode != "legacy"
    pitch, roll, nodd = sc.tilt_err(cond, len(looks), rng_mode)
    share = v2 and cond.get("cal_share", True)
    per_unit = share and cond.get("cal_per_unit", False)
    unit_cal = None      # cal_per_unit: the receiver's residual, from a stream of its own (the other draws do not move)
    out, stats = [], []
    cal = {}
    mask = sc.pair_mask
    for li, look in enumerate(looks):
        key, yoff, disp = look_parts(look)
        if key not in pats_np:
            pats_np[key] = make_pattern(nec_db[(key, sc.band)], sc.fc)
        Xl = None
        st_l = np.zeros((nc, n, 4), dtype=np.float32)    # los_frac, sign_acc, row_wrong_kept, row_dropped
        for i in range(n):
            yaw_i = sc.yaw[i] + np.radians(yoff)
            if v2 and (cond["sig_tilt"] > 0 or cond["sig_nod"] > 0):
                p = RotPat(pats_np[key], yaw_i, pitch[i] + nodd[i, li], roll[i])
            else:
                p = YawPat(pats_np[key], yaw_i)
            shift = None
            moved = v2 and cond.get("use_disp", True) and disp is not None
            if moved and not cond.get("near"):       # plane waves: the move is one phase per path (near: NearPat has it)
                d = np.array([np.cos(yaw_i) * disp[0] - np.sin(yaw_i) * disp[1],
                              np.sin(yaw_i) * disp[0] + np.cos(yaw_i) * disp[1], disp[2]])
                t_, p_ = th[:, i].astype(np.float64), ph[:, i].astype(np.float64)
                shift = np.exp(1j * k0 * (np.sin(t_) * np.cos(p_) * d[0] + np.sin(t_) * np.sin(p_) * d[1]
                                          + np.cos(t_) * d[2])).astype(np.complex64)
            for r in range(nc):
                if mask is not None and not mask[r, i]:
                    continue
                skey = li * n + i if sc.n_rng is None else li * sc.n_rng + int(sc.spot_ids[i])
                rng = np.random.default_rng(crc("sig", sc.scene_id, sc.band, sc.seed, r, skey))
                if shift is None:
                    prn = (a[r, i, 0], a[r, i, 1], tau[r, i], th[r, i], ph[r, i])
                else:
                    prn = (a[r, i, 0] * shift[r], a[r, i, 1] * shift[r], tau[r, i], th[r, i], ph[r, i])
                ci = cal.get((r, i)) if share else None
                if per_unit:
                    if unit_cal is None:
                        unit_cal = draw_cal(np.random.default_rng(crc("cal", sc.scene_id, sc.band, sc.seed)), p.n_elem,
                                            cond["cal_phase_deg"], cond["cal_amp_db"],
                                            **{k: skw[k] for k in ("alpha_err_deg", "alpha_err_db") if k in skw})
                    ci = unit_cal
                pr = p
                if cond.get("near"):
                    cy_, sy_ = np.cos(yaw_i), np.sin(yaw_i)
                    Rt = p.Rt if isinstance(p, RotPat) else np.array([[cy_, sy_, 0.0], [-sy_, cy_, 0.0], [0.0, 0.0, 1.0]])
                    pr = NearPat(p, nec_db[(key, sc.band)], sc.fc, th[r, i], ph[r, i], tau[r, i] * C0, Rt,
                                 disp if moved else None)
                X, st = synth_risk(prn, sc.cams[r], sc.nodes[i], pr, df, rng, cal_in=ci, **skw)
                if share and (r, i) not in cal and "cal_out" in st:
                    cal[(r, i)] = st["cal_out"]
                if Xl is None:
                    Xl = np.zeros((nc, n) + X.shape, dtype=np.complex64)
                Xl[r, i] = X
                st_l[r, i] = (st["los_frac"], st["sign_acc"], st.get("row_wrong_kept", 0.0), st.get("row_dropped", 0.0))
        out.append(Xl)
        stats.append(st_l)
    return out, stats, df


GPU_MEM = float(os.environ.get("ENG_GPU_MEM", "1.0e9"))    # bytes for the temporaries of one batch of cameras


def eval_maps(sc, nec_db, looks, cond, est_kw=None, rng_mode="v2", grid=None, est_looks=None, pats_x=None, pats_np=None,
              batch_bytes=None, X_pre=None, keep_looks=False):
    """Per-spot log-likelihood maps: sum over the spot's looks of (ll - max ll).
    est_looks: tables the estimator believes in (default: the true ones).
    est_kw: keywords of Est, and look_disp (est_options).
    Returns dict(grid, spot_ll (n_cam, n_spot, C) backend float32, pos_est, dims_est, X, df, [look_ll])."""
    est_kw, use_disp = est_options(est_kw)
    batch_bytes = batch_bytes or GPU_MEM
    pats_x = {} if pats_x is None else pats_x
    pats_np = {} if pats_np is None else pats_np
    dims_est, pos_est, head_est = sc.pose(cond, len(looks), rng_mode)
    if grid is None:
        grid = grid_cart(dims_est)
    if X_pre is None:
        Xs, stats, df = synth_looks(sc, nec_db, looks, cond, rng_mode, pats_np)
    else:
        Xs, stats, df = X_pre
    n, nc, C = sc.n_spot, sc.n_cam, len(grid)
    spot_ll = xp.zeros((nc, n, C), dtype=xp.float32)
    look_ll = [] if keep_looks else None
    gx = xp.asarray(grid)
    for li, look in enumerate(est_looks or looks):
        key, yoff, disp = look_parts(look)
        if not use_disp:
            disp = None
        pk = (key, sc.band)
        if pk not in pats_x:
            pats_x[pk] = PatX(nec_db[pk], sc.fc)
        lk = xp.zeros((nc, n, C), dtype=xp.float32) if keep_looks else None
        for i in range(n):
            if sc.pair_mask is not None and not sc.pair_mask[:, i].any():
                continue
            yaw_t = sc.yaw[i] + np.radians(yoff) + head_est[i]
            est = Est(gx, look_centre(pos_est[i], yaw_t, disp), dims_est, pats_x[pk], yaw_t, df, **est_kw)
            if sc.pair_mask is None:
                ci, X = None, xp.asarray(Xs[li][:, i])
            else:
                ci = np.nonzero(sc.pair_mask[:, i])[0]
                X = xp.asarray(Xs[li][ci, i])
            bs = max(1, int(batch_bytes / (C * est.R * (X.shape[2] + 4.0 * est.Ftc.shape[1]) * 8.0)))
            for b0 in range(0, len(X), bs):
                l = est.ll(X[b0:b0 + bs])
                l = l - l.max(axis=1, keepdims=True)
                rows = slice(b0, b0 + bs) if ci is None else xp.asarray(ci[b0:b0 + bs])
                spot_ll[rows, i] += l
                if keep_looks:
                    lk[rows, i] = l
            del est
            free_gpu()
        if keep_looks:
            look_ll.append(lk)
    return dict(grid=grid, spot_ll=spot_ll, pos_est=pos_est, dims_est=dims_est, head_est=head_est, X=(Xs, stats, df),
                look_ll=look_ll)


def refine(sc, nec_db, looks, cond, est_kw, res, spots, centers, half=0.30, step=0.06, est_looks=None, pats_x=None,
           batch_bytes=None):
    """Second pass on a fine local grid round each camera's centre point (n_cam, 3) for the spots of one group: the
    same observations, the same estimator, summed over the group's spots and looks.  Returns refined points."""
    pats_x = {} if pats_x is None else pats_x
    est_kw, use_disp = est_options(est_kw)
    batch_bytes = batch_bytes or GPU_MEM
    Xs, _, df = res["X"]
    dims_est, pos_est, head_est = res["dims_est"], res["pos_est"], res["head_est"]
    ax = np.arange(-half, half + 1e-9, step)
    off = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), axis=-1).reshape(-1, 3)
    P = len(off)
    nc = sc.n_cam
    pts = centers[:, None, :] + off[None]                    # (n_cam, P, 3)
    lo = np.array([0.03, 0.03, 0.03])
    hi = np.asarray(dims_est) - 0.03
    inside = np.all((pts >= lo) & (pts <= hi), axis=2)       # (n_cam, P)
    flat = np.clip(pts, lo, hi).reshape(-1, 3)
    tot = xp.zeros((nc, P), dtype=xp.float32)
    for li, look in enumerate(est_looks or looks):
        key, yoff, disp = look_parts(look)
        if not use_disp:
            disp = None
        pk = (key, sc.band)
        if pk not in pats_x:
            pats_x[pk] = PatX(nec_db[pk], sc.fc)
        for i in spots:
            yaw_t = sc.yaw[i] + np.radians(yoff) + head_est[i]
            # one estimator for a block of cameras' local grids; each camera is scored on its own block only
            cb = max(1, int(batch_bytes / (P * 40 * 60 * 8.0)))
            for c0 in range(0, nc, cb):
                c1 = min(nc, c0 + cb)
                est = Est(xp.asarray(flat[c0 * P:c1 * P]), look_centre(pos_est[i], yaw_t, disp), dims_est, pats_x[pk],
                          yaw_t, df, **est_kw)
                X = xp.asarray(Xs[li][c0:c1, i])
                for r in range(c1 - c0):
                    # score only this camera's block: slice the precomputed operators
                    l = _ll_block(est, X[r:r + 1], r * P, (r + 1) * P)
                    tot[c0 + r] += l[0]
                del est
    tot = to_np(tot)
    tot[~inside] = -1e9
    best = np.argmax(tot, axis=1)
    return pts[np.arange(nc), best]


def refine_tot(sc, nec_db, looks, cond, est_kw, res, spots, centers, half=0.25, step=0.05, est_looks=None, pats_x=None):
    """Log-likelihood of one evaluated scene on each camera's own fine local grid (n_cam, P), summed over looks and over
    `spots` (a list of spot numbers, or "diag": camera r uses spot r only, for pair scenes).  Tables from several
    scenes (hand-placed spots + 'move closer' spots) can be added because all use the same points.
    Returns (tot (n_cam, P) numpy, pts (n_cam, P, 3), inside (n_cam, P))."""
    pats_x = {} if pats_x is None else pats_x
    est_kw, use_disp = est_options(est_kw)
    Xs, _, df = res["X"]
    dims_est, pos_est, head_est = res["dims_est"], res["pos_est"], res["head_est"]
    ax = np.arange(-half, half + 1e-9, step)
    off = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), axis=-1).reshape(-1, 3)
    P, nc = len(off), sc.n_cam
    pts = centers[:, None, :] + off[None]
    lo = np.array([0.03, 0.03, 0.03])
    hi = np.asarray(dims_est) - 0.03
    inside = np.all((pts >= lo) & (pts <= hi), axis=2)
    flat = np.clip(pts, lo, hi)
    tot = np.zeros((nc, P), dtype=np.float64)
    for li, look in enumerate(est_looks or looks):
        key, yoff, disp = look_parts(look)
        if not use_disp:
            disp = None
        pk = (key, sc.band)
        if pk not in pats_x:
            pats_x[pk] = PatX(nec_db[pk], sc.fc)
        if isinstance(spots, str):                      # pair scene: camera r was measured from its own spot r only
            for r in range(nc):
                yaw_t = sc.yaw[r] + np.radians(yoff) + head_est[r]
                est = Est(xp.asarray(flat[r]), look_centre(pos_est[r], yaw_t, disp), dims_est, pats_x[pk], yaw_t, df, **est_kw)
                tot[r] += to_np(est.ll(xp.asarray(Xs[li][r:r + 1, r])))[0]
                del est
            continue
        cb = max(1, int(GPU_MEM / (P * 40 * 60 * 8.0)))  # one estimator for a block of cameras' local grids
        for i in spots:
            yaw_t = sc.yaw[i] + np.radians(yoff) + head_est[i]
            for c0 in range(0, nc, cb):
                c1 = min(nc, c0 + cb)
                est = Est(xp.asarray(flat[c0:c1].reshape(-1, 3)), look_centre(pos_est[i], yaw_t, disp), dims_est, pats_x[pk],
                          yaw_t, df, **est_kw)
                X = xp.asarray(Xs[li][c0:c1, i])
                for r in range(c1 - c0):
                    tot[c0 + r] += to_np(_ll_block(est, X[r:r + 1], r * P, (r + 1) * P))[0]
                del est
    return tot, pts, inside


def _ll_block(est, X, i0, i1):
    """Est.ll restricted to candidate rows i0:i1 (the maximum used for normalising is dropped later anyway)."""
    R = est.R
    sub = Est.__new__(Est)
    sub.C, sub.R = i1 - i0, R
    sub.robust, sub.huber_delta, sub.n_eff, sub.w_vis = est.robust, est.huber_delta, est.n_eff, est.w_vis
    sub.selfref, sub.dir_cols = est.selfref, est.dir_cols
    sub.S_conj = est.S_conj[i0 * R:i1 * R]
    sub.Fq_conj = est.Fq_conj[i0 * R:i1 * R]
    sub.Ftc = est.Ftc
    sub.inv_all, sub.inv_nlos, sub.nlos_idx = est.inv_all[i0:i1], est.inv_nlos[i0:i1], est.nlos_idx
    return sub.ll(X)


def free_gpu():
    if GPU:
        xp.get_default_memory_pool().free_all_blocks()
