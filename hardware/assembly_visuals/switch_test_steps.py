"""The film of the test of the antenna switch: is the SP16T that came good enough for the receiver?  The steps have the order of
hardware/SP16T_도착_시험.md.  What the screens show comes from the real programs with a made-up switch
(record_switch_screens.py), so the numbers are examples and not measured."""
import json
import os
import unicodedata

import numpy as np
from PIL import Image

import desk_parts as D
import desk_screens as S
import switch_parts as K
import switch_scene as W
import switch_screens as V
from assembly_overlay import Pen
from assembly_views import cam, corners, fit_view
from desk_play import T, hop, hose_way, ramp, shift, then, turn
from desk_scene import READER, ROUTER, build as build_scene
from first_test_steps import AMBER, FLIP_AT, GREEN, GREY, HOST, RED, idle_screen, ticks, waves
from parts_common import SOCKETS
from scene_items import SCENE
from scene_style import HERE, WIRE
from switch_scene import CABLE_2, HARNESS, JACK, PIG, REST, between, header_pin, place, plugged, spun

NAME = "SP16T_도착_시험"                                                # the film
with open(os.path.join(HERE, "switch_test_screens.json"), encoding="utf-8") as _f:
    RUN = json.load(_f)
Z = D.Z_DESK
STATES = {"모두 끔": 0x08C, "CH1": 0x0F4, "CH9": 0x708}                    # the pins GP2 to GP10 for CTRL1 to CTRL9

# ---------------------------------------------------------------- what is on the desk in which step
TABLE = ["desk"]
BOARD = ["books", "board", "cm4", "sink", "memory", "adapter", "card", "screw", "tape"]
PIGTAILS = [a + b for a in ("mhf_", "pig_", "pigtail_") for b in "AB"]
CM4_ON = ["power", "power_2", "strip_2", "charger_2", "lan", "lan_cable"]
SWITCH = ["carton", "switch"]
CAPS = [f"cap_{n}" for n in range(17)]
HARNESS_ON = ["xh_plug", "harness_+", "harness_-", "harness_strips"]
FED = HARNESS_ON + ["minus_flag"] + [a + b for a in ("clip_", "banana_", "feed_") for b in "+-"]
LEADS = [a + b for a in ("banana_", "clip_", "feed_") for b in "+-"]
METER = ["meter", "probe_+", "probe_-", "lead_+", "lead_-"]
BREAD = ["bread", "pico"] + [f"res_{k}" for k in range(9)]
WIRES = [f"{a}_{k}" for k in range(9) for a in ("jump", "ctrl")] + ["ctrl_9"]
USB = ["usb_a", "usb_micro", "usb_cable"]
AERIAL = ["aerial", "aerial_wire", "uadp", "split"]
REFERENCE = ["att_1", "att_2", "plug_c1a", "plug_c1b", "cable_1"]
MEASURED = ["plug_c2a", "plug_c2b", "cable_2"]
COMMON = ["plug_c3a", "plug_c3b", "cable_3"]
WIRED = ["header_tape", "minus_flag"] + HARNESS_ON + BREAD + WIRES     # what stays on the switch until the end
BENCH = TABLE + BOARD + PIGTAILS + CM4_ON + SWITCH + ["header_tape", "supply_on"] + FED + BREAD + WIRES + USB
RADIO = BENCH + AERIAL + REFERENCE + MEASURED
ALL = RADIO + COMMON + CAPS[2:] + ["room", "laptop", "meter", "reads_off"]


def but(names, *gone):
    return [n for n in names if n not in gone]


def step(code, title, text, dur, view, show, moves=None, **more):
    """What moves() does not name stands at its place in REST."""
    return T(code, title, text, dur, view, show, lambda t: REST | (moves(t) if moves else {}), **more)


# ---------------------------------------------------------------- views
LEFT, WIDE_LEFT = (40, 92, 640, 585), (40, 92, 780, 585)               # the picture beside the screens
SCREEN, UNDER = (792, 96, 1240, 344), (792, 356, 1240, 585)            # what the measuring program shows, and a drawing under it
V_ALL = fit_view(corners((-330.0, -400.0, Z), (60.0, 365.0, Z + 140.0)), 200, 34)
V_WAY = fit_view(corners((-240.0, -420.0, Z), (-20.0, -20.0, Z + 60.0)), 194, 44, (40, 92, 690, 590))
V_PARTS = cam((-232.0, -14.0, Z), 180, 52, 830)
V_CHIPS = fit_view(corners((-228.0, -172.0, Z + 14.0), (-102.0, -88.0, Z + 24.0)), 180, 66)
V_METER = fit_view(corners((-325.0, -165.0, Z), (-85.0, 150.0, Z + 60.0)), 184, 48)
V_SUPPLY = fit_view(corners((-205.0, 40.0, Z), (-60.0, 365.0, Z + 145.0)), 192, 25)
V_HEADER = fit_view(corners((-222.0, -170.0, Z + 14.0), (-108.0, -92.0, Z + 40.0)), 180, 52)
V_LAPTOP = cam((345.0, 248.0, -150.0), 160, 34, 610)
V_WIRES = fit_view(corners((-262.0, -178.0, Z), (-85.0, 46.0, Z + 45.0)), 186, 48, (40, 92, 870, 590))
V_USB = cam((-10.0, -8.0, -135.0), 158, 48, 430)
V_PINS = fit_view(corners((-200.0, -165.0, Z + 14.0), (-130.0, -100.0, Z + 60.0)), 184, 50, LEFT)
V_FLIP = cam((-8.0, -46.0, -118.0), 196, 50, 300)
V_SOCKETS = cam((-30.0, -44.0, Z + 40.0), 194, 52, 235)
V_SPLIT = fit_view(corners((-190.0, -425.0, Z), (0.0, -200.0, Z + 86.0)), 200, 32)
V_REFERENCE = fit_view(corners((-150.0, -340.0, Z), (-40.0, -66.0, Z + 50.0)), 196, 48)
V_JOIN = fit_view(corners((-232.0, -300.0, Z), (-56.0, -20.0, Z + 40.0)), 188, 52, (40, 92, 900, 585))
V_MEASURE = fit_view(corners((-232.0, -300.0, Z), (-56.0, -26.0, Z + 40.0)), 186, 54, WIDE_LEFT)
V_RESULT = fit_view(corners((-232.0, -290.0, Z), (-56.0, -26.0, Z + 40.0)), 186, 54, (610, 92, 1240, 585))


# ---------------------------------------------------------------- the first part: the switch, the meter and the power supply
def probe(point, way, away=0.0, up=0.0):
    """A probe whose tip is on the point; its handle points along `way`."""
    m = place(point, np.asarray(way, float) / np.linalg.norm(way))
    return shift(0.0, 0.0, up) @ m @ shift(away, 0.0, 0.0)


