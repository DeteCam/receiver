"""Colours and the Korean font shared by the figures of this folder (power overview, wiring overview, simulation plots)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

BLUE, ORANGE, AQUA, INK, SUB = "#257de0", "#f47230", "#00b894", "#191919", "#666666"
RAIL = {15: ORANGE, 5: BLUE, 3.3: AQUA}        # colour of a supply line by its voltage
KOREAN_FONTS = ("Noto Sans CJK KR", "Noto Sans CJK JP", "Noto Sans KR", "NanumGothic", "Malgun Gothic", "AppleGothic")


def use_korean_font():
    installed = {f.name for f in font_manager.fontManager.ttflist}
    for name in KOREAN_FONTS:
        if name in installed:
            plt.rcParams["font.family"] = name
            plt.rcParams["axes.unicode_minus"] = False
            return
    raise SystemExit("no Korean font found (install fonts-noto-cjk)")
