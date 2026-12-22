#!/usr/bin/env python3
"""Compare a netlist exported from a KiCad schematic of the receiver with the wiring table.

The expected connections below were typed from hardware/배선표.md (pin tables 2.1-2.5, wire list 3),
hardware/SP16T_스위치_제어표.md section 1 (header positions) and hardware/조립_순서.md sections 3 and 4
(radio chain, element-to-port pairs), not from the schematic generator.

The same circuit is drawn in two KiCad projects, so there are two netlists. Each one is compared on its own with the
same expected connections, and both must agree with the wiring table:

    # one sheet with every module and every wire
    kicad-cli sch export netlist --format kicadsexpr -o detecam_receiver.net detecam_receiver.kicad_sch
    python3 check_netlist_against_wiring.py detecam_receiver.net

    # the power, control and radio sheets (by function)
    kicad-cli sch export netlist --format kicadsexpr -o detecam_receiver_by_function.net detecam_receiver_by_function.kicad_sch
    python3 check_netlist_against_wiring.py detecam_receiver_by_function.net

Without an argument the script reads detecam_receiver.net. The exit status is 0 when the netlist agrees and 1 when it differs.
export_schematic.sh exports both netlists and runs both comparisons.

Reference designators: BT1 power bank, A1 PD trigger, S1 power switch, TB1 Wago E, TB2 Wago A, TB3 Wago B, TB4 Wago C,
TB5 Wago D, C1 capacitor, A2 buck, A3 Pico H, A4 TMC2209, A5 ADXL345, A6 CM4 board, A7 SP16T, A8 AX210, A9 M.2 adapter,
M1 motor, AE1-AE16 ring elements 0-15, AE17 reference antenna, CP adapters, AT attenuators, PS dividers, W pigtails.
"""
import os
import re
import sys

# wire name, one end, other end.  ("TB2", "*") means any hole of that Wago (all holes are one conductor).
WIRES = [
    ("P1 VBUS", ("BT1", "VBUS"), ("A1", "VBUS")), ("P1 CC", ("BT1", "CC"), ("A1", "CC")), ("P1 GND", ("BT1", "GND"), ("A1", "GND")),
    ("SW2", ("A1", "OUT+"), ("S1", "1")), ("SW1", ("S1", "2"), ("TB1", "*")),
    ("P2", ("TB1", "*"), ("TB2", "*")), ("P3", ("A1", "OUT-"), ("TB3", "*")),
    ("P5 +", ("A2", "IN+"), ("TB2", "*")), ("P5 -", ("A2", "IN-"), ("TB3", "*")),
    ("P6 +", ("A2", "OUT+"), ("TB4", "*")), ("P6 -", ("A2", "OUT-"), ("TB5", "*")),
    ("L1", ("A4", "VM"), ("TB2", "*")), ("L2", ("A4", "GND_M"), ("TB3", "*")),
    ("C1 +", ("C1", "1"), ("TB2", "*")), ("C1 -", ("C1", "2"), ("TB3", "*")),
    ("U2 red", ("A6", "C_VBUS"), ("TB4", "*")), ("U2 black", ("A6", "C_GND"), ("TB5", "*")),
    ("X1 red", ("A7", "XH+"), ("TB4", "*")), ("X1 black", ("A7", "XH-"), ("TB5", "*")),
    ("D1", ("A3", "4"), ("A7", "2L")), ("D2", ("A3", "5"), ("A7", "4R")), ("D3", ("A3", "6"), ("A7", "3R")),
    ("D4", ("A3", "7"), ("A7", "3L")), ("D5", ("A3", "9"), ("A7", "2R")), ("D6", ("A3", "10"), ("A7", "4L")),
    ("D7", ("A3", "11"), ("A7", "5R")), ("D8", ("A3", "12"), ("A7", "5L")), ("D9", ("A3", "14"), ("A7", "6R")),
    ("D10", ("A3", "3"), ("A7", "8L")),
    ("D11", ("A3", "15"), ("A4", "EN")), ("D12", ("A3", "16"), ("A4", "STEP")), ("D13", ("A3", "17"), ("A4", "DIR")),
    ("D14 a", ("A3", "36"), ("A4", "VIO")), ("D14 b", ("A3", "36"), ("A5", "VCC")),
    ("D15", ("A3", "18"), ("A4", "GND_L")),
    ("D16", ("A3", "19"), ("A5", "SDA")), ("D17", ("A3", "20"), ("A5", "SCL")), ("D18", ("A3", "38"), ("A5", "GND")),
    ("U1 VBUS", ("A6", "A_VBUS"), ("A3", "B1")), ("U1 D-", ("A6", "A_D-"), ("A3", "B2")),
    ("U1 D+", ("A6", "A_D+"), ("A3", "B3")), ("U1 GND", ("A6", "A_GND"), ("A3", "B5")),
    ("P4 2B", ("A4", "2B"), ("M1", "2")), ("P4 2A", ("A4", "2A"), ("M1", "1")),
    ("P4 1A", ("A4", "1A"), ("M1", "3")), ("P4 1B", ("A4", "1B"), ("M1", "4")),
    ("SP16T common - attenuator 1", ("A7", "COM"), ("AT1", "1")), ("J3", ("AT1", "2"), ("PS2", "1")),
    ("J4", ("PS2", "S"), ("AT2", "1")), ("attenuator 2 - pigtail of chain B", ("AT2", "2"), ("W2", "SMA")),
    ("pigtail - chain B", ("W2", "MHF4"), ("A8", "ANT_B")),
    ("reference antenna cable", ("AE17", "1"), ("CP17", "1")), ("adapter - Wilkinson 1", ("CP17", "2"), ("PS1", "S")),
    ("J1", ("PS1", "1"), ("W1", "SMA")), ("pigtail - chain A", ("W1", "MHF4"), ("A8", "ANT_A")),
    ("J2", ("PS1", "2"), ("PS2", "2")),
    ("M.2 card - adapter", ("A8", "M2"), ("A9", "AE")), ("M.2 adapter - CM4 board", ("A9", "M"), ("A6", "M2")),
]
# ring element -> SP16T port (조립_순서.md section 4)
PORT_OF_ELEMENT = {0: "B3", 2: "B4", 14: "B2", 4: "B5", 12: "B1", 6: "B6", 1: "B7", 10: "B8", 15: "R1", 8: "R2", 3: "R3", 13: "R4",
                   5: "L1", 11: "L2", 7: "L3", 9: "L4"}
