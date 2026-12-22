"""Plan view and oblique 3-D view of one simulated room (draw_room_figures.py).

`m` is the dictionary of room_metadata.meta_for() with the extra key "dense" (candidate spots of a close measurement).
"""
import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection

import room_tables as R
from room_figure_style import (CAMBOX, CAM_CMAP, CAM_NORM, CONCEAL, FLOOR, INK, MAT_COLOR,
                               OVERHEAD_Z, RX, SHELL, TAG_KO, THIN_TAG_KO, WALLS, WALL_TAG_KO,
                               shade)


def objects(m):
    """Every box that is furniture, a fixture, an inner wall or a person (not the shell, not a camera case)."""
    return [b for b in m["boxes"] if b[3] not in SHELL + WALLS + CAMBOX]


def y_floor(m):
    """Lowest y that is drawn: 0, or the corridor behind the glass wall of seminar_g."""
    return min([0.0] + [float(lo[1]) for lo, hi, mat, tag in m["boxes"] if tag == "corr_wall"])


def clear_point(cands, avoid, want=0.3):
    """First candidate at least `want` from every marker, else the candidate farthest from the markers."""
    gap = [float(np.min(np.hypot(avoid[:, 0] - c[0], avoid[:, 1] - c[1]))) if len(avoid) else 9.0 for c in cands]
    for c, g in zip(cands, gap):
        if g >= want:
            return c
    return cands[int(np.argmax(gap))]