def tip_to(t, stops, way):
    """The probe on its way over the points.  stops: [(from, to, point)]; between them it hops."""
    for (_, t1, p), (t2, _, q) in zip(stops, stops[1:]):
        if t1 < t < t2:
            return probe(ramp(t, t1, t2, p, q), way, 0.0, hop(t, t1, t2, 22.0))
    p = next((p for t0, t1, p in stops if t0 <= t <= t1), stops[0][2] if t < stops[0][0] else stops[-1][2])
    return probe(p, way, ramp(t, stops[0][0] - 0.9, stops[0][0], 45.0, 0.0) + ramp(t, stops[-1][1], stops[-1][1] + 0.9, 0.0, 70.0))


def of(m, *p):
    return (m @ np.array([*p, 1.0]))[:3]


SHELL = of(JACK[0], -4.5, 0.0, 3.1)                                    # on the body of the jack RFC
FROM_LEFT, FROM_FRONT, FROM_BACK = (-0.40, 0.62, 0.68), (-0.72, 0.30, 0.62), (0.42, 0.52, 0.74)


def find_minus(t):
    ends = [HARNESS[k] + [0.0, 3.0, 0.4] for k in "+-"]
    return {"harness": shift(0.0, ramp(t, 0.5, 2.0, 40.0, 0.0), 0.0), "probe_-": tip_to(t, [(3.0, 99.0, SHELL)], FROM_FRONT),
            "probe_+": tip_to(t, [(4.2, 6.2, ends[0]), (7.2, 99.0, ends[1])], FROM_LEFT),
            "minus_flag": shift(0.0, 0.0, ramp(t, 9.6, 10.4, 30.0, 0.0))}


def feed(t):
    return {f"clip_{k}": REST[f"clip_{k}"] @ shift(ramp(t, t0, t0 + 1.3, 38.0, 0.0), 0.0, ramp(t, t0, t0 + 1.0, 26.0, 0.0)) for k, t0 in (("-", 1.0), ("+", 2.8))}


FREE = {0: place((-176.0, 2.0, Z + 8.0), (0.0, -1.0, 0.0)), 1: place((-72.0, -52.0, Z + 8.0), (0.0, -1.0, 0.0)),
        16: place((-262.0, -52.0, Z + 8.0), (0.0, -1.0, 0.0))}        # the other end of cable 3 while the meter is on it
DC = [(0, 0.0, 3.6), (1, 4.6, 7.4), (16, 8.4, 99.0)]                   # jack, from, to


def direct_voltage(t):
    at = {n: (JACK[n], FREE[n]) for n in FREE}
    now = next((k for k, (_, _, t1) in enumerate(DC) if t <= t1), len(DC) - 1)
    n, t0, _ = DC[now]
    a, b = at[n]
    if now and t < t0:                                                 # on its way from the jack before
        a, b = (carried(p, q, float(ramp(t, DC[now - 1][2], t0)), 34.0) for p, q in zip(at[DC[now - 1][0]], at[n]))
    on = ramp(t, 0.6, 1.4) if not now else 1.0
    return {"c3a": a, "c3b": b, "probe_+": probe(of(b, -2.4, 0.0, 0.3), (-0.25, 0.80, 0.55), (1.0 - on) * 45.0),
            "probe_-": probe(of(b, 1.0, 0.0, 4.4), (-0.62, 0.30, 0.72), (1.0 - on) * 45.0)}


def carried(a, b, f, high, back=14.0):
    """A plug from one jack to another: off along its axis, over in a hop, on again."""
    if f <= 0.2:
        return a @ shift(back * f / 0.2, 0.0, 0.0)
    if f >= 0.8:
        return b @ shift(back * (1.0 - f) / 0.2, 0.0, 0.0)
    g = (f - 0.2) / 0.6
    return shift(0.0, 0.0, high * float(np.sin(np.pi * g))) @ between(a @ shift(back, 0.0, 0.0), b @ shift(back, 0.0, 0.0), g)


ROW_1 = [(1.6, 4.4, header_pin(1, "L")), (5.4, 7.8, header_pin(1, "R"))]


def first_row(t):
    return {"probe_-": tip_to(t, [(1.0, 7.9, of(JACK[13], -8.0, 0.0, 2.6))], FROM_FRONT), "probe_+": tip_to(t, ROW_1, FROM_BACK),
            "header_tape": shift(0.0, 0.0, ramp(t, 9.4, 10.6, 36.0, 0.0)) @ W.SWITCH}


# ---------------------------------------------------------------- the second part: the Pico
PICO_BY_LAPTOP = place((262.0, 330.0, Z + 8.5), (0.45, 1.0, 0.0))


def flash(t):
    return {"pico": PICO_BY_LAPTOP, "usb_micro": plugged(PICO_BY_LAPTOP), "usb_a": place(READER, (0.0, -1.0, 0.0)) @ shift(ramp(t, 2.0, 3.6, -46.0, 0.0), 0.0, 0.0)}


FIRST, EACH = 3.4, 0.95                                                # the first wire, and the time for one


def wire_up(t):
    out = {"pico": shift(0.0, 0.0, ramp(t, 0.3, 1.5, 34.0, 0.0)) @ W.PICO}
    for k in range(9):
        out[f"res_{k}"] = shift(0.0, 0.0, ramp(t, 1.5 + 0.1 * k, 2.3 + 0.1 * k, 30.0, 0.0)) @ W.BREAD
    for i, k in enumerate((9, *range(9))):
        down = shift(0.0, 0.0, ramp(t, FIRST + EACH * i, FIRST + EACH * i + 0.7, 34.0, 0.0))
        out[f"jump_{k}"] = out[f"ctrl_{k}"] = down
    return out


SIDE = {"L": "왼쪽", "R": "오른쪽"}
ROWS = [(WIRE["black"], "3", "GND", "바로", "GND · 8줄 왼쪽")] + [(WIRE[c], str(n), gp, "1 kΩ", f"{ctrl} · {row}줄 {SIDE[side]}") for n, gp, row, side, ctrl, c, _ in W.LINES]
LEVELS = {(row, side): ctrl for _, _, row, side, ctrl, _, _ in W.LINES}


def plug_pico(t):
    out = ramp(t, 2.6, 4.2, 44.0, 0.0)
    return {"usb_a": shift(out, 0.0, 0.0) @ W.USB_A, "usb_a_in": shift(out, 0.0, 0.0)}


