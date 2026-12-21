# 조립 영상 · 그림을 그리는 코드

`hardware/조립_시뮬레이션.mp4` · `.gif`, 3D 조립 뷰어(`web_viewer/`)와 `hardware/images/`의 그림을 만든 코드다. **설계값으로 그린 그림이며 실물 사진이나 측정이 아니다.** 부품 소개 카드의 사진만 판매 페이지 사진이다(우리가 산 부품을 찍은 사진이 아님). 받으면 잴 것(M1~M6)의 치수선 숫자도 CAD에 넣은 설계값이다.

| 파일 | 내용 |
|---|---|
| `make_assembly_video.py` | 조립 영상. 출력 부품은 `hardware/cad/printed_parts.py`에서 그대로 가져오고, 전자 부품 · 나사 · 선은 단순한 모양으로 그린다. SP16T · SMA 커넥터 · 감쇠기 · ㄱ자 플러그 · 와고는 `printed_parts.py`의 자리 상수(문서 · 판매 사진으로 잡은 치수)로 그린다. 단계 77개(0, 부품 소개 P1~P6, 받으면 잴 것 M1~M6, [조립 순서](../조립_순서.md)의 A~H)를 단계마다 mp4로 만든 뒤 잇는다. VTK로 그리고 PIL로 한글 자막, 부품 카드와 치수선을 넣는다 |
| `parts_intro_cards.py` | 부품 소개(P1~P6)의 내용. 단계마다 카드 목록이고, 카드마다 보여 줄 부품, 용도 한 줄, 이름 · 수량(문서와 다를 때만), 흐리게 둘 주변 부품, 사진 번호, 나사를 너트에서 뽑아 보여 줄 길이, 카메라 방향을 적는다. 사진 번호를 파일 이름으로 바꾸는 표 `PHOTO`도 여기 있다 |
| `measure_cards.py` | 받으면 잴 것(M1~M6)의 내용(2026-12-16). 판을 뽑는 차례(08 · 03 · 04 · 02 · 01 · 11판)로 단계를 나누고, 카드마다 보여 줄 부품, 흐리게 둘 자리, 치수선(잴 두 점, 선을 그릴 자리, 선 옆 글), 잴 곳 · 영향 받는 판 · 다르면 할 일, 카메라 방향을 적는다. 숫자는 [`cad/README.md`](../cad/README.md) 8절 · 4절 · 5절과 [출력 판 목록](../cad/print/README.md)의 "뽑기 전에"에서 왔다 |
| `assembly_tables.py` | 장면의 부품마다 무엇인지(이름, 수량, 종류, 출력 판, 크기)를 [조립 순서](../조립_순서.md)의 표, [출력 판 목록](../cad/print/README.md), `web_viewer_notes.py`에서 모은다. `intro_cards()`가 카드 글(이름 · 수량 · 용도 · 출력 판 · 크기 · 사진 경로)을 만든다. 영상과 뷰어가 이 한 곳의 카드를 같이 쓴다 |
| `web_viewer/images/parts/` | 부품 카드의 판매 페이지 사진 36장. 이름은 `17_라즈베리파이_CM4.jpg`처럼 번호_부품이다 |
| `make_exterior_stills.py` | 조립된 모습 그림(`hardware/images/수신기_외형_*.png`): 정면, 비스듬히, 뒤, 숙임, 덮개 없이, 벽, 투명 배경 |
| `make_wiring_diagram.py` | 배선 그림(`hardware/images/배선도.png`) |
| `make_circuit_diagram.py` | 전체 회로 그림(`hardware/images/전체_회로도.png`): 전원 · 제어 · 무선을 한 장에. 선 이름 · 핀은 [배선표](../배선표.md), 무선 길은 [조립 순서](../조립_순서.md) 3절, 손실은 [안테나 부착과 배선](../안테나_부착과_배선.md) 6절에서 옮겼다. 설명은 [회로 설계](../회로_설계.md) |
| `export_web_viewer_data.py` | 조립 영상의 부품 377개 · 단계 77개 · 움직임 · 이름표 · 카드 109장(받으면 잴 것 15장, 치수선 45개)을 3D 조립 뷰어 자료(`web_viewer/assembly_data.js`)로 뽑는다. 장면과 움직임은 `make_assembly_video.py`를 그대로 돌려서 얻고, 설명은 `assembly_tables.py` · `web_viewer_notes.py`에서 가져온다. 설명이 없는 부품이나 모르는 움직임이 있으면 멈춘다 |
| `web_viewer_notes.py` | 뷰어에 넣는 전자 부품 · 선 설명(이름, 하는 일, 양 끝, 케이블 종류), 나사 조이는 정도, SD 카드 순서, 안테나 케이블 토막(D7 · D10)과 선반 들기 동작의 글 |
| `web_viewer/` | 3D 조립 뷰어. `index.html`을 브라우저로 연다(three.js r128을 CDN에서 받으므로 인터넷이 필요하다) |

