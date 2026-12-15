"""Configuration of the built head for run_room_localization.py / run_move_closer.py (plan simulation/계획_2026-12-01_3차원_최선_구조.md, "추가 14").
  XT40W40r_p2 = antenna table d120_16xrk2j_H4 (localization_3d/head_antenna_nec2.py layout "xrk2j": tilted zig-zag in two tiers, cables,
                metal of the parts), looks nod 0 / +40 / -40 deg, estimator with the two-polarisation steering model
                (pol=2: every image path)
The configurations of the heads this one was compared with (flat ring P0, zig-zag Z40N, ...) were removed on
2026-12-13; commit f446f4a has them."""
import run_room_localization as X

X.register("XT40W40r_p2", looks=X.nod("d120_16xrk2j_H4", (40,)), est=dict(pol=2))