# state, from, to, [(from, pin, reading)]
LOOKS = [("모두 끔", 1.6, 5.6, [(2.2, (4, "R"), "3.28"), (4.0, (3, "R"), "0.00")]), ("CH1", 5.6, 9.6, [(6.4, (3, "R"), "3.28"), (8.0, (5, "R"), "0.00")]),
         ("CH9", 11.2, 99.0, [(12.0, (5, "R"), "3.28"), (13.6, (2, "L"), "0.00")])]
PIN_STOPS = [p for _, _, _, pins in LOOKS for p in pins]


def measure_pins(t):
    stops = [(t0, (PIN_STOPS[i + 1][0] - 0.7) if i + 1 < len(PIN_STOPS) else 99.0, header_pin(*pin) + [0.0, 0.0, 7.6]) for i, (t0, pin, _) in enumerate(PIN_STOPS)]
    return {"probe_+": tip_to(t, stops, FROM_BACK), "probe_-": tip_to(t, [(1.4, 99.0, header_pin(8, "R"))], (-0.62, 0.42, 0.66))}


def pins_drawn(d, t):
    S.terminal(d, (652, 96, 1240, 300), "bench_test.py", STATE_LINES, t, 12.5)
    name = next((n for n, t0, t1, _ in LOOKS if t0 <= t < t1), None)
    if name:
        levels = {at: (ctrl, bool(STATES[name] >> (1 + int(ctrl[4:])) & 1)) for at, ctrl in LEVELS.items()}
        V.pin_levels(d, (652, 312, 936, 585), name, levels | {(8, "L"): ("GND", None), (8, "R"): ("GND", None)})
    last = [(pin, value) for t0, pin, value in PIN_STOPS if t0 <= t]
    if last:
        pin, value = last[-1]
        V.reading(d, (948, 312, 1240, 450), LEVELS[pin], value, "V", GREY if value == "0.00" else RED)


def state_lines():
    """The lines of the menu at the times of the pictures: the three states that are measured, the others one after another."""
    first, *lines = RUN["menu"]["states"]
    lines, out = [part + "." * (part[-1] != ".") for part in first.split(". ")] + lines, []
    times = {"모두": 1.2, "CH1": 5.4, "CH9": 11.0}
    clock = 0.4
    for line in lines:
        word = line.split()[0] if line.split() else ""
        clock = times.get(word, clock + (0.12 if out and clock > 9.0 else 0.0))
        out.append((clock, "key" if word in times else "", line))
        if word == "CH1":
            clock = 9.7
        if word == "CH9":
            return out
    return out


STATE_LINES = state_lines()
MENU_LINES = [(0.0, "dim", "# 노트북에서 CM4에 접속한 창"), (0.6, "$", HOST, "cd /opt/detecam/receiver/firmware/host"), (2.2, "$", HOST, "sudo systemctl stop detecam-receiver"),
              (3.8, "$", HOST, "sudo python3 bench_test.py")]
MENU_LINES += [(5.2, "", line) for line in RUN["menu"]["titles"][:4]] + [(5.2, "dim", "  ..."), (6.2, "$", "번호 (q = 끝) ", "2")]
MENU_LINES += [(7.2, "good", RUN["menu"]["lines"][0]), (7.2, "", RUN["menu"]["lines"][1]), (8.4, "$", "번호 (q = 끝) ", "3")]

# ---------------------------------------------------------------- the third part: the radio cables
RIGS = ("board", "cm4", "sink", "memory", "kit", "card", "screw", "plug_A", "plug_B")
UPSIDE_DOWN = then(turn("x", 180.0, FLIP_AT), shift(0.0, 0.0, 15.6))
OLD_ENDS = {"old_A": place((-128.0, -78.0, Z + 3.0), (1.0, 0.2, 0.0)), "old_B": place((-128.0, -96.0, Z + 3.0), (1.0, 0.2, 0.0))}
ON_BOOKS = {"pig_A": place((-56.0, 4.0, Z + 34.5), (-1.0, 0.0, 0.0)), "pig_B": place((-56.0, -92.0, Z + 34.5), (-1.0, 0.0, 0.0))}


def socket_at(nm):
    """The antenna socket of the card for this pigtail, while the board lies on its back."""
    return tuple(of(UPSIDE_DOWN, *SOCKETS[nm][:2], SOCKETS[nm][2] - 1.15))


def turned_over(f):
    return then(turn("x", 180.0 * f, FLIP_AT), shift(0.0, 0.0, 15.6 * f + 60.0 * float(np.sin(np.pi * f))))


def take_off(t):
    m = turned_over(float(ramp(t, 0.8, 3.2)))
    out = {r: m for r in RIGS} | dict(OLD_ENDS)
    for nm, t0 in (("A", 4.4), ("B", 6.4)):                            # straight up, then away
        out["plug_" + nm] = then(m, shift(ramp(t, t0 + 1.0, t0 + 1.9, 0.0, -70.0), ramp(t, t0 + 1.0, t0 + 1.9, 0.0, -36.0), ramp(t, t0, t0 + 0.9, 0.0, 24.0) - ramp(t, t0 + 1.0, t0 + 1.9, 0.0, 60.0)))
    return out


def put_on(t):
    out = {r: UPSIDE_DOWN for r in RIGS} | dict(ON_BOOKS)
    for nm, t0 in (("A", 0.8), ("B", 4.0)):
        up = shift(0.0, 0.0, ramp(t, t0, t0 + 1.4, 26.0, 2.2) - ramp(t, t0 + 1.8, t0 + 2.2, 0.0, 2.2))       # over the socket, then the click
        out["mhf_" + nm], out["pig_" + nm] = then(UPSIDE_DOWN, up), up @ ON_BOOKS["pig_" + nm]
    return out


FROM_ROUTER = ROUTER + [0.0, 0.0, 120.0] - W.AERIAL_AT
FROM_ROUTER = W.AERIAL_AT + 640.0 * FROM_ROUTER / np.linalg.norm(FROM_ROUTER)      # the last part of the way of its waves


def arriving(t, t0=0.0):
    return waves(t, FROM_ROUTER, 620.0, 420.0, 0.38, t0, 1e9, W.AERIAL_AT)


def add_antenna(t):
    return {"uadp": spun(REST["uadp"], ramp(t, 1.6, 4.0, 4.0, 0.0), ramp(t, 0.8, 1.6, 40.0, 6.0) + ramp(t, 1.6, 4.0, 0.0, -6.0)),
            "waves": arriving(t, 4.4)}


def screwed(rig, t, t0):
    return spun(REST[rig], ramp(t, t0 + 0.6, t0 + 1.8, 3.0, 0.0), ramp(t, t0, t0 + 0.6, 34.0, 6.0) + ramp(t, t0 + 0.6, t0 + 1.8, 0.0, -6.0))


