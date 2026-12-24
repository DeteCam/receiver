"""Step 2d of the simulation: how often the receiver takes a wrong sign or a wrong row, and how many packets it cannot
use, with the AX210 as our recordings show it (measured_card.py; docs U8 and U13).   [simulation]
No position is estimated.  The spots and the directions are those that every camera was measured from in a run of
run_move_closer_real_spots.py, so each number belongs to the same measurements as its result.
What the cases are for and what came out: simulation/결과_부호와_단자_구분.md

Usage: python3 localization_3d/count_sign_errors.py <rooms> <design_card|real2_card> <seeds> <results> <tag>
       results: folder of a run of run_move_closer_real_spots.py, for example <OUT_ROOT>/<its tag>/<head>
       python3 localization_3d/count_sign_errors.py table <folder with .npz>       prints the shares of every case
Input: <DATA_ROOT>/real_nop/<room>_2g4_s<seed>.npy and the results of the same rooms and seeds
Output: <OUT_ROOT>/<tag>/<condition>/<room>_2g4_s<seed>.npz (a file that exists is kept and named on the screen)
Environment: NEC_FILES, DATA_ROOT, OUT_ROOT, ENG_CAL_PER_UNIT=1"""
import argparse
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import estimator_engine as E  # noqa: E402
import realistic_rooms as R  # noqa: E402
import run_room_localization as X  # noqa: E402
import head_config  # noqa: E402,F401  (registers the heads in X.CFG)
import real_spots as PS  # noqa: E402
from run_move_closer_real_spots import BAND, ID0, N_RNG, one_spot, quant45  # noqa: E402

FLIPS = (0.55, 2.0, np.inf)             # per second: seen at 2.4 GHz, seen at 5 GHz, a new sign for every packet
CASES = [dict(rule="old")] + [dict(rule="new", flips_per_s=f, off=o) for f in FLIPS for o in ("start", "ends", "three")]


def name_of(case):
    if case["rule"] == "old":
        return "old rule"
    often = "every packet" if np.isinf(case["flips_per_s"]) else f"{case['flips_per_s']:g} per s"
    return f"new rule, flips {often}, all off: {case['off']}"


def visits(z, yaw):
    """{(spot, 45-degree step or -1): cameras} of every measurement in the results file z."""
    groups = {}
    first = z["first"] if "first" in z.files else ((0, -1), (1, -1))        # older files: always the room's own pair
    for j, step in first:
        groups.setdefault((int(j), int(step)), []).extend(range(len(z["cams"])))
    for k in range(1, len(z["spot"])):
        for cam in np.flatnonzero((z["spot"][k] >= 0) & (k <= z["kst"])):
            j, to = int(z["spot"][k, cam]), z[f"est_pair_{k - 1}"][cam] - z["spots"][z["spot"][k, cam]]
            groups.setdefault((j, quant45(np.arctan2(to[1], to[0])) if np.isnan(yaw[j]) else -1), []).append(int(cam))
    return groups


def count(room, seed, cond_name, results, data, nec, out):
    t0 = time.time()
    z = np.load(os.path.join(results, os.path.basename(out)), allow_pickle=True)
    cfg, sc, yaw = X.CFG[str(z["cfg"])], E.Scene(data), PS.spots_for(room)["yaw"]
    assert np.allclose(z["cams"], sc.cams) and np.allclose(z["spots"], sc.nodes), f"{results}: another run of the rays"
    sc.spot_ids, sc.n_rng = ID0 + np.arange(sc.n_spot), N_RNG
    rows, patterns = [], {}
    for case in CASES:
        cond = E.cond_params(cond_name, BAND)
        cond.update(cfg.get("cond") or {})
        cond["card"] = {**cond["card"], **case}
        seen = []
        for (j, step), cams in sorted(visits(z, yaw).items()):
            cams = np.array(sorted(cams))
            turned = float(yaw[j]) if step < 0 else step * np.pi / 4
            _, stats, _ = E.synth_looks(one_spot(sc, j, turned, cams), nec, cfg["looks"], cond, "v2", patterns)
            seen.append(np.stack(stats, axis=1)[cams, :, 0])
        rows.append(np.concatenate(seen))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    np.savez(out + ".tmp.npz", stats=np.stack(rows), cases=[name_of(c) for c in CASES], columns=E.STATS)
    os.replace(out + ".tmp.npz", out)
    return f"[{time.time() - t0:6.1f}s] {cond_name} {room:12s} s{seed} | {len(rows[0])} measurements"


def print_table(folder):
    files = [np.load(os.path.join(folder, f)) for f in sorted(os.listdir(folder)) if f.endswith(".npz")]
    if not files:
        raise SystemExit(f"no .npz in {folder}")
    column = {c: i for i, c in enumerate(files[0]["columns"])}
    stats = np.concatenate([f["stats"] for f in files], axis=1)         # [case, measurement, pose, column]
    heard = stats[0, :, :, column["level"]] < 0         # 0: no path from the camera to this spot, so no packet to judge
    print(f"### {folder}: {len(files)} files, {stats.shape[1]} measurements of {stats.shape[2]} poses   [simulation]")
    print(f"  no signal at all in {np.sum(~heard)} of {heard.size} poses ({100 * np.mean(~heard):.2f} %): not counted")
    stats = stats[:, heard]                                             # [case, pose, column]
    level = stats[0, :, column["level"]]
    print("  reference antenna at the card (dBm), 5 / 25 / 50 / 75 / 95 % of the poses: "
          + " / ".join(f"{v:.0f}" for v in np.percentile(level, (5, 25, 50, 75, 95))))
    print(f"  {'in %':52s} | right sign: antennas  packets | wrong row  not used | antennas without a packet")
    for case, s in zip(files[0]["cases"], stats, strict=True):
        share = {c: 100 * np.mean(s[..., i]) for c, i in column.items()}
        print(f"  {case:52s} |               {share['group']:6.2f}   {share['sign']:6.2f} |"
              f"    {share['row_wrong']:6.2f}    {share['unknown']:6.2f} | {share['missing'] / 16:6.2f}")


def main():
    if sys.argv[1:2] == ["table"]:
        return print_table(sys.argv[2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("rooms", "cond", "seeds", "results", "tag"):
        ap.add_argument(name)
    a = ap.parse_args()
    R.known("condition with the measured card", a.cond, [c for c in E.CONDITIONS if c.endswith("_card")])
    data_root = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
    out_dir = os.path.join(os.environ.get("OUT_ROOT") or os.path.join(SIM, "results3d"), a.tag, a.cond)
    nec = X.load_nec()
    for room in R.known("room with real spots", R.scenes_of(a.rooms, exam=False),
                        [s for s in R.REAL_SCENES if s not in R.EXAM]):
        for seed in a.seeds.split(","):
            name = f"{room}_{BAND}_s{seed}.npz"
            out = os.path.join(out_dir, name)
            if os.path.exists(out):
                print("kept (exists)", out, flush=True)
                continue
            data = os.path.join(data_root, "real_nop", name[:-4] + ".npy")
            X.stop_if_missing([data, os.path.join(a.results, name)], "rays: raytrace_dense_spots.py --spots real")
            print(count(room, seed, a.cond, a.results, data, nec, out), flush=True)


if __name__ == "__main__":
    main()
