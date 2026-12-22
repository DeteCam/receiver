"""Configurations of the heads for run_room_localization.py and run_move_closer.py (registered into CFG on import).  Not a
program; this is the place that explains the head names used in commands, file names and results.

  XT40W40r_p2   the head in use.  XT40 = zig-zag ring in two tiers, elements alternately 40 mm above and below the centre
                plane; W40 = read at the nod angles 0 / +40 / -40 deg; r = cables and metal parts are in the antenna
                model; _p2 = estimator with both polarisations of every image path (pol=2, grid_estimator.Est).
                Antenna table d120_16xrk2j_H4: 16 elements on a 120 mm circle, "xrk2j" = the name of this layout in
                head_antenna_nec2.py, H4 = with the gain of the front end (two Wilkinson dividers and a 6 dB attenuator,
                add_front_end_gain.py)
  P0r           comparison only: the flat ring with spine cables, plastic box and parts, nod 0 / +-20 deg,
                one-polarisation estimator (pol=0).  Its table d120_16rk2i_H4 is made by the code of commit f446f4a
                (simulation/README.md)
Signal and estimator variants of both heads:
  <head>_near        spherical-wave signals, the estimator as it is (plane waves, every look at the spot position)
  <head>_near_disp   the same signals, every look at the ring centre of that look (look_disp, grid_estimator.est_options)
  <head>_near_full   the same with spherical steering (near)
Chain-B noise sensitivity of the head in use (synthesize_csi.py sets the noise from the reference chain; the condition
"design" leaves out the 6 dB attenuator in front of chain B, "real2" (the harder condition, signal_model.py) has it):
  XT40W40r_p2_base     nothing changed
  XT40W40r_p2_pad6     the attenuator counted in the noise
  XT40W40r_p2_pad6_m10, _pad6_p10   the same with the antenna-output SNR 10 dB lower / higher
The heads that lost the comparison were removed; commit f446f4a has them.
"""
import run_room_localization as X

HEADS = {"XT40W40r_p2": (X.nod("d120_16xrk2j_H4", (40,)), dict(pol=2)),
         "P0r": (X.nod("d120_16rk2i_H4"), {})}
CHAIN_B_NOISE = {"base": {},
                 "pad6": dict(synth_kw=dict(sw_pad_db=6.0)),
                 "pad6_m10": dict(synth_kw=dict(sw_pad_db=6.0), snr_boost_db=-10.0),
                 "pad6_p10": dict(synth_kw=dict(sw_pad_db=6.0), snr_boost_db=10.0)}

for name, (looks, est) in HEADS.items():
    X.register(name, looks=looks, est=dict(est))
    X.register(name + "_near", looks=looks, est=dict(est), cond=dict(near=True))
    X.register(name + "_near_disp", looks=looks, est=dict(est, look_disp=True), cond=dict(near=True))
    X.register(name + "_near_full", looks=looks, est=dict(est, look_disp=True, near=True), cond=dict(near=True))
for variant, cond in CHAIN_B_NOISE.items():
    X.register(f"XT40W40r_p2_{variant}", looks=HEADS["XT40W40r_p2"][0], est=dict(HEADS["XT40W40r_p2"][1]), cond=cond)
