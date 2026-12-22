"""Configuration of the built head for run_room_localization.py / run_move_closer.py (plan simulation/계획_2026-12-01_3차원_최선_구조.md, "추가 14").
  XT40W40r_p2 = antenna table d120_16xrk2j_H4 (localization_3d/head_antenna_nec2.py layout "xrk2j": tilted zig-zag in two tiers, cables,
                metal of the parts), looks nod 0 / +40 / -40 deg, estimator with the two-polarisation steering model
                (pol=2: every image path)
The configurations of the heads this one was compared with (flat ring P0, zig-zag Z40N, ...) were removed on
2026-12-13; commit f446f4a has them.
  P0r         = comparison only (docs 현재_방향 U38): the flat ring with spine cables, plastic box and parts, nod 0 / +-20 deg,
                one-polarisation estimator; its table d120_16rk2i_H4 is made by the code of commit f446f4a
                (simulation/README.md 4.10)
Spherical-wave synthesis (cond near) for both heads, read by three estimators (plan
simulation/계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md):
  <head>_near       the estimator as it is (plane waves, every look at the spot position)
  <head>_near_disp  every look at the ring centre of that look (look_disp, estimator_engine.est_options)
  <head>_near_full  the same with spherical steering (near)"""
import run_room_localization as X

HEADS = {"XT40W40r_p2": (X.nod("d120_16xrk2j_H4", (40,)), dict(pol=2)),
         "P0r": (X.nod("d120_16rk2i_H4"), {})}
for name, (looks, est) in HEADS.items():
    X.register(name, looks=looks, est=dict(est))
    X.register(name + "_near", looks=looks, est=dict(est), cond=dict(near=True))
    X.register(name + "_near_disp", looks=looks, est=dict(est, look_disp=True), cond=dict(near=True))
    X.register(name + "_near_full", looks=looks, est=dict(est, look_disp=True, near=True), cond=dict(near=True))
