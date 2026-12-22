"""Object boxes of the 17 rooms without exam rooms (no ray tracing), for the "stand where the estimated point can be
seen" rule of run_move_closer.py (HOME_SEE=1).
Run:    python3 localization_3d/make_object_boxes.py [base|nop|op1] [nocam]        (default nop)
Output: <DATA_ROOT, default simulation/data_real>/boxes_<variant>.npy = {(scene, seed): (lo (n, 3), hi (n, 3))};
        the room shell and people are left out
  nocam: the case / glass a camera is hidden in (tags camcase, camglass) is left out as well -- it is not furniture a
  person sees and it sits at the camera.  Output boxes_<variant>_nocam.npy (HOME_BOXES of run_move_closer.py)."""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import room_metadata as M  # noqa: E402

HIDING = ("camcase", "camglass")


def main():
    var = sys.argv[1] if len(sys.argv) > 1 else "nop"
    R.known("room variant", var, R.VARIANTS)
    R.known("second argument", sys.argv[2:], ("nocam",))
    nocam = len(sys.argv) > 2
    out = {}
    for sc in R.REAL_SCENES:
        if sc in R.EXAM:
            continue
        for s in (0, 1, 2):
            m = M.meta_for(sc, s, var)
            bx = [(lo, hi) for lo, hi, mat, tag in m["boxes"]
                  if tag not in M.G.SHELL and mat != "body" and not (nocam and tag in HIDING)]
            out[(sc, s)] = (np.array([b[0] for b in bx], dtype=np.float64), np.array([b[1] for b in bx], dtype=np.float64))
        print(sc, len(bx), flush=True)
    root = os.environ.get("DATA_ROOT") or os.path.join(os.path.dirname(HERE), "data_real")
    os.makedirs(root, exist_ok=True)
    np.save(os.path.join(root, f"boxes_{var}{'_nocam' if nocam else ''}.npy"), out, allow_pickle=True)


if __name__ == "__main__":
    if "--help" in sys.argv:
        raise SystemExit(__doc__)
    main()
