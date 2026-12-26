# 조립 영상, 단계별 페이지, 시험 영상, 3D 조립 뷰어

> **이 문서로 알 수 있는 것**: 단계별 조립 페이지, 조립 영상, 책상 위 시험 영상, 3D 뷰어, 외형 그림이 어디에 있고 어떻게 다시 만드는지.
> **상태**: 2026-12-26 기준. 모양과 치수는 모두 설계값이며, 만든 수신기를 찍은 사진이 아닙니다.

수신기를 조립하는 차례를 그림으로 보여 주는 코드입니다. 출력 부품은 [CAD](../cad/README.md)에서 그대로 가져옵니다. 산 부품은 판매 페이지의 도면과 사진에 맞춰 그렸습니다. 조립하는 방법은 [조립 순서](../조립_순서.md)와 [벽에 걸기](../벽에_걸기.md)가 기준이고, 영상은 두 문서를 따릅니다.

## 만들어지는 것

| 결과 | 자리 | 만드는 파일 |
|---|---|---|
| 한 단계에 한 장인 조립 페이지. 움직이는 그림과 할 일이 함께 있습니다 | [`../assembly_steps/`](../assembly_steps/README.md) | `make_step_pages.py` |
| 한 번에 이어 보는 조립 영상(720p, 약 26분)과 짧은 gif | `../조립_시뮬레이션.mp4`, `.gif` | `make_assembly_video.py` |
| [첫 관문 시험](../../csi_capture/첫_관문_시험.md)을 따라 하는 영상(4분 21초) | `../첫_시험_AX210_두_단자.mp4` | `make_test_videos.py` |
| [SP16T 도착 시험](../SP16T_도착_시험.md)을 따라 하는 영상(4분 51초)과 놓는 자리 그림 | `../SP16T_도착_시험.mp4`, `../images/SP16T_시험_놓는_자리.jpg` | `make_test_videos.py` |
| 돌려 볼 수 있는 3D 뷰어 | `web_viewer/index.html` | `export_web_viewer_data.py` |
| 완성된 모습 그림 | `../images/수신기_외형_*.png` | `make_exterior_stills.py` |
| [필름 안테나 붙이는 방향](../images/필름_안테나_붙이는_방향.png) 그림 | `../images/필름_안테나_붙이는_방향.png` | `draw_film_directions.py` |
| 부품 앞면에 붙이는 사진 | `web_viewer/images/textures/` | `make_part_textures.py` |
| 어느 핀에 어느 선을 꽂는지 그린 그림 여섯 장 | `../images/꽂는_자리_*.jpg` | `make_connector_cards.py`(배선표의 표를 읽습니다) |

뷰어는 저장소를 내려받아 `web_viewer/index.html`을 브라우저로 엽니다. 3D 도구(three.js)를 인터넷에서 받으므로 연결이 필요합니다.

## 단계 이름

단계 이름과 차례는 문서와 같습니다. H1 ~ H4만 벽에 걸기의 단계이고, 나머지는 조립 순서의 단계입니다. 문서의 단계는 하나도 빠지지 않고 모두 나옵니다. 화면에 맞추느라 묶거나 나눈 단계와, 영상에만 있는 장면은 아래와 같습니다.

| 화면 제목 | 코드에서 | 뜻 |
|---|---|---|
| A1 · A2 | `A1+A2` | 문서의 두 단계를 한 화면에 묶음. C5 · C6과 G2 · G3도 같음 |
| C3 (1/2), C3 (2/2) | `C3a`, `C3b` | 문서의 한 단계를 둘이나 셋으로 나눔 |
| 부품 소개 ① ~ ⑥ | `P1` ~ `P6` | 부품을 하나씩 보여 줌 |
| 안 맞으면 잴 곳 ① ~ ⑥ | `M1` ~ `M6` | 조립하다 안 맞는 부품의 잴 자리와 CAD에 넣은 값 |
| 시작하기 전에 | `시작` | 문서 1절의 지킬 것 |
| 조립한 뒤에 개발할 때 | `랜선` | 창 덮개를 빼고 랜선을 꽂는 법(문서 1절) |

단계마다 조심할 것은 호박색 "꼭 지킬 것"에 따로 모아 보여 줍니다. 영상에서는 자막 바로 위에, 뷰어에서는 자막 바로 밑에 나옵니다. 자막에는 할 일만 적습니다.

## 다시 만들기

먼저 필요한 것을 설치합니다.

```bash
sudo apt install ffmpeg xvfb fonts-noto-cjk
pip install vtk pillow cadquery==2.8 trimesh matplotlib opencv-python
```

### 조립 영상

아래는 저장소 맨 위 폴더에서 실행합니다.

```bash
xvfb-run -a -s "-screen 0 1920x1080x24" \
  python3 hardware/assembly_visuals/make_assembly_video.py all
```

`all` 자리에 다른 낱말을 넣으면 일부만 그립니다.