def put_plug(rig, t, t0, at=None, high=30.0, back=30.0):
    """A right-angle plug that comes along its axis from above."""
    at = REST[rig] if at is None else at
    return shift(0.0, 0.0, ramp(t, t0, t0 + 0.8, high, 0.0)) @ at @ shift(ramp(t, t0 + 0.3, t0 + 1.4, back, 0.0), 0.0, 0.0)


def add_reference(t):
    return {"pig_B": PIG["B"], "att_1": screwed("att_1", t, 0.8), "att_2": screwed("att_2", t, 2.8), "c1a": put_plug("c1a", t, 5.0), "c1b": put_plug("c1b", t, 6.6)}


ASIDE = place((-212.0, -205.0, Z + 6.5), (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0))          # where the free end of cable 2 lies
LOOSE = {"pig_B": PIG["B"], "c2b": ASIDE, "c3b": REST["c3b"] @ shift(18.0, 0.0, 0.0)}      # ... and that of cable 3


def add_measured(t):
    a = shift(0.0, ramp(t, 4.2, 5.0, 14.0, 0.0), ramp(t, 3.4, 4.2, 40.0, 0.0))          # cable 3 comes with both its ends
    return LOOSE | {"c2a": put_plug("c2a", t, 0.8), "c3a": a @ REST["c3a"], "c3b": a @ LOOSE["c3b"]}


def straight(t):
    return LOOSE | {"c2b": carried(ASIDE, CABLE_2["B"], float(ramp(t, 0.6, 2.8)), 56.0)}


def nothing(t):
    return LOOSE | {"c2b": carried(CABLE_2["B"], ASIDE, float(ramp(t, 0.5, 2.5)), 56.0)}


def through_switch(t):
    f = float(ramp(t, 0.6, 2.2))
    return {"pig_B": shift(0.0, 0.0, 8.0 * np.sin(np.pi * f)) @ between(PIG["B"], PIG["B_RFC"], f), "c3b": REST["c3b"] @ shift(ramp(t, 2.6, 4.2, 18.0, 0.0), 0.0, 0.0),
            "c2b": carried(ASIDE, CABLE_2[1], float(ramp(t, 5.0, 7.4)), 56.0)}


GO, STAY = 0.95, 0.75                                                  # cable 2 on its way to the next jack, and there


def port_of(t):
    """The jack on which cable 2 is, or to which it goes, and how far it is on its way there."""
    k = min(14, max(0, int((t - 0.8) / (GO + STAY))))
    return k + 2, float(np.clip((t - 0.8 - k * (GO + STAY)) / GO, 0.0, 1.0)) if t > 0.8 else 0.0


def port_by_port(t):
    n, f = port_of(t)
    return {"c2b": carried(CABLE_2[n - 1], CABLE_2[n], f, 30.0)}


def port_time(n):
    """When cable 2 sits on jack n (2 .. 16)."""
    return 0.8 + (n - 2) * (GO + STAY) + GO


PORTS_END = port_time(16) + STAY + 1.0
PORT_CAPS = [(f"cap_{n}", 0.0, port_time(n) - 0.8 * GO) for n in range(2, 17)] + [(f"cap_{n}", port_time(n + 1), 1e9) for n in range(1, 16)]

# ---------------------------------------------------------------- what the measuring program shows
MEASURE = "sudo python3 measure_switch.py 공유기_주소 --channel 6"
ON_CM4 = "CM4: /opt/detecam/receiver/daemon"


def asked(k):
    return RUN["asked"][k]


def in_window(rows, cells=67):
    """The rows broken where they are wider than the window: a Korean letter takes two cells."""
    out = []
    for row in rows:
        line, *words = row[-1].rstrip().split(" ") if row[1] != "$" else [row[-1]]
        for word in words:
            if sum(1 + (unicodedata.east_asian_width(c) in "WF") for c in line + " " + word) > cells:
                out.append((*row[:-1], line))
                line = "   " + word
            else:
                line += " " + word
        out.append((*row[:-1], line))
    return out


def talk(k, t0, t1, before=()):
    """The screen while question k is asked at t0 and answered at t1."""
    rows = in_window(list(before) + [(t0, "key", asked(k)[0]), (t1, "good", asked(k)[1])])
    return lambda d, t: S.terminal(d, SCREEN, ON_CM4, rows, t, 12.5)


COMMAND = [(3.0, "$", "$ ", MEASURE)]
DONE_1 = [(0.0, "dim", asked(0)[0]), (0.0, "", asked(0)[1])]
DONE_2 = DONE_1 + [(0.0, "dim", asked(1)[0]), (0.0, "", asked(1)[1])]
DONE_3 = [(0.0, "dim", asked(2)[0]), (0.0, "", asked(2)[1])]
PORT_LINES = in_window(DONE_3 + [row for n in range(2, 17) for row in ((port_time(n) - GO, "key", asked(n + 1)[0]), (port_time(n) + 0.5, "good", asked(n + 1)[1]))])


def ports_drawn(d, t):
    S.terminal(d, SCREEN, ON_CM4, PORT_LINES, t, 12.5)
    done = [p for p in RUN["ports"] if p[0] == 1 or t >= port_time(p[0]) + 0.5]
    V.loss_bars(d, UNDER, done, port_of(t)[0])


def toggling(d, t):
    S.terminal(d, SCREEN, ON_CM4, [(0.0, "", asked(17)[1]), (0.5, "key", RUN["end"][0])], t, 12.5)
    V.switching(d, UNDER, t, 0.8, 1.2)


END_LINES = [(0.4 + 0.02 * i if i < 18 else 2.6 + 0.5 * (i - 19), "good" if "합격" in line.split()[:1] or line.startswith("합격:") else "", line) for i, line in enumerate(RUN["end"][2:])]
VERDICTS = [(GREEN, "합격", "네 가지가 모두 기준 안입니다. 수신기에 넣습니다"),
            (AMBER, "쓸 수 있음", "손실이 판매자 값보다 2 ~ 4 dB 크거나 전환이 10 ms보다 느립니다.\n넣되, 문서의 표를 잰 값으로 고칩니다"),
            (RED, "반품", "열리지 않는 포트가 있거나, 격리가 30 dB보다 작거나, 손실이 4 dB 넘게 큽니다.\n한 번 더 재고, 그래도 같으면 반품합니다"),
            (GREY, "확인 못 함", "새는 신호가 너무 약해서 못 봅니다. 안테나를 공유기에 더 가까이 두고 다시 잽니다")]


def tag(words, x, y, z=None):
    return (words, (x, y, Z + 8.0 if z is None else z), dict(tag=True, t0=0.8))


