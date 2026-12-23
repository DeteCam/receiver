"""Observation model: traced rooms (Scene), antenna patterns, risk conditions and the CSI of every look.   [simulation]

synth_looks() turns the traced paths of a room into the CSI the receiver would measure, with the receiver-pose,
calibration, noise and hardware errors of one condition (cond_params).  The estimator (grid_estimator.py) sees only
that CSI and what a user can know (room box, receiver pose with errors, the antenna table), never the traced paths.

Random streams: rng_mode "v2" draws the receiver pose per spot and shares one calibration residual between all looks of
a camera / spot; "legacy" repeats the draws of the removed test programs (commit f446f4a).
Not a program: run_room_localization.py, run_move_closer.py and the scoring scripts call it through estimator_engine.py.
"""
import zlib
import numpy as np

from antenna_pattern_3d import make_pattern
import measured_card
from room_tables import flag
from synthesize_csi import draw_cal, synth_risk

C0 = 299792458.0
# cond_params: what the design assumes | the harder "realistic" condition; _card: the same, with the AX210 as measured
CONDITIONS = ("design", "real2", "design_card", "real2_card")
EXAM_CONDITIONS = (*CONDITIONS, "real2_no_snr", "real2_no_cal", "real2_no_pose", "real2_no_sweep", "real2_no_agc",
                   "real2_no_order", "real2_no_mix", "real2_no_leak", "real2_ref_level", "real2_ref_level_port",
                   "real2_weighted_mean", "real2_no_pad", "real2_trim_weighted")     # score_exam_room_desks.variant_cond
RNG_MODES = ("v2", "legacy")
DYN_STD_DEG = {"2g4": 45.0, "5g": 90.0}   # phase spread of the paths that move with people (1 sigma)
# columns of the stats of synth_looks: the direct path's share of the power, packets with the right sign, used packets
# with the wrong row as the reference, packets that were not used; the others only with `card` (measured_card._shares)
STATS = ("los", "sign", "row_wrong", "unknown", "group", "missing", "level")


def crc(*a):
    """Seed of the signal streams (room_tables.crc, the seed of the rooms, keeps one bit more: do not merge them)."""
    return zlib.crc32(repr(a).encode()) & 0x7FFFFFFF


def make_df(bw_hz):
    k = 16 if bw_hz <= 20e6 else (24 if bw_hz <= 40e6 else 32)
    return np.linspace(-0.45 * bw_hz, 0.45 * bw_hz, k)


