"""Parts introduction at the start of the assembly video and the web viewer: every part one by one, with its 3D
shape as drawn in make_assembly_video.py, its name, what it is for, and (for bought parts) the seller photo from the docs repository.

Each section is one step (P1..P6).  Each entry:
  key    the info key in export_web_viewer_data (name, count, print plate come from hardware/조립_준비물.md and web_viewer_notes.py)
  items  scene items to show (one of each kind is enough: one fin, one screw with its nut)
  use    what it is for, one short line (the words are ours; the facts come from the documents)
  name, count   override the document's words where the bought part needs its own name
  ctx    scene items shown faint around it (where it goes)
  photo  photo ids (the docs repository's photo numbers); PHOTO below gives the file in web_viewer/images/parts/ (seller photos)
  pull   screw items pulled out along their axis (mm) so that the screw and its nut stand apart
Design values; the photos are the seller's, not of our parts.
"""

PRINT = "출력 부품"
ELEC = "산 부품 · 전자"
RF = "산 부품 · 무선"
WIRE = "산 부품 · 선"
SCREW = "나사 · 너트"
OTHER = "산 부품 · 기타"

# photo id (its number among the docs repository's part photos) -> file in web_viewer/images/parts/ (seller photos)
PHOTO = {
    "p01": "01_SMA_UFL_어댑터.jpg", "p02": "02_SP16T_스위치_보드.jpg", "p03": "03_윌킨슨_2분배기.jpg", "p05": "05_SMA_6dB_감쇠기.jpg",
    "p06": "06_MHF4_SMA_피그테일.jpg", "p07": "07_RG316_SMA_점퍼.jpg", "p08": "08_인텔_AX210_무선랜카드.jpg",
    "p09": "09_CM4_방열판.jpg", "p10": "10_라즈베리파이_Pico_H.jpg", "p11": "11_NEMA17_웜기어_스텝모터.jpg",
    "p12": "12_TMC2209_모터드라이버.jpg", "p13": "13_ADXL345_기울기센서.jpg", "p14": "14_USB-C_PD_트리거.jpg",
    "p15": "15_5V_벅변환기.jpg", "p16": "16_Molex_146153_필름안테나.jpg", "p17": "17_라즈베리파이_CM4.jpg",
    "p18": "18_CM4_IO_보드.jpg", "p19": "19_M.2_M키_A키_어댑터.jpg", "p20": "20_microSD_32GB.jpg",
    "p21": "21_보조배터리_20000mAh.jpg", "p23": "23_와고_221-415_5구.jpg", "p24": "24_나일론_볼트_너트.jpg",
    "p25": "25_강철_볼트_너트.jpg", "p26": "26_듀폰_점퍼선.jpg", "p27": "27_듀폰_Y_갈래.jpg", "p28": "28_XH2.54_2핀_하네스.jpg",
    "p29": "29_전해_콘덴서_100uF.jpg", "p30": "30_실리콘선_22AWG.jpg", "p31": "31_USB-C_ㄱ자_케이블.jpg",
    "p32": "32_USB-A_마이크로USB_ㄱ자_케이블.jpg", "p33": "33_고무발.jpg", "p37": "37_케이블_타이.jpg", "p39": "39_레버식_흡착판.jpg",
    "p41": "41_전원_스위치_하네스.jpg", "p42": "42_와고_221-412_2구.jpg", "p43": "43_USB-C_2핀_전원선.jpg",
}


def E(key, items, use, **kw):
    d = dict(key=key, items=list(items), use=use)
    d.update(kw)
    return d