# ---------------------------------------------------------------- the parts, laid out on the desk
def lay_parts(t):
    def lie(x, y, way=(0.0, 1.0, 0.0), high=6.0, up=(0.0, 0.0, 1.0)):
        return place((x, y, Z + high), way, up)

    left, right, up = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0)
    out = {"switch": lie(-120.0, 235.0, up, 0.0), "split": lie(-175.0, 156.0), "att_1": lie(-160.0, 32.0), "att_2": lie(-186.0, 32.0), "uadp": lie(-150.0, -28.0, up),
           "aerial": lie(-75.0, -95.0, up, 0.0), "bread": lie(-285.0, 175.0, right, 0.0), "pico": lie(-285.0, 42.0, right, 8.5), "meter": lie(-222.0, -282.0, up, 0.0),
           "supply": lie(-75.0, -265.0, up, 0.0), "usb_micro": lie(-229.0, 0.0, right, 5.0), "usb_a": lie(-249.0, 0.0, right, 5.0),
           "harness": shift(35.0, 70.0, -13.0), "harness_ends": shift(35.0, 70.0, 0.0)}
    for k, (x, y, wide) in enumerate(((-250.0, -80.0, 62.0), (-200.0, -80.0, 86.0))):              # cables 1 and 2, lying on their sides
        out[f"c{k + 1}a"], out[f"c{k + 1}b"] = lie(x, y, up, 6.0, right), lie(x, y - wide, up, 6.0, left)
    out["c3a"], out["c3b"] = lie(-300.0, -76.0, right), lie(-300.0, -173.0, left)
    for k, nm in enumerate("AB"):
        here = np.array(SOCKETS[nm]) - [0.0, 0.0, 1.15]
        out["pig_" + nm], out["mhf_" + nm] = lie(-350.0 + 22.0 * k, -110.0, left), shift(*(np.array([-352.0 + 22.0 * k, -160.0, Z + 1.5]) - here))
    out["roll"] = shift(-52.0, -168.0, 0.0)
    for k in range(9):
        out[f"res_{k}"] = lie(-340.0, 262.0 - 7.0 * k, up, -5.0) @ shift(-K.hole(W.LINES[k][6], "e")[0], 0.0, 0.0)
    return out | {f"cap_{n}": out["switch"] for n in range(17)}


PARTS = ["switch"] + CAPS + HARNESS_ON + AERIAL + ["att_1", "att_2", "bread", "pico", "meter", "reads_off", "supply_off", "usb_micro", "usb_a", "usb_hose", "roll",
                                                   "plug_c1a", "plug_c1b", "cable_1"] + MEASURED + COMMON + PIGTAILS + [f"res_{k}" for k in range(9)] + [f"laid_{k}" for k in range(10)]
PART_TAGS = [tag("2 SP16T", -80.0, 235.0, Z + 14.0), tag("28 전원선 (XH2.54)", -90.0, 80.0), tag("3 분배기", -160.0, 116.0), tag("5 감쇠기 2개", -150.0, 44.0), tag("1 어댑터", -142.0, -28.0),
             tag("16 필름 안테나 (빈 상자에 붙임)", -75.0, -95.0, Z + 88.0), tag("전류 제한이 되는 전원 장치", -75.0, -265.0, Z + 84.0), tag("브레드보드", -262.0, 175.0), tag("10 Pico H", -272.0, 42.0),
             tag("10 곧은 USB 케이블", -222.0, 10.0), tag("7 케이블 2: ㄱ자 20 cm", -190.0, -122.0), tag("7 케이블 1: ㄱ자 15 cm", -240.0, -110.0), tag("7 케이블 3: 곧은 10 cm", -292.0, -110.0),
             tag("6 피그테일 2개", -328.0, -135.0), tag("1 kΩ 저항 9개", -328.0, 234.0), tag("점퍼선 (암-수 10개, 수-수 9개)", -340.0, 135.0), tag("절연 테이프", -318.0, -230.0), tag("멀티미터", -150.0, -282.0, Z + 36.0)]


def first_row_drawn(d, t):
    row = next(((f"헤더 1줄 {SIDE[side]}", v) for t0, t1, side, v in ((1.6, 4.4, "L", "5.02"), (5.4, 7.8, "R", "3.31")) if t0 <= t < t1), None)
    if row:
        V.reading(d, (40, 100, 330, 238), row[0], row[1], "V", RED)
    if t >= 8.8:
        V.reading(d, (40, 100, 330, 238), "전원 장치", "끔", "", GREEN)


def laptop_screen():
    img = Image.new("RGB", (960, 640), (38, 44, 62))
    S.terminal(Pen(img), (24, 20, 616, 404), ON_CM4, END_LINES, 1e6, 14.0)
    return img


def build():
    build_scene(laptop_screen(), idle_screen())
    W.build()


def chip(u, v):
    return of(W.SWITCH, *K.own((D.P.SP_X[1] - u, v - D.P.SP_Y, K.Z_SHELF + 2.4)))


READS = {name: [(f"reads_{name}", a, b) for a, b in spans] for name, spans in (("open", [(2.4, 7.2)]), ("beep", [(7.2, 1e9)]))}

