"""Where to measure a bought part that does not fit: for every part that a print plate is drawn around, the places and the
value in the CAD, drawn on the part as dimension lines in the assembly video and the web viewer.  Nothing has to be measured
before printing: the values are already those of the drawings and of the photos of the parts that came.

The values come from hardware/cad/README.md (8절 "안 맞으면 재 볼 것", 4절 parts table, 5절 fits); the points are the parts
as make_assembly_video.build() draws them.

Each section is one step (M1..M6), a print plate each (all plates, then 03, 04, 02, 01, 11).  Each card:
  key    a name for the card
  name   the part, as the person holds it
  items  scene items drawn solid (the part); ctx: scene items drawn faint (where it goes); frame: items the camera frames
  pull   screw items pulled out along their axis (mm)
  az, el, sweep   camera direction (deg) and how far it turns while the card is shown
  dims   dimension lines: a, b = the two points measured between (on the part), p, q = the ends of the line drawn
         (a + off, b + off), t = the words beside the line (numbered like the card's lines)
  what   the card's lines: what to measure and the value in the CAD
  aff    the print plate (and part) drawn around it;  fix: what to do when the part is different
All in mm.
"""
import numpy as np

from parts_common import FLOOR, P, XH_H, XH_IN, XH_W, XH_Y, Z_CARRIER, Z_CTOP, Z_SHELF, ZP, tmc_pin
from scene_items import SCENE

MEASURE = "안 맞으면 잴 곳"
TEXT = ("치수는 도면과 사진으로 이미 맞춰 두어서, 뽑기 전에 재지 않아도 됩니다. 조립하다 안 맞는 부품만 분홍 치수선을 잽니다. "
        "숫자는 CAD에 넣은 값(mm)이고, 다르면 CAD를 고쳐 그 판만 다시 뽑습니다.")
TEXT_SCREW = ("08판에 끼워 보니 나사와 너트가 맞았습니다(실물). 다른 판에서 안 맞는 것이 나오면 분홍 치수선을 잽니다. 숫자는 CAD에 넣은 값(mm)입니다.")


def card_dur(c):
    return round(5.5 + 0.6 * len(c["dims"]), 2)


def dim_t0(k):
    """Seconds after the card's start when its k-th dimension line appears."""
    return 0.4 + 0.5 * k


