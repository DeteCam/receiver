"""Names, colours, legend and PNG saving shared by the room figures.

Not a program: draw_room_figures.py and room_figure_views.py import it.  Every Korean word that appears in a figure is
here, in draw_room_figures.py or in room_tables.NAME_KO (the names of the rooms).
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, Normalize, to_rgb  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import room_tables as R  # noqa: E402

# (short key, title in the figures, room ids); the groups are those of room_tables.py
ROOM_GROUPS = [("A", "방 그룹 A(개발용)", [s for s in R.SET_A if s not in R.EXAM]),
               ("C", "방 그룹 C(1차 확인용)", list(R.SET_C)),
               ("B", "방 그룹 B(검증용)", [s for s in R.SET_B if s not in R.EXAM]),
               ("D", "방 그룹 D(검증용)", list(R.SET_D)),
               ("시험실", "시험실(사람 착석)", list(R.EXAM))]
GROUP_NOTE = {"A": "규칙을 고칠 때 쓴 방", "C": "고친 규칙을 처음 확인한 방", "B": "마지막 판정에만 쓴 방",
              "D": "마지막 판정에만 쓴 방", "시험실": "의심 책상 채점에만 쓰는 방"}
ALL = [s for _, _, ids in ROOM_GROUPS for s in ids]
GROUP_OF = {s: (key, title) for key, title, ids in ROOM_GROUPS for s in ids}

# Korean names of the rooms (the scene code only has the ids), of the kinds, materials and object tags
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
          "rack_bar": "옷걸이", "stool": "의자"}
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
        raise SystemExit("no Korean font found (install Noto Sans CJK); the Korean text would come out as empty boxes")
    plt.rcParams["axes.unicode_minus"] = False


def shade(color, f):
    r, g, b = to_rgb(color)
    return (min(1.0, r * f), min(1.0, g * f), min(1.0, b * f))


def add_legend(fig, y_top, height, overview=False):
    """The same legend, colours and places in every figure.  y_top / height in figure fractions.  The overview draws
    only the four wall / furniture-top spots, so the two other receiver entries are left out there."""
    mats = [Patch(fc=MAT_COLOR[k], ec=shade(MAT_COLOR[k], 0.55), lw=0.6, label=MAT_KO[k]) for k in MAT_ORDER]
    mats.append(Patch(fc=(1, 1, 1, 0), ec="#555", lw=0.8, ls=(0, (3, 2)), label=f"{OVERHEAD_Z:g} m보다 위에 달린 것"))
    marks = [Line2D([], [], ls="none", marker=mk, ms=7, mfc=CAM_CMAP(0.45), mec="k", mew=0.5, label=lab)
             for _, mk, lab in CONCEAL]
    marks += [Line2D([], [], ls="none", marker="^", ms=10, mfc=RX, mec="white", mew=0.8, label="수신기: 벽 · 가구 위 네 자리(숫자는 높이)"),
              Line2D([], [], ls="none", marker="^", ms=8, mfc="none", mec=RX, mew=1.2, label="수신기: 그 밖에 정해 둔 자리"),
              Line2D([], [], ls="none", marker="+", ms=7, mec="#8d8d8d", mew=0.9, label="근접 측정 때 세울 수 있는 후보 자리")]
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