| 낱말 | 하는 일 |
|---|---|
| `all` | 아직 없는 단계를 모두 그리고 이어 붙입니다 |
| `C3,C4` | 적은 단계만 다시 그립니다 |
| `join` | 그려 둔 조각을 720p 한 편으로 이어 붙입니다. `join1080`은 1080p로 잇습니다 |
| `snap:C7@7,C9@12` | 그 단계의 그 시각(초)을 그림으로 저장합니다 |
| `test` | 단계마다 마지막 장면을 그림으로 저장합니다 |

- 결과는 `out/`에 단계마다 조각 하나(`out/C9.mp4`)로 쌓입니다. 이 폴더는 깃에 올리지 않습니다.
- 중간에 멈추면 같은 명령을 다시 실행합니다. 다 그린 단계는 건너뜁니다.
- 한 단계만 고쳤으면 그 단계를 다시 그린 뒤 `join`을 실행합니다.
- 이어 붙인 영상은 95 MB를 넘지 않게 저절로 맞춥니다. GitHub는 100 MB가 넘는 파일을 받지 않습니다.
- 눈으로 확인한 다음 `조립_시뮬레이션.mp4`와 `.gif`를 `hardware/`로 복사합니다.

그래픽 카드가 없는 4코어 컴퓨터에서 전체를 그리는 데 두 시간쯤 걸립니다. 먼저 `snap`으로 확인하는 것이 빠릅니다.

### 단계별 페이지

조립 영상의 조각과 뷰어 자료를 먼저 만든 뒤에 돌립니다. 셋 다 같은 코드로 만들어야 그림과 글이 맞습니다.

```bash
python3 hardware/assembly_visuals/make_step_pages.py --pieces hardware/assembly_visuals/out
```

- 결과는 `hardware/assembly_steps/`에 단계마다 글 하나와 움직이는 그림(WebP) 하나로 쌓입니다. 전체에 7분쯤 걸립니다.
- 할 일은 [조립 순서](../조립_순서.md)와 자막에서, 나사와 부품의 수는 [조립 준비물](../조립_준비물.md)에서 가져옵니다. 페이지를 손으로 고치지 않습니다.
- `--only C9,D7d`는 그 단계만, `--only none`은 글만 다시 만듭니다.

### 시험 영상

```bash
xvfb-run -a -s "-screen 0 1920x1080x24" \
  python3 hardware/assembly_visuals/make_test_videos.py first all
```

- `first`는 첫 관문 시험, `switch`는 SP16T 도착 시험입니다. 그 뒤의 낱말은 조립 영상과 같습니다. 단계 이름은 `first_test_steps.py`와 `switch_test_steps.py`의 한국어 이름입니다. 예: `first snap:AX210@3,책@9`
- 결과는 `out/first_test/`와 `out/switch_test/`에 쌓입니다. 4코어 컴퓨터에서 두 편을 함께 그리면 한 시간 반쯤 걸립니다.
- `switch pictures`는 글에 넣는 놓는 자리 그림을 그립니다.
- **화면에 나오는 측정값은 예시입니다.** 진짜 프로그램을 흉내 낸 신호로 돌려 적어 둔 것입니다. 프로그램의 출력이 바뀌면 아래를 다시 돌립니다.

| 적는 파일 | 돌리는 프로그램 | 결과 |
|---|---|---|
| `record_test_screens.py` | `daemon/record_two_ports.py` | `first_test_screens.json` |
| `record_switch_screens.py` | `firmware/host/bench_test.py`, `daemon/measure_switch.py` | `switch_test_screens.json` |

### 3D 뷰어, 외형 그림, 부품 사진

```bash
xvfb-run -a python3 hardware/assembly_visuals/export_web_viewer_data.py
xvfb-run -a -s "-screen 0 1600x1200x24" \
  python3 hardware/assembly_visuals/make_exterior_stills.py
xvfb-run -a -s "-screen 0 1600x1200x24" \
  python3 hardware/assembly_visuals/draw_film_directions.py
python3 hardware/assembly_visuals/make_part_textures.py
```

첫 명령은 뷰어가 읽는 `web_viewer/assembly_data.js`를 만듭니다. 영상의 단계를 고쳤으면 이 파일도 함께 다시 만듭니다.

## 손이 들어가는지 재기

`check_hands.py`는 영상의 단계를 따라가며, 부품을 쥔 손가락과 손이 넣기 시작할 때부터 끝까지 다른 부품에 닿지 않는지 잽니다. 단계나 부품 모양을 고친 뒤에 돌립니다.

```bash
xvfb-run -a python3 hardware/assembly_visuals/check_hands.py 결과.json              # 모든 단계
xvfb-run -a python3 hardware/assembly_visuals/check_hands.py 결과.json 0 1 C7,E8    # 단계를 골라서
```

