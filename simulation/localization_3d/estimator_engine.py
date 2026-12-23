"""One import for the 3-D localisation engine: `import estimator_engine as E`.  Not a program.   [simulation]

  array_backend.py    xp (CuPy on a GPU, NumPy otherwise), to_np, free_gpu, GPU_MEM
  signal_model.py     Scene, cond_params, antenna patterns and synth_looks: traced paths -> CSI with every error
  grid_estimator.py   Est, eval_maps, refine, refine_tot: CSI -> log-likelihood map -> position

The estimator half never reads the traced paths; it only sees the synthesised CSI, the room box, the receiver pose with
its errors and the antenna table (the rule on separating signal and estimator in AGENTS.md of this repository).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from antenna_pattern_3d import make_pattern  # noqa: E402,F401
from array_backend import GPU, GPU_MEM, free_gpu, to_np, xp  # noqa: E402,F401
from grid_estimator import (Est, PatX, est_options, eval_maps, grid_cart, look_centre, refine,  # noqa: E402,F401
                            refine_tot)
from signal_model import (ANCHOR_H4, C0, CONDITIONS, DEFAULT_COND, EXAM_CONDITIONS, REAL2_KW, RNG_MODES,  # noqa: E402,F401
                          STATS, NearPat, RotPat, Scene, YawPat,
                          cond_params, crc, look_parts, make_df, pair_scene, synth_looks)
