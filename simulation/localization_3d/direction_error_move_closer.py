"""Direction errors (azimuth, elevation, 3-D angle) of the fused position estimate, seen from the spot measured last.
[simulation]  For 'move closer' runs (localization_3d/run_move_closer.py): pair+K is seen from the K-th close spot, four from the fourth
hand-placed spot.  Usage: python3 localization_3d/direction_error_move_closer.py [--band 2g4] [--scenes a,b] [--ref 1] <tag>/<cfg> [...]"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402


def ang(v):
    return np.degrees(np.arctan2(v[:, 1], v[:, 0])), np.degrees(np.arctan2(v[:, 2], np.linalg.norm(v[:, :2], axis=1)))


def errs(est, cam, spot):
    a, b = est - spot, cam - spot
    az1, el1 = ang(a)
    az0, el0 = ang(b)
    daz = np.abs((az1 - az0 + 180.0) % 360.0 - 180.0)
    c = np.sum(a * b, axis=1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-9)
    return daz, np.abs(el1 - el0), np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def main():
    args = sys.argv[1:]
    band, scenes, use_ref = "2g4", None, False
    while args and args[0].startswith("--"):
        k, v = args[0], args[1]
        args = args[2:]
        if k == "--band":
            band = v
        elif k == "--scenes":
            scenes = v.split(",")
        elif k == "--ref":
            use_ref = v == "1"
    root = os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d")
    st = lambda x: f"{np.mean(x):6.2f} {np.median(x):6.2f} {np.percentile(x, 90):6.2f} {np.percentile(x, 95):6.2f}"  # noqa: E731
    for lab in args:
        d = os.path.join(root, lab)
        acc = {}
        for f in sorted(os.listdir(d)):
            if f"_{band}_s" not in f or not f.endswith(".npz"):
                continue
            sc = f.split(f"_{band}_s")[0]
            if scenes and sc not in scenes:
                continue
            z = np.load(os.path.join(d, f), allow_pickle=True)
            cams = z["cams"].astype(np.float64)
            four = list(R.COMBO[sc]["four"])
            rows = [("four", "est_four", z["nodes"][four[-1]][None, :].repeat(len(cams), 0))]
            for k in (2, 3, 4):
                if f"spot_pair_{k}" in z.files:
                    rows.append((f"pair+{k}", f"est_pair_{k}", z["dense_nodes"][z[f"spot_pair_{k}"]]))
            for name, key, spot in rows:
                key = key.replace("est_", "ref_") if use_ref and key.replace("est_", "ref_") in z.files else key
                acc.setdefault(name, []).append(np.stack(errs(z[key].astype(np.float64), cams, spot.astype(np.float64)), axis=1))
        print(f"### {lab}  {band}  direction error of the fused estimate seen from the last spot (deg): mean / median / "
              f"90 % / 95 %   [simulation]")
        for name, v in acc.items():
            e = np.concatenate(v)
            print(f"  {name:7s} n={len(e):4d} | azimuth {st(e[:, 0])} | elevation {st(e[:, 1])} | 3-D angle {st(e[:, 2])}")


if __name__ == "__main__":
    main()
