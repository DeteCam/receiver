"""AR markers of the receiver: two ArUco markers (DICT_4X4_50, IDs 10 and 11) on paper
cards 28 x 28 mm that drop into the two holders on the front face of the base (hardware/cad/printed_parts.py marker_holder).
The phone app finds both markers in the ARCore camera image (OpenCV aruco) and gets from them the receiver's position,
heading and tilt (app spec FR-4). Positions in the receiver frame: hardware/cad/printed_parts.py (MARK_Y, MARK_Z, PL_X).
Run: python3 hardware/ar_markers/make_ar_markers.py   (writes AR_표식_A4_인쇄용.pdf, AR_표식_ID10.png, AR_표식_ID11.png, ar_marker_layout.json here)
Print the PDF at 100 % (no "fit to page"); the 50 mm bar must measure 50 mm."""
import json
import os
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "cad"))
DICT, IDS = cv2.aruco.DICT_4X4_50, (10, 11)
MARKER_MM, CARD_MM = 18.0, 28.0            # black square incl. its border / paper card (holder slot 28.5 x 28.5)


def marker_image(mid, px=600):
    d = cv2.aruco.getPredefinedDictionary(DICT)
    return cv2.aruco.generateImageMarker(d, mid, px, borderBits=1)


def main():
    try:
        import printed_parts as P           # receiver frame values (CadQuery needed); fall back to the numbers below
        mark_y, mark_z, face_x = list(P.MARK_Y), P.MARK_Z, P.PL_X + 0.5
    except Exception:
        mark_y, mark_z, face_x = [-55.0, 80.0], -218.0, 80.5
    for fam in ("Noto Sans CJK KR", "Noto Sans CJK JP", "NanumGothic"):
        if any(fam in f.name for f in font_manager.fontManager.ttflist):
            plt.rcParams["font.family"] = fam
            break
    plt.rcParams["pdf.fonttype"] = 3         # Type 3: the CJK font is an OTF (CFF) file
    W, H = 210.0, 297.0                     # A4 in mm, 1 data unit = 1 mm
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(20, 275, "DeteCam 수신기 AR 표식 (ArUco DICT_4X4_50)", fontsize=14, weight="bold")
    ax.text(20, 266, "100 %로 인쇄하세요(쪽 맞춤 끄기). 아래 막대가 50 mm인지 자로 잽니다.", fontsize=9)
    ax.text(20, 260, "카드는 점선을 따라 28 × 28 mm로 자르고, 받침 앞면 표식 받침에 위에서 끼웁니다(풀 없음).", fontsize=9)
    ax.text(20, 254, "왼쪽 받침(배터리 문 쪽) = ID 10, 오른쪽 받침(전원 스위치 쪽) = ID 11. 방 쪽에서 볼 때 기준입니다.", fontsize=9)
    ax.add_patch(Rectangle((20, 240), 50, 2, color="black"))
    ax.text(20, 244, "50 mm", fontsize=8)
    for i, mid in enumerate(IDS):
        x0, y0 = 30 + 80 * i, 180
        ax.add_patch(Rectangle((x0, y0), CARD_MM, CARD_MM, fill=False, ls=(0, (2, 2)), lw=0.4, ec="0.4"))
        m = (CARD_MM - MARKER_MM) / 2.0
        ax.imshow(marker_image(mid), cmap="gray", vmin=0, vmax=255, interpolation="nearest",
                  extent=(x0 + m, x0 + m + MARKER_MM, y0 + m, y0 + m + MARKER_MM))
        ax.text(x0 + CARD_MM / 2, y0 - 6, f"ID {mid} ({'왼쪽' if i == 0 else '오른쪽'})", ha="center", fontsize=10)
        ax.text(x0 + CARD_MM / 2, y0 + CARD_MM + 3, "↑ 위", ha="center", fontsize=7, color="0.4")
    for i, mid in enumerate(IDS):                # one spare set
        x0, y0 = 30 + 80 * i, 110
        ax.add_patch(Rectangle((x0, y0), CARD_MM, CARD_MM, fill=False, ls=(0, (2, 2)), lw=0.4, ec="0.4"))
        m = (CARD_MM - MARKER_MM) / 2.0
        ax.imshow(marker_image(mid), cmap="gray", vmin=0, vmax=255, interpolation="nearest",
                  extent=(x0 + m, x0 + m + MARKER_MM, y0 + m, y0 + m + MARKER_MM))
        ax.text(x0 + CARD_MM / 2, y0 - 6, f"ID {mid} (예비)", ha="center", fontsize=9, color="0.3")
    ax.text(20, 80, f"표식 가운데(수신기 좌표, 고리 중심 원점, mm): ID 10 ({face_x:.1f}, {mark_y[0]:.1f}, {mark_z:.1f}), "
            f"ID 11 ({face_x:.1f}, {mark_y[1]:.1f}, {mark_z:.1f})", fontsize=8)
    ax.text(20, 74, "표식 면의 법선 = 수신기 +x(방 쪽), ID 10 → ID 11 = +y, 위 = +z. 표식 한 변 18 mm(검은 테두리 포함).", fontsize=8)
    pdf = os.path.join(HERE, "AR_표식_A4_인쇄용.pdf")
    fig.savefig(pdf)
    plt.close(fig)
    for mid in IDS:
        img = cv2.copyMakeBorder(marker_image(mid, 360), 200, 200, 200, 200, cv2.BORDER_CONSTANT, value=255)
        cv2.imwrite(os.path.join(HERE, f"AR_표식_ID{mid}.png"), img)  # 960 px = 28 mm card at about 870 dpi
    info = {"dictionary": "DICT_4X4_50", "marker_length_mm": MARKER_MM, "card_mm": CARD_MM,
            "frame": "receiver base frame: origin = ring centre, +x = room side (front), +y = from ID 10 to ID 11, +z up; "
                     "the head nods about the y axis through (0, 0, -117.025) and does not move the markers",
            "markers": [{"id": IDS[0], "centre_mm": [face_x, mark_y[0], mark_z], "normal": [1, 0, 0], "up": [0, 0, 1]},
                        {"id": IDS[1], "centre_mm": [face_x, mark_y[1], mark_z], "normal": [1, 0, 0], "up": [0, 0, 1]}],
            "source": "hardware/cad/printed_parts.py (MARK_Y, MARK_Z, PL_X); design values, not measured"}
    with open(os.path.join(HERE, "ar_marker_layout.json"), "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    print("wrote", pdf)


if __name__ == "__main__":
    main()
