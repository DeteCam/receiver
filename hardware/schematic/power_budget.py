#!/usr/bin/env python3
"""Voltage, current and power numbers of the DeteCam receiver, kept in one place.

The schematic sheets (generator/), the figures (make_power_overview.py, make_wiring_overview.py), the tables of
hardware/회로_설계.md and the ngspice runs (simulation/) all read their numbers from here, so they cannot drift apart.

Every number is a design value: calculated, a seller's or manufacturer's figure, a datasheet figure or an assumption.
Nothing here was measured on the real parts. The Korean words 계산값 / 판매 표기 / 데이터시트 / 가정 / 추정 / 미확인 in
the strings say which.

    python3 power_budget.py        # prints the budget, the wire list and the voltage drops
"""

# ---------------------------------------------------------------- sources of the numbers
V_PD = 15.0                 # USB PD contract asked by the trigger's DIP switch
BANK_A, BANK_W = 3.0, 45.0  # power bank: 15 V x 3 A = 45 W (판매 표기)
V_AB_MIN, V_AB_MAX = 14.3, 15.7     # accepted window at Wago A-B on first power-up
V_5 = 5.0
CM4_MIN_V, CM4_MAX_V = 4.75, 5.25   # CM4 datasheet: +5V input 4.75 ... 5.25 V
BUCK_A = 5.0                # buck module: 5 V 5 A, input 8 ... 36 V (판매 표기)
BUCK_IN_MIN, BUCK_IN_MAX = 8.0, 36.0
EFF_TYPICAL, EFF_WORST = 0.90, 0.85  # buck efficiency (가정: the seller's text gives none)
TMC_VM_MIN, TMC_VM_MAX = 4.75, 29.0  # TMC2209 datasheet
PICO_3V3_LIMIT = 0.300      # Pico datasheet 2.1: keep the load on 3V3(OUT) below 300 mA
I_CC = 0.00033              # most current on the CC wire: 330 uA from a source that offers 3 A (ST AN5225, table 5)

# resistance and rule-of-thumb ampacity of copper wire: PowerStream wire table (after the Handbook of Electronic Tables and
# Formulas). "Chassis wiring" = a single wire in free air, not in a bundle. A guideline, not a rating of the bought wire.
OHM_PER_M = {22: 0.0529, 24: 0.0842, 26: 0.1339, 28: 0.2129}
CHASSIS_A = {22: 7.0, 24: 3.5, 26: 2.2, 28: 1.4}

# ---------------------------------------------------------------- motor current
# Label of the motor -> (holding torque N m, start Vref V, upper limit V). Start = 0.16 x I / T, limit = 0.203 x I / T (계산값).
# The rule behind them is in hardware/cad/weight_torque_tipover.py (MOTORS), which has the same values: change them together.
VREF_BY_LABEL = {1.3: (0.52, 0.40, 0.51), 1.5: (0.42, 0.57, 0.73)}
MOTOR_LABEL_A = 1.3         # label on the seller's photo of the bought motor. Set 1.5 if the motor in hand says 1.5 A
MOTOR_LABEL_NM, VREF_START, VREF_LIMIT = VREF_BY_LABEL[MOTOR_LABEL_A]
RMS_PER_VREF = 0.71         # MKS TMC2209 V2.0 with 0.11 ohm sense resistors: coil current in A rms per volt of Vref


def coil_rms(vref):
    return RMS_PER_VREF * vref


def vm_ceiling(vref):
    """Upper bound of the motor supply (VM) current: it cannot exceed the sum of the two coil currents."""
    return 2 * coil_rms(vref)


# Currents are taken at the upper limit: Vref may be raised that far on the bench, and the supply has to carry it.
I_MOTOR_RMS = coil_rms(VREF_LIMIT)                              # 0.36 A per coil
I_VM_MAX = vm_ceiling(VREF_LIMIT)                               # 0.72 A
I_VM_MOVING_TYPICAL = (2 * 2.0 * I_MOTOR_RMS ** 2 + 0.5) / V_PD     # 추정: copper loss of two 2 ohm coils + about 0.5 W

# ---------------------------------------------------------------- loads
CASES = ("대기", "캡처만", "모터가 돌며 캡처")      # the last one is the worst case
# current at 5 V in A for the three cases, and where the number comes from
LOADS_5V = [
    ("CM4 모듈", (0.40, 1.40, None), "CM4 데이터시트 표 5의 보통값(대기 400 mA, 일할 때 약 1.4 A). 최대값은 적혀 있지 않다"),
    ("Pico H (U1, CM4 보드 USB-A를 거침)", (0.01, 0.09, None), "Pico 데이터시트 3.1절 보통값(USB 대기 8.7 mA, 가장 바쁠 때 평균 87~89 mA)"),
    ("AX210 · CM4 보드 자체 · microSD", (None, None, None), "미확인(인텔 자료에 소비 전력 표기가 없다). 최대 칸의 보드 합계에 들어 있다고 본다"),
    ("CM4 보드 합계 (U2)", (0.41, 1.49, 2.50), "대기 · 캡처는 위 두 줄의 합(AX210 몫은 빠짐). 최대는 Waveshare가 적은 전원 규격 5 V/2.5 A를 상한으로 둠"),
    ("SP16T (X1)", (0.10, 0.10, 0.30), "미확인 → 가정(보통 0.1 A, 최대는 도착 시험에서 전류 제한을 올리는 위 끝 0.3 A)"),
]
I_VM = (0.01, 0.01, I_VM_MAX)       # TMC2209 VM: driver off (EN high, 추정) in the first two cases


