"""[drawing of the simulated scenes from the scene code; not a photo, nothing measured]
Pictures of the rooms the localisation simulation uses: one figure per room (plan view + oblique 3-D view), one
overview of all 20 plans at the same scale, and a flow chart of the calculation.

  python3 simulation/localization_3d/draw_room_figures.py --out simulation/images
  python3 simulation/localization_3d/draw_room_figures.py --check    # only compare with the scene code, draw nothing
  python3 simulation/localization_3d/draw_room_figures.py --table    # markdown table of the rooms (for the document)

Everything drawn comes from the scene code; no number of a room is typed in again here:
  room, objects, materials, cameras, concealment, receiver spots
      room_metadata.meta_for() = realistic_rooms.build_real() fed with the random stream room_metadata.scene_rng(scene,
      seed).  raytrace_rooms.py and raytrace_dense_spots.py build the traced scenes with the same two calls.
  the four wall / furniture-top spots      realistic_rooms.COMBO[scene]["four"]
  candidate spots of "move closer"         raytrace_dense_spots.dense_nodes()
The 17 rooms are drawn without people (variant nop, as they were computed), the three exam rooms with the seated
people (variant base).  Cameras are those of seed 0; seeds 1 and 2 move the cameras, not the room.
check() prints the differences between what is drawn and what the scene code gives (all must be 0) and, when stored
ray-tracing files exist (DATA_ROOT, default simulation/data_real), the differences from those files as well.
The scene code imports mitsuba and sionna.rt, which listing the boxes does not need: empty stand-ins take their place
here and no ray is traced.  Needs numpy, matplotlib and a Korean font (Noto Sans CJK); Pillow, when installed, makes
the PNG files smaller.
"""
import argparse
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
sys.path.insert(0, HERE)
for _name in ("mitsuba", "sionna", "sionna.rt"):      # empty stand-ins (see the docstring); only box lists are read
    if _name not in sys.modules:
        sys.modules[_name] = types.ModuleType(_name)
sys.modules["sionna"].rt = sys.modules["sionna.rt"]
import realistic_rooms as R  # noqa: E402
import room_metadata as M  # noqa: E402
import raytrace_dense_spots as DS  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Line3DCollection, Poly3DCollection  # noqa: E402

SEED = 0
BUNDLES = [("A", "묶음 A(개발용)", [s for s in R.SET_A if s not in R.EXAM]),
           ("C", "묶음 C(1차 확인)", list(R.SET_C)),
           ("B", "묶음 B(최종 확인)", [s for s in R.SET_B if s not in R.EXAM]),
           ("D", "묶음 D(최종 확인)", list(R.SET_D)),
           ("시험실", "시험실(사람 착석)", list(R.EXAM))]
BUNDLE_NOTE = {"A": "규칙을 고칠 때 쓴 방", "C": "고친 규칙을 처음 확인한 방", "B": "마지막 판정에만 연 방",
               "D": "마지막 판정에만 연 방(2026-12-01에 새로 만듦)", "시험실": "의심 책상 채점에만 쓰는 방"}
ALL = [s for _, _, ids in BUNDLES for s in ids]
BUNDLE_OF = {s: (key, title) for key, title, ids in BUNDLES for s in ids}

# Korean names of the rooms (the scene code only has the ids), of the kinds, materials and object tags
NAME_KO = {"motel_a": "모텔 A", "pension_a": "펜션 A", "restroom_d": "화장실 D", "fitting_a": "탈의실 A",
           "hotel_c": "호텔 C", "guesthouse_d": "게스트하우스 D", "restroom_f": "화장실 F", "pool_locker": "수영장 탈의실",
           "fitting_b": "옷 갈아입는 방 B", "goshiwon_a": "고시원 A", "studio_b": "원룸 B", "restroom_e": "화장실 E",
           "sauna_locker": "사우나 탈의실", "bathhouse_h": "목욕탕 H", "motel_e": "모텔 E", "restroom_g": "화장실 G",
           "locker_h": "사물함 탈의실 H", "exam_s": "시험 교실 S", "lecture_c": "계단식 강의실 C",
           "seminar_g": "유리벽 세미나실 G"}
