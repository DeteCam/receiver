"""The film of the first bench test: do both ports of the AX210 give CSI, and does their phase difference stand still?  The steps
have the order of csi_capture/첫_관문_시험.md.  What the screens show comes from the real program with a made-up card
(record_test_screens.py), so the numbers are examples and not measured."""
import json
import os

import numpy as np
from PIL import Image

import desk_parts as D
import desk_screens as S
from assembly_overlay import Pen
from assembly_views import cam, corners, fit_view
from desk_play import T, hop, moved_to, ramp, shift, then, turn
from desk_scene import ANTENNAS, BRACKET_WORK, CHARGER, LENS, READER, ROUTER, WAVES, build as build_scene, camera_at, lay_cables
from parts_common import SOCKETS
from scene_style import HERE

NAME = "첫_시험_AX210_두_단자"
with open(os.path.join(HERE, "first_test_screens.json"), encoding="utf-8") as _f:
    RUNS = json.load(_f)

# ---------------------------------------------------------------- where the parts are worked on
YC, ZK = (D.AY0 + D.AY1) / 2.0, D.ZT + 0.4
KIT_WORK = then(turn("x", 180.0, (0.0, YC, ZK)), shift(-182.0, 44.0, -23.0))            # the adapter alone, its sockets up
FLIP_AT, FLIP_BY = (0.0, -46.0, -132.85), np.array([-193.0, 46.0, -12.4])
BOARD_WORK = then(turn("x", 180.0, FLIP_AT), shift(*FLIP_BY))                           # the board upside down
LAID = shift(*BRACKET_WORK)                                                             # the bracket on its edge on the desk
BOOT_SWITCH = (D.CX0 + 68.8, D.CY1 - 51.0, D.Z_CTOP + 5.0)
BOARD = ("board", "cm4", "sink", "memory")
KIT = ("kit", "card", "screw", "driver", "plug_A", "plug_B")
TILT = -22.0


def all_at(rigs, m):
    return {r: m for r in rigs}


def slid(axis_at, s, tilt):
    """A card on its way into a socket: s mm out of it along its own length, tilted about its contacts."""
    a = np.radians(-tilt)
    return then(turn("y", tilt, axis_at), shift(-s * np.cos(a), 0.0, -s * np.sin(a)))


# ---------------------------------------------------------------- what is on the desk in which step
TABLE = ["desk"]
ON_BOARD = ["board", "cm4", "sink", "memory"]
KIT_ONLY = ["adapter", "card", "screw", "plug_A", "plug_B", "bracket"]
KIT_ITEMS = KIT_ONLY + ["cable_A", "cable_B"]
AERIAL = ["box", "bracket_tapes", "foot_A", "stick_A", "foot_B", "stick_B"]
SETUP = TABLE + ["books"] + ON_BOARD + KIT_ITEMS + ["tape"] + AERIAL
CABLES = ["power", "power_cable", "charger", "strip", "lan", "lan_cable"]
ROOM = SETUP + CABLES + ["room", "laptop"]

V_ALL = fit_view(corners((-170.0, -235.0, D.Z_DESK), (110.0, 240.0, D.Z_DESK + 130.0)) + [(500.0, 240.0, D.Z_DESK + 215.0)], 205, 27, (40, 92, 1240, 575))
V_PARTS = cam((-215.0, -5.0, -175.0), 180, 52, 640)
V_LAPTOP = cam((390.0, 215.0, -135.0), 158, 30, 640)
V_KIT = cam((-203.0, 3.0, -156.0), 214, 40, 185)
V_CABLES = cam((-206.0, -34.0, -156.0), 206, 46, 290)
V_BOOKS = cam((0.0, -46.0, -128.0), 212, 42, 280)
V_FLIP = cam((-185.0, 0.0, -145.0), 208, 44, 330)
V_LAY = cam((-95.0, -32.0, -128.0), 206, 30, 470)
V_FRONT = cam((-32.0, -46.0, -137.0), 187, 7, 250)
V_AERIAL = fit_view(corners((-165.0, -225.0, D.Z_DESK), (60.0, 20.0, D.JACK_Z + 180.0)), 214, 18, (40, 84, 1240, 590))
V_PLUGS = cam((-12.0, 20.0, -140.0), 158, 33, 590)
V_TWO = fit_view(corners((-330.0, -850.0, D.Z_DESK), (-60.0, 0.0, D.JACK_Z + 180.0)), 194, 26, (40, 92, 800, 590))
V_WALK = fit_view(corners((-156.0, -2450.0, D.Z_DESK - 330.0), (200.0, 330.0, D.Z_DESK + 960.0)), 183, 9, (40, 70, 1240, 334))


