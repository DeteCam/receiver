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
  the four wall / furniture-top spots      room_tables.COMBO[scene]["four"]
  candidate spots of a close measurement   raytrace_dense_spots.dense_nodes()
The 17 rooms are drawn without people (variant nop, as they were computed), the three exam rooms with the seated
people (variant base).  Cameras are those of seed 0; seeds 1 and 2 move the cameras, not the room.
check() prints the differences between what is drawn and what the scene code gives (all must be 0) and, when stored
ray-tracing files exist (DATA_ROOT, default simulation/data_real), the differences from those files as well.
The scene code imports mitsuba and sionna.rt, which listing the boxes does not need: empty stand-ins take their place
here and no ray is traced.  Needs numpy, matplotlib and a Korean font (Noto Sans CJK); Pillow, when installed, makes
the PNG files smaller.
Files: room_figure_style.py (names, colours, legend, saving), room_figure_views.py (plan and 3-D view of one room).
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
from room_tables import NAME_KO, scenes_of  # noqa: E402
from room_figure_style import (ALL, GROUP_NOTE, GROUP_OF, INK, KIND_KO, MAT_KO,  # noqa: E402
                               ROOM_GROUPS, add_legend, save_png, setup_font)
from room_figure_views import objects, y_floor, draw_plan, draw_3d  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

SEED = 0


def variant_of(sc):
    return "base" if sc in R.EXAM else "nop"


def load_scene(sc, seed=SEED):
    m = M.meta_for(sc, seed, variant_of(sc))
    m["dense"] = DS.dense_nodes(tuple(m["dims"]), m["boxes"]) if sc not in R.EXAM else np.zeros((0, 3))
    return m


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
    _, group = GROUP_OF[sc]
    kind = KIND_KO[R.KIND[sc]]
    fig = plt.figure(figsize=(13.4, 7.7), dpi=150)
    fig.text(0.02, 0.955, f"{NAME_KO[sc]} ({sc})", fontsize=18, weight="bold", color=INK, va="center")
    fig.text(0.98, 0.957, group if group.startswith(kind) else f"{kind} · {group}", fontsize=12, weight="bold", color=INK, va="center", ha="right")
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
    for key, title, ids in ROOM_GROUPS:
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
        ax.text(0.0, yt + 1.55, f"{title}: {GROUP_NOTE[key]}", fontsize=11.5, weight="bold", color=INK, va="center")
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
             ("3. 전파의 길을 계산한다", "광선 추적(Sionna RT)\n2.437 GHz, 반사 4회까지\n투과 · 회절 · 난반사"),
             ("4. CSI를 만든다", "안테나 16개의 반응(NEC2 표)\n+ 잡음 · 자리 오차\n+ 기울기 · 보정 오차"),
             ("5. 위치를 추정한다", "3차원 격자 추정기\n(방의 벽 · 바닥 · 천장과\n수신기 자세만 안다)"),
             ("6. 참값과 비교한다", "3차원 거리 오차\n0.5 m 안에 든 비율")]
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
    for key, title, ids in ROOM_GROUPS:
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
    ap.add_argument("--scenes", default="all", help="all | A | B | C | D | room names separated by commas")
    ap.add_argument("--check", action="store_true", help="only compare with the scene code")
    ap.add_argument("--table", action="store_true", help="only print the markdown table of the rooms")
    ap.add_argument("--no-check", action="store_true", help="draw without the comparison")
    args = ap.parse_args()
    if args.check:
        sys.exit(0 if check() else 1)
    setup_font()
    ids = ALL if args.scenes == "all" or args.table else scenes_of(args.scenes)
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