SECTIONS = [
    ("P1", "부품 소개 ① 출력 부품: 머리", PRINT, 2.0, [
        E("H1", ["H1_box_tray"], "머리 상자의 몸통. 컴퓨터 · 무선 부품 · 전원부를 모두 담는다"),
        E("H2", ["H2_box_lid"], "상자를 덮는 판. 위에 기둥 · 다리 · 레일이 서고, 아래에 분배기 2개가 끼워진다", el=35),
        E("H3", ["H3_sp16t_bridge"], "상자 안 위층 선반. SP16T 스위치를 띄워 얹는다(나사 없이 끼움)", el=40),
        E("H4", ["H4_hub_right"], "감속기 축을 받아 머리를 끄덕이게 한다(상자 오른쪽)"),
        E("H5", ["H5_trunnion_left"], "머리의 왼쪽 축. 속으로 전원 · 모터 선 6가닥이 지나간다"),
        E("H6", ["H6_trunnion_clip"], "속 빈 축이 빠지지 않게 끝 홈에 끼우는 고리"),
        E("H7", ["H7_column"], "뚜껑에서 가운데 띠까지 서는 기둥. 위 끝에 가운데 날개가 꽂힌다", el=15),
        E("H8", ["H8_rail_1"], "안테나 케이블 묶음이 내려가는 길(두 줄 사이로 지나감)", el=15),
        E("H9", ["H9_plate_upper"], "위 단 날개 8장이 꽂히는 둥근 판", el=40),
        E("H16", ["H16_plate_lower"], "아래 단 날개 8장이 꽂히는 둥근 판", el=40),
        E("H17", ["H17_lock_ring_upper"], "위 판 아래에서 돌려 위 날개 8장을 한꺼번에 잠근다(시계 방향)", el=40),
        E("H18", ["H18_lock_ring_lower"], "아래 판 아래에서 돌려 아래 날개 8장을 잠근다(반시계 방향)", el=40),
        E("H15", ["H15_centre_strip"], "기둥 위 끝에서 가운데 날개(기준 안테나)와 기준 케이블을 받친다", el=35),
        E("H13", ["H13_post_1"], "뚜껑에서 위 판까지 서서 두 고리 판의 높이를 잡는 다리", el=15),
        E("H10a", ["H10_fin_00"], "필름 안테나를 붙이는 판(위 단). 귀가 판 위에 얹혀 높이가 정해진다"),
        E("H10b", ["H10_fin_01"], "필름 안테나를 붙이는 판(아래 단). 꼬리 끝 모서리가 잘려 위 날개와 구별된다"),
        E("H10c", ["H10_fin_16"], "기준 안테나 필름을 붙이는 판(가운데)"),
        E("H11", ["H11_column_sleeve"], "기둥 아래쪽을 감싸 튼튼하게 하는 덧대", el=15),
        E("H12", ["H12_rail_buttress"], "레일 아래쪽을 잡아 주는 받침", el=30),
        E("H23", ["H23_drum"], "허브 보스에 끼워 머리와 함께 도는 C자 고리. 숨긴 줄이 감겨 머리를 늘 한쪽으로 당긴다", az=60, el=20),
        E("H20", ["H20_tmc_finger"], "모터 드라이버(TMC2209)를 받침 틀에 눌러 두는 누름쇠"),
        E("H21", ["H21_head_cover"], "고리 틀 전체를 덮는 얇은 통. 맨 마지막에 씌운다", el=20),
        E("H22", ["H22_cover_soffit"], "덮개와 상자 사이 앞 · 뒤 틈을 밑에서 막는 얇은 판", el=45),
    ]),
    ("P2", "부품 소개 ② 출력 부품: 받침 · 벽", PRINT, 2.0, [
        E("B1", ["B1_plinth_tray"], "받침의 몸통. 보조배터리 · 모터 · 전원 스위치가 들어간다", el=35),
        E("B2", ["B2_deck_towers"], "받침을 덮는 판과 머리를 받치는 두 탑(오른쪽 탑에 감속기)", el=25),
        E("B3", ["B3_tower_cover"], "오른쪽 구동 탑의 열린 쪽을 닫는 덮개"),
        E("B4", ["B4_battery_door"], "받침 왼쪽 끝 문. 보조배터리를 넣고 끼워 닫는다"),
        E("B5", ["B5_tower_cap"], "왼쪽 탑 위에서 속 빈 축을 덮어 잡는 뚜껑"),
        E("B6", ["B6_bank_sleeve"], "판스프링 4개로 보조배터리를 바닥에 눌러 덜컹거리지 않게 한다"),
        E("B8", ["B8_groove_cover"], "왼쪽 탑 바깥의 선 홈을 덮는 덮개"),
        E("W1", ["W1_wall_bracket"], "벽에 걸 때만 쓰는 거치대(흡착판 2개 또는 나사)", el=20),
        E("T1", ["T1_gap_gauge"], "조립 도구. 허브 면과 오른쪽 탑 벽 사이에 끼워 0.8 mm 틈을 맞춘 뒤 빼낸다(F8)", el=30),
    ]),
    ("P3", "부품 소개 ③ 산 부품: 전자", ELEC, 2.2, [
        E("carrier", ["carrier", "hdr40_pins"], "CM4를 꽂는 받침 보드. USB-C로 5 V를 받는다",
          name="CM4 보드 (Waveshare CM4-IO-BASE-A)", count="1개", photo=["p18"], el=40),
        E("cm4", ["cm4"], "수신기의 컴퓨터(CM4 Lite 4GB, 무선 내장)", name="Raspberry Pi CM4", count="1개", photo=["p17"], el=40),
        E("heatsink", ["heatsink"], "CM4의 칩 위에 붙여 열을 식힌다. 밑에 열전도 패드가 이미 있어 보호 종이만 떼고 붙인다", name="CM4 방열판 (교수님이 주신 것)", count="1개",
          ctx=["cm4"], size="약 14 × 14 × 5 mm", el=40),
        E("ax210", ["ax210"], "AX210은 전파를 받아 두 안테나의 위상(CSI)을 내는 무선랜 카드. M.2 어댑터로 CM4 보드 뒷면에 꽂는다",
          name="AX210 무선랜 카드 + M.2 어댑터", count="1개씩", photo=["p08", "p19"], el=-38),      # from below: the side with the card
        E("microsd", [], "CM4가 쓰는 OS(운영체제)를 담는 카드. CM4 보드에 꽂는다", name="microSD 32 GB", count="1개",
          photo=["p20"], ctx=["carrier"], el=40),
        E("pico", ["pico", "pico_pins"], "SP16T 스위치 · 모터 드라이버 · 기울기 센서를 움직이는 작은 보드", name="Raspberry Pi Pico H",
          count="1개", photo=["p10"], el=40),
        E("tmc", ["tmc", "tmc_pins"], "스텝 모터를 조용히 돌리는 모터 드라이버. 딸린 방열판은 붙이지 않는다", name="TMC2209 모터 드라이버 (MKS V2.0)", count="1개",
          photo=["p12"], el=40),
        E("adxl", ["adxl", "adxl_pins"], "머리가 얼마나 기울었는지 재는 센서", name="ADXL345 기울기 센서 (GY-291)",
          count="1개", photo=["p13"], el=40),
        E("buck", ["buck"], "15 V를 5 V로 낮춰 CM4 · SP16T에 준다", name="벅 컨버터 (15 V → 5 V)", count="1개", photo=["p15"], el=35),
        E("wago_A", ["wago_A", "wago_B", "wago_C", "wago_D"], "레버를 올리고 선을 꽂아 전원선끼리 잇는다(A 15 V · B GND · C 5 V · D GND)",
          name="와고 221-415 (5구)", count="4개", photo=["p23"], el=40, size="wago_A"),
        E("cap", ["cap", "cap_stripe", "pw_cap", "pw_capg"], "모터가 돌고 설 때 15 V가 출렁이는 것을 받는다(− 다리는 띠 무늬 쪽). "
          "다리마다 피복 관을 씌워 와고 A · B가 마주 보는 끝 구멍에 꽂는다", name="전해 콘덴서 100 µF 35 V",
          count="1개", photo=["p29"], ctx=["wago_A", "wago_B"], el=40, size="cap"),
        E("pdtrig", ["pdtrig", "dip"], "보조배터리에서 15 V를 꺼낸다(딥 스위치를 15 V로)", name="USB-C PD 트리거", count="1개",
          photo=["p14"], el=40),
        E("pswitch", ["pswitch", "pswitch_tabs"], "받침 앞면에서 15 V를 켜고 끈다(선이 달려 나옴)", name="전원 스위치 (KCD1 로커)",
          count="1개", photo=["p41"], az=10),
        E("mwago_2B", ["mwago_2B", "mwago_2A", "mwago_1B", "mwago_1A"], "모터 케이블 네 가닥(P4)과 드라이버로 가는 점퍼 D19 ~ D22를 한 가닥씩 잇는다",
          name="와고 221-412 (2구): 모터 선", count="4개", photo=["p42"], ctx=["buck"], az=-35, el=40, size="mwago_2B"),
        E("wago_E", ["wago_E"], "받침 앞 칸에서 15 V 선(P2)과 스위치 선(SW1)을 잇는다. 모터 선 4개와 여기 1개, 스위치 선을 늘일 때 쓸 1개까지 모두 6개가 필요하다",
          name="와고 221-412 (2구): 받침", count="1개", photo=["p42"], el=40),
        E("bank", ["bank"], "수신기 전원(20,000 mAh, PD 45 W). 받침의 무게추 역할도 한다", name="보조배터리",
          count="1개", photo=["p21"], el=35),
        E("motor", ["motor", "motor_caps", "gearbox", "dshaft"], "머리를 −40° · 0° · +40°로 끄덕인다(감속비 51 : 1)",
          name="NEMA17 스텝 모터 + 웜 감속기", count="1개", photo=["p11"], az=60),
        E("feet", ["feet"], "받침 바닥 네 귀퉁이에 나사로 붙여 미끄러지지 않게 한다", name="고무발 18 × 10 mm", count="4개",
          photo=["p33"], ctx=["B1_plinth_tray"], el=-25, kind=OTHER),
        E("marker_10", ["marker_10", "marker_10_ink", "marker_11", "marker_11_ink"], "폰 AR이 이 두 장으로 수신기의 자리 · 방향 · 기울기를 잰다(종이에 인쇄)",
          name="AR 표식 카드 (ID 10 · 11)", count="2장", az=5, el=10, size="marker_10", kind=OTHER),
    ]),
    ("P4", "부품 소개 ④ 산 부품: 무선", RF, 2.4, [
        E("film_00", ["film_00"], "고리의 안테나. 날개에 붙이고, 달린 300 mm 케이블 끝(U.FL)을 SP16T 어댑터에 꽂는다",
          name="필름 안테나 (Molex 146153, 케이블 300 mm)", count="17개 (고리 16 + 기준 1)", photo=["p16"], ctx=["H10_fin_00"],
          size="약 35 × 9 mm (필름) · 케이블 300 mm"),
        E("sp16t", ["sp16t", "sp16t_sma", "sp_pins"], "안테나 16개 가운데 하나를 골라 무선랜 카드 쪽으로 보낸다", name="SP16T 스위치",
          count="1개", photo=["p02"], el=40),
        E("adapters", ["adapters", "wilk1_adp"], "안테나 케이블의 U.FL을 SP16T · 분배기의 SMA 단자에 꽂게 한다",
          name="SMA–U.FL 어댑터", count="17개 (SP16T 16 + 윌킨슨 1)", photo=["p01"], el=40, size=False),
        E("wilk1", ["wilk1", "wilk2"], "기준 안테나 신호를 둘로 나누고(1번), 스위치 신호와 합친다(2번)", name="윌킨슨 분배기",
          count="2개", photo=["p03"], el=40, size="wilk1"),      # from above: the traces look at the lid
        E("att2", ["att1", "att2"], "신호 세기를 6 dB 낮춘다. 감쇠기 1은 SP16T 공통 포트에, 감쇠기 2는 피그테일 B 끝에 끼운다", name="6 dB 감쇠기",
          count="2개", photo=["p05"], el=40, size="att1"),
        E("pigtails", ["pigtails", "pig_sma"], "AX210의 두 안테나 단자를 SMA로 꺼낸다(상자 구석 받침에 고정)",
          name="MHF4–SMA 피그테일 (10 cm)", count="2가닥", photo=["p06"], ctx=["ax210"], el=40, size=False),
        E("jumper1", ["jumper1", "jumper2", "jumper3", "jumper4", "jplugs", "jplug_att1", "jplugs_pig"],
          "분배기 · 감쇠기 · 피그테일 사이를 잇는 굵은 선(J1 ~ J4)", name="RG316 SMA 점퍼 (ㄱ자–ㄱ자)",
          count="4개 (15 cm 2 · 20 cm 2)", photo=["p07"], el=35, size=False),
    ]),
    ("P5", "부품 소개 ⑤ 산 부품: 선 · 기타", WIRE, 2.2, [
        E("dup_sp1", ["dup_sp1", "dup_sp2", "dup_sp3", "dup_sp4", "dup_sp5", "dup_sp6", "dup_sp7", "dup_sp8", "dup_sp9", "dup_spgnd",
                      "dup_en", "dup_step", "dup_dir", "dup_tgnd", "dup_sda", "dup_scl", "dup_agnd"],
          "Pico와 SP16T · 모터 드라이버 · 기울기 센서를 잇는 신호선(D1 ~ D18). 같은 선을 L1 · L2와 D19 ~ D22에도 쓴다", name="듀폰 선 (암–암)", count="20 cm 16가닥 · 10 cm 7가닥",
          photo=["p26"], ctx=["pico", "sp16t", "tmc", "adxl"], el=40, size=False),
        E("dup_3v3", ["dup_3v3", "dup_3v3b"], "Pico의 3.3 V를 모터 드라이버와 기울기 센서 두 곳에 나눠 준다(D14)",
          name="듀폰 Y 갈래 (1 → 2)", count="1개", photo=["p27"], ctx=["pico", "tmc", "adxl"], el=40, size=False),
        E("pw_xh", ["pw_xh", "pw_xhg"], "와고 C · D의 5 V를 SP16T 전원 단자에 준다(X1)", name="XH2.54 2핀 선", count="1개",
          photo=["p28"], ctx=["sp16t", "wago_C", "wago_D"], el=40, size=False),
        E("usb_pico", ["usb_pico", "usb_pico_end", "usb_plug_a", "usb_plug_micro"], "CM4 보드와 Pico를 잇는다(U1). USB-A 쪽 선이 "
          "Pico 쪽(+y)으로 나가는 것을 쓴다. 마이크로 USB 쪽은 주름진 고무를 잘라 낸 모습이다",
          name="ㄱ자 USB-A ↔ ㄱ자 마이크로 USB (25 cm)", count="1개", photo=["p32"], ctx=["carrier", "pico"], el=40, size=False),
        E("pw_usbc", ["pw_usbc", "pw_usbcg", "usbc_plug"], "와고 C · D의 5 V를 CM4 보드의 USB-C 단자에 넣는다(U2)",
          name="ㄱ자 USB-C → 2핀 전원선 (20 cm)", count="1개", photo=["p43"], ctx=["carrier", "wago_C", "wago_D"], el=40, size=False),
        E("usbc_cable", ["usbc_cable"], "보조배터리와 PD 트리거를 잇는다(P1)", name="USB-C ↔ USB-C, 한쪽 ㄱ자 (0.3 m)", count="1개",
          photo=["p31"], ctx=["bank", "pdtrig"], el=40, size=False),
        E("x9v", ["x9v", "xgnd", "b9v", "bgnd", "b9v_drop", "bgnd_drop", "b9v_tail", "bgnd_tail"], "15 V 전원을 받침에서 머리로 올린다(P2 빨강 · P3 검정, 속 빈 축을 지남)",
          name="실리콘선 22 AWG (빨강 · 검정)", count="빨강 65 cm · 검정 50 cm", photo=["p30"],
          ctx=["wago_A", "wago_B", "wago_E", "pdtrig", "H5_trunnion_left"], az=-60, el=20, size=False),
        E("xmot0", ["xmot0", "xmot1", "xmot2", "xmot3"] + [f"bmot{i}{v}" for i in range(4) for v in ("", "_drop", "_tail", "_end")] + ["motor_plug_tmc"] + [f"xp4_{i}" for i in range(4)],
          "모터 케이블(P4)은 모터에 딸려 온다. 속 빈 축을 지나 모터 와고까지 오고, 거기서 드라이버까지는 점퍼 D19 ~ D22로 잇는다", name="모터 케이블 P4와 점퍼 D19 ~ D22", count="케이블 1개 · 점퍼 4가닥",
          ctx=["tmc", "motor", "H5_trunnion_left", "mwago_2B", "mwago_2A", "mwago_1B", "mwago_1A"], az=-60, el=20, size=False),
        E("tie_pd", ["tie_pd", "tie_p4", "tie_coil"], "PD 트리거, 점퍼 J2, 안테나 케이블 묶음, 받침 안의 모터 선 두 곳을 묶는다",
          name="케이블 타이 (100 mm)", count="5개", photo=["p37"], ctx=["pdtrig", "B1_plinth_tray"], el=55, size=False, kind=OTHER),
        E("spring", ["spring"], "숨긴 줄을 당겨 머리를 늘 한쪽으로 기울게 한다. 그래서 기어 틈이 한쪽에 붙어 덜컹거리지 않는다",
          name="인장 스프링 (미스미 AUS10-75)", count="1개", size="약 지름 10 × 길이 75 mm (선 1.2 mm)",
          ctx=["B1_plinth_tray"], az=20, el=45, kind=OTHER),
        E("pulley1", ["pulley1", "pulley2"], "숨긴 줄이 받침 안에서 방향을 바꾸는 도르래(가로축 1 · 세로축 1)",
          name="V홈 베어링 623VV (미스미 E-SZV3-12)", count="2개", size="약 지름 12 × 폭 4 mm (안지름 3 mm)", ctx=["B1_plinth_tray"], az=20, el=45,
          kind=OTHER),
        E("cord_wall", ["cord_tied", "cord_wrap", "cord_knot"], "스프링에서 도르래 2개를 지나 C자 고리에 감기는 줄. 거의 늘어나지 않아 당기는 힘이 그대로 간다",
          name="PE 합사 4호 (낚싯줄, 지름 0.33 mm)", count="약 50 cm", size=False, ctx=["H23_drum", "B2_deck_towers", "pulley1", "pulley2", "spring"], az=30, el=25,
          kind=OTHER),
        E("cup_0", ["cup_0", "cup_lever_0"], "벽에 걸 때만. 매끈한 타일 · 유리 벽에 거치대를 붙인다(S10으로 달고 레버를 눕혀 잠금). 안전끈도 함께 묶는다",
          name="레버식 흡착판 M6", count="2개 (5개입)", kind=OTHER, photo=["p39"], az=-35, el=25, size="cup_0"),
    ]),
    ("P6", "부품 소개 ⑥ 나사 · 너트", SCREW, 1.6, [
        E("N1", ["N1_0", "N1n_0"], "뚜껑을 상자 통에 조인다(네 모서리). 덮개를 씌울 때 다시 쓴다", photo=["p24"], pull={"N1_0": 8}),
        E("N2", ["N2_0", "N2n_0"], "기둥 덧대 · 레일 받침을 뚜껑에 조인다", photo=["p24"], pull={"N2_0": 8}),
        E("N3", ["N3", "N3n"], "기둥 아래를 뚜껑 밑에서 가로로 잠근다", photo=["p24"], pull={"N3": 10}),
        E("N4", ["N4f_0", "N4fn_0"], "다리 3개의 발 · 턱 · 머리를 뚜껑 · 판에 조인다(플라스틱 접시머리)", photo=["p24"], pull={"N4f_0": 8}),
        E("N5", ["N5u_0", "N5un_0"], "잠금 고리를 고리 판 아래 기둥에 단다", photo=["p24"], pull={"N5u_0": 8}),
        E("N6", ["N6", "N6n"], "가운데 날개를 기둥 위쪽에 가로로 잠근다", photo=["p24"], pull={"N6": 10}),
        E("N8", ["N8", "N8n"], "TMC 누름쇠를 받침 틀에 조인다", photo=["p24"], pull={"N8": 8}),
        E("N9", ["N9_0", "N9n_0"], "기울기 센서(ADXL345)를 상자 바닥 기둥에 조인다", photo=["p24"], pull={"N9_0": 8}),
        E("N10", ["N10_0", "N10n_0"], "벅 컨버터의 귀를 상자 바닥 받침에 조인다", photo=["p24"], pull={"N10_0": 8}),
        E("S1", ["S1_0", "S1n_0"], "오른쪽 허브를 상자 오른쪽 벽에 조인다", photo=["p25"], pull={"S1_0": 8}),
        E("S2", ["S2"], "허브 위 고정나사. 구멍에 스스로 나사산을 내며 감속기 축의 평면을 누른다", photo=["p25"]),
        E("S2b", ["S2b"], "허브 앞 고정나사. 축의 둥근 면을 눌러 S2와 함께 D축이 놀지 않게 잡는다", photo=["p25"]),
        E("S3", ["S3_0", "S3n_0"], "왼쪽 속 빈 축을 상자 왼쪽 벽에 조인다(접시머리)", photo=["p25"], pull={"S3_0": 8}),
        E("S4", ["S4_0"], "CM4 보드를 상자 바닥 기둥에 조인다(둥근머리, 기둥 구멍에 스스로 나사산)", photo=["p25"]),
        E("S5", ["S5_0"], "Pico H를 상자 바닥 기둥에 조인다(태핑)", photo=["p25"]),
        E("S6", ["S6_0", "S6n_0"], "덮개판을 받침 통에 조인다(접시머리)", photo=["p25"], pull={"S6_0": 8}),
        E("S7", ["S7_0"], "탑 덮개를 오른쪽 탑에 조인다(구멍에 스스로 나사산)", photo=["p25"]),
        E("S8", ["S8_0", "S8n_0"], "축받이 뚜껑을 왼쪽 탑에 조인다", photo=["p25"], pull={"S8_0": 8}),
        E("S9", ["S9_0", "S9n_0"], "고무발을 받침 바닥에 조인다", photo=["p25"], pull={"S9_0": 8}),
        E("S10", ["S10_0"], "벽에 걸 때만. 거치대 앞에서 넣어 흡착판의 나사 기둥에 조인다(육각머리)"),
        E("S11", ["S11", "pulley1"], "가로축 도르래를 받침 칸 끝벽에 단다(접시머리, 구멍에 스스로 나사산)", photo=["p25"], pull={"S11": 8}),
        E("S12", ["S12", "washer_s12", "pulley2"], "세로축 도르래를 받침 바닥 기둥에 단다(평와셔가 베어링 안 바퀴만 누름)", photo=["p25"],
          name="S12 · M3 × 10 둥근머리 + M3 평와셔", count="1개씩",
          pull={"S12": 8, "washer_s12": 4}),
        E("S13", ["S13", "washer_s13"], "스프링 끝 고리를 받침 바닥 고정 블록에 건다(와셔가 고리를 덮음)", photo=["p25"],
          name="S13 · M3 × 10 둥근머리 + M4 평와셔 (바깥지름 9 mm)", count="1개씩",
          pull={"S13": 8, "washer_s13": 4}),
        E("BP1", ["BP1", "BP2"], "허브 면에서 오른쪽 탑 벽을 눌러 머리가 옆으로 놀지 않게 한다(볼 3 mm, 몸 끝이 허브 면과 같게)", pull={"BP1": 6},
          name="BP1 · BP2 · 볼 플런저 M5 × 8 (미스미 C-BPK5-20P)", count="2개"),
        E("BP3", ["BP3"], "왼쪽 탑 뚜껑 위에서 속 빈 축을 V 받침에 눌러 둔다(볼이 닿을 때까지 넣고 한 바퀴 푼다)", pull={"BP3": 6},
          name="BP3 · 볼 플런저 M5 × 8 (미스미 C-BPK5-20P)", count="1개", el=-28),
    ]),
]


def steps():
    """(code, title, kind, entries with t0 / t1 / kind filled in, duration) for every section."""
    out = []
    for code, title, kind, dt, entries in SECTIONS:
        t = 0.0
        es = []
        for e in entries:
            e = dict(e)
            e.setdefault("kind", kind)
            e["t0"], e["t1"] = round(t, 3), round(t + dt, 3)
            t += dt
            es.append(e)
        out.append((code, title, kind, es, round(t, 3)))
    return out


def count():
    return sum(len(s[4]) for s in SECTIONS)