def v_room(metres):
    """The desk on the left and the sender that far away on the right, over the terminal and the plot."""
    return fit_view(corners((ANTENNAS[0], ANTENNAS[1] - 1000.0 * metres - 160.0, D.Z_DESK - 60.0 - 40.0 * metres), (ANTENNAS[0] + 200.0, 230.0, D.Z_DESK + 250.0)), 183, 13,
                    (40, 88, 1240, 330))


def waves(t, source, reach, speed, every, t0=0.0, t1=1e9, to=None):
    """Rings that run from the source, or arcs that run from it to a place."""
    out = {}
    for i in range(int((t - t0) / every) + 1):
        r = (t - t0 - i * every) * speed
        if t >= t0 and t0 + i * every < t1 and 20.0 < r < reach:
            out[f"wave{i % WAVES}"] = (source, r, 0.85 * (1.0 - r / reach) ** (0.6 if to is None else 0.25) + 0.05, to)
    return out


# ---------------------------------------------------------------- the steps
def put_card_in(t):
    s, tilt = ramp(t, 1.2, 3.6, 34.0, 0.0), ramp(t, 4.6, 5.8, TILT, 0.0)
    card = then(slid((D.CARD[0] + 30.0, YC, D.CARD[2] + 0.4), s, tilt), KIT_WORK)
    down = ramp(t, 6.6, 7.8, -40.0, -2.4) + ramp(t, 8.0, 9.6, 0.0, 2.4)
    spin = turn("z", ramp(t, 8.0, 9.6, 0.0, 900.0), (*D.CARD_SCREW, 0.0))
    away = ramp(t, 10.0, 10.8, 0.0, -90.0)
    return {"kit": KIT_WORK, "card": card, "screw": then(spin, shift(0.0, 0.0, down), KIT_WORK),
            "driver": then(spin, shift(0.0, 0.0, down + away), KIT_WORK)}


def put_plugs_on(t):
    out = all_at(KIT, KIT_WORK) | {"bracket": LAID}
    for nm, t0 in (("A", 1.2), ("B", 4.6)):
        up = ramp(t, t0, t0 + 1.6, -26.0, -2.2) + ramp(t, t0 + 1.9, t0 + 2.3, 0.0, 2.2)
        side = ramp(t, t0, t0 + 1.4, 16.0 if nm == "B" else -16.0, 0.0)
        out["plug_" + nm] = then(shift(0.0, side, up), KIT_WORK)
        out["hose_" + nm] = shift(0.0, -side, -up)
    return out


def put_cm4_on(t):
    return {"cm4": then(turn("x", ramp(t, 3.4, 4.2, 5.0, 0.0), (0.0, -28.0, -131.0)), shift(0.0, 0.0, ramp(t, 1.2, 3.2, 46.0, 2.4) + ramp(t, 3.4, 4.4, 0.0, -2.4)))}


def put_sink_on(t):
    return {"sink": shift(0.0, 0.0, ramp(t, 0.8, 2.8, 40.0, 0.0))}


def turn_board(s):
    """s = 0: on the books, 1: upside down in front of them."""
    return then(turn("x", 180.0 * s, FLIP_AT), shift(*(s * FLIP_BY)), shift(0.0, 0.0, 62.0 * float(np.sin(np.pi * s))))


def put_memory_in(t):
    m = turn_board(float(ramp(t, 0.6, 3.0)))
    return all_at(BOARD, m) | {"memory": then(shift(ramp(t, 4.2, 6.2, -34.0, 0.0), 0.0, 0.0), m)}


def put_kit_in(t):
    s, tilt = ramp(t, 1.0, 3.4, 60.0, 0.0), ramp(t, 4.2, 5.6, -20.0, 0.0)
    kit = then(slid((D.AX1, YC, ZK), s, tilt), BOARD_WORK)
    return all_at(BOARD, BOARD_WORK) | all_at(KIT, kit) | all_at(("hose_A", "hose_B"), kit @ np.linalg.inv(BOARD_WORK)) | {"bracket": LAID}


def lay_on_books(t):
    m = turn_board(1.0 - float(ramp(t, 0.8, 3.6)))
    return all_at(BOARD + KIT, m) | {"bracket": LAID}