for element, port in sorted(PORT_OF_ELEMENT.items()):
    WIRES.append(("element %d film cable" % element, ("AE%d" % (element + 1), "1"), ("CP%d" % (element + 1), "1")))
    WIRES.append(("element %d adapter - port %s" % (element, port), ("CP%d" % (element + 1), "2"), ("A7", port)))

# pin number -> pin name that the wiring table gives (배선표 2.1-2.3, SP16T 제어표 1)
PIN_NAMES = {("A3", "4"): "GP2", ("A3", "5"): "GP3", ("A3", "6"): "GP4", ("A3", "7"): "GP5", ("A3", "9"): "GP6", ("A3", "10"): "GP7",
             ("A3", "11"): "GP8", ("A3", "12"): "GP9", ("A3", "14"): "GP10", ("A3", "3"): "GND", ("A3", "15"): "GP11",
             ("A3", "16"): "GP12", ("A3", "17"): "GP13", ("A3", "36"): "3V3(OUT)", ("A3", "18"): "GND", ("A3", "19"): "GP14",
             ("A3", "20"): "GP15", ("A3", "38"): "GND",
             ("A7", "2L"): "CTRL1", ("A7", "4R"): "CTRL2", ("A7", "3R"): "CTRL3", ("A7", "3L"): "CTRL4", ("A7", "2R"): "CTRL5",
             ("A7", "4L"): "CTRL6", ("A7", "5R"): "CTRL7", ("A7", "5L"): "CTRL8", ("A7", "6R"): "CTRL9", ("A7", "8L"): "GND",
             ("A7", "1L"): "+5V", ("A7", "1R"): "+3.3V", ("A7", "8R"): "GND"}
# pins that the wiring table leaves open
OPEN = [("A7", "1L"), ("A7", "1R"), ("A7", "6L"), ("A7", "7L"), ("A7", "7R"), ("A7", "8R"),
        ("A4", "MS1"), ("A4", "MS2"), ("A4", "PDN"), ("A4", "CLK"), ("A5", "CS"), ("A5", "SDO"), ("A5", "INT1"), ("A5", "INT2")] + \
       [("A3", str(i)) for i in (1, 2, 8, 13, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 37, 39, 40)]
# grounds that are joined inside a module, not by a wire (the buck one is an assumption: a non-isolated step-down module)
INTERNAL_GROUND = [[("A2", "IN-"), ("A2", "OUT-")], [("A3", "3"), ("A3", "18"), ("A3", "38"), ("A3", "B5")],
                   [("A4", "GND_M"), ("A4", "GND_L")], [("A6", "A_GND"), ("A6", "C_GND")], [("A7", "8L"), ("A7", "XH-")]]