def draw_plan(ax, m, sc, ox=0.0, oy=0.0, detail=True):
    L, W, H = m["dims"]
    ax.add_patch(Rectangle((ox, oy), L, W, fc=FLOOR, ec="none", zorder=0))
    for lo, hi, mat, tag in m["boxes"]:
        if tag == "corr_floor":
            ax.add_patch(Rectangle((ox, oy + lo[1] + 0.15), L, -0.15 - (lo[1] + 0.15), fc="#f1efe8", ec="none", zorder=0))
            if detail:
                ax.text(ox + L / 2, oy - 1.05, "복도(유리벽 뒤)", ha="center", va="center", fontsize=7.5, color="#555")
        elif tag in WALLS:
            ax.add_patch(Rectangle((ox + lo[0], oy + lo[1]), hi[0] - lo[0], hi[1] - lo[1], fc=MAT_COLOR[mat],
                                   ec=INK, lw=0.5, zorder=1))
    if len(m["dense"]) and detail:
        xy = np.unique(np.round(m["dense"][:, :2], 4), axis=0)
        ax.scatter(ox + xy[:, 0], oy + xy[:, 1], marker="+", s=16, c="#8d8d8d", linewidths=0.6, zorder=2)

    placed, per_tag = [], {}
    four = list(R.COMBO[sc]["four"])
    rx_text = {i: (q[1] + 0.56 * np.cos(np.radians(q[4])), q[2] + 0.36 * np.sin(np.radians(q[4])))
               for i, q in enumerate(m["spots"]) if i in four}          # height labels: a step into the room
    avoid = np.vstack([np.array([q[1:3] for q in m["spots"]], dtype=float), m["cams"][:, :2]]
                      + [np.array([(x + e, y) for e in (-0.2, 0.0, 0.2)]) for x, y in rx_text.values()])
    along = (0.5, 0.3, 0.7, 0.18, 0.82)
    for lo, hi, mat, tag in sorted(objects(m), key=lambda b: (b[1][2], b[0][2])):
        w, d = hi[0] - lo[0], hi[1] - lo[1]
        col = MAT_COLOR[mat]
        if tag == "riser":                                   # nested steps: darker towards the back = higher
            ax.add_patch(Rectangle((ox + lo[0], oy + lo[1]), w, d, fc="#000000", alpha=0.045, ec="none", zorder=1.5))
            ax.plot([ox + lo[0]] * 2, [oy + lo[1], oy + hi[1]], color="#777", lw=0.5, zorder=1.6)
            continue
        if lo[2] >= OVERHEAD_Z:                              # lights, vents, air conditioners, lintels, roofs
            ax.add_patch(Rectangle((ox + lo[0], oy + lo[1]), w, d, fc=(*to_rgb(col), 0.10), ec=shade(col, 0.6),
                                   lw=0.6, ls=(0, (3, 2)), zorder=9))
            continue
        if min(w, d) < 0.07:                                 # thin sheets (partitions, mirrors, glass): a line
            if w < d:
                xs, ys = [ox + (lo[0] + hi[0]) / 2] * 2, [oy + lo[1], oy + hi[1]]
            else:
                xs, ys = [ox + lo[0], ox + hi[0]], [oy + (lo[1] + hi[1]) / 2] * 2
            ax.plot(xs, ys, color=shade(col, 0.8), lw=2.0 if detail else 1.2, solid_capstyle="butt", zorder=6)
        else:
            ax.add_patch(Rectangle((ox + lo[0], oy + lo[1]), w, d, fc=col, ec=shade(col, 0.55), lw=0.5,
                                   hatch="////" if tag == "block" else None, zorder=5))
        if not detail:
            continue
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        if tag in WALL_TAG_KO and min(w, d) <= 0.16 and max(w, d) >= 0.5:        # label outside the wall it sits on
            side = []
            for f in (0.5, 0.25, 0.75):
                if lo[0] <= 0.06 and w < d:
                    side.append((-0.30, lo[1] + f * d, 90))
                elif hi[0] >= L - 0.06 and w < d:
                    side.append((L + 0.30, lo[1] + f * d, 90))
                elif lo[1] <= 0.06 and d < w:
                    side.append((lo[0] + f * w, -0.30, 0))
                elif hi[1] >= W - 0.06 and d < w:
                    side.append((lo[0] + f * w, W + 0.30, 0))
            reach = 0.25 + 0.13 * len(WALL_TAG_KO[tag])
            for q in side:
                if all(abs(q[0] - p[0]) + abs(q[1] - p[1]) > reach + p[2] for p in placed):
                    ax.text(ox + q[0], oy + q[1], WALL_TAG_KO[tag], ha="center", va="center", rotation=q[2], fontsize=7,
                            color="#333", zorder=40)
                    placed.append((q[0], q[1], 0.13 * len(WALL_TAG_KO[tag])))
                    break
        elif tag in TAG_KO and w * d >= 0.13 and min(w, d) >= 0.3:
            n = per_tag.get(tag, 0)
            if n < 2 or w * d >= 1.0:
                name = TAG_KO[tag]
                if tag == "counter" and R.KIND[sc] != "lodging":           # a kitchen counter only in the lodging rooms
                    name = "카운터"
                tall = d > 1.4 * w and w < 1.0
                if w >= d:
                    cands = [(lo[0] + f * w, cy) for f in along]
                else:
                    cands = [(cx, lo[1] + f * d) for f in along]
                cands += [(cx, lo[1] - 0.15), (cx, hi[1] + 0.15)]        # beside a small box whose top is taken
                px, py = clear_point(cands, avoid, 0.2 + 0.07 * len(name))
                if all(abs(px - p[0]) + abs(py - p[1]) > 0.4 for p in placed):
                    ax.text(ox + px, oy + py, name, ha="center", va="center", rotation=90 if tall else 0,
                            fontsize=7 if min(w, d) >= 0.45 else 6, color="#1c1c1c", zorder=41)
                    placed.append((px, py, 0.0))
                    per_tag[tag] = n + 1
        elif tag in THIN_TAG_KO and min(w, d) < 0.3 and max(w, d) >= 0.55 and not per_tag.get(tag):
            if w < d:                                          # runs along y: name beside it, on the room-centre side
                sx = hi[0] + 0.17 if cx < L / 2 else lo[0] - 0.17
                px, py = clear_point([(sx, lo[1] + f * d) for f in along], avoid, 0.25)
                rot = 90
            else:
                sy = hi[1] + 0.17 if cy < W / 2 else lo[1] - 0.17
                px, py = clear_point([(lo[0] + f * w, sy) for f in along], avoid, 0.25)
                rot = 0
            if all(abs(px - p[0]) + abs(py - p[1]) > 0.4 for p in placed):
                ax.text(ox + px, oy + py, THIN_TAG_KO[tag], ha="center", va="center", rotation=rot, fontsize=6.5,
                        color="#333", zorder=41)
                placed.append((px, py, 0.0))
                per_tag[tag] = 1

    cams, con = m["cams"], np.array(m["conceal"])
    for key, mk, _ in CONCEAL:
        k = con == key
        ax.scatter(ox + cams[k, 0], oy + cams[k, 1], c=cams[k, 2], cmap=CAM_CMAP, norm=CAM_NORM, marker=mk,
                   s=(34 if mk == "o" else 30) if detail else 7, edgecolors="k", linewidths=0.5 if detail else 0.25,
                   zorder=20)
    for i, (lab, x, y, z, yaw, typ) in enumerate(m["spots"]):
        if i in four:
            ax.scatter(ox + x, oy + y, marker="^", s=130 if detail else 30, facecolors=RX, edgecolors="white",
                       linewidths=0.9 if detail else 0.4, zorder=30)
            if detail:
                ax.text(ox + rx_text[i][0], oy + rx_text[i][1], f"{z:g} m", ha="center", va="center", fontsize=6.5,
                        color=RX, weight="bold", zorder=42,
                        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.75))
        elif detail:
            ax.scatter(ox + x, oy + y, marker="^", s=70, facecolors="none", edgecolors=RX, linewidths=1.2, zorder=29)
    if detail:
        y0 = oy + y_floor(m) - 0.62
        ax.plot([ox, ox + 1.0], [y0, y0], color=INK, lw=2.2, solid_capstyle="butt", zorder=50)
        for xx in (ox, ox + 1.0):
            ax.plot([xx, xx], [y0 - 0.07, y0 + 0.07], color=INK, lw=1.0, zorder=50)
        ax.text(ox + 0.5, y0 - 0.26, "1 m", ha="center", va="center", fontsize=8, color=INK)
        ax.text(ox + 1.3, y0 - 0.02, f"방 크기: 가로 {L:g} m × 세로 {W:g} m × 높이 {H:g} m", ha="left", va="center",
                fontsize=9, color=INK)


