"""Step 2 of the cover calculation: size of the cover's effect on the antenna responses, and NEC2 tables with the cover.   [simulation]
Input: <COVER_OUT, default head_cover/out>/<case>_<up|lo|ref>_<source>.npz of cover_far_field_fdtd.py (case names there).
1) metrics of the cover's scattered field per case (from cover_far_field_fdtd.py outputs),
2) NEC2 tables with the cover: every element's NEC2 response + c_k x (scattered field of the cover for a current source
   at that element), c_k = least-squares scale between the NEC2 response and the free-space field of the same source
   (first-order model; the cover's reaction on the wire currents and its scattering of the parasitic currents are left out).
Usage: python make_cover_tables.py metrics [line|point|edge]                       (default line)
       python make_cover_tables.py tables <nec in.npy> <out.npy> <case,case> [line|point|edge] [1|17]   (adds to <out.npy>;
              1 = one-source model, the default; 17 = 17-source model, keys <case>m)
       python make_cover_tables.py tabdiff <nec in.npy> <cover tables.npy>"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("COVER_OUT") or os.path.join(HERE, "out")
BASE = "d120_16xrk2j_H4"
BAND = "2g4"
TILTS = (0, 40, -40)
SOURCES = ("line", "point", "edge")       # source models of cover_far_field_fdtd.py
# names with "e" at the end: the wall as an effective medium (thin_wall_medium.py); the others: the first construction
ALL = ("F12e", "S12e", "S12ne", "F16he", "F08e", "F16e", "F20e", "F12he", "W12e", "FR", "FR+A12e", "FR+F12e",
       "F12", "F16h", "F08", "T08", "T12", "T16", "T20", "T12h", "T16h", "W12", "FR+T12", "T12s")


def load(case, elem, kind):
    fp = os.path.join(OUT, f"{case}_{elem}_{kind}.npz")
    if not os.path.exists(fp):
        raise SystemExit(f"{fp} not found: make it with cover_far_field_fdtd.py {case} {elem} {kind}")
    d = np.load(fp)
    return d["eth"], d["eph"]            # (144 phi, 37 theta), phi step 2.5, theta step 5


def scat(case, elem, kind, free="FREE"):
    a, b = load(case, elem, kind)
    a0, b0 = load(free, elem, kind)
    return a - a0, b - b0, a0, b0


def rot_phi(f, steps):
    """Pattern of the same source turned by steps x 2.5 deg about z: f'(phi) = f(phi - phi_k)."""
    return np.roll(f, steps, axis=0)


def elem_fields(case, kind, free="FREE"):
    """Free-space field and scattered field of all 16 ring elements and the reference on the fine grid (head frame)."""
    up, lo, rf = scat(case, "up", kind, free), scat(case, "lo", kind, free), scat(case, "ref", "line", free)       # the reference was only computed with the line source
    d_th, d_ph, e_th, e_ph = [], [], [], []
    for k in range(16):
        s = up if k % 2 == 0 else lo
        d_th.append(rot_phi(s[0], 9 * k)); d_ph.append(rot_phi(s[1], 9 * k))
        e_th.append(rot_phi(s[2], 9 * k)); e_ph.append(rot_phi(s[3], 9 * k))
    return (np.array(d_th), np.array(d_ph), np.array(e_th), np.array(e_ph)), rf