- `gap`은 손과 가장 가까운 부품 사이의 틈(mm)입니다. 0보다 작으면 손가락으로는 넣을 수 없습니다. 2보다 작으면 손이 큰 사람에게는 빠듯합니다.
- 손끝은 반지름 7 mm, 손가락은 8 mm, 주먹은 36 mm로 봅니다. 전선은 비켜 준다고 보고 따로 잽니다(`wires`).
- 마지막 5 mm는 손가락 하나나 막대 끝으로 눌러도 된다고 봅니다. 나사, 너트, 커넥터는 재지 않습니다.

## 무엇을 고치려면 어디를 보나

| 고칠 것 | 파일 |
|---|---|
| 단계의 제목, 자막, 움직임, 이름표 | `assembly_steps.py` |
| 단계마다 꼭 지킬 것 | `care_notes.py` |
| 화면이 보는 방향과 거리 | `assembly_views.py` |
| 부품 소개 카드, 잴 곳 카드 | `parts_intro_cards.py`, `measure_cards.py` |
| 선과 케이블이 지나는 길 | `scene_wires.py` |
| 스위치가 달린 보조배터리 케이블, 뚜껑을 닫기 전의 점퍼 | `power_cable.py`, `loose_jumpers.py` |
| 드라이버, 건전지, 실, 랜선처럼 조립을 돕는 물건 | `scene_props.py` |
| 필름을 붙일 때 책상에 눕힌 날개(A3, B1), 틀리게 붙인 모습 | `fin_table.py` |
| 산 부품의 모양 | `parts_boards.py`, `parts_power.py`, `parts_radio.py`, `parts_drive.py` |
| 부품과 나사를 놓는 자리 | `scene_build.py`, `scene_places.py` |
| 빛, 재질, 색 | `studio.py`, `scene_style.py` |
| 자막 상자, "꼭 지킬 것" 상자, 선 목록의 모양 | `assembly_overlay.py`, `assembly_cards.py` |
| 선을 한 가닥씩 크게 보여 주는 화면 | `wire_focus.py`, 켜는 단계는 `assembly_play.py`의 `WIRE_FOCUS` |
| 시험 영상의 단계, 자막, 움직임 | `first_test_steps.py`, `switch_test_steps.py` |
| 시험 영상의 책상 위 물건과 노트북 화면 | `desk_parts.py`, `desk_scene.py`, `desk_screens.py` |
| SP16T 시험에만 나오는 물건, 놓는 자리, 화면 | `switch_parts.py`, `switch_scene.py`, `switch_screens.py` |
| 뷰어와 단계별 페이지에 나오는 부품 설명 | `web_viewer_notes.py` |
| 단계별 페이지의 "손에 둘 것" | 부품은 `assembly_steps.py`의 `DESK`, 도구는 `make_step_pages.py`의 `TOOLS`와 `MORE_TOOLS` |
| 뷰어 화면의 재생, 빛, 카드, 이름표 | `web_viewer/viewer*.js` |

나머지 파일은 위 파일이 함께 쓰는 도구입니다.

- `assembly_play.py`, `desk_play.py`: 단계를 시간에 따라 움직입니다. 뒤의 것은 시험 영상에 씁니다.
- `assembly_tables.py`: 문서의 표를 읽습니다.
- `bought_parts.py`: 산 부품을 한데 모읍니다.
- `parts_common.py`, `scene_items.py`, `shapes.py`: 도형과 장면의 바탕입니다.
- `web_viewer_meshes.py`: 뷰어에 넣을 도형을 작게 묶습니다.

## 고칠 때 지킬 것

- **문서와 함께 고칩니다.** 단계 이름이나 차례가 바뀌면 조립 순서, `assembly_steps.py`, `web_viewer_notes.py`를 같이 고칩니다. 시험 영상도 같습니다. 첫 관문 시험은 `first_test_steps.py`, SP16T 도착 시험은 `switch_test_steps.py`와 함께 고칩니다.
- **"꼭 지킬 것"도 문서를 따릅니다.** 문서에 주의점을 더하거나 바꾸면 `care_notes.py`의 그 단계도 고칩니다. 한 줄은 60자, 한 단계는 다섯 줄까지이고, 넘으면 오류가 납니다. 글이 길어진 만큼 단계의 시간은 저절로 늘어납니다.
- **표의 칸 이름을 지킵니다.** 코드는 [조립 준비물](../조립_준비물.md)의 "번호" 표와 "쓰는 곳" 표, [배선표](../배선표.md)의 "소자" 표, [출력 안내](../cad/print/README.md)의 "판" 표를 읽습니다. 칸 이름이나 "쓰는 곳"의 글을 바꾸면 `assembly_tables.py`도 고칩니다.
- **출력 부품의 모양은 여기서 고치지 않습니다.** CAD를 고치면 다음에 그릴 때 저절로 바뀝니다.
- **선의 길은 제안입니다.** 어느 핀에서 어느 핀으로 가는지는 [배선표](../배선표.md)가 기준입니다. 실제 선은 휘는 대로 놓입니다.
- **부품 사진은 판매 페이지의 것입니다.** 산 부품을 직접 찍으면 `web_viewer/images/parts/`에 넣고 `make_part_textures.py`를 다시 돌립니다.
