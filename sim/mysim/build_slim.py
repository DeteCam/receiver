"""Slim pattern table for exp_real runs (NEC_FILE): copy a base slim file and add H4-scaled entries of raw NEC files
(ring path gain g of exp_final.ANCHOR['H4'] applied to the switched elements, as exp_real.build_nec_real does).
Usage: python3 mysim/build_slim.py <out npy> <base slim npy> <raw npy> [<raw npy> ...]"""
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exp_final as F  # noqa: E402


def main():
    out_p, base_p = sys.argv[1], sys.argv[2]
    out = dict(np.load(base_p, allow_pickle=True).item())
    for raw_p in sys.argv[3:]:
        for (key, band), d in np.load(raw_p, allow_pickle=True).item().items():
            g = F.ANCHOR["H4"][band][1]
            d2 = dict(d)
            d2["eth"] = (d["eth"] * g).astype(np.complex64)
            d2["eph"] = (d["eph"] * g).astype(np.complex64)
            if "_ty" in key:          # nodded copies follow exp_real's naming: <base>_H4_t+20
                base, t = key.split("_ty")
                out[(f"{base}_H4_t{t}", band)] = d2
            else:
                out[(f"{key}_H4", band)] = d2
    tmp = out_p + ".tmp.npy"
    np.save(tmp, out, allow_pickle=True)
    os.replace(tmp, out_p)
    print(sorted(out))


if __name__ == "__main__":
    main()
