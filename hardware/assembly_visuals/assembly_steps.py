"""The steps of the assembly video: their Korean titles and captions, what moves when (ops), the labels and the view."""
import math

import numpy as np

from assembly_views import (CUP_Z, V_BASEL, V_BASER, V_BOARDBACK, V_BOARDFRONT, V_BOARDIN, V_BOX, V_CAP, V_CARDLOW, V_CLOSE, V_CORD, V_COVER,
                            V_CUPS, V_DECKON, V_DONE, V_DRIVEIN, V_DUPONT, V_FIN1, V_FINS, V_FRONT, V_HOLD, V_HOT,
                            V_HUBF, V_LEGS, V_LID, V_LIDLOW, V_LIDTOP, V_LIDUNDER, V_LIDUP, V_MARK, V_METER, V_NOD,
                            V_NODC, V_NUTS, V_PICO, V_POWER, V_PRINT, V_RAILS, V_RING5,
                            V_RINGLOW, V_RINGNUT, V_SP10, V_SPUP, V_STICK, V_STRIP, V_STRIPTOP, V_SWITCH, V_TAGS, V_TEST, V_TITLE, V_TMC, V_TRAY,
                            V_WAGO, V_WALL, V_WEIGHT, cam)
from care_notes import CARE
from fin_table import ALL as FIN_TABLE, WRONG
from parts_common import (CM4, CX0, CX1, CY0, CY1, FLOOR, P, SINK_AT, SINK_TOP, XH_D, XH_H, XH_IN, XH_Y, ZP, Z_ADXL, Z_CARRIER, Z_CM4,
                          Z_CTOP, Z_SHELF, hdr40_pin, pico_pin, sp_pin, sp_ports)
from parts_power import PD_SCREWS, U2_AXIS, wago_port
from power_cable import DOOR_PORT, JOIN, SWITCH_OUT
from scene_places import (ADXL_X_ARROW, CORD_BACK, CORNERS, COVER_PTS, DECK_SET, G, HEAD_FRONT, HUB_PTS, LID_HELD, LIFT, PLUNGERS, PMAP,
                          PORT_NAME, SWEEP, TW, WRAP, YC_L, YS, Z_RIM, Z_TOP, fin_axis, port_tip, ring_pt, spine_x)
from scene_props import CELL_AT, THREAD_Y, tag_at
from scene_wires import BOARD_FWD, LOOSE_X0, LOOSE_Y0, PIG_ASIDE


def S(code, title, text, dur, view, parts=None, ops=(), labels=(), note=None):
    return dict(code=code, title=title, text=text, dur=dur, view=view, parts=parts or [], ops=list(ops), labels=list(labels), note=note)


def out_end_pt():
    """Where the 6 wires leave the hollow trunnion (the slot in its underside, inside the bearing), as drawn in build()."""
    return (0.0, -86.5, ZP - 11.0)


def screws(prefix, n, t0, t1):
    """Ops for screws prefix_0..prefix_{n-1}, one after another between t0 and t1 (seconds), with their nuts first."""
    ops = []
    dt = (t1 - t0) / max(1, n)
    for i in range(n):
        ops.append(("screw", f"{prefix}_{i}", t0 + i * dt, t0 + (i + 0.9) * dt))
    return ops


def nuts(prefix, n, t0, t1, off=(0, 0, 0)):
    ops = []
    dt = (t1 - t0) / max(1, n)
    for i in range(n):
        ops.append(("fly", f"{prefix}_{i}", off, t0 + i * dt, t0 + (i + 0.9) * dt))
    return ops


def at_deg(a, r):
    """The point (x, y) at the angle a (degrees, 0 = front) and the distance r from the axis of the rings."""
    return r * math.cos(math.radians(a)), r * math.sin(math.radians(a))


def boss_nuts(prefix, tier, t0, t1):
    """The nuts of N5 go into the slots of the bosses from outside, toward the axis of the ring (B2, B5)."""
    dt = (t1 - t0) / 3.0
    return [("fly", f"{prefix}_{i}", (40.0 * math.cos(math.radians(a)), 40.0 * math.sin(math.radians(a)), 0.0), t0 + i * dt, t0 + (i + 0.9) * dt)
            for i, a in enumerate(P.BOSS_A[tier])]


def grow(names, t0, t1):
    dt = (t1 - t0) / max(1, len(names))
    return [("grow", n, t0 + i * dt, t0 + (i + 0.95) * dt) for i, n in enumerate(names)]


def one_by_one(names, t0, each=1.5, back=False):
    """Wires that go in one after another, each with time to look at it: a list in names = the leads of one plug, together."""
    return [("grow_back" if back else "grow", n, t0 + each * i, t0 + each * i + 0.85)
            for i, g in enumerate(names) for n in ([g] if isinstance(g, str) else g)]


def grow_back(names, t0, t1):
    """Wires that sit on their last end already (plugged on the desk) go back to their first one, one after another."""
    dt = (t1 - t0) / max(1, len(names))
    return [("grow_back", n, t0 + i * dt, t0 + (i + 0.95) * dt) for i, n in enumerate(names)]


def from_park(ops):
    """... and the shape in which each of these wires stood up out of the way until then goes (C8b, C9)."""
    return [("hide_at", [op[1] + "_park"], op[2]) for op in ops] + ops


BP3_IN = 1.0 + 0.8 / P.PLUNGER_L        # F5: BP3 goes one turn (0.8 mm) further than its last place, until its ball is pushed in
BP3_BITE = 0.77                          # F5: on the desk it is only started in its nut, so that the ball stays off the axle
HUB_OUT, CAP_UP = (0.0, 100.0, 0.0), (0.0, 0.0, 55.0)                   # C11a, F5: the hub and the bearing cap in hand
READ = 17.0                # letters of a caption read in a second: a step stays at least that long


def review(t0, sec=4.5, shell="H1_box_tray"):
    """The end of a wiring step: the box turns translucent and the camera goes once round it, so that every wire of
    the step is seen from all sides."""
    return [("opacity_at", shell, 0.35, t0), ("review", t0, t0 + sec), ("opacity_at", shell, 1.0, t0 + sec)]


FINS = [f"H10_fin_{k:02d}" for k in range(17)]
FILMS = [f"film_{k:02d}" for k in range(17)]
UFL = [f"ufl_{k:02d}" for k in range(17)]
UFL_LO = [f"ufl_{k:02d}" for k in range(1, 16, 2)]
UFL_UP = [f"ufl_{k:02d}" for k in range(0, 16, 2)]
FINS_LO = [f"H10_fin_{k:02d}" for k in range(1, 16, 2)]
FINS_UP = [f"H10_fin_{k:02d}" for k in range(0, 16, 2)]
FILMS_LO = [f"film_{k:02d}" for k in range(1, 16, 2)]
FILMS_UP = [f"film_{k:02d}" for k in range(0, 16, 2)]
POSTS_LO = [f"H13a_post_{i}" for i in (1, 2, 3)]                        # the lower halves of the posts, screwed to the lid (D3) ...
POSTS_UP = [f"H13b_post_{i}" for i in (1, 2, 3)]                        # ... and the upper ones, put through the lower ring plate (D6)
FOOT_NUTS, HEAD_NUTS = [f"N4fn_{i}" for i in range(3)] + [f"N11n_{i}" for i in range(3)], [f"N4hn_{i}" for i in range(3)]
# what a step takes in hand by its words while its picture shows an example or nothing: a fin and its film first, then the
# rest of them (the picture has three that lie flat), the motor that is tested on the desk, the wires on the four motor
# WAGOs, what the first power test needs, the nuts of the upper posts
DESK = {"A3": ["H10_fin_00", "film_00"], "B1": [f"H10_fin_{k:02d}" for k in range(17)] + FILMS,
        "C0": ["motor", "gearbox"], "C7": [f"xp4_{i}" for i in range(4)] + [f"xmot{i}" for i in range(4)],
        "C14": ["test_pd", "test_p1"] + [f"xmot{i}" for i in range(4)], "D3": POSTS_UP + HEAD_NUTS}
PLATES = ["H9_plate_upper", "H16_plate_lower", "H15_centre_strip"]
RINGS = ["H17_lock_ring_upper", "H18_lock_ring_lower"]
N5U = [f"N5u_{i}" for i in range(3)]
N5L = [f"N5l_{i}" for i in range(3)]
UP_SET = ["H9_plate_upper", "H17_lock_ring_upper"] + FINS_UP + FILMS_UP + N5U + [f"N5un_{i}" for i in range(3)]
LO_SET = ["H16_plate_lower", "H18_lock_ring_lower"] + FINS_LO + FILMS_LO + N5L + [f"N5ln_{i}" for i in range(3)]
SPW = [f"dup_sp{c}" for c in range(1, 10)] + ["dup_spgnd"]
SPW_ROWS = [f"dup_sp{c}" for c in (1, 5, 4, 3, 6, 2, 8, 7, 9)] + ["dup_spgnd"]      # row by row on the switch's header, left then right
BOX_IN = ["carrier", "hdr40_pins", "microsd", "cm4", "heatsink", "ax210", "pigtails", "pico", "pico_pins", "tmc", "tmc_pins", "adxl",
          "adxl_pins", "buck", "wago_A", "wago_B", "wago_C", "wago_D", "cap"]
BOARD_SET = ["carrier", "hdr40_pins", "ax210", "pigtails", "microsd", "cm4", "heatsink"]   # C2: the CM4 board with what sits on it ...
BOARD_RIDERS = ["usb_plug_a", "usbc_plug", "pw_usbc_park", "pw_usbcg_park"]                 # C3a: ... U1 and U2 in it ...
PIG_B_WAYS = ["pigtails_out", "pigtails_on", "pigtails_fwd_on", "pigtails_mid_on"]
PIG_B_SET = PIG_B_WAYS + ["pig_sma_b", "att2", "jplug_j4b", "jumper4_park"]  # ... and the ends of the pigtails: B first (C3b) ...
PIG_A_SET = ["pigtails_lo", "pig_sma", "jplug_j1b", "jumper1_park"]                         # ... then A
BOARD_ENDS = BOARD_RIDERS + PIG_B_SET[4:] + PIG_A_SET[1:]
PIG_LOOSE = ["pigtails_park", "pigtails_out", "pigtails_lo"]            # the bending coax with its plugs, for the item "pigtails" (C3b)
BOARD_UP = 62.0                                                         # C2, C3a: the board in hand over the table
BOARD_HOLD = 43.5                                                       # C3b: ... over its posts; the pigtails do not reach their slots from higher
BOX_BARE = ["H1_box_tray", "S14n"] + [f"N1n_{i}" for i in range(4)] + [f"S1n_{i}" for i in range(4)] + [f"N9n_{i}" for i in range(2)] \
    + [f"S4n_{i}" for i in range(4)] + [f"S15n_{i}" for i in range(2)]  # C1: the box, out of the picture while the board is on the table
TMC_WIRES = [n + "_park" for n in ("dup_en", "dup_step", "dup_dir", "dup_tgnd", "dup_3v3", "pw_vm", "pw_vmg")]    # on the TMC2209 from C5 on
XMOT = [f"xmot{i}" for i in range(4)]                                   # D19..D22 from the TMC2209 to the WAGO 221-412 (from C14 on)
XMOT_LOOSE = [n + "_loose" for n in XMOT]                               # ... while their free ends lie beside the TMC2209 (C7 to C14)
XP4 = [f"xp4_{i}" for i in range(4)]                                    # the motor cable from the WAGO 221-412 through the left axle
MOTOR_WAGOS = ["mwago_2B", "mwago_2A", "mwago_1B", "mwago_1A"]
BWIRES = ["b9v", "bgnd", "bmot0", "bmot1", "bmot2", "bmot3"]            # the 6 wires from the head: their parts in the tower groove (F4)
BW_LO = [n + "_lo" for n in BWIRES]                                     # ... from the head on the table to the deck's drop hole (F1-F3)
BW_DROP = [n + "_drop" for n in BWIRES]                                 # ... through the drop hole into the front strip (F1)
BW_TAIL = [n + "_tail" for n in BWIRES]                                 # ... along the front strip (F2)
BW_END = [f"bmot{i}_end" for i in range(4)]                             # the motor cable's last part, to the motor (F6)
PLUG_AT = 45.0                                                          # so far out of its place the motor is held while its plug goes in (F6)
SWIRES = ["bsw_a", "bsw_b"]                                             # the switch's own two leads, to WAGO E and WAGO F (E3)
SWITCH = ["pswitch", "pswitch_tabs"]
SWITCH_DESK = [n + "_out" for n in SWIRES]                              # ... still joined as on the desk (E2, E3)
SWITCH_FREE = [n + "_park" for n in SWIRES]                             # ... pulled out of the WAGOs, on the way through the hole
PICO_UP = 55.0                                                          # C4: the Pico in hand above its posts
DECK_UP = 90.0                                                          # E5-F1: the deck in hand above the tray
DECK_TURN = 100.0          # F2, F3: the deck stands up on its left end, turned about the line through the hole (x axis) by this much
DECK_LEAN = 5.0            # ... and stands this much higher there: its rim leans on the end wall of the tray, not in it
DRIVE = ["gearbox", "dshaft", "motor", "motor_caps"]
TAGS_UP = [f"prop_tag_{k:02d}" for k in range(0, 16, 2)]                # B6: the number tags on the loose cables of the upper plate ...
TAGS_LO = [f"prop_tag_{k:02d}" for k in range(1, 16, 2)]                # ... and of the lower one
LID_SET = ["H2_box_lid", "H7_column", "H25_column_clip", "H11_column_sleeve", "H8_rail_1", "H8_rail_2", "H12_rail_buttress"] + POSTS_LO \
    + [f"N2_{i}" for i in range(5)] + [f"N2n_{i}" for i in range(5)] + [f"N4f_{i}" for i in range(3)] + FOOT_NUTS \
    + ["wilk1", "wilk2", "wilk1_adp", "jplugs"]
SPG = ["H3_sp16t_bridge", "sp16t", "sp16t_sma", "sp_pins", "adapters", "att1", "jplug_j3a"]      # the SP16T shelf with what sits on it
SHELF_UP = 70.0                                                         # C10: the shelf in hand above the box
THREADS = ["prop_thread_0", "prop_thread_1"]                            # they pull the shelf up to the lid (D7c)
CELLS = [f"prop_cell_{i}" for i in range(4)]                            # the batteries the lid stands on (D7a to D12)
LID_PLUGS = ["jplug_j1a", "jplug_j3b", "jplug_j4a"]                     # the ends of J1, J3 and J4 on the splitters (from D7a on)
SPW_ALL = SPW + ["pw_xh", "pw_xhg"]                                                  # wires from the box up to the shelf
# wires whose one end rides on a lifted part: name -> (the part, True if the moving end is the wire's last point)
STRETCH = {**{n: ("sp16t", True) for n in SPW_ALL}, "jumper1": ("H2_box_lid", False), "jumper4": ("H2_box_lid", False),
           "jumper3": ("H2_box_lid", True), **{n: ("H3_sp16t_bridge", True) for n in THREADS},
           **{n: ("B2_deck_towers", True) for n in BW_LO}, **{n: ("B2_deck_towers", False) for n in BW_DROP},
           "pigtails_lo": ("carrier", True), "pigtails_out": ("carrier", True), "pigtails_on": ("carrier", True),
           "pigtails_fwd_on": ("carrier", True), "pigtails_mid_on": ("carrier", True), "usb_pico": ("carrier", False),
           "usb_pico_fwd_on": ("carrier", False), "usb_pico_end": ("usb_plug_micro", True),
           "spring": ("@nod", True), "cord_tied": ("@nod", True),     # they follow the nod once the cord is tied
           **{f"bmot{i}_end": ("@drive", True) for i in range(4)}}          # the motor cable follows the motor (F6, F7)
WALL_YC = (P.PL_Y0 + P.PL_Y1) / 2.0                                     # H1 to H4: the middle of the wall bracket ...
CUP_LEVERS = ["cup_lever_0", "cup_lever_1"]                             # ... the levers of its suction cups (0 = the upper one)
ON_BRACKET = ["W1_wall_bracket", "cup_0", "cup_1"] + CUP_LEVERS + ["S10_0", "S10_1"]
# G8: what stands before the boards
SEE_IN = ["H1_box_tray", "H2_box_lid", "H21_head_cover", "H22_cover_soffit", "H24_window_cover"]
GUIDES_LO = ["guide_spine_lo", "guide_hole_lo", "guide_hole_lid", "guide_drop_lo"]
GUIDES_UP = ["guide_spine_up", "guide_hole_up", "guide_hole_mid", "guide_hole_lo", "guide_hole_lid", "guide_drop_lo", "guide_drop_up"]
SPINE_LAB = "케이블이 모여 함께 가는 줄 (선끼리 잇는 곳 아님)"


def lifted(p, h=LIFT):
    return np.asarray(p, float) + [0.0, 0.0, h]


FRONT = ("앞(방 쪽)", lifted((P.BX + 44.0, 0.0, Z_TOP + 1.5), LID_HELD), dict(t0=1.2, side="left"))      # D1 to D5: the blue arrow at the lid


def tier_cables(k0):
    """Elements of one tier (k0 = 1 lower, 0 upper) in the order their ports come around the shelf (R side, back, L side)."""
    ks = list(range(k0, 16, 2))
    return sorted(ks, key=lambda k: SWEEP.index(PORT_NAME[PMAP[k]]))