def raise_antennas(t):
    f = float(ramp(t, 0.6, 2.4))
    lift = then(shift(*((1.0 - f) * BRACKET_WORK)), shift(0.0, 0.0, hop(t, 0.6, 2.4, 40.0)))
    out = {"bracket": lift}
    for nm, t0 in (("A", 3.8), ("B", 5.6)):
        x, y, z = D.JACKS[nm]
        spin = turn("x", ramp(t, t0 + 0.7, t0 + 1.7, 540.0, 0.0), (0.0, y, z))
        near = shift(ramp(t, t0, t0 + 0.8, -70.0, -5.0) + ramp(t, t0 + 0.7, t0 + 1.7, 0.0, 5.0), 0.0, 0.0)
        bend = turn("y", ramp(t, t0 + 2.0, t0 + 2.9, -90.0, 0.0), (x - D.HINGE[0], y, z + D.HINGE[2]))
        out["foot_" + nm] = then(spin, near)
        out["stick_" + nm] = then(bend, spin, near)
    return out


def plug_in(t):
    return {"lan": shift(ramp(t, 1.0, 2.8, 60.0, 0.0), 0.0, 0.0), "power": shift(ramp(t, 4.4, 6.2, -60.0, 0.0), 0.0, 0.0)}


# ---------------------------------------------------------------- the parts, laid out in front of the books
LYING = np.array([[0.0, 1.0, 0.0, 0.0], [0.0, 0.0, -1.0, 0.0], [-1.0, 0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]])      # the power supply on its back


PARTS_BY = (-15.0, -62.0, -5.5)                    # the plugs and the bracket, from where they lie in step 2


def lay_parts(t):
    kit = then(turn("x", 180.0, (0.0, YC, ZK)), shift(-222.0, 44.0 + 128.0, -23.0))
    out = {"cm4": shift(-140.0, 45.4 + 150.0, -31.4), "sink": shift(-140.0, 45.4 + 85.0, -36.4), "board": shift(-150.0, 46.0, -23.0),
           "kit": kit, "card": then(turn("x", 180.0, (0.0, -44.0, -141.0)), shift(-222.0, 44.0 + 78.0, -20.9)),
           "memory": then(turn("x", 180.0, (0.0, -48.5, -134.7)), shift(-196.0, 48.5 - 14.0, D.Z_DESK + 135.1)),
           "bracket": then(LAID, shift(*PARTS_BY[:2], 0.0)), "reader": shift(*(np.array([-228.0, 6.0, D.Z_DESK + 4.6]) - READER)),
           "charger": LYING @ shift(*-CHARGER), "power": shift(-159.0 - D.POWER_AT[0], -190.0 - D.POWER_AT[1], D.Z_DESK - D.POWER_AT[2] + 3.5),
           "lan": then(turn("z", 0.0), shift(-276.0 - D.LAN_AT[0], -190.0 - D.LAN_AT[1], D.Z_DESK - D.LAN_AT[2] + 5.0))}
    out["charger"][:3, 3] += [-140.0, -102.0, D.Z_DESK]
    for nm in "AB":
        x0, y0, z0 = D.JACKS[nm]
        flat = then(turn("z", -90.0, (x0, y0, 0.0)), shift((-300.0 if nm == "A" else -325.0) - x0, -10.0 - y0, D.Z_DESK + 6.2 - z0))
        out["foot_" + nm] = flat
        out["stick_" + nm] = then(turn("y", -90.0, (x0 - D.HINGE[0], y0, z0 + D.HINGE[2])), flat)
        out["plug_" + nm] = then(KIT_WORK, shift(*PARTS_BY))
    return out


def tag(words, x, y, z=None):
    return (words, (x, y, D.Z_DESK + 8.0 if z is None else z), dict(tag=True, t0=0.8))


# ---------------------------------------------------------------- what the screens show
HOST = "detecam@detecam-01:~$ "
ON_CM4 = "CM4에 접속한 창: /opt/detecam/receiver/daemon"
RECORD = "sudo python3 record_two_ports.py "
FAST = 8.0                                         # a minute of the test takes 60 / FAST seconds in the film
LOW = 336.0                                        # the terminal and the plot begin here


def typing(command, t0):
    return t0 + len(command) / S.TYPED_PER_S + 0.3


def ticks(*spans):
    return [t for a, b in spans for t in np.arange(a, b, 1.0 / 15.0)]


def run(name, command, note, t0=0.6, fast=FAST, word=None, title="두 안테나의 위상 차", bottom=590.0):
    """The terminal and the plot of a recorded run.  Gives (what draws them, when they change, when the run begins, its end)."""
    begin = typing(command, t0) + 0.4
    end, r = begin + 60.0 / fast, RUNS[name]
    lines = [(0.0, "dim", "# " + note), (t0, "$", "$ ", command)] + S.screen(r["lines"], begin, fast)

    def draw(d, t):
        S.terminal(d, (40, LOW, 716, bottom), ON_CM4, lines, t, 13.0)
        S.phase_plot(d, (728, LOW, 1240, bottom), r["points"] if t >= begin else [], (t - begin) * fast, title, word=word if t >= end else None)
        f = S.font(15, True)
        s = f"{min(60.0, max(0.0, (t - begin) * fast)):.0f}초" + (f"  ({fast:.0f}배 빠르게)" if begin <= t < end else "")
        d.text((1226 - d.textlength(s, font=f), bottom - 252), s, font=f, fill=(70, 80, 100, 255)) if t < end else None
    return draw, ticks((t0, begin + 0.1), (begin, end + 0.2)), begin, end


