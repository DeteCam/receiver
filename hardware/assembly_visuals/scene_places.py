"""Where the screws, cables and cords of the receiver go: points that both the scene (scene_build.py, scene_wires.py) and the
steps (assembly_steps.py) need.  World millimetres at nod 0, from hardware/cad/printed_parts.py."""
import math

import numpy as np

from parts_common import P, XH_Y, Z_ADXL, Z_SHELF, ZP, sp_ports

Z_TOP, Z_RIM = P.Z_TOP, P.Z_RIM
BX, BY = P.BX, P.BY


# ---------------------------------------------------------------- fasteners
def ring_pt(k, r):
    a = 2.0 * math.pi * k / 16
    return r * math.cos(a), r * math.sin(a)


CORNERS = [(sx * P.LID_SX, sy * P.LID_SY) for sx in (-1, 1) for sy in (-1, 1)]
HUB_PTS = [(17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))) for a in P.HUB_SCREW_DEG]
PLUNGERS = [(P.PLUNGER_R * math.cos(math.radians(a)), ZP + P.PLUNGER_R * math.sin(math.radians(a))) for a in P.PLUNGER_DEG]   # BP1, BP2
TRUN_PTS = [(15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))) for a in P.TRUN_SCREW_DEG]
SLEEVE_PTS = [(19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))) for a in (90, 210, 330)]
BUTTRESS_PTS = list(P.BUTTRESS_PTS)
CARRIER_PTS = [tuple(p) for p in P.CARRIER_HOLES]          # 3 mm further to -x
PICO_PTS = [(42.8, 7.0), (54.2, 7.0), (42.8, 54.0), (54.2, 54.0)]
COVER_PTS = P.COVER_PTS
FEET = [tuple(f) for f in P.FEET]
YC_L = (P.TOWER_L_Y0 + P.TOWER_L_Y1) / 2.0
TW = P.TWIST                          # twist of the lock rings (deg)
DECK_HINGE = (0.0, (P.TOWER_L_Y0 - 0.1 + P.GROOVE_Y1) / 2.0, (P.DECK_Z0 + P.DECK_Z1) / 2.0)   # centre of the drop hole in the deck
DECK_SET = ["B2_deck_towers", "S8n_0", "S8n_1"]   # the deck with the nuts already in its left tower
COVER_SET = ["H21_head_cover", "H22_cover_soffit", "H22_cover_soffit_back"]
ADXL_X_ARROW = (P.ADXL_BOARD[1] - 2.2, P.ADXL_BOARD[2] + 10.0, Z_ADXL + 1.7)      # the X arrow printed on the GY-291 (its seller photo)


def fin_axis(k):
    a = np.array(P.place_ring(P.cq.Vertex.makeVertex(60.0, 0, 1.0), k).toTuple())
    b = np.array(P.place_ring(P.cq.Vertex.makeVertex(60.0, 0, 0.0), k).toTuple())
    return (a - b) / np.linalg.norm(a - b)


# ---------------------------------------------------------------- where things stand while the receiver is being put together
LID_HELD = 340.0                            # the lid in the hand over the box while it is put together (D1-D6)
LIFT = 50.0                                # ... and on the four batteries (D7a-D11), with the SP16T shelf under it from D7c on
HEAD_FRONT = (150.0, P.PL_Z0 - 10.0 - P.Z_BOT)  # F1-F3: head offset (x, z) when it stands on the table in front of the base
                                           # (box bottom on the table, its wall-side face 0.7 mm from the front face of the base)
OUT_END = np.array([0.0, -86.5, ZP - 11.0])     # the 6 wires leave the hollow trunnion downward through the slot in its underside,
                                           # inside the bearing (printed_parts.WIRE_SLOT_Y), straight into the tower groove


# ---------------------------------------------------------------- the signal wires and the antenna cables
SP_CTRL = {1: (2, "L"), 2: (4, "R"), 3: (3, "R"), 4: (3, "L"), 5: (2, "R"), 6: (4, "L"), 7: (5, "R"), 8: (5, "L"), 9: (6, "R")}
XH_PIN = {"pw_xh": XH_Y - 1.25, "pw_xhg": XH_Y + 1.25}     # + is the pin next to the letters "+5V" on the board, on the side of RF1 to RF4
YS, G = -11.25, (-45.0, -11.25)               # spine line and the bundle (as in hardware/cad/printed_parts.py)
BUNDLE_HOLE, BUNDLE_RING = P.BUNDLE, P.BUNDLE_RING     # bundle hole in the lid and the centre strip, and in the two ring plates
PMAP = [2, 6, 3, 12, 4, 9, 5, 13, 10, 15, 7, 11, 0, 14, 1, 8]     # element -> port index (simulation/results/cable_length_budget_XT40W40.txt)
PORT_NAME = [f"B{i + 1}" for i in range(8)] + ["R1", "L1", "R2", "L2", "R3", "L3", "R4", "L4"]   # hardware/배선표.md section 6
SWEEP = ["R4", "R3", "R2", "R1"] + [f"B{i + 1}" for i in range(8)] + ["L1", "L2", "L3", "L4"]   # around the shelf, -y side first


def spine_x(k):
    """Where the cable of element k meets the spine (x, mm)."""
    x, y = ring_pt(k, 54.0)
    return float(np.clip(5.625 * round((x - abs(y - YS)) / 5.625), -45.0, 45.0))


def port_tip(k):
    """The U.FL end of the adapter on the port of element k (world, shelf in place)."""
    p, d = sp_ports()[PMAP[k]]
    return np.array([p[0], p[1], Z_SHELF + 0.8]) + (P.SMA_UFL[1] + 0.5) * np.array([d[0], d[1], 0.0])


# ---------------------------------------------------------------- the cord of the bias spring
CORD_W = 0.45                     # drawn radius of the cord (the 0.33 mm line itself would not show)
WRAP = (P.DRUM_ARC[0] - 3.0, 180.0 + P.NOD_MAX)   # cord on the drum (drum angles): from the knot, just outside the 112 deg face of
                                                   # the end block, to the tangent point, which is at 180 + nod (deg)


# ... laid back to be tied (G1b): from the gap between the box and the tower over the rear edge, 20 deg up; the lower mark on it
CORD_BACK_FOOT = np.array([-P.CORD_R - 1.0, P.PUL_Y, P.DECK_Z1 + 3.0])
CORD_BACK = CORD_BACK_FOOT + (P.TOWER_R_TOP - 13.0 - CORD_BACK_FOOT[2]) * np.array([-math.cos(math.radians(20.0)), 0.0, math.sin(math.radians(20.0))])


def cord_below(deg=-P.NOD_MAX):
    """The bias cord from the near hook of the spring round pulley 2 and pulley 1 to the right side of pulley 1 (world, the
    hook at nod deg), from printed_parts.cord_path() read backwards."""
    segs = dict(P.cord_path(deg))
    out = []
    for name in ("run -y", "pulley 2", "run -x", "pulley 1"):
        for q in segs[name][::-1]:
            if not out or np.linalg.norm(np.subtract(q, out[-1])) > 1e-6:
                out.append(tuple(q))
    return out