def wire_steps(k0):
    """D7 (lower tier, k0 = 1) and D10 (upper tier, k0 = 0): the cables in three short steps, with marks for the spine and
    the bundle holes.  The cable of element k: film -> its spine node -> the bundle point (vertex 2) -> down through the
    bundle holes and between the rails (vertex 4 is the lid hole, vertex 5 under the lid) -> its port adapter (end)."""
    lower = k0 == 1
    tier = "아래" if lower else "위"
    code = "D7" if lower else "D10"
    zt = P.tier_z(k0) + LIFT
    names = [f"ufl_{k:02d}" for k in range(k0, 16, 2)]
    guides = GUIDES_LO if lower else GUIDES_UP
    spine_end = (max(spine_x(k) for k in range(k0, 16, 2)) + 3.0, YS, zt)
    hole = (G[0], G[1], zt)
    # (a) on the plate: from each film to the spine, then along the spine to the bundle point
    drops = ["guide_drop_lo"] if lower else ["guide_drop_lo", "guide_drop_up"]
    ops_a = [("lift", names + guides, LIFT), ("show", [g for g in guides if g not in drops])]
    labs_a = [(SPINE_LAB, spine_end), ("묶음 구멍 (판 뒤)", hole)]
    order = sorted(range(k0, 16, 2), key=lambda k: -spine_x(k))           # the far end of the spine first
    for i, k in enumerate(order):
        ops_a.append(("grow_seg", f"ufl_{k:02d}", 0, 2, 1.0 + 0.8 * i, 1.0 + 0.8 * i + 1.5))
        x, y = ring_pt(k, 53.0)
        labs_a.append((f"{k}", (x, y, zt + 1.0), dict(t0=1.0 + 0.8 * i, tag=True)))
    if lower:
        x, y = P.POST_PTS[2]
        labs_a.append(("13번: 다리 발의 잘린 귀퉁이 옆으로", lifted((x + 9.0, y + 3.0, P.LO_Z1 + P.POST_FOOT)), dict(t0=2.0)))
    ca, cb, cc = "bcd" if lower else "abc"                                # D7a: the jumpers, before the cables
    a = S(code + ca, f"{code}{ca}. {tier} 단 케이블 8가닥을 뒤쪽으로 모으기",
          ("판 위에서 케이블을 비스듬히(약 45°) 뒤로 끌어 기둥 옆의 한 줄에 모으고, 그 줄을 따라 판 뒤쪽의 묶음 구멍까지 보냅니다. "
           "필름 바로 안쪽에서 곧장 내리면 방향 오차가 커집니다. 13번은 뒤쪽 위 다리의 잘린 귀퉁이 옆으로 지나갑니다. 분홍 띠는 화면에만 있는 표시입니다." if lower else
           "D7b와 같은 방법으로 위 고리 판의 케이블 8가닥을 기둥 옆의 한 줄에 모아 판 뒤쪽의 묶음 구멍까지 보냅니다. "
           "분홍 띠는 화면에만 있는 표시입니다."), 8.5,
          cam((8.0, -8.0, zt), -10, 64, 390),
          ops=ops_a, labels=labs_a)
    # (b) the cables go down one after another: bundle hole(s), between the rails, the lid hole; the lower tier also lifts the shelf
    ops_b = [("show", drops)] + [("grow_seg", f"ufl_{k:02d}", 2, 5, 0.6 + 0.45 * i, 2.0 + 0.45 * i) for i, k in enumerate(order)]
    labs_b = [("묶음 구멍", hole, dict(t0=1.3)), ("두 레일 사이로", lifted((G[0], YS, -66.0)), dict(t0=1.3)),
              ("뚜껑 묶음 구멍", lifted((G[0], YS, Z_TOP)), dict(t0=1.3))]              # after the camera has come
    if not lower:
        labs_b.insert(1, ("가운데 띠 구멍", lifted((G[0], YS, -1.0)), dict(t0=1.3)))
    text_b = ("핀셋으로 커넥터 바로 뒤를 잡고 한 가닥씩 판의 구멍, 두 레일 사이, 뚜껑 구멍의 차례로 내립니다. "
              "앞에서 온 선은 구멍의 앞쪽, 7번과 9번은 뒤쪽에 둡니다. " if lower else
              "한 가닥씩 위 판, 가운데 띠, 아래 판, 두 레일 사이, 뚜껑 구멍의 차례로 내립니다. 먼저 내린 선들의 가운데로 넣습니다. ")
    if lower:
        ops_b += [("lift", THREADS, LIFT), ("reshape", [n + "_lo" for n in THREADS], THREADS, 6.4), ("lift_to", SPG + ["jumper3"], 0.0, LIFT, 7.0, 9.6)]
        labs_b += [("실을 뚜껑 위로 넘겨 당김", lifted((-P.BX, THREAD_Y[1], Z_TOP)), dict(t0=6.6)),
                   ("선반이 뚜껑 기둥 4개에 닿을 때까지", ("on", "H3_sp16t_bridge", (-37.0, -30.0, Z_SHELF + 8.0)), dict(t0=7.2, side="left"))]
        text_b += "그다음 C10에서 깔아 둔 실의 끝을 뚜껑 위로 넘겨 당깁니다. 선반이 뚜껑 기둥 4개에 닿으면 실을 뚜껑 위에서 묶습니다. 제어선과 X1은 꽂힌 채 둡니다."
    else:
        text_b += "선반은 D7c에서 올린 자리에 그대로 둡니다."
    b = S(code + cb, f"{code}{cb}. {tier} 단 케이블을 한 가닥씩 내리기", text_b, 11.6 if lower else 6.8,
          cam((-30.0, -10.0, -44.0), 204, 7, 390) if lower else cam((-40.0, -10.0, 30.0), 204, 10, 520), ops=ops_b, labels=labs_b)
    # (c) each cable to its own port, going round the shelf
    ks = tier_cables(k0)
    dt = 1.05
    ops_c, labs_c, notes = [], [], []
    for i, k in enumerate(ks):
        t0 = 0.8 + dt * i
        port = PORT_NAME[PMAP[k]]
        ops_c.append(("grow_seg", f"ufl_{k:02d}", 5, -1, t0, t0 + 0.9))
        tip = lifted(port_tip(k))
        labs_c.append((f"소자 {k} → {port}", tip, dict(t0=t0, t1=t0 + dt)))
        d_ = sp_ports()[PMAP[k]][1]
        labs_c.append((port, tip, dict(t0=t0 + dt, tag=True, n=(d_[0], d_[1], 0.0))))
        notes.append((t0 + 0.9, f"✓ 소자 {k} → {port}"))
    ops_c.append(("hide_at", guides, 0.8 + dt * len(ks) + 0.3))
    if lower:
        ops_c.append(("orbit", -150.0))
        view_c = cam((-8.0, 0.0, Z_SHELF + LIFT + 2.0), 255, 9, 300)
    else:
        ops_c.append(("orbit", -80.0))
        view_c = cam((-14.0, -8.0, Z_SHELF + LIFT + 2.0), 222, 9, 290)
    c = S(code + cc, f"{code}{cc}. {tier} 단 케이블을 스위치에 꽂기",
          ("케이블마다 정해진 포트에 U.FL을 곧게 눌러 딸깍 끼웁니다. 포트 B1 ~ B8은 뒤쪽 긴 변, R1 ~ R4는 속 빈 축 쪽 짧은 변, "
           "L1 ~ L4는 허브 쪽 짧은 변입니다." if lower else
           "나머지 8가닥도 정해진 포트에 U.FL을 곧게 눌러 끼웁니다."), round(0.8 + dt * len(ks) + 1.2, 2), view_c,
          ops=ops_c, labels=labs_c, note=notes)
    return [a, b, c]


def fin_fly(names_fins, t0, dt, dist=60.0):
    """Fins (with their films) slide in from above along their own slanted axis, one after another."""
    ops = []
    for i, fn in enumerate(names_fins):
        k = int(fn[-2:])
        off = tuple(fin_axis(k) * dist)
        ops.append(("fly", fn, off, t0 + dt * i, t0 + dt * i + 0.9))
        ops.append(("fly", f"film_{k:02d}", off, t0 + dt * i, t0 + dt * i + 0.9))
    return ops


