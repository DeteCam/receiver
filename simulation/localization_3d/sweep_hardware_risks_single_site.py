"""Quick estimate: how far one-site direction finding moves when one hardware or calibration factor of
the four core risks (AX210 CSI, chain A/B separation, 16-element calibration table, AR pose) is made worse at a time.   [simulation]
Plane wave, one site, three nod poses (0 / +-40 deg), 2.4 GHz, no room reflections, no people: not a conclusion of the
repository.  The room-level check of the rules that tell the two chains apart is in
simulation/결과_위치_추정.md.

Usage: python3 localization_3d/sweep_hardware_risks_single_site.py [ntrial (default 1200)] [groups, comma separated (default all)]
  groups  base cal dd anchor agcbias agcjit sign swap rows rows_jit snr yaw real2
          real2 = every error at the size of the harder condition of the room calculation (signal_model.REAL2_KW), and 2x / 4x that
Environment: NEC_FILES=a.npy,b.npy (later files win; needs d120_16xrk2j_H4 and its _t+40 / _t-40 poses, the head XT40W40r
             with the ring elements already scaled by the ring path gain of front end H4: default nec_cab8_2g4_H4.npy)
Output: one line per condition: angle error median / mean / 90th percentile / share over 20 deg, azimuth and elevation error,
        sign errors, kept row swaps, dropped packets.  Saved runs: simulation/results/hardware_risk_sweep_single_site.txt.

Signal per packet (per pose p, switch state k):
  chain A  y_A = g c r_p + n_A
  chain B  y_B = g c s G_B pad (alpha r_p + m_pk) + n_B   (s = +-1 per-packet flip, G_B = chain-B gain/phase error,
                                                           g = common transmit-level jitter, only when lvl_jit_db > 0)
  receiver: z = y_B / (pad y_A), sign by the anchor (closer to alpha_hat), ring ratio q = s_hat z - alpha_hat
Estimator: per pose, projection of [1, q_1..q_16] on span{[r_th, e_th], [r_ph, e_ph]} (model table x port constants),
Student-t log likelihood (nu 6, n_eff 10) summed over the poses, 1 deg grid.
Row rules (swap_rule): none (rows always right), rss (rows sorted by strength in 1 dB steps, stronger = reference: the rule in use),
rssdrop (rss, packets with rows within 1 dB dropped), template (the row nearer the reference level of the all-off state, packets
within 0.5 dB of a tie dropped), content (idealised: always right).
lvl_jit_db is the common per-packet transmit-level jitter of the room calculations
(real2: 2 dB).  Without it the template rule looked better than rss; group rows_jit repeats both rules with it.
"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from antenna_pattern_3d import load_nec  # noqa: E402

if "--help" in sys.argv:
    raise SystemExit(__doc__)
NTRIAL = int(sys.argv[1]) if len(sys.argv) > 1 else 1200
KEY = "d120_16xrk2j_H4"
POSES = [(KEY, 0.0), (KEY + "_t+40", 40.0), (KEY + "_t-40", -40.0)]
ALPHA, PAD = 0.67, 10 ** (-6 / 20)
NU, NEFF = 6.0, 10.0


db = load_nec()
PH0 = np.radians(np.arange(0, 360, 5.0))
TH0 = np.radians(np.arange(0, 181, 5.0))


def interp(arr, th, ph):
    """bilinear complex interpolation of arr[..., 72 phi, 37 theta] at (th, ph) radians (1-d arrays, same length)."""
    fp = (np.mod(ph, 2 * np.pi) / np.radians(5.0))
    ip0 = np.floor(fp).astype(int) % 72
    ip1 = (ip0 + 1) % 72
    wp = fp - np.floor(fp)
    ft = np.clip(th / np.radians(5.0), 0, 36 - 1e-9)
    it0 = np.floor(ft).astype(int)
    it1 = it0 + 1
    wt = ft - it0
    a00 = arr[..., ip0, it0]
    a01 = arr[..., ip0, it1]
    a10 = arr[..., ip1, it0]
    a11 = arr[..., ip1, it1]
    return (a00 * (1 - wp) * (1 - wt) + a01 * (1 - wp) * wt + a10 * wp * (1 - wt) + a11 * wp * wt)


# ---------------- smooth random direction-dependent error field (head frame) ----------------
def legendre_all(x, L):
    P = [np.ones_like(x), x]
    for l in range(1, L):
        P.append(((2 * l + 1) * x * P[l] - l * P[l - 1]) / (l + 1))
    return P[:L + 1]


def make_field(rng, n_items, L=3, M=3):
    """returns coefficient arrays for a smooth real field f(th, ph) = sum c_lm P_l(cos th) cos(m ph + phi_lm)."""
    c = rng.normal(0, 1, (n_items, L + 1, M + 1)) / (1.0 + np.arange(L + 1))[None, :, None]
    phs = rng.uniform(0, 2 * np.pi, (n_items, L + 1, M + 1))
    return c, phs


def eval_field(coef, th, ph):
    c, phs = coef
    L, M = c.shape[1] - 1, c.shape[2] - 1
    P = legendre_all(np.cos(th), L)
    out = np.zeros((c.shape[0], th.size))
    for l in range(L + 1):
        for m in range(M + 1):
            out += c[:, l, m][:, None] * P[l][None, :] * np.cos(m * ph[None, :] + phs[:, l, m][:, None])
    return out


def world_to_head(th, ph, nod_deg):
    """direction in world frame -> head frame for a head nodded by nod_deg about y."""
    v = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)])
    a = -np.radians(nod_deg)
    R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    w = R @ v
    return np.arccos(np.clip(w[2], -1, 1)), np.arctan2(w[1], w[0])


# ---------------- search grid (1 deg) ----------------
gph = np.radians(np.arange(0, 360, 1.0))
gth = np.radians(np.arange(20, 161, 1.0))
GPH, GTH = np.meshgrid(gph, gth, indexing="ij")
GPH, GTH = GPH.ravel(), GTH.ravel()
NS = GPH.size

# model columns per pose: [ref, ring 1..16] for theta- and phi-polarised incidence
COLS = []
for key, _ in POSES:
    d = db[(key, "2g4")]
    ct = np.concatenate([interp(d["ref_eth"], GTH, GPH)[None], interp(d["eth"], GTH, GPH)], axis=0).T  # (NS, 17)
    cp = np.concatenate([interp(d["ref_eph"], GTH, GPH)[None], interp(d["eph"], GTH, GPH)], axis=0).T
    COLS.append((ct.astype(np.complex64), cp.astype(np.complex64)))
LREF = float(np.median(np.abs(db[(KEY, "2g4")]["ref_eth"][:, 18])))


def gram_inv(ct, cp, lam=0.02):
    g11 = np.sum(np.abs(ct) ** 2, 1)
    g22 = np.sum(np.abs(cp) ** 2, 1)
    g12 = np.sum(ct.conj() * cp, 1)
    tr = 0.5 * (g11 + g22)
    a, dd = g11 + lam * tr, g22 + lam * tr
    det = a * dd - np.abs(g12) ** 2
    return a / det, dd / det, g12 / det   # inverse = [[dd, -g12],[-conj g12, a]]/det -> store pieces


def build_est(port_hat):
    """estimator columns with the calibrated port constants (port_hat: (16,) complex, applied to ring rows)."""
    out = []
    w = np.concatenate([[1.0], port_hat]).astype(np.complex64)
    for ct, cp in COLS:
        ct2, cp2 = ct * w[None, :], cp * w[None, :]
        a_, d_, g12 = gram_inv(ct2, cp2)
        out.append((ct2, cp2, a_, d_, g12))
    return out


def estimate(EST, X):
    """X: list over poses of (T, 17) data vectors; returns indices of best grid point (T,)."""
    ll = np.zeros((X[0].shape[0], NS), dtype=np.float32)
    for (ct, cp, a_, d_, g12), x in zip(EST, X):
        b1 = x.conj() @ ct.T     # (T, NS)  = sum conj(x) c   -> use conj consistently
        b2 = x.conj() @ cp.T
        b1, b2 = np.conj(b1), np.conj(b2)   # c^H x
        q = (np.abs(b1) ** 2 * d_[None] + np.abs(b2) ** 2 * a_[None]
             - 2 * np.real(np.conj(b1) * b2 * g12[None]))
        s = np.clip(q / (np.sum(np.abs(x) ** 2, 1)[:, None] + 1e-30), 0, 0.999)
        ll += (-0.5 * (NU + 1) * np.log1p((2 * NEFF / NU) * np.maximum(1 - s, 5e-3))).astype(np.float32)
    return np.argmax(ll, axis=1)


def ang_err(th1, ph1, th2, ph2):
    v1 = np.stack([np.sin(th1) * np.cos(ph1), np.sin(th1) * np.sin(ph1), np.cos(th1)])
    v2 = np.stack([np.sin(th2) * np.cos(ph2), np.sin(th2) * np.sin(ph2), np.cos(th2)])
    return np.degrees(np.arccos(np.clip(np.sum(v1 * v2, 0), -1, 1)))


BASE = dict(snr_db=16.5 + 10 * np.log10(52), n_sweep=10, n_pk=5, cal_ph=4.5, cal_db=0.4, a_ph=3.0, a_db=0.25,
            dd_ph=0.0, dd_db=0.0, agc_jit_ph=0.0, agc_jit_db=0.0, agc_bias_ph=0.0, agc_bias_db=0.0,
            p_sign=0.0, p_swap=0.0, swap_rule="none", agg="mean", calib="ideal", yaw_sig=0.0, lvl_jit_db=0.0)


CHOICES = dict(swap_rule=("none", "rss", "rssdrop", "template", "content"), agg=("mean", "median", "trim"), calib=("ideal", "fit"))


def run(cond, ntrial=NTRIAL, seed=1):
    c = dict(BASE, **cond)
    wrong = [k for k in cond if k not in BASE] + [f"{k}={c[k]}" for k, v in CHOICES.items() if c[k] not in v]
    if wrong:
        raise ValueError(f"unknown setting {', '.join(wrong)} | keys: {', '.join(BASE)}; {CHOICES}")
    rng = np.random.default_rng(seed)
    th_t = np.radians(rng.uniform(35, 125, ntrial))           # elevation -35 .. +55 deg
    ph_t = rng.uniform(0, 2 * np.pi, ntrial)
    psi = rng.uniform(0, np.pi, ntrial)                       # linear polarisation of unknown tilt
    aV, aH = np.cos(psi), np.sin(psi)
    sig_n = LREF * 10 ** (-c["snr_db"] / 20)
    # direction-dependent model error fields (head frame), one per (17 antennas x 2 pols) x (phase, amp)
    use_dd = c["dd_ph"] > 0 or c["dd_db"] > 0
    if use_dd:
        fr = np.random.default_rng(seed + 777)
        fph, fam = make_field(fr, 34), make_field(fr, 34)
        # scale to the wanted RMS over the sphere (sampled)
        tq = np.arccos(fr.uniform(-1, 1, 4000)); pq = fr.uniform(0, 2 * np.pi, 4000)
        sph = np.sqrt(np.mean(eval_field(fph, tq, pq) ** 2)); sam = np.sqrt(np.mean(eval_field(fam, tq, pq) ** 2))

    def dd_mult(th, ph, nod):
        if not use_dd:
            return None
        th_h, ph_h = world_to_head(th, ph, nod)
        P = np.radians(c["dd_ph"]) * eval_field(fph, th_h, ph_h) / sph
        A = c["dd_db"] * eval_field(fam, th_h, ph_h) / sam
        return (10 ** (A / 20) * np.exp(1j * P)).reshape(17, 2, -1)   # (antenna, pol, n)

    # true hardware port constants vs calibrated ones
    port_true = np.exp(1j * rng.uniform(-np.pi, np.pi, 16)) * 10 ** (rng.normal(0, 1.0, 16) / 20)
    if c["calib"] == "ideal":
        res = 10 ** (rng.normal(0, c["cal_db"], 16) / 20) * np.exp(1j * np.radians(rng.normal(0, c["cal_ph"], 16)))
        port_hat = port_true * res
    else:   # "fit": least-squares fit of the 16 port constants from calibration measurements (true patterns incl. dd)
        cal_az = np.radians(np.arange(0, 360, 15.0)); cal_th = np.full_like(cal_az, np.pi / 2)
        num = np.zeros(16, complex); den = np.zeros(16)
        for (key, nod) in POSES:
            d = db[(key, "2g4")]
            for (pv, ph_) in [(1.0, 0.0), (2 ** -0.5, 2 ** -0.5), (2 ** -0.5, -(2 ** -0.5))]:
                mt = interp(d["eth"], cal_th, cal_az) * pv + interp(d["eph"], cal_th, cal_az) * ph_
                rt = interp(d["ref_eth"], cal_th, cal_az) * pv + interp(d["ref_eph"], cal_th, cal_az) * ph_
                ddm = dd_mult(cal_th, cal_az, nod)
                if ddm is not None:
                    mt = (interp(d["eth"], cal_th, cal_az) * ddm[1:, 0] * pv + interp(d["eph"], cal_th, cal_az) * ddm[1:, 1] * ph_)
                    rt = (interp(d["ref_eth"], cal_th, cal_az) * ddm[0, 0] * pv + interp(d["ref_eph"], cal_th, cal_az) * ddm[0, 1] * ph_)
                meas = port_true[:, None] * mt / rt[None, :]          # measured ring ratio (noise-free calibration)
                model = (interp(d["eth"], cal_th, cal_az) * pv + interp(d["eph"], cal_th, cal_az) * ph_) / \
                        (interp(d["ref_eth"], cal_th, cal_az) * pv + interp(d["ref_eph"], cal_th, cal_az) * ph_)[None, :]
                num += np.sum(np.conj(model) * meas, 1); den += np.sum(np.abs(model) ** 2, 1)
        port_hat = num / den
        res = 10 ** (rng.normal(0, c["cal_db"], 16) / 20) * np.exp(1j * np.radians(rng.normal(0, c["cal_ph"], 16)))
        port_hat = port_hat * res
    EST = build_est(port_hat)
    alpha_hat = ALPHA * 10 ** (rng.normal(0, c["a_db"]) / 20) * np.exp(1j * np.radians(rng.normal(0, c["a_ph"])))
    # AGC systematic bias per (pose, state): chain-B gain/phase differs from the calibration state
    X = []
    stats = dict(sign_err=0.0, swap=0.0, n=0)
    for pi_, (key, nod) in enumerate(POSES):
        d = db[(key, "2g4")]
        eth = interp(d["eth"], th_t, ph_t); eph = interp(d["eph"], th_t, ph_t)          # (16, T)
        rth = interp(d["ref_eth"], th_t, ph_t); rph = interp(d["ref_eph"], th_t, ph_t)  # (T,)
        ddm = dd_mult(th_t, ph_t, nod)
        if ddm is not None:
            eth, eph = eth * ddm[1:, 0], eph * ddm[1:, 1]
            rth, rph = rth * ddm[0, 0], rph * ddm[0, 1]
        r = rth * aV + rph * aH                                  # (T,)
        m = (eth * aV + eph * aH) * port_true[:, None]          # (16, T) hardware ring response
        bias = (10 ** (rng.normal(0, c["agc_bias_db"], (16, 1)) / 20)
                * np.exp(1j * np.radians(rng.normal(0, c["agc_bias_ph"], (16, 1)))))
        npk = c["n_sweep"] * c["n_pk"]
        q_all = np.zeros((16, ntrial), complex)
        for k in range(16):
            T = ntrial
            cph = np.exp(1j * rng.uniform(-np.pi, np.pi, (npk, T)))
            s = np.where(rng.random((npk, T)) < 0.5, -1.0, 1.0)
            jit = (10 ** (rng.normal(0, c["agc_jit_db"], (npk, T)) / 20)
                   * np.exp(1j * np.radians(rng.normal(0, c["agc_jit_ph"], (npk, T)))))
            nA = sig_n / np.sqrt(2) * (rng.normal(size=(npk, T)) + 1j * rng.normal(size=(npk, T)))
            nB = sig_n / np.sqrt(2) * (rng.normal(size=(npk, T)) + 1j * rng.normal(size=(npk, T)))
            yA = cph * r[None, :] + nA
            yB = cph * s * bias[k] * jit * PAD * (ALPHA * r[None, :] + m[k][None, :]) + nB
            if c["lvl_jit_db"] > 0:   # common transmit-level jitter: moves both rows, keeps their ratio (drawn only when used)
                glev = 10 ** (rng.normal(0, c["lvl_jit_db"], (npk, T)) / 20)
                yA, yB = glev * yA, glev * yB
            # row order: the driver may report rows swapped
            swp = rng.random((npk, T)) < c["p_swap"]
            if c["swap_rule"] == "rss":      # rows sorted by strength (1 dB fields), receiver takes the stronger as ref
                lA = np.round(20 * np.log10(np.abs(yA) + 1e-30)); lB = np.round(20 * np.log10(np.abs(yB) + 1e-30))
                swp = (lB > lA) | ((lB == lA) & (rng.random((npk, T)) < 0.5))
            elif c["swap_rule"] == "content":   # rows told apart by content: reference row amplitude is the same in all states
                swp = np.zeros_like(swp)        # (idealised: always right when used)
            drop = np.zeros_like(swp)
            if c["swap_rule"] in ("rssdrop", "template"):
                lA = np.round(20 * np.log10(np.abs(yA) + 1e-30)); lB = np.round(20 * np.log10(np.abs(yB) + 1e-30))
                order = (lB > lA) | ((lB == lA) & (rng.random((npk, T)) < 0.5))   # driver sorts rows by strength
                if c["swap_rule"] == "rssdrop":   # stronger row = reference, packets with rows within 1 dB dropped
                    swp = order
                    drop = np.abs(lA - lB) <= 1
                else:   # template: the row whose level is nearer the reference level seen in the all-off state
                    lref = 20 * np.log10(np.abs(r) + 1e-30)[None, :] + rng.normal(0, 0.1, (1, T))   # all-off level (many packets)
                    first, second = np.where(order, lB, lA), np.where(order, lA, lB)
                    pick_second = np.abs(second - lref) < np.abs(first - lref)
                    swp = order ^ pick_second
                    drop = np.abs(np.abs(first - lref) - np.abs(second - lref)) < 0.5
                few = np.sum(~drop, 0) < 3
                drop[:, few] = False
            r0, r1 = np.where(swp, yB, yA), np.where(swp, yA, yB)
            z = r1 / (PAD * r0)
            s_hat = np.where(np.real(z * np.conj(alpha_hat)) >= 0, 1.0, -1.0)
            wrong = rng.random((npk, T)) < c["p_sign"]
            s_hat = np.where(wrong, -s_hat, s_hat)
            q = s_hat * z - alpha_hat
            stats["sign_err"] += float(np.mean((s_hat != s) & ~swp)); stats["swap"] += float(np.mean(swp & ~drop)); stats["n"] += 1
            stats["drop"] = stats.get("drop", 0.0) + float(np.mean(drop))
            if np.any(drop):   # dropped packets: replace by the median of the kept ones of the same state (neutral)
                qm = np.where(drop, np.nan, q)
                medk = np.nanmedian(np.real(qm), 0) + 1j * np.nanmedian(np.imag(qm), 0)
                q = np.where(drop, medk[None, :], q)
            if c["agg"] == "mean":
                q_all[k] = np.mean(q, 0)
            elif c["agg"] == "median":
                q_all[k] = np.median(np.real(q), 0) + 1j * np.median(np.imag(q), 0)
            else:   # trimmed: drop the 30% farthest from the complex median, mean of the rest
                med = np.median(np.real(q), 0) + 1j * np.median(np.imag(q), 0)
                dist = np.abs(q - med[None, :])
                thr = np.quantile(dist, 0.7, axis=0)
                keep = dist <= thr[None, :]
                q_all[k] = np.sum(q * keep, 0) / np.maximum(np.sum(keep, 0), 1)
        X.append(np.concatenate([np.ones((ntrial, 1)), q_all.T], axis=1).astype(np.complex64))
    # estimate in batches
    idx = np.zeros(ntrial, int)
    for b0 in range(0, ntrial, 150):
        idx[b0:b0 + 150] = estimate(EST, [x[b0:b0 + 150] for x in X])
    th_e, ph_e = GTH[idx], GPH[idx]
    yaw = np.radians(rng.normal(0, c["yaw_sig"], ntrial)) if c["yaw_sig"] > 0 else 0.0
    ph_e = ph_e + yaw
    e = ang_err(th_t, ph_t, th_e, ph_e)
    eaz = np.degrees(np.abs(np.angle(np.exp(1j * (ph_e - ph_t)))))
    eel = np.degrees(np.abs(th_e - th_t))
    return dict(med=np.median(e), mean=np.mean(e), p90=np.percentile(e, 90), gross=100 * np.mean(e > 20),
                az_med=np.median(eaz), az_mean=np.mean(eaz), el_med=np.median(eel), el_mean=np.mean(eel),
                sign_err=100 * stats["sign_err"] / stats["n"], swap=100 * stats["swap"] / stats["n"],
                drop=100 * stats.get("drop", 0.0) / stats["n"])


def show(name, cond):
    r = run(cond)
    print(f"{name:34s} | angle med {r['med']:5.1f} mean {r['mean']:5.1f} p90 {r['p90']:5.1f} >20deg {r['gross']:5.1f}% "
          f"| az med {r['az_med']:5.1f} mean {r['az_mean']:5.1f} | el med {r['el_med']:5.1f} mean {r['el_mean']:5.1f} "
          f"| sign err {r['sign_err']:4.1f}% swap {r['swap']:4.1f}% drop {r['drop']:4.1f}%", flush=True)
    return r


if __name__ == "__main__":
    which = sys.argv[2] if len(sys.argv) > 2 else "all"
    groups = {
        "base": [("baseline (design values)", {}),
                 ("no hardware error at all", dict(cal_ph=0, cal_db=0, a_ph=0, a_db=0))],
        "cal": [(f"port cal error {p:g} deg / {p/11.25:.2f} dB", dict(cal_ph=p, cal_db=p / 11.25)) for p in (0, 4.5, 8, 15, 25, 40)],
        "dd": [(f"dir-dep model error {p:g} deg (+fit 16 ports)", dict(dd_ph=p, dd_db=p / 11.25, calib="fit", cal_ph=0, cal_db=0))
               for p in (0, 3, 6, 12, 20, 30)],
        "anchor": [(f"anchor error {p:g} deg / {p/12:.2f} dB", dict(a_ph=p, a_db=p / 12)) for p in (0, 3, 6, 12, 20)],
        "agcbias": [(f"chain-B state bias {p:g} deg / {p/23:.2f} dB", dict(agc_bias_ph=p, agc_bias_db=p / 23)) for p in (2, 5, 10, 20)],
        "agcjit": [(f"chain-B packet jitter {p:g} deg / {p/23:.2f} dB", dict(agc_jit_ph=p, agc_jit_db=p / 23)) for p in (5, 10, 20, 40)],
        "sign": [(f"extra sign errors {p:g}% ({a})", dict(p_sign=p / 100, agg=a)) for a in ("mean", "trim") for p in (5, 10, 20, 30)],
        "swap": [(f"row swaps {p:g}% ({a})", dict(p_swap=p / 100, agg=a)) for a in ("mean", "trim") for p in (2, 5, 10, 20, 40)]
                + [("row order by strength rule (rss)", dict(swap_rule="rss")), ("rss rule + trimmed", dict(swap_rule="rss", agg="trim"))],
        "rows": [("rss (mean)", dict(swap_rule="rss")), ("rss + trim", dict(swap_rule="rss", agg="trim")),
                 ("rss + drop <=1 dB + trim", dict(swap_rule="rssdrop", agg="trim")),
                 ("template level rule + trim", dict(swap_rule="template", agg="trim")),
                 ("template level rule (mean)", dict(swap_rule="template")),
                 ("real2-like with template rule", dict(cal_ph=8, cal_db=0.6, a_ph=6, a_db=0.5, snr_db=BASE["snr_db"] - 4,
                                                        n_sweep=6, agc_bias_ph=1.0, agc_bias_db=0.1, swap_rule="template", agg="trim", yaw_sig=3.0)),
                 ("2x real2 with template rule", dict(cal_ph=16, cal_db=1.2, a_ph=12, a_db=1.0, snr_db=BASE["snr_db"] - 8, n_sweep=6,
                                                      agc_bias_ph=2.0, agc_bias_db=0.2, swap_rule="template", agg="trim", yaw_sig=6.0, dd_ph=6, dd_db=0.5, calib="fit"))],
        "rows_jit": [("rss + trim, level jitter 2 dB", dict(swap_rule="rss", agg="trim", lvl_jit_db=2.0)),
                     ("template rule + trim, level jitter 2 dB", dict(swap_rule="template", agg="trim", lvl_jit_db=2.0)),
                     ("rss (mean), level jitter 2 dB", dict(swap_rule="rss", lvl_jit_db=2.0)),
                     ("template rule (mean), level jitter 2 dB", dict(swap_rule="template", lvl_jit_db=2.0))],
        "snr": [(f"camera {dv:+g} dB", dict(snr_db=BASE["snr_db"] + dv)) for dv in (-10, -20, -25, -30)],
        "yaw": [(f"receiver yaw error sigma {p:g} deg", dict(yaw_sig=p)) for p in (1.5, 3, 5, 10)],
        "real2": [("real2-like (all at real2 levels)", dict(cal_ph=8, cal_db=0.6, a_ph=6, a_db=0.5, snr_db=BASE["snr_db"] - 4,
                                                           n_sweep=6, agc_bias_ph=1.0, agc_bias_db=0.1, swap_rule="rss", agg="trim", yaw_sig=3.0)),
                  ("2x real2", dict(cal_ph=16, cal_db=1.2, a_ph=12, a_db=1.0, snr_db=BASE["snr_db"] - 8, n_sweep=6,
                                    agc_bias_ph=2.0, agc_bias_db=0.2, swap_rule="rss", agg="trim", yaw_sig=6.0, dd_ph=6, dd_db=0.5, calib="fit")),
                  ("4x real2", dict(cal_ph=32, cal_db=2.4, a_ph=24, a_db=2.0, snr_db=BASE["snr_db"] - 12, n_sweep=6,
                                    agc_bias_ph=4.0, agc_bias_db=0.4, swap_rule="rss", agg="trim", yaw_sig=12.0, dd_ph=12, dd_db=1.0, calib="fit"))],
    }
    lost = [g for g in which.split(",") if which != "all" and g not in groups]
    if lost:
        raise SystemExit(f"unknown group {', '.join(lost)} | possible: all, {', '.join(groups)}")
    for g, items in groups.items():
        if which != "all" and g not in which.split(","):
            continue
        print(f"## {g}", flush=True)
        for name, cond in items:
            show(name, cond)
