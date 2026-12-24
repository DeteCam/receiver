"""Index sheet of the project that is split by function: three boxes that open the power, control and radio sheets."""
import power_budget as pb

from .sheet_tools import Sheet


def build_index(subs):
    s = Sheet("root", "Top", "차례: 기능별로 나눈 세 장 (전원 · 제어 · 무선). 전체 회로도는 detecam_receiver.kicad_sch", 1, paper="A4", root=True)
    s.text("DeteCam 수신기 회로도  ·  기능별로 나눈 세 장의 차례 (전원 · 제어 · 무선)", 8, 10, 3, True)
    s.text("이 장은 회로를 기능별로 나누어 그린 프로젝트(detecam_receiver_by_function)의 차례다. 상자 하나가 한 장이고, KiCad에서 상자를 두 번 누르면 그 장이 열린다.\n"
           "모든 모듈과 선이 한 장에 이어진 전체 회로도는 다른 프로젝트 detecam_receiver.kicad_sch에 있다. "
           "회로도.pdf는 그 전체 회로도(1쪽)와 아래 세 장(2~4쪽)을 묶은 것이다.", 10, 14.3, 1.8)
    top, h = 20.5, 14
    for i, sub in enumerate(subs):
        s.subsheet(sub, 10 + 34 * i, top, 28, h)
        s.text("회로도.pdf %d쪽" % (i + 2), 11 + 34 * i, top + 3.1, 2, True)
    for i, t in enumerate(("보조배터리 PD 15 V\n→ PD 트리거 → 속 빈 축\n→ 와고 A · B (15 V)\n→ 벅 → 와고 C · D (5 V)",
                           "CM4 보드 USB-A → Pico H\n→ SP16T CTRL1~9\n→ TMC2209 EN · STEP · DIR → 모터\n→ ADXL345 (I2C 0x53)",
                           "고리 소자 16 → SP16T\n→ 감쇠기 1 → 윌킨슨 2\n→ 감쇠기 2 → AX210 체인 B\n기준 안테나 → 윌킨슨 1 → 체인 A")):
        s.text(t, 11 + 34 * i, top + h - 2.3, 1.6)
    # between two boxes: the modules drawn in parts on both sheets and the net that both sheets have
    for i, (modules, net) in enumerate((("A4 · A6 · A7", "GND 넷"), ("A6 · A7", ""))):
        x = 38 + 34 * i
        s.line((x, top + h / 2), (x + 6, top + h / 2), 0.4)
        s.text(modules, x + (1.05 if i == 0 else 1.8), top + h / 2 - 0.6, 1.3)
        if net:
            s.text(net, x + 1.85, top + h / 2 + 1.5, 1.3)
    s.text("처음 보는 순서\n"
           "① 전체 회로도(회로도.pdf 1쪽)에서 모듈이 어떻게 이어지는지 본다\n"
           "② 전원 장(2쪽): 왼쪽 보조배터리에서 오른쪽으로 읽는다. 선 옆 숫자는 전압 · 보통 / 최대 전류, 아래 표는 전력 예산과 선마다의 전류\n"
           "③ 제어 장(3쪽): 왼쪽 CM4 보드에서 Pico H를 거쳐 오른쪽으로 읽는다. 아래 표는 신호 전압\n"
           "④ 무선 장(4쪽): 왼쪽 안테나에서 오른쪽 AX210으로 읽는다", 10, 46.9, 1.8)
    s.text("장 사이에 이어지는 것\n"
           "· 선은 장 안에서 끝난다. 장과 장은 나누어 그린 모듈(아래 표)과 GND 넷으로 이어지고, 위 상자 사이의 글이 그 모듈과 넷이다\n"
           "· 전원 기호는 같은 이름끼리 한 넷이다 (전역 넷). +15V · +5V는 전원 장, +3V3은 제어 장, GND는 전원 장과 제어 장에 있다\n"
           "· 축(속 빈 축)을 건너는 선은 6가닥: P2(15 V) · P3(GND) · P4(모터 4가닥)", 10, 55.85, 1.8)
    s.table(10, 56.55, [13, 15, 15, 12], [
        ["나누어 그린 모듈", "전원 장", "제어 장", "무선 장"],
        ["A4 TMC2209", "A4A: VM · GND", "A4B: 신호 · 모터", "없음"],
        ["A6 CM4 보드", "A6A: USB-C 전원", "A6B: USB-A", "A6C: M.2"],
        ["A7 SP16T", "A7A: XH 전원", "A7B: 제어 헤더", "A7C: 무선 포트"]])
    s.text("읽는 법\n"
           "· 모듈 하나가 기호 하나다. 모듈 안쪽 회로는 그리지 않았다\n"
           "· 핀 번호 · 핀 이름 · 선 이름은 hardware/배선표.md와 같다 (check_netlist_against_wiring.py로 대조)\n"
           "· 설계값이며 실물로 잇고 확인한 것이 아니다", 10, 71.9, 1.8)
    w, t = pb.WORST, pb.TYPICAL
    s.text("전원 흐름 (전압 · 최대 전류, 계산값)\n"
           "보조배터리 15 V · %.2f A (한도 3 A) → PD 트리거 → 와고 A–B\n"
           "　→ TMC2209 VM 15 V · %.2f A → 모터 코일 %.2f A (RMS)\n"
           "　→ 벅 15 V · %.2f A → 5 V · %.2f A (한도 5 A) → 와고 C–D\n"
           "　　→ CM4 보드 5 V · %.2f A → Pico 5 V · 0.10 A → 3.3 V · 5 mA\n"
           "　　→ SP16T 5 V · %.2f A (가정)\n"
           "그림: hardware/images/전원_한눈에_보기.png · 표: hardware/회로_설계.md"
           % (w["i15"], pb.I_VM_MAX, pb.I_MOTOR_RMS, w["i_buck_in"], w["i5"], w["i_board"], w["i_sp16t"]), 70, 58.5, 1.6)
    return s
