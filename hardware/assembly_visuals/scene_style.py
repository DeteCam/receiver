"""Sizes of the pictures and colours of everything that is drawn in the assembly pictures: printed parts, wires and marks.
The colours of the bought parts are in parts_common.py, how a surface shines is in studio.py (LOOKS)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
W, H, FPS = 1280, 720, 30                  # the layout: the places and sizes of all words on a picture are given for 1280 x 720
SCALE = 1.5                                # the pictures are this much larger than the layout: 1920 x 1080
DRAW_FPS = 15                              # pictures drawn for a second of film; each is shown twice in the film of 30 per second
FONT_R = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_B = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
SKY = ((0.90, 0.92, 0.95), (0.74, 0.78, 0.84))         # background of the pictures: below, above

# two filaments, matt blue and cloud white.  One plate of the slicer has one colour (hardware/cad/print/README.md), so the
# colour goes with the plate: 01, 02, 07, 09 and 11 are blue, all others white
BLUE_PLA = (0.16, 0.33, 0.62)
WHITE_PLA = (0.87, 0.87, 0.85)      # white PLA; a lighter value loses the edges of the parts in the light of studio.py
BLUE_PARTS = {"B1", "B2", "B3", "B4", "B5", "B6", "B8", "H4", "H5", "H6", "H7", "H11", "H23", "T1", "W1"}


def pla(name):
    """Colour of a printed part (its name starts with its number: H1_box_tray)."""
    return BLUE_PLA if name.split("_")[0] in BLUE_PARTS else WHITE_PLA


STEEL = (0.72, 0.73, 0.74)
NYLON = (0.95, 0.95, 0.92)
TIE = (0.94, 0.94, 0.92)                   # nylon cable ties
CORD = (0.45, 0.85, 0.15)                  # PE braided line #4 of the bias (drawn bright green, real colour varies)
MARK = (0.08, 0.10, 0.45)                  # pen marks on the cord (G1b)
PEG = (0.86, 0.22, 0.20)                   # a clothes peg that holds the cord end until it is tied (E8-G1)
WALL = (0.90, 0.91, 0.93)                  # white glazed tiles ...
GROUT = (0.62, 0.63, 0.65)                 # ... and the joints between them
GUIDE = (0.93, 0.22, 0.52)                 # marks that show where the cables run (not real parts)
WIRE = {"red": (0.80, 0.09, 0.08), "black": (0.06, 0.06, 0.065), "orange": (0.98, 0.50, 0.05), "yellow": (0.93, 0.76, 0.08),
        "green": (0.08, 0.56, 0.22), "blue": (0.12, 0.32, 0.80), "white": (0.93, 0.93, 0.92), "purple": (0.50, 0.22, 0.68),
        "grey": (0.52, 0.52, 0.55), "brown": (0.46, 0.27, 0.13),
        "coax": (0.045, 0.045, 0.05),      # 1.13 mm antenna cables and the pigtails: black
        "rg316": (0.74, 0.52, 0.44)}       # the SMA jumpers J1..J4: the brown-pink FEP jacket of RG316 (seller photo)
WIRE_DIM = (0.80, 0.81, 0.84)              # wires already plugged are mixed with this (30 %) while another one is being plugged
WIRE_DIM_F = 0.3
HOUSING = (0.07, 0.07, 0.075)              # Dupont housings
COPPER = (0.85, 0.55, 0.33)
CREAM = (0.93, 0.89, 0.78)                 # JST XH and PH housings