KIND_KO = {"lodging": "숙박", "restroom": "화장실", "locker": "탈의실", "bath": "목욕탕", "exam": "시험실"}
MAT_KO = {"concrete": "콘크리트", "plasterboard": "석고보드", "tile": "타일", "glass": "유리", "metal": "금속",
          "wood": "나무", "chipboard": "칩보드(나무판)", "water": "물", "body": "사람 몸", "ceiling_board": "천장 판"}
MAT_COLOR = {"concrete": "#9b9b9b", "plasterboard": "#d8cba8", "tile": "#9fcfc4", "glass": "#7cc4ee",
             "metal": "#71819a", "wood": "#c99a62", "chipboard": "#ecd49a", "water": "#3f8fd6", "body": "#e2849c",
             "ceiling_board": "#eeeeee"}
MAT_ORDER = ["concrete", "plasterboard", "tile", "glass", "metal", "wood", "chipboard", "water", "body"]
TAG_KO = {"bed": "침대", "bedside": "협탁", "nightstand": "협탁", "wardrobe": "옷장", "tvcab": "TV장", "tvstand": "TV 받침",
          "fridge": "냉장고", "table": "탁자", "table_top": "탁자", "desk_top": "책상", "desk": "책상", "sofa": "소파",
          "counter": "조리대", "sinks": "세면대", "toilet": "변기", "urinal": "소변기", "lockers": "사물함",
          "lockers_s": "사물함", "lockers_n": "사물함", "island_lockers": "사물함", "bench": "긴 의자", "vanity": "화장대",
          "platform": "평상", "vending": "자판기", "podium": "교탁", "teacher_desk": "교사 책상", "tvcart": "TV 수레",
          "armchair": "의자", "minibar": "미니바", "shoe_rack": "신발장", "shelf": "선반", "hot_tub": "온탕",
          "cold_tub": "냉탕", "sauna_bench": "사우나 의자", "bunk_up": "2층 침대", "block": "방 밖", "cabinets": "수납장",
          "cabinet": "수납장", "basins": "대야", "fan_dryer": "선풍기", "spin_dryer": "탈수기", "chair": "의자",
          "rack_bar": "옷걸이", "stool": "의자", "vending": "자판기"}
# thin or narrow things: the name is written beside them, once per room
THIN_TAG_KO = {"stall": "칸막이", "booth_wall": "칸막이", "stall_front": "칸 앞판", "stall_door": "칸 문", "booth_door": "칸 문",
               "bath_glass": "욕실 유리벽", "shower_glass": "샤워 유리벽", "bath_wall": "욕실 벽", "bath_door": "욕실 문",
               "baffle": "가림벽", "shower_baffle": "가림벽", "closet_wall": "창고 벽", "sauna_wall": "사우나 벽",
               "sauna_door": "유리문", "island": "낮은 벽(거울 · 수도)", "rail": "옷걸이 봉", "towel_rail": "수건걸이",
               "shower_shelf": "선반", "tub_rim": "탕 턱"}
WALL_TAG_KO = {"door": "문", "window": "창", "mirror": "거울", "full_mirror": "거울", "bath_mirror": "거울",
               "vanity_mirror": "거울", "booth_mirror": "거울", "whiteboard": "칠판", "blackboard": "칠판", "tv": "TV",
               "radiator": "라디에이터", "pipes": "배관"}
SHELL = ("floor", "ceil", "corr_floor", "corr_ceil")
WALLS = ("wx0", "wxl", "wy0", "wyw", "corr_wall")
CAMBOX = ("camcase", "camglass")
OVERHEAD_Z = 1.9          # boxes that start above this height are drawn as dashed outlines in the plan
CAM_NORM = Normalize(0.0, 3.2)                              # the same height colours in every figure (tallest room 3.2 m)
CAM_CMAP = LinearSegmentedColormap.from_list("cam", ["#ffe45c", "#ff9a1f", "#e0301e", "#7a0019"])
CONCEAL = [("open", "o", "카메라: 드러난 것"), ("case", "s", "카메라: 작은 상자 안"), ("glass", "D", "카메라: 얇은 유리 뒤")]
PALETTE_ERR = (0.6, 10)   # a 256-colour PNG is kept when the colour step (of 255) is at most this on average / for 99 % of the pixels
RX = "#1746c9"
FLOOR = "#fbfaf6"
INK = "#2b2b2b"