def D(a, b, text, off=None, p=None, q=None):
    """A dimension line between the points a and b of a part, drawn from p to q (default: a + off, b + off)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    o = np.zeros(3) if off is None else np.asarray(off, float)
    p = a + o if p is None else np.asarray(p, float)
    q = b + o if q is None else np.asarray(q, float)
    return dict(a=a, b=b, p=p, q=q, t=text)


def C(key, name, items, dims, what, aff, fix, **kw):
    d = dict(key=key, name=name, items=list(items), dims=dims, what=what, aff=aff, fix=fix)
    d.update(kw)
    return d


def sections():
    """(code, title, text, cards) for M1..M6, from the scene that make_assembly_video.build() has made (scene_items.SCENE)."""
    S = SCENE

    def bb(*names):
        """Box of drawn items. The step list is made when make_assembly_video is imported, before build(): then the boxes
        are not known yet and are given as zeros (only the number of cards and lines counts there)."""
        if not all(n in S for n in names):
            return np.zeros(3), np.zeros(3)
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for n in names:
            b = np.array(S[n].pd.GetBounds()).reshape(3, 2)
            lo, hi = np.minimum(lo, b[:, 0]), np.maximum(hi, b[:, 1])
        return lo, hi

    F = FLOOR
    out = []

    # ---- M1: screws and nuts (an N2 pan head screw with its nut; the screw pulled 8 mm out of its hole)
    pull = 8.0
    hlo, hhi = bb("N2_0")
    sx, sy = (hlo[0] + hhi[0]) / 2.0, (hlo[1] + hhi[1]) / 2.0
    zh = P.Z_TOP + 2.5 + pull                                   # under the head (the screw points down)
    rh = 3.0 * 0.92                                             # head radius as drawn (screw_pd)
    nlo, nhi = bb("N2n_0")
    ext = nhi - nlo
    ax = 0 if ext[0] < ext[1] else 1                            # across the flats of the hex
    nz0, nz1 = nlo[2], nhi[2]
    e = np.eye(3)[ax]
    n0 = np.array([sx, sy, 0.0]) - e * ext[ax] / 2.0
    n1 = np.array([sx, sy, 0.0]) + e * ext[ax] / 2.0
    side = np.eye(3)[1 - ax]
    out.append(("M1", "안 맞으면 잴 곳 ① 나사 · 너트 (모든 판)", TEXT_SCREW, [
        C("screw", "플라스틱 나사 · 너트 (M3 나일론)", ["N2_0", "N2n_0"], [
            D((sx - rh, sy, zh + 2.2), (sx + rh, sy, zh + 2.2), "① 지름 6까지", off=(0, 0, 3.2)),
            D((sx + rh, sy, zh), (sx + rh, sy, zh + 2.2), "② 높이 2.4까지", off=(4.0, 0, 0)),
            D(n0 + [0, 0, nz0], n1 + [0, 0, nz0], "③ 맞변 5.5", off=(0, 0, -3.2)),
            D(n1 + side * 0 + [0, 0, nz0], n1 + [0, 0, nz1], "④ 두께 2.4", off=e * 3.5)],
          ["① ② 둥근머리: 지름 6 mm, 높이 2.4 mm까지 들어감",
           "③ ④ 너트: 맞변 5.5 mm, 두께 2.4 mm",
           "접시머리(N4, 다리): 머리 각 90°, 지름 5.6 ~ 6 mm"],
          "모든 판의 나사 구멍과 너트 홈. 08판(다리)에서는 맞음",
          "빡빡하면 홈을 줄 · 칼로 다듬는다. 많이 다르면 나사 자리를 고친다",
          pull={"N2_0": pull}, az=30.0, el=12.0)]))

    # ---- M2: plate 03 (box tray, SP16T shelf, TMC2209 hold-down)
    cards = []
    clo, chi = bb("cm4")
    top = bb("heatsink")[1][2]
    zc = Z_CTOP
    x0, x1, y0 = clo[0], chi[0], clo[1]
    cards.append(C("cm4", "CM4 + CM4 보드 + 방열판", ["carrier", "cm4", "heatsink"], [
        D((x0, y0, zc), (x0, y0, top), "① 11.0 (12.6까지)", off=(-6.0, 0, 0)),
        D((x1, y0, zc), (x1, y0, P.SH_Z0), f"② 선반 밑 {P.SH_Z0 - zc:.2f}", off=(6.0, 0, 0))],
        ["① 보드 윗면에서 방열판 윗면까지: 교수님 방열판은 사진에서 11.0 ± 0.3 mm. 12.6 mm까지 들어감",
         f"② 그 위 선반(H3) 판 밑까지 {P.SH_Z0 - zc:.2f} mm라 약 2 mm가 남음"],
        "03판 선반(H3)", "12.6 mm보다 높은 방열판이면 선반을 올려 03판을 다시 만든다",
        ctx=["H3_sp16t_bridge"], frame=["cm4", "heatsink"], az=250.0, el=16.0))
    tlo, thi = bb("tmc")
    zb = FLOOR + 10.0                                         # board underside (the board lies upside down)
    ex = tlo[0] + 0.0                                           # 39.85: the short edge at the EN / VM end (trimmer)
    ey0, ey1 = 58.4, 73.6                                       # long edges: motor row (y 59.65) / logic row
    sy1 = P.TMC_SINGLE[1][1]                                    # the far one of the two single pins (chip side)
    px = tmc_pin("1B")[0]
    cards.append(C("tmc", "TMC2209 (뒤집어 가변저항 쪽)", ["tmc", "tmc_pins"], [
        D((ex, ey0, zb), (ex + 6.0, ey0, zb), "① 6 안", off=(0, -5.0, 0)),
        D((thi[0], 59.65, zb), (thi[0], sy1, zb), "② 7.6 · 10.2", off=(5.0, 0, 0)),
        D((px, 59.65, zb), (px, 59.65, zb - 2.5), "③ 2.5까지", off=(0, -5.0, 0))],
        ["① 가변저항이 짧은 변에서 6 mm 안(아니면 두 살 사이 5.6 mm 틈)",
         "② 칩 쪽 낱개 핀 두 개: 모터 핀 줄에서 7.6 · 10.2 mm(누름쇠의 홈으로 지남)",
         "③ 핀의 공장 납땜 자국 2.5 mm까지"],
        "03판 받침 틀(살 두 줄)과 누름쇠(H20). 방열판은 쓰지 않는다", "살 · 누름쇠 자리를 옮겨 03판을 다시 만든다",
        ctx=["H20_tmc_finger"], frame=["tmc"], az=235.0, el=-32.0))
    alo, ahi = bb("ax210")
    zt_m = F + P.M2_POST[4]                                     # adapter underside on its tail post
    xe = ahi[0]                                                 # gold-finger end of the adapter (in the M-key socket)
    ym = (alo[1] + ahi[1]) / 2.0
    cards.append(C("m2", "M.2 어댑터 + AX210 (CM4 보드 밑)", ["ax210"], [
        D((xe, ym, Z_CARRIER), (xe, ym, zt_m + 0.8), "① 2.25 ~ 4.2", off=(6.0, 0, 0)),
        D((xe - 30.0, alo[1], zt_m), (xe - 30.0, alo[1], F - 1.25), "② 5.25까지", off=(0, -7.0, 0))],
        ["① 보드 밑면에서 어댑터 윗면까지: 2.25 ~ 4.2 mm. 받은 보드의 사진에서는 약 2.4 mm",
         "② 어댑터 밑면에서 가장 낮은 곳(소켓 · AX210 · 플러그)까지: 5.25 mm까지. 사진에서는 들어감"],
        "03판 상자 바닥의 오목한 자리(1.6 mm)와 꼬리 받침(4 mm)", "오목한 자리 · 받침 높이를 고쳐 03판을 다시 만든다",
        ctx=["carrier"], frame=["ax210"], az=290.0, el=8.0))
    xb0, xb1 = P.SP_X
    zt = Z_SHELF + 1.6
    ys = P.SP_Y
    cards.append(C("sp16t", "SP16T 스위치 기판", ["sp16t", "sp16t_sma", "sp_pins"], [
        D((xb1, -ys, zt), (xb1, ys, zt), "① 100", off=(15.0, 0, 0)),
        D((xb0, ys, zt), (xb1, ys, zt), "② 60", off=(0, 15.0, 0)),
        D((xb0, -ys, zt), (P.SP_PORTS_S[0], -ys, zt), "③ 14.8", off=(0, -13.0, 0)),
        D((xb0, -ys, zt), (P.SP_PORTS_S[-1], -ys, zt), "④ 46", off=(0, -22.0, 0))],
        ["① ② 판 크기 100 × 60 mm(모서리 고리에 끼움)",
         "③ ④ 짧은 변의 첫 포트와 넷째 포트: 포트 8개가 있는 긴 변에서 14.8 mm와 46 mm. 받은 보드의 사진에서 맞음",
         "공통 포트는 반대쪽 긴 변 가운데, 제어 헤더(2 × 8)는 포트 8개 변에서 약 16.3 mm"],
        "03판 선반(H3)의 고리와 포트 밑 뚫린 곳", "포트 자리 값을 고쳐 03판을 다시 만든다",
        ctx=["H3_sp16t_bridge"], frame=["sp16t"], az=-60.0, el=58.0))
    out.append(("M2", "안 맞으면 잴 곳 ② 03판(상자 통 · 선반)", TEXT, cards))

    # ---- M3: plate 04 (box lid with the guide grooves of the splitters)
    (wx0, wx1), (wy0, wy1) = P.SPLIT_XS[0], P.SPLIT_Y[0]
    wz0, wz1 = P.SPLIT_MID - P.SPLIT_T / 2.0, P.SPLIT_MID + P.SPLIT_T / 2.0
    jlo, jhi = bb("wilk1")
    out.append(("M3", "안 맞으면 잴 곳 ③ 04판(상자 뚜껑)", TEXT, [
        C("wilk", "윌킨슨 분배기 기판 (2개)", ["wilk1"], [
            D((wx0, wy0, wz1), (wx1, wy0, wz1), "① 65", off=(0, -9.0, 0)),
            D((wx1, wy0, wz1), (wx1, wy1, wz1), "② 36", off=(15.0, 0, 0)),
            D((wx0, wy1, wz0), (wx0, wy1, wz1), "③ 약 0.65", off=(0, 6.0, 0)),
            D((wx1, (wy0 + wy1) / 2.0, P.SPLIT_JACK + 3.1), (jhi[0], (wy0 + wy1) / 2.0, P.SPLIT_JACK + 3.1), "④ 약 9.5", off=(0, 0, 6.0))],
          ["① ② 기판 65 × 36 mm",
           "③ 기판 두께 약 0.65 mm(추정). 뚜껑의 홈은 0.55 ~ 0.8 mm까지 받음",
           "④ 단자가 기판 끝에서 나온 길이 약 9.5 mm(추정)"],
          "04판 뚜껑(H2) 밑 홈 레일", "빡빡하면 홈 턱 밑을 줄로 다듬는다. 많이 다르면 홈을 고쳐 04판을 다시 만든다",
          ctx=["H2_box_lid"], frame=["wilk1"], az=-58.0, el=30.0),
        # the XH power socket of the SP16T lies under splitter 2 when the lid is on (parts_common.XH_*, read off the photos):
        # a side-entry socket 6.6 mm high passes, a top-entry one with its plug would not
        C("sp16t_xh", "SP16T 전원 소켓 (XH)", ["sp16t", "sp16t_sma", "sp_pins"], [
            D((xb1 - XH_IN, XH_Y - XH_W / 2.0, zt), (xb1 - XH_IN, XH_Y - XH_W / 2.0, zt + XH_H), f"① {XH_H}", off=(6.0, -6.0, 0)),
            D((xb1, -ys, zt), (xb1, XH_Y, zt), "② 약 18", off=(9.0, 0, 0))],
          ["① 흰 소켓의 높이 6.5 ~ 6.8 mm, 보드 옆(공통 포트 변 밖)으로 꽂는 형(받은 보드의 사진)",
           "② 공통 포트 변에서, 속 빈 축 쪽 끝에서 약 18 mm",
           "플러그를 꽂은 높이가 7 mm를 넘으면 뚜껑 밑 분배기 2에 닿음"],
          "04판 뚜껑(H2) 밑 분배기 2 자리", "닿으면 분배기 2의 자리를 옮겨 04판을 다시 만든다",
          ctx=["H3_sp16t_bridge"], frame=["sp16t"], az=-38.0, el=42.0)]))

    # ---- M4: plate 02 (deck with the two towers, hub, trunnion)
    gy0, gb0, gb1 = P.GB_PLANE, P.GB_PLANE + P.GB_PAD, P.GB_PLANE + P.GB_PAD + P.GB_BODY      # flat bosses, body
    gt, gbot, zp = P.GB_TOP, P.GB_BOT, ZP
    cards = [C("gearbox", "웜 감속기 (5840)", ["gearbox", "dshaft"], [
        D((20.0, gb0, gt), (20.0, gb1, gt), "① 26.8", off=(0, 0, 6.0)),
        D((-4.0, gy0, zp), (-20.0, gy0, gt), "② 20.2", p=(-27.0, gy0, zp), q=(-27.0, gy0, gt)),
        D((0.0, gy0 - P.GB_HUB, zp + 4.0), (0.0, P.GB_SHAFT_END, zp + 4.0), "③ 15", off=(0, 0, 9.0)),
        D((-20.0, gb1, gbot), (20.0, gb1, gbot), "④ 40", off=(0, 7.0, 0))],
        ["① 몸 두께 26.8 mm(양쪽의 평평한 보스까지 30.8 mm)", "② 축 가운데에서 먼 끝까지 20.2 mm", "③ 출력축 길이 15 mm(지름 8 mm, D자 평면까지 7 mm)",
         "④ 몸 너비 40 mm(칸 40.5 mm, 옆벽 눌림 돌기 사이 39.7 mm. 39.8 ~ 40.2 mm면 그대로)"],
        "02판 구동 탑 칸(천장 틈 1.2 mm, 옆벽 눌림 돌기), 탑 벽 축받이(8.2 mm)와 허브(H4)", "칸 · 허브를 고쳐 02판을 다시 만든다(몸 너비가 다르면 눌림 돌기 높이)",
        ctx=["B2_deck_towers"], frame=["gearbox", "dshaft"], az=230.0, el=18.0)]
    mlo, mhi = bb("motor")
    mb, mt = gbot - 48.0, gbot
    my0, my1 = P.MOTOR_Y - 21.0, P.MOTOR_Y + 21.0
    cards.append(C("motor", "NEMA17 스테핑 모터 (감속기에 단 채로)", ["motor", "motor_caps"], [
        D((-21.0, my0, mb), (21.0, my0, mb), "① 42", off=(0, -8.0, 0)),
        D((21.0, gy0, mt), (21.0, P.MOTOR_Y, mt), "② 19.7", off=(0, 0, 9.0)),
        D((21.0, my1, mb), (21.0, my1, mt), "③ 48", off=(0, 8.0, 0))],
        ["① 모터 42 × 42 mm(칸 46 mm)", "② 감속기를 탑 벽에 대는 면에서 모터 가운데까지 19.7 mm", "③ 모터 길이 48 mm",
         "옆 커넥터는 앞이나 뒤(방 쪽이나 벽 쪽)를 봐야 함. 라벨의 전류를 적는다(산 모터의 라벨은 1.3 A)"],
        "02판 모터 칸(46 × 56.5 mm), 배선표의 Vref", "칸을 고쳐 02판을 다시 만든다. Vref는 라벨 전류로 정한다",
        ctx=["gearbox"], frame=["motor"], az=-50.0, el=24.0))
    plo, phi = bb("BP1")                                        # ball plunger BP1 in the hub (body along +y)
    px_, pz_ = (plo[0] + phi[0]) / 2.0, (plo[2] + phi[2]) / 2.0
    pb, pf = P.HUB_FACE - P.PLUNGER_L, P.HUB_FACE               # body back / front end (flush with the hub face)
    cards.append(C("plunger", "볼 플런저 (미스미 C-BPK5-20P, 3개)", ["BP1"], [
        D((px_, pb, pz_ + 2.5), (px_, pf, pz_ + 2.5), "① 8", off=(0, 0, 4.0)),
        D((px_, pf, pz_ - 1.5), (px_, pf + 1.0, pz_ - 1.5), "② 1.0", off=(0, 0, -5.0)),
        D((px_, pb, pz_ - 2.5), (px_, pb, pz_ + 2.5), "③ M5", off=(0, -4.0, 0))],
        ["① 몸 길이 8 mm. 10 mm까지 들어감", "② 볼이 몸 끝에서 나온 길이 1.0 mm. 0.8 mm보다 길어야 벽에 눌림",
         "③ M5 나사. 볼을 손끝으로 눌러 들어갔다가 다시 나오는지"],
        "02판 허브(H4) · 축받이 뚜껑(B5)의 M5 구멍과 틈 게이지(T1, 0.8 mm)",
        "나온 길이가 다르면 T1 두께를 (나온 길이 − 0.2) mm로 고쳐 T1만 다시 뽑는다(약 1 g). 허브 · 뚜껑은 그대로",
        ctx=["H4_hub_right"], frame=["BP1"], az=15.0, el=12.0))
    out.append(("M4", "안 맞으면 잴 곳 ④ 02판(덮개판과 탑)", TEXT, cards))

    # ---- M5: plate 01 (plinth tray: switch hole, WAGO E pocket, AR marker holders)
    xs, ys_, zs = P.PL_X, P.SW_Y, P.SW_Z
    xw = xs - P.PL_WALL
    cards = [C("switch", "전원 스위치 (KCD1 로커)", ["pswitch", "pswitch_tabs"], [
        D((xw - 13.0, ys_ + 6.2, zs - 9.5), (xw - 13.0, ys_ + 6.2, zs + 9.5), "① 19.6", off=(0, 7.0, 0)),
        D((xw - 13.0, ys_ - 6.2, zs - 9.5), (xw - 13.0, ys_ + 6.2, zs - 9.5), "② 13.0", off=(0, 0, -7.0)),
        D((xw, ys_ + 7.5, zs + 10.5), (xs, ys_ + 7.5, zs + 10.5), "③ 벽 2.4", off=(0, 0, 6.0))],
        ["① ② 몸통이 구멍 19.6 × 13.0 mm에 들어가는지(앞 테 21 × 15 mm)", "③ 걸쇠가 2.4 mm 벽에 걸리는지",
         "단자 · 꽂개까지 뒤로 24 mm 안"],
        "01판 받침 통 앞면 구멍", "구멍을 고쳐 01판을 다시 만든다(살짝 작으면 줄로 다듬는다)",
        frame=["pswitch", "pswitch_tabs"], az=150.0, el=22.0)]
    ex0, ex1, ey0_, ey1_ = P.WAGO_E
    zf = P.PL_Z0 + P.PL_FLOOR
    cards.append(C("wagoE", "와고 221-412 (2구, 받침)", ["wago_E"], [
        D((ex0, ey0_, zf + 8.4), (ex1, ey0_, zf + 8.4), "① 13.2", off=(0, -7.0, 0)),
        D((ex1, ey0_, zf), (ex1, ey1_, zf), "② 18.6", off=(7.0, 0, 0)),
        D((ex1, ey1_, zf), (ex1, ey1_, zf + 8.4), "③ 8.4", off=(0, 7.0, 0))],
        ["① 너비 13.2 mm(홈 13.3 mm, 0.1 mm 여유)", "② 길이 18.6 mm", "③ 높이 8.4 mm"],
        "01판 받침 통 앞 칸 홈", "빡빡하면 홈을 줄로 다듬는다",
        frame=["wago_E"], az=-50.0, el=32.0))
    xm = P.PL_X + 0.6
    ya, yb = P.MARK_Y
    zm = P.MARK_Z
    cards.append(C("marker", "종이 표식 시험 (AR 표식 2장)", ["marker_10", "marker_10_ink", "marker_11", "marker_11_ink"], [
        D((xm, ya - 9.0, zm - 9.0), (xm, ya + 9.0, zm - 9.0), "① 18", off=(0, 0, -8.0)),
        D((xm, ya, zm + 9.0), (xm, yb, zm + 9.0), "② 135", off=(0, 0, 12.0))],
        ["① 표식 한 변 18 mm(ArUco ID 10 · 11)", "② 두 표식 가운데끼리 135 mm",
         "종이에 뽑아 평평한 상자에 붙이고 0.3 · 0.5 · 1 m에서 정면과 30 ~ 45°로 찍어 각도기 값과 견준다"],
        "01판 표식 받침의 자리와 크기", "잘 안 읽히면 60 ~ 80 mm짜리 큰 표식 카드를 잴 때만 받침에 댄다. 01판은 그대로 쓴다",
        ctx=["B1_plinth_tray"], frame=["marker_10", "marker_11"], az=0.0, el=8.0, sweep=40.0))
    x1, y1_, z1 = P.PUL1                                         # pulley 1 (623VV, axle along y)
    cards.append(C("pulley", "V홈 베어링 623VV (미스미 E-SZV3-12, 2개)", ["pulley1"], [
        D((x1, y1_ + 2.0, z1 - 6.0), (x1, y1_ + 2.0, z1 + 6.0), "① 12", off=(0, 5.0, 0)),
        D((x1, y1_ - 2.0, z1 + 6.0), (x1, y1_ + 2.0, z1 + 6.0), "② 4", off=(0, 0, 4.0)),
        D((x1, y1_, z1 - 4.5), (x1, y1_, z1 + 4.5), "③ 9", off=(0, -7.0, 0))],
        ["① 바깥지름 12 mm", "② 너비 4 mm", "③ V홈 바닥 지름 9.06 mm(규격표). 손으로 돌려 걸림 없이 도는지"],
        "01판 받침 통의 도르래 자리(배터리 칸 끝 벽과 볼, 뒤쪽 띠 기둥)", "다르면 PUL_*를 고쳐 01판을 다시 뽑는다",
        ctx=["S11"], frame=["pulley1"], az=15.0, el=15.0))
    re_ = (P.SPRING[0] - P.SPRING[1]) / 2.0
    sx_, sy0, sy1 = P.SPRING_X, P.ANCHOR_Y[0] - re_, P.spring_hook_y(-P.NOD_MAX)
    sz_ = P.ANCHOR_TOP + P.SPRING[1] / 2.0
    sm = (sy0 + sy1) / 2.0
    cards.append(C("spring", "인장 스프링 (미스미 AUS10-75)", ["spring"], [
        D((sx_ + re_, sy0, sz_), (sx_ + re_, sy1, sz_), "① 75", off=(9.0, 0, 0)),
        D((sx_ - P.SPRING[0] / 2.0, sm, sz_), (sx_ + P.SPRING[0] / 2.0, sm, sz_), "② 10", off=(0, 0, 9.0))],
        ["① 고리 포함 길이 75 mm", "② 바깥지름 10 mm(선 1.2 mm)",
         "고리에 1 kg을 매달면 약 7 mm 늘어남(처음 힘 5.49 N, 0.60 N/mm로 계산)"],
        "01판 받침 통 뒤쪽 띠의 스프링 자리와 고정 블록(구멍 3개), 배선표의 Vref",
        "길이 · 지름이 다르면 SPRING · ANCHOR_*를 고쳐 01판을 다시 뽑는다. 힘이 다르면 Vref를 다시 계산한다",
        frame=["spring"], az=35.0, el=40.0))
    out.append(("M5", "안 맞으면 잴 곳 ⑤ 01판(받침 통)", TEXT, cards))

    # ---- M6: plate 11 (bank sleeve, tower cover, groove cover)
    bx, by0, bz0 = P.BANK[0] / 2.0, P.BANK_Y0, zf
    by1, bz1 = by0 + P.BANK[1], zf + P.BANK[2]
    out.append(("M6", "안 맞으면 잴 곳 ⑥ 11판(배터리 틀)", TEXT, [
        C("bank", "보조배터리 (45 W)", ["bank"], [
            D((-bx, by1, bz1), (bx, by1, bz1), "① 70", off=(0, 9.0, 0)),
            D((bx, by0, bz1), (bx, by1, bz1), "② 109", off=(10.0, 0, 0)),
            D((-bx, by1, bz0), (-bx, by1, bz1), "③ 28", off=(-9.0, 0, 0))],
          ["① ② 가로 · 세로 70 × 109 mm(틀은 71 × 110 mm까지 받음)", "③ 두께 28 mm. 27.6 ~ 28.4 mm면 판스프링이 알맞게 누름"],
          "11판 배터리 틀(B6)", "B6만 고쳐 11판을 다시 만든다",
          ctx=["B6_bank_sleeve"], frame=["bank"], az=-50.0, el=30.0)]))
    return out


def steps():
    """(code, title, text, cards with t0 / t1 / kind / dims' t0 filled in, duration) for every section."""
    out = []
    for code, title, text, cards in sections():
        t = 0.0
        cs = []
        for c in cards:
            c = dict(c)
            c.setdefault("ctx", [])
            c.setdefault("pull", {})
            c.setdefault("frame", c["items"])
            c.setdefault("az", 35.0)
            c.setdefault("el", 25.0)
            c.setdefault("sweep", 24.0)
            c["kind"] = MEASURE
            dur = card_dur(c)
            c["t0"], c["t1"] = round(t, 3), round(t + dur, 3)
            c["dims"] = [dict(d, t0=round(t + dim_t0(k), 3)) for k, d in enumerate(c["dims"])]
            t += dur
            cs.append(c)
        out.append((code, title, text, cs, round(t, 3)))
    return out


def count():
    return sum(len(s[3]) for s in sections())