def metrics(kind="line", free=None, only=None):
    """free: the case every other case is compared with (default FREE = empty space; COVER_FREE=FR compares
    "frame + cover" with "frame only").  only: restrict to these cases (COVER_ONLY)."""
    free = free or os.environ.get("COVER_FREE", "FREE")
    only = only or [c for c in os.environ.get("COVER_ONLY", "").split(",") if c]
    th = np.radians(np.arange(0, 181, 5))
    band = (th >= np.radians(30 - 1e-6)) & (th <= np.radians(150 + 1e-6))        # elevation -60..+60 deg
    w = np.sin(th)[None, :] * np.ones((144, 1))
    wrong = [c for c in [free, *only] if c not in ("FREE", *ALL)]
    if wrong:
        raise SystemExit(f"unknown case {', '.join(wrong)} in COVER_FREE / COVER_ONLY | possible: FREE, {', '.join(ALL)}")
    wanted = [c for c in ALL if c != free and (not only or c in only)]
    cases = [c for c in wanted
             if all(os.path.exists(os.path.join(OUT, f"{c}_{e}_{k2}.npz")) for e, k2 in (("up", kind), ("lo", kind), ("ref", "line")))]
    if len(cases) < len(wanted):
        print(f"no far fields in {OUT}, left out: {', '.join(c for c in wanted if c not in cases)}")
    if not cases:
        raise SystemExit("nothing to compare: run cover_far_field_fdtd.py first")
    print(f"source model: {kind}; compared with: {free}; directions: elevation -60..+60 deg, all azimuths; weights sin(theta)")
    print("case    elem | scattered/direct RMS dB | mean gain change dB | co-pol phase change deg RMS / p95 / max | co-pol level change dB RMS / p95")
    res = {}
    for c in cases:
        (dth, dph, eth, eph), rf = elem_fields(c, kind, free)
        for name, sl in (("up", 0), ("lo", 1), ("ref", None)):
            if sl is None:
                a, b, a0, b0 = rf
            else:
                a, b, a0, b0 = dth[sl], dph[sl], eth[sl], eph[sl]
            ww = w[:, band]
            p0 = (np.abs(a0) ** 2 + np.abs(b0) ** 2)[:, band]
            ps = (np.abs(a) ** 2 + np.abs(b) ** 2)[:, band]
            rel = 10 * np.log10(np.sum(ps * ww) / np.sum(p0 * ww))
            p1 = (np.abs(a0 + a) ** 2 + np.abs(b0 + b) ** 2)[:, band]
            gain = 10 * np.log10(np.sum(p1 * ww) / np.sum(p0 * ww))
            # co-polar change: project the total field on the direct field's polarisation
            num = (np.conj(a0) * (a0 + a) + np.conj(b0) * (b0 + b))[:, band]
            ratio = num / p0
            strong = p0 >= 0.1 * p0.max()
            ph = np.degrees(np.angle(ratio[strong]))
            am = 20 * np.log10(np.abs(ratio[strong]))
            res[(c, name)] = ratio
            print(f"{c:7s} {name:4s} | {rel:7.1f} | {gain:+6.2f} | {np.sqrt(np.mean(ph ** 2)):5.2f} / {np.percentile(np.abs(ph), 95):5.2f} / {np.abs(ph).max():5.2f}"
                  f" | {np.sqrt(np.mean(am ** 2)):5.2f} / {np.percentile(np.abs(am), 95):5.2f}   (strong directions {100 * strong.mean():.0f} %)")
        # what the switched array uses: element response relative to the reference, change by the cover
        (dth, dph, eth, eph), rf = elem_fields(c, kind, free)
        allp, alla = [], []
        r_ratio = (np.conj(rf[2]) * (rf[2] + rf[0]) + np.conj(rf[3]) * (rf[3] + rf[1])) / (np.abs(rf[2]) ** 2 + np.abs(rf[3]) ** 2 + 1e-30)
        for k in range(16):
            p0 = np.abs(eth[k]) ** 2 + np.abs(eph[k]) ** 2
            rk = (np.conj(eth[k]) * (eth[k] + dth[k]) + np.conj(eph[k]) * (eph[k] + dph[k])) / (p0 + 1e-30)
            pr = np.abs(rf[2]) ** 2 + np.abs(rf[3]) ** 2
            ok = (p0 >= 0.1 * p0[:, band].max()) & (pr >= 0.1 * pr[:, band].max()) & band[None, :]
            q = (rk / r_ratio)[ok]
            allp.append(np.degrees(np.angle(q))); alla.append(20 * np.log10(np.abs(q)))
        allp, alla = np.concatenate(allp), np.concatenate(alla)
        # a common factor of all elements does not matter: remove the mean (complex) change
        print(f"{c:7s} element / reference: phase RMS {np.sqrt(np.mean(allp ** 2)):5.2f} deg (mean {allp.mean():+5.2f}, sd {allp.std():5.2f}, p95 {np.percentile(np.abs(allp - allp.mean()), 95):5.2f}, "
              f"max {np.abs(allp - allp.mean()).max():5.2f}) | level sd {alla.std():5.2f} dB (mean {alla.mean():+5.2f}, p95 {np.percentile(np.abs(alla - alla.mean()), 95):5.2f})")
    return res