def setup_font():
    for fam in ("Noto Sans CJK KR", "Noto Sans KR", "NanumGothic", "Malgun Gothic", "AppleGothic", "Noto Sans CJK JP"):
        try:
            font_manager.findfont(fam, fallback_to_default=False)
        except Exception:
            continue
        plt.rcParams["font.family"] = fam
        break
    else:
        print("warning: no Korean font found (Noto Sans CJK); Korean text will not be drawn correctly", file=sys.stderr)
    plt.rcParams["axes.unicode_minus"] = False


def variant_of(sc):
    return "base" if sc in R.EXAM else "nop"


def load_scene(sc, seed=SEED):
    m = M.meta_for(sc, seed, variant_of(sc))
    m["dense"] = DS.dense_nodes(tuple(m["dims"]), m["boxes"]) if sc not in R.EXAM else np.zeros((0, 3))
    return m


def objects(m):
    """Every box that is furniture, a fixture, an inner wall or a person (not the shell, not a camera case)."""
    return [b for b in m["boxes"] if b[3] not in SHELL + WALLS + CAMBOX]


def shade(color, f):
    r, g, b = to_rgb(color)
    return (min(1.0, r * f), min(1.0, g * f), min(1.0, b * f))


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


# ------------------------------------------------------------------------------------------------ plan view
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


# ------------------------------------------------------------------------------------------------ 3-D view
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


# ------------------------------------------------------------------------------------------------ legend
def add_legend(fig, y_top, height, overview=False):
    """The same legend, colours and places in every figure.  y_top / height in figure fractions.  The overview draws
    only the four wall / furniture-top spots, so the two other receiver entries are left out there."""
    mats = [Patch(fc=MAT_COLOR[k], ec=shade(MAT_COLOR[k], 0.55), lw=0.6, label=MAT_KO[k]) for k in MAT_ORDER]
    mats.append(Patch(fc=(1, 1, 1, 0), ec="#555", lw=0.8, ls=(0, (3, 2)), label=f"머리 위({OVERHEAD_Z:g} m 위)에 달린 것"))
    marks = [Line2D([], [], ls="none", marker=mk, ms=7, mfc=CAM_CMAP(0.45), mec="k", mew=0.5, label=lab)
             for _, mk, lab in CONCEAL]
    marks += [Line2D([], [], ls="none", marker="^", ms=10, mfc=RX, mec="white", mew=0.8, label="수신기: 벽 · 가구 위 네 자리(숫자는 높이)"),
              Line2D([], [], ls="none", marker="^", ms=8, mfc="none", mec=RX, mew=1.2, label="수신기: 그 밖에 정해 둔 자리"),
              Line2D([], [], ls="none", marker="+", ms=7, mec="#8d8d8d", mew=0.9, label="다가가 재기 때 세울 수 있는 후보 자리")]
    if overview:
        marks = marks[:4]
        marks[3].set_label("수신기: 벽 · 가구 위 네 자리")
    kw = dict(frameon=False, fontsize=8.5, handlelength=1.4, handletextpad=0.5, columnspacing=1.3, borderaxespad=0.0)
    fig.legend(handles=mats, ncol=len(mats), loc="upper left", bbox_to_anchor=(0.02, y_top), title="재료",
               title_fontproperties=dict(weight="bold", size=8.5), alignment="left", **kw)
    fig.legend(handles=marks, ncol=3, loc="upper left", bbox_to_anchor=(0.02, y_top - 0.42 * height), title="표시",
               title_fontproperties=dict(weight="bold", size=8.5), alignment="left", **kw)
    cax = fig.add_axes([0.70, y_top - 0.72 * height, 0.27, 0.13 * height])
    cb = fig.colorbar(matplotlib.cm.ScalarMappable(norm=CAM_NORM, cmap=CAM_CMAP), cax=cax, orientation="horizontal")
    cb.set_ticks([0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0])
    cb.ax.tick_params(labelsize=8, length=2)
    cax.set_title("카메라 높이 (m, 바닥에서)", fontsize=8.5, loc="left", pad=3, weight="bold")


