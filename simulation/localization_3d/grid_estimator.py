"""Grid estimator: per-spot log-likelihood maps of the CSI, their fusion grid and the refinement near the peak.

Input: the synthesised CSI of every look (signal_model.synth_looks), the estimated room box and receiver pose, the
antenna table.  Output: eval_maps = one log-likelihood map per camera and spot; the peak of a sum of maps is the position.
Not a program: used through estimator_engine.py.

Est is the steering model and the likelihood of one look, batched over cameras (NumPy or CuPy, array_backend.py).
est_kw["pol"] = 0 | 1 | 2 picks the polarimetric steering model (2 = theta- and phi-polarised response of every
element, the model in use).  est_kw["look_disp"] lets every look use its own ring centre (needed for spherical-wave
signals and the real receiver).
"""
import numpy as np

from array_backend import GPU_MEM, free_gpu, to_np, xp
from signal_model import C0, look_parts, synth_looks


def grid_cart(dims_est, step=0.25, zfracs=None):
    """Candidate points over the room box: xy 0.25 m, 16 height layers at 4..98 % of the room height."""
    if zfracs is None:
        zfracs = np.linspace(0.04, 0.98, 16)
    L, W, H = dims_est
    xs = np.arange(0.15, L - 0.10, step)
    ys = np.arange(0.15, W - 0.10, step)
    zs = np.array(zfracs, dtype=np.float64) * H
    XX, YY, ZZ = np.meshgrid(xs, ys, zs, indexing="ij")
    return np.stack([XX.ravel(), YY.ravel(), ZZ.ravel()], axis=1).astype(np.float64)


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
    """Likelihood of every candidate point for one look at one spot: the element responses of the direct path and of
    the mirror images of the room box (reference row included) are fitted to the CSI, with Huber weights and a
    Student-t likelihood.
    pol: 0 = theta-polarised steering only
         1 = the direct path gets a second column (phi-polarised response)
         2 = every image path gets both columns (the model in use)"""
    def __init__(self, grid, node_pos_est, dims_est, pat, yaw_total, df_hz, refl_wall=0.50, second_order=True,
                 lam=0.08, huber_delta=0.35, tc_step_ns="auto", pol=0, n_eff=10.0, w_vis=0.72, robust_huber=True,
                 pol_lam=1.0, selfref=False, near=False):
        if pol not in (0, 1, 2):
            raise ValueError(f"unknown pol {pol!r} | possible: 0, 1, 2")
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


def est_options(est_kw):
    """Estimator keywords split into those of Est and the switch look_disp: True puts every look's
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
