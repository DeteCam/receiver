# 수신기 회로도 (KiCad)

마지막 수정 2026-12-22 밤(제조사 자료를 다시 보고 회로도 표의 글 세 곳을 고쳐 다시 내보냈다: 와고 정격에 UL 값을 더하고, Pico 3V3(OUT)의 300 mA를 "권장 300 mA 아래"로 적었다. 넷 목록 파일도 지금 회로도 파일에서 다시 뽑았다. 그에 앞서 전압 · 전류 숫자를 `power_budget.py`에 모으고, 와고를 작은 단자대 기호로 다시 그리고, 제목란을 한글로 바꾸고, 켤 때 시뮬레이션을 범위로 다시 셈했다). **설계값이며 실물로 잇고 확인한 것이 아니다.** [회로 설계](../회로_설계.md) 0절에 넣은 회로도, 3.3절의 전압 · 전류 표, 3.5절의 전원 시뮬레이션을 만드는 파일이다. 수신기는 기판을 만들지 않고 기성 모듈을 선으로 꽂아 잇는 장치라서 모듈 수준 회로도다(모듈 하나가 기호 하나). 핀 번호 · 핀 이름 · 선 이름은 [배선표](../배선표.md)와 같다.

| 파일 | 내용 |
|---|---|
| `detecam_receiver.kicad_pro` · `detecam_receiver.kicad_sch` | KiCad 7 프로젝트와 맨 위 장 |
| `power.kicad_sch` · `control.kicad_sch` · `radio.kicad_sch` | 전원 · 제어 · 무선 장 |
| `detecam_modules.kicad_sym` · `sym-lib-table` | 모듈 기호 라이브러리(18개)와 그 등록 |
| `detecam_title_block.kicad_wks` | 도면 틀과 한글 제목란(Noto Sans CJK KR 글꼴 지정). 프로젝트 파일이 이 파일을 가리킨다 |
| `build_schematic.py` | 위 파일을 모두 만드는 스크립트. 기호 · 자리 · 선 · 글이 다 여기 있다 |
| `power_budget.py` | 전압 · 전류 · 선 굵기 · 허용 전류 · 전력 예산 숫자를 한곳에 모은 파일. `python3 power_budget.py`로 표를 찍어 본다. 회로도 1 · 2장의 글씨와 표가 여기서 나온다 |
| `make_power_overview.py` | `../images/전원_한눈에_보기.png`를 그린다. `--tables`를 붙이면 회로 설계 3.3절의 표를 마크다운으로 찍는다(matplotlib 필요) |
| `check_netlist_against_wiring.py` | 넷 목록을 배선표에서 옮긴 기대 연결 표와 견준다 |
| `export_schematic.sh` | 다시 만들기 → PDF · 그림 · 넷 목록 내보내기 → 넷 대조를 한 번에 |
| `detecam_receiver.net` | `kicad-cli`로 뽑은 넷 목록(대조에 쓴 것) |
| `회로도.pdf` | 네 장을 한 파일로 |
| `simulation/switch_on_inrush.cir` | ngspice 넷리스트: 전원 스위치를 켤 때. 전류 한도가 있는 전원 모델이고, 가정한 값은 `.param` 줄에 있다 |
| `simulation/load_steps.cir` | ngspice 넷리스트: 켠 뒤 캡처만 → 모터 전류 계단 → 5 V 쪽 최대 부하 → 둘 다(이름을 `power_on_and_load.cir`에서 바꿈) |
| `simulation/en_pin_levels.cir` | ngspice 넷리스트: 펌웨어 전 EN 핀 전압 |
| `simulation/run_power_simulation.py` | 켤 때를 가정 세 묶음(순한 쪽 · 가운데 · 거친 쪽)으로 돌리고, 나머지 두 넷리스트를 돌린 뒤 `../images/전원_켤_때_*.png` · `전원_모터와_*.png`를 그린다 |

## 열기

KiCad 7 이상에서 파일 > 프로젝트 열기로 `detecam_receiver.kicad_pro`를 연다. 한글은 Noto Sans CJK KR 글꼴로 적었다(없으면 KiCad가 다른 글꼴로 바꿔 보여 준다).

## 고치고 다시 만들기

