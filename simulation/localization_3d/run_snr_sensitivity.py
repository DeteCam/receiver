"""Sensitivity of the four-spot (walls, furniture tops) 3-D localisation to the chain-B signal-to-noise ratio
(plan simulation/계획_2026-12-16_체인_B_잡음_민감도.md).   [simulation]
synthesize_csi.py sets the noise from the reference chain: chain-A SNR = antenna-output SNR 20 dB minus the
Wilkinson 1 split (16.5 dB at 2.4 GHz, estimator_engine.ANCHOR_H4); the ring path is 9.1 dB weaker than the reference
chain (g of add_front_end_gain.py).  The condition "design" leaves out the 6 dB attenuator on the Wilkinson 2 combined
port (sw_pad_db 0; "real2" has it).  The variants add it and move the antenna-output SNR; everything else is
run_room_localization.py with the built head XT40W40r_p2.
Usage: python3 localization_3d/run_snr_sensitivity.py <scenes> <band> <seeds> <variant,variant> <tag>
  variants: base, pad6, pad6_m10, pad6_p10   (results: <OUT_ROOT>/<tag>/XT40W40r_p2_<variant>/<scene>_<band>_s<seed>.npz)
Environment: as run_room_localization.py (NEC_FILES, DATA_ROOT, OUT_ROOT, ENG_RNG)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers XT40W40r_p2 into X.CFG)

VARIANTS = {"base": {},
            "pad6": dict(synth_kw=dict(sw_pad_db=6.0)),
            "pad6_m10": dict(synth_kw=dict(sw_pad_db=6.0), snr_boost_db=-10.0),
            "pad6_p10": dict(synth_kw=dict(sw_pad_db=6.0), snr_boost_db=10.0)}


def main():
    scenes, band, seeds, variants, tag = sys.argv[1:6]
    base = X.CFG["XT40W40r_p2"]
    names = []
    for v in variants.split(","):
        X.register(f"XT40W40r_p2_{v}", **dict(base, cond=dict(VARIANTS[v])))
        names.append(f"XT40W40r_p2_{v}")
    sys.argv = [sys.argv[0], scenes, "design", band, seeds, ",".join(names), tag]
    X.main()


if __name__ == "__main__":
    main()