STEPS = [
    step("시작", "SP16T 시험: 안테나 스위치가 멀쩡한지 보기",
         "상자에 넣기 전, 반품할 수 있는 동안 책상 위에서 하는 시험입니다. 부품의 모양과 자리는 설계값이고, 화면의 숫자는 흉내 낸 신호로 만든 예시입니다.",
         9.5, V_ALL, ALL, labels=[("SP16T 스위치", tuple(of(W.SWITCH, 0.0, 0.0, 4.0))), ("분배기와 감쇠기", (-120.0, -270.0, Z + 8.0)), ("안테나", tuple(W.AERIAL_AT)),
                                  ("첫 시험을 마친 CM4 보드", (0.0, -45.0, -120.0), dict(side="left")), ("전원 장치 (5 V)", (-60.0, 330.0, Z + 120.0), dict(side="left"))], orbit=-10.0),
    step("원리", "무엇을 보나: 스위치를 지나며 잃는 양",
         "안테나 하나가 받은 신호를 분배기로 똑같이 나눕니다. 반은 단자 2로 바로 가고, 반은 스위치를 지나 단자 1로 갑니다. 같은 안테나라서, 재는 동안 움직여도 됩니다.",
         12.0, V_WAY, but(ALL, "laptop"), lambda t: {"waves": arriving(t)}, draw=lambda d, t: V.signal_way(d, (702, 140, 1240, 460), t), changes=ticks((0.0, 12.0)), cut=True),
    step("준비물", "준비물",
         "첫 시험을 마친 CM4 보드에 이것들을 더합니다. 번호는 구매 부품 목록의 번호입니다. 전원 장치는 전류 제한이 되는 것이어야 합니다.",
         11.0, V_PARTS, TABLE + PARTS, lay_parts, labels=PART_TAGS, cut=True),
    step("칩", "1. 전원 없이 보기: 칩 세 개의 글자",
         "RF1 ~ RF4가 위, RFC가 왼쪽에 오게 놓고 끝까지 그대로 둡니다. 검은 칩 세 개의 글자가 읽히게 가까이 찍고 이름을 적습니다.",
         10.0, V_CHIPS, TABLE + SWITCH + CAPS, cut=True,
         labels=[("RFC", of(JACK[0], -3.0, 0.0, 4.0), dict(side="left")), ("RF1 ~ RF4", of(JACK[2], -3.0, 0.0, 4.0)), ("RF5 ~ RF12", of(JACK[8], -3.0, 0.0, 4.0)),
                 ("RF13 ~ RF16", of(JACK[15], -3.0, 0.0, 4.0), dict(side="left")), ("8갈래 칩", chip(31.0, 24.3), dict(t0=3.6)), ("2갈래 칩", chip(18.0, 49.8), dict(t0=5.0, side="left")),
                 ("8갈래 칩", chip(31.0, 76.5), dict(t0=6.4))]),
    step("극성", "2. 전원 없이 보기: 전원선의 −를 찾기",
         "하네스를 흰 +5V 소켓에 꽂고 멀티미터를 통전에 놓습니다. SMA 단자의 몸과 통하는 선이 −입니다. 선 색은 믿지 말고, 찾은 선에 테이프를 붙입니다.",
         12.5, V_METER, TABLE + SWITCH + CAPS[1:] + HARNESS_ON + METER + [("reads_open", 0.0, 7.2), ("reads_beep", 7.2), ("minus_flag", 9.6)], find_minus,
         labels=[("SMA 단자의 몸", SHELL, dict(t0=3.0, t1=9.4)), ("통하지 않음", HARNESS["+"], dict(t0=4.4, t1=6.3, side="left")), ("삐- 이 선이 −", HARNESS["-"], dict(t0=7.4, side="left"))], cut=True),
    step("5V", "3. 5 V만 넣고 보기",
         "전원 장치를 5.0 V, 전류 제한 0.05 A로 맞춥니다. −를 테이프 붙인 선에, +를 다른 선에 물리고 켭니다. 수십 mA 아래면 정상입니다(추정).",
         10.0, V_SUPPLY, TABLE + SWITCH + CAPS[1:] + HARNESS_ON + ["minus_flag", ("supply_set", 0.0, 5.6), ("supply_on", 5.6)] + LEADS, feed,
         labels=[("− (테이프 붙인 선)", HARNESS["-"] + [0.0, 14.0, 4.0], dict(t0=2.2)), ("+", HARNESS["+"] + [0.0, 14.0, 4.0], dict(t0=4.0))], cut=True),
    step("직류", "4. RF 단자에 직류가 없는지 보기",
         "RFC, RF1, RF16에 곧은 10 cm 케이블을 차례로 끼우고, 다른 끝의 가운데 핀과 몸 사이를 잽니다. 0 V 근처가 아니면 AX210에 잇지 않습니다.",
         11.5, V_METER, TABLE + SWITCH + CAPS[2:16] + [("cap_1", 0.0, 3.8), ("cap_1", 7.8), ("cap_16", 0.0, 7.6)] + FED + COMMON + METER + ["supply_on", "reads_zero"], direct_voltage,
         labels=[("RFC", of(JACK[0], 0.0, 0.0, 4.0), dict(t0=0.4, t1=3.6)), ("RF1", of(JACK[1], 0.0, 0.0, 4.0), dict(t0=4.6, t1=7.4)), ("RF16", of(JACK[16], 0.0, 0.0, 4.0), dict(t0=8.4, side="left"))], cut=True),
    step("헤더", "5. 헤더의 방향 확인하고 두 핀 덮기",
         "맨 윗줄 왼쪽 핀이 5 V, 오른쪽 핀이 3.3 V면 방향이 맞습니다. 두 핀을 함께 건드리지 않습니다. 전원을 끄고 이 줄을 테이프로 덮고, 끝까지 아무것도 꽂지 않습니다.",
         13.0, V_HEADER, TABLE + SWITCH + CAPS[1:] + FED + [(n, 0.0, 9.0) for n in ("probe_+", "probe_-", "lead_+", "lead_-")] + ["meter", "reads_off", ("supply_on", 0.0, 8.8), ("supply_off", 8.8), ("header_tape", 9.4)], first_row,
         draw=first_row_drawn, changes=[1.6, 4.4, 5.4, 7.8, 8.8],
         labels=[("1줄 왼쪽: +5V", header_pin(1, "L"), dict(t0=1.6, side="left")), ("1줄 오른쪽: +3.3V", header_pin(1, "R"), dict(t0=5.4))], cut=True),
    step("굽기", "6. Pico에 펌웨어 굽기 (노트북)",
         "Pico의 BOOTSEL 단추를 누른 채 노트북 USB에 꽂습니다. RPI-RP2 드라이브에 detecam_head.uf2를 복사하고, 드라이브가 저절로 사라지면 끝입니다.",
         12.0, V_LAPTOP, TABLE + ["room", "laptop_idle", "pico", "usb_a", "usb_micro", "usb_hose"], flash,
         draw=lambda d, t: V.copy_window(d, (640, 100, 1230, 330), t, 4.4, 6.2, 9.4), changes=[4.4, 9.4] + ticks((6.2, 9.4)),
         labels=[("BOOTSEL을 누른 채로", tuple(of(PICO_BY_LAPTOP, *K.BOOTSEL)), dict(t0=0.5, t1=4.4, side="left"))], cut=True),
    step("배선", "7. 선 잇기 (전원 장치는 끈 채로)",
         "제어선 아홉 개는 1 kΩ 저항을 하나씩 거치고, GND만 바로 잇습니다. Pico의 8번과 13번 핀은 GND라서 건너뜁니다. 저항은 이 시험에만 씁니다.",
         FIRST + 10 * EACH + 2.4, V_WIRES, TABLE + SWITCH + CAPS[1:] + ["header_tape", "xh_plug", "harness_+", "harness_-", "minus_flag"] + BREAD
         + [(f"{a}_{k}", FIRST + EACH * i) for i, k in enumerate((9, *range(9))) for a in (("jump", "ctrl") if k < 9 else ("ctrl",))], wire_up,
         draw=lambda d, t: V.wire_list(d, (872, 100, 1244, 470), ROWS, int((t - FIRST - 0.35) / EACH) + 1 if t > FIRST + 0.35 else 0), changes=[FIRST + 0.35 + EACH * i for i in range(10)], cut=True),
    step("켜기", "8. 5 V를 먼저, 그다음 Pico",
         "CM4를 켜 두고 스위치의 5 V를 먼저 켭니다. 그다음 Pico의 USB 케이블을 CM4 보드의 USB-A에 꽂습니다.",
         6.5, V_USB, but(BENCH, *PIGTAILS) + CAPS[1:], plug_pico,
         labels=[("CM4 보드의 USB-A", (62.0, -46.0, -124.0), dict(t0=2.4))], note=[(0.6, "1  스위치의 5 V 켜기"), (2.4, "2  Pico의 USB 꽂기")], cut=True),
    step("메뉴", "9. 제어선이 서로 붙지 않았는지 보기",
         "수신기 프로그램을 멈추고 시험 메뉴를 엽니다. 2번은 선끼리 붙었는지만 봅니다. 빠진 선은 다음 장면의 3번에서 전압을 재어 찾습니다.",
         10.0, V_ALL, but(BENCH, *PIGTAILS) + CAPS[1:] + ["room", "laptop", "meter", "reads_off"],
         draw=lambda d, t: S.terminal(d, (70, 96, 1210, 470), "CM4에 접속한 창", MENU_LINES, t, 15.0), changes=ticks((0.6, 2.0), (2.2, 3.7), (3.8, 4.9), (6.2, 6.6), (8.4, 8.8)), cut=True),
    step("전압", "10. 헤더의 전압을 화면과 견주기",
         "3번을 고르고 Enter로 넘기다가 모두 끔, CH1, CH9에서 멈춰 잽니다. 이 셋이면 아홉 선이 모두 한 번씩 H가 됩니다. H는 3.3 V, L은 0 V여야 합니다.",
         16.0, V_PINS, but(BENCH, *PIGTAILS, *LEADS, "supply_on") + CAPS[1:] + METER, measure_pins, draw=pins_drawn,
         changes=sorted({c for c, _, _ in STATE_LINES} | {t0 for t0, _, _ in PIN_STOPS} | {t0 for _, t0, _, _ in LOOKS} | {t1 for _, _, t1, _ in LOOKS}), cut=True),
    step("케이블", "11. 시험용 케이블 빼기",
         "CM4를 끄고(sudo poweroff, 10초 뒤 전원 빼기) 스위치의 5 V도 끕니다. 보드의 선을 모두 뽑아 뒤집고, 시험용 케이블 두 개를 핀셋으로 똑바로 들어 올려 뺍니다.",
         9.0, V_FLIP, TABLE + BOARD + ["plug_A", "plug_B", "old_A", "old_B"], take_off, labels=[("위로 똑바로", (-20.0, -41.0, Z + 58.0), dict(t0=3.6, t1=8.2, side="left"))], cut=True),
    step("피그테일", "12. 피그테일 끼우기",
         "1이라고 적힌 단자에 B, 2에 A를 수직으로 눌러 '딸깍' 끼우고 이름표를 붙입니다. 이대로 조립까지 쓰므로 다시 뽑지 않습니다.",
         9.0, V_SOCKETS, TABLE + BOARD + ["mhf_A", "pig_A", "pigtail_A", ("mhf_B", 3.9), ("pig_B", 3.9), ("pigtail_B", 3.9)], put_on,
         labels=[("단자 2", socket_at("A"), dict(t0=0.3, t1=2.6, side="left")), ("단자 1", socket_at("B"), dict(t0=3.4, t1=5.8)),
                 ("이름표 A", tuple(of(ON_BOOKS["pig_A"], -4.0, 0.0, 4.0)), dict(t0=2.8, side="left")), ("이름표 B", tuple(of(ON_BOOKS["pig_B"], -4.0, 0.0, 4.0)), dict(t0=6.0))]),
    step("안테나", "13. 안테나와 분배기 잇기",
         "필름 안테나를 1번 어댑터에 끼우고, 분배기의 혼자 있는 단자에 돌려 끼웁니다. 안테나는 빈 상자 옆면에 테이프로 붙이고, 공유기에서 2 ~ 3 m 떼어 둡니다.",
         9.0, V_SPLIT, TABLE + SWITCH + WIRED + CAPS[1:] + AERIAL, add_antenna, labels=[("혼자 있는 단자", tuple(of(REST["uadp"], 3.0, 0.0, 4.0)), dict(t0=0.8)), ("필름 안테나", tuple(W.AERIAL_AT), dict(t0=0.5))], cut=True),
    step("기준", "14. 기준 쪽: 감쇠기 두 개와 케이블 1",
         "나란한 두 단자 가운데 하나에 감쇠기 두 개를 이어 끼우고, 케이블 1(ㄱ자 15 cm)로 피그테일 A와 잇습니다. SMA는 손으로 끝까지 돌려 조입니다.",
         9.5, V_REFERENCE, TABLE + BOARD + PIGTAILS + SWITCH + WIRED + CAPS[1:] + AERIAL + [("att_1", 0.6), ("att_2", 2.6)] + [(n, 4.8) for n in ("plug_c1a", "plug_c1b", "cable_1")], add_reference,
         labels=[("6 dB 감쇠기 2개", tuple(of(REST["att_2"], 8.0, 0.0, 4.0)), dict(t0=2.0, side="left")), ("피그테일 A", tuple(of(PIG["A"], -4.0, 0.0, 4.0)), dict(t0=6.4, side="left"))], cut=True),
    step("재는쪽", "15. 재는 쪽: 케이블 2와 케이블 3",
         "케이블 2(ㄱ자 20 cm)를 분배기의 다른 단자에 끼우고, 남은 끝에 색 테이프를 감습니다. 케이블 3(곧은 10 cm)은 RFC에만 끼웁니다. 다 이었으면 다시 켭니다.",
         11.0, V_JOIN, but(RADIO, "supply_on") + CAPS[1:] + [(n, 3.3) for n in COMMON] + [("supply_off", 0.0, 7.4), ("supply_on", 7.4)], add_measured,
         labels=[("색 테이프를 감은 끝", tuple(of(ASIDE, 0.0, 0.0, 6.0)), dict(t0=1.4)), ("RFC", tuple(of(JACK[0], 0.0, 0.0, 4.0)), dict(t0=4.0, side="left"))],
         note=[(6.0, "1  랜선과 Pico의 USB 다시 꽂기"), (7.4, "2  스위치의 5 V 켜기"), (8.8, "3  CM4 전원 꽂고 2분 기다리기")], cut=True),
    step("하나", "16. 재기 1: 스위치 없이",
         "노트북에서 공유기로 ping을 켜 두고, CM4에서 재는 프로그램을 시작합니다. 케이블 2를 피그테일 B에 바로 이었을 때 센 쪽이 −50 ~ −25 dBm이면 됩니다.",
         11.0, V_MEASURE, RADIO + CAPS[1:] + COMMON, straight, draw=talk(0, 5.6, 8.0, COMMAND), changes=ticks((3.0, 5.2)) + [5.6, 8.0],
         labels=[("피그테일 B", tuple(of(PIG["B"], -4.0, 0.0, 4.0)), dict(t0=2.8, side="left"))], cut=True),
    step("둘", "17. 재기 2: 피그테일 B를 비우기",
         "케이블 2를 빼고 다시 잽니다. 이때 줄어든 양이, 이 연결로 볼 수 있는 격리의 한계를 말해 줍니다.",
         6.5, V_MEASURE, RADIO + CAPS[1:] + COMMON, nothing, draw=talk(1, 0.6, 4.0, DONE_1), changes=[0.6, 4.0]),
    step("셋", "18. 재기 3: 스위치를 사이에 넣기",
         "케이블 3의 남은 끝을 피그테일 B에 잇고, 케이블 2의 끝을 RF1에 꽂습니다. 프로그램이 17상태를 돌며 열린 상태, 손실, 격리를 말해 줍니다.",
         11.0, V_MEASURE, RADIO + CAPS[2:] + [("cap_1", 0.0, 5.4)] + COMMON, through_switch, draw=talk(2, 0.6, 9.0, DONE_2), changes=[0.6, 9.0],
         labels=[("피그테일 B", tuple(of(PIG["B_RFC"], -4.0, 0.0, 4.0)), dict(t0=1.8, t1=5.2, side="left")), ("RF1", tuple(of(JACK[1], 0.0, 0.0, 4.0)), dict(t0=5.4))]),
    step("포트", "19. 재기 4 ~ 18: 케이블 2만 옮기기",
         "케이블 2의 끝만 RF2부터 RF16까지 차례로 옮기고 Enter를 누릅니다. 실제로는 포트 하나에 5초쯤 걸립니다(계산값).",
         PORTS_END, V_MEASURE, RADIO + COMMON + PORT_CAPS, port_by_port, draw=ports_drawn,
         changes=sorted({port_time(n) + 0.5 for n in range(2, 17)} | {0.8 + k * (GO + STAY) for k in range(15)})),
    step("전환", "20. 전환 시간",
         "케이블은 그대로 둡니다. 프로그램이 스위치를 빠르게 껐다 켜며, 바뀐 신호가 나올 때까지의 시간을 잽니다. 10 ms보다 짧아야 합니다.",
         8.0, V_MEASURE, RADIO + COMMON + CAPS[1:16], lambda t: {"c2b": CABLE_2[16]}, draw=toggling, changes=ticks((0.0, 8.0))),
    step("결과", "21. 결과 읽기",
         "맨 끝의 낱말이 판정입니다. 포트마다 손실과 격리가 나오고, 같은 값이 CM4 안의 표에 쌓입니다. 공유기의 주소는 적히지 않습니다.",
         9.0, V_RESULT, but(ALL, "meter", "reads_off", "cap_16") + ["cap_1"], lambda t: {"c2b": CABLE_2[16]},
         draw=lambda d, t: S.terminal(d, (40, 84, 600, 592), ON_CM4, END_LINES, t, 13.0), changes=sorted({r[0] for r in END_LINES}), cut=True),
    step("판정", "22. 판정에 따라 할 일",
         "손실이나 격리가 기준에 1 dB 안으로 걸리면 학교의 네트워크 분석기로 다시 잽니다. 안 될 때 볼 표는 시험 순서 8절에 있습니다.",
         12.0, V_ALL, but(ALL, "meter", "reads_off", "cap_16") + ["cap_1"], lambda t: {"c2b": CABLE_2[16]},
         draw=lambda d, t: S.table(d, (70, 100, 1210, 480), "맨 끝의 낱말이", VERDICTS, t, 1.6), changes=[0.6 + 1.6 * i for i in range(4)]),
    step("끝", "23. 끝낼 때",
         "결과 표를 노트북으로 가져온 뒤 CM4, 스위치의 5 V 차례로 끕니다. 피그테일과 '−' 테이프는 그대로 둡니다. 합격이면 조립 순서 C2로 갑니다.",
         9.0, V_ALL, but(ALL, "meter", "reads_off", "cap_16", "supply_on") + ["cap_1", ("supply_on", 0.0, 6.0), ("supply_off", 6.0)], lambda t: {"c2b": CABLE_2[16]}, orbit=10.0),
]