def save_png(fig, path):
    """Saves the figure.  With Pillow the PNG gets a 256-colour palette (about a third of the size): the colours of the
    legend (materials, markers, height scale) go into the palette as they are, the rest comes from a median cut, and
    every pixel takes the nearest palette colour.  When that would change the picture visibly the file stays full colour."""
    fig.savefig(path, dpi=150)
    plt.close(fig)
    try:
        from PIL import Image
    except ImportError:
        return os.path.getsize(path)
    rgb = Image.open(path).convert("RGB")
    keep = [to_rgb(c) for c in list(MAT_COLOR.values()) + [FLOOR, RX, INK, "#ffffff", "#8d8d8d", "#444444"]]
    keep += [CAM_CMAP(v)[:3] for v in np.linspace(0.0, 1.0, 40)]
    keep = [tuple(int(round(255 * v)) for v in c) for c in keep]
    base = rgb.quantize(colors=256 - len(keep), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    colours = np.array(base.getpalette()[:3 * (256 - len(keep))], dtype=np.int32).reshape(-1, 3)
    colours = np.vstack([colours, np.array(keep, dtype=np.int32)])
    arr = np.asarray(rgb).astype(np.int32)
    code = (arr[..., 0] << 16) | (arr[..., 1] << 8) | arr[..., 2]
    uniq, inv = np.unique(code.ravel(), return_inverse=True)
    u = np.stack([uniq >> 16, (uniq >> 8) & 255, uniq & 255], axis=1)
    near = np.empty(len(u), dtype=np.uint8)
    for i in range(0, len(u), 20000):                        # exact nearest palette colour of every colour in the image
        near[i:i + 20000] = ((u[i:i + 20000, None, :] - colours[None]) ** 2).sum(axis=2).argmin(axis=1)
    index = near[inv].reshape(code.shape)
    err = np.abs(colours[index] - arr).max(axis=2)
    if err.mean() <= PALETTE_ERR[0] and np.percentile(err, 99) <= PALETTE_ERR[1]:
        pal = Image.fromarray(index, "P")
        pal.putpalette([int(v) for v in colours.ravel()])
        pal.save(path, optimize=True)
    else:
        rgb.save(path, optimize=True)
    return os.path.getsize(path)


def count_text(m, sc):
    objs = objects(m)
    people = sum(1 for b in objs if b[3] == "head")
    things = sum(1 for b in objs if b[2] != "body")
    txt = f"물건 상자 {things}개"
    if people:
        txt += f" · 책상 {len(m['desks'])}개 · 사람 {people}명"
    return txt


def room_figure(sc, m, out_dir):
    L, W, H = m["dims"]
    key, bundle = BUNDLE_OF[sc]
    fig = plt.figure(figsize=(13.4, 7.7), dpi=150)
    fig.text(0.02, 0.955, f"{NAME_KO[sc]} ({sc})", fontsize=18, weight="bold", color=INK, va="center")
    fig.text(0.98, 0.957, f"{KIND_KO[R.KIND[sc]]} · {bundle}", fontsize=12, weight="bold", color=INK, va="center", ha="right")
    fig.text(0.02, 0.913, f"가로 {L:g} m × 세로 {W:g} m × 높이 {H:g} m · {count_text(m, sc)} · 카메라를 숨긴 자리 40곳(시드 {SEED}) · "
             "계산에 쓴 장면을 코드에서 그대로 그린 그림(사진 아님, 실측 아님)", fontsize=9, color="#444", va="center")
    ax = fig.add_axes([0.012, 0.185, 0.445, 0.685])
    ya = y_floor(m)
    draw_plan(ax, m, sc)
    ax.set_xlim(-0.95, L + 0.95)
    ax.set_ylim(ya - 1.15, W + 0.7)
    ax.set_aspect("equal")
    ax.set_axis_off()
    fig.text(0.02, 0.878, "위에서 본 그림(평면)", fontsize=10.5, weight="bold", color=INK, va="center")
    fig.text(0.52, 0.878, "비스듬히 본 입체 그림(벽은 테두리만, 점 아래 가는 선은 바닥까지의 높이)", fontsize=10.5, weight="bold",
             color=INK, va="center")
    ax3 = fig.add_axes([0.43, 0.10, 0.56, 0.80], projection="3d")
    draw_3d(ax3, m, sc)
    add_legend(fig, 0.155, 0.15)
    path = os.path.join(out_dir, f"방_그림_{sc}.png")
    return path, save_png(fig, path)


def overview_figure(scenes, out_dir):
    gap, head = 1.5, 2.3
    rows, y_top, width = [], 0.0, 0.0
    for key, title, ids in BUNDLES:
        x = 0.0
        place = []
        for sc in ids:
            L, W, H = scenes[sc]["dims"]
            place.append((sc, x, y_top - W))
            x += L + gap
        width = max(width, x - gap)
        rows.append((key, title, y_top, place))
        y_top -= max(scenes[sc]["dims"][1] - y_floor(scenes[sc]) for sc in ids) + head
    total_h = -y_top
    fig_w = 13.4
    ax_h = fig_w * 0.96 * (total_h + 1.2) / (width + 1.2)
    leg = 1.25
    fig = plt.figure(figsize=(fig_w, ax_h + leg + 0.75), dpi=150)
    fh = ax_h + leg + 0.75
    fig.text(0.02, 1 - 0.32 / fh, "계산에 쓴 방 20개 모아 보기(같은 축척, 위에서 본 그림)", fontsize=17, weight="bold", color=INK,
             va="center")
    fig.text(0.02, 1 - 0.60 / fh, "방 17개(사람 없음)와 시험실 3개(사람 착석). 카메라 자리는 시드 0의 40곳. 계산에 쓴 장면을 코드에서 그대로 그린 "
             "그림이며 사진이 아니고 실물로 잰 것도 아니다.", fontsize=9, color="#444", va="center")
    ax = fig.add_axes([0.02, leg / fh, 0.96, ax_h / fh])
    for key, title, yt, place in rows:
        ax.text(0.0, yt + 1.55, f"{title}: {BUNDLE_NOTE[key]}", fontsize=11.5, weight="bold", color=INK, va="center")
        ax.plot([0.0, width], [yt + 1.22, yt + 1.22], color="#bbbbbb", lw=0.6)
        for sc, ox, oy in place:
            L, W, H = scenes[sc]["dims"]
            draw_plan(ax, scenes[sc], sc, ox=ox, oy=oy, detail=False)
            ax.text(ox - 0.15, yt + 0.62, f"{NAME_KO[sc]} ({sc})\n{KIND_KO[R.KIND[sc]]} · {L:g} × {W:g} × {H:g} m", fontsize=7.6,
                    color=INK, va="center", linespacing=1.25)
    x0, y0 = width - 2.0, y_top + head - 0.6
    ax.plot([x0, x0 + 2.0], [y0, y0], color=INK, lw=2.4, solid_capstyle="butt")
    for xx in (x0, x0 + 1.0, x0 + 2.0):
        ax.plot([xx, xx], [y0 - 0.12, y0 + 0.12], color=INK, lw=1.0)
    ax.text(x0 + 1.0, y0 - 0.45, "2 m (모든 방 같은 축척)", ha="center", va="center", fontsize=8.5, color=INK)
    ax.set_xlim(-0.6, width + 0.6)
    ax.set_ylim(y_top + head - 1.2, 2.1)
    ax.set_aspect("equal")
    ax.set_axis_off()
    add_legend(fig, (leg - 0.08) / fh, leg / fh, overview=True)
    path = os.path.join(out_dir, "방_그림_모아_보기.png")
    return path, save_png(fig, path)


def flow_figure(out_dir):
    steps = [("1. 방을 코드로 만든다", "벽 · 가구 · 물건을\n재료가 있는 상자로"),
             ("2. 카메라를 숨긴다", "숨길 만한 자리에\n방마다 40곳 × 시드 3개"),
             ("3. 전파의 길을 셈한다", "광선 추적(Sionna RT)\n2.437 GHz, 반사 4회까지\n투과 · 회절 · 난반사"),
             ("4. CSI를 만든다", "안테나 16개의 반응(NEC2 표)\n+ 잡음 · 자리 오차\n+ 기울기 · 보정 오차"),
             ("5. 위치를 추정한다", "3차원 격자 추정기\n(방의 벽 · 바닥 · 천장과\n수신기 자세만 안다)"),
             ("6. 참값과 견준다", "3차원 거리 오차\n0.5 m 안에 든 비율")]
    fig = plt.figure(figsize=(13.4, 2.75), dpi=150)
    ax = fig.add_axes([0.01, 0.02, 0.98, 0.96])
    n, w, h, g = len(steps), 1.86, 1.25, 0.34
    for i, (head, body) in enumerate(steps):
        x = i * (w + g)
        col = "#e8f0fb" if i < 4 else "#fdf0dc"
        ax.add_patch(FancyBboxPatch((x, 0), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=col, ec="#56657a", lw=1.0))
        ax.text(x + w / 2, h - 0.2, head, ha="center", va="center", fontsize=10.5, weight="bold", color=INK)
        ax.text(x + w / 2, 0.47, body, ha="center", va="center", fontsize=8.8, color="#333", linespacing=1.35)
        if i < n - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.03, h / 2), (x + w + g - 0.03, h / 2), arrowstyle="-|>", mutation_scale=14,
                                         color="#56657a", lw=1.4))
    ax.text(0, h + 0.2, "계산은 이렇게 했다(모두 컴퓨터 계산이며 실물로 잰 값은 없다)", fontsize=12, weight="bold", color=INK, va="center")
    ax.text(0, -0.22, "파란 칸(1~4)은 신호를 만드는 쪽, 노란 칸(5~6)은 찾는 쪽이다. 찾는 쪽은 카메라 자리와 방 안 물건을 모른다.", fontsize=8.8,
            color="#444", va="center")
    ax.set_xlim(-0.05, n * (w + g) - g + 0.05)
    ax.set_ylim(-0.4, h + 0.4)
    ax.set_axis_off()
    path = os.path.join(out_dir, "계산_흐름.png")
    return path, save_png(fig, path)


