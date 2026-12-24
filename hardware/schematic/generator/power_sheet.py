"""Power sheet: power bank, PD trigger, switch, Wago connectors, buck, and the tables of currents and ratings."""
import power_budget as pb
from power_budget import amps, drop_text, volts_text, wire_va

from .sheet_tools import Sheet
from .symbol_library import BANK, BUCK, CAP, CM4, FLAG, GND, SP16T, SWITCH, TMC, TRIG, V5, V15, WAGO2, WAGO5, WAGO5T


def build_power():
    """Power runs left to right along the top rail (15 V, after the buck 5 V) and comes back along the bottom rail (GND).
    A Wago is drawn with its rail running on to the right: every wire that leaves the Wago is one branch of that rail, and
    the text beside each hole names the wire that goes into it."""
    s = Sheet("power", "전원", "2/4 전원: 보조배터리 PD 15 V → PD 트리거 → 와고 A–B → 벅 5 V → 와고 C–D", 2)
    s.text("전원  ·  보조배터리 하나로 모터(15 V)와 컴퓨터(5 V)를 함께 돌린다", 8, 9, 3, True)
    s.text("선 옆 숫자 = 전압 · 보통 전류 / 최대 전류 (보통 = 캡처만, 최대 = 모터가 돌며 캡처).  "
           "모두 계산값 · 판매 표기 · 데이터시트 값이고 실물로 잰 값이 아니다.", 8, 11.6, 1.8)
    top, gnd = 24, 50                   # the two rails
    mid = (top + gnd) // 2 - 2          # supply pin of every load, its ground pin is 4 below
    xa, xb, xc, xd, xe, xf = 86, 101, 115, 123, 134, 146    # branches: A4, A2 input, A2 output, Wago C-D hole 1, A7, A6
    typ, worst = pb.TYPICAL, pb.WORST
    holes = lambda x0: [x0 + 2 * k for k in range(5)]

    def rail(y, *xs):
        """Horizontal wire through xs, with a junction dot at every point between its two ends."""
        s.wire(*[(x, y) for x in xs])
        for x in xs[1:-1]:
            s.junction(x, y)

    def load(x):
        """Branch of one load: from the top rail down into its supply pin, from its ground pin down to the bottom rail."""
        s.wire((x, top), (x, mid), (x + 1, mid))
        s.wire((x + 1, mid + 4), (x, mid + 4), (x, gnd))

    def plugged(x0, y, names):
        """Beside each hole of a Wago: the wire that goes into it."""
        for k, name in enumerate(names):
            s.text(name, x0 + 2 * k, y, 1.3, just="")           # no left or right: centred on the hole

    # ---- base: power bank, PD trigger, and the power switch in the CC wire of the cable between them (Wago E and F)
    s.text("받침 (끄덕이지 않음)", 8, top - 7.5, 2.2, True)
    s.sym(BANK, "BT1", "보조배터리", pin=("VBUS", (18, top)), note="USB-C PD")
    s.text("15 V × 3 A = 45 W까지\n(판매 표기)", 8, top + 7.6, 1.4)
    s.sym(TRIG, "A1", "USB PD 트리거", pin=("VBUS", (41, top)), note="딥 스위치 15 V")
    s.text("정격 전류 미확인\n단자 번호: 받은 뒤 확인", 43, top + 7.6, 1.4)
    cc = top + 4                        # the CC wire is the lowest of the three, so that the switch can hang under it
    for y in (top, top + 2):
        s.wire((18, y), (41, y))
    s.text("P1 USB-C 케이블 0.3 m (굵기 · 정격 미확인)\n" + wire_va("P1"), 18.3, top - 0.5, 1.4)
    rail(cc, 18, 21, 23, 27)
    rail(cc, 31, 35, 37, 41)
    s.sym(SWITCH, "S1", "KCD-101A", at=(29, cc), text="xy", tx=((25.4, cc + 2.6), (27.6, cc + 2.6)))
    s.text("CC 신호선만 끊는다\n(1 mA 아래)\n15 V도 GND도 아님", 25.4, cc + 5.6, 1.4)
    s.text("SW1", 24, cc - 0.5, 1.4)
    s.text("SW2", 32.4, cc - 0.5, 1.4)
    for ref, name, x0, wires in (("TB1", "와고 E (221-412)", 21, ("CC", "SW1")),
                                 ("TB6", "와고 F (221-412)", 35, ("SW2", "CC"))):
        s.sym(WAGO2, ref, name, pin=("2", (x0, cc)), text="xy", tx=((x0 - 1.5, cc + 7.6), (x0 + 1.4, cc + 7.6)))
        plugged(x0, cc + 5.4, wires)
    s.text("전원을 켜고 끄는 법", 8, top + 16.6, 1.8, True)
    s.text("· 케이블(P1) 안의 CC 선 한 가닥만 잘라 와고 E와 F에 꽂고, 그 사이에 스위치를 넣는다. 15 V는 스위치를 지나지 않는다\n"
           "· 끄면 보조배터리는 케이블이 빠졌다고 보고 15 V를 끈다. 케이블을 뽑는 것과 같다\n"
           "· 켜면 보조배터리가 5 V부터 시작해 15 V로 천천히 올린다 (USB PD 규격: 0.03 V/µs 아래)\n"
           "· 산 보조배터리가 정말 이렇게 꺼지고 켜지는지는 조립하기 전에 책상에서 본다", 8, top + 21.6, 1.6)
    s.text("P2 빨강 22 AWG 50 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P2"), pb.wire_drop("P2")), 53.6, top - 0.5, 1.4)
    s.wire((53, top + 4), (53, gnd))
    s.text("P3 검정 22 AWG 50 cm\n%s\n허용 7 A · 강하 %.2f V" % (wire_va("P3"), pb.wire_drop("P3")), 53.6, gnd - 0.5, 1.4)
    s.dash((62, top - 5.5), (62, gnd + 3.5))
    s.text("속 빈 축", 62.4, top - 4.4, 1.5)
    # ---- 15 V: Wago A (top) and B (bottom), capacitor, motor driver, buck input
    s.text("머리 상자 (±40° 끄덕임)", 63, top - 7.5, 2.2, True)
    rail(top, 53, 64, *holes(66), 78, xa, xb)
    rail(gnd, 53, 64, *holes(66), 78, xa, xb)
    s.power(FLAG, 64, top)
    s.power(FLAG, 64, gnd)
    s.sym(WAGO5, "TB2", "와고 A (+15 V)", pin=("1", (66, top)), text="xy", tx=((64.5, top + 7.3), (67.4, top + 7.3)))
    plugged(66, top + 5.4, ("P2", "P5", "L1", "빈", "C1"))
    s.text("221-415 · 32 A (데이터시트)", 64.5, top + 8.5, 1.4)
    s.sym(WAGO5T, "TB3", "와고 B (GND)", pin=("1", (66, gnd)), text="xy", tx=((64.5, gnd - 5.9), (67.4, gnd - 5.9)))
    plugged(66, gnd - 4.45, ("P3", "P5", "L2", "빈", "C1"))
    c1 = (top + gnd) / 2
    s.sym(CAP, "C1", "100 µF 35 V", at=(78, c1), text="xy", tx=((79.2, c1 - 0.6), (79.2, c1 + 1.4)))
    s.text("105 ℃ (판매 표기)\nESR 미확인", 79.2, c1 + 4.6, 1.3)
    s.wire((78, top), (78, c1 - 1.5))
    s.wire((78, c1 + 1.5), (78, gnd))
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VM", (xa + 1, mid)), unit=1, text="xy", tx=((xa + 3, mid - 3.8), (xa + 3, mid - 2.4)),
          fs=1.5)
    s.text("모터 전원 VM %g~%g V\n(데이터시트)\n최대 %.2f A (Vref 상한 %.2f V)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX, pb.I_VM_MAX, pb.VREF_LIMIT),
           xa + 3, mid + 8.7, 1.4)
    load(xa)
    s.text("L1 · L2 듀폰 선\n(28 AWG로 봄, 허용 1.4 A)\n%s · 강하 %.2f V" % (wire_va("L1 · L2"), pb.wire_drop("L1 · L2")), xa + 0.6, top + 3.5, 1.4)
    s.text("L2", xa + 0.6, gnd - 0.6, 1.4)
    s.sym(BUCK, "A2", "벅 15 → 5 V 5 A", pin=("IN+", (xb + 1, mid)), text="xy", tx=((xb + 3, mid - 2.6), (xb + 5.5, mid - 2.6)))
    s.text("입력 %g~%g V · 출력 5 V %g A까지\n(판매 표기) 효율 %d~%d %% 가정\n단자 번호: 받은 뒤 확인"
           % (pb.BUCK_IN_MIN, pb.BUCK_IN_MAX, pb.BUCK_A, 100 * pb.EFF_WORST, 100 * pb.EFF_TYPICAL), xb + 3, mid + 8.7, 1.4)
    load(xb)
    s.junction(xb, top)
    s.junction(xb, gnd)
    s.power(V15, xb, top)
    s.power(GND, xb, gnd)
    s.text("P5 벅 입력선 (빨강 + · 검정 −)\n%s\n굵기 미확인" % wire_va("P5"), xb + 0.6, top + 3.5, 1.4)
    s.text("P5 (−)", xb + 0.6, gnd - 0.6, 1.4)
    # ---- 5 V: buck output, Wago C (top) and D (bottom), SP16T, CM4 board
    s.wire((xb + 13, mid), (xc, mid), (xc, top))
    s.wire((xb + 13, mid + 4), (xc, mid + 4), (xc, gnd))
    rail(top, xc, *holes(xd), xe, xf)
    rail(gnd, xc, *holes(xd), xe, xf)
    s.junction(xc, top)
    s.junction(xc, gnd)
    s.power(V5, xc, top, name_at=(-1.9, -1.2))
    s.power(GND, xc, gnd)
    s.text("P6 벅 출력선\n노랑 + · 검정 −\n%s\n굵기 미확인 · 벅 5 A" % wire_va("P6"), xc + 0.9, top - 0.5, 1.4)
    s.text("P6 (−)", xc + 0.9, gnd - 0.5, 1.4)
    s.sym(WAGO5, "TB4", "와고 C (+5 V)", pin=("1", (xd, top)), text="xy", tx=((xd - 1.5, top + 7.3), (xd + 1.4, top + 7.3)))
    plugged(xd, top + 5.4, ("P6", "U2", "X1", "빈", "빈"))
    s.text("221-415", xd - 1.5, top + 8.5, 1.4)
    s.sym(WAGO5T, "TB5", "와고 D (GND)", pin=("1", (xd, gnd)), text="xy", tx=((xd - 1.5, gnd - 5.9), (xd + 1.4, gnd - 5.9)))
    plugged(xd, gnd - 4.45, ("P6", "U2", "X1", "빈", "빈"))
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("XH+", (xe + 1, mid)), unit=1, text="xy", tx=((xe + 3, mid - 3.8), (xe + 3, mid - 2.4)),
          fs=1.5)
    s.text("XH 전원 단자 +5 V\n전류 미확인\n(0.1 / 0.3 A 가정)", xe + 3, mid + 8.7, 1.4)
    load(xe)
    s.text("X1 XH 2핀 하네스 20 cm\n%s (가정)\n굵기 미확인 · XH 커넥터 3 A" % wire_va("X1"), xe + 0.6, top + 3.5, 1.4)
    s.text("X1 검정", xe + 0.6, gnd - 0.6, 1.4)
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("C_VBUS", (xf + 1, mid)), unit=1, text="xy", tx=((xf + 3, mid - 3.8), (xf + 3, mid - 2.4)),
          fs=1.5)
    s.text("USB-C 전원 단자\n%g~%g V (데이터시트)\n5 V 2.5 A (보드 위키)" % (pb.CM4_MIN_V, pb.CM4_MAX_V), xf + 3, mid + 8.5, 1.3)
    load(xf)
    s.text("U2 ㄱ자 USB-C → 2핀 전원선 20 cm\n%s\n판매 표기 2 A · 굵기 미확인" % wire_va("U2"), xf + 0.6, top + 3.5, 1.4)
    s.text("U2 검정", xf + 0.6, gnd - 0.6, 1.4)
    # ---- left column: power budget, how to read, ratings
    xl, xr, y0 = 8, 85, gnd + 11
    s.text("전력 예산 (계산값. 보조배터리 한도 15 V × 3 A = 45 W는 판매 표기)", xl, y0, 1.8, True)
    rows = [["경우", "5 V 쪽 합계", "벅 입력 (효율 가정)", "드라이버 VM", "15 V 합계", "45 W 대비", "여유"]]
    for k, case in enumerate(pb.CASES):
        b = pb.budget(k)
        rows.append([case + ("", " (보통)", " (최대)")[k], "%.2f A · %.1f W" % (b["i5"], b["p5"]),
                     "%.1f W · %.2f A (%d %%)" % (b["p_buck_in"], b["i_buck_in"], round(100 * b["eff"])), "%.2f A" % b["i_vm"],
                     "%.2f A · %.1f W" % (b["i15"], b["p15"]), "%d %%" % round(100 * b["used"]),
                     "%.1f W · %.2f A" % (b["margin_w"], b["margin_a"])])
    bottom = s.table(xl, y0 + 0.8, [15, 10, 14, 8, 10, 7, 10], rows)
    s.text("5 V 쪽 = CM4 보드(U2) + SP16T(X1). CM4 보통 0.4 · 1.4 A는 데이터시트 보통값, 최대 2.5 A는 보드 전원 규격(Waveshare 위키).\n"
           "SP16T 전류는 미확인이라 0.1 · 0.3 A로 가정. 벅 효율은 판매 글에 없어 90 %% · 85 %%로 가정.\n"
           "VM 최대 %.2f A = Vref가 상한 %.2f V일 때 두 코일 전류의 합(이보다 클 수 없다). 와고 A–B가 %.1f V로 내려가면 15 V 합계는 %.2f A."
           % (pb.I_VM_MAX, pb.VREF_LIMIT, pb.V_AB_MIN, pb.budget(2, pb.V_AB_MIN)["i15"]), xl, bottom + 3.4, 1.4)
    s.text("읽는 법 · 주의", xl, bottom + 7.5, 1.8, True)
    s.text("· 와고 221은 구멍이 모두 한 도체다 (기호 안의 굵은 선). 구멍 번호는 이 그림에서 붙였고 어느 구멍이든 전기는 같다\n"
           "· 와고 기호 옆에 작게 적은 선 이름(P2 · P5 · L1 …)은 그 구멍에 꽂는 선이다\n"
           "· 와고 A · B · C · D의 오른쪽 가로선은 그 와고의 도체를 길게 그린 것이고, 거기서 갈라진 세로선이 구멍에 꽂는 선이다\n"
           "· C1 다리만 자리가 정해져 있다: 피복 관을 씌워 와고 A · B가 마주 보는 끝 구멍(5번)에 꽂는다 (띠 무늬 = −)\n"
           "· 빈 구멍: 와고 A · B의 4번, 와고 C · D의 4 · 5번\n"
           "· 전원 스위치 S1에 달려 오는 빨강 선과 검정 선은 CC 신호선이다. 와고 E와 F에만 꽂고 15 V나 GND에 꽂지 않는다\n"
           "· 벗긴 CC 선이 케이블 안의 VBUS(빨강)에 닿으면 보조배터리나 A1이 상할 수 있다. 겉 피복을 연 자리는 테이프로 감는다\n"
           "· 와고 B와 D는 선으로 잇지 않는다. 벅(입력− = 출력−, 추정) · TMC2209 판 · USB로 같은 GND가 된다\n"
           "· P1은 USB-C 케이블의 VBUS · GND · CC만 그렸다. 15 V를 달라는 약속(PD 협상)은 CC 선으로 한다\n"
           "· 켤 때 C1과 벅 · 드라이버의 입력 콘덴서(합 150~570 µF, 가정)가 충전된다. 규격이 받는 쪽에 정한 값(100 µF)보다 커서\n"
           "  보조배터리의 보호가 걸릴 수 있다. 책상에서 10번 켜 본다 (회로_설계.md 3.5절)\n"
           "· Pico의 5 V는 CM4 보드 USB-A에서(제어 장), AX210의 3.3 V는 CM4 보드가 M.2 자리에 만든다(무선 장)", xl, bottom + 20.9, 1.6)
    s.text("정격 확인 (정격 대 실제 값. 근거를 찾지 못한 정격은 미확인으로 두었다. 자세한 표와 출처: 회로_설계.md)", xl, bottom + 23.9, 1.8, True)
    s.table(xl, bottom + 24.7, [14, 25, 16.5, 18.5], [
        ["부품", "정격 (근거)", "실제 값 (최대, 계산값)", "여유 · 판정"],
        ["보조배터리 BT1", "15 V × 3 A = 45 W (판매 표기)", "%.2f A · %.1f W" % (worst["i15"], worst["p15"]),
         "%.2f A · %.1f W 남음" % (worst["margin_a"], worst["margin_w"])],
        ["P1 케이블 · PD 트리거 A1", "전류 정격 미확인", "15 V · %.2f A" % worst["i15"], "판정 못 함 → 받은 뒤 확인"],
        ["전원 스위치 S1 · 달린 선", "따지지 않음 (CC 신호선. 0.33 mA쯤 흐름: ST AN5225)", "CC 신호 · 1 mA 아래",
         "접점이 늘 닿는지 책상에서 10번 본다"],
        ["와고 221-415 · 221-412", "IEC 450 V · 32 A, UL 600 V · 20 A (데이터시트)",
         "%.2f A (A · B) · %.2f A (C · D)" % (worst["i15"], worst["i5"]),
         "IEC의 %d %% 아래 · UL 20 A의 %d %%" % (100 * worst["i5"] / 32 + 1, round(100 * worst["i5"] / 20))],
        ["22 AWG 실리콘선 P2 · P3", "%g A (구리선 참고표, 공기 중 한 가닥. 산 선의 정격은 미확인)" % pb.CHASSIS_A[22], "%.2f A" % worst["i15"],
         "참고표의 %d %%" % round(100 * worst["i15"] / pb.CHASSIS_A[22])],
        ["콘덴서 C1 100 µF 35 V", "35 V (판매 표기). 리플 전류 · ESR 미확인", "15 V (맞는 범위의 위 끝 %.1f V)" % pb.V_AB_MAX,
         "전압 %d %% 아래 · 리플은 판정 못 함" % (100 * pb.V_AB_MAX / 35 + 1)],
        ["TMC2209 A4", "VM %g~%g V · 코일 2 A RMS (데이터시트)" % (pb.TMC_VM_MIN, pb.TMC_VM_MAX), "15 V · 코일 %.2f A RMS" % pb.I_MOTOR_RMS,
         "전압 %d %% · 전류 %d %%" % (round(100 * 15 / pb.TMC_VM_MAX), round(100 * pb.I_MOTOR_RMS / 2))],
        ["벅 A2", "입력 %g~%g V · 출력 %g A (판매 표기)" % (pb.BUCK_IN_MIN, pb.BUCK_IN_MAX, pb.BUCK_A), "15 V · 출력 %.2f A" % worst["i5"],
         "출력의 %d %%" % round(100 * worst["i5"] / pb.BUCK_A)],
        ["U2 전원선 → CM4 보드 A6", "선 5 V 2 A (판매 표기) · 보드 5 V 2.5 A (위키)", "보통 %.2f A · 최대 %.2f A" % (typ["i_board"], worst["i_board"]),
         "최대 칸은 선 표기를 %.1f A 넘음" % (worst["i_board"] - 2)],
        ["XH 하네스 X1 · Pico 3V3(OUT)", "XH 3 A · 3V3 권장 300 mA 아래 (JST · Pico 데이터시트)", "%.2f A (가정) · 약 5 mA (추정)" % worst["i_sp16t"],
         "%d %% · 2 %%" % round(100 * worst["i_sp16t"] / 3)]])
    # ---- right column: wires, voltage drop, reference designators
    s.text("선마다 (보통 = 캡처만, 최대 = 모터가 돌며 캡처. 강하 = 최대 전류에서 선 저항만, 왕복)", xr, y0, 1.8, True)
    rows = [["선", "무엇", "전압", "보통", "최대", "굵기", "허용 전류", "강하"]]
    for name, what, volts, t, mx, awg, length, loop, limit, source in pb.WIRES:
        rows.append([name, what, volts_text(volts), amps(t), amps(mx), "%d AWG" % awg if awg else "미확인", limit,
                     drop_text(name)])
    bottom = s.table(xr, y0 + 0.8, [7, 25, 5, 6, 6, 7, 12, 6], rows)
    s.text("허용 전류의 7 A · 1.4 A는 구리선 참고표(공기 중 한 가닥)이고 산 선의 정격이 아니다. P3 · P6 · U2 · X1의 GND 가닥에도 거의 같은 전류가 돌아온다.",
           xr, bottom + 1.3, 1.4)
    v24, v28 = pb.cm4_input_voltage(5.0, 24, 2.5), pb.cm4_input_voltage(5.0, 28, 2.5)
    s.text("전압 강하와 여유 (계산값, 접점 저항은 뺌)", xr, bottom + 5.4, 1.8, True)
    s.text("· P2 + P3: 최대 %.2f A에서 %.2f V → 와고 A–B 약 %.1f V (맞는 범위 %.1f~%.1f V)\n"
           "· L1 + L2: %.2f A에서 %.2f V. TMC2209 VM은 %g V까지 내려가도 된다 (데이터시트)\n"
           "· U2 (굵기 미확인): 2.5 A에서 24 AWG면 %.2f V, 28 AWG면 %.2f V가 떨어진다\n"
           "  CM4는 %.2f V 아래로 내려가면 안 된다 (데이터시트) → 벅 출력이 5.0 V면 여유 %.2f~%.2f V\n"
           "· U2는 5 V 2 A로 팔린다. 최대 칸의 2.5 A(보드 전원 규격)는 이보다 0.5 A 크다\n"
           "· 그래서 처음 켤 때 CM4가 바쁜 동안 와고 C–D 전압 · CM4 보드의 5 V · U2 전류를 잰다 (처음_켜기와_점검.md)"
           % (worst["i15"], pb.wire_drop("P2") + pb.wire_drop("P3"), pb.V_PD - pb.wire_drop("P2") - pb.wire_drop("P3"),
              pb.V_AB_MIN, pb.V_AB_MAX, pb.I_VM_MAX, pb.wire_drop("L1 · L2"), pb.TMC_VM_MIN, 5.0 - v24, 5.0 - v28,
              pb.CM4_MIN_V, v28 - pb.CM4_MIN_V, v24 - pb.CM4_MIN_V), xr, bottom + 12.3, 1.6)
    s.text("참조 번호: BT 배터리 · A 모듈 · S 스위치 · TB 와고 · C 콘덴서.\n"
           "선 이름(P1 · SW1 · L1 · U2 · X1 …)은 배선표의 이름이다.\n"
           "A1 · A2 · A4의 단자는 판에 인쇄된 이름만 적었다 (핀 번호: 받은 뒤 확인).", xr, bottom + 18.3, 1.6)
    return s