def bil(f, th, ph):
    """Bilinear interpolation of a (144, 37) field at angles (rad)."""
    t = np.clip(np.degrees(th) / 5.0, 0, 36 - 1e-9)
    p = (np.degrees(ph) % 360.0) / 2.5
    i0, j0 = np.floor(p).astype(int), np.floor(t).astype(int)
    fi, fj = p - i0, t - j0
    i1, j1 = (i0 + 1) % 144, j0 + 1
    i0 = i0 % 144
    return (f[i0, j0] * (1 - fi) * (1 - fj) + f[i1, j0] * fi * (1 - fj) + f[i0, j1] * (1 - fi) * fj + f[i1, j1] * fi * fj)


def to_world(f_th, f_ph, tilt_deg):
    """Head-frame field (fine grid) -> world theta / phi components on the table grid (72 x 37) of a head nodded by tilt."""
    th = np.radians(np.arange(0, 181, 5))[None, :] * np.ones((72, 1))
    ph = np.radians(np.arange(0, 360, 5))[:, None] * np.ones((1, 37))
    if not tilt_deg:
        return bil(f_th, th, ph), bil(f_ph, th, ph)
    t = np.radians(float(tilt_deg))
    Ry = np.array([[np.cos(t), 0.0, np.sin(t)], [0.0, 1.0, 0.0], [-np.sin(t), 0.0, np.cos(t)]])
    u = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], axis=-1)
    uh = u @ Ry                                     # head-frame direction = Ry^T u
    th2 = np.arccos(np.clip(uh[..., 2], -1.0, 1.0))
    ph2 = np.arctan2(uh[..., 1], uh[..., 0])
    tb = np.stack([np.cos(th2) * np.cos(ph2), np.cos(th2) * np.sin(ph2), -np.sin(th2)], axis=-1)
    pb = np.stack([-np.sin(ph2), np.cos(ph2), np.zeros_like(ph2)], axis=-1)
    Eh = bil(f_th, th2, ph2)[..., None] * tb + bil(f_ph, th2, ph2)[..., None] * pb
    E = Eh @ Ry.T                                   # world vector = Ry Eh
    tb0 = np.stack([np.cos(th) * np.cos(ph), np.cos(th) * np.sin(ph), -np.sin(th)], axis=-1)
    pb0 = np.stack([-np.sin(ph), np.cos(ph), np.zeros_like(ph)], axis=-1)
    return np.sum(E * tb0, axis=-1), np.sum(E * pb0, axis=-1)


def fit(e_nec_th, e_nec_ph, e0_th, e0_ph):
    w = np.sin(np.radians(np.arange(0, 181, 5)))[None, :]
    num = np.sum((np.conj(e0_th) * e_nec_th + np.conj(e0_ph) * e_nec_ph) * w)
    den = np.sum((np.abs(e0_th) ** 2 + np.abs(e0_ph) ** 2) * w)
    c = num / den
    rho = abs(num) / np.sqrt(den * np.sum((np.abs(e_nec_th) ** 2 + np.abs(e_nec_ph) ** 2) * w))
    return c, rho


def _stack(f_th, f_ph, w):
    return np.concatenate([(f_th * w).ravel(), (f_ph * w).ravel()])


