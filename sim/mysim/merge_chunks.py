"""Merge height-chunk runs of one estimator into one map per look (plan sim/plan_20261130_3d.md, 1B).  [simulation]
Each chunk run stores ll_all = ll - max(ll) (float16) and ll_max per (camera, look) on its part of the grid.  The
observations and the estimator are the same in every chunk, so ll_all + ll_max are the absolute values; they are
concatenated and normalised again.
Usage: python3 mysim/merge_chunks.py <out pkl> <cfg prefix, e.g. P0F_z16> <merged cfg name> <in pkl> [<in pkl> ...]"""
import os
import re
import sys
import pickle
import numpy as np

ROOT = "/opt/detecam/sim"


def main():
    out_p, prefix, merged = sys.argv[1], sys.argv[2], sys.argv[3]
    pat = re.compile(re.escape(prefix) + r"k(\d+)c(\d+)$")
    res_out, n_ok, n_skip = {}, 0, []
    for ip in sys.argv[4:]:
        ip = ip if os.path.isabs(ip) else os.path.join(ROOT, "results", ip)
        with open(ip, "rb") as f:
            res = pickle.load(f)
        for key, (meta, outs) in res.items():
            chunks = {}
            for c, o in outs.items():
                m = pat.match(c)
                if m:
                    chunks.setdefault(int(m.group(1)), {})[int(m.group(2))] = o
            for n, parts in chunks.items():
                if sorted(parts) != list(range(n)):
                    n_skip.append((key, n, sorted(parts)))
                    continue
                o0 = parts[0]
                for i in range(1, n):
                    assert np.allclose(parts[i]["node_pos_est"], o0["node_pos_est"]), ("receiver pose differs", key, i)
                grid = np.vstack([parts[i]["grid"] for i in range(n)])
                ab = np.concatenate([parts[i]["ll_all"].astype(np.float32) + parts[i]["ll_max"].astype(np.float32)[:, :, None]
                                     for i in range(n)], axis=2)
                mx = ab.max(axis=2)
                o = dict(grid=grid.astype(np.float32), ll_all=(ab - mx[:, :, None]).astype(np.float32), ll_max=mx,
                         node_pos_est=o0["node_pos_est"], chunks=n)
                if key in res_out:
                    res_out[key][1][merged] = o
                else:
                    res_out[key] = (meta, {merged: o})
                n_ok += 1
    tmp = out_p + ".tmp"
    with open(tmp, "wb") as f:
        pickle.dump(res_out, f)
    os.replace(tmp, out_p)
    print(f"merged {n_ok} (scene, band, seed) entries into {out_p}; incomplete chunk sets: {n_skip}")


if __name__ == "__main__":
    main()