# ------------------------------------------------------------------------------------------------ check / table
def check(seeds=(0, 1, 2)):
    """Differences between what is drawn and what the scene / ray-tracing code uses.  True when all of them are 0."""
    src = open(os.path.join(HERE, "raytrace_rooms.py"), encoding="utf-8").read()
    same_calls = "rng = scene_rng(scene_id, seed)" in src and "R.build_real(scene_id, fc, rng, mdir, variant)" in src
    root = os.environ.get("DATA_ROOT") or os.path.join(SIM, "data_real")
    print(f"raytrace_rooms.py builds its scenes with scene_rng(scene, seed) and build_real(...): {same_calls}")
    print("scene          variant  cams  d_dims   d_repeat d_variants spots==SPOTS  stored ray-tracing files")
    ok, n_stored = same_calls, 0
    for sc in ALL:
        var = variant_of(sc)
        d_dims = d_rep = d_var = d_st = 0.0
        n_cam, spots_ok, st_ok, n_file = set(), True, True, 0
        for s in seeds:
            m = M.meta_for(sc, s, var)
            n_cam.add(len(m["cams"]))
            d_dims = max(d_dims, float(np.abs(m["dims"] - np.array(R.DIMS[sc])).max()))
            d_rep = max(d_rep, float(np.abs(m["cams"] - M.meta_for(sc, s, var)["cams"]).max()))
            for v in ("base", "nop", "op1"):                # people never move a camera (same cameras in every variant)
                mv = M.meta_for(sc, s, v)
                d_var = max(d_var, float(np.abs(m["cams"] - mv["cams"]).max()))
                spots_ok &= list(mv["conceal"]) == list(m["conceal"])
            spots_ok &= [tuple(q) for q in m["spots"]] == [tuple(q) for q in R.SPOTS[sc]]
            spots_ok &= bool(np.all((m["cams"] > 0) & (m["cams"] < m["dims"])))
            f = os.path.join(root, var, f"{sc}_2g4_s{s}.npy")
            if os.path.exists(f):
                D = np.load(f, allow_pickle=True).item()
                n_file += 1
                d_st = max(d_st, float(np.abs(np.asarray(D["cams"]) - m["cams"]).max()),
                           float(np.abs(np.asarray(D["dims"]) - m["dims"]).max()),
                           float(np.abs(np.asarray(D["nodes"]) - np.array([q[1:4] for q in m["spots"]], dtype=float)).max()))
                st_ok &= list(D["conceal"]) == list(m["conceal"]) and list(D["cam_types"]) == list(m["cam_types"])
        n_stored += n_file
        stored = f"{n_file} file(s), max diff {d_st:.1e}, labels same {st_ok}" if n_file else "no file (skipped)"
        good = d_dims == 0 and d_rep == 0 and d_var == 0 and spots_ok and n_cam == {40} and d_st == 0 and st_ok
        ok &= good
        print(f"{sc:14s} {var:7s} {sorted(n_cam)}  {d_dims:.1e}  {d_rep:.1e}  {d_var:.1e}    {str(spots_ok):5s}       {stored}"
              + ("" if good else "   <-- DIFFERENT"))
    print(f"check {'passed: every difference is 0' if ok else 'FAILED'} ({len(ALL)} rooms, seeds {list(seeds)}; "
          f"stored ray-tracing files compared: {n_stored})")
    return ok