def tables(nec_in, out_p, cases, kind="line", model="1"):
    """model "1": every element's own source only (used for the verdict).  model "17": the NEC2 response of an element is fitted with the free-space fields of all 17
    sources (16 ring elements + reference), so the cover's scattering of the currents induced on the other antennas
    is included as well; key suffix <case>m."""
    db = np.load(nec_in, allow_pickle=True).item()
    out = {}
    w = np.sqrt(np.sin(np.radians(np.arange(0, 181, 5)))[None, :] * np.ones((72, 1)))
    for c in cases:
        (dth, dph, eth, eph), rf = elem_fields(c, kind)
        for tilt in TILTS:
            key = BASE if not tilt else f"{BASE}_t{tilt:+d}"
            d = dict(db[(key, BAND)])
            e_t, e_p = np.array(d["eth"], dtype=np.complex128), np.array(d["eph"], dtype=np.complex128)
            r_t, r_p = np.array(d["ref_eth"], dtype=np.complex128), np.array(d["ref_eph"], dtype=np.complex128)
            F0 = [to_world(eth[k], eph[k], tilt) for k in range(16)] + [to_world(rf[2], rf[3], tilt)]
            S = [to_world(dth[k], dph[k], tilt) for k in range(16)] + [to_world(rf[0], rf[1], tilt)]
            A = np.array([_stack(a, b, w) for a, b in F0]).T                      # (2 x 72 x 37, 17)
            tg = [(e_t[k], e_p[k]) for k in range(16)] + [(r_t, r_p)]
            expl, cself, add_t, add_p = [], [], [], []
            for k in range(17):
                y = _stack(tg[k][0], tg[k][1], w)
                if model == "1":
                    cv = np.zeros(17, dtype=np.complex128)
                    cv[k] = np.vdot(A[:, k], y) / np.vdot(A[:, k], A[:, k])
                else:
                    cv = np.linalg.lstsq(A, y, rcond=None)[0]
                expl.append(1.0 - np.linalg.norm(y - A @ cv) ** 2 / np.linalg.norm(y) ** 2)
                cself.append(cv[k])
                add_t.append(sum(cv[j] * S[j][0] for j in range(17) if cv[j] != 0))
                add_p.append(sum(cv[j] * S[j][1] for j in range(17) if cv[j] != 0))
            for k in range(16):
                e_t[k] += add_t[k]
                e_p[k] += add_p[k]
            d["eth"], d["eph"] = e_t.astype(np.complex64), e_p.astype(np.complex64)
            d["ref_eth"] = (r_t + add_t[16]).astype(np.complex64)
            d["ref_eph"] = (r_p + add_p[16]).astype(np.complex64)
            nk = BASE.replace("_H4", f"{c.replace('+', 'p')}{'m' if model != '1' else ''}_H4") + ("" if not tilt else f"_t{tilt:+d}")
            out[(nk, BAND)] = d
            expl, cself = np.array(expl), np.array(cself)
            print(f"{c} model {model} tilt {tilt:+3d}: explained power ring {expl[:16].min():.3f}..{expl[:16].max():.3f} (mean {expl[:16].mean():.3f}; "
                  f"correlation {np.sqrt(expl[:16]).min():.3f}..{np.sqrt(expl[:16]).max():.3f}), reference {expl[16]:.3f} (correlation {np.sqrt(expl[16]):.3f}); "
                  f"|c_self| {np.abs(cself[:16]).min():.3g}..{np.abs(cself[:16]).max():.3g}, ref {abs(cself[16]):.3g} -> {nk}")
    if os.path.exists(out_p):
        old = np.load(out_p, allow_pickle=True).item()
        old.update(out)
        out = old
    np.save(out_p, out, allow_pickle=True)
    print("saved", out_p, len(out), "tables")


