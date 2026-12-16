"""How much the seated examinees weaken the direct path in the exam rooms: compares the ray tracing with people (variant base)
and without (variant nop) link by link (plan simulation/계획_2026-12-16_시험실_책상_채점.md).   [simulation]

Usage: python3 localization_3d/count_blocked_direct_paths.py
  Reads DATA_ROOT/base and DATA_ROOT/nop (exam_s, lecture_c, seminar_g, 2g4, seeds 0-2), made by
  raytrace_rooms.py --variants base,nop --scenes exam_s,lecture_c,seminar_g --bands 2g4 --seeds 0,1,2.
  A path is the direct path when its delay equals the straight camera-spot distance (within 0.08 ns).  Links are the
  camera x spot pairs: spots 0 and 1 on the front wall, 2 and 3 on the back wall, and the furniture tops in the front half
  of the room (the front_furniture group of score_exam_room_desks.py, added after the first results).
Environment: DATA_ROOT (default simulation/data_real)
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import room_metadata as M  # noqa: E402
import realistic_rooms as R  # noqa: E402

DATA_ROOT = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
C0 = 299792458.0
SCENES = ("exam_s", "lecture_c", "seminar_g")
TYPES = ("chest", "glasses", "pencil_case", "desk")


def direct_and_total_power(D, dist):
    a, tau = D["paths"]["a"], D["paths"]["tau"]
    pw = (np.abs(a) ** 2).sum(axis=2)                       # (camera, spot, path)
    direct = np.abs(tau - dist[:, :, None] / C0) < 0.08e-9
    return (pw * direct).sum(-1), pw.sum(-1)


def front_furniture(sc):
    """Furniture tops (T, F) in the front half of the room; the front axis is the one along which spots 0 and 1 agree."""
    sp = R.SPOTS[sc]
    a, b = np.array(sp[0][1:3]), np.array(sp[1][1:3])
    axis = int(np.argmin(np.abs(a - b)))
    half = 0.5 * R.DIMS[sc][axis]
    return [i for i, s in enumerate(sp) if s[5] in ("T", "F") and s[1 + axis] < half]


def main():
    loss, share_with, share_without, front, kind = [], [], [], [], []
    f_loss, f_share_with, f_share_without, f_kind = [], [], [], []
    for sc in SCENES:
        for s in (0, 1, 2):
            B = np.load(os.path.join(DATA_ROOT, "base", f"{sc}_2g4_s{s}.npy"), allow_pickle=True).item()
            N = np.load(os.path.join(DATA_ROOT, "nop", f"{sc}_2g4_s{s}.npy"), allow_pickle=True).item()
            assert np.allclose(B["cams"], N["cams"]) and np.allclose(B["nodes"], N["nodes"])
            types = M.meta_for(sc, s, "base")["cam_types"]
            dist = np.linalg.norm(B["cams"][:, None, :] - B["nodes"][None, :, :], axis=2)
            db, tb = direct_and_total_power(B, dist)
            dn, tn = direct_and_total_power(N, dist)
            ff = front_furniture(sc)
            for k in range(len(B["cams"])):
                for j in range(min(4, len(B["nodes"]))):
                    loss.append(10 * np.log10(dn[k, j] + 1e-30) - 10 * np.log10(db[k, j] + 1e-30))
                    share_with.append(db[k, j] / (tb[k, j] + 1e-30))
                    share_without.append(dn[k, j] / (tn[k, j] + 1e-30))
                    front.append(j in (0, 1))
                    kind.append(types[k])
                for j in ff:
                    f_loss.append(10 * np.log10(dn[k, j] + 1e-30) - 10 * np.log10(db[k, j] + 1e-30))
                    f_share_with.append(db[k, j] / (tb[k, j] + 1e-30))
                    f_share_without.append(dn[k, j] / (tn[k, j] + 1e-30))
                    f_kind.append(types[k])
    loss, sw, sn = np.array(loss), np.array(share_with), np.array(share_without)
    front, kind = np.array(front), np.array(kind)
    print(f"links (camera x corner spot): {len(loss)}")
    for name, m in (("front wall (spots 0, 1)", front), ("back wall (spots 2, 3)", ~front)):
        print(f"{name}: direct path weakened by people > 3 dB {100 * np.mean(loss[m] > 3):.0f}%, > 10 dB {100 * np.mean(loss[m] > 10):.0f}% | "
              f"direct-path power share median {np.median(sw[m]):.2f} with people, {np.median(sn[m]):.2f} without | "
              f"share < 0.1: {100 * np.mean(sw[m] < 0.1):.0f}% with, {100 * np.mean(sn[m] < 0.1):.0f}% without")
    fl, fw, fn, fk = np.array(f_loss), np.array(f_share_with), np.array(f_share_without), np.array(f_kind)
    print(f"front furniture ({len(fl)} links): direct path weakened by people > 3 dB {100 * np.mean(fl > 3):.0f}%, > 10 dB {100 * np.mean(fl > 10):.0f}% | "
          f"direct-path power share median {np.median(fw):.2f} with people, {np.median(fn):.2f} without | "
          f"share < 0.1: {100 * np.mean(fw < 0.1):.0f}% with, {100 * np.mean(fn < 0.1):.0f}% without")
    for t in TYPES:
        mt = kind == t
        print(f"  {t:12s} direct path weakened > 10 dB: front {100 * np.mean(loss[mt & front] > 10):.0f}%  back {100 * np.mean(loss[mt & ~front] > 10):.0f}%"
              f"  front furniture {100 * np.mean(fl[fk == t] > 10):.0f}%")


if __name__ == "__main__":
    main()