```bash
pip install vtk pillow cadquery==2.8 trimesh matplotlib    # ffmpeg, xvfb, Noto Sans CJK 글꼴(fonts-noto-cjk)이 필요하다
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py test                  # 단계마다 마지막 장면 한 장씩: out/test_NN_코드.png (P1~P6 · M1~M6은 마지막 카드)
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py intro                 # 부품 소개 · 받으면 잴 것만, 카드마다 한 장씩: out/test_NN_P3_00.png ...
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py "snap:D7c@2.4,D11@5"  # 그 단계의 그 시각(초) 장면만: out/snap_NN_코드_시각.png
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py all                   # out/assembly.mp4 (1280 × 720, 30 fps)
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py C13                   # 한 단계만: out/sNN_C13.mp4
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_assembly_video.py G1,G2,G3              # 몇 단계만(쉼표로)
xvfb-run -a -s "-screen 0 1600x1200x24" python3 make_exterior_stills.py
python3 make_wiring_diagram.py
python3 make_circuit_diagram.py
python3 export_web_viewer_data.py                  # web_viewer/assembly_data.js (약 1분, 화면 없이 돈다)
ffmpeg -i out/s72_G1c.mp4 -i out/s73_G2.mp4 -i out/s74_G3.mp4 -filter_complex "[0:v]trim=1.5:9.5,setpts=PTS-STARTPTS[a];[1:v]trim=1.0:10.25,setpts=PTS-STARTPTS[b];[2:v]trim=1.0:7.0,setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1,fps=8,scale=560:315:flags=lanczos,split[s0][s1];[s0]palettegen=stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=4" -loop 0 ../조립_시뮬레이션.gif   # gif (G1c · G2 · G3 일부)
```

- 이미 만든 단계 파일(`out/sNN_*.mp4`)이 있으면 `all`은 그 단계를 건너뛰고 잇기만 한다. 다시 그리려면 그 파일을 지우거나 단계 이름을 적어 돌린다.
- 단계가 많아 한 번에 그리면 오래 걸린다. 단계 이름을 쉼표로 나눠 여러 개를 동시에 돌린 뒤 `all`로 이으면 빠르다.
- `snap:`은 부품 소개(P1~P6), 받으면 잴 것(M1~M6)과 조립 단계(A1~H2) 모두에 쓴다. 카드를 한 장씩 모두 보려면 `intro`를 쓴다.
- 단계를 더하거나 빼면 뒤 단계의 번호(`sNN`)와 진행 막대가 모두 바뀌므로, `out/`의 단계 파일을 모두 지우고 다시 그린다.
- `out/`은 저장소에 올리지 않는다(`.gitignore`). 다 이은 `out/assembly.mp4`를 `hardware/조립_시뮬레이션.mp4`로 복사하고, gif는 끄덕이기 · 덮개 씌우기 · 완성 장면만 잘라 만든다.

