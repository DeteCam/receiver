"""Margins of the calibration measurement (hardware/보정_절차.md) for each transmitter polarisation.   [simulation]
One plane wave from a transmitter at the height of the ring centre (no room reflections), the three nod poses of the
head in use (table d120_16xrk2j_H4: ring elements already scaled by the ring path gain g of front end H4), every 5 deg
of azimuth.  Per pose, azimuth and switch port:
  reference level  = |Hr| against the largest vertical-polarisation |Hr| of the pose (dB)
  anchor margin    = alpha |Hr| / |g Hm|  (dB; below 0 dB the anchor cannot give back the per-packet sign)
  chain margin     = |Hr| / (pad (|g Hm| + alpha |Hr|))  (dB, worst phase; the rule "stronger row = reference chain"
                     needs it above the 1 dB step of the per-chain energy fields)
"any" pools 12 linear polarisations 15 deg apart (a camera antenna of unknown tilt).
alpha 0.67 (H4, 2.4 GHz), pad = the 6 dB attenuator on the Wilkinson 2 combined port.
Reference antenna: "vertical" = the NEC2 reference of the table; "tilt45" = an ideal short dipole tilted 45 deg about
the facing axis x (axis (0, sin 45, cos 45) before the nod), scaled to the mean vertical-polarisation level of the NEC2
reference in pose 0; "ideal0" = the same ideal dipole standing upright (separates the tilt from the coupling that the
NEC2 reference has and the ideal ones lack).  The ideal references are an estimate only: their coupling to the ring and
cables is not computed.
Usage: python3 localization_3d/diagnose_calibration_polarization.py [table npy, default localization_3d/nec_cab8_2g4_H4.npy]
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALPHA, PAD = 0.67, 10.0 ** (-6.0 / 20.0)
KEY = "d120_16xrk2j_H4"
POSES = {0: KEY, 40: KEY + "_t+40", -40: KEY + "_t-40"}
POLS = {"V": [(1.0, 0.0)], "H": [(0.0, 1.0)], "+45": [(2 ** -0.5, 2 ** -0.5)], "-45": [(2 ** -0.5, -(2 ** -0.5))],
        "any": [(np.cos(p), np.sin(p)) for p in np.radians(np.arange(0, 180, 15))]}   # any: a camera of unknown tilt
J90 = 18                                   # theta 90 deg on the 5 deg grid


def unit_vectors(th, ph):
    t_hat = np.stack([np.cos(th) * np.cos(ph), np.cos(th) * np.sin(ph), -np.sin(th) * np.ones_like(ph)], axis=-1)
    p_hat = np.stack([-np.sin(ph), np.cos(ph), np.zeros_like(ph)], axis=-1)
    return t_hat, p_hat


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "nec_cab8_2g4_H4.npy")
    db = np.load(path, allow_pickle=True).item()
    ph = np.radians(np.arange(0, 360, 5))
    t_hat, p_hat = unit_vectors(np.full_like(ph, np.pi / 2), ph)
    scale = float(np.mean(np.abs(db[(KEY, "2g4")]["ref_eth"][:, J90])))
    print(f"# table {os.path.basename(path)}; one plane wave at the ring-centre height, 72 azimuths x 3 poses x 16 ports")
    print("# ref      pol  | ref level median / 10% (dB) | anchor margin <0 dB  <3 dB  median | chain margin <1 dB  median")
    for ref in ("vertical", "ideal0", "tilt45"):
        for pn, pols in POLS.items():
            lvl, am, cm = [], [], []
            for (aV, aH), (t, key) in [(q, pk) for q in pols for pk in POSES.items()]:
                d = db[(key, "2g4")]
                hm = np.abs(d["eth"][:, :, J90] * aV + d["eph"][:, :, J90] * aH)          # (16, 72), includes g
                if ref == "vertical":
                    hr = np.abs(d["ref_eth"][:, J90] * aV + d["ref_eph"][:, J90] * aH)
                    hr_v = np.abs(d["ref_eth"][:, J90])
                else:
                    a = np.radians(t)
                    u0 = np.array([0.0, 0.0, 1.0]) if ref == "ideal0" else np.array([0.0, np.sin(np.pi / 4), np.cos(np.pi / 4)])
                    ry = np.array([[np.cos(a), 0.0, np.sin(a)], [0.0, 1.0, 0.0], [-np.sin(a), 0.0, np.cos(a)]])
                    u = ry @ u0
                    e = aV * t_hat + aH * p_hat
                    hr = scale * np.abs(e @ u)
                    hr_v = scale * np.abs(t_hat @ u)
                lvl.append(20 * np.log10(hr / hr_v.max() + 1e-12))
                am.append(20 * np.log10(ALPHA * hr[None, :] / (hm + 1e-12) + 1e-12))
                cm.append(20 * np.log10(hr[None, :] / (PAD * (hm + ALPHA * hr[None, :])) + 1e-12))
            lvl, am, cm = np.concatenate(lvl), np.concatenate([x.ravel() for x in am]), np.concatenate([x.ravel() for x in cm])
            print(f"{ref:9s} {pn:4s} | {np.median(lvl):6.1f} / {np.percentile(lvl, 10):6.1f}"
                  f"               | {100 * np.mean(am < 0):5.1f} % {100 * np.mean(am < 3):6.1f} % {np.median(am):6.1f}"
                  f" | {100 * np.mean(cm < 1):5.1f} %  {np.median(cm):6.1f}")


if __name__ == "__main__":
    if "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