def budget(case, v_ab=V_PD):
    """Currents and powers of one case (0 standby, 1 capture only, 2 motor moving while capturing)."""
    i_board, i_sp16t = LOADS_5V[3][1][case], LOADS_5V[4][1][case]
    i5 = i_board + i_sp16t
    eff = EFF_WORST if case == 2 else EFF_TYPICAL
    p5 = V_5 * i5
    p_buck_in = p5 / eff
    i_buck_in = p_buck_in / v_ab
    i15 = i_buck_in + I_VM[case]
    return dict(i_board=i_board, i_sp16t=i_sp16t, i5=i5, p5=p5, eff=eff, p_buck_in=p_buck_in, i_buck_in=i_buck_in,
                i_vm=I_VM[case], p_vm=v_ab * I_VM[case], i15=i15, p15=v_ab * i15,
                margin_w=BANK_W - V_PD * i15, margin_a=BANK_A - i15, used=V_PD * i15 / BANK_W)


TYPICAL, WORST = budget(1), budget(2)

# ---------------------------------------------------------------- wires
# name, description, volts (None: a signal wire), typical A (capture only), maximum A (worst case), AWG or None,
# length in m (one conductor), conductors in the loop, what limits the wire, source of the limit
WIRES = [
    ("P1", "USB-C ↔ USB-C 케이블 0.3 m", 15, TYPICAL["i15"], WORST["i15"], None, 0.30, 2,
     "미확인", "판매 글의 전류 표기를 확인하지 못함"),
    ("SW1 · SW2", "전원 스위치에 달린 선 (약 20 cm씩)", None, I_CC, I_CC, None, None, 2,
     "해당 없음", "CC 신호선이라 전류가 1 mA 아래다"),
    ("P2", "빨강 실리콘선 22 AWG 50 cm (속 빈 축)", 15, TYPICAL["i15"], WORST["i15"], 22, 0.50, 1,
     "%g A" % CHASSIS_A[22], "22 AWG 구리선 참고표(공기 중 한 가닥)"),
    ("P3", "검정 실리콘선 22 AWG 50 cm (속 빈 축)", 0, TYPICAL["i15"], WORST["i15"], 22, 0.50, 1,
     "%g A" % CHASSIS_A[22], "22 AWG 구리선 참고표(공기 중 한 가닥)"),
    ("L1 · L2", "듀폰 선 20 cm, 한쪽을 잘라 씀 (28 AWG로 봄)", 15, I_VM[1], I_VM_MAX, 28, 0.20, 2,
     "%g A" % CHASSIS_A[28], "28 AWG 구리선 참고표. 듀폰 핀 접점 정격은 미확인"),
    ("P5", "벅 입력선 2가닥 (벅에 달린 선)", 15, TYPICAL["i_buck_in"], WORST["i_buck_in"], None, None, 2,
     "미확인", "굵기 · 길이는 받은 뒤 확인"),
    ("P6", "벅 출력선 2가닥 (벅에 달린 선)", 5, TYPICAL["i5"], WORST["i5"], None, None, 2,
     "5 A (벅)", "벅 판매 표기. 선 굵기는 받은 뒤 확인"),
    ("U2", "ㄱ자 USB-C → 2핀 전원선 20 cm", 5, TYPICAL["i_board"], WORST["i_board"], None, 0.20, 2,
     "2 A", "판매 표기 5 V/2 A. 선 굵기는 적혀 있지 않다"),
    ("X1", "XH2.54 2핀 하네스 20 cm", 5, TYPICAL["i_sp16t"], WORST["i_sp16t"], None, 0.20, 2,
     "3 A (커넥터)", "JST XH 데이터시트(AWG 22일 때). 산 하네스의 선 굵기는 미확인"),
    ("U1", "ㄱ자 USB-A ↔ 마이크로 USB 25 cm", 5, 0.09, 0.10, None, 0.25, 2,
     "0.5 A (USB 2.0 포트)", "USB 2.0 규격값. 보드의 포트 한도는 미확인"),
    ("D14", "듀폰 Y 갈래 (Pico 3V3 → TMC VDD · ADXL345 VCC)", 3.3, 0.002, 0.005, 28, 0.20, 1,
     "%g A (Pico 3V3)" % PICO_3V3_LIMIT, "Pico 데이터시트 2.1절. 전류는 추정(ADXL345 0.14 mA는 데이터시트)"),
]