class YawPat:
    """Antenna table turned about the vertical axis."""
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
    """Spherical wave fronts for the synthesis: every path is taken to come from a point at distance
    L = c * delay in its arrival direction u, both seen from the spot.  A nod moves the whole head rigidly, so the head
    is looked at from its own ring centre `cen` (the look's displacement turned by the true orientation): the source
    sits at w = L u - cen, in the direction u' = w / |w| at the distance L' = |w|.  Element n at q_n from the ring centre
    (room axes) answers with its far-field envelope at u', the phase -k (|L' u' - q_n| - L) and the amplitude
    L / |L' u' - q_n|; both are relative to the wave at the spot, which carries the path's amplitude and delay, so the
    plane-wave factor exp(j k u.d) of synth_looks is not applied on top.  The path's field vector stays fixed in space
    and is written in the (theta, phi) basis of u'.
    The envelope is read at u', not at u: otherwise the parallax between the looks would be in the element positions
    but not in the envelopes (check_nod_parallax.py synthesis).
    Still simplified: inside the head every element's envelope is the one of the ring centre's direction u', not of
    the direction seen from the element itself (up to 7 degrees apart at 0.5 m), as in the estimator's own spherical
    steering (grid_estimator.PatX.resp).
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


DEFAULT_COND = dict(snr_db=16.5, anchor_alpha=0.67, cal_phase_deg=4.5, cal_amp_db=0.4, dyn_frac=0.0, n_sweep=10,
                    card=None,         # changes of measured_card.CARD, or None: the cards of synthesize_csi.py
                    sig_xy=0.05, sig_z=0.025, sig_head=1.5, sig_dims=(0.15, 0.15, 0.075), synth_kw=None, bw_hz=20e6,
                    # pose and unit errors (rng_mode "v2" only)
                    sig_tilt=1.0,      # levelling error of the unit: pitch and roll, 1 sigma each (deg)
                    sig_nod=0.5,       # error of each look's nod angle (deg)
                    use_disp=True,     # a nod moves the ring centre (the axis is under the ring): path phases change
                    cal_share=True,    # one device: the calibration residual is the same in all looks of a camera / spot
                    cal_per_unit=False)  # one receiver: the same residual at every spot and for every camera as well
#                                       (off = every camera / spot pair draws its own; environment variable ENG_CAL_PER_UNIT=1 turns it on)
ANCHOR_H4 = {"2g4": (0.67, 0.35, 16.5), "5g": (0.56, 0.285, 15.0)}     # alpha, g, chain-A SNR
# hardware risks of "real2" (synthesize_csi.py explains every key): AX210 rows ordered by signal strength and told apart
# by "the stronger row is the reference chain", the 6 dB attenuator in front of chain B counted in the noise, gain steps
# of the two chains, 5 % of the packets labelled with a neighbouring port, 30 dB switch isolation, larger anchor error
REAL2_KW = dict(order_model="rss", order_proc="naive", sw_pad_db=6.0,
                agc=dict(mode="indep", step_db=2.0, ph_sig_deg=7.0, amp_sig_db=0.3, lvl_jit_db=2.0, raw=True, fix="table"),
                p_mis=0.05, mis_guard=True, agg="trim", leak_db=-30.0, alpha_err_deg=6.0, alpha_err_db=0.5)


def cond_params(cond, band, exam=False):
    """Errors of one condition.  "design": the sizes the design assumes, nobody in the room.  "real2": SNR 4 dB lower,
    calibration residual 8 deg / 0.6 dB, spot error 8 / 4 cm, heading 3 deg, levelling 2 deg, nod 1 deg, 6 sweeps, 20 %
    of the paths moving and the hardware risks of REAL2_KW.  Exam rooms: 35 % of the paths moving in both.
    "design_card", "real2_card": the same but for the card, which is the one of our recordings (measured_card.py).
    There the sign flips now and then: as often as we saw it at 2.4 GHz, and for real2 as often as at 5 GHz."""
    cond, measured = cond.removesuffix("_card"), cond.endswith("_card")
    alpha, g, snr = ANCHOR_H4[band]
    c = dict(DEFAULT_COND, anchor_alpha=alpha, snr_db=snr)
    c["dyn_frac"] = 0.35 if exam else 0.0
    if cond == "real2":
        c.update(snr_db=snr - 4.0, cal_phase_deg=8.0, cal_amp_db=0.6, sig_xy=0.08, sig_z=0.04, sig_head=3.0, n_sweep=6,
                 synth_kw=dict(REAL2_KW), dyn_frac=(0.35 if exam else 0.20), sig_tilt=2.0, sig_nod=1.0)
    elif cond != "design":
        raise ValueError(f"unknown condition {cond!r} | possible: {', '.join(CONDITIONS)}")
    if flag("ENG_CAL_PER_UNIT"):
        c["cal_per_unit"] = True
    if measured:
        c["card"] = {} if cond == "design" else dict(flips_per_s=2.0, jitter_db=2.0)
        if c["synth_kw"]:
            other_card = ("order_model", "order_proc", "agc", "agg")
            c["synth_kw"] = {k: v for k, v in c["synth_kw"].items() if k not in other_card}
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
        """Estimated room size, spot positions and headings.  legacy: the draws of the removed test programs (they depend on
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


def synth_looks(sc, nec_db, looks, cond, rng_mode, pats_np):
    """Observations X[look][cam, spot] (M, K) and per-link stats[look][cam, spot] with the columns of STATS.
    Random streams: crc("sig", scene, band, seed, cam, look * n_spot + spot)."""
    n, nc = sc.n_spot, sc.n_cam
    df = make_df(cond["bw_hz"])
    k0 = 2.0 * np.pi * sc.fc / C0
    dyn_std = DYN_STD_DEG[sc.band]
    wrong = set(cond) - set(DEFAULT_COND) - {"snr_boost_db", "los_only", "near"}
    if wrong or rng_mode not in RNG_MODES:
        raise ValueError(f"unknown condition keys {sorted(wrong)} or rng_mode {rng_mode!r} | possible keys: "
                         f"{', '.join(DEFAULT_COND)}, snr_boost_db, los_only, near; rng_mode: {', '.join(RNG_MODES)}")
    skw = dict(n_sweep=cond["n_sweep"], dyn_frac=cond["dyn_frac"], dyn_std_deg=dyn_std, cal_phase_deg=cond["cal_phase_deg"],
               cal_amp_db=cond["cal_amp_db"], snr_db=cond["snr_db"] + cond.get("snr_boost_db", 0.0), flip_mode="sign_anchor", anchor_alpha=cond["anchor_alpha"],
               agg_mode="conj", include_ref=True, weight_by_ref_amp=True, card=cond["card"], **(cond["synth_kw"] or {}))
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
    cal, poses = {}, {}  # poses: the packets of each camera and spot, for the card that we measured
    mask = sc.pair_mask
    for li, look in enumerate(looks):
        key, yoff, disp = look_parts(look)
        if key not in pats_np:
            pats_np[key] = make_pattern(nec_db[(key, sc.band)], sc.fc)
        Xl = None
        st_l = np.zeros((nc, n, len(STATS)), dtype=np.float32)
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
                if "packets" in st:
                    poses.setdefault((r, i), []).append(st)
                    X = np.zeros((p.n_elem + 1, len(df)))       # filled in below, when all poses are there
                if Xl is None:
                    Xl = np.zeros((nc, n) + X.shape, dtype=np.complex64)
                Xl[r, i] = X
                if "sign_acc" in st:
                    st_l[r, i, :4] = (st["los_frac"], st["sign_acc"],
                                      st.get("row_wrong_kept", 0.0), st.get("row_dropped", 0.0))
        out.append(Xl)
        stats.append(st_l)
    for (r, i), seen in poses.items():
        _through_the_card(sc, cond, r, i, seen, out, stats)
    return out, stats, df


def _through_the_card(sc, cond, r, i, seen, out, stats):
    """Fills in the CSI and the stats of camera r at spot i.  seen: what synth_risk said about each pose."""
    key = ("card", sc.scene_id, sc.band, sc.seed)
    value, strength, shares = measured_card.receive(
        [st["packets"] for st in seen], {"2g4": "2.4", "5g": "5"}[sc.band], {**measured_card.CARD, **cond["card"]},
        seen[0]["anchor"], measured_card.LEVEL_PAD_DB - 20 * np.log10(seen[0]["pads"]),
        np.random.default_rng(crc(*key, r, int(sc.spot_ids[i]))), np.random.default_rng(crc(*key)))
    for li, st in enumerate(seen):
        if value is not None:
            size = np.sqrt(np.mean(strength[li] ** 2))
            X = np.vstack([value[li] * st["pads"], np.full((1, value.shape[2]), st["cal_out"]["c_ref"])])
            out[li][r, i] = X * (strength[li] / size if size > 0 else 0.0)
        stats[li][r, i] = [st["los_frac"]] + [shares[li][name] for name in STATS[1:]]