def table(scenes):
    for key, title, ids in BUNDLES:
        print(f"\n### {title}\n")
        print("| 방 id | 이름 | 종류 | 크기(가로 × 세로 × 높이, m) | 물건 상자 수 | 벽 재료 | 물건의 주된 재료(상자 수) | 숨긴 방식 | 그림 |")
        print("|---|---|---|---|---|---|---|---|---|")
        for sc in ids:
            m = scenes[sc]
            L, W, H = m["dims"]
            objs = [b for b in objects(m) if b[2] != "body"]
            cnt = {}
            for b in objs:
                cnt[b[2]] = cnt.get(b[2], 0) + 1
            top = ", ".join(f"{MAT_KO[k]} {v}" for k, v in sorted(cnt.items(), key=lambda kv: -kv[1])[:3])
            walls = []
            for b in m["boxes"]:
                if b[3] in ("wx0", "wxl", "wy0", "wyw") and MAT_KO[b[2]] not in walls:
                    walls.append(MAT_KO[b[2]])
            con = m["conceal"]
            extra = f" (책상 {len(m['desks'])}, 사람 {sum(1 for b in objects(m) if b[3] == 'head')}명)" if m["desks"] else ""
            print(f"| `{sc}` | {NAME_KO[sc]} | {KIND_KO[R.KIND[sc]]} | {L:g} × {W:g} × {H:g} | {len(objs)}{extra} | {' · '.join(walls)} | "
                  f"{top} | {con.count('open')} / {con.count('case')} / {con.count('glass')} | [그림](images/방_그림_{sc}.png) |")


