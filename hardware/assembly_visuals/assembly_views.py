"""The cameras of the assembly video: fit_view() finds the distance at which given points fill the frame above the caption."""
import math

import numpy as np

from parts_common import P
from scene_places import BX, LID_HELD, LIFT, Z_RIM, Z_TOP
from scene_style import H, W


def cam(focal, az, el, dist):
    f = np.asarray(focal, float)
    a, e = math.radians(az), math.radians(el)
    return (f + dist * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)]), f)


def corners(lo, hi):
    """The eight corners of a box (points for fit_view)."""
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def ring(centre, r, z0, z1, n=12):
    """Points on two circles round a vertical axis: what a camera that turns round that axis has to keep in the picture."""
    return [(centre[0] + r * math.cos(2 * math.pi * i / n), centre[1] + r * math.sin(2 * math.pi * i / n), z) for i in range(n) for z in (z0, z1)]


def fit_view(pts, az, el, rect=(40, 92, 1240, 585)):
    """A view from the direction (az, el) that shows the points as large as they fit inside a rectangle of the picture
    (pixels: left, top, right, bottom = the part that the title, the lists on the right and the caption leave free).
    The same pinhole camera as set_cam: view angle 30 degrees, up = +z, the focal point in the middle of the picture."""
    pts = np.asarray(pts, float)
    a, e = math.radians(az), math.radians(el)
    u = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])     # focal point -> camera
    right = np.array([-math.sin(a), math.cos(a), 0.0])
    up = np.array([-math.sin(e) * math.cos(a), -math.sin(e) * math.sin(a), math.cos(e)])
    k = (H / 2.0) / math.tan(math.radians(15.0))
    foc, dist = (pts.min(0) + pts.max(0)) / 2.0, 1000.0
    for _ in range(40):
        v = pts - foc
        depth = dist - v @ u
        px, py = W / 2.0 + k * (v @ right) / depth, H / 2.0 - k * (v @ up) / depth
        foc = foc + ((px.min() + px.max()) / 2.0 - (rect[0] + rect[2]) / 2.0) * dist / k * right \
            - ((py.min() + py.max()) / 2.0 - (rect[1] + rect[3]) / 2.0) * dist / k * up
        dist *= max((px.max() - px.min()) / (rect[2] - rect[0]), (py.max() - py.min()) / (rect[3] - rect[1])) ** 0.7
    return (foc + dist * u, foc)


# the finished receiver without the wall parts (bounds of the drawn parts, read from the scene) and the table of the C14 test
RX_LO, RX_HI = (-80.0, -96.0, -250.0), (86.0, 146.0, 62.0)
TEST_BANK = ((-35.0, -250.0, P.Z_BOT), (35.0, -141.0, P.Z_BOT + 28.0))      # the power bank beside the left (hollow) axle, on the table

V_TITLE = fit_view(corners(RX_LO, RX_HI), 30, 14)                           # the first picture: the whole receiver above the caption
V_NOD = fit_view(corners((-125.0, RX_LO[1], RX_LO[2]), (125.0, RX_HI[1], RX_HI[2])), 8, 12, (40, 92, 1240, 552))   # G1a, G2+G3: the base too
V_DONE = fit_view(ring((3.0, 25.0), 147.0, RX_LO[2], RX_HI[2]), 32, 20, (40, 92, 1240, 552))                    # 완성: all of it, all the way round
V_TEST = fit_view(corners(*TEST_BANK) + corners((-BX - 3.0, -94.0, P.Z_BOT), (BX + 3.0, 100.0, Z_TOP + 4.0)), 10, 45,
                  (40, 92, 935, 490))                                       # C14: power bank, PD trigger and the open box in one picture