# ---------------------------------------------------------------- the picture of the written order
V_TOP = fit_view(corners((-250.0, -410.0, Z), (30.0, 45.0, Z + 30.0)), 180, 74)


def along(cable, f):
    """A point of a cable in the finished set-up: the share f of its length."""
    name, ends, length, low, sag = SCENE[cable].hose
    (p0, d0), (p1, d1) = ((of(REST[rig], *p), REST[rig][:3, :3] @ d) for rig, p, d in ends)
    way = hose_way(name, p0, d0, p1, d1, length, low, sag)
    return tuple(way[int(round(f * (len(way) - 1)))])


def pictures():
    """Name -> step; after build()."""
    left = dict(side="left")
    names = [("CM4 보드", (14.0, -50.0, -120.0), {}), ("Pico와 저항 9개", W.BREAD[:3, 3] + [-39.5, 18.5, 8.5], left), ("SP16T: RF1 ~ RF4가 위", of(W.SWITCH, -46.0, -26.0, 4.0), {}),
             ("감쇠기 2개", of(REST["att_2"], 2.0, 0.0, 4.0), {}), ("분배기", of(W.SPLIT, -44.0, 0.0, 4.0), {}), ("필름 안테나를 붙인 상자", (-30.0, -392.0, Z + 86.0), left),
             ("피그테일 A", of(PIG["A"], -8.0, 0.0, 4.0), {}), ("피그테일 B", of(PIG["B_RFC"], -8.0, 0.0, 4.0), left)]
    names += [(f"케이블 {k}", along(f"cable_{k}", f), dict(tag=True)) for k, f in ((1, 0.62), (2, 0.36), (3, 0.5))]
    return {"SP16T_시험_놓는_자리": step(
        "자리", "책상 위에 놓는 자리", "CM4 보드는 책 두 권 위에 있습니다. 부품의 크기와 케이블의 길이로 계산한 자리라, 이대로 두면 케이블 2가 포트 16개에 모두 닿습니다.",
        9.0, V_TOP, but(RADIO, *LEADS) + COMMON + CAPS[2:], labels=[(words, tuple(at), how) for words, at, how in names], cut=True)}