def big_terminal(title, lines, bottom=575.0, size=15.0):
    return lambda d, t: S.terminal(d, (70, 96, 1210, bottom), title, lines, t, size)


PREPARE = "python3 daemon/pi_setup/prepare_card.py --role receiver"
CARD_LINES = [(0.0, "dim", "# 노트북에서, receiver 저장소 폴더에서"), (0.8, "$", "$ ", PREPARE)]
CARD_LINES += [(3.6, k, w) for k, w in (
    ("", ""), ("good", "The card is ready (receiver, image of 2026-04-13, commit d4fef7c313)."), ("", ""),
    ("", "    card              /media/me/bootfs"), ("", "    serial number     DC-01"),
    ("key", "    6-digit number    482913      write it under the base now: it is not shown again"), ("", ""),
    ("", "Eject the card, put it into the Raspberry Pi, connect the network cable and switch it on."),
    ("", "It downloads and installs the program by itself. To watch:"), ("", ""), ("", "    ssh detecam@detecam-01.local"),
    ("", "    journalctl -fu detecam-setup"))]

BOOT_LINES = [(0.0, "dim", "# 전원을 켜고 2분쯤 뒤, 같은 공유기에 붙은 노트북에서"), (0.6, "$", "$ ", "ssh detecam@detecam-01.local"),
              (2.2, "$", HOST, "journalctl -fu detecam-setup"), (3.8, "", "Program: receiver d4fef7c31389b5b4d64b6e89892579f1da0aa1cb"),
              (4.6, "dim", "  (내려받고 설치하는 동안 기다립니다. 켠 뒤 여기까지 3분쯤, 추정)"),
              (6.0, "", "Taking the driver and VesperCSI from csi_capture/prebuilt/6.12.75+rpt-rpi-v8."),
              (6.8, "good", "The CSI driver is running, and the AX210 is ready."), (7.6, "good", "Done. detecam-receiver.service is active."),
              (8.6, "dim", "# 이 두 줄이 나오면 보드가 AX210을 알아본 것입니다. Ctrl-C로 보기를 멈춥니다"),
              (9.2, "dim", "# 재는 프로그램은 이 폴더에 있습니다"), (9.6, "$", HOST, "cd /opt/detecam/receiver/daemon")]

SCAN = "sudo python3 list_devices.py --mine 카메라_주소"
REST_LINES = [(0.0, "dim", "# 공유기가 40 MHz를 쓰면 한 번 더 (위 40+ / 아래 40-)"), (0.4, "$", "$ ", RECORD + "공유기_주소 --channel 6 --width 40+"),
              (3.4, "good", "PASS: Both ports give CSI, and their phase difference stood still."),
              (3.9, "dim", "# 5 GHz도 1분씩: 채널 36, 그다음 149"), (4.1, "$", "$ ", RECORD + "공유기_주소 --channel 36 --width 80"),
              (7.1, "good", "PASS: Both ports give CSI, and their phase difference stood still."),
              (7.6, "dim", "# 마지막으로 주변 기기를 찾아 카메라를 가려내는지 (5분 안팎, 어림한 값)"), (7.8, "$", "$ ", SCAN),
              (10.6, "", "2.4 GHz channel 1, 20 MHz | 12.4 packets/s | other 0.08"), (11.2, "good", "2.4 GHz channel 6, 20 MHz | 48.0 packets/s | camera 0.91 <- mine"),
              (11.8, "", "5 GHz channel 149, 80 MHz | 31.7 packets/s | unsure 0.42")]

GREEN, RED, AMBER, GREY = (32, 135, 70), (200, 52, 42), (205, 120, 20), (96, 104, 122)
WHAT_NEXT = [(GREEN, "PASS", "두 단자가 위상을 냅니다. 공유기와 카메라 1 · 3 · 6 m에서 모두 나오면\n어댑터를 51 mm에서 자르고 조립을 이어 갑니다"),
             (RED, "FAIL: ... moves", "사람과 물건을 멈추고 다시 잽니다. 세 번 이어지면 자르지 말고 멈춥니다"),
             (RED, "FAIL: Only one port", "전원을 끄고, 케이블이 '딸깍' 끼워졌는지와 안테나 조임을 봅니다"),
             (AMBER, "TOO FEW", "패킷이 모자랍니다. 노트북에서 ping을 보내 공유기를 바쁘게 합니다"),
             (AMBER, "ALIKE", "두 안테나의 세기가 같아 가려낼 수 없습니다. 하나를 몇 cm 옮기고 다시 잽니다"),
             (GREY, "NOTHING", "주소와 채널이 맞는지 봅니다. 송신기는 1 m 넘게 떼어 둡니다")]


