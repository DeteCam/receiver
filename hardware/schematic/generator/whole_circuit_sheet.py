"""Whole-circuit sheet: every module and every wire of the receiver on one page."""
import power_budget as pb
from power_budget import wire_va

from .radio_sheet import PORT_OF_ELEMENT
from .sheet_tools import ONE_SHEET, Sheet
from .symbol_library import (ADAPTER_1, ADXL_1, ANT_1, ATT, AX210_1, BANK, BUCK, CAP, CM4_1, FLAG, GND, M2ADP_1, MOTOR, PICO_1,
                             PIGTAIL, SP16T_1, SP_PORTS, SWITCH, TMC_1, TRIG, V5, V15, V33, WAGO2, WAGO5, WAGO5T, WILK, WILK_C,
                             pico_row)


def build_whole_circuit():
    """Power along the top (left to right), the radio path in the middle (antennas to the host), control below it
    (host to Pico H, then back to the switch, the motor driver and the tilt sensor)."""
    s = Sheet("full", "전체", "1/4 전체 회로도: 모든 모듈과 선 (위 전원 · 가운데 무선 · 아래 제어)", 1, project=ONE_SHEET, root=True)
    s.text("DeteCam 수신기 전체 회로도  ·  모든 모듈과 선 (모듈 수준: 납땜 · PCB 없이 기성 모듈을 선으로 꽂아 잇는다)", 6, 9.2, 3, True)
    typ, worst = pb.TYPICAL, pb.WORST
    small = 1.3

    # ---- power: power bank, PD trigger, the switch in the CC wire (Wago E, F) | hollow shaft | Wago A-B, capacitor,
    #             buck, Wago C-D
    top, gnd = 17, 29
    s.text("전원", 6, 12.4, 2, True)
    s.text("보조배터리 하나로 모터(15 V)와 컴퓨터(5 V)를 함께 돌린다", 10.5, 12.4, 1.5, True)
    s.sym(BANK, "BT1", "보조배터리", pin=("VBUS", (19, top)), note="USB-C PD 15 V · 3 A", fs=1.6)
    s.sym(TRIG, "A1", "USB PD 트리거", pin=("VBUS", (42, top)), note="딥 스위치 15 V", fs=1.6)
    cc = top + 4                                # the CC wire of the cable: cut in the middle, the switch closes it
    for y in (top, top + 2):
        s.wire((19, y), (42, y))
    s.text("P1 USB-C 케이블 · " + wire_va("P1"), 19.2, top - 0.4, small)
    for ref, name, x0 in (("TB1", "와고 E", 22), ("TB6", "와고 F", 36)):
        s.sym(WAGO2, ref, name, pin=("2", (x0, cc)), text="xy", tx=((x0 - 1.5, cc + 5.6), (x0 + 1.2, cc + 5.6)), fs=1.6)
        s.junction(x0, cc)
        s.junction(x0 + 2, cc)
    s.wire((19, cc), (22, cc), (24, cc), (28, cc))
    s.wire((32, cc), (36, cc), (38, cc), (42, cc))
    s.sym(SWITCH, "S1", "KCD-101A", at=(30, cc), text="xy", tx=((26.6, cc + 2.6), (28.6, cc + 2.6)), fs=1.6)
    s.text("CC 신호선만 끊는다\n(1 mA 아래)", 26.6, cc + 4.6, small)
    s.text("SW1", 25, cc - 0.4, small)
    s.text("SW2", 33.2, cc - 0.4, small)
    s.wire((54, top), (65, top), (68, top))
    s.junction(65, top)
    s.power(FLAG, 65, top)
    s.text("P2 · " + wire_va("P2"), 54.6, top - 0.4, small)
    s.wire((54, top + 4), (54, gnd), (65, gnd), (68, gnd))
    s.junction(65, gnd)
    s.power(FLAG, 65, gnd)
    s.text("P3 · " + wire_va("P3"), 54.6, gnd - 0.4, small)
    s.dash((63, 12.6), (63, gnd + 3))
    s.text("속 빈 축", 63.4, 13.4, small)
    s.text("받침 (끄덕이지 않음)", 62.5, gnd + 3, 1.5, True, just="right")
    s.text("머리 상자 (±40° 끄덕임)", 63.6, gnd + 3, 1.5, True)
    holes = lambda x0: [x0 + 2 * k for k in range(5)]
    s.sym(WAGO5, "TB2", "와고 A (+15 V)", pin=("1", (68, top)), text="xy", tx=((66.5, top + 5.6), (69.2, top + 5.6)), fs=1.6)
    s.sym(WAGO5T, "TB3", "와고 B (GND)", pin=("1", (68, gnd)), text="xy", tx=((66.5, gnd - 4.5), (69.2, gnd - 4.5)), fs=1.6)
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(68)])
        for x in holes(68):
            s.junction(x, y)
    s.sym(CAP, "C1", "100 µF 35 V", at=(80, 23), text="xy", tx=((81.2, 22.5), (81.2, 24.1)), fs=1.4)
    s.wire((76, top), (80, top), (84, top), (88, top))
    s.wire((80, top), (80, 21.5))
    s.wire((80, 24.5), (80, gnd))
    s.wire((76, gnd), (80, gnd), (84, gnd), (86, gnd))
    for x in (80, 84):
        s.junction(x, top)
        s.junction(x, gnd)
    s.power(V15, 84, top)
    s.power(GND, 84, gnd)
    s.sym(BUCK, "A2", "벅 15 → 5 V", pin=("IN+", (88, top)), note="출력 5 V · %g A까지" % pb.BUCK_A, fs=1.6)
    s.wire((88, top + 4), (86, top + 4), (86, gnd))
    s.text("P5 입력 %s\nP6 출력 %s" % (wire_va("P5"), wire_va("P6")), 88.3, top + 9, small)
    s.sym(WAGO5, "TB4", "와고 C (+5 V)", pin=("1", (106, top)), text="xy", tx=((104.5, top + 5.6), (107.2, top + 5.6)), fs=1.6)
    s.sym(WAGO5T, "TB5", "와고 D (GND)", pin=("1", (106, gnd)), text="xy", tx=((104.5, gnd - 4.5), (107.2, gnd - 4.5)), fs=1.6)
    s.wire((100, top), (106, top))
    s.wire((100, top + 4), (102, top + 4), (102, gnd), (106, gnd))
    for y in (top, gnd):
        s.wire(*[(x, y) for x in holes(106)])
        s.wire((114, y), (118, y))
        for x in holes(106):
            s.junction(x, y)
    s.power(V5, 118, top)
    s.power(GND, 118, gnd)
    s.text("전원 요약 (계산값 · 판매 표기 · 데이터시트 값이고 실물로 잰 값이 아니다. 표와 근거는 2쪽)", 123, 14.6, 1.5, True)
    s.text("· 보조배터리 15 V: 보통 %.2f A · 최대 %.2f A = %.1f W (한도 %g A · %g W의 %d %%)\n"
           "· 벅 5 V 출력: 최대 %.2f A (한도 %g A) = CM4 보드 %.2f A + SP16T %.2f A (가정)\n"
           "· 모터 드라이버 VM: 최대 %.2f A (Vref 상한 %.2f V) · 3.3 V (Pico 3V3 OUT): 약 5 mA (추정)\n"
           "· 선 옆 숫자 = 전압 · 보통 / 최대 전류 (보통 = 캡처만, 최대 = 모터가 돌며 캡처)\n"
           "· 와고에 꽂는 선  A: P2 · P5 · L1 · C1    B: P3 · P5 · L2 · C1\n"
           "　　　　　　　 C: P6 · U2 · X1    D: P6 · U2 · X1  (빈 구멍은 2쪽)\n"
           "　　　　　　　 E: P1의 CC · SW1    F: P1의 CC · SW2\n"
           "· S1은 케이블(P1) 안의 CC 선만 끊는다. 끊으면 보조배터리가 15 V를 스스로 끈다\n"
           "· 와고 B와 D는 선으로 잇지 않는다:\n"
           "　벅(입력− = 출력−, 추정) · TMC2209 판 · USB로 같은 GND가 된다"
           % (typ["i15"], worst["i15"], worst["p15"], pb.BANK_A, pb.BANK_W, round(100 * worst["used"]),
              worst["i5"], pb.BUCK_A, worst["i_board"], worst["i_sp16t"], pb.I_VM_MAX, pb.VREF_LIMIT), 123, 25.2, 1.4)

    # ---- radio: ring elements, SP16T, attenuator 1, Wilkinson 2, attenuator 2, pigtail, AX210 | reference antenna above
    sx, sy = 44, 41
    s.sym(SP16T_1, "A7", "SP16T Core Board", at=(sx, sy), text="xy", tx=((sx + 8, sy + 4.4), (sx + 8, sy + 6.3)), fs=1.8)
    s.text("무선 포트 16 → 공통 1", sx + 8, sy + 8, 1.3)
    s.text("제어 헤더에서 비우는 핀", sx + 25.5, sy + 10.9, 1.2, just="right")
    s.text("제어 헤더 2 × 8 (핀 번호 = 줄 · 왼쪽 L / 오른쪽 R)", sx + 5, sy + 23.3, 1.2)
    element_of = {v: k for k, v in PORT_OF_ELEMENT.items()}
    for j, port in enumerate(SP_PORTS):
        y, e = sy + 1.5 + 1.5 * j, element_of[port]
        s.sym(ANT_1, "AE%d" % (e + 1), "소자 %d (%s 단)" % (e, "위" if e % 2 == 0 else "아래"), pin=("1", (25, y)), text="xy",
              tx=((11, y + 0.3), (15, y + 0.3)), fs=small)
        s.sym(ADAPTER_1, "CP%d" % (e + 1), "", pin=("1", (27, y)), text="xy", tx=((29.4, y + 0.3), (29.4, y + 0.3)), fs=1.2)
        s.wire((25, y), (27, y))
        s.wire((35, y), (sx - 2, y))
    s.text("무선", 6, sy - 4.4, 2, True)
    s.text("50 Ω 동축 · SMA. 고리 소자 16개를 하나씩 골라 같은 패킷에서 기준 안테나와 견준다", 10.5, sy - 4.4, 1.5, True)
    s.text("고리 소자 16개 · 필름 안테나 Molex 146153-9300", 11, sy - 1.6, small)
    s.text("CP: U.FL–SMA 어댑터", 27, sy - 0.4, 1.2)
    s.wire((sx + 4, sy - 2), (sx + 4, sy - 3))
    s.power(V5, sx + 4, sy - 3)
    s.text("X1 · %s (가정)" % wire_va("X1"), sx + 4.6, sy - 1.9, 1.2)
    xh = s.tip("A7", "XH-")
    s.power(GND, *xh)
    s.text("X1", xh[0] - 1.6, xh[1] - 0.4, 1.2)
    com = s.tip("A7", "COM")
    s.sym(ATT, "AT1", "6 dB", pin=("1", (75, com[1])), text="above1", fs=1.5)
    s.wire(com, (75, com[1]))
    s.sym(WILK_C, "PS2", "윌킨슨 2", pin=("1", (91, com[1])), text="above1", fs=1.5)
    s.wire((85, com[1]), (91, com[1]))
    s.label("J3", 86.6, com[1], 1.4)
    y2, ya = com[1] - 2, com[1] - 6
    s.sym(ATT, "AT2", "6 dB", pin=("1", (109, y2)), text="above1", fs=1.5)
    s.wire((103, y2), (109, y2))
    s.label("J4", 104.6, y2, 1.4)
    s.sym(PIGTAIL, "W2", "피그테일 10 cm", pin=("SMA", (121, y2)), text="above1", fs=1.4)
    s.wire((119, y2), (121, y2))
    s.sym(AX210_1, "A8", "Intel AX210NGW", at=(135, y2 - 6), text="xy", tx=((139, y2 - 2.2), (139, y2 - 0.5)), fs=1.5)
    s.text("M.2 2230", 139, y2 + 1, 1.2)
    s.wire((131, y2), (133, y2))
    s.sym(ANT_1, "AE17", "기준 안테나 (고리 가운데 · 세움)", pin=("1", (62, ya - 5)), text="xy",
          tx=((51.5, ya - 6.2), (54, ya - 6.2)), fs=small)
    s.sym(ADAPTER_1, "CP17", "", pin=("1", (64, ya - 5)), text="xy", tx=((66.2, ya - 4.7), (66.2, ya - 4.7)), fs=1.2)
    s.wire((62, ya - 5), (64, ya - 5))
    s.sym(WILK, "PS1", "윌킨슨 1", pin=("S", (75, ya - 5)), text="above1", fs=1.5)
    s.wire((72, ya - 5), (75, ya - 5))
    s.sym(PIGTAIL, "W1", "피그테일 10 cm", pin=("SMA", (121, ya)), text="above1", fs=1.4)
    s.wire((87, ya - 7), (119, ya - 7), (119, ya), (121, ya))
    s.label("J1", 100, ya - 7, 1.4)
    s.wire((131, ya), (133, ya))
    s.wire((87, ya - 3), (89, ya - 3), (89, y2 - 2), (91, y2 - 2))
    s.label("J2", 87.4, ya - 3, 1.4)
    s.text("체인 A (ANT A) = 기준 안테나,  체인 B (ANT B) = 고리 소자 하나 + 앵커(기준 → PS1 → J2 → PS2)\n"
           "경로 손실 2.4 GHz (계산값 · 추정): 고리 → 체인 B 21.5 dB · 기준 → 체인 A 5.8 dB · 앵커 15.8 dB\n"
           "J1 · J2는 RG316 15 cm, J3 · J4는 20 cm. 어느 MHF4 단자가 체인 A · B인지는 벤치에서 정한다 (4쪽)", 75, com[1] + 8.2, 1.4)

    # ---- host: AX210 -> M.2 adapter -> CM4 board, USB to Pico H
    m2 = s.tip("A8", "M2")
    s.sym(M2ADP_1, "A9", "M.2 어댑터", at=(m2[0] - 5, m2[1] + 2), text="xy", tx=((m2[0] - 4.4, m2[1] + 3.75), (m2[0] - 2.6, m2[1] + 3.75)),
          fs=small)
    s.wire(m2, (m2[0], m2[1] + 1))
    s.text("A+E키", m2[0] + 0.5, m2[1] + 1.3, 1.2)
    s.text("M키 (51 mm로 끊어 씀)", m2[0] + 0.5, m2[1] + 6.2, 1.2)
    hx, hy = m2[0] - 22, m2[1] + 8.5
    s.sym(CM4_1, "A6", "CM4-IO-BASE-A + CM4", at=(hx, hy), text="xy", tx=((hx + 8, hy + 3.4), (hx + 8, hy + 5.3)), fs=1.6)
    s.wire((m2[0], m2[1] + 5.5), (m2[0], hy - 2))
    s.text("USB-A (아래 단자)", hx + 0.5, hy + 8.5, 1.2)
    s.text("USB-C 전원 단자 · %g~%g V" % (pb.CM4_MIN_V, pb.CM4_MAX_V), hx + 27.5, hy + 8.5, 1.2, just="right")
    cv, cg = s.tip("A6", "C_VBUS"), s.tip("A6", "C_GND")
    s.wire(cv, (cv[0] + 2, cv[1]))
    s.power(V5, cv[0] + 2, cv[1])
    s.wire(cg, (cg[0] + 2, cg[1]))
    s.power(GND, cg[0] + 2, cg[1])
    s.text("U2", cv[0] + 0.2, cv[1] - 0.4, 1.2)
    s.text("U2", cg[0] + 0.2, cg[1] - 0.4, 1.2)
    s.text("U2 · " + wire_va("U2"), cv[0] - 3, hy - 0.6, 1.2)

    # ---- control: Pico H in the middle, wires run left to the switch header, the motor driver and the tilt sensor
    px, py = 82, hy
    s.sym(PICO_1, "A3", "Raspberry Pi Pico H", at=(px, py), text="xy", tx=((px + 1.2, py + 2.8), (px + 1.2, py + 4.6)), fs=1.6)
    s.text("거꾸로 놓음 · 핀 번호는 기판의 1~40", px + 1.2, py + 6, 1.2)
    s.text("마이크로 USB", px + 10.4, py + 7.8, 1.2)
    used = ("3", "4", "5", "6", "7", "9", "10", "11", "12", "14", "15", "16", "17", "18", "19", "20", "36", "38")
    s.nc(*[s.tip("A3", str(k)) for k in range(1, 41) if str(k) not in used])
    for i, name in enumerate(("U1_VBUS", "U1_D-", "U1_D+", None)):
        a, b = s.tip("A3", ("B1", "B2", "B3", "B5")[i]), s.tip("A6", ("A_VBUS", "A_D-", "A_D+", "A_GND")[i])
        if name:
            s.wire(a, b)
            s.label(name, a[0] + 1.5, a[1], small)
        else:
            s.wire(a, (a[0] + 10, a[1]), b)
            s.junction(a[0] + 10, a[1])
            s.power(GND, a[0] + 10, a[1])
    s.text("U1 ㄱ자 USB-A ↔ 마이크로 USB 25 cm · VBUS %s" % wire_va("U1"), px + 21, py - 0.4, 1.2)
    for pin, hdr, name in (("3", "8L", None), ("4", "2L", "D1"), ("5", "4R", "D2"), ("6", "3R", "D3"), ("7", "3L", "D4"),
                           ("9", "2R", "D5"), ("10", "4L", "D6"), ("11", "5R", "D7"), ("12", "5L", "D8"), ("14", "6R", "D9")):
        a, b = s.tip("A3", pin), s.tip("A7", hdr)
        s.wire(a, (b[0], a[1]), b)
        if name:
            s.label(name, px - 6.5, a[1], small)
        else:                                   # D10 joins the Pico ground to the header ground
            s.text("D10", px - 6.5, a[1] - 0.3, small)
            s.wire(b, (b[0] + 3, b[1]))
            s.junction(*b)
            s.power(GND, b[0] + 3, b[1])
    s.nc(*[s.tip("A7", p) for p in ("1L", "1R", "6L", "7L", "7R", "8R")])
    for pin, k in (("36", V33), ("38", GND)):
        a = s.tip("A3", pin)
        x = a[0] + (7 if k == V33 else 3)
        s.wire(a, (x, a[1]))
        s.power(k, x, a[1])
        s.text("D14" if k == V33 else "D18", a[0] + 1.2, a[1] - 0.4, 1.2)
    tx0, ty0 = 28, py + pico_row(15) - 3
    s.sym(TMC_1, "A4", "MKS TMC2209 V2.0", at=(tx0, ty0), text="xy", tx=((tx0 + 4.6, ty0 + 5), (tx0 + 4.6, ty0 + 6.7)), fs=1.5)
    s.text("1/8 스텝 · Vref %.2f V\n(상한 %.2f V)" % (pb.VREF_START, pb.VREF_LIMIT), tx0 + 4.6, ty0 + 9, 1.2)
    for pin, name, to in (("15", "D11", "EN"), ("16", "D12", "STEP"), ("17", "D13", "DIR"), ("18", None, "GND_L")):
        a, b = s.tip("A3", pin), s.tip("A4", to)
        if name:
            s.wire(a, b)
            s.label(name, px - 6.5, a[1], small)
        else:
            s.wire(b, (b[0] + 3, b[1]), a)
            s.junction(b[0] + 3, b[1])
            s.power(GND, b[0] + 3, b[1])
            s.text("D15", px - 6.5, a[1] - 0.3, small)
    s.nc(*[s.tip("A4", p) for p in ("MS1", "MS2", "PDN", "CLK")])
    vm, vio, gm = s.tip("A4", "VM"), s.tip("A4", "VIO"), s.tip("A4", "GND_M")
    s.power(V15, *vm)
    s.power(V33, *vio)
    s.power(GND, *gm)
    s.text("L1", vm[0] - 1.6, vm[1] + 1.4, 1.2)
    s.text("D14", vio[0] + 0.4, vio[1] + 1.4, 1.2)
    s.text("L2", gm[0] - 1.6, gm[1] - 0.4, 1.2)
    s.text("L1 · L2 · " + wire_va("L1 · L2"), tx0 + 6, vm[1] - 2.6, 1.2)
    mx, my = 15, ty0 + 7.5
    s.sym(MOTOR, "M1", "NEMA17 웜기어 스텝 모터 (감속비 51)", at=(mx, my), mirror=True, text="xy",
          tx=((mx - 5, my + 3.6), (mx - 5, my + 5.2)), fs=1.4)
    t = {k: s.tip("A4", k) for k in ("2B", "2A", "1A", "1B")}
    p = {k: s.tip("M1", k) for k in "1234"}
    s.wire(t["1A"], p["3"])
    s.wire(t["1B"], p["4"])
    s.wire(t["2A"], (p["1"][0], t["2A"][1]), p["1"])
    s.wire(t["2B"], (p["2"][0], t["2B"][1]), p["2"])
    for k in ("2B", "2A", "1A", "1B"):
        s.label("P4_" + k, 22.4, t[k][1], 1.2)
    s.dash((22, ty0 - 0.5), (22, ty0 + 10.5))
    s.text("속 빈 축", 19.2, ty0 - 0.8, small)
    ax0, ay0 = 58, py + pico_row(19) - 3
    s.sym(ADXL_1, "A5", "ADXL345 GY-291", at=(ax0, ay0), text="xy", tx=((ax0, ay0 + 9), (ax0 + 1.8, ay0 + 9)), fs=1.5)
    s.text("기울기 센서 · I2C 주소 0x53", ax0, ay0 + 10.3, 1.2)
    for pin, name, to in (("19", "D16", "SDA"), ("20", "D17", "SCL")):
        a, b = s.tip("A3", pin), s.tip("A5", to)
        s.wire(a, b)
        s.label(name, px - 6.5, a[1], small)
    vc, gd = s.tip("A5", "VCC"), s.tip("A5", "GND")
    s.wire(vc, (vc[0] + 2, vc[1]))
    s.power(V33, vc[0] + 2, vc[1])
    s.wire(gd, (gd[0] + 2, gd[1]))
    s.power(GND, gd[0] + 2, gd[1])
    s.text("D14", vc[0] + 0.2, vc[1] - 0.4, 1.2)
    s.text("D18", gd[0] + 0.2, gd[1] - 0.4, 1.2)
    s.nc(*[s.tip("A5", p) for p in ("CS", "SDO", "INT1", "INT2")])
    s.text("제어", 6, sy + 32, 2, True)
    s.text("신호는 모두 3.3 V다. GP 핀 · CTRL1~9 · EN · STEP · DIR · SDA · SCL에 5 V를 넣지 않는다", 10.5, sy + 32, 1.5, True)
    s.text("· D1~D9: Pico GP2~GP10 → SP16T CTRL1~9 (9선을 한 번에 바꾼다) · D10: GND\n"
           "· D11~D13: EN · STEP · DIR (EN 낮음 = 모터 켜짐) · D15: GND\n"
           "· D16 · D17: I2C1 SDA · SCL → ADXL345 (기울기 센서)\n"
           "· D14 (3.3 V, Y 갈래 점퍼): Pico 핀 36 → A4 VDD(VIO)와 A5 VCC · %s\n"
           "· D18: Pico 핀 38 GND → A5 GND\n"
           "· D1~D10은 듀폰 암–암 20 cm, D11~D18은 10 cm. P4는 모터 선 4가닥(와고 221-412 4개로 듀폰 점퍼 D19~D22와 이음)\n"
           "· Pico의 5 V는 CM4 보드 USB-A에서(U1), AX210의 3.3 V는 CM4 보드가 M.2 자리에 만든다" % wire_va("D14"),
           7, sy + 39.6, 1.4)

    # ---- how to read
    s.text("읽는 법", 112, 84.2, 1.8, True)
    s.text("· 모듈 하나가 기호 하나다. 모듈 안쪽 회로는 그리지 않았다. 핀 · 선 이름은 hardware/배선표.md와 같다\n"
           "· 위 띠는 전원(왼쪽 → 오른쪽), 가운데는 무선 신호(안테나 → AX210 → CM4 보드), 아래는 제어다.\n"
           "　제어는 CM4 보드에서 Pico H를 거쳐 스위치 · 모터 쪽으로 되돌아가므로 오른쪽 → 왼쪽으로 읽는다\n"
           "· +15V · +5V · +3V3 · GND 기호는 같은 이름끼리 한 넷이다. 먼 전원선은 선을 긋지 않고 이 기호로 이었고,\n"
           "　기호 옆 글(L1 · L2 · U2 · X1 · D14 · D18)이 그 전원선의 이름이다\n"
           "· × 표는 비워 두는 핀, 점은 선이 이어진 곳이다. 교차하는 선은 없다\n"
           "· 속 빈 축(파선)을 건너는 선은 6가닥: P2 · P3 · P4(4가닥)\n"
           "· 참조 번호: A 모듈 · AE 안테나 · AT 감쇠기 · BT 배터리 · C 콘덴서 · CP 어댑터 · M 모터 ·\n"
           "　PS 분배기(윌킨슨) · S 스위치 · TB 와고 · W 피그테일\n"
           "· 기능별로 나눈 그림과 표: 2쪽 전원(전력 예산 · 선마다 전류 · 정격) · 3쪽 제어(신호 전압) · 4쪽 무선(경로 손실)\n"
           "· 설계값이며 실물로 잇고 확인한 것이 아니다. 배선표와의 대조: check_netlist_against_wiring.py",
           112, 96.4, 1.4)
    return s
