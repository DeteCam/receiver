"""Configurations of the 2026-12-01 3-D study (plan sim/plan_20261201_3d_best.md); imported by exp3d.py.
Name = <head><looks>[_p1|_p2][_Lk]
  head : F0 flat D120 ring | Z40 / Z60 zig-zag | H3 three heights | XT40 / XT40S30 tangential slant | XR40 / XR0
         radial slant | VH40R vertical + horizontal | ...rs = slanted reference
  looks: (none) one look | N nod 0 / +20 / -20 | N40 nod 0 / +-20 / +-40 (five looks) | W40 nod 0 / +-40
  _p1 / _p2: polarimetric steering model (direct path only / every image path)
  _L1.._L3: ladder steps of the strengthened conditions (see the plan); no suffix = all of them on
Aliases: P0 = F0N (current design), Z40N, N0 = F0."""
import exp3d as X

HEADS = {"F0": "d120_16", "Z40": "d120_16zz40", "Z60": "d120_16zz60", "H3": "d120_16h3", "XT40": "d120_16xt40",
         "XT40S30": "d120_16xt40s30", "XR40": "d120_16xr40", "XR0": "d120_16xr0", "VH40R": "d120_16vh40r",
         "Z40rs": "d120_16zz40_rs", "XT40rs": "d120_16xt40_rs", "XR40rs": "d120_16xr40_rs",
         "Z40rc": "d120_16zz40_rc", "XT40rc": "d120_16xt40_rc"}
LADDER = {"_L1": dict(cal_share=False, use_disp=False, sig_tilt=0.0, sig_nod=0.0),     # per-spot pose streams only
          "_L2": dict(use_disp=False, sig_tilt=0.0, sig_nod=0.0),                      # + shared calibration residual
          "_L3": dict(sig_tilt=0.0, sig_nod=0.0)}                                      # + ring-centre displacement

for code, key in HEADS.items():
    base = key + "_H4"
    for ncode, looks in (("", [(base, 0.0, None)]), ("N", X.nod(base)), ("N40", X.nod(base, (20, 40))),
                         ("W40", X.nod(base, (40,)))):
        for pcode, est in (("", {}), ("_p1", dict(pol=1)), ("_p2", dict(pol=2)), ("_sr", dict(selfref=True)),
                           ("_p2sr", dict(pol=2, selfref=True))):
            X.register(code + ncode + pcode, looks=looks, est=dict(est))
            for lcode, cond in LADDER.items():
                X.register(code + ncode + pcode + lcode, looks=looks, est=dict(est), cond=dict(cond))
for _k in [k for k in X.CFG if k.startswith("F0N") and not k.startswith("F0N40")]:
    X.CFG["P0" + _k[3:]] = X.CFG[_k]            # P0 = current design (flat ring + nod)
X.CFG["N0"] = X.CFG["F0"]

# diagnosis (oracle conditions no receiver has; they only show where the error comes from)
NOERR = dict(sig_xy=0.0, sig_z=0.0, sig_head=0.0, sig_tilt=0.0, sig_nod=0.0, sig_dims=(0.0, 0.0, 0.0), cal_phase_deg=0.0,
             cal_amp_db=0.0)
for _k in ("P0", "Z40N", "XT40N_p2"):
    X.register(_k + "_dLOS", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"]), cond=dict(los_only=True))
    X.register(_k + "_dNE", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"]), cond=dict(NOERR))
    X.register(_k + "_dLOSNE", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"]), cond=dict(NOERR, los_only=True))

# estimator settings tried on the development rooms only (plan, section "추가 1"): spot weight n_eff, share of
# the "direct path visible" hypothesis w_vis, regularisation lam, assumed wall reflection refl_wall
KNOBS = {"_ne5": dict(n_eff=5.0), "_ne20": dict(n_eff=20.0), "_ne40": dict(n_eff=40.0), "_wv50": dict(w_vis=0.5),
         "_wv90": dict(w_vis=0.9), "_lam03": dict(lam=0.03), "_lam20": dict(lam=0.2), "_rw30": dict(refl_wall=0.3),
         "_rw70": dict(refl_wall=0.7)}
for _k in ("P0", "Z40N", "XT40N_p2", "Z40rcN", "XT40rcN_p2"):
    for _s, _e in KNOBS.items():
        X.register(_k + _s, looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"], **_e))
    X.register(_k + "_dHS", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"]), cond=dict(snr_boost_db=20.0))

# spherical wave fronts (plan "추가 8"): _ns = spherical signal + plane-wave estimator, _nn = both spherical
for _k in ("P0", "Z40N", "XT40W40_p2"):
    X.register(_k + "_ns", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"]), cond=dict(near=True))
    X.register(_k + "_nn", looks=X.CFG[_k]["looks"], est=dict(X.CFG[_k]["est"], near=True), cond=dict(near=True))

# antenna tables with the herringbone cables and the real-size box (plan "추가 8"): P0c, Z40Nc
for _code, _base in (("P0c", "d120_16bk2i_H4"), ("Z40Nc", "d120_16zbk2i_H4")):
    X.register(_code, looks=X.nod(_base), est={})
    X.register(_code + "_nn", looks=X.nod(_base), est=dict(near=True), cond=dict(near=True))

# plan "추가 10": decomposition of the cable + box loss on the flat ring (box only / cables + small box / box lowered to 105 mm)
for _code, _base in (("P0b", "d120_16b0_H4"), ("P0k", "d120_16k2i_H4"), ("P0cw", "d120_16bk2iw_H4")):
    X.register(_code, looks=X.nod(_base), est={})

# plan "추가 10" (split electronics): K2i cables + small box under the ring + big metal block 200 / 300 mm below
for _code, _base in (("P0s20", "d120_16sk2i20_H4"), ("P0s30", "d120_16sk2i30_H4")):
    X.register(_code, looks=X.nod(_base), est={})

# plan "추가 9" / "고침 16:05": XT40W40 with cables.  j = box raised so that 300 mm cables reach (buildable), k = box 60 mm
# under the lowest element (needs cables up to 338 mm)
for _code, _base in (("XT40W40j_p2", "d120_16xk2j_H4"), ("XT40W40k_p2", "d120_16xk2i_H4")):
    X.register(_code, looks=X.nod(_base, (40,)), est=dict(pol=2))

# plan "고침 16:05" / "추가 11": zig-zag with cables and the small box.  j = box raised (300 mm cables reach), k = box 60 mm
# under the lowest element (cables up to 338 mm)
for _code, _base in (("Z40Nj", "d120_16zk2j_H4"), ("Z40Nk", "d120_16zk2i_H4")):
    X.register(_code, looks=X.nod(_base), est={})

# plan "추가 13": flat ring with cables and only the metal of the parts (two boards + motor) inside a plastic box
X.register("P0r", looks=X.nod("d120_16rk2i_H4"), est={})
# plan "추가 13": zig-zag buildable with the 300 mm cables, plastic box (only the parts' metal)
X.register("Z40Nr", looks=X.nod("d120_16zrk2j_H4"), est={})
# plan "추가 14": XT40W40 buildable with the 300 mm cables, plastic box (only the parts' metal)
X.register("XT40W40r_p2", looks=X.nod("d120_16xrk2j_H4", (40,)), est=dict(pol=2))
