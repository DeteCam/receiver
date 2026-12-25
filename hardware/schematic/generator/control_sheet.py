"""Control sheet: CM4 board USB to Pico H, then the switch control lines, the motor driver, the motor and the tilt sensor."""
import power_budget as pb
from power_budget import wire_va

from .sheet_tools import Sheet
from .symbol_library import ADXL, CM4, GND, MOTOR, PICO, PICO_LEFT, SP16T, SP_HDR_R, TMC, V33


def build_control():
    s = Sheet("control", "제어", "3/4 제어: CM4 보드 USB → Pico H → SP16T 제어선 · TMC2209 · ADXL345 · 모터", 3)
    s.text("제어  ·  CM4가 순서를 정하고 Pico H가 스위치 · 모터 · 기울기 센서를 다룬다 (신호는 모두 3.3 V)", 8, 9, 3, True)
    row = lambda i: 18 + 2 * i
    # Pico H in the middle: USB from the host comes in on the left, the pins in use go out on the right
    s.sym(PICO, "A3", "Raspberry Pi Pico H", pin=("4", (72, row(0))), note="거꾸로 놓음 · 핀 번호는 기판의 1~40")
    s.text("마이크로 USB 단자", 57, row(1.5) + 0.45, 1.3)
    for p in PICO_LEFT:
        s.nc(s.tip("A3", p[0]))
    # USB from the host
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("A_VBUS", (22, row(0))), unit=2, note="USB-A (아래 단자)")
    for i, name in enumerate(("U1_VBUS", "U1_D-", "U1_D+")):
        s.wire((22, row(i)), (50, row(i)))
        s.label(name, 24, row(i))
    s.wire((22, row(3)), (36, row(3)), (50, row(3)))
    s.junction(36, row(3))
    s.power(GND, 36, row(3))
    s.text("U1 ㄱ자 USB-A ↔ 마이크로 USB 25 cm (전원 + 명령)\n"
           "VBUS %s (Pico 데이터시트 보통값) · 굵기 미확인" % wire_va("U1"), 8, row(3) + 6.6, 1.5)
    # SP16T control header, TMC2209 and ADXL345: signal wires carry a net label
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("2L", (98, row(0))), unit=2, note="제어 헤더 2 × 8 · 핀 번호 = 줄, 왼쪽 L / 오른쪽 R")
    s.sym(TMC, "A4", "MKS TMC2209 V2.0", pin=("VIO", (98, row(12))), unit=2,
          note="1/8 스텝 · Vref %.2f V (상한 %.2f V) · 모터 출력" % (pb.VREF_START, pb.VREF_LIMIT))
    s.sym(ADXL, "A5", "ADXL345 GY-291", pin=("SDA", (98, row(22))), unit=1, text="xy",
          tx=((120, row(22) + 0.6), (122.64, row(22) + 0.6)))
    s.text("기울기 센서 · I2C 주소 0x53", 120, row(22) + 1.85, 1.5)
    for i, name in [(k, "D%d" % (k + 1)) for k in range(9)] + [(13, "D11"), (14, "D12"), (15, "D13"), (22, "D16"), (23, "D17")]:
        s.wire((72, row(i)), (98, row(i)))
        s.label(name, 78, row(i))
    # 3.3 V and ground wires: the power symbol names the net, so the wire name is plain text
    for i, name, rail in ((9, "D10", GND), (12, "D14", V33), (16, "D15", GND), (24, "D18", GND)):
        s.wire((72, row(i)), (90, row(i)), (98, row(i)))
        s.junction(90, row(i))
        s.power(rail, 90, row(i))
        s.text(name, 78, row(i) - 0.3, 1.6)
    s.wire((90, row(21)), (98, row(21)))
    s.power(V33, 90, row(21))
    s.text("D14", 95, row(21) - 0.3, 1.6)
    s.nc(*[s.tip("A7", p[0]) for p in SP_HDR_R])
    s.nc(*[s.tip("A4", p) for p in ("MS1", "MS2", "PDN", "CLK")])
    s.nc(*[s.tip("A5", p) for p in ("CS", "SDO", "INT1", "INT2")])
    s.text("D1~D10: 듀폰 암–암 20 cm\nD11~D18: 10 cm", 122, row(5.5), 1.5)
    # motor
    s.sym(MOTOR, "M1", "NEMA17 웜기어 스텝 모터 (감속비 51)", at=(142, row(14) + 1), text="xy",
          tx=((133, row(17) + 0.6), (135.64, row(17) + 0.6)))
    t = {k: s.tip("A4", k) for k in ("2B", "2A", "1A", "1B")}
    p = {k: s.tip("M1", k) for k in "1234"}
    s.wire(t["1A"], p["3"])
    s.wire(t["1B"], p["4"])
    s.wire(t["2A"], p["1"])
    s.wire(t["2B"], (p["2"][0], t["2B"][1]), p["2"])
    for k in ("2B", "2A", "1A", "1B"):
        s.label("P4_" + k, 120, t[k][1])
    s.dash((131, row(9.5)), (131, row(16)))
    s.text("속 빈 축", 128.6, row(9.5) - 0.6, 1.5)
    s.text("P4 모터 선 4가닥 (판매 케이블). 드라이버 쪽 맨 끝은 머리 상자 안에서\n"
           "와고 221-412 4개로 듀폰 점퍼 D19~D22와 이어 드라이버에 꽂는다\n"
           "색 짝 (추정): 검정 1A · 초록 1B · 빨강 2A · 파랑 2B\n"
           "실물에서 찾은 짝이 우선이다 (서로 이어진 두 가닥이 한 코일. Pico로 찾는다)\n"
           "M1은 받침의 구동 탑 밑에 있다", 133, row(20) + 1.6, 1.5)
    s.text("D14는 Y 갈래 점퍼(암 1 → 암 2, 주황)다: Pico 핀 36 → A4 VDD(VIO)와 A5 VCC. 그림에서는 +3V3 기호 둘로 나타냈다.\n"
           "D14: %s (추정. ADXL345 0.14 mA는 데이터시트) · Pico 3V3(OUT)에서 꺼내는 전류는 300 mA 아래를 권장 (Pico 데이터시트)"
           % wire_va("D14"), 100, row(24) + 6.5, 1.5)
    # notes and the signal level table under the circuit
    y = 88.4
    s.text("전압 · 주의\n"
           "· Pico GP 핀 · SP16T CTRL · TMC2209 EN · STEP · DIR · ADXL345 SDA · SCL에는 3.3 V 신호만 간다\n"
           "· GP2~GP10 → CTRL1~9는 9선을 한 번에 바꾼다 (gpio_put_masked, 마스크 0x7FC)\n"
           "· SP16T 헤더의 +5V · +3.3V 핀은 비우고 테이프로 막는다 (전원은 XH 단자로만, 전원 장)\n"
           "· EN: 낮음 = 모터 켜짐. 판에 EN–VIO 20 kΩ 풀업이 있어 펌웨어 전 약 2.4~2.6 V (계산값. 칩 안 풀다운이 있으면 약 2.1 V까지)\n"
           "· MS1 · MS2 · PDN(UART) · CLK는 비워 둔다 → 1/8 마이크로스텝, 칩 안 시계\n"
           "· ADXL345의 CS · SDO · INT1 · INT2는 비워 둔다 (0x1D가 보이면 그 주소. 둘 다 안 보이면 CS를 3.3 V, SDO를 GND에)\n"
           "· 모터 선은 드라이버에 전원이 있을 때 빼거나 꽂지 않는다. 한 코일이 1A · 1B, 다른 코일이 2A · 2B\n"
           "· CM4 보드 40핀 헤더는 쓰지 않는다 (위 선반까지 14.0 mm라 듀폰 커넥터가 들어가지 않음)\n"
           "· A4(TMC2209 판) · A5(GY-291)의 단자는 판에 인쇄된 이름만 적었다. 핀 번호는 받은 뒤 확인한다\n"
           "· Pico H의 핀은 실물 순서가 아니라 쓰는 곳끼리 모아 그렸다. 실물 순서는 전체 회로도(회로도.pdf 1쪽)에 있다", 8, y, 1.6)
    s.text("신호 전압 (보내는 쪽과 받는 쪽이 맞는가. 데이터시트 값과 미확인을 나누어 적음)", 8, y + 2.9, 1.8, True)
    bottom = s.table(8, y + 3.5, [16, 19, 32, 23], [
        ["신호 (선)", "보내는 쪽", "받는 쪽: 문턱 · 견디는 전압", "풀업 · 풀다운 → 판정"],
        ["CTRL1~9 (D1~D9)", "Pico GP2~GP10 · 3.3 V 출력", "SP16T: 문턱 · 견디는 전압 미확인 (3.3 V 제어로 씀)", "미확인 → 3.3 V로만, 5 V 금지"],
        ["EN · STEP · DIR (D11~D13)", "Pico GP11~GP13 · 3.3 V 출력", "TMC2209: 문턱 약 0.44 · 0.56 × VIO = 1.5 · 1.8 V (VIO 3.3 V)",
         "EN 판 풀업 20 kΩ · DIR 칩 풀다운 → 충분"],
        ["SDA · SCL (D16 · D17)", "Pico GP14 · GP15 (I2C1)", "ADXL345: 높음 ≥ 2.31 V · 낮음 ≤ 0.99 V, 견디는 전압 3.9 V",
         "풀업 필요 (판의 풀업 미확인) → 5 V 금지"],
        ["VDD(VIO) · VCC (D14)", "Pico 3V3(OUT) · 권장 300 mA 아래", "TMC2209 VIO 3.3~5 V · ADXL345 VS 2.0~3.6 V", "3.3 V 전원 → 맞다"],
        ["U1 VBUS", "CM4 보드 USB-A 5 V", "Pico VBUS 5 V ± 10 %", "5 V 전원 → 맞다"]])
    s.text("5 V를 넣으면 안 되는 핀: Pico의 GP 핀 전부 · SP16T CTRL1~9 · ADXL345의 모든 핀 · TMC2209 EN · STEP · DIR (VIO가 3.3 V이므로).",
           8, bottom + 2.1, 1.6, True)
    s.text("참조 번호: A3 Pico H · A4 TMC2209 · A5 ADXL345 · A6 CM4 보드 · A7 SP16T · M1 모터.  "
           "A4B · A6B · A7B의 B는 한 모듈을 여러 장에 나누어 그린 조각 가운데 둘째라는 표시다 (A는 전원 장, C는 무선 장에 있다).\n"
           "선 옆 이름 D1~D18 · P4 · U1은 배선표의 선 이름이다 (D10 · D15 · D18은 GND 넷, D14는 +3V3 넷의 선).  "
           "× 표는 비워 두는 핀, 점은 선이 이어진 곳이다.", 8, 110.5, 1.6)
    return s