# one pin of every rail: these must be six different nets
RAILS = {"15 V before the switch": ("A1", "OUT+"), "+15V": ("A4", "VM"), "+5V": ("A6", "C_VBUS"), "+3V3": ("A3", "36"),
         "USB 5 V (U1)": ("A3", "B1"), "GND": ("A1", "OUT-"), "power bank VBUS (P1)": ("BT1", "VBUS")}
WAGO_HOLES = {"TB1": 2, "TB2": 5, "TB3": 5, "TB4": 5, "TB5": 5}


def read_netlist(path):
    text = open(path, encoding="utf-8").read()
    net_of, name_of, function = {}, {}, {}
    for i, block in enumerate(text.split("(net (code")[1:]):
        name_of[i] = re.search(r'\(name "([^"]*)"\)', block).group(1)
        for node in re.findall(r'\(node (.*?)\)\)', block):
            ref, pin = re.search(r'\(ref "([^"]*)"\) \(pin "([^"]*)"', node).groups()
            f = re.search(r'\(pinfunction "([^"]*)"', node)
            net_of[(ref, pin)] = i
            function[(ref, pin)] = f.group(1) if f else ""
    return net_of, name_of, function


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "detecam_receiver.net")
    net_of, name_of, function = read_netlist(path)
    bad = []

    def pin(p):
        return (p[0], "1") if p[1] == "*" else p

    ok = 0
    for name, a, b in WIRES:
        a, b = pin(a), pin(b)
        if a in net_of and b in net_of and net_of[a] == net_of[b]:
            ok += 1
        else:
            bad.append("wire %s: %s and %s are not on one net" % (name, a, b))
    print("선(가닥) 끝 대조: 맞음 %d개, 다름 %d개 (모두 %d가닥)" % (ok, len(WIRES) - ok, len(WIRES)))

    ok_names = sum(1 for p, nm in PIN_NAMES.items() if function.get(p) == nm)
    bad += ["pin %s is named %r, the wiring table says %r" % (p, function.get(p), nm) for p, nm in PIN_NAMES.items()
            if function.get(p) != nm]
    print("핀 번호와 핀 이름 대조: 맞음 %d개, 다름 %d개" % (ok_names, len(PIN_NAMES) - ok_names))

    members = {}
    for p, i in net_of.items():
        members.setdefault(i, set()).add(p)
    ok_open = sum(1 for p in OPEN if p in net_of and len(members[net_of[p]]) == 1)
    bad += ["pin %s should be open" % (p,) for p in OPEN if not (p in net_of and len(members[net_of[p]]) == 1)]
    print("비워 둘 핀: 비어 있음 %d개, 이어져 있음 %d개" % (ok_open, len(OPEN) - ok_open))

    rails = {k: net_of.get(p) for k, p in RAILS.items()}
    distinct = len(set(rails.values())) == len(rails) and None not in rails.values()
    if not distinct:
        bad.append("rails share a net: %s" % rails)
    print("전압이 다른 넷 %d개가 서로 떨어져 있음: %s" % (len(rails), "예" if distinct else "아니오"))

    # the schematic must have no connection that the wiring table does not have: build the expected groups and compare all of them
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        parent[find(x)] = find(y)

    for tb, holes in WAGO_HOLES.items():
        for h in range(2, holes + 1):
            union((tb, "1"), (tb, str(h)))
    for _, a, b in WIRES:
        union(pin(a), pin(b))
    for group in INTERNAL_GROUND:
        for p in group[1:]:
            union(group[0], p)
    expected = {}
    for p in list(parent):
        expected.setdefault(find(p), set()).add(p)
    expected = {frozenset(v) for v in expected.values()}
    actual = {frozenset(v) for v in members.values() if len(v) > 1}
    print("넷 묶음 대조: 배선표에서 만든 묶음 %d개, 회로도 넷 %d개, 같은 것 %d개" % (len(expected), len(actual), len(expected & actual)))
    for group in sorted(expected - actual, key=sorted):
        bad.append("expected group missing in the schematic: %s" % sorted(group))
    for group in sorted(actual - expected, key=sorted):
        bad.append("schematic net not in the wiring table: %s" % sorted(group))

    for line in bad:
        print("  다름:", line)
    print("결과: %s" % ("회로도와 배선표가 맞는다" if not bad else "다른 곳 %d개" % len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