def tabdiff(nec_in, cov_p, keys=None):
    """What an estimator that keeps the old table gets wrong: change of every element's response relative to the
    reference (co-polar projection), cover table vs base table, elevation -60..+60 deg, level head."""
    db = np.load(nec_in, allow_pickle=True).item()
    cv = np.load(cov_p, allow_pickle=True).item()
    th = np.radians(np.arange(0, 181, 5))
    band = (th >= np.radians(30 - 1e-6)) & (th <= np.radians(150 + 1e-6))
    d0 = db[(BASE, BAND)]
    e0t, e0p = np.asarray(d0["eth"], dtype=complex), np.asarray(d0["eph"], dtype=complex)
    r0t, r0p = np.asarray(d0["ref_eth"], dtype=complex), np.asarray(d0["ref_eph"], dtype=complex)
    rows = {}
    for (k, b) in sorted(cv):
        if "_t" in k or (keys and k not in keys):
            continue
        d = cv[(k, b)]
        et, ep = np.asarray(d["eth"], dtype=complex), np.asarray(d["eph"], dtype=complex)
        rt, rp = np.asarray(d["ref_eth"], dtype=complex), np.asarray(d["ref_eph"], dtype=complex)
        pr = np.abs(r0t) ** 2 + np.abs(r0p) ** 2
        qr = (np.conj(r0t) * rt + np.conj(r0p) * rp) / (pr + 1e-30)
        ph, am, ds = [], [], []
        for m in range(16):
            p0 = np.abs(e0t[m]) ** 2 + np.abs(e0p[m]) ** 2
            q = (np.conj(e0t[m]) * et[m] + np.conj(e0p[m]) * ep[m]) / (p0 + 1e-30)
            ok = (p0 >= 0.1 * p0[:, band].max()) & (pr >= 0.1 * pr[:, band].max()) & band[None, :]
            z = (q / qr)[ok]
            ph.append(np.degrees(np.angle(z))); am.append(20 * np.log10(np.abs(z)))
            ds.append(10 * np.log10(np.sum((np.abs(et[m] - e0t[m]) ** 2 + np.abs(ep[m] - e0p[m]) ** 2)[:, band] * np.sin(th)[None, band])
                                    / np.sum(p0[:, band] * np.sin(th)[None, band])))
        ph, am = np.concatenate(ph), np.concatenate(am)
        ph0 = ph - ph.mean()
        rows[k] = dict(scat_db=float(np.mean(ds)), ph_rms=float(np.sqrt(np.mean(ph0 ** 2))), ph_p95=float(np.percentile(np.abs(ph0), 95)),
                       ph_max=float(np.abs(ph0).max()), am_sd=float(am.std()), am_p95=float(np.percentile(np.abs(am - am.mean()), 95)),
                       ph_mean=float(ph.mean()), am_mean=float(am.mean()))
        r = rows[k]
        print(f"{k:28s} added field / table field {r['scat_db']:6.1f} dB | element / reference phase: sd {r['ph_rms']:5.2f} deg, p95 {r['ph_p95']:5.2f}, max {r['ph_max']:5.2f} "
              f"(mean {r['ph_mean']:+5.2f}) | level: sd {r['am_sd']:4.2f} dB, p95 {r['am_p95']:4.2f} (mean {r['am_mean']:+5.2f})")
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 2 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    cmd, rest = sys.argv[1], sys.argv[2:]
    src = (rest[:1] if cmd == "metrics" else rest[3:4]) or ["line"]
    if src[0] not in SOURCES:
        raise SystemExit(f"unknown source {src[0]} | possible: {', '.join(SOURCES)}")
    if cmd == "metrics":
        metrics(src[0])
    elif cmd == "tabdiff" and len(rest) == 2:
        tabdiff(*rest)
    elif cmd == "tables" and len(rest) in (3, 4, 5) and (rest[4:] or ["1"])[0] in ("1", "17"):
        tables(rest[0], rest[1], rest[2].split(","), src[0], (rest[4:] or ["1"])[0])
    else:
        raise SystemExit(__doc__)
