"""Radio sheet: ring antennas, SP16T switch, attenuators, dividers and the AX210 card."""
from .sheet_tools import Sheet
from .symbol_library import ADAPTER, ANT, ATT, AX210, CM4, M2ADP, PIGTAIL, SP16T, SP_PORTS, WILK, WILK_C

# ring element -> SP16T port (the antenna-to-port table of the wiring documents)
PORT_OF_ELEMENT = {0: "B3", 2: "B4", 14: "B2", 4: "B5", 12: "B1", 6: "B6", 1: "B7", 10: "B8", 15: "R1", 8: "R2", 3: "R3", 13: "R4",
                   5: "L1", 11: "L2", 7: "L3", 9: "L4"}


def build_radio():
    s = Sheet("radio", "무선", "4/4 무선: 고리 소자 16개 → SP16T → 체인 B, 기준 안테나 → 체인 A", 4)
    s.text("무선  ·  고리 소자 16개를 하나씩 골라, 같은 패킷에서 기준 안테나와 견준다 (50 Ω 동축 · SMA)", 8, 9, 3, True)
    element_of = {v: k for k, v in PORT_OF_ELEMENT.items()}
    # ---- ring elements -> adapters -> switch ports: one row per port down the left side, the signal runs left to right
    row = lambda j: 23.5 + 5 * j
    s.sym(SP16T, "A7", "SP16T Core Board", pin=("B1", (23, row(0))), unit=3, text="xy", tx=((26, 26.6), (26, 28.4)))
    s.text("포트 이름 = 기판 위 자리", 26, 30, 1.4)
    for j, port in enumerate(SP_PORTS):
        y, e = row(j), element_of[port]
        s.sym(ANT, "AE%d" % (e + 1), "소자 %d (%s 단)" % (e, "위" if e % 2 == 0 else "아래"), at=(8, y), rot=90, text="xy",
              tx=((9.5, y - 2.05), (16.5, y - 2.05)), fs=1.5)     # a turned symbol right-justifies its fields
        s.sym(ADAPTER, "CP%d" % (e + 1), "", pin=("1", (12, y)), text="xy", tx=((14.5, y + 0.4), (14.5, y + 0.4)), fs=1.3)
        s.wire((10, y), (12, y))
        s.wire((21, y), (23, y))
    s.text("필름 안테나 Molex 146153-9300 (케이블 300 mm, U.FL)", 7, 18.2, 1.5)
    s.text("CP: U.FL–SMA 어댑터", 14, 19.9, 1.5)
    # ---- ring path (chain B): common port -> attenuator 1 -> J3 -> Wilkinson 2 -> J4 -> attenuator 2 -> pigtail -> AX210
    com, xp, xw = s.tip("A7", "COM"), 68, 97
    s.sym(ATT, "AT1", "6 dB", pin=("1", (com[0] + 2, com[1])), note="감쇠기 1")
    s.wire(com, (com[0] + 2, com[1]))
    s.sym(WILK_C, "PS2", "윌킨슨 2", pin=("1", (xp, com[1])), note="합치기")
    s.wire((com[0] + 12, com[1]), (xp, com[1]))
    s.label("J3", xp - 10, com[1])
    y2 = com[1] - 2
    s.sym(ATT, "AT2", "6 dB", pin=("1", (xw - 12, y2)), note="감쇠기 2")
    s.wire((xp + 12, y2), (xw - 12, y2))
    s.label("J4", xp + 14, y2)
    s.sym(PIGTAIL, "W2", "피그테일 10 cm", pin=("SMA", (xw, y2)), text="above1")
    s.wire((xw - 2, y2), (xw, y2))
    s.sym(AX210, "A8", "Intel AX210NGW", pin=("ANT_B", (xw + 12, y2)), note="M.2 2230")
    s.wire((xw + 10, y2), (xw + 12, y2))
    # ---- reference path (chain A): Wilkinson 1 sits above and to the left of Wilkinson 2, so J2 is a short step down
    ya, yr = y2 - 10, y2 - 8
    s.sym(WILK, "PS1", "윌킨슨 1", pin=("2", (xp - 5, yr + 2)), note="나누기")
    s.sym(ADAPTER, "CP17", "", pin=("2", (xp - 19, yr)), text="xy", tx=((xp - 25.5, yr + 0.4), (xp - 25.5, yr + 0.4)), fs=1.3)
    s.wire((xp - 19, yr), (xp - 17, yr))
    s.sym(ANT, "AE17", "기준 안테나 (고리 가운데, 세움)", at=(xp - 30, yr - 5), text="xy",
          tx=((xp - 28.8, yr - 5.2), (xp - 28.8, yr - 3.6)), fs=1.5)
    s.wire((xp - 30, yr - 3), (xp - 30, yr), (xp - 28, yr))
    s.sym(PIGTAIL, "W1", "피그테일 10 cm", pin=("SMA", (xw, ya)), text="above1")
    s.wire((xp - 5, ya), (xw, ya))
    s.label("J1", xp + 12, ya)
    s.wire((xw + 10, ya), (xw + 12, ya))
    s.wire((xp - 5, yr + 2), (xp - 2, yr + 2), (xp - 2, y2 - 2), (xp, y2 - 2))
    s.label("J2", xp - 4.5, yr + 2)
    # ---- host: AX210 -> M.2 adapter -> CM4 board, the end of the signal path at the right edge
    m2 = s.tip("A8", "M2")
    s.sym(M2ADP, "A9", "M.2 어댑터", pin=("AE", (m2[0] + 6, m2[1])), note="M키 자리에 꽂는 A키 소켓 어댑터 (51 mm로 끊어 씀)")
    s.wire(m2, (m2[0] + 6, m2[1]))
    s.label("M2_AE", m2[0] + 0.5, m2[1])
    am = s.tip("A9", "M")
    s.sym(CM4, "A6", "CM4-IO-BASE-A + CM4", pin=("M2", (am[0] + 5, am[1])), unit=3, text="xy",
          tx=((am[0] + 7, am[1] - 4.9), (am[0] + 7, am[1] - 3.3)))
    s.text("뒷면 M.2 자리", am[0] + 7, am[1] - 1.7, 1.5)
    s.wire(am, (am[0] + 5, am[1]))
    s.label("M2_M", am[0] + 0.5, am[1])
    s.text("M.2 자리는 접점이 여러 개지만 한 줄로 줄여 그렸다 (PCIe 1레인 + 3.3 V, AX210의 3.3 V는 CM4 보드가 만든다).", am[0] + 17, com[1] + 3.5, 1.5,
           just="right")
    s.text("경로 손실 (계산값 · 추정, 회로_설계.md)\n"
           "· 고리 소자 → 체인 B: 21.5 dB (2.4 GHz) · 26.2 dB (5 GHz)\n"
           "· 기준 안테나 → 체인 A: 5.8 dB (2.4 GHz) · 8.5 dB (5 GHz)\n"
           "· 앵커 (기준 안테나 → PS1 → J2 → PS2 → J4 → AT2 → 체인 B): 15.8 dB (2.4 GHz) · 20.1 dB (5 GHz)\n"
           "· A8의 ANT A = 체인 A (기준), ANT B = 체인 B (고리 소자 하나 + 앵커)", 41, 70, 1.8)
    s.text("읽는 법 · 주의\n"
           "· AT1은 SP16T 공통 포트에, AT2는 피그테일 W2의 끝(체인 B 바로 앞)에 끼운다. 수신 쪽 증폭기는 없다\n"
           "· J1 · J2는 RG316 ㄱ자–ㄱ자 15 cm, J3 · J4는 20 cm (반지름 15 mm보다 급하게 굽히지 않는다. 자리가 좁은 J1 · J2는 12~14 mm)\n"
           "· 체인 A · B를 AX210의 어느 MHF4 단자에 달지는 벤치에서 두 단자를 견준 뒤 정한다\n"
           "· 소자 · 포트 · 채널 번호(CH1~16)의 짝은 배선표.md 4.2절의 표다. 포트 이름 B1~B8 · R1~R4 · L1~L4는 기판 위 자리이고,\n"
           "  채널 번호와의 짝은 판매 사진으로 읽은 추정이라 받은 뒤에 확인한다", 99, 71.2, 1.8)
    s.text("참조 번호: AE 안테나 · CP 어댑터 · AT 감쇠기 · PS 분배기 · W 피그테일 · A7 SP16T · A8 AX210 · A9 M.2 어댑터 · A6 CM4 보드.  넷 이름 J1~J4는 점퍼 이름이다.",
           8, 110.5, 1.8)
    return s