## 부품 소개 (P1~P6)

- 0 다음에 부품을 하나씩 보여 준다: P1 출력 부품(머리), P2 출력 부품(받침 · 벽), P3 산 부품(전자), P4 산 부품(무선), P5 산 부품(선 · 기타), P6 나사 · 너트. 카드마다 그 부품만 조립된 자리 그대로 그리고, 주변 부품은 흐리게(불투명도 0.16) 둔다. 나사는 너트에서 축 방향으로 뽑아 둘 다 보이게 한다.
- 카드 글은 `assembly_tables.intro_cards()`가 만든다. 이름 · 수량 · 출력 판은 문서 표에서 오고, 용도 한 줄과 문서와 다른 이름 · 수량만 `parts_intro_cards.py`에 적는다. 크기는 따로 적은 것 말고는 장면 모양에서 잰 설계값이다.
- 사진: `parts_intro_cards.py` 항목의 `photo=["p17"]`은 사진 번호다. `PHOTO`가 번호를 `web_viewer/images/parts/`의 파일 이름으로 바꾸고, 영상(`make_assembly_video.photo`)과 뷰어(`assembly_data.js`에 든 경로)가 같은 파일을 읽는다. 사진을 더하려면 파일을 넣고 `PHOTO`에 한 줄, 항목의 `photo`에 번호를 적은 뒤 영상의 P 단계와 `export_web_viewer_data.py`를 다시 돌린다. 출력 부품은 사진 대신 출력 판과 크기를 적는다.

## 받으면 잴 것 (M1~M6)

- 부품 소개 다음, A1 앞에 둔다. 사서 받은 부품 가운데 출력 판 모양을 정하는 곳을 그 판을 뽑는 차례로 보여 준다: M1 나사 · 너트(08판을 먼저 뽑아 맞춰 봄), M2 03판 전(CM4 높이, TMC2209, M.2 어댑터 · AX210, SP16T), M3 04판 전(윌킨슨 분배기), M4 02판 전(감속기, 모터, 볼 플런저), M5 01판 전(전원 스위치, 와고, 종이 표식, V홈 베어링 623VV, 인장 스프링), M6 11판 전(보조배터리). 카드 15장, 치수선 45개, 영상에서 약 1분 50초다.
- 카드마다 그 부품만 조립된 자리 그대로 그리고, 들어갈 자리(출력 부품)는 흐리게 둔다. 잴 곳에 분홍 치수선(양 끝 화살표, 짧은 선은 화살표를 바깥에)을 0.5초 간격으로 하나씩 긋고, 선 옆에 번호와 설계값(mm)을 적는다. 오른쪽 카드의 "잴 곳" 줄 번호가 선의 번호와 같고, 그 아래에 영향 받는 판과 다르면 할 일을 적는다. 카드 길이는 5.5초 + 선 하나에 0.6초다.
- 치수선의 점은 `build()`가 그린 부품 모양(`printed_parts.py`의 자리 상수)에서 잡으므로 상수가 바뀌면 선도 따라 움직인다. 선 옆 숫자와 카드 글은 `measure_cards.py`에 적은 것이라, [`cad/README.md`](../cad/README.md) 8절의 설계값을 고치면 이 파일도 같이 고친다.

## 3D 조립 뷰어 (`web_viewer/`)

