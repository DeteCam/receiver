"""Array backend of the estimator: CuPy on a GPU when there is one, NumPy otherwise (same numbers up to rounding).

ENG_GPU=0 forces NumPy; ENG_GPU=1 typed by the user says so on the screen when no GPU can be used.  ENG_GPU_MEM is
the number of bytes one batch of cameras may use for its temporaries.  Not a program.
"""
import os
import sys
import numpy as np

xp = np
GPU = False
if os.environ.get("ENG_GPU", "1") == "1":
    try:
        import cupy as _cp
        _cp.zeros(1)
        xp = _cp
        GPU = True
    except Exception as err:      # no CuPy / no device: NumPy path (same numbers up to rounding)
        xp = np
        if "ENG_GPU" in os.environ:
            print(f"warning: ENG_GPU=1 but no GPU can be used ({type(err).__name__}): running on NumPy", file=sys.stderr)
GPU_MEM = float(os.environ.get("ENG_GPU_MEM", "1.0e9"))


def to_np(a):
    return a.get() if GPU and hasattr(a, "get") else np.asarray(a)


def free_gpu():
    if GPU:
        xp.get_default_memory_pool().free_all_blocks()
