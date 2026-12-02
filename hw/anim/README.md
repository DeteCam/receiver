# 조립 영상 · 그림을 그리는 코드

`hw/조립_시뮬레이션.mp4` · `.gif`와 `hw/img/`의 그림을 만든 코드다(docs 구매 부품 목록은 2026-12-03부터 판매 페이지 사진을 쓴다). **설계값으로 그린 그림이며 실물 사진이나 측정이 아니다.**

| 파일 | 내용 |
|---|---|
| `make_video.py` | 조립 영상(2026-12-03 아침: 강압 보드를 귀 나사로, M.2 어댑터 꼬리 받침 · 피그테일 거치대 · 뚜껑 기둥 추가, 선반을 들고 U.FL을 꽂은 뒤 내려 닫는 순서, 점퍼 4개 길이 · ㄱ자 USB-C 전원선 반영. 그 전 12-03: 접착 없이 볼트 · 끼움으로 고정, 전원 15 V, 받침 앞면 AR 표식, SP16T 선반 · ㄱ자 점퍼 · 감쇠기 2 자리. 그 전 12-02: 기울인 지그재그 머리, 다듬은 외관, 받침 앞면 전원 스위치). 출력 부품은 `hw/cad/parts.py`에서 그대로 가져오고, 전자 부품 · 나사 · 선은 단순한 모양으로 그린다(와고 221-415는 실제 크기 30 × 18.6 × 8.4 mm로 2 × 2, 221-412는 받침 앞 띠 바닥). 단계 51개를 단계마다 mp4로 만든 뒤 잇는다. SP16T · SMA 커넥터 · 감쇠기 · ㄱ자 플러그는 `hw/cad/parts.py`의 자리 상수(판매 사진으로 잡은 치수)로 그린다. VTK로 그리고 PIL로 한글 자막을 넣는다 |
| `make_stills.py` | 조립된 모습 그림(`hw/img/수신기_외형_*.png`, 투명 배경판 포함) |
| `make_wiring.py` | 배선 그림(`hw/img/배선도.png`, 전원 스위치 · 와고 E 포함) |
| `model.py` | 머리(고리 · 날개 · 기둥 · 레일 · 상자 · 축 자리)의 기준 치수. `hw/cad/check.py`가 출력 부품을 이 값과 견준다 |
| `r3d.py` | 작은 3D 그리기 도구(`model.py`가 쓴다) |

```bash
pip install vtk pillow cadquery==2.8 trimesh matplotlib    # ffmpeg, xvfb, Noto Sans CJK 글꼴이 필요하다
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py test   # 단계마다 마지막 장면 한 장씩 out/test_*.png
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py all    # out/assembly.mp4 (1280 × 720, 30 fps)
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py C13    # 한 단계만
xvfb-run -a -s "-screen 0 1600x1200x24" python3 make_stills.py
python3 make_wiring.py
```

이미 만든 단계 파일(`out/sNN_*.mp4`)이 있으면 `all`은 그 단계를 건너뛰고 잇기만 한다. 다시 그리려면 그 파일을 지운다.
