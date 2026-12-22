"""Object boxes of the realistic rooms (no ray tracing), for the "stand where the estimated point can be seen" rule of
localization_3d/run_move_closer.py.  Output: data_real/boxes_<variant>.npy = {(scene, seed): (lo (n, 3), hi (n, 3))}; room shell and
people are left out.  Run: python3 localization_3d/make_object_boxes.py [nop] [nocam]
  nocam (2026-12-22): the case / glass a camera is hidden in (tags camcase, camglass) is left out as well -- it is not
  furniture a person sees and it sits at the camera; output boxes_<variant>_nocam.npy (HOME_BOXES of run_move_closer.py).
  The output folder is DATA_ROOT (default simulation/data_real)."""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import realistic_rooms as R  # noqa: E402
import room_metadata as M  # noqa: E402

SHELL = ("floor", "ceil", "wx0", "wxl", "wy0", "wyw")
HIDING = ("camcase", "camglass")
var = sys.argv[1] if len(sys.argv) > 1 else "nop"
nocam = len(sys.argv) > 2 and sys.argv[2] == "nocam"
out = {}
for sc in R.SET_A + R.SET_B + R.SET_C + R.SET_D:
    if sc in R.EXAM:
        continue
    for s in (0, 1, 2):
        m = M.meta_for(sc, s, var)
        bx = [(lo, hi) for lo, hi, mat, tag in m["boxes"]
              if tag not in SHELL and mat != "body" and not (nocam and tag in HIDING)]
        out[(sc, s)] = (np.array([b[0] for b in bx], dtype=np.float64), np.array([b[1] for b in bx], dtype=np.float64))
    print(sc, len(bx), flush=True)
root = os.environ.get("DATA_ROOT") or os.path.join(os.path.dirname(HERE), "data_real")
os.makedirs(root, exist_ok=True)
np.save(os.path.join(root, f"boxes_{var}{'_nocam' if nocam else ''}.npy"), out, allow_pickle=True)
