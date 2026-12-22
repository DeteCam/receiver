"""Step 0b of the simulation: turns the raw NEC2 tables of head_antenna_nec2.py into the tables run_room_localization.py and
run_move_closer.py read (NEC_FILES).  [simulation]
The switched ring elements reach the radio through the SP16T and the parts behind its common port (front end "H4":
two Wilkinson dividers and a 6 dB attenuator); the reference chain does not.  The gain of the ring path relative to the
reference chain (amplitude: 0.35 at 2.4 GHz, 0.285 at 5 GHz) is applied to the element patterns here, and the keys get
the names head_config.py uses:  <key> -> <key>_H4,  <key>_ty+40 -> <key>_H4_t+40.
Usage: python3 localization_3d/add_front_end_gain.py <out npy> <raw npy> [<raw npy> ...]
Example (the head XT40W40r, 2.4 GHz):
  PYTHONHASHSEED=0 python3 localization_3d/head_antenna_nec2.py localization_3d/nec_cab8_2g4.npy d120_16xrk2j,d120_16xrk2j_ty+40,d120_16xrk2j_ty-40 2g4
  python3 localization_3d/add_front_end_gain.py localization_3d/nec_cab8_2g4_H4.npy localization_3d/nec_cab8_2g4.npy"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from signal_model import ANCHOR_H4  # noqa: E402

G_H4 = {band: v[1] for band, v in ANCHOR_H4.items()}       # ring path amplitude gain g of front end H4


def main():
    out_p = sys.argv[1]
    out = {}
    for raw_p in sys.argv[2:]:
        for (key, band), d in np.load(raw_p, allow_pickle=True).item().items():
            if "_H4" in key:
                raise SystemExit(f"{raw_p}: {key} already has the gain of the front end")
            g = G_H4[band]
            d2 = dict(d)
            d2["eth"] = (d["eth"] * g).astype(np.complex64)
            d2["eph"] = (d["eph"] * g).astype(np.complex64)
            if "_ty" in key:                # nodded copies: <base>_H4_t+40
                base, t = key.split("_ty")
                out[(f"{base}_H4_t{t}", band)] = d2
            else:
                out[(f"{key}_H4", band)] = d2
    tmp = out_p + ".tmp.npy"
    np.save(tmp, out, allow_pickle=True)
    os.replace(tmp, out_p)
    print(sorted(out))


if __name__ == "__main__":
    if len(sys.argv) < 3 or "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