def idle_screen():
    img = Image.new("RGB", (960, 640), (52, 78, 118))
    d = Pen(img)
    d.polygon([(0, 427), (0, 300), (180, 190), (330, 300), (470, 230), (640, 330), (640, 427)], (40, 60, 94, 255))
    d.rectangle((0, 0, 640, 20), fill=(24, 28, 38, 255))
    return img


def laptop_screen():
    img = Image.new("RGB", (960, 640), (38, 44, 62))
    S.terminal(Pen(img), (24, 20, 616, 404), "터미널", [(0.0, k, w) for _, k, w in RUNS_SHORT], 1.0, 14.0)
    return img


RUNS_SHORT = S.screen(RUNS["router"]["lines"], 0.0, 1.0)


def build():
    build_scene(laptop_screen(), idle_screen())
    at = {nm: (x - 2.4, y, z - 0.6) for nm, (x, y, z) in SOCKETS.items()}
    lay_cables("kit_cable", {nm: moved_to(KIT_WORK, p) for nm, p in at.items()}, D.Z_DESK + 6.0, BRACKET_WORK)
    lay_cables("board_cable", {nm: moved_to(BOARD_WORK, p) for nm, p in at.items()}, D.Z_DESK + 25.0, BRACKET_WORK)
    lay_cables("part_cable", {nm: np.array(moved_to(KIT_WORK, p)) + PARTS_BY for nm, p in at.items()}, D.Z_DESK + 3.0, BRACKET_WORK + [*PARTS_BY[:2], 0.0])


def room_with(metres):
    return {"camera": shift(*camera_at(metres))}


def router_minute(t, begin, end):
    return {"waves": waves(t, ROUTER + [0.0, 0.0, 120.0], 2130.0, 1100.0, 0.42, begin, end, ANTENNAS)}


def camera_minute(a, b, begin, end):
    """The camera is carried from a to b metres, and sends while the minute runs."""
    def moves(t):
        x = float(ramp(t, 0.0, 1.0, a, b))
        lens = camera_at(b) + LENS
        return {"camera": shift(*camera_at(x)), "waves": waves(t, lens, 1000.0 * b - 20.0, 380.0 * b + 300.0, 0.42, begin, end, ANTENNAS)}
    return moves


def walker(begin, end):
    def moves(t):
        y = ANTENNAS[1] - 1000.0 + 620.0 * np.cos(1.1 * max(0.0, t - begin))
        return router_minute(t, begin, end) | {"person": shift(120.0, float(y), D.Z_DESK - 730.0)}
    return moves


ONE = [n for n in ROOM if n not in ("foot_B", "stick_B")]
ROUTER_ROOM = ROOM + ["router", "shelf"]
BEFORE = [n for n in ROOM if n != "laptop"] + ["laptop_idle"]

_router = run("router", RECORD + "공유기_주소 --channel 6", "공유기가 보낸 신호를 1분 동안 받기", word="합격")
_one = run("one", RECORD + "공유기_주소 --channel 6 --note 안테나_하나", "안테나 하나를 빼고 1분", fast=10.0)
_cam1 = run("camera1", RECORD + "카메라_주소 --channel 6 --note 1m", "우리 카메라, 1 m", fast=12.0, word="합격")
_cam3 = run("camera3", RECORD + "카메라_주소 --channel 6 --note 3m", "우리 카메라, 3 m", fast=15.0, word="합격")
_cam6 = run("camera6", RECORD + "카메라_주소 --channel 6 --note 6m", "우리 카메라, 6 m", fast=15.0, word="합격")
_moving = run("moving", RECORD + "공유기_주소 --channel 6", "재는 동안 사람이 지나가면", fast=10.0, word="불합격")