def amps(a):
    if a < 0.001:
        return "1 mA 아래"
    return "%.0f mA" % (1000 * a) if a < 0.0095 else "%.2f A" % a


def volts_text(volts):
    """What a wire carries, for the wire tables: None is a signal wire, 0 is the return wire."""
    return "CC 신호" if volts is None else "GND" if volts == 0 else "%g V" % volts


def drop_text(name, digits=2):
    """Voltage drop at the maximum current, for the wire tables."""
    if next(w for w in WIRES if w[0] == name)[2] is None:
        return "해당 없음"
    drop = wire_drop(name)
    return "미확인" if drop is None else "%.*f V" % (digits, drop)


def wire_va(name):
    """Text beside a wire: voltage, typical current / maximum current."""
    _, _, volts, typical, top = next(w for w in WIRES if w[0] == name)[:5]
    return "%s · %s / %s" % (volts_text(volts), "%.2f" % typical if typical >= 0.0095 else amps(typical), amps(top))


def wire_drop(name, current=None, awg=None):
    """Voltage drop over the loop of one wire at its maximum current (or at current). None if the gauge is not known."""
    for w in WIRES:
        if w[0] == name:
            gauge = awg or w[5]
            if gauge is None or w[6] is None:
                return None
            return (w[4] if current is None else current) * OHM_PER_M[gauge] * w[6] * w[7]
    raise KeyError(name)


def cm4_input_voltage(v_buck, awg, current):
    """Voltage at the CM4 board's USB-C plug: Wago C-D voltage minus the drop in U2 (contacts not included)."""
    return v_buck - current * OHM_PER_M[awg] * 0.20 * 2


def main():
    print("전력 예산 (계산값 · 판매 표기 · 데이터시트 · 가정. 잰 값이 아니다)")
    for k, case in enumerate(CASES):
        b = budget(k)
        print("  %-9s 5 V %.2f A = %.1f W | 벅 효율 %.0f%% → 입력 %.1f W = %.2f A | VM %.2f A | 15 V 합 %.2f A = %.1f W |"
              " 45 W의 %.0f%%, 여유 %.1f W · %.2f A" % (case, b["i5"], b["p5"], 100 * b["eff"], b["p_buck_in"], b["i_buck_in"],
                                                       b["i_vm"], b["i15"], b["p15"], 100 * b["used"], b["margin_w"], b["margin_a"]))
    low = budget(2, V_AB_MIN)
    print("  와고 A–B가 %.1f V까지 내려가면 가장 나쁜 경우의 15 V 합은 %.2f A" % (V_AB_MIN, low["i15"]))
    print("모터 라벨과 Vref에 따른 전류 (15 V 합은 가장 나쁜 경우, 지금 쓰는 라벨 %g A)" % MOTOR_LABEL_A)
    for label, (torque, start, limit) in VREF_BY_LABEL.items():
        for word, vref in (("시작", start), ("상한", limit)):
            i15 = WORST["i_buck_in"] + vm_ceiling(vref)
            print("  라벨 %g A · %g N·m  %s Vref %.2f V: 코일 %.2f A RMS, VM %.2f A 아래, 15 V 합 %.2f A = %.1f W (45 W의 %.0f%%)" % (
                label, torque, word, vref, coil_rms(vref), vm_ceiling(vref), i15, V_PD * i15, 100 * V_PD * i15 / BANK_W))
    print("  모터가 돌 때 실제로 흐를 것으로 보는 VM 전류 약 %.2f A (추정)" % I_VM_MOVING_TYPICAL)
    print("선마다")
    for name, text, volts, typ, top, awg, length, loop, limit, source in WIRES:
        print("  %-9s %-6s  보통 %s  최대 %s  %-8s 한도 %-18s 강하 %s" % (
            name, volts_text(volts), amps(typ), amps(top), ("%d AWG" % awg) if awg else "굵기 미확인", limit,
            drop_text(name, 3)))
    print("P2 %.3f V + P3 %.3f V = %.3f V, 열 P2 %.3f W · P3 %.3f W" % (
        wire_drop("P2"), wire_drop("P3"), wire_drop("P2") + wire_drop("P3"),
        WORST["i15"] ** 2 * OHM_PER_M[22] * 0.50, WORST["i15"] ** 2 * OHM_PER_M[22] * 0.50))
    print("CM4 보드 쪽 5 V (U2에서만 떨어지는 전압, 접점 저항 뺌)")
    for v in (5.0, 5.1, 5.2):
        print("  벅 %.1f V: " % v + "  ".join("%d AWG %.1f A → %.2f V (4.75 V까지 %+.2f V)" % (
            g, a, cm4_input_voltage(v, g, a), cm4_input_voltage(v, g, a) - CM4_MIN_V) for g in (24, 28) for a in (1.49, 2.5)))


if __name__ == "__main__":
    main()