회로도 파일을 KiCad에서 손으로 고치지 않고 `build_schematic.py`를 고친 뒤 다시 만든다(손으로 고친 것은 다시 만들 때 지워진다).

```bash
sh export_schematic.sh          # kicad-cli 7, pdftoppm(poppler-utils), Noto Sans CJK 글꼴이 필요하다
```

- 표준 기호(전원 기호, 콘덴서, 스위치, 스텝 모터, 안테나)는 설치된 KiCad 라이브러리에서 복사한다. 라이브러리 자리가 `/usr/share/kicad/symbols`가 아니면 환경 변수 `KICAD7_SYMBOL_DIR`로 준다.
- 좌표 단위는 2.54 mm다. 다시 만들어도 파일이 같게 나오도록 UUID는 이름에서 만든다.
- 바꾼 것 없이 다시 만들면 회로도 파일(`*.kicad_sch` · `*.kicad_sym` · `*.kicad_pro`)과 그림(PNG)은 그대로 나오고, 넷 목록의 날짜 줄과 PDF 안의 만든 시각만 달라진다(2026-12-22에 다시 돌려 확인). 이 두 파일만 바뀌었으면 커밋하지 않는다(PDF는 약 6 MB다).
- 배선을 바꾸면 [배선표](../배선표.md)를 먼저 고치고, `check_netlist_against_wiring.py`의 표와 `build_schematic.py`를 같이 고친다. 대조 스크립트의 표는 생성 스크립트에서 가져오지 않고 배선표에서 따로 옮겨 적은 것이다.

## 넷 대조 결과 (2026-12-22)

선(가닥) 90개의 양 끝이 같은 넷, 핀 번호와 핀 이름 31쌍이 같음, 비워 둘 핀 36개가 비어 있음, 전압이 다른 넷 7개가 서로 떨어져 있음, 넷 묶음 73개가 모두 같음(다름 0개).

대조 표에 넣은 가정: 와고는 구멍이 모두 한 도체다. 벅의 입력−와 출력−, TMC2209 판의 GND 두 핀, Pico의 GND 핀들, CM4 보드의 GND, SP16T의 GND는 모듈 안에서 이어져 있다고 보았다(벅은 추정).

## 한계

- 전기 규칙 검사(ERC)는 돌리지 못했다(KiCad 7.0 명령줄에 없다). KiCad 창에서 검사 > 전기 규칙 검사로 돌릴 수 있다.
- 도면 제목란은 한글이다(`detecam_title_block.kicad_wks`). 핀 이름은 영어다: 판에 인쇄된 이름 그대로이고, KiCad 7은 핀 이름을 한글이 없는 기본 글꼴로 그린다.
- 핀 번호를 확인하지 못한 모듈(TMC2209 판, 벅, PD 트리거, ADXL345 판)은 배선표에도 데이터시트에도 판의 핀 번호가 없어 이름만 적고 장에 "받은 뒤 확인"이라고 썼다. MKS TMC2209 판은 배선표에 이름이 나오는 핀만 그렸다.
- 와고의 구멍 번호는 이 회로도에서 붙인 것이다(배선표 2.4절의 ① ② ③ 차례, 콘덴서 다리는 끝 구멍인 5번). 대조 스크립트는 한 와고의 구멍이 모두 한 넷인지만 본다.
- 전압 · 전류 숫자는 계산값 · 판매 표기 · 데이터시트 값 · 가정이고 잰 값이 아니다. 근거는 [회로 설계](../회로_설계.md) 3.3절에 있다.
- 전원에 PWR_FLAG 기호 둘(P2 · P3 위의 작은 마름모)이 있다. KiCad 창에서 ERC를 돌릴 때 "전원 핀을 모는 것이 없다"는 경고를 막으려는 것이고 실제 부품이 아니다.
- SP16T 무선 포트 이름(B1~B8 · R1~R4 · L1~L4)은 기판 위 자리다. 기판에 인쇄된 채널 번호와의 짝은 받은 뒤 확인한다.
- 시뮬레이션은 계산값이고 모듈 안쪽은 어림 모델이다. 가정한 값은 [회로 설계](../회로_설계.md) 3.5절의 표에 있다. `ngspice -b`로 바로 돌리면 결과 파일(`load_steps.txt` · `switch_on_inrush.txt`)이 그 폴더에 생기는데 저장소에 올리지 않는다.