STEPS = [
    T("시작", "첫 시험: AX210이 두 안테나의 위상을 내는지 보기",
      "상자에 넣기 전에 책상 위에서 하는 시험입니다. 부품의 모양과 자리는 설계값이고, 화면에 나오는 측정값은 흉내 낸 신호로 만든 예시입니다.",
      9.0, V_ALL, BEFORE, labels=[("CM4와 방열판", (0.0, -45.0, -120.0), dict(side="left")), ("안테나 2개", (-150.0, -185.0, 40.0)), ("책 두 권", (-62.0, 60.0, -140.0), dict(side="left"))], orbit=-14.0),
    T("원리", "무엇을 보나: 두 안테나에 닿는 때의 차이",
      "전파는 두 안테나에 조금 다른 때에 닿습니다. 이 어긋남(위상 차)으로 방향을 계산합니다. 아무것도 움직이지 않으면 1분 내내 그대로여야 합격입니다.",
      11.0, V_TWO, BEFORE + ["camera"], lambda t: {"camera": shift(*camera_at(0.5)), "waves": waves(t, camera_at(0.5) + LENS, 640.0, 230.0, 0.5, 0.0, 10.4)},
      labels=[("카메라 (잴 때는 1 m 넘게 뗌)", camera_at(0.5) + LENS + [0.0, 0.0, 36.0], dict(side="left"))], draw=lambda d, t: S.two_waves(d, (810, 120, 1240, 430), t), changes=ticks((0.0, 11.5)), cut=True),
    T("준비물", "준비물",
      "새로 온 보드와 어댑터, AX210 세트(안테나와 케이블 포함), CM4, 방열판, microSD 16 GB 이상, 절연 테이프, 랜선, 5 V 3 A USB-C 전원, 책 두 권과 작은 상자입니다.",
      10.0, V_PARTS, TABLE + ["books", "board", "cm4", "sink", "adapter", "card", "memory", "reader", "bracket", "plug_A", "plug_B", "part_cable_A", "part_cable_B", "foot_A", "stick_A", "foot_B", "stick_B", "roll", "charger", "power", "power_cable_laid", "lan",
                            "lan_cable_laid"],
      lay_parts, labels=[tag("17 CM4", -114.0, 150.0), tag("방열판", -114.0, 85.0), tag("18 보드", -101.0, 0.0), tag("19 어댑터 (자르지 않음)", -200.0, 132.0), tag("8 AX210", -204.0, 74.0),
                         tag("20 microSD와 리더기", -210.0, 14.0), tag("안테나 케이블과 받침", -200.0, -130.0), tag("안테나 2개", -289.0, 90.0), tag("절연 테이프", -266.0, -62.0),
                         tag("5 V 3 A 전원", -108.0, -118.0), tag("랜선", -262.0, -150.0)], cut=True),
    T("굽기", "카드 굽기 (노트북)", "3D 프린터에 쓰는 카드는 미리 빼 둡니다. '디스크' 앱에서 microSD 카드를 고르고 운영체제 파일을 굽습니다. 암호를 물으면 노트북의 로그인 암호를 넣습니다. 카드에 있던 것은 모두 지워집니다.",
      14.0, V_LAPTOP, TABLE + ["room", "laptop_idle", "reader", ("reader_card", 0.0, 2.2)], lambda t: {"reader": shift(0.0, ramp(t, 2.4, 4.0, 90.0, 0.0), 0.0), "reader_card": shift(0.0, 90.0 + ramp(t, 0.6, 2.0, 34.0, 0.0), 0.0)},
      draw=lambda d, t: S.disks(d, (560, 100, 1230, 420), t, 6.0, 7.6, 9.4, 12.6) if t > 4.4 else None, changes=[4.4, 6.0, 7.6, 9.4] + ticks((9.4, 12.8)), cut=True),
    T("준비", "카드에 설정 넣기 (노트북)", "카드를 뺐다가 다시 꽂고 이 명령을 실행합니다. 화면에 나오는 6자리 숫자는 한 번만 보이니 꼭 적어 둡니다. (숫자는 예시)",
      10.5, V_LAPTOP, TABLE + ["room", "laptop_idle", "reader"], draw=big_terminal("노트북", CARD_LINES, 500.0), changes=ticks((0.8, 3.7))),
    T("AX210", "1. AX210을 어댑터에 꽂기",
      "AX210을 비스듬히 끝까지 밀어 넣고, 눌러 눕힌 뒤 짧은 나사 하나로 고정합니다. 어댑터는 이 시험이 끝날 때까지 자르지 않습니다.",
      11.5, V_KIT, TABLE + ["adapter", "card", ("screw", 6.4), ("driver", 6.4, 10.7)], put_card_in,
      labels=[("소켓 끝까지", (-172.0, 0.0, -158.0), dict(t0=3.6, t1=6.2)), ("딸려 온 짧은 나사", (-201.7, 0.2, -154.0), dict(t0=8.2, side="left"))], cut=True),
    T("케이블", "2. 안테나 케이블 꽂기",
      "작은 금색 플러그를 AX210의 단자 위에 똑바로 놓고, 수직으로 눌러 '딸깍' 끼웁니다. 비스듬히 누르면 단자가 망가집니다.",
      9.5, V_CABLES, TABLE + KIT_ONLY + ["kit_cable_A", "kit_cable_B"], put_plugs_on, labels=[("위에서 똑바로 누르기", (-201.6, 4.0, -152.0), dict(t0=1.0, t1=8.4, side="left")), ("안테나를 돌려 끼울 곳", (-242.0, -79.0, -153.0), dict(t0=5.4))]),
    T("CM4", "3. CM4를 보드에 꽂기", "은색 무선 모듈이 있는 쪽이 USB-C 단자 쪽입니다. 거꾸로도 꽂히니 꼭 확인하고, 양 끝을 번갈아 눌러 끝까지 끼웁니다.",
      9.0, V_BOOKS, TABLE + ["books", "board", "cm4"], put_cm4_on,
      labels=[("은색 무선 모듈", (-16.6, -37.4, -124.0), dict(t0=4.6, side="left")), ("USB-C (전원)", (-40.0, -28.7, -130.0), dict(t0=0.6, side="left"))], cut=True),
    T("방열판", "4. 방열판 붙이기", "교수님이 주신 방열판의 보호 종이를 떼고 CM4의 칩 위에 바로 붙입니다. 열전도 패드가 이미 붙어 있어 더 넣을 것이 없습니다.",
      6.0, V_BOOKS, TABLE + ["books", "board", "cm4", "sink"], put_sink_on),
    T("카드", "5. 뒤집어서 microSD 꽂기", "보드를 뒤집고, 구워 둔 카드를 금색 단자가 보드를 보게 밀어 넣습니다. 어댑터가 이 자리를 덮으므로 카드가 먼저입니다.",
      8.5, V_FLIP, TABLE + ["books", "board", "cm4", "sink", ("memory", 3.4)], put_memory_in, labels=[("microSD", (-226.0, 2.5, -143.0), dict(t0=6.3, side="left"))], cut=True),
    T("어댑터", "6. 어댑터를 M.2 소켓에 꽂기", "비스듬히 끝까지 밀어 넣고 눌러 눕힌 다음, 뜨지 않게 절연 테이프로 보드 끝에 감아 붙입니다.",
      9.0, V_FLIP, TABLE + ["books", "board", "cm4", "sink", "memory", ("tape", 6.6)] + KIT_ONLY + ["board_cable_A", "board_cable_B"], put_kit_in,
      labels=[("M.2 소켓", (-170.0, 2.0, -136.0), dict(t0=0.5, t1=3.6)), ("절연 테이프로 감아 붙이기", (-248.0, -4.0, -138.5), dict(t0=6.8, side="left"))]),
    T("책", "7. 책 두 권 사이에 걸치기", "바로 뒤집어, 4 cm 띄운 책 두 권에 보드의 긴 변 두 개를 걸칩니다.",
      5.0, V_LAY, TABLE + ["books", "board", "cm4", "sink", "memory", "tape"] + KIT_ITEMS, lay_on_books, cut=True),
    T("틈", "7. 책 두 권 사이에 걸치기", "AX210이 보드 밑으로 9 mm 내려와 있습니다. 책상에 그냥 놓으면 눌리므로, 틈 사이에 매달리게 합니다.",
      6.0, V_FRONT, TABLE + ["books", "board", "cm4", "sink", "memory", "tape"] + KIT_ITEMS, lambda t: {"bracket": LAID}, labels=[("AX210은 여기에 매달림", (-20.0, -52.0, -142.0), dict(t0=1.4))]),
    T("안테나", "8. 안테나 세우기", "금속 받침을 작은 상자 앞에 테이프로 붙이고, 안테나 두 개를 끝까지 돌려 끼운 뒤 밑동을 꺾어 똑바로 세웁니다.",
      10.0, V_AERIAL, TABLE + ["books", "board", "cm4", "sink", "memory", "tape", "box", ("bracket_tapes", 2.7), ("foot_A", 3.6), ("stick_A", 3.6), ("foot_B", 5.4), ("stick_B", 5.4)] + KIT_ITEMS,
      raise_antennas),
    T("전원", "9. 랜선 먼저, 전원은 맨 나중", "BOOT 스위치가 OFF인지 보고 랜선을 꽂습니다. ON이면 카드를 읽지 않습니다. 마지막에 5 V 3 A USB-C 전원을 꽂고, 켜져 있는 동안에는 아무것도 빼지 않습니다.",
      9.0, V_PLUGS, SETUP + CABLES, plug_in, labels=[("BOOT 스위치: OFF", BOOT_SWITCH, dict(t1=4.2)), ("① 랜선", (62.0, -28.0, -122.0), dict(t0=1.0)), ("② 5 V 3 A", (-58.0, -28.0, -128.0), dict(t0=4.4))]),
    T("켜기", "10. 켜고 기다리기", "처음 켤 때 프로그램과 측정용 드라이버를 스스로 내려받아 설치합니다. 켠 뒤 3분쯤 걸리고(추정), 그동안 전원을 빼지 않습니다.",
      13.5, V_ALL, BEFORE, draw=big_terminal("노트북", BOOT_LINES, 460.0), changes=ticks((0.6, 1.8), (2.2, 3.4), (9.6, 10.8))),
    T("공유기", "시험 1. 공유기 1분", "공유기는 1 m 넘게 떼고, 노트북으로 ping을 보내 바쁘게 합니다. 재는 1분 동안은 사람도 물건도 움직이지 않습니다.",
      _router[3] + 5.0, v_room(2.45), ROUTER_ROOM, lambda t: router_minute(t, *_router[2:]), draw=_router[0], changes=_router[1], cut=True),
    T("하나", "시험 2. 안테나를 하나만 달고 1분", "어느 단자가 어느 안테나인지 알아봅니다. 이번에는 FAIL이 나와도 정상입니다. 두 dBm 가운데 센 쪽이 앞인지 뒤인지만 적습니다.",
      _one[3] + 5.0, v_room(2.45), [n for n in ROUTER_ROOM if n in ONE or n in ("router", "shelf")], lambda t: router_minute(t, *_one[2:]), draw=_one[0], changes=_one[1]),
    T("1m", "시험 3. 우리 카메라, 1 m", "안테나를 다시 달고, 켜 둔 우리 카메라를 1 m 앞에 둡니다. 카메라 주소와 채널은 공유기 관리 화면에서 봅니다.",
      _cam1[3] + 3.2, v_room(1.3), ROUTER_ROOM + ["camera"], camera_minute(1.0, 1.0, *_cam1[2:]), draw=_cam1[0], changes=_cam1[1]),
    T("3m", "시험 3. 우리 카메라, 3 m", "3 m로 옮겨 한 번 더 잽니다.",
      _cam3[3] + 2.4, v_room(3.1), ROUTER_ROOM + ["camera"], camera_minute(1.0, 3.0, *_cam3[2:]), draw=_cam3[0], changes=_cam3[1]),
    T("6m", "시험 3. 우리 카메라, 6 m", "6 m에서도 초당 30개가 넘고, 위상 차가 띠 안에 머무는지 봅니다.",
      _cam6[3] + 3.0, v_room(6.1), ROUTER_ROOM + ["camera"], camera_minute(3.0, 6.0, *_cam6[2:]), draw=_cam6[0], changes=_cam6[1]),
    T("움직임", "이렇게 나오면 다시 재기", "재는 동안 사람이 지나가면 위상 차가 흔들려 불합격이 나옵니다. 부품 탓이 아니니, 모두 멈추고 다시 잽니다.",
      _moving[3] + 4.0, V_WALK, ROUTER_ROOM + ["person"], walker(*_moving[2:]), draw=_moving[0], changes=_moving[1], cut=True),
    T("나머지", "시험 4. 넓은 채널, 5 GHz, 기기 찾기", "같은 명령에서 채널과 폭만 바꿔 1분씩 더 재고, 마지막에 주변 기기를 훑어 우리 카메라를 알아보는지 봅니다. (화면은 예시)",
      15.0, V_ALL, ROOM, draw=big_terminal(ON_CM4, REST_LINES, 420.0, 15.0), changes=ticks((0.4, 3.3), (4.1, 7.0), (7.8, 10.4)), cut=True),
    T("결과", "결과 읽기", "끝에서 두 번째 줄의 첫 낱말만 보면 됩니다. 결과는 CM4 안의 표에 한 줄씩 저절로 쌓이고, 기기의 주소는 적히지 않습니다.",
      13.0, V_ALL, ROOM, draw=lambda d, t: S.table(d, (70, 100, 1210, 500), "판정 줄의 첫 낱말이", WHAT_NEXT, t, 1.3), changes=[0.6 + 1.3 * i for i in range(6)]),
    T("끝", "끝낼 때", "sudo poweroff 를 치고 10초 뒤에 전원을 뺍니다. 합격이면 어댑터를 자르고 조립 순서 C2로 가고, 불합격이면 아무것도 자르지 않습니다.",
      9.0, V_ALL, ROOM, orbit=14.0),
]