V_FIN1 = fit_view(corners((-86.0, -31.0, -1.0), (-30.0, 24.0, 6.0)), -90, 74, (60, 110, 900, 570))      # A3: one fin on the table, seen from above
V_FINS = fit_view(corners((-84.0, -38.0, -1.0), (71.0, 35.0, 6.0)), -90, 74, (30, 92, 1250, 545))       # B1: one fin of each kind on the table
V_TAGS = fit_view(ring((0.0, 0.0), 180.0, -46.0, 46.0), 0, 62)                    # B6: a plate with its loose cables, the bundle hole at the far side
V_RINGNUT = cam((6.0, 0.0, 4.0), 22, -13, 350)                 # B2: from a little below the plate: the slots of the bosses, the ring and the screws
V_RING5 = cam((6.0, 0.0, -78.0), 28, 20, 400)                  # B5: the lower plate alone, the screws under it over the caption
V_BOX = cam((0, -5, -132), 205, 68, 440)
V_NUTS = fit_view(corners((-BX, -P.BY, P.Z_BOT - 10.0), (BX + 40.0, P.BY, Z_RIM)), 205, 60, (40, 92, 1240, 540))   # C1a: the box over the caption
V_HOLD = cam((0.0, 0.0, -140.0), 212, 9, 560)                  # C1b: the back wall with its slots and the arrows under the floor
V_BOXLOW = cam((5, 5, -128), 205, 60, 330)
V_CARDLOW = cam((-30.0, -46.0, P.FLOOR + 56.0), 215, -42, 285)                 # C2a: the CM4 board from below, with the AX210 on it
V_BOARDFRONT = cam((24.0, -46.0, P.FLOOR + 63.0), -32, 34, 250)                # C2b, C2c: from the room side, the LAN jack in front; the microSD comes out at the far edge (USB-C)
V_BOARDBACK = cam((-8.0, -52.0, P.FLOOR + 62.0), 222, 38, 360)                 # C3a: from the back, both pigtails in front
V_BOARDIN = cam((-46.0, -48.0, P.FLOOR + 24.0), 205, 58, 380)                  # C3b: into the box from the back, over the slots of the pigtails
V_PICO = cam((42, 40, -132), 205, 64, 250)
V_TMC = cam((56, 44, -126), 205, 60, 290)                                     # C5, C6: a little further back, the wires stand up from the driver
V_WAGO = fit_view(corners((-66.0, -14.0, P.FLOOR), (36.0, 76.0, P.FLOOR + 26.0)), 25, 62, (335, 92, 1240, 585))       # from the room side
# C8b and C9 between the card with the parts of the step and the list of wires (WIRE_WIN moves them 192 to the left in the film):
V_DUPONT = fit_view(corners((4.0, -22.0, P.FLOOR), (62.0, 76.0, P.FLOOR + 27.0)), 205, 62, (565, 140, 1036, 585))  # Pico, driver, sensor
V_POWER = fit_view(corners((-66.0, -34.0, P.FLOOR), (62.0, 78.0, P.FLOOR + 24.0)), -90, 60, (445, 126, 1034, 585))
#         from the left wall side, the WAGO row across the picture
V_SPUP = cam((-6, 0, -44), 205, 50, 330)                       # C10a: the shelf held 70 mm above the box
V_SP10 = cam((-13, 0, -114), 205, 58, 340)                   # C10b: 40 px higher, so that the catch lip by the wall is over the caption
V_HUBF = cam((10, 86, -114), 14, 26, 185)                       # hub from the front, right and above (S2 from above, S2b from the front)
V_CAP = cam((0, -86, -98), -75, 15, 300)                        # F5: the left axle with the bearing cap in hand over it
V_LID = cam((0, -10, -15), 30, 24, 560)
V_LIDUP = cam((0, -10, LID_HELD - 85.0), 30, 24, 560)              # D2, D6: the lid in hand over the box, which is out of the picture
V_RAILS = fit_view(corners((-P.LID_SX, -P.LID_SY, Z_TOP + LID_HELD - 4.0), (P.LID_SX, P.LID_SY, 42.0 + LID_HELD)), 30, 24, (40, 92, 935, 540))
#          D4: ... with the rails up to their upper ends, over the caption
V_LIDTOP = fit_view(corners((-P.LID_SX, -P.LID_SY, Z_TOP + LIFT), (P.LID_SX, P.LID_SY, Z_TOP + LIFT)) + ring((0.0, 0.0), 70.0, 15.0 + LIFT, 62.0 + LIFT),
                    30, 24)