def main():
    ap = argparse.ArgumentParser(description="Draw the simulated rooms from the scene code (not photos, nothing measured).")
    ap.add_argument("--out", default=os.path.join(SIM, "images"), help="folder for the PNG files (default: simulation/images)")
    ap.add_argument("--scenes", default="all", help="all, or room ids separated by commas")
    ap.add_argument("--check", action="store_true", help="only compare with the scene code")
    ap.add_argument("--table", action="store_true", help="only print the markdown table of the rooms")
    ap.add_argument("--no-check", action="store_true", help="draw without the comparison")
    args = ap.parse_args()
    if args.check:
        sys.exit(0 if check() else 1)
    setup_font()
    ids = ALL if args.scenes == "all" or args.table else args.scenes.split(",")
    scenes = {sc: load_scene(sc) for sc in ids}
    if args.table:
        table(scenes)
        return
    if not args.no_check and not check():
        sys.exit("the drawing data differ from the scene code; nothing drawn")
    os.makedirs(args.out, exist_ok=True)
    for sc in ids:
        path, size = room_figure(sc, scenes[sc], args.out)
        print(f"{os.path.relpath(path)}  {size / 1024:.0f} KB", flush=True)
    if args.scenes == "all":
        for path, size in (overview_figure(scenes, args.out), flow_figure(args.out)):
            print(f"{os.path.relpath(path)}  {size / 1024:.0f} KB", flush=True)


if __name__ == "__main__":
    main()