STEPS = [
    S("0", "DeteCam 수신기 조립",
      "부품 소개부터 완성까지, 조립 순서 문서의 차례대로 보여 줍니다. 설계값으로 그린 그림이며 실물 사진이 아닙니다. 접착제 없이 나사와 끼움으로 고정합니다.", 4.5, V_TITLE,
      ops=[("show_final", None)]),
    S("시작", "시작하기 전에",
      "선을 꽂고 빼는 동안에는 보조배터리 케이블(P1)을 빼 둡니다. 전원은 책상 위 시험, 단계 C14와 F3, 그리고 G1부터만 넣습니다. "
      "기판을 만지기 전에 접지된 금속을 먼저 만져 정전기를 뺍니다.", 12.0,
      cam((10.0, 6.0, -186.0), -24, 14, 640),
      ops=[("show_final", None)],
      labels=[("전원 스위치는 O(끔)", (P.PL_X, P.SW_Y, P.SW_Z + 6.0), dict(t0=1.2)),
              ("배터리 문: P1은 이 안쪽에 꽂음", (10.0, P.PL_Y0, P.PL_Z0 + 24.0), dict(t0=1.2, side="left"))]),
    S("A1+A2", "A1 · A2. 출력하고 다듬기 (PLA, 12판)",
      "판 12개를 텍스처 PEI 판에서 서포트 없이 뽑습니다. 받침은 파란색, 머리는 흰색입니다. 모두 42시간 31분, 1,343 g입니다(슬라이서 계산값). 홈과 구멍의 실밥을 떼고, 필름을 붙이기 전에 날개 하나를 판 홈에 꽂아 봅니다.", 7.0, V_PRINT,
      ops=[("hide_all", None), ("print_bed", None)]),
    S("A3", "A3. 필름 1장을 먼저 붙여 하루 두고 보기",
      "날개 하나에 필름 1장만 붙여 하루 둡니다. 매끈한 면에, 글자가 보이게, 케이블은 귀가 없는 쪽으로 붙입니다. "
      "들뜨지 않으면 나머지를 붙입니다.", 12.0, V_FIN1,
      ops=[("show", ["prop_fin_up"]), ("show_at", ["prop_spot_up"], 1.4), ("fly", "prop_film_up", (0.0, 14.0, 42.0), 4.4, 6.0),
           ("hide_at", ["prop_spot_up"], 5.9), ("show_at", ["prop_way_up"], 6.6)],
      labels=[("매끈한 면이 위로(출력할 때 맨 위, 다림질한 면)", (-51.0, 15.0, 1.0), dict(t0=1.4, t1=4.4, side="left")),
              ("귀(옆으로 나온 턱)는 오른쪽", (-40.6, 0.8, 1.0), dict(t0=1.4)),
              ("구멍 난 끝이 아래로", (-50.0, -26.0, 1.0), dict(t0=1.4)),
              ("글자가 보이게(끈끈한 면이 아래)", (-47.0, 10.0, 1.4), dict(t0=6.2)),
              ("케이블은 귀가 없는 쪽으로", (-64.0, 9.0, 5.6), dict(t0=6.6, side="left"))],
      note=[(8.0, "✓ 30초 누르기"), (9.2, "✓ 하루 두기"), (10.4, "✓ 들뜬 곳이 없는지 보기")]),
    S("B1", "B1. 필름 안테나 17장을 날개에 붙이기",
      "구멍 난 끝을 아래로, 매끈한 면을 위로 놓습니다. 날개의 홈이 표시하는 9 × 35 mm 자리를 알코올로 닦아 말립니다. "
      "글자가 보이고 케이블이 귀가 없는 쪽으로 나가게 필름을 붙여 30초 누릅니다.", 18.0, V_FINS,
      ops=[("hide", ["prop_film_up", "prop_way_up"]), ("show", ["prop_fin_up", "prop_fin_lo", "prop_fin_mid", "prop_spot_up", "prop_spot_lo", "prop_spot_mid"])]
      + [op for i, n in enumerate(("up", "lo", "mid")) for op in (("fly", f"prop_film_{n}", (0.0, 14.0, 42.0), 2.2 + 2.2 * i, 3.6 + 2.2 * i),
                                                                  ("hide_at", [f"prop_spot_{n}"], 3.5 + 2.2 * i), ("show_at", [f"prop_way_{n}"], 3.8 + 2.2 * i))]
      + [("hide_at", [f"prop_{w}_{n}" for w in ("fin", "film", "way") for n in ("lo", "mid")], 11.4), ("show_at", ["prop_ok_up"] + WRONG, 11.4)],
      labels=[("위 날개 8장", (-50.0, 23.0, 1.0), dict(t0=1.2, t1=11.4, tag=True)),
              ("아래 날개 8장(아래 모서리가 잘림)", (-14.0, 23.0, 1.0), dict(t0=1.2, t1=11.4, tag=True)),
              ("가운데 날개 1장(폭이 조금 좁음)", (60.0, 23.0, 1.0), dict(t0=1.2, t1=11.4, tag=True)),
              ("케이블은 왼쪽", (-66.0, 13.0, 5.6), dict(t0=3.8, t1=11.4, tag=True)),
              ("케이블은 오른쪽", (2.0, 13.0, 5.6), dict(t0=6.0, t1=11.4, tag=True)),
              ("케이블은 왼쪽", (44.0, 13.0, 5.6), dict(t0=8.2, t1=11.4, tag=True)),
              ("맞음", (-50.0, 33.0, 1.0), dict(t0=11.6, tag=True)),
              ("틀림: 케이블이 귀 쪽으로 나감", (-10.0, 33.0, 1.0), dict(t0=11.6, tag=True)),
              ("틀림: 오톨도톨한 면에 붙임", (40.0, 33.0, 1.0), dict(t0=11.6, tag=True))]),
    S("B2", "B2. 위 잠금 고리 달기",
      "위 고리 판(H9) 아래 기둥 3개의 옆 홈에 플라스틱 너트 M3를 하나씩 넣습니다. 잠금 고리(H17)를 밑에 대고 플라스틱 둥근머리 나사 M3 × 10 3개를 밑에서 살짝 물립니다.", 8.0, V_RINGNUT,
      ops=[("hide", FINS + FILMS + FIN_TABLE), ("fly", "H9_plate_upper", (0, 0, 60), 0.2, 1.4), ("ring_set", "H17_lock_ring_upper", TW)]
      + boss_nuts("N5un", 1, 1.5, 3.0) + [("fly", "H17_lock_ring_upper", (0, 0, -50), 3.1, 4.2)]
      + [("screw_part", n, 4.4 + 0.9 * i, 5.2 + 0.9 * i, 0.35) for i, n in enumerate(N5U)],
      labels=[("너트는 바깥에서 기둥 옆 홈에", (*at_deg(P.BOSS_A[1][0], P.BOSS_RAD + 3.0), 26.0), dict(t0=1.3, t1=4.2)),
              ("위 잠금 고리(H17): 연 자리", (*at_deg(-25.0, 63.0), 15.0), dict(t0=4.2)),
              ("나사는 밑에서 살짝만", (*at_deg(P.BOSS_A[1][0], P.BOSS_RAD), 6.0), dict(t0=4.5))]),
    S("B3", "B3. 위 날개 8장 꽂기",
      "필름 면이 위를 보게, 귀가 바깥으로 가게 잡고 홈이 기운 방향 그대로 위에서 밉니다. 필름이 홈의 오목한 쪽을 지나고, 귀가 판 윗면에 닿으면 끝입니다.", 11.5,
      cam((0.0, 0.0, 24.0), -32, 36, 330),
      ops=[("show", ["prop_pockets_up"]), ("hide_at", ["prop_pockets_up"], 10.6)]
      + [("fly", n, tuple(fin_axis(0) * 60.0), 1.4, 3.4) for n in (FINS_UP[0], FILMS_UP[0])] + fin_fly(FINS_UP[1:], 4.8, 0.65),
      labels=[("초록 = 홈의 오목한 쪽(필름이 지나는 쪽)", (62.0, -3.5, 39.3), dict(t0=1.2, t1=4.6, side="left")),
              ("필름 면이 위로", (60.0, 6.3, 47.9), dict(t0=3.4)),
              ("귀가 바깥, 판 위에 얹힘", (69.0, 1.0, 40.0), dict(t0=3.4)),
              ("케이블은 판 위로, 고리 안쪽으로", (50.5, -1.8, 40.8), dict(t0=3.4, side="left"))]),
    S("B4", "B4. 위 날개 잠그기 (시계 방향)",
      "잠금 고리를 위에서 볼 때 시계 방향 끝까지 돌리면 핀 8개가 날개 꼬리의 구멍에 들어갑니다. 그다음 밑의 플라스틱 나사 3개를 조입니다.", 7.0, V_RINGLOW,
      ops=[("ring_turn", "H17_lock_ring_upper", TW, 0.0, 0.5, 3.0)] + [("screw_part", n, 3.4 + 1.1 * i, 4.3 + 1.1 * i, 1.0, 0.35) for i, n in enumerate(N5U)],
      labels=[("핀 → 날개 꼬리 구멍", (59.5, -16.0, 21.6)),
              ("밑에서 본 그림이라 반시계로 도는 것처럼 보임", (*at_deg(48.0, 63.0), 13.0), dict(t0=0.3, t1=3.4))]),
    S("B5", "B5. 아래 고리 판도 똑같이 (반시계 방향으로 잠금)",
      "아래 고리 판(H16)에 잠금 고리(H18), 아래 날개 8장, 플라스틱 둥근머리 나사 M3 × 10과 플라스틱 너트 3개씩으로 똑같이 만듭니다.", 9.0, V_RING5,
      ops=[("hide", UP_SET), ("fly", "H16_plate_lower", (0, 0, 60), 0.2, 1.2), ("ring_set", "H18_lock_ring_lower", -TW)] + boss_nuts("N5ln", -1, 1.2, 1.9)
      + [("fly", "H18_lock_ring_lower", (0, 0, -40), 1.9, 2.5)]
      + [("screw_part", n, 2.6 + 0.3 * i, 3.0 + 0.3 * i, 0.35) for i, n in enumerate(N5L)] + fin_fly(FINS_LO, 3.6, 0.35)
      + [("ring_turn", "H18_lock_ring_lower", -TW, 0.0, 6.9, 7.7)] + [("screw_part", n, 7.8 + 0.35 * i, 8.1 + 0.35 * i, 1.0, 0.35) for i, n in enumerate(N5L)]),
    S("B6", "B6. 케이블에 번호표 붙이기",
      "판을 묶음 구멍이 먼 쪽에 오게 놓습니다. 번호를 적은 마스킹 테이프를 커넥터에서 2 cm쯤에 꼭 맞게 감습니다. "
      "깃발처럼 접으면 묶음 구멍에 걸립니다. 번호는 위에서 볼 때 반시계로 셉니다. 위 판은 짝수, 아래 판은 홀수입니다.", 13.0, V_TAGS,
      ops=[("hide", LO_SET), ("show", UP_SET + ["prop_cables_up"])] + [("fly", n, (0, 0, 30), 1.2 + 0.5 * i, 1.7 + 0.5 * i) for i, n in enumerate(TAGS_UP)]
      + [("hide_at", UP_SET + ["prop_cables_up"] + TAGS_UP, 6.6), ("show_at", LO_SET + ["prop_cables_lo"], 6.6)]
      + [("fly", n, (0, 0, 30), 7.2 + 0.5 * i, 7.7 + 0.5 * i) for i, n in enumerate(TAGS_LO)],
      labels=[(f"{k}", tuple(tag_at(k)[0]), dict(t0=1.6 + 0.25 * k, t1=6.6, tag=True)) for k in range(0, 16, 2)]
      + [(f"{k}", tuple(tag_at(k)[0]), dict(t0=7.6 + 0.25 * (k - 1), tag=True)) for k in range(1, 16, 2)]
      + [("위 판: 맨 앞이 0", (*ring_pt(0, 72.0), 40.0), dict(t0=1.0, t1=6.6)), ("아래 판: 맨 앞 바로 오른쪽이 1", (*ring_pt(1, 72.0), -40.0), dict(t0=7.0)),
         ("묶음 구멍(먼 쪽)", (G[0], G[1], 40.0), dict(t0=1.0, t1=6.6, side="left"))]),
    S("C0", "C0. 상자에 넣기 전에 책상에서 끝낼 것",
      "상자에 넣으면 손이 닿지 않는 것들입니다. 모두 맞아야 단계 C3으로 갑니다. 감속기는 전원 없이 잡고, 출력축에서 10 cm 되는 곳에 "
      "약 370 g을 1분 매답니다. 축이 돌지 않아야 합니다.", 11.0, V_WEIGHT,
      ops=[("hide", PLATES + FINS + FILMS + RINGS + N5U + N5L + [f"N5un_{i}" for i in range(3)] + [f"N5ln_{i}" for i in range(3)]
            + ["prop_cables_lo"] + TAGS_LO), ("show", DRIVE), ("fly", "prop_weight", (0, -40, 0), 1.0, 2.2)],
      labels=[("출력축에서 10 cm", (96.0, 84.0, ZP + 4.0), dict(t0=2.2, side="left")), ("약 370 g을 1분", (108.0, 84.0, ZP - 60.0), dict(t0=2.6, side="left")),
              ("감속기 + 모터: 손으로 잡음", ("on", "gearbox", (0.0, 120.0, ZP + 16.0)), dict(t0=1.2, side="left"))],
      note=[(2.4, "✓ 선을 자르고 벗기기"), (3.6, "✓ SP16T 도착 시험"), (4.8, "✓ 전원 · 모터 시험(점검 문서 3절)"), (6.0, "✓ 감속기가 저절로 안 돎"),
            (7.2, "✓ 기울기 센서 영점 · 감도")]),
    S("C1a", "C1 (1/2). 상자에 너트 넣기",
      "모서리 옆 홈에 플라스틱 너트 4개를 넣습니다. 오른쪽 벽 안쪽 4개, 보드 기둥의 옆 홈 4개, 모터 드라이버 자리 1개는 금속 너트입니다. "
      "바닥 밑의 육각 홈에는 기울기 센서 자리에 플라스틱 너트 2개, 벅 자리에 금속 너트 2개를 넣고 바로 마스킹 테이프로 덮습니다. 너트는 모두 M3이고, 핀셋으로 넣어 육각 렌치로 끝까지 밉니다.", 11.0, V_NUTS,
      parts=["H1_box_tray"], ops=[("hide", DRIVE + ["prop_weight"]), ("fly", "H1_box_tray", (0, 0, -60), 0.0, 1.0), ("show_at", ["prop_front_box"], 1.0)]
      + [("fly", f"N1n_{i}", (math.copysign(25.0, -x), 0, 0), 1.2 + 0.45 * i, 1.6 + 0.45 * i) for i, (x, _) in enumerate(CORNERS)]
      + nuts("S1n", 4, 3.1, 4.9, (0, -25, 0))
      + [("fly", f"S4n_{i}", (math.copysign(25.0, P.CARRIER[0] + 45.0 - x), 0, 0), 5.0 + 0.4 * i, 5.4 + 0.4 * i) for i, (x, _) in enumerate(P.CARRIER_HOLES)]
      + [("fly", "S14n", (0, -20, 0), 6.7, 7.3)] + nuts("N9n", 2, 7.4, 8.3, (0, 0, -20)) + nuts("S15n", 2, 8.4, 9.3, (0, 0, -20)),
      labels=[("앞(방 쪽)", (P.BX + 44.0, 0.0, Z_RIM + 4.0), dict(t0=1.2)), ("플라스틱 너트 4개: 안쪽 옆에서", (P.LID_SX, P.LID_SY, Z_RIM - 7.8), dict(t0=1.2, t1=5.0)),
              ("금속 너트 4개: 벽 안쪽에서", (HUB_PTS[0][0], 74.0, HUB_PTS[0][1]), dict(t0=3.1, t1=6.7, side="left")),
              ("금속 너트 4개: 보드 기둥의 옆 홈에", (*P.CARRIER_HOLES[1], FLOOR + P.CARRIER_NUT[1]), dict(t0=5.0, t1=8.4, side="left")),
              ("금속 너트 2개: 벅 자리, 바닥 밑에서 (넣고 테이프로 덮기)", (P.BUCK_C[0], P.BUCK_C[1], FLOOR + 3.0), dict(t0=8.4, side="left"))]),
    S("C1b", "C1 (2/2). 상자 드는 법",
      "뚜껑을 닫을 때까지 상자는 바닥을 받쳐 듭니다. 바람구멍이 난 벽은 손으로 밀거나 쥐지 않습니다. 뒤 벽의 윗가장자리가 가장 약합니다(계산값).", 10.0, V_HOLD,
      ops=[("hide", ["prop_front_box"]), ("show_at", ["prop_hold_floor"], 1.2), ("show_at", ["prop_no_push"], 3.0), ("hide_at", ["prop_no_push", "prop_hold_floor"], 10.4)],
      labels=[("바닥을 받쳐 들기", (-42.0, -50.0, P.Z_BOT - 38.0), dict(t0=1.2)),
              ("바람구멍 난 벽은 밀지 않기", (-104.0, 0.0, -112.0), dict(t0=3.0, side="left"))]),
    S("C2a", "C2 (1/3). microSD를 먼저 꽂고, 어댑터를 끊어 AX210과 피그테일 끼우기",
      "microSD를 보드 밑면의 USB-C 쪽 끝에 먼저 꽂습니다. M.2 어댑터는 '2242' 점선에서 펜치로 꺾어 끊습니다. 금 단자에서 51 mm 되는 곳입니다. "
      "AX210은 짧은 나사 1개로 어댑터에만 고정하고, 보드와는 나사로 잇지 않습니다. 어댑터를 보드 뒷면의 M.2 단자에 끼우고, "
      "피그테일은 카드의 1번 단자에 B, 2번 단자에 A를 끼웁니다.", 14.4, V_CARDLOW,
      ops=[("hide", BOX_BARE), ("lift", BOARD_SET + BOARD_ENDS + ["prop_adapter_tail"], BOARD_UP), ("fly", "carrier", (0, 0, 60), 0.0, 1.0), ("fly", "hdr40_pins", (0, 0, 60), 0.0, 1.0),
           ("fly", "microsd", (-34, 0, 0), 1.2, 2.4),                            # before the adapter, which covers its place
           ("path", ["ax210"], ((2.6, (-62.0, 0, -16.0)), (5.8, (-62.0, 0, -16.0)), (6.8, (-62.0, 0, 0)), (7.8, (0, 0, 0)))),
           ("path", ["prop_adapter_tail"], ((2.6, (-62.0, 0, -16.0)), (4.4, (-62.0, 0, -16.0)), (5.4, (-88.0, 0, -30.0))),
            "M.2 어댑터를 '2242' 점선에서 펜치로 꺾어 끊기"), ("hide_at", ["prop_adapter_tail"], 5.7),
           ("grow", "pigtails", 8.6, 10.4), ("fly", "pig_sma_b", (0, -20, -20), 8.6, 9.6), ("fly", "pig_sma", (0, -20, -20), 9.4, 10.4)],
      labels=[("microSD: 보드 밑면, USB-C 쪽 끝", lifted((CX0 - 2.0, CY1 - 30.5, Z_CARRIER - 1.4), BOARD_UP), dict(t0=1.2, t1=2.8)),
              ("'2242' 점선: 금 단자에서 51 mm", lifted((CX0 + P.M2_U0 - P.M2_LEN - 62.0, CY1 - P.M2_V, FLOOR - 12.0), BOARD_UP), dict(t0=2.8, t1=5.4)),
              ("짧은 나사: AX210과 어댑터만", lifted((CX0 + 26.0, CY1 - P.M2_V + 8.0, FLOOR + 2.0), BOARD_UP), dict(t0=7.8, t1=9.8)),
              ("1번 단자 → B", lifted(P.rf_cable("B")[-1], BOARD_UP), dict(t0=10.0, side="left")), ("2번 단자 → A", lifted(P.rf_cable("A")[-1], BOARD_UP), dict(t0=10.6))]),
    S("C2b", "C2 (2/3). CM4와 방열판",
      "CM4는 은색 무선 모듈이 있는 쪽이 보드의 USB-C 쪽입니다. 방열판은 밑에 붙은 패드로 CPU 위에 바로 붙입니다. BOOT 스위치는 OFF로 둡니다.", 7.5, V_BOARDFRONT,
      ops=[("fly", "cm4", (0, 0, 40), 0.6, 2.0), ("fly", "heatsink", (0, 0, 40), 3.2, 4.4)],
      labels=[("은색 무선 모듈 → USB-C 쪽", lifted((CM4[0] + 9.0, CM4[3] - 9.0, Z_CM4 + 3.4), BOARD_UP), dict(t0=1.6, side="left")),
              ("방열판: 패드로 바로 붙임", lifted((*SINK_AT, SINK_TOP), BOARD_UP), dict(t0=4.0)),
              ("BOOT 스위치: OFF", lifted((30.0, -68.0, Z_CTOP + 2.0), BOARD_UP), dict(t0=5.0, side="left"))]),
    S("C2c", "C2 (3/3). 상자에 넣기 전에 켜 보기",
      "책상에서 랜선으로 SSH에 들어가 블루투스 네트워크를 켭니다. 랜선을 빼도 SSH가 되는지 봅니다. 켜 보는 시험을 모두 마치면 microSD를 빼서 노트북으로 통째로 복사하고 다시 끼웁니다.", 12.0, V_BOARDFRONT,
      ops=[("lift", ["prop_lan_plug"], BOARD_UP),
           ("path", ["prop_lan_plug"], ((0.4, (45.0, 0, 0)), (1.6, (0, 0, 0)), (4.4, (0, 0, 0)), (5.4, (60.0, 0, 0))),
            "랜선을 꽂아 SSH로 들어가 블루투스 네트워크를 켜고, 랜선을 빼도 되는지 보기"), ("hide_at", ["prop_lan_plug"], 5.5),
           ("path", ["microsd"], ((7.4, (0, 0, 0)), (8.4, (-40.0, 0, 0)), (10.2, (-40.0, 0, 0)), (11.2, (0, 0, 0))),
            "microSD를 빼서 노트북으로 통째로 복사하고 다시 끼우기")],
      labels=[("랜선", ("on", "prop_lan_plug", (CX0 + 108.0, CY1 - 10.3, Z_CTOP + 12.0)), dict(t0=1.0, t1=4.6)),
              ("microSD를 통째로 복사", lifted((CX0 - 35.0, CY1 - 30.5, Z_CARRIER - 1.0), BOARD_UP), dict(t0=8.4, t1=10.4, side="left"))],
      note=[(2.4, "✓ 랜선으로 SSH"), (3.6, "✓ 블루투스 네트워크 켜기"), (6.4, "✓ 랜선 없이 SSH"), (9.6, "✓ microSD 통째로 복사")]),
    S("C3a", "C3 (1/2). 책상에서 케이블과 점퍼 끼우기",
      "상자 안에는 플러그를 밀 자리가 없어 책상에서 먼저 끼웁니다. U1의 USB-A는 보드의 아래 단자에, U2의 USB-C는 선이 와고 쪽으로 나가게 꽂습니다. "
      "피그테일 A에 J1을, B에 감쇠기 2와 J4를 끼웁니다.", 12.5, V_BOARDBACK,
      ops=[("fly", "usb_plug_a", (30, 0, 0), 0.4, 1.4), ("grow", "usb_pico", 1.5, 2.7), ("fly", "usbc_plug", (-22, 0, 0), 3.2, 4.1),
           ("grow", "pw_usbc_park", 4.1, 4.8), ("grow", "pw_usbcg_park", 4.1, 4.8)]
      + [("fly", n, (0, -45, 0), 6.0, 7.2) for n in ("jplug_j1b", "jumper1_park")] + [("fly", "att2", (0, -30, 0), 7.8, 8.8)]
      + [("fly", n, (0, -45, 0), 9.2, 10.4) for n in ("jplug_j4b", "jumper4_park")],
      labels=[("U1의 USB-A: 선은 랜 단자 쪽으로", lifted((CX1 + 13.0, CY1 - 28.3, Z_CTOP + 4.0), BOARD_UP), dict(t0=0.8, t1=3.4)),
              ("U2의 USB-C: 선은 와고 쪽으로", lifted(U2_AXIS, BOARD_UP), dict(t0=3.8, t1=6.2, side="left")),
              ("와셔와 너트는 4 mm쯤 띄워 두기", lifted((P.PIG_A[0], P.PIG_A[2] + 9.0, FLOOR + P.PIG_A[1]), BOARD_UP), dict(t0=5.0, t1=6.9)),
              ("A에 J1", lifted((P.PIG_A[0], P.PIG_A[2] - 6.0, FLOOR + P.PIG_A[1]), BOARD_UP), dict(t0=7.0)),
              ("B에 감쇠기 2와 J4", lifted((P.PIG_B[0], P.PIG_B[2] - 12.0, FLOOR + P.PIG_B[1]), BOARD_UP), dict(t0=8.6, side="left"))]),
    S("C3b", "C3 (2/2). 보드를 상자에 넣기",
      "와고 A를 먼저 뒤쪽 바닥 홈에 끼웁니다. 보드를 상자 위에서 앞으로 1.5 cm 비켜 들거나 자 두 자루에 얹고, 피그테일 끝 B를 뒤쪽 홈에 넣습니다. 보드를 제자리 위로 옮겨 A를 앞쪽 홈에 넣습니다. U1의 남는 선은 앞쪽 바닥에 감아 둡니다. "
      "보드를 곧장 내려 기둥 4개에 얹고 금속 둥근머리 나사 M3 × 10 4개로 조인 뒤, 피그테일 너트를 손끝으로 조입니다.", 19.4, V_BOARDIN,
      ops=[("show", BOX_BARE), ("opacity_at", "H1_box_tray", 0.45, 0.0), ("lift", ["prop_lan_plug"], 0.0), ("hide", ["pigtails", "usb_pico"]),
           ("show", ["pigtails_park", "pigtails_fwd_on", "pigtails_lo", "usb_pico_fwd_on"]), ("hide_at", ["usb_pico_fwd_on"], 6.3), ("show_at", ["usb_pico"], 6.3),
           ("path", BOARD_SET + BOARD_RIDERS + ["pigtails_park"] + PIG_A_SET, ((0.0, (BOARD_FWD, 0, 0)), (5.9, (BOARD_FWD, 0, 0)), (6.7, (0, 0, 0))),
            "보드를 앞으로 1.5 cm 비켜 들었다가, B를 넣은 뒤 제자리 위로 옮기기"),
           ("fly", "wago_A", (0, 0, 34), 0.3, 1.2),                            # its place is under the cable of U2 (y -11 to -7)
           ("path", PIG_B_SET[4:], ((1.7, (0, 0, 0)), (2.1, (*PIG_ASIDE, 0)), (4.6, (*PIG_ASIDE, 0)), (5.1, (0, 0, 0))),
            "피그테일 B의 끝을 앞으로 3 mm, 오른쪽으로 8 mm 비켜 내리다가 홈 위 1 cm에서 구석으로 옮기기"),
           ("swap", "pigtails_fwd_on", "pigtails_on", 1.9), ("swap", "pigtails_on", "pigtails_fwd_on", 4.8),
           ("swap", "pigtails_fwd_on", "pigtails_mid_on", 6.15), ("swap", "pigtails_mid_on", "pigtails_out", 6.45),
           ("lift_to", BOARD_SET + BOARD_ENDS + ["pigtails_park"], BOARD_UP, BOARD_HOLD, 2.5, 3.7),
           ("lift_to", PIG_A_SET, BOARD_UP, BOARD_HOLD, 2.5, 3.7),
           ("lift_to", PIG_B_SET, BOARD_UP, 50.0, 1.2, 1.7),                     # B goes ahead, under A and the plug of U2
           ("lift_to_at", PIG_B_SET, 50.0, 10.0, 2.2, 4.5), ("lift_to_at", PIG_B_SET, 10.0, 0.0, 5.1, 5.7),
           ("lift_to_at", PIG_A_SET, BOARD_HOLD, 0.0, 6.9, 8.4), ("grow", "usb_pico_end", 8.6, 10.2), ("show_at", ["usb_plug_micro"], 10.1),
           ("lift_to_at", BOARD_SET + ["pigtails_park"] + BOARD_RIDERS, BOARD_HOLD, 0.0, 10.6, 12.4), ("hide_at", PIG_LOOSE, 12.5), ("show_at", ["pigtails"], 12.5),
           ("opacity_at", "H1_box_tray", 1.0, 12.6)] + screws("S4", 4, 12.9, 18.1),
      labels=[("와고 A를 먼저: U2의 선이 그 위로 지나감", wago_port("A", 1) + [0, 2, 1], dict(t0=0.5, t1=2.3)),
              ("보드는 앞으로 1.5 cm 비켜 들기: 곧장 위면 뒤쪽 홈을 가림", ("on", "carrier", (CX0 + 60.0, CY0 + 6.0, Z_CTOP)), dict(t0=0.5, t1=6.0)),
              ("B를 뒤쪽 홈에: 앞으로 3 mm, 오른쪽으로 8 mm 비켜 내리기", (P.PIG_B[0], P.PIG_B[2] + 8.0, FLOOR + 14.0), dict(t0=2.4, t1=6.0)),
              ("A를 앞쪽 홈에", (P.PIG_A[0], P.PIG_A[2] + 6.0, FLOOR + 12.0), dict(t0=6.9, t1=8.7)),
              ("U1의 남는 선: 앞쪽 바닥에 감아 둠", (48.5, -4.0, FLOOR + 5.0), dict(t0=9.1, t1=10.8)),
              ("보드를 곧장 내리기", ("on", "carrier", (CX0 + 30.0, CY0 + 6.0, Z_CTOP)), dict(t0=10.8, t1=12.7, side="left")),
              ("왼쪽 뒤 나사: 핀셋으로 세우고 가는 드라이버로", (*P.CARRIER_HOLES[0], Z_CTOP + 2.0), dict(t0=12.9, t1=14.5)),
              ("너트는 손끝으로 굴려 조임", (P.PIG_A[0], P.PIG_A[2] + 4.0, FLOOR + 9.0), dict(t0=17.5))]),
    S("C4", "C4. Pico 넣기",
      "U1의 마이크로 USB를 Pico에 꽂습니다. 핀이 위로 오게 뒤집어 오른쪽 앞 기둥 4개에 곧장 내려놓고 금속 태핑 나사 M2 × 5 4개를 돌려 넣습니다. "
      "이 나사는 기둥을 스스로 파고들어 너트가 없습니다. 축이 3.5 mm보다 가는 정밀 드라이버를 핀 반대쪽으로 조금 기울여 돌립니다.", 9.6, V_PICO,
      ops=[("lift_to", ["usb_plug_micro"], 0.0, PICO_UP, 0.0, 0.8), ("lift", ["pico", "pico_pins"], PICO_UP), ("fly", "pico", (0, 30, 0), 0.8, 2.0),
           ("fly", "pico_pins", (0, 30, 0), 0.8, 2.0), ("lift_to_at", ["pico", "pico_pins", "usb_plug_micro"], PICO_UP, 0.0, 2.6, 4.2)] + screws("S5", 4, 4.6, 8.8),
      labels=[("U1의 마이크로 USB", lifted((48.5, -4.0, FLOOR + 5.0), PICO_UP), dict(t0=0.9, t1=2.6, side="left")), ("Pico 1번 핀", pico_pin(1), dict(t0=4.2))]),
    S("C5+C6", "C5 · C6. 모터 드라이버와 기울기 센서 넣기",
      "Vref를 맞춘 드라이버에 선 D11 ~ D15와 L1 · L2를 책상에서 먼저 꽂습니다. 핀이 위로 오게 뒤집어 받침 틀에 곧장 내려놓고, 누름쇠(H20)를 핀셋으로 얹고 연필 끝으로 누른 채 금속 둥근머리 나사 M3 × 10으로 조입니다. "
      "기울기 센서는 핀이 위로 오게 기둥 2개에 놓고 플라스틱 둥근머리 나사 M3 × 6 2개로 조입니다. 구멍 바로 옆에 부품이 있어 여기만 플라스틱입니다.", 13.0, V_TMC,
      ops=[("fly", n, (0, 0, 60), 0.4, 2.4) for n in ["tmc", "tmc_pins"] + TMC_WIRES] + [("fly", "H20_tmc_finger", (0, 0, 40), 3.2, 4.2),
           ("screw", "S14", 4.4, 5.6), ("fly", "adxl", (0, 0, 40), 6.4, 7.4), ("fly", "adxl_pins", (0, 0, 40), 6.4, 7.4)]
      + screws("N9", 2, 7.8, 10.2),
      labels=[("D11 ~ D15 · L1 · L2를 먼저 꽂은 드라이버", ("on", "tmc", (50, 66, FLOOR + 14)), dict(t0=0.6, t1=3.4)), ("누름쇠(H20): 나사 구멍이 뒤쪽", (42, 67, FLOOR + 17), dict(t0=3.6, t1=6.2)),
              ("기울기 센서", (15, 57, Z_ADXL + 2), dict(t0=7.0)), ("x 화살표: 앞(방 쪽)", ADXL_X_ARROW, dict(t0=7.4))]),
    S("C7", "C7. 와고와 벅 넣기",
      "와고 B ~ D도 레버가 위로 오게 바닥 홈에 끼웁니다. D만 반대로 놓습니다. 뒤 칸에 모터 와고 2B, 2A를 왼쪽으로 7 mm 비켜 내렸다가 오른쪽 벽 쪽으로 밀고, "
      "연필 끝으로 누릅니다. 벅을 선이 와고 쪽으로 나가게 놓고 금속 둥근머리 나사 M3 × 10 2개로 조입니다. 앞 칸에는 1B, 1A를 곧장 넣습니다.", 15.5, V_WAGO,
      ops=[("fly", f"wago_{w}", (0, 0, 40), 0.4 + 0.9 * i, 1.2 + 0.9 * i) for i, w in enumerate("BCD")]
      + [("path", (n,), ((3.6 + 2.2 * i, (0, -7, 40)), (4.4 + 2.2 * i, (0, -7, up)), (5.0 + 2.2 * i, (0, 0, up)),
                           (5.6 + 2.2 * i, (0, 0, 0))))                          # past the corner post, then just over the wall of
         for i, (n, up) in enumerate(zip(MOTOR_WAGOS[:2], (13.5, 5.2)))]         # the bay: 2A goes under the ridge of the shelf rest
      + [("show_at", XMOT_LOOSE[:2], 7.9), ("fly", "buck", (0, 0, 40), 8.2, 9.2)] + screws("S15", 2, 9.4, 11.6)
      + [("fly", n, (0, 0, 40), 11.8 + 0.8 * i, 12.6 + 0.8 * i) for i, n in enumerate(MOTOR_WAGOS[2:])]
      + [("show_at", XMOT_LOOSE[2:] + ["motor_plug_tmc_loose"], 13.5)],
      labels=[("A 15 V", wago_port("A", 4) + [0, 4, 6]), ("B GND", wago_port("B", 2) + [0, 4, 6]), ("C 5 V", wago_port("C", 4) + [0, 4, 6]),
              ("D GND", wago_port("D", 4) + [0, -4, 6]),
              ("뒤 칸 2B · 2A", (-55.5, 66.0, FLOOR + 27.0), dict(t0=3.6)),
              ("벅 15 V → 5 V", (-31.5, 44, FLOOR + 22), dict(t0=8.4)),
              ("앞 칸 1B · 1A", (-26.0, 66.0, FLOOR + 26.0), dict(t0=11.8)),
              ("D19 ~ D22의 드라이버 쪽은 C14에서", (LOOSE_X0 + 4.0, LOOSE_Y0 + 7.0, FLOOR + 3.0), dict(t0=13.6, side="left"))]),
    S("C8a", "C8 (1/2). 신호선: Pico에서 안테나 스위치로 (D1 ~ D10)",
      "20 cm 듀폰 띠의 검정 쪽 끝에서 10가닥을 붙은 채로 뜯고, 양 끝만 5 cm씩 가릅니다. 검정을 Pico 3번 핀에 꽂고, 띠의 색 차례대로 4 · 5 · 6 · 7 · 9 · 10 · 11 · 12 · 14번에 꽂습니다. "
      "8번과 13번은 비웁니다. 스위치 쪽 끝은 C10에서 꽂으므로 위로 세워 둡니다.", 18.6, V_PICO,
      ops=one_by_one([n + "_park" for n in SPW[-1:] + SPW[:-1]], 1.6)),
    S("C8b", "C8 (2/2). 신호선: 드라이버와 기울기 센서로 (D11 ~ D18)",
      "드라이버에 미리 꽂은 D11 ~ D15의 다른 끝을 Pico에 꽂습니다. EN은 핀 15, STEP은 16, DIR은 17, GND는 18, VDD는 핀 36(3.3 V)입니다. "
      "기울기 센서의 SDA는 핀 19, SCL은 20, GND는 38에 잇고, VCC는 D14의 Y 갈래에서 받습니다.", 20.6, V_DUPONT,
      ops=from_park(one_by_one(["dup_en", "dup_step", "dup_dir", "dup_tgnd", "dup_3v3"], 1.6, back=True))     # on the TMC2209 since C5
      + one_by_one(["dup_3v3b", "dup_sda", "dup_scl", "dup_agnd"], 9.1) + review(15.9, 4.4)),
    S("C9", "C9. 머리 쪽 전원선 꽂기",
      "벅, 드라이버에 미리 꽂은 L1 · L2, 콘덴서(띠가 있는 다리가 B), CM4 전원 U2, 스위치 전원 X1의 차례로 와고에 꽂습니다. 선 끝은 핀셋이나 긴 코 플라이어로 잡아 넣고 당겨 봅니다. "
      "왼쪽 벽의 축 구멍으로 모터 플러그를 먼저, 그다음 P2와 P3의 끝을 내보냅니다. 상자 안의 6가닥은 방열판 위에 나란히 눕힙니다. 끝나면 와고마다 꽂힌 선을 점검 문서 4절의 표와 맞춰 봅니다.", 28.2, V_POWER,
      ops=[("fly", "cap", (0, 0, 40), 11.8, 12.5), ("fly", "cap_stripe", (0, 0, 40), 11.8, 12.5)]
      + one_by_one(["buck_in", "buck_in_g", "buck_out", "buck_out_g"], 3.2) + from_park(one_by_one(["pw_vm", "pw_vmg"], 9.2, back=True))
      + one_by_one(["pw_cap", "pw_capg"], 12.3) + from_park(one_by_one([["pw_usbc", "pw_usbcg"]], 15.3))
      + one_by_one([["pw_xh_park", "pw_xhg_park"], [n + "_park" for n in XP4], "x9v_park", "xgnd_park"], 16.8)
      + review(23.0, 4.8),                      # every power wire in this step, P2 and P3 too (the shelf of C10b covers WAGO B and C)
      labels=[("A 15 V", wago_port("A", 4) + [0, 4, 6]), ("B GND", wago_port("B", 2) + [0, 4, 6]), ("C 5 V", wago_port("C", 4) + [0, 4, 6]),
              ("D GND", wago_port("D", 4) + [0, -4, 6]), ("40핀: 비워 둠", hdr40_pin(4), dict(side="left"))]),
    S("C12", "C12. 속 빈 축 달기 (C11 · C10보다 먼저)",
      "왼쪽 벽 안쪽의 육각 홈 3곳에 금속 너트 M3를 먼저 놓고 마스킹 테이프로 붙입니다. 모터 플러그, P2, P3의 차례로 축(H5)의 넓은 판 쪽에서 넣어 뺍니다. "
      "축을 왼쪽 벽 바깥에 대고 금속 접시머리 나사 M3 × 10 3개로 조입니다. 축은 한 방향으로만 맞습니다. 선반을 얹으면 손이 닿지 않아 C12, C11, C10의 차례로 합니다.",
      8.0, cam((4, -88, ZP + 2), -38, 30, 300),
      ops=[("opacity_at", "H1_box_tray", 0.4, 0.1)] + nuts("S3n", 3, 0.3, 1.9, (0, 30, 0)) + [("opacity_at", "H1_box_tray", 1.0, 2.2),
           ("fly", "H5_trunnion_left", (0, -50, 0), 2.3, 3.5), ("swap", "x9v_park", "x9v", 3.5), ("swap", "xgnd_park", "xgnd", 3.6)]
      + [("swap", n + "_park", n, 3.7) for n in XP4] + screws("S3", 3, 4.4, 7.6),       # the trunnion is threaded over P2 and P3
      labels=[("금속 너트 3개: 벽 안쪽의 육각 홈에", (0.0, -P.BY + 5.0, ZP + 21.0), dict(t0=0.3, t1=2.3)),
              ("선 6가닥: 축 구멍에 넣어 아래 틈으로", (0.0, -99.0, FLOOR + 21.2), dict(t0=2.4, t1=4.3, side="left"))]),
    S("C11a", "C11 (1/2). 허브에 볼 플런저와 고정나사 넣기",
      "허브(H4) 뒷면의 육각 홈 2개에 금속 너트 M5를 넣고, 볼 플런저(M5 × 8) 2개를 뒤에서 2.5 mm 육각 렌치로 돌려 넣습니다. 몸 끝이 앞면과 나란하면 멈춥니다. "
      "앞면의 홈 2개에는 금속 너트 M3를 넣고, 고정나사를 두세 바퀴만 물립니다. 위는 금속 둥근머리 M3 × 12, 앞은 M3 × 10입니다.", 14.2,
      cam((10, 134, ZP), -35, 30, 300),
      ops=[("carry", ["H4_hub_right"], HUB_OUT, 0.2, 12.4, 13.8)]
      + [("path", [n], ((t, (0, HUB_OUT[1] - 42.0, 0)), (t + 0.9, HUB_OUT), (12.4, HUB_OUT), (13.8, (0, 0, 0)))) for n, t in (("BP1n", 0.8), ("BP2n", 1.4))]
      + [("screw_carry", "BP1", HUB_OUT, 2.6, 4.4, 12.4, 13.8), ("screw_carry", "BP2", HUB_OUT, 4.6, 6.4, 12.4, 13.8)]      # far enough out for the key
      + [("path", [n], ((t, (0, HUB_OUT[1] + 34.0, 0)), (t + 0.9, HUB_OUT), (12.4, HUB_OUT), (13.8, (0, 0, 0)))) for n, t in (("S2n", 7.4), ("S2bn", 8.0))]
      + [("screw_carry", "S2", HUB_OUT, 9.2, 10.5, 12.4, 13.8, 0.6), ("screw_carry", "S2b", HUB_OUT, 10.7, 12.0, 12.4, 13.8, 0.6),
         ("orbit", ((0.0, 0.0), (6.4, 0.0), (7.4, 82.0), (14.2, 82.0)))],
      labels=[("금속 너트 M5: 뒷면(상자 쪽)의 홈에", (PLUNGERS[0][0], P.BY + HUB_OUT[1], PLUNGERS[0][1]), dict(t0=0.8, t1=2.6)),
              ("볼 플런저 M5 × 8 2개: 뒤에서", (PLUNGERS[1][0], P.BY + HUB_OUT[1], PLUNGERS[1][1]), dict(t0=2.6, t1=6.6, side="left")),
              ("금속 너트 M3 2개: 앞면의 홈에", (0.0, P.HUB_FACE + HUB_OUT[1], ZP + 7.3), dict(t0=7.4, t1=9.2)),
              ("위 고정나사: M3 × 12", (0.0, P.HUB_FACE + HUB_OUT[1] - 3.0, ZP + 26.0), dict(t0=9.2, t1=12.6)),
              ("앞 고정나사: M3 × 10", (24.0, P.HUB_FACE + HUB_OUT[1] - 3.0, ZP - 6.0), dict(t0=10.7, t1=12.6))],
      note=[(6.4, "✓ 몸 끝이 앞면과 나란함, 볼만 나옴"), (12.0, "✓ 고정나사 2개는 두세 바퀴만")]),
    S("C11b", "C11 (2/2). 허브 달기",
      "허브를 상자 오른쪽 벽에 대고, 상자 안에서 너트를 누르며 금속 둥근머리 나사 4개로 조입니다. 위쪽 2개는 M3 × 10, 아래쪽 2개는 M3 × 12입니다. "
      "위쪽에 긴 나사를 쓰면 끝이 튀어나와 C10에서 선반이 걸립니다.", 6.8, cam((8, 88, ZP + 2), 38, 30, 305),
      ops=screws("S1", 4, 0.4, 5.6),
      labels=[("아래쪽 2개: M3 × 12", (HUB_PTS[3][0], P.BY + 6.0, HUB_PTS[3][1]), dict(t0=0.4)), ("D 구멍(감속기 축)", (0, 88.5, ZP), dict(t0=0.4)),
              ("위쪽 2개: M3 × 10", (HUB_PTS[0][0], P.BY + 6.0, HUB_PTS[0][1]), dict(t0=0.4)),
              ("볼 플런저 2개(볼이 약 1 mm 나옴)", (PLUNGERS[1][0], P.HUB_FACE + 1.0, PLUNGERS[1][1]), dict(t0=0.3, side="left"))]),
    S("C10a", "C10 (1/2). 안테나 스위치에 어댑터와 감쇠기 끼우기",
      "SP16T의 포트 16개에 SMA–U.FL 어댑터를 한쪽 끝부터 하나씩 끼우고, 끼울 때마다 8 mm 스패너로 조입니다. SP16T를 선반(H3)에 딸깍 끼웁니다. 포트 8개가 있는 긴 변이 뒤입니다. "
      "앞쪽 가운데의 공통 포트에 감쇠기 1을, 그 끝에 J3을 왼쪽으로 나가게 끼웁니다.", 9.4, V_SPUP,
      ops=[("lift", SPG + ["jumper3_park"], SHELF_UP)]
      + [("fly", n, (0, 0, 45), 0.0, 0.8) for n in ("sp16t", "sp_pins", "sp16t_sma")]
      + [("fly", "adapters", (0, 0, 35), 1.0, 2.6), ("fly", "H3_sp16t_bridge", (0, 0, -50), 3.0, 4.4), ("fly", "att1", (30, 0, 0), 4.9, 5.9)]
      + [("fly", n, (30, 0, 0), 6.2, 7.4) for n in ("jplug_j3a", "jumper3_park")],
      labels=[("어댑터 16개: 한쪽 끝부터 하나씩 조이기", lifted((-28.0, -20.0, Z_SHELF + 9.0), SHELF_UP), dict(t0=1.0, t1=3.0)),
              ("선반(H3)에 딸깍", lifted((-40.0, 34.0, Z_SHELF), SHELF_UP), dict(t0=4.0, t1=5.0)),
              ("감쇠기 1", ("on", "att1", (45.0, 0.0, -112.0)), dict(t0=5.0, t1=6.2)),
              ("J3: 선은 왼쪽으로", lifted((60.8, -13.0, -112.3), SHELF_UP), dict(t0=6.6))]),
    S("C10b", "C10 (2/2). 선반을 얹고 제어선 꽂기",
      "60 cm쯤 되는 실 두 가닥을 상자에 앞뒤로 걸쳐 둡니다. 단계 D7에서 선반을 드는 실입니다. 그 위로 선반을 상자 네 귀퉁이의 턱에 곧장 내려놓습니다. "
      "나사는 없습니다. 제어 헤더는 축 쪽 끝이 1줄, 방 쪽 열이 왼쪽 열입니다. 1줄의 +5V와 +3.3V 핀을 테이프로 막은 다음, 2줄부터 왼쪽 · 오른쪽 차례로 D1 ~ D10을 꽂고 X1을 꽂습니다. "
      "선반 밑에 낀 선이 없는지 봅니다.", 28.0, V_SP10,
      ops=[("fly", "prop_thread_0_lo", (0, 0, 30), 0.3, 1.2), ("fly", "prop_thread_1_lo", (0, 0, 30), 1.0, 1.9),
           ("lift_to", SPG + ["jumper3_park"], SHELF_UP, 0.0, 2.4, 4.8)]
      + [("swap", n + "_park", n, 7.2 + 1.5 * i) for i, n in enumerate(SPW_ROWS)]
      + [("swap", "pw_xh_park", "pw_xh", 22.2), ("swap", "pw_xhg_park", "pw_xhg", 22.2)] + review(23.5, 4.1),
      labels=[("실 두 가닥: 선반을 들 때 씀", (0.0, THREAD_Y[0], -120.6), dict(t0=0.6, t1=3.6)),
              ("제어 헤더 1줄: 막아 둠", sp_pin(1, "L") + [0, 0, 4], dict(t0=4.9, t1=7.2)),
              ("전원 소켓(X1)", (P.SP_X[1] - XH_IN - XH_D / 2.0, XH_Y, Z_SHELF + 1.6 + XH_H), dict(t0=4.9, t1=7.2)),
              ("J3은 왼쪽 벽 밖으로", (-24.0, -88.0, FLOOR + 59.0), dict(t0=4.9, t1=7.2, side="left"))]),
    S("C13", "C13. 선 정리",
      "축 밖으로 나온 6가닥(P2 · P3 · 모터 선 4가닥)을 꼬이지 않게 고르고, 하나씩 살짝 당겨 선반에 눌린 선이 없는지 봅니다. 모터 점퍼 D19 ~ D22는 드라이버 옆에 그대로 둡니다.", 9.6, V_BOX,
      ops=review(1.5, 7.5),
      labels=[("속 빈 축", (0, -86, ZP + 12))]),
    S("C14", "C14. 뚜껑을 닫기 전에 처음 켜기",
      "P2를 PD 트리거의 +, P3을 −에 잠시 잇습니다. 스위치를 O로 두고 P1을 꽂은 뒤 I로 켭니다. CM4 보드와 SP16T의 표시등이 켜지는지 보고, 랜선이나 블루투스로 CM4에 들어가 Pico, 기울기 센서, 제어선을 차례로 봅니다. CM4를 끄고 보조배터리를 뺀 다음 모터 점퍼 D19 ~ D22를 드라이버에 꽂습니다.", 9.5, V_TEST,
      ops=[("show", ["test_bank", "test_p1", "test_pd"]), ("grow", "test_9v", 0.3, 1.5), ("grow", "test_gnd", 0.3, 1.5), ("fly_out", "test_bank", (-60, 0, 0), 6.9, 8.1),
           ("hide_at", XMOT_LOOSE + ["motor_plug_tmc_loose"], 8.6),
           ("show_at", XMOT, 8.6), ("fly", "motor_plug_tmc", (0, 0, 10), 8.6, 9.4)],     # the plug goes on after the power bank is out
      note=[(1.6, "✓ CM4 · SP16T의 표시등 켜짐"), (2.6, "✓ lsusb에 Pico가 보임"), (3.6, "✓ 기울기 센서 0x53"), (4.6, "✓ 제어선 9개"),
            (5.6, "✓ get_throttled 0x0"), (6.9, "→ 보조배터리 빼고 D19 ~ D22 꽂기")]),
    S("D1", "D1. 기둥과 기둥 클립",
      "뚜껑(H2) 가운데 구멍에 기둥(H7)의 끝을 위에서 끼웁니다. 기둥 위쪽 홈의 오목한 쪽이 앞(방 쪽)을 봅니다. 뚜껑을 뒤집어 보면 밑으로 나온 기둥 끝에 옆 구멍이 있습니다. "
      "기둥 클립(H25)을 앞에서 뒤로 넣고 연필 끝으로 밀면 딸깍 걸립니다. 얇은 턱 두 줄이 있는 면이 뚜껑을 봅니다. 나사는 없습니다.", 10.0, V_LIDUNDER,
      ops=[("hide", ["test_bank", "test_p1", "test_pd", "test_9v", "test_gnd"]), ("lift", LID_SET + ["prop_front_lid"], LID_HELD), ("show_at", ["prop_front_lid"], 1.2),
           ("fly", "H2_box_lid", (0, 0, 120), 0.2, 1.2), ("fly", "H7_column", (0, 0, 120), 1.4, 2.6), ("fly", "H25_column_clip", (42, 0, 0), 3.4, 5.2)],
      labels=[FRONT, ("기둥의 끝: 옆 구멍이 앞뒤로 뚫림", lifted((0.0, -6.0, Z_TOP - 5.0), LID_HELD), dict(t0=2.4, t1=5.4, side="left")),
              ("기둥 클립(H25): 앞에서 뒤로", lifted((12.0, 8.0, Z_TOP - 5.5), LID_HELD), dict(t0=3.4))],
      note=[(5.4, "✓ 딸깍 걸리고, 기둥을 당겨도 안 빠짐")]),
    S("D2", "D2. 기둥 덧대",
      "뚜껑을 뒤집어 밑의 육각 홈 5곳에 플라스틱 너트 M3를 넣고 마스킹 테이프로 덮습니다. 3개는 덧대, 2개는 D4의 레일 받침용입니다. 뚜껑을 바로 놓고 덧대(H11)를 기둥 위로 씌워 내린 뒤, "
      "위에서 플라스틱 둥근머리 나사 M3 × 10 3개로 조입니다.", 7.4, V_LIDUP,
      ops=nuts("N2n", 5, 0.3, 1.9, (0, 0, -20)) + [("fly", "H11_column_sleeve", (0, 0, 90), 2.2, 3.4)] + screws("N2", 3, 3.7, 6.9),
      labels=[FRONT, ("너트 5개: 뚜껑을 뒤집어 넣고 테이프로 덮기", lifted((14.0, -14.0, Z_RIM), LID_HELD), dict(t0=0.3, t1=2.4))]),
    S("D3", "D3. 아래 다리 3개",
      "책상에서 너트를 먼저 넣습니다. 아래 다리(H13a)는 옆 홈마다 플라스틱 너트 M3를 2개씩, 위 다리(H13b)는 1개씩입니다. "
      "발 밑의 작은 턱을 뚜껑의 홈에 맞춰 아래 다리 3개를 세웁니다. 넓은 턱이 앞(방 쪽)을 볼 때만 바닥에 닿습니다. 뚜껑 밑에서 플라스틱 접시머리 나사 M3 × 10 3개로 끝까지 조입니다.", 10.6, V_LEGS,
      ops=[("carry", POSTS_LO, (0, 0, 60), 0.2, 3.6, 4.8)]
      + [("path", [n], ((0.8 + 0.3 * i, (11.0 if i % 3 == 2 else 30.0, 0, 60)), (1.6 + 0.3 * i, (0, 0, 60)), (3.6, (0, 0, 60)), (4.8, (0, 0, 0)))) for i, n in enumerate(FOOT_NUTS)]
      + screws("N4f", 3, 5.2, 8.6),
      labels=[FRONT, ("너트는 앞쪽 홈으로", lifted((P.POST_PTS[1][0] + 6.0, P.POST_PTS[1][1], Z_TOP + 30.0), LID_HELD + 60.0), dict(t0=0.8, t1=3.6)),
              ("발 뒤쪽 밑의 턱을 뚜껑의 홈에", lifted((P.POST_PTS[2][0] - 5.0, P.POST_PTS[2][1], Z_TOP + 0.5), LID_HELD), dict(t0=3.6, side="left")),
              ("넓은 턱이 앞(방 쪽)", lifted((P.POST_PTS[1][0] + 9.0, P.POST_PTS[1][1], P.LO_Z0 - 4.0), LID_HELD), dict(t0=4.8))]),
    S("D4", "D4. 레일 받침과 레일 2개",
      "레일 받침(H12)을 얇은 벽이 뒤(벽 쪽)를 보게 뚜껑 뒤쪽에 놓고, 플라스틱 둥근머리 나사 M3 × 10 2개로 먼저 조입니다. 너트는 D2에서 넣어 두었습니다. "
      "그다음 레일(H8) 2개를 위에서 받침 사이로 곧장 내려 뚜껑의 홈에 끝까지 끼웁니다. 레일 2개는 똑같은 모양이고 안테나 케이블이 그 사이로 지나갑니다.", 7.4, V_RAILS,
      ops=[("fly", "H12_rail_buttress", (0, 0, 80), 0.2, 1.6),
           ("screw", "N2_3", 2.2, 3.2), ("screw", "N2_4", 3.3, 4.3), ("fly", "H8_rail_1", (0, 0, 150), 4.6, 5.8), ("fly", "H8_rail_2", (0, 0, 150), 5.4, 6.6)],
      labels=[FRONT, ("얇은 벽이 뒤(벽 쪽)", lifted((-52.0, YS, Z_TOP + 12.0), LID_HELD), dict(t0=1.0, t1=4.5)), ("받침을 먼저 조이기", lifted((-45.0, 1.5, Z_TOP + 8.0), LID_HELD), dict(t0=1.2, t1=4.5, side="left")),
              ("레일 2개: 위에서 곧장", lifted((G[0], YS, -30.0), LID_HELD), dict(t0=4.8, side="left"))],
      note=[(6.8, "✓ 레일 2개가 끝까지 들어감 (윗끝은 D9에서 잡힘)")]),
    S("D5", "D5. 분배기 2개와 점퍼 J2",
      "다리 나사 3개를 끝까지 조였는지 먼저 봅니다. 분배기가 그 위를 덮습니다. 뚜껑을 뒤집어 밑면의 홈에 분배기 2개를 앞에서 끝까지 밉니다. 분배기 1(기준 신호용)은 오른쪽 벽 쪽, 분배기 2(신호 합치기용)는 왼쪽입니다. 분배기 1의 입력에 어댑터 1개를 끼우고, J2로 두 분배기를 잇습니다.", 9.8, V_LIDLOW,
      ops=[("fly", "wilk1", (90, 0, 0), 0.4, 2.4), ("fly", "wilk2", (90, 0, 0), 2.2, 4.2), ("fly", "wilk1_adp", (40, 0, 0), 4.4, 5.2),
           ("fly", "jplugs", (0, 0, -25), 6.2, 7.2), ("lift", ["jumper2"], LID_HELD),
           ("grow", "jumper2", 7.3, 8.6), ("hide_at", ["prop_front_lid"], 8.9)],
      labels=[(FRONT[0], FRONT[1], dict(t0=1.2, t1=6.0, side="left")), ("분배기 1", (0, 32.5, P.SPLIT_Z + LID_HELD)), ("분배기 2", (0, -34.5, P.SPLIT_Z + LID_HELD))]),
    S("D6", "D6. 아래 고리 판과 위 다리 3개",
      "B5에서 만든 아래 고리 판을 기둥, 레일, 아래 다리에 맞춰 곧장 내려 다리의 턱에 얹습니다. 위 다리(H13b) 3개의 가는 끝을 판의 네모 구멍에 꽂고, "
      "발마다 플라스틱 둥근머리 나사 M3 × 10 1개를 손으로 세우고, 드라이버를 앞(다리 반대쪽)으로 5°쯤 기울여 아래 다리의 너트로 조입니다.", 9.8, V_LIDUP,
      ops=[("lift", LO_SET + [f"N11_{i}" for i in range(3)] + POSTS_UP + HEAD_NUTS, LID_HELD), ("show_fly", LO_SET, (0, 0, 120), 0.4, 2.8),
           ("carry", POSTS_UP + HEAD_NUTS, (0, 0, 60), 3.0, 3.6, 5.2)] + screws("N11", 3, 5.6, 9.0),
      labels=[("판이 아래 다리 3개의 턱에 얹힘", lifted((P.POST_PTS[0][0] + 6.0, P.POST_PTS[0][1], P.LO_Z1), LID_HELD), dict(t0=2.6, t1=5.0)),
              ("위 다리: 가는 끝을 네모 구멍에", lifted((P.POST_PTS[1][0] + 4.0, P.POST_PTS[1][1], P.LO_Z1 + 20.0), LID_HELD), dict(t0=3.6, side="left"))],
      note=[(9.0, "✓ 판을 눌러도 흔들리지 않음")]),
    S("D7a", "D7a. 뚜껑을 띄우고 점퍼 3개 꽂기",
      "AA 건전지 4개를 상자 네 모서리의 기둥 위에 세워 테이프로 붙이고, 그 위에 뚜껑을 레일이 뒤(벽 쪽)로 오게 얹습니다. 상자 밖에 걸쳐 둔 점퍼를 J3, J1, J4의 차례로 분배기에 꽂습니다. "
      "J3은 분배기 2의 왼쪽 벽 쪽, J1은 분배기 1의 가운데 쪽, J4는 분배기 2의 합친 단자입니다. 선반을 올린 뒤에는 너트를 돌릴 수 없습니다.", 14.4,
      cam((-8.0, -14.0, Z_TOP + LIFT - 26.0), 214, -4, 300),
      ops=[("lift", LID_PLUGS, LIFT)] + [("fly", n, (0, 0, 18), 0.3 + 0.25 * i, 0.9 + 0.25 * i) for i, n in enumerate(CELLS)]
      + [("lift_to_at", None, LID_HELD, LIFT, 2.0, 3.2),
         ("pull", "jumper3_park", ((3.6, 0.0), (4.4, 1.0), (5.2, 2.0), (6.0, 3.0), (6.8, 4.0))), ("swap", "jumper3_park", "jumper3", 6.8),
         ("pull", "jumper1_park", ((7.2, 0.0), (8.0, 1.0), (8.8, 2.0), (9.5, 3.0))), ("swap", "jumper1_park", "jumper1", 9.5),
         ("pull", "jumper4_park", ((10.2, 0.0), (11.0, 1.0), (11.8, 2.0), (12.4, 3.0), (13.0, 4.0))), ("swap", "jumper4_park", "jumper4", 13.0),
         ("orbit", ((0.0, 0.0), (6.8, 0.0), (7.6, -6.0), (9.8, -6.0), (11.2, 112.0)))],
      labels=[("AA 건전지 4개: 뚜껑이 5 cm 뜸", (*CELL_AT[3], Z_RIM + 25.0), dict(t0=0.6, t1=3.6)),
              ("J3 → 분배기 2의 왼쪽 벽 쪽 단자", lifted(P.rf_plugs()["J3b"][0]), dict(t0=4.6, t1=7.2, side="left")),
              ("J1 → 분배기 1의 가운데 쪽 단자", lifted(P.rf_plugs()["J1a"][0]), dict(t0=8.0, t1=10.2)),
              ("J4 → 분배기 2의 합친 단자(앞쪽 끝)", lifted(P.rf_plugs()["J4a"][0]), dict(t0=11.2))]),
    *wire_steps(1),
    S("D8", "D8. 가운데 띠와 기준 안테나",
      "기둥 끝에 띠(H15)를 네모 구멍이 뒤(벽 쪽)로 오게 끼웁니다. 가운데 날개(H10c)를 필름이 앞을 보게 기둥 홈에 꽂고 플라스틱 둥근머리 나사 M3 × 20과 플라스틱 너트로 잠급니다. 기준 안테나의 케이블은 묶음 구멍으로 내려 분배기 1의 어댑터에 꽂습니다.", 8.8, V_LID,
      ops=[("lift", ["H15_centre_strip", "H10_fin_16", "film_16", "ufl_16", "N6", "N6n"], LIFT),
           ("show_fly", ["H15_centre_strip"], (0, 0, 120), 0.3, 1.6), ("carry", ["H10_fin_16", "film_16"], (0, 0, 60), 1.7, 1.8, 3.0),
           ("screw", "N6", 3.3, 4.8), ("fly", "N6n", (14, 0, 0), 4.9, 5.6)] + grow(["ufl_16"], 5.8, 7.3)),
    S("D9", "D9. 위 고리 판 얹기",
      "B4에서 만든 위 고리 판을 위 다리와 레일의 윗끝에 맞춰 곧장 얹고, 플라스틱 접시머리 나사 M3 × 10 3개로 조입니다. 너트는 위 다리의 머리 홈에 이미 들어 있습니다.", 7.0, V_LIDTOP,
      ops=[("lift", UP_SET + [f"N4h_{i}" for i in range(3)], LIFT), ("show_fly", UP_SET, (0, 0, 120), 0.4, 2.8)] + screws("N4h", 3, 3.2, 6.4)),
    *wire_steps(0),
    S("D11", "D11. 케이블 묶고 확인하기",
      "묶음 구멍 밑에서 안테나 케이블을 빵 끈이나 벨크로로 느슨히 묶습니다. 뚜껑을 닫기 전에 한 바퀴 돌며, U.FL 17개가 모두 끼워졌는지와 J1 · J3 · J4가 빠지지 않았는지 봅니다.", 10.0,
      cam((-6.0, -6.0, Z_TOP + LIFT - 26.0), 214, 3, 360),
      ops=[("lift", ["tie_bundle"], LIFT), ("grow", "tie_bundle", 0.6, 1.8), ("orbit", ((0.0, 0.0), (2.4, 0.0), (9.4, 360.0)))],
      labels=[("빵 끈이나 벨크로(느슨히)", ("pt", "tie_bundle", 1, LIFT), dict(t0=0.6, t1=2.4))],
      note=[(4.4, "✓ U.FL 17개"), (6.4, "✓ J1 · J3 · J4"), (8.4, "✓ 선반 밑에 낀 선 없음")]),
    S("D12a", "D12 (1/2). 뚜껑 닫기",
      "건전지를 치우고 뚜껑과 선반을 함께 곧장 내립니다. 뒤쪽과 왼쪽에서 점퍼가 끼지 않았는지 봅니다. 실을 잘라 뽑고 플라스틱 둥근머리 나사 M3 × 15 4개로 조입니다. 드라이버는 모서리 바깥으로 10°쯤 기울입니다.", 12.6,
      cam((-20.0, -20.0, -80.0), 214, 20, 470),
      ops=[("fly_out", n, (math.copysign(45.0, x), math.copysign(45.0, y), 0), 0.3 + 0.35 * i, 1.2 + 0.35 * i) for i, (n, (x, y)) in enumerate(zip(CELLS, CELL_AT))]
      + [("lift_to", None, LIFT, 0.0, 2.8, 6.0),               # lid + shelf together, straight down
         ("draw_out", "prop_thread_0", 6.6, 7.6), ("draw_out", "prop_thread_1", 7.2, 8.2)] + screws("N1", 4, 8.6, 12.0),
      labels=[("뚜껑 + 선반을 함께 곧장 내림", ("on", "H2_box_lid", (-P.LID_SX, -P.LID_SY, Z_TOP)), dict(t0=2.6, t1=5.0)),
              ("점퍼가 끼지 않았는지 보기", (-P.BX, -30.0, Z_RIM), dict(t0=5.0, t1=6.6, side="left")),
              ("실을 잘라 뽑기", (-P.BX, THREAD_Y[1], Z_TOP), dict(t0=6.6, t1=8.4)),
              ("드라이버를 모서리 바깥으로 10°쯤", (-P.LID_SX, -P.LID_SY, Z_TOP + 2.0), dict(t0=8.6))]),
    S("D12b", "D12 (2/2). 앞벽 창에 덮개(H24) 끼우기",
      "앞벽 창에 덮개를 왼쪽 턱부터 걸고 오른쪽을 눌러 끼웁니다. 나중에 오른쪽 손잡이(세로로 선 턱)를 당기면 빠지고, 랜선을 꽂아 개발을 이어 갈 수 있습니다.", 8.4,
      cam((58.0, -34.0, -122.0), -34, 14, 270),
      ops=[("hook", "H24_window_cover", (40.0, 0.0, 0.0), (0.0, 1.0, 0.0), -28.0, 2.6, 4.2, 5.8)],
      labels=[("왼쪽 턱을 먼저 걸기", (P.BX, P.WIN_Y[0], P.WIN_Z[1] - 6.0), dict(t0=2.8, side="left")),
              ("오른쪽을 눌러 끼우기", (P.BX, P.WIN_Y[1], P.WIN_Z[1] - 14.0), dict(t0=4.6)),
              ("창 안쪽: 랜 단자와 USB-A", (P.BX - 2.0, -29.0, P.WIN_Z[1] - 16.0), dict(t0=1.1, t1=2.7))]),
    S("E1", "E1. 고무발과 너트",
      "받침 통(B1) 안쪽의 육각 홈 4곳에 금속 너트 M3를 넣고 마스킹 테이프로 덮습니다. 통을 뒤집어 밖에서 고무발 4개를 금속 둥근머리 나사 M3 × 12 4개로 조입니다. 기둥 6개의 옆 홈에는 덮개판을 조일 금속 너트 M3 6개를 넣습니다.", 8.0, V_TRAY,
      ops=[("away_head", 260.0), ("fly", "B1_plinth_tray", (0, 0, -60), 0.2, 1.2)] + nuts("S9n", 4, 1.3, 2.3, (0, 0, 25))
      + [("fly", "feet", (0, 0, -25), 2.4, 3.2)] + screws("S9", 4, 3.3, 5.3)
      + [("fly", f"S6n_{i}", (-math.copysign(20.0, x), 0, 0), 5.4 + 0.3 * i, 6.2 + 0.3 * i) for i, (x, _) in enumerate(P.BOSS_PTS)],
      labels=[("덮개판용 금속 너트: 안쪽에서 옆으로", (P.BOSS_PTS[3][0] - 6.0, P.BOSS_PTS[3][1], P.DECK_Z0 - 8.0), dict(base=True, t0=5.4))]),
    S("E2", "E2. PD 트리거와 USB-C 케이블(P1)",
      "딥 스위치를 15 V로 맞춥니다. 앞 칸의 낮은 벽 사이에 USB-C가 왼쪽, 나사 단자가 오른쪽으로 가게 놓고 케이블 타이 1개로 묶습니다. "
      "P1의 곧은 쪽을 꽂고, 반대쪽은 배터리 문 쪽 홈으로 보냅니다.", 8.4, V_STRIP,
      ops=[("opacity", "B1_plinth_tray", 0.5), ("fly", "pdtrig", (0, 0, 40), 0.3, 1.3), ("fly", "dip", (0, 0, 40), 0.3, 1.3),
           ("grow", "tie_pd", 1.8, 3.0)] + [("fly", n, (0, 0, 40), 3.8, 5.6) for n in ["usbc_cable_out"] + SWITCH_DESK]
      + [("path", SWITCH, ((3.8, SWITCH_OUT + [0, 0, 40]), (5.6, SWITCH_OUT)), "책상에서 이은 스위치는 앞벽 밖에 두기")],
      labels=[("PD 트리거(딥 스위치 15 V)", (P.PD_C[0], P.PD_C[1], P.PL_Z0 + 18), "base"),
              ("P1 곧은 플러그", (P.PD_C[0], P.PD_ROOM[2] - 12.0, P.PL_Z0 + 10), dict(base=True, t0=5.0)),
              ("와고 E · F: 책상에서 이은 그대로", (JOIN[0], JOIN[1] + 8.0, P.PL_Z0 + 18.0), dict(base=True, t0=5.6, side="left"))]),
    S("E3", "E3. 전원 스위치",
      "스위치는 P1 안의 신호선(CC) 한 가닥만 끊고 잇습니다. 책상에서 이어 시험한 것을 옮깁니다. 와고 E와 F에서 스위치 선만 빼고, "
      "O(끔)로 둔 스위치를 선부터 넣어 앞면 구멍에 밖에서 밉니다. 선을 E와 F에 하나씩 다시 꽂고, 와고와 선을 P1에 대어 테이프로 "
      "감아 앞 칸 가운데에 놓습니다.", 17.0, V_SWITCH,
      ops=[("draw_out", SWITCH_DESK[0], 2.2, 3.4), ("draw_out", SWITCH_DESK[1], 3.2, 4.4),
           ("carry", SWITCH_FREE, SWITCH_OUT, 4.4, 5.8, 7.6, "스위치 선 두 가닥을 앞면 구멍에 먼저 넣기"),
           ("path", SWITCH, ((5.8, SWITCH_OUT), (7.6, (0, 0, 0))), "O로 둔 스위치를 앞면 구멍에 밖에서 밀어 넣기(딸깍)"),
           ("hide_at", SWITCH_FREE[:1], 8.4), ("grow_seg", "bsw_a", 5, -1, 8.4, 10.2),
           ("hide_at", SWITCH_FREE[1:], 10.6), ("grow_seg", "bsw_b", 5, -1, 10.6, 12.4), ("fly", "p1_tape", (0, 0, 30), 13.2, 14.6)],
      labels=[("와고 E: 보조배터리 쪽 CC 선", (JOIN[0] - 4.0, JOIN[1] + 12.0, P.PL_Z0 + 13.0), dict(base=True, t0=1.0, side="left")),
              ("와고 F: PD 트리거 쪽 CC 선", (JOIN[0] - 4.0, JOIN[1] - 12.0, P.PL_Z0 + 13.0), dict(base=True, t0=1.0)),
              ("선부터 구멍에 넣기", (P.PL_X, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=4.8, t1=8.2)),
              ("와고 E · F를 P1에 대고 테이프로", (JOIN[0], JOIN[1], P.PL_Z0 + 20.0), dict(base=True, t0=13.2))],
      note=[(5.0, "✓ 스위치 O(끔)"), (14.8, "✓ P1의 가른 자리와 선을 테이프로")]),
    S("E4", "E4. AR 표식",
      "인쇄용 PDF를 100% 크기로 인쇄해 28 × 28 mm로 자릅니다. 앞면 왼쪽에 ID 10, 오른쪽에 ID 11을 끼웁니다. 폰 카메라가 이 두 장으로 수신기의 자리와 방향을 잽니다.", 7.0, V_MARK,
      ops=[("opacity", "B1_plinth_tray", 1.0), ("fly", "marker_10", (0, 0, 45), 0.6, 2.2), ("fly", "marker_10_ink", (0, 0, 45), 0.6, 2.2),
           ("fly", "marker_11", (0, 0, 45), 2.6, 4.2), ("fly", "marker_11_ink", (0, 0, 45), 2.6, 4.2)],
      labels=[("ID 10", (P.PL_X, P.MARK_Y[0], P.MARK_Z + 16), "base"), ("ID 11", (P.PL_X, P.MARK_Y[1], P.MARK_Z + 16), "base")]),
    S("E5", "E5. 축받이 너트",
      "덮개판(B2) 왼쪽 탑의 축받이 홈에 금속 너트 M3 2개를 넣습니다. F5에서 축받이 뚜껑을 조일 때 씁니다.", 5.5,
      cam((0, -86, ZP + DECK_UP - 12), 70, 30, 340),
      ops=[("lift", DECK_SET, DECK_UP), ("fly", "B2_deck_towers", (0, 0, 70), 0.2, 1.4),
           ("fly", "S8n_0", (0, 25, 0), 2.0, 2.9), ("fly", "S8n_1", (0, 25, 0), 2.8, 3.7)],
      labels=[("금속 너트 홈 2곳", ("on", "B2_deck_towers", (16.0, YC_L + 4.0, ZP - 8.15)), dict(base=True, t0=1.8))]),
    S("E6", "E6. 감속기 대 보기",
      "모터가 달린 감속기를 오른쪽 탑 입구에 대 봅니다. 모터 커넥터가 앞이나 뒤를 보면 됩니다.", 7.0,
      cam((0, 125, ZP + DECK_UP - 40), 40, 22, 470),
      ops=[("lift", DRIVE, DECK_UP), ("drive_set", 140.0), ("show", DRIVE),
           ("drive_to", 140.0, 36.0, 0.6, 2.4, "감속기 + 모터를 구동 탑 입구에 대 보기(눌림 돌기 앞까지만)"),
           ("drive_to", 36.0, 140.0, 4.4, 5.9, "커넥터 방향을 적고 다시 빼기"), ("hide_at", DRIVE, 6.6)],
      labels=[("모터 커넥터(벽 쪽)", ("on", "motor", (-24.4, P.MOTOR_Y, P.MOTOR_BOT + 5.1)), dict(base=True, t0=0.4, t1=4.4)),
              ("눌림 돌기 앞에서 멈춤", ("on", "B2_deck_towers", (P.GB_POCKET_X - P.GB_RIB_H, 126.0, P.GB_RIB_Z[0])),
               dict(base=True, t0=2.4, t1=4.4)),
              ("커넥터 자리 (벽 쪽과 방 쪽)", ("on", "B2_deck_towers", (-P.PLUG_X, 112.0, -194.0)), dict(base=True, t0=3.0, t1=4.4, side="left"))],
      note=[(2.8, "✓ 돌기 앞에서 멈춤"), (3.6, "✓ 커넥터 방향 적기")]),
    S("E7", "E7. 덮개판 맞춰 보기",
      "덮개판을 받침에 얹어 나사 자리 6곳만 보고 다시 내립니다.", 6.0, V_DECKON,
      ops=[("lift_to", DECK_SET, DECK_UP, 0.0, 0.4, 2.0), ("lift_to_at", DECK_SET, 0.0, DECK_UP, 3.6, 5.2)],
      labels=[("나사 자리 6곳이 맞는지", (P.BOSS_PTS[1][0], P.BOSS_PTS[1][1], P.DECK_Z1), dict(base=True, t0=2.0, t1=3.6))]),
    S("E8", "E8. 도르래, 스프링, 배터리 틀",
      "스프링이 줄로 머리를 늘 뒤로 당깁니다. 도르래 1은 핀셋으로 넣고 짧은 정밀 드라이버로 금속 접시머리 나사 M3 × 12를 조입니다. 도르래 2는 평와셔 M3와 금속 둥근머리 나사 M3 × 10으로 답니다. "
      "스프링의 먼 고리는 고정 블록 첫째 구멍에 평와셔 M4와 금속 둥근머리 나사 M3 × 10으로 조입니다. 세 구멍은 나사산이 없어 나사를 바로 돌려 넣습니다. "
      "곧게 세워 반 바퀴 넣고 1/4 바퀴 되돌리기를 되풀이합니다. 줄은 도르래 2의 뒤쪽을 돌아 도르래 1의 밑을 지나 위로 세우고, 배터리 틀(B6)을 넣습니다.", 17.2,
      cam((-28, 30, -222), 18, 58, 430),
      ops=[("hide", DECK_SET), ("fly", "pulley1", (0, 0, 60), 0.3, 1.4), ("screw", "S11", 1.5, 3.0),
           ("fly", "pulley2", (0, 0, 60), 3.2, 4.2), ("fly", "washer_s12", (0, 0, 60), 4.3, 5.0), ("screw", "S12", 5.1, 6.4),
           ("fly", "spring", (0, 0, 60), 6.6, 7.6), ("fly", "washer_s13", (0, 0, 60), 7.7, 8.3), ("screw", "S13", 8.4, 9.6),
           ("grow", "cord_wall", 9.8, 11.8), ("fly", "clip_wall", (0, 0, 40), 11.9, 12.7),
           ("fly", "B6_bank_sleeve", (0, 0, 120), 13.0, 14.6)],
      labels=[("도르래 1 (623VV, 세워서) · 접시머리 M3 × 12", (P.PUL1[0], P.PUL1[1], P.PUL1[2] + 7.0), dict(base=True, t0=0.6, t1=3.2)),
              ("도르래 2 (623VV, 눕혀서) · 평와셔 M3 · 둥근머리 M3 × 10", (P.PUL2[0], P.PUL2[1], P.CORD_Z + 6.0), dict(base=True, t0=3.4, t1=6.6, side="left")),
              ("스프링 먼 고리 · 평와셔 M4 · 둥근머리 M3 × 10 (첫째 구멍)", (P.SPRING_X, P.ANCHOR_Y[0], P.ANCHOR_TOP + 6.0), dict(base=True, t0=6.8, t1=9.8)),
              ("줄: 도르래 2의 뒤를 돌아 도르래 1의 밑을 지나 위로", (P.SPRING_X + 4.0, 60.0, P.CORD_Z + 2.0), dict(base=True, t0=9.9, t1=11.9, side="left")),
              ("줄 끝: 받침 벽 위에 집게로", (-P.PL_X - 1.0, P.PUL_Y, P.DECK_Z0 + 8.0), dict(base=True, t0=12.0, t1=13.2, side="left")),
              ("배터리 틀(B6): 판스프링 면이 위", (0.0, 0.0, P.PL_Z0 + 24.0), dict(base=True, t0=13.6))],
      note=[(3.0, "✓ 도르래 1이 부드럽게 돎"), (6.4, "✓ 도르래 2가 돎"), (11.8, "✓ 줄이 V홈 안"), (14.8, "✓ 배터리 틀")]),
    S("F1", "F1. 선을 덮개판에 꿰기",
      "머리를 받침 바로 앞에 같은 방향으로 둡니다. 왼쪽 탑 옆의 덮개판 구멍에 모터 플러그를 길게 세워 먼저, 그다음 P2와 P3을 위에서 넣습니다. 축 끝에서 구멍까지 약 17 cm를 남깁니다.", 9.5,
      cam((60, -30, -160), -62, 20, 820),
      ops=[("show", DECK_SET), ("head_path", [(0.3, 0.0, 260.0), (2.2, HEAD_FRONT[0], 200.0), (3.9, HEAD_FRONT[0], HEAD_FRONT[1])],
            "머리를 받침 통 바로 앞에 같은 방향으로 붙여 세우기"), ("opacity", "B2_deck_towers", 0.55)]
      # the motor plug with its four leads goes through first, all in one, and P2 and P3 follow it
      + [("grow", n, 4.2, 5.2) for n in BW_LO[2:]] + [("grow", n, 5.2, 5.9) for n in BW_DROP[2:]]
      + grow(BW_LO[:2], 6.0, 7.2) + grow(BW_DROP[:2], 7.2, 8.4),
      labels=[("속 빈 축 아래 틈에서 나온 6가닥", out_end_pt(), dict(t0=4.0)),
              ("덮개판 내림 구멍(판은 둘레가 막힘, 위에서 꿰기)", ("on", "B2_deck_towers", (50.0, -91.0, P.DECK_Z1 + 2.0)), dict(base=True, t0=5.0))]),
    S("F2", "F2. 받침에 잇기",
      "덮개판의 왼쪽 끝을 받침 왼쪽 벽에 걸쳐 열어 둡니다. P2(빨강)를 PD 트리거의 +에, P3(검정)을 −에 조입니다. 모터 선은 앞 칸 바닥을 따라 오른쪽 끝으로 보내 케이블 타이로 두 곳을 묶고, 가운데에서는 남는 P1도 함께 묶습니다.", 14.0, V_STRIPTOP,
      ops=[("opacity", "B1_plinth_tray", 0.6), ("opacity", "B6_bank_sleeve", 0.5), ("lift_to", DECK_SET, DECK_UP, DECK_LEAN, 0.3, 2.2),
           ("deck_turn", DECK_SET, 0.0, DECK_TURN, 0.3, 2.2, "덮개판의 왼쪽 끝을 받침 통 왼쪽 끝 벽에 걸쳐 세우고 조금 젖혀 기대어 두기"),
           ("grow", "bgnd_tail", 2.6, 4.4), ("grow", "b9v_tail", 4.8, 6.6)]
      + [("grow", n, 7.2, 11.4) for n in BW_TAIL[2:]] + [("fly", "tie_p4", (0, 0, 25), 11.8, 12.6), ("fly", "tie_coil", (0, 0, 25), 13.2, 14.0)],
      labels=[("P3 → PD 트리거 출력 −", (P.PD_C[0] + 1.5, P.PD_ROOM[3] - 4.0, P.PL_Z0 + 13.0), dict(base=True, t0=2.6, t1=4.6, side="left")),
              ("P2 → PD 트리거 출력 +", (P.PD_C[0] - 1.5, P.PD_ROOM[3] - 4.0, P.PL_Z0 + 13.0), dict(base=True, t0=4.8, t1=6.8, side="left")),
              ("모터 선: 앞 칸 바닥을 따라", (61.0, -40.0, P.PL_Z0 + P.PL_FLOOR + 1.0), dict(base=True, t0=7.4, t1=11.8)),
              ("묶음 자리 1: 모터 칸 앞 바닥", (P.TIE_P4[0], P.TIE_P4[1], P.PL_Z0 + P.PL_FLOOR + 8.0), dict(base=True, t0=11.8)),
              ("묶음 자리 2: 앞 칸 가운데 (남는 길이는 감아 묶기)", (P.TIE_COIL[0], P.TIE_COIL[1], P.PL_Z0 + P.PL_FLOOR + 12.0), dict(base=True, t0=13.2, side="left"))],
      note=[(4.4, "✓ P3 → PD −"), (6.6, "✓ P2 → PD +"), (14.0, "✓ 모터 선 묶음 2곳")]),
    S("F3a", "F3 (1/2). 켜 보기",
      "PD 트리거의 +에는 P2, −에는 P3만 있는지 봅니다. 앞벽 창에 랜선을 꽂아 둡니다. 스위치를 O로 두고 P1로 보조배터리를 이으면 랜 단자의 불이 꺼져 있고, I로 두면 켜져야 합니다. "
      "수신기를 끄고 30초 뒤에 스위치를 O로 되돌린 다음 보조배터리를 뺍니다.", 15.0, V_METER,
      ops=[("opacity", "B2_deck_towers", 0.25), ("fly", "test_bank_door", (0, -90, 0), 3.2, 4.8),
           ("reshape", ["pswitch"], ["pswitch_on"], 7.0), ("reshape", ["pswitch_on"], ["pswitch"], 10.6),
           ("fly_out", "test_bank_door", (0, -90, 0), 12.0, 13.4)],
      labels=[("PD 트리거 +: P2만", PD_SCREWS[1], dict(base=True, t0=0.8, t1=13.4, side="left")),
              ("PD 트리거 −: P3만", PD_SCREWS[0], dict(base=True, t0=0.8, t1=13.4)),
              ("P1로 보조배터리 잇기", (DOOR_PORT[0] - 8.0, DOOR_PORT[1], P.PL_Z0 + 16.0), dict(base=True, t0=4.4, t1=12.0)),
              ("스위치 O(끔)", (P.PL_X + 2.0, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=1.8, t1=7.0)),
              ("스위치 I(켬)", (P.PL_X + 2.0, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=7.0, t1=10.6)),
              ("30초 뒤 스위치 O", (P.PL_X + 2.0, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=10.6))],
      note=[(2.4, "✓ +에 P2, −에 P3만"), (5.4, "✓ 스위치 O: 랜 단자의 불 꺼짐"), (8.2, "✓ 스위치 I: 불 켜짐, SSH 됨"), (13.4, "✓ 끄고 보조배터리 빼기")]),
    S("F3b", "F3 (2/2). 덮개판 닫기",
      "줄 끝을 모터 칸의 뒤쪽 가장자리로 꿰어 탑 위에 집게로 물립니다. 덮개판을 내려 덮고 금속 접시머리 나사 M3 × 12 6개를 조입니다. 위 날개 밑의 나사 하나는 가는 드라이버를 뒤로 10°쯤 기울여 돌립니다.", 11.6, V_CLOSE,
      ops=[("opacity", "B2_deck_towers", 0.55),
           ("lift_to_at", DECK_SET, DECK_LEAN, 0.0, 0.8, 3.0), ("deck_turn", DECK_SET, DECK_TURN, 0.0, 0.8, 3.0, "덮개판을 받침 통에 내려 덮기(줄 끝은 모터 칸 뒤쪽 가장자리로 위로 꿰기)"),
           ("reshape", ["cord_wall", "clip_wall"], ["cord_up", "clip_top"], 2.0),
           ("opacity_at", "B1_plinth_tray", 1.0, 3.0), ("opacity_at", "B2_deck_towers", 1.0, 3.0), ("opacity_at", "B6_bank_sleeve", 1.0, 3.0)] + screws("S6", 6, 4.0, 10.4),
      labels=[("줄 끝: 탑 위에 집게로", (-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP + 12.0), dict(base=True, t0=2.6, t1=6.0))]),
    S("F4a", "F4 (1/2). 줄 감는 고리 끼우기",
      "줄 감는 고리(H23)를 허브에 끼웁니다. 고리 안쪽의 홈을 허브의 돌기에 맞추고 턱에 닿을 때까지 밉니다.", 5.0,
      cam((HEAD_FRONT[0], 88.0, ZP + HEAD_FRONT[1]), 55, 22, 260),
      ops=[("fly", "H23_drum", (0, 45, 0), 0.4, 2.2)],
      labels=[("줄 감는 고리(H23)", (-P.CORD_R, P.CORD_Y + 40.0, ZP), dict(t0=0.5, t1=2.2, side="left")),
              ("트인 쪽: 위 · 앞 (고정나사 2개가 보임)", (6.0, P.CORD_Y, ZP + 22.0), dict(t0=2.4))],
      note=[(3.0, "✓ 고리가 허브 턱에 닿음")]),
    S("F4b", "F4 (2/2). 머리 얹기",
      "머리를 들어 속 빈 축을 왼쪽 탑에 얹습니다. 오른쪽은 상자 밑에 5.5 cm 높이의 물건을 받칩니다. 선 6가닥을 왼쪽 탑 바깥의 홈에 눌러 넣고 선 홈 덮개(B8)를 끼웁니다. 축 아래에는 3 cm 여유를 둡니다.", 9.0,
      cam((40, -50, -150), -58, 20, 640),
      ops=[("hide_at", BW_LO, 0.3), ("fly", "prop_block", (70, 0, 0), 0.4, 1.6), ("head_path", [(0.3, HEAD_FRONT[0], HEAD_FRONT[1]), (1.7, HEAD_FRONT[0], 120.0), (3.2, 0.0, 120.0), (4.6, 0.0, 0.0)],
                                             "머리를 들어 탑 위로 옮겨 내려놓기: 속 빈 축은 왼쪽 탑 축받이에, 허브는 오른쪽 탑 벽 앞에"),
           ("press_in", BWIRES, (0, -22, 0), 4.9, 6.1, "선 6가닥을 탑 바깥 면의 홈, 아래 가로 홈, 내림 구멍 쪽 세로 홈에 눌러 넣기"),
           ("fly", "B8_groove_cover", (0, -30, 0), 6.5, 7.7)],
      labels=[("탑 홈", (0, -91, -140), dict(base=True, t0=4.9, t1=7.0)), ("아래 가로 홈", (26, -91, -160), dict(base=True, t0=5.2, t1=7.0)),
              ("내림 구멍 쪽 세로 홈", (50, -91, -185), dict(base=True, t0=5.5, t1=7.0)),
              ("상자 밑에 5.5 cm 높이의 물건", (26.0, 48.0, P.DECK_Z1 + 25.0), dict(base=True, t0=1.6, t1=4.8)),
              ("선 홈 덮개(B8)", (0, -93, -150), dict(base=True, t0=7.0))]),
    S("F5", "F5. 축 고리와 축받이 뚜껑",
      "축 고리(H6)를 벌어진 쪽이 아래로 가게 축의 홈에 위에서 먼저 끼웁니다. 책상에서 축받이 뚜껑(B5)의 옆 홈에 금속 너트 M5를 넣고 볼 플런저 M5 × 8을 두세 바퀴만 물립니다. "
      "뚜껑을 나사 홈의 트인 쪽이 바깥(왼쪽)으로 오게 덮고, 드라이버를 바깥으로 10°쯤 기울여 금속 둥근머리 나사 M3 × 20 2개로 조입니다. 볼 플런저를 위에서 돌려, 볼이 다 눌려 갑자기 무거워지면 멈추고 한 바퀴 풉니다. 받친 물건을 잠시 빼고 머리를 손으로 잡아 ±40° 기울이며 선이 눌리지 않는지 봅니다.", 15.6, V_CAP,
      ops=[("fly", "H6_trunnion_clip", (0, 0, 45), 0.3, 1.6), ("carry", ["B5_tower_cap"], CAP_UP, 2.0, 6.0, 7.2),
           ("path", ["BP3n"], ((2.6, (0, -24.0, CAP_UP[2])), (3.5, CAP_UP), (6.0, CAP_UP), (7.2, (0, 0, 0)))),
           ("screw_carry", "BP3", CAP_UP, 3.8, 5.4, 6.0, 7.2, BP3_BITE)] + screws("S8", 2, 7.6, 10.6)
      + [("screw_part", "BP3", 11.0, 12.6, BP3_IN, BP3_BITE), ("screw_part", "BP3", 12.8, 13.6, 1.0, BP3_IN)],
      labels=[("축 고리(H6): 벌어진 쪽이 아래, 위에서", (0.0, -92.2, ZP + 13.0), dict(base=True, t0=0.4, t1=2.6)),
              ("금속 너트 M5: 옆 홈으로", (0.0, YC_L, ZP + 15.0 + CAP_UP[2]), dict(base=True, t0=2.6, t1=3.8)),
              ("볼 플런저 M5 × 8: 두세 바퀴만", (0.0, YC_L, ZP + 24.0 + CAP_UP[2]), dict(base=True, t0=3.8, t1=6.0)),
              ("트인 쪽이 바깥(왼쪽)", (11.0, YC_L - 4.0, ZP + 15.0), dict(base=True, t0=6.4, t1=10.9)),
              ("볼 플런저: 무거워지면 멈추고 한 바퀴 풀기", (0.0, YC_L, ZP + 21.0), dict(base=True, t0=11.0)),
              ("선 홈 덮개의 혀", (0.0, -92.0, ZP - 12.0), dict(base=True, t0=7.4, t1=11.0, side="left"))],
      note=[(12.6, "✓ 볼이 다 눌림"), (13.6, "✓ 한 바퀴 풀기 (0.2 mm 눌림)")]),
    S("F6", "F6. 모터 커넥터 꽂기",
      "감속기를 탑 입구 바로 밖에 든 채 모터 케이블의 6핀 플러그를 모터에 꽂습니다.", 5.5,
      cam((-6.0, 150.0, -188.0), 132, 24, 430),
      ops=[("lift", DRIVE, 0.0), ("drive_set", 140.0)] + [("fly", n, (0, 60, 0), 0.3, 1.6) for n in DRIVE]
      + [("drive_to", 140.0, PLUG_AT, 1.7, 2.7, "감속기 + 모터를 탑 입구 바로 밖에 들고 있기(플러그가 닿는 데까지)")]
      + [("grow", n, 3.0, 4.2) for n in BW_END]                                # the four leads end in one plug
      + [("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.55)],
      labels=[("모터 커넥터(벽 쪽)에 6핀 플러그", (-26.4, P.MOTOR_Y + PLUG_AT, P.MOTOR_BOT + 5.1), dict(base=True, t0=2.8)),
              ("모터 선: 덮개판의 구멍에서 나옴", (-33.0, P.MOTOR_Y, P.DECK_Z1 + 0.6), dict(base=True, t0=3.2, side="left"))]),
    S("F7", "F7. 감속기 넣기",
      "출력축의 평평한 면이 위를 보는지 보고, 감속기를 탑에 나란히 단단히 밉니다. 머리를 앞뒤로 천천히 돌려 출력축을 허브의 D자 구멍에 맞춥니다. 모터와 줄 사이는 약 9 mm입니다.", 10.0, V_DRIVEIN,
      ops=[("slide_drive", PLUG_AT, 0.3, 6.0), ("fly_out", "prop_block", (80, 0, 0), 7.4, 8.8)],
      labels=[("눌림 돌기(양쪽 2줄씩)", (P.GB_POCKET_X - P.GB_RIB_H, 110.0, P.GB_RIB_Z[0]), dict(base=True, t0=3.0, t1=6.4)),
              ("축받이 8.2 mm", (0.0, 90.5, ZP - 4.1), dict(base=True, t0=4.6, t1=8.0, side="left")),
              ("줄: 칸 끝 벽에 붙여 곧게 (모터와 약 9 mm)", (-P.CORD_R, P.PUL_Y, -172.0), dict(base=True, t0=0.6, t1=3.0, side="left")),
              ("모터 선 (F6에서 꽂은 채로)", (-31.0, P.MOTOR_Y, P.MOTOR_BOT + 3.0), dict(base=True, t0=6.4)),
              ("축이 들어가면 받친 물건 빼기", (26.0, 48.0, P.DECK_Z1 + 10.0), dict(base=True, t0=6.6, t1=8.6))]),
    S("F8", "F8. 허브를 감속기 축에 고정하기",
      "머리를 수평(0°)으로 두고, 틈 게이지(T1, 0.8 mm)를 허브와 탑 벽 사이에 위에서 끼웁니다. 머리를 탑 쪽으로 밀며 앞 고정나사를 살짝 조이고 게이지를 뺍니다. "
      "위 고정나사는 드라이버를 바깥(오른쪽)으로 10°쯤 기울여 단단히 조입니다. 이어서 앞 고정나사를 단단히 조이고 게이지로 틈을 다시 봅니다.", 12.6, V_HUBF,
      ops=[("opacity", "B2_deck_towers", 1.0), ("opacity", "B1_plinth_tray", 1.0),
           ("path", ["T1_gap_gauge"], ((0.3, (0, 0, 60)), (1.5, (0, 0, 0))), "틈 게이지를 허브와 탑 벽 사이에 위에서 끼우기"),
           ("screw_part", "S2b", 1.9, 3.2, 0.9, 0.6), ("fly_out", "T1_gap_gauge", (0, 0, 60), 3.6, 4.6),
           ("screw_part", "S2", 5.0, 7.0, 1.0, 0.6), ("screw_part", "S2b", 7.4, 8.8, 1.0, 0.9),
           ("path", ["T1_gap_gauge"], ((9.2, (0, 0, 60)), (10.2, (0, 0, 0))), "게이지를 다시 끼워 틈이 0.8 mm 그대로인지 보기"),
           ("fly_out", "T1_gap_gauge", (0, 0, 60), 11.0, 11.8)],
      labels=[("틈 게이지 T1 (0.8 mm)", (-8.0, P.HUB_FACE + 0.4, P.TOWER_R_TOP + 14.0), dict(base=True, t0=0.6, t1=1.9)),
              ("머리를 탑 쪽으로 지그시 밀기", (30.0, 60.0, ZP + 30.0), dict(t0=1.6, t1=3.6)),
              ("앞 고정나사(M3 × 10): 살짝", (14.5, 85.6, ZP - 4.0), dict(t0=1.9, t1=3.6)),
              ("위 고정나사(M3 × 12): 바깥으로 10°쯤 기울여 단단히", (0, 85.6, ZP + 16), dict(t0=5.0, t1=7.4, side="left")),
              ("앞 고정나사(M3 × 10): 단단히", (14.5, 85.6, ZP - 4.0), dict(t0=7.4, t1=9.2)),
              ("틈 다시 보기", (-8.0, P.HUB_FACE + 0.4, P.TOWER_R_TOP + 14.0), dict(base=True, t0=9.4, t1=11.0))],
      note=[(3.2, "✓ 앞 고정나사 살짝"), (4.6, "✓ 게이지 빼기"), (7.0, "✓ 위 고정나사 단단히"), (8.8, "✓ 앞 고정나사 단단히"), (10.4, "✓ 틈 0.8 mm 그대로")]),
    S("F9", "F9. 탑 덮개",
      "오른쪽 탑의 열린 쪽에서 안쪽 옆 홈 4곳에 금속 너트 M3를 핀셋으로 밀어 넣습니다. 탑 덮개(B3)를 대고 금속 둥근머리 나사 M3 × 12 4개로 조입니다. 감속기가 든 오른쪽 탑이 닫힙니다.", 8.6, V_BASER,
      ops=[("path", [f"S7n_{i}"], ((0.4 + 0.5 * i, (-math.copysign(9.0, x), 40.0, 0)), (0.9 + 0.5 * i, (-math.copysign(9.0, x), 0, 0)), (1.2 + 0.5 * i, (0, 0, 0))))
           for i, (x, _) in enumerate(COVER_PTS)]
      + [("fly", "B3_tower_cover", (0, 60, 0), 2.8, 4.0)] + screws("S7", 4, 4.2, 8.2),
      labels=[("금속 너트 M3 4개: 안쪽에서 옆 홈으로", (COVER_PTS[0][0], P.COVER_NUT[1], COVER_PTS[0][1]), dict(base=True, t0=0.5, t1=3.0))]),
    S("F10", "F10. 보조배터리와 문",
      "P1의 ㄱ자 머리에 마스킹 테이프로 꼬리를 답니다. 금속 단자를 비스듬히(30°쯤) 돌려 선부터 창에 밀고, 머리 끝이 벽과 나란하면 멈춥니다. 꼬리는 문 밖에 둡니다. "
      "보조배터리를 USB-C가 문 쪽으로 오게 틀 끝까지 밉니다. 스위치가 O인지 보고, 꼬리를 왼쪽으로 당겨 P1을 꺼내 꽂은 뒤 문(B4)을 닫습니다. 흔들어 덜컹거리지 않는지 봅니다.", 12.6, V_BASEL,
      ops=[("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.55), ("reshape", ["usbc_cable_out"], ["usbc_cable_in"], 2.6),
           ("fly", "bank", (0, -200, 0), 4.4, 6.2), ("reshape", ["usbc_cable_in"], ["usbc_cable"], 8.0), ("fly", "B4_battery_door", (0, -60, 0), 8.8, 9.8),
           ("opacity_at", "B2_deck_towers", 1.0, 10.2), ("opacity_at", "B1_plinth_tray", 1.0, 10.2)],
      labels=[("P1 머리는 창에 끼워 두기: 단자를 30°쯤 비스듬히", (41.3, -84.0, P.PL_Z0 + P.PL_FLOOR + 17.0), dict(base=True, t0=1.4, t1=6.2)),
              ("판스프링 기둥 4개가 배터리 윗면을 누름", (P.BANK_LEAF_X, -20.0, P.PL_Z0 + P.PL_FLOOR + P.BANK[2]), dict(base=True, t0=5.6, t1=6.8)),
              ("스위치가 O인지 보기", (P.PL_X, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=6.4, t1=7.8, side="left")),
              ("꼬리를 왼쪽으로 당겨 꺼내 배터리에 꽂기", (21.0, -88.0, P.PL_Z0 + 18.0), dict(base=True, t0=7.8, t1=9.4))],
      note=[(7.6, "✓ 스위치 O(끔)"), (10.6, "✓ 흔들어도 덜컹거리지 않음")]),
    S("G1a", "G1 (1/2). 켜고 조금 움직여 보기",
      "앞면 스위치를 I로 켭니다. 켤 때 머리가 튀지 않는지, 모터가 0° · +5° · 0°로 도는지, 안테나 스위치의 17상태가 맞는지 봅니다.", 8.0, V_NOD,
      ops=[("reshape", ["pswitch"], ["pswitch_on"], 1.4), ("nod_path", [(2.6, 0.0), (4.0, 5.0), (5.2, 5.0), (6.6, 0.0)])],
      labels=[("앞면 스위치를 I로", (P.PL_X, P.SW_Y, P.SW_Z + 8.0), dict(base=True, t0=0.6, t1=3.0))],
      note=[(2.2, "✓ 켤 때 튐 없음 (세 번)"), (6.6, "✓ 0° · +5° · 0°"), (7.2, "✓ SP16T 17상태")]),
    S("G1b", "G1 (2/2). 줄 묶기",
      "머리를 −40°(위를 보는 끝)로 보내고 모터를 켠 채 둡니다. 줄 끝을 위로 당겨 탑 윗면 높이에 표시하고, 13 mm 아래에 다시 표시합니다. "
      "줄을 뒤로 눕혀 아래 표시에 8자 매듭을 두 번 겹쳐 짓습니다. 줄을 고리 홈에 감고 매듭을 끝 블록의 틈에 밀어 넣은 뒤, +40°까지 천천히 보냈다가 되돌립니다.", 21.0,
      cam((-46, 58, -172), 156, 24, 440),
      ops=[("opacity", "B2_deck_towers", 0.35), ("opacity", "B1_plinth_tray", 0.5), ("opacity", "B3_tower_cover", 0.35),
           ("nod_path", [(0.4, 0.0), (2.6, -40.0), (13.2, -40.0), (16.2, 40.0), (18.6, -40.0), (20.4, 0.0)]),
           ("show_at", ["cord_marks"], 3.4), ("reshape", ["cord_up", "clip_top", "cord_marks"], ["cord_back", "cord_back_marks"], 6.0),
           ("show_at", ["cord_back_knot"], 7.6),
           ("reshape", ["cord_back", "cord_back_marks", "cord_back_knot"], ["cord_tied", "cord_wrap", "cord_knot"], 9.8),
           ("fly", "prop_pick", (-34.0, 0.0, 51.0), 10.2, 11.0), ("fly_out", "prop_pick", (-34.0, 0.0, 51.0), 12.0, 12.8),
           ("opacity_at", "B2_deck_towers", 1.0, 20.6), ("opacity_at", "B1_plinth_tray", 1.0, 20.6), ("opacity_at", "B3_tower_cover", 1.0, 20.6)],
      labels=[("탑 윗면 높이에 표시", (-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP), dict(base=True, t0=3.4, t1=6.0)),
              ("13 mm 아래: 매듭 자리", (-P.CORD_R, P.PUL_Y, P.TOWER_R_TOP - 13.0), dict(base=True, t0=4.2, t1=6.0, side="left")),
              ("줄을 뒤로 눕히면 상자 밖", tuple(CORD_BACK), dict(base=True, t0=6.2, t1=7.6)),
              ("8자 매듭 두 번, 끝은 3 mm", tuple(CORD_BACK), dict(base=True, t0=7.6, t1=9.8)),
              ("이쑤시개로 끝 블록의 틈에", (P.CORD_R * math.cos(math.radians(WRAP[0])), P.CORD_Y, ZP + P.CORD_R * math.sin(math.radians(WRAP[0]))),
               dict(t0=10.2, t1=13.0)),
              ("+40°: 줄이 약 30 mm 더 감기고 스프링이 늘어남", (P.SPRING_X, 30.0, P.CORD_Z + 6.0), dict(base=True, t0=13.6, t1=18.6))],
      note=[(9.4, "✓ 매듭 두 번 (−40°)"), (12.8, "✓ 매듭이 틈에 걸림"), (16.4, "✓ +40°: 스프링 30 mm 늘어남"), (20.4, "✓ 줄이 홈 · 틈에 그대로")]),
    S("G2+G3", "G2 · G3. 끄덕임과 각도 확인",
      "−40° · 0° · +40°에서 머리가 받침과 탑에 닿지 않는지, 선이 당겨지지 않는지, 줄이 홈에 있는지 봅니다. 기울기 센서의 각도와 모터 스텝으로 계산한 각도의 차는 1° 안이어야 합니다. 모터를 끄고 머리를 밀어도 0.1° 안에 있어야 합니다.", 13.0, V_NOD,
      ops=[("nod", None)]),
    S("G4", "G4. AR 표식 확인 (앱이 생긴 뒤에)",
      "앱의 AR 화면에서 1 m쯤 떨어져 앞면의 표식 ID 10과 11이 잡히는지 봅니다. 앱을 만든 뒤에 하는 일이라, 지금은 건너뛰어도 됩니다.", 6.5,
      cam((60.0, 12.0, -185.0), 10, 8, 600),
      ops=[("orbit", 24.0)],
      labels=[("ID 10", (P.PL_X, P.MARK_Y[0], P.MARK_Z + 14.0), dict(base=True, t0=0.8, side="left")),
              ("ID 11", (P.PL_X, P.MARK_Y[1], P.MARK_Z + 14.0), dict(base=True, t0=1.6))],
      note=[(2.4, "✓ ID 10 잡힘"), (3.4, "✓ ID 11 잡힘")]),
    S("G5", "G5. 머리 덮개 씌우기",
      "뚜껑 모서리의 플라스틱 나사 M3 × 15 4개만 풀고 뚜껑은 들지 않습니다. 처마 밑 판(H22) 2장을 앞과 뒤에서 수평으로 밀어 넣고, 핀을 뚜껑 앞뒤의 작은 구멍에 꽂습니다. "
      "덮개(H21)를 세로 이음선이 뒤로 가게 곧게 내려 씌우고, 드라이버를 모서리 바깥으로 10°쯤 기울여 같은 나사 4개로 다시 조입니다.", 11.8, V_COVER,
      ops=[("screw", f"N1_{i}", 0.3 + 0.45 * i, 0.7 + 0.45 * i, 0.0, 1.0) for i in range(4)] + [("hide_at", [f"N1_{i}" for i in range(4)], 2.1),
           ("path", ["H22_cover_soffit"], ((2.3, (60.0, 0, 4.5)), (3.4, (0, 0, 4.5)), (3.8, (0, 0, 0)))),
           ("path", ["H22_cover_soffit_back"], ((2.6, (-60.0, 0, 4.5)), (3.7, (0, 0, 4.5)), (4.1, (0, 0, 0)))),
           ("fly", "H21_head_cover", (0, 0, 210), 4.3, 6.9)] + screws("N1c", 4, 7.2, 10.4),
      labels=[("처마 밑 판: 수평으로 밀어 넣고 핀을 꽂기", (66.0, 0.0, Z_TOP + 1.0), dict(t0=2.3, t1=4.6, side="left")),
              ("덮개는 곧게 내리기 (날개와 틈 1.2 mm)", ("on", "H21_head_cover", (60.0, 60.0, 40.0)), dict(t0=4.6, t1=7.0)),
              ("같은 나사를 덮개 모서리 구멍으로", (P.LID_SX, P.LID_SY, Z_TOP + 6.0), dict(t0=7.2))]),
    S("G6", "G6. 덮개를 씌운 채 끄덕여 보기",
      "덮개를 씌운 채 −40° · 0° · +40°로 보내, 덮개가 받침과 탑에 닿지 않는지 봅니다.", 8.0, V_NODC,
      ops=[("nod_path", [(0.6, 0.0), (2.2, -40.0), (3.0, -40.0), (5.4, 40.0), (6.2, 40.0), (7.6, 0.0)])],
      note=[(2.4, "✓ −40°"), (4.4, "✓ 0°"), (5.6, "✓ +40°")]),
    S("G7", "G7. 보정표 만들기",
      "덮개를 씌운 채 보정 절차대로 보정표를 만듭니다. 덮개가 신호에 주는 영향까지 표에 함께 담기 위해서입니다.", 7.0, cam((0.0, 20.0, -84.0), 26, 14, 660),
      ops=[("orbit", 40.0)],
      labels=[("안테나 17개는 덮개 안쪽", ("on", "H21_head_cover", (40.0, -50.0, 40.0)), dict(t0=1.0))]),
    S("G8", "G8. 상자 온도 확인",
      "30분 넘게 캡처하며 단계 C10에서 넣은 열전대로 상자 안 온도를 잽니다. 45 °C 아래면 됩니다(추정한 목표). "
      "열전대가 없으면 CM4, AX210, Pico에 든 온도 센서로 대신 봅니다.", 7.5, V_HOT,
      ops=[("opacity", n, 0.22) for n in SEE_IN] + [("orbit", 30.0)] + [("opacity_at", n, 1.0, 7.2) for n in SEE_IN],
      labels=[("CM4 · AX210", (30.0, -46.0, Z_CTOP + 6.0), dict(t0=0.8, side="left")), ("Pico", (48.0, 34.0, -126.0), dict(t0=1.4))],
      note=[(3.0, "✓ 30분 캡처"), (4.6, "✓ 상자 안 45 °C 아래 (추정한 목표)")]),
    S("G9", "G9. 끄기",
      "앱이나 sudo poweroff로 먼저 끄고, 30초쯤 뒤에 앞면 스위치를 O로 둡니다. 바로 스위치를 끄면 microSD 카드가 상할 수 있습니다.", 7.0,
      cam((P.PL_X - 6.0, P.SW_Y - 34.0, P.SW_Z + 14.0), 16, 12, 300),
      ops=[("reshape", ["pswitch_on"], ["pswitch"], 4.4)],
      labels=[("앞면 스위치를 O로", (P.PL_X, P.SW_Y, P.SW_Z + 12.0), dict(base=True, t0=4.0))],
      note=[(0.8, "✓ 프로그램으로 먼저 끄기"), (2.4, "✓ 30초 기다리기"), (4.6, "✓ 스위치 O")]),
    S("완성", "완성: 가로 23.8 cm · 앞뒤 16 cm · 높이 31.1 cm, 약 2.6 kg",
      "가구 위에 세우면 폰 카메라가 앞면의 표식 2장으로 수신기의 자리와 방향을 잽니다. 받침 안의 스프링이 줄로 머리를 늘 뒤로 당깁니다. 크기와 무게는 계산값입니다.", 8.0, V_DONE,
      ops=[("orbit", 70.0)]),
    S("랜선", "조립한 뒤에 개발할 때: 창 덮개를 빼고 랜선 꽂기",
      "상자 앞벽의 창 덮개(H24)는 오른쪽 손잡이(세로로 선 턱)를 당기면 빠집니다. 랜선을 꽂으면 뚜껑을 열지 않고 CM4에 들어가 개발을 이어 갈 수 있습니다. "
      "끝나면 덮개를 왼쪽 턱부터 다시 끼웁니다.", 9.0, cam((62.0, -30.0, -128.0), -28, 12, 300),
      ops=[("unhook", "H24_window_cover", (42.0, 0.0, 0.0), (0.0, 1.0, 0.0), -28.0, 1.2, 2.0, 3.0),
           ("hide_at", ["usb_plug_a", "usb_pico", "usb_pico_end"], 4.2), ("fly", "prop_lan_plug", (60.0, 0, 0), 4.6, 6.0)],
      labels=[("오른쪽 손잡이를 당겨 빼기", (P.BX, P.WIN_Y[1], P.WIN_Z[1] - 14.0), dict(t0=0.6, t1=2.2)),
              ("산 U1(RI-LE)은 선이 랜 단자 앞을 지남: LE-LE로 바꾸기", (P.BX - 2.0, -36.0, P.WIN_Z[0] + 8.0), dict(t0=2.5, t1=4.4)),
              ("랜선", ("on", "prop_lan_plug", (96.0, -28.4, -132.0)), dict(t0=5.0))]),
    S("H1", "H1. 벽 거치대에 흡착판 달기 (벽에 걸 때만)",
      "거치대(W1) 앞면의 육각 홈에 금속 육각 볼트 M6 × 10 2개를 끼우고, 뒤에서 흡착판을 돌려 조입니다. 볼트는 홈에 물려 돌지 않아 스패너가 필요 없습니다. "
      "위 흡착판은 레버가 위로, 아래 흡착판은 레버가 아래로 가게 놓습니다. 레버가 둘 다 끝까지 눕는지 봅니다.", 12.6, V_CUPS,
      ops=[("hide_all", None), ("show", ["W1_wall_bracket"]),
           ("fly", "S10_0", (45, 0, 0), 0.4, 1.3), ("fly", "S10_1", (45, 0, 0), 0.9, 1.8),
           ("fly", "cup_0_loose", (-40, 0, 0), 2.2, 4.4), ("ring_turn", "cup_0_loose", -720.0, 0.0, 2.2, 4.4), ("reshape", ["cup_0_loose"], ["cup_0", "cup_lever_0"], 4.5),
           ("fly", "cup_1_loose", (-40, 0, 0), 4.8, 7.0), ("ring_turn", "cup_1_loose", -720.0, 0.0, 4.8, 7.0), ("reshape", ["cup_1_loose"], ["cup_1", "cup_lever_1"], 7.1),
           ("lever", CUP_LEVERS, [(7.8, 0.0), (9.0, 1.0), (10.4, 1.0), (11.6, 0.0)])],
      labels=[("볼트는 앞에서 육각 홈에", (P.WALL_X + 6.0, WALL_YC, CUP_Z[1]), dict(t0=0.6, t1=2.2)),
              ("뒤에서 흡착판을 돌려 조임", (P.WALL_X - 20.0, WALL_YC, CUP_Z[0]), dict(side="left", t0=2.4, t1=4.5)),
              ("위 흡착판: 레버가 위로", (P.WALL_X - 4.0, WALL_YC, CUP_Z[0] + P.CUP_PIN), dict(side="left", t0=4.5)),
              ("아래 흡착판: 레버가 아래로", (P.WALL_X - 4.0, WALL_YC, CUP_Z[1] - P.CUP_PIN), dict(side="left", t0=7.1)),
              ("레버가 지나는 홈", (P.WALL_X + 6.0, WALL_YC + P.LEVER_NOTCH[0] / 2.0, CUP_Z[0] + 24.0), dict(t0=7.8))]),
    S("H2", "H2. 벽에 눌러 붙이고 레버로 잠그기",
      "벽과 흡착판의 물기와 먼지를 닦고, 레버를 세운 채 눌러 붙인 다음 레버를 눕혀 잠급니다. 거치대의 위쪽을 손으로 세게 당겨 봅니다.", 9.0, V_STICK,
      ops=[("show", ["wall"]),
           ("carry", ON_BRACKET, (80, 0, 0), 0.0, 0.8, 2.6, "흡착판을 단 거치대를 벽에 눌러 붙이기 (레버는 세운 채)"),
           ("lever", CUP_LEVERS[:1], [(3.4, 0.0), (4.6, 1.0)]), ("lever", CUP_LEVERS[1:], [(4.8, 0.0), (6.0, 1.0)])],
      labels=[("위 레버를 위로 눕혀 잠금", (P.WALL_X - 10.0, WALL_YC, CUP_Z[0] + P.CUP_PIN + 32.0), dict(t0=3.4)),
              ("아래 레버를 아래로 눕혀 잠금", (P.WALL_X - 10.0, WALL_YC, CUP_Z[1] - P.CUP_PIN - 32.0), dict(t0=4.8)),
              ("이 위쪽을 세게 당겨 봄", (P.WALL_X + 6.0, WALL_YC + 40.0, CUP_Z[0] + 24.0), dict(t0=6.6))]),
    S("H3", "H3. 안전끈 걸기",
      "위쪽 두 귀퉁이의 구멍에 끈을 꿰어, 수건걸이처럼 벽에 박힌 것에 묶습니다. 흡착판이 버티는 "
      "힘이 판매 글에 없어서 끈을 꼭 함께 씁니다.", 8.0, V_CORD,
      ops=[("show", ["towel_rail"]), ("grow", "lanyard", 1.0, 5.6), ("show_at", ["lanyard_knots"], 5.6)],
      labels=[("수건걸이처럼 벽에 박힌 것", (P.WALL_X + 17.0, WALL_YC + 60.0, 118.0)),
              ("위쪽 두 귀퉁이의 구멍", (P.WALL_X + 6.0, WALL_YC + 44.0, CUP_Z[0] + 19.0), dict(t0=0.6))]),
    S("H4", "H4. 수신기 얹기",
      "받침 바닥의 구멍을 선반의 돌기 2개에 맞춰 위에서 내려놓습니다. 앞면이 방을 보는 한 방향으로만 맞습니다. 머리를 ±40°로 끄덕여 "
      "닿는 곳이 없는지 봅니다.", 12.0, V_WALL,
      ops=[("show_final", None), ("whole_fly", (0, 0, 120), 0.8, 3.6), ("nod_path", [(5.0, 0.0), (6.8, -40.0), (9.8, 40.0), (11.6, 0.0)])],
      labels=[("선반의 돌기 2개", (P.PEG_PTS[1][0], P.PEG_PTS[1][1], P.PL_Z0 + 4.0), dict(t0=0.4, t1=3.2))]),
]

INTRO_TEXT = ("조립에 쓰는 부품을 하나씩 봅니다. 왼쪽 3D 모양은 판매 페이지의 도면과 사진에 맞춰 그렸고, 평평한 면에는 그 사진을 펴서 붙였습니다. "
              "오른쪽 사진은 판매 페이지 사진입니다(우리 부품 사진이 아님). 수량은 수신기 1대 기준입니다.")
INTRO_TEXT_PRINT = ("직접 출력하는 부품을 하나씩 봅니다. 왼쪽 3D 모양은 설계값으로 그린 그림입니다. 출력 부품은 사진 대신 출력 판과 크기를 적었습니다. "
                    "수량은 수신기 1대 기준입니다.")


def intro_steps():
    """P1..P6: the parts introduction (parts_intro_cards.py), one card per part."""
    import parts_intro_cards as IP
    out = []
    for code, title, kind, entries, dur in IP.steps():
        st_ = S(code, title, INTRO_TEXT_PRINT if kind == IP.PRINT else INTRO_TEXT, dur, V_FRONT)
        st_["intro"] = True
        out.append(st_)
    return out


for st_ in STEPS:                                                       # long enough to read the caption and what to mind
    st_["care"] = CARE.get(st_["code"], ())
    st_["dur"] = max(st_["dur"], round(1.0 + len(st_["text"] + "".join(st_["care"])) / READ, 1))
STEPS[1:1] = intro_steps()


def measure_steps():
    """M1..M6: where to measure a bought part that does not fit the plate drawn around it
    (measure_cards.py), one card per part, between the parts introduction and 시작. The step list is made here, at import;
    the points of the dimension lines come from the scene after build() (measure_intro())."""
    import measure_cards as MC
    out = []
    for code, title, text, cards, dur in MC.steps():
        st_ = S(code, title, text, dur, V_FRONT)
        st_["intro"] = True
        st_["measure"] = True
        out.append(st_)
    return out


def measure_intro():
    """code -> dict(title, kind, dur, cards) of the M steps, with the dimension lines on the parts (after build())."""
    import measure_cards as MC
    return {code: dict(title=title, kind=MC.MEASURE, dur=dur, cards=cards)
            for code, title, text, cards, dur in MC.steps()}


_FIRST = next(i for i, st_ in enumerate(STEPS) if st_["code"] == "시작")
STEPS[_FIRST:_FIRST] = measure_steps()