- 왼쪽은 3D 장면, 오른쪽은 이 단계의 동작 · 준비물 · 부품 사전 · 단계 목록이다. 끌어서 돌리고 휠로 확대한다. 키: ← → 단계, 스페이스 재생. 보던 단계는 주소(`#D7c`)와 브라우저에 남아 다시 열면 그 단계로 간다.
- **자세히**를 켜면 나사 · 너트 · 선마다 카메라가 가까이 가서 천천히 보여 주고, 그 앞을 가리는 부품은 잠시 흐리게 한다. 끄면 영상과 같은 빠르기다.
- 동작 397개: 나사는 "N5 나사 2/3 · M3 × 10 나일론 둥근머리 · 2~3바퀴만 넣어 둡니다"처럼 몇 번째인지와 조이는 정도를, 선은 "D6 · Pico 핀 10 (GP7) → SP16T CTRL6"처럼 양 끝을 적는다. A1에서는 출력 판을 누르면 그 판의 부품이 조립된 자리에서 빛난다.
- P1~P6: 영상처럼 부품은 왼쪽, 카드(종류, 이름, 수량, 용도, 출력 판 · 크기, 판매 페이지 사진)는 오른쪽에 둔다. 좁은 화면(휴대폰)에서는 카드가 아래로 가고 부품은 그 위에 보인다. "이 단계" 탭에서 카드를 누르면 그 카드로 간다. 자세히를 켜면 카드마다 4초 이상 머문다.
- M1~M6: 영상처럼 부품과 치수선은 왼쪽, 카드(잴 곳 · 영향 받는 판 · 다르면)는 오른쪽에 둔다. 치수선은 3D 점을 화면에 옮겨 그 위에 그리므로(SVG) 장면을 돌려도 따라온다. 선 옆 글은 카드 밑으로 들어가지 않는다. 자세히를 켜면 카드마다 4초 + 선 하나에 2초 머문다. "이 단계" 탭에는 부품마다 영향 받는 판과 잴 곳 수가 있다.
- D7 · D10(등뼈 배선): 안테나 케이블이 세 토막으로 자란다(필름 → 판 뒤 묶음 구멍 → 뚜껑 묶음 구멍 → SP16T 포트). 포트 이름표(B1~B8, R1~R4, L1~L4)는 그 포트가 카메라 쪽을 볼 때만 보이고, 꽂은 가닥은 체크 목록으로 하나씩 쌓인다.
- D7 ②에서 선반을 들어 올리고 D11 · D12에서 뚜껑과 함께 내리는 동안, 상자에서 선반으로 올라온 제어선 · 전원선과 점퍼 J1 · J4는 꽂힌 끝이 따라 움직여 늘어난다. D11에서는 상자를 반투명하게 그린다.
- 부품 사전에는 화면에만 있는 안내 표시(등뼈, 묶음 구멍, 묶음이 내려가는 길)를 넣지 않는다.

## 뷰어 자료 다시 만들기 (`web_viewer/assembly_data.js`)

- `make_assembly_video.py`의 단계 · 부품 · 이름표나 `parts_intro_cards.py` · `measure_cards.py` · 문서의 표를 고치면 `python3 export_web_viewer_data.py`를 다시 돌려 `web_viewer/assembly_data.js`를 같이 올린다. 영상과 뷰어가 같은 장면을 쓰므로 둘이 어긋나지 않게 한다.
- `export_web_viewer_data.py`는 `make_assembly_video.py`의 단계를 그대로 돌려(`apply`) 부품마다 보임 · 불투명도 · 자라난 길이 · 위치 · 돌림 · 늘어남을 1/24초마다 재고, 곧게 이어지는 구간은 빼서 넣는다. 이름표의 점(`("pt", 선, 번호)`, `("on", 부품, 자리)`)도 이때 3D 위치로 바꾸고, 움직이는 점은 시간에 따라 넣는다. 손으로 옮겨 적는 값은 없다.
- 새 움직임(op)을 `make_assembly_video.py`에 더하면 `export_web_viewer_data.py`의 `actions()`에도 더한다(모르는 op이면 멈춘다). 케이블을 새 토막(`grow_seg`)으로 나누면 그 글을 `web_viewer_notes.SEG_TEXT`에 더한다(없으면 멈춘다).
- `assembly_data.js`는 약 2.6 MB다: 모양 1.4 MB(base64로 1.9 MB), 움직임 약 0.30 MB, 부품 목록 · 설명 약 0.2 MB, 카드 · 동작 · 이름표 글 약 0.12 MB.