#          D9: the lifted lid up to the fins of the upper plate and the screws above it
V_NODC = fit_view(corners((-135.0, RX_LO[1], RX_LO[2]), (135.0, RX_HI[1], RX_HI[2])), 26, 14, (40, 92, 1240, 552))   # G6, G7: with the cover on
V_HOT = cam((0.0, -2.0, -122.0), -16, 16, 400)                              # G8: into the box, its walls half gone
V_COVER = fit_view(corners((-74.5, -79.2, Z_TOP - 26.0), (74.5, 79.2, 61.2)), 30, 24, (40, 92, 1240, 560))
#          G5: the head cover (bounds read from the scene) and the top of the box, so that the lid corners with N1 are over the caption
V_TOPC = cam((-20, -10, 15), 25, 52, 390)
V_TOPC2 = cam((-20, -10, 95), 20, 60, 380)
V_TRAY = fit_view(corners((-80.0, -94.0, P.PL_Z0 - 12.0), (82.0, 143.5, P.PL_Z0 + 37.5)), 35, 42, (40, 92, 940, 585))
#          E1: the whole tray and the feet under it, left of the card of the parts
V_DECKON = fit_view(corners((-80.0, -94.0, P.PL_Z0), (82.0, 143.5, -93.6)), 35, 42)
#          E7: the tray with the deck and its towers laid on it
V_BASEL = fit_view(corners((-45.0, -155.6, P.PL_Z0), (45.0, 29.4, P.PL_Z0 + 45.0)), -40, 30, (40, 100, 1240, 545))
#          F10: the power bank in its place, the way in and the door taken off, all over the caption
V_BASER = cam((0, 110, -150), 50, 26, 460)
V_DRIVEIN = fit_view(corners((-21.2, 79.5, -202.8), (21.2, 277.4, -96.8)) + [(-P.CORD_R, P.PUL_Y, -172.0)], 50, 26, (240, 92, 1240, 488))
#          F7: the gearbox and the motor from where they start (140 mm out) to their place, over the legend of the wire colours
#          (the rectangle starts at x 240 because the head box and the base, which are not among the points, go on to the left)
V_WEIGHT = cam((36.0, 104.0, P.ZP - 34.0), 28, 16, 460)          # C0: the gearbox with the weight on its shaft
V_STRIP = fit_view(corners((40.0, -116.0, P.PL_Z0), (84.0, 46.0, P.PL_Z0 + 38.0)), 194, 56, (40, 100, 930, 520))
#          E2: the front strip from behind, over the wall of the bay: the PD trigger, P1 and its two WAGOs
V_SWITCH = fit_view(corners((44.0, -72.0, P.PL_Z0), (112.0, 122.0, P.PL_Z0 + 40.0)), 186, 58, (40, 100, 1240, 500))
#          E3: ... with the switch before the front wall and in it
V_STRIPTOP = fit_view(corners((4.0, -100.0, P.PL_Z0), (84.0, 138.0, P.PL_Z0 + 38.0)), 172, 72, (40, 100, 930, 500))
#          F2: the front strip almost from above (the head stands before it), so that the PD trigger is not hidden by the wall of the bay
V_METER = fit_view(corners((-36.0, -224.0, P.PL_Z0), (70.0, -113.0, P.PL_Z0 + 28.0)) + corners((30.0, -94.0, P.PL_Z0), (84.0, 122.0, P.PL_Z0 + 38.0)),
                   178, 72, (40, 130, 930, 520))
#          F3a: ... with the power bank before the door
V_CLOSE = fit_view(corners((-80.0, -94.0, P.PL_Z0), (82.0, 143.5, P.DECK_Z1)) + [(-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP + 12.0)], 160, 60, (40, 92, 1240, 540))
#          F3b: the whole deck with its six S6 and the clip on the tower
V_FRONT = cam((0, 25, -88), 8, 12, 880)
_WALL, _YC = P.WALL_X - P.CUP_POST_H, (P.PL_Y0 + P.PL_Y1) / 2.0        # H1 to H4: the face of the wall, the middle of the bracket
CUP_Z = (-140.0 - P.BASE_DROP - P.BASE_DEEPER, -250.0 - P.BASE_DROP - P.BASE_DEEPER)     # the bolts of its two suction cups
V_CUPS = fit_view(corners((_WALL - 46.0, _YC - 34.0, CUP_Z[1] - 65.0), (_WALL + 66.0, _YC + 55.0, CUP_Z[0] + 65.0)), 62, -10, (330, 92, 930, 545))
#          H1: from the front, the right and below, past the edge of the bracket: the cups behind it, the bolts and the levers
V_STICK = fit_view(corners((_WALL, _YC - 60.0, CUP_Z[1] - 65.0), (_WALL + 100.0, _YC + 60.0, CUP_Z[0] + 65.0)), 58, 3, (40, 92, 930, 560))
V_CORD = fit_view(corners((_WALL, _YC - 130.0, CUP_Z[1] - 60.0), (69.0, _YC + 130.0, 125.0)), 34, 10, (40, 92, 1240, 560))
V_WALL = fit_view(corners((_WALL, RX_LO[1], CUP_Z[1] - 60.0), (RX_HI[0], RX_HI[1], 125.0)), 38, 10, (40, 92, 1240, 540))
V_PRINT = cam((210, 150, 0), 30, 55, 900)
V_RINGLOW = cam((20, 0, 14), 25, -32, 330)                   # twist ring seen from below
V_LIDLOW = cam((0, 0, LID_HELD - 102.0), 30, -28, 440)       # D5: the underside of the lid in hand
V_LEGS = cam((-2.0, -14.0, Z_TOP + LID_HELD + 26.0), -122, 22, 400)
#          D3: from the left behind, over the lid: the key at the back of each foot, its slot in the lid, and the driver that comes from below
V_LIDUNDER = fit_view(corners((-30.0, -50.0, Z_TOP + LID_HELD - 12.0), (BX + 46.0, 50.0, Z_TOP + LID_HELD - 3.0)), 12, -36, (40, 110, 930, 480))
#          D1: from below, along the gap between the two splitters, where the clip goes through the foot of the column
V_MARK = cam((65, 12, -218), 0, 8, 340)                       # front face of the base, AR marker cards