def _faces(lo, hi):
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    return [([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 1.00),      # top
            ([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], 0.55),      # bottom
            ([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0.78),      # y = y0 (towards the viewer)
            ([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], 0.70),
            ([(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)], 0.66),
            ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 0.88)]      # x = x1 (towards the viewer)


def draw_3d(ax, m, sc):
    L, W, H = m["dims"]
    ya = y_floor(m)
    ax.computed_zorder = False
    wall_mat = {tag: mat for lo, hi, mat, tag in m["boxes"] if tag in WALLS}
    ax.add_collection3d(Poly3DCollection([[(0, ya, 0), (L, ya, 0), (L, W, 0), (0, W, 0)]], facecolors=[FLOOR],
                                         edgecolors="none", zorder=0))
    back = [([(0, 0, 0), (0, W, 0), (0, W, H), (0, 0, H)], wall_mat["wx0"]),
            ([(0, W, 0), (L, W, 0), (L, W, H), (0, W, H)], wall_mat["wyw"])]
    ax.add_collection3d(Poly3DCollection([p for p, _ in back], facecolors=[(*to_rgb(MAT_COLOR[c]), 0.30) for _, c in back],
                                         edgecolors="none", zorder=1))
    polys, cols, edges = [], [], []
    for lo, hi, mat, tag in objects(m):
        size = hi - lo
        thin_tall = size[2] >= 1.7 and min(size[0], size[1]) <= 0.13
        near = (lo[1] <= 0.1 and size[1] <= 0.16) or (hi[0] >= L - 0.1 and size[0] <= 0.16)   # on a wall next to the viewer
        alpha = 0.28 if near else 0.35 if mat == "glass" else 0.45 if (thin_tall or tag in ("riser", "block")) else \
            0.55 if lo[2] >= OVERHEAD_Z else 0.93
        for quad, f in _faces(lo, hi):
            polys.append(quad)
            cols.append((*shade(MAT_COLOR[mat], f), alpha))
            edges.append((*shade(MAT_COLOR[mat], 0.45), min(1.0, alpha + 0.2)))
    if polys:
        ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, edgecolors=edges, linewidths=0.3, zorder=2))
    c = [(0, 0, 0), (L, 0, 0), (L, W, 0), (0, W, 0), (0, 0, H), (L, 0, H), (L, W, H), (0, W, H)]
    wire = [(c[i], c[j]) for i, j in ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5),
                                      (2, 6), (3, 7))]
    ax.add_collection3d(Line3DCollection(wire, colors="#555555", linewidths=0.8, zorder=3))
    front = [("wy0", [(0, 0, 0), (L, 0, 0), (L, 0, H), (0, 0, H)]), ("wxl", [(L, 0, 0), (L, W, 0), (L, W, H), (L, 0, H)])]
    ax.add_collection3d(Poly3DCollection([p for _, p in front],
                                         facecolors=[(*to_rgb(MAT_COLOR[wall_mat[t]]), 0.07) for t, _ in front],
                                         edgecolors="none", zorder=3))
    cams, con = m["cams"], np.array(m["conceal"])
    ax.add_collection3d(Line3DCollection([((x, y, 0.0), (x, y, z)) for x, y, z in cams], colors=(0.25, 0.25, 0.25, 0.35),
                                         linewidths=0.45, zorder=4))
    for key, mk, _ in CONCEAL:
        k = con == key
        if k.any():
            ax.scatter(cams[k, 0], cams[k, 1], cams[k, 2], c=cams[k, 2], cmap=CAM_CMAP, norm=CAM_NORM, marker=mk, s=24,
                       edgecolors="k", linewidths=0.45, depthshade=False, zorder=5)
    four = list(R.COMBO[sc]["four"])
    sp = np.array([s[1:4] for s in m["spots"]], dtype=float)
    ax.add_collection3d(Line3DCollection([((x, y, 0.0), (x, y, z)) for x, y, z in sp[four]], colors=RX, linewidths=0.8,
                                         linestyles="dashed", zorder=6))
    rest = [i for i in range(len(sp)) if i not in four]
    if rest:
        ax.scatter(sp[rest, 0], sp[rest, 1], sp[rest, 2], marker="^", s=42, facecolors="none", edgecolors=RX,
                   linewidths=1.1, depthshade=False, zorder=7)
    ax.scatter(sp[four, 0], sp[four, 1], sp[four, 2], marker="^", s=80, facecolors=RX, edgecolors="white", linewidths=0.8,
               depthshade=False, zorder=8)
    ax.text(L / 2, ya - 0.06 * W - 0.25, 0, f"가로 {L:g} m", ha="center", va="top", fontsize=8.5, color=INK, zorder=9)
    ax.text(L + 0.05 * L + 0.2, (ya + W) / 2, 0, f"세로 {W:g} m", ha="left", va="center", fontsize=8.5, color=INK, zorder=9)
    ax.text(-0.02 * L - 0.1, ya, H / 2, f"높이 {H:g} m", ha="center", va="center", rotation=90, fontsize=8.5, color=INK,
            zorder=9)
    ax.set_xlim(0, L)
    ax.set_ylim(ya, W)
    ax.set_zlim(0, H)
    ax.set_box_aspect((L, W - ya, H), zoom=0.95)
    ax.view_init(elev=30, azim=-58)
    ax.set_axis_off()
