# 수신기 회로도 (KiCad)

> **이 문서로 알 수 있는 것**: 회로도 파일이 각각 무엇인지, 어떻게 열고, 어떻게 고쳐서 다시 만드는지.
> **상태**: 2026-12-24 기준 설계값입니다. 실물로 잇고 확인한 회로도가 아닙니다.

수신기는 기판을 새로 만들지 않고 기성 모듈을 선으로 잇는 장치입니다. 그래서 회로도에도 모듈 하나를 기호 하나로 그렸습니다. 회로가 이렇게 생긴 이유는 [회로 설계](../회로_설계.md)에, 핀과 선의 전체 목록은 [배선표](../배선표.md)에 있습니다.

## 그림으로 보기

KiCad가 없으면 [회로도.pdf](회로도.pdf)를 보면 됩니다. A3 네 쪽이고, 같은 그림이 PNG로도 있습니다.

| 쪽 | 내용 | PNG |
|---|---|---|
| 1 | 모든 모듈과 선을 이은 전체 회로 | [회로도_0_전체](../images/회로도_0_전체.png) |
| 2 | 전원 | [회로도_1_전원](../images/회로도_1_전원.png) |
| 3 | 제어 | [회로도_2_제어](../images/회로도_2_제어.png) |
| 4 | 무선 | [회로도_3_무선](../images/회로도_3_무선.png) |

처음 보는 사람에게는 [배선 한눈에 보기](../images/배선_한눈에_보기.png)가 더 쉽습니다. 모듈이 받침과 머리 가운데 어디에 있고 어떤 선으로 이어지는지 보여 줍니다.

## KiCad로 열기

KiCad 7.0.11로 만들었습니다. 같은 회로를 프로젝트 두 개에 그렸습니다.

| 여는 파일 | 보이는 것 |
|---|---|
| `detecam_receiver.kicad_pro` | 전체 회로 한 장 |
| `detecam_receiver_by_function.kicad_pro` | 첫 장은 차례입니다. 차례에 있는 상자를 두 번 누르면 전원, 제어, 무선 장이 열립니다 |

프로젝트가 둘인 이유는 부품 번호입니다. 한 프로젝트 안에서는 부품 번호가 겹칠 수 없어서, 같은 부품을 전체 장과 기능별 장에 함께 그릴 수 없습니다.

한글은 Noto Sans CJK KR 글꼴로 적었습니다. 이 글꼴이 없으면 KiCad가 다른 글꼴로 바꿔 보여 줍니다.

## 나머지 파일

| 파일 | 내용 |
|---|---|
| `power.kicad_sch`, `control.kicad_sch`, `radio.kicad_sch` | 기능별 프로젝트의 전원, 제어, 무선 장 |
| `detecam_modules.kicad_sym`, `sym-lib-table` | 모듈 기호 모음과 그 등록 파일 |
| `detecam_title_block.kicad_wks` | 도면 틀과 제목란 |
| `detecam_receiver.net`, `detecam_receiver_by_function.net` | 프로젝트마다 뽑은 연결 목록(넷리스트) |
| `build_schematic.py`, `generator/` | 회로도 파일을 만드는 코드 |
| `power_budget.py` | 전압, 전류, 선 굵기, 모터 기준 전압을 모은 곳. 회로도, 그림, 시뮬레이션이 여기서 읽습니다 |
| `figure_style.py` | 그림 스크립트가 함께 쓰는 색과 글꼴 |
| `simulation/` | 전원 시뮬레이션의 ngspice 회로 네 개와 실행 스크립트. 회로마다 무엇을 계산하는지는 파일 첫머리에 있습니다 |

## 고치고 다시 만들기

**KiCad 창에서 고치지 않습니다.** 회로도 파일은 스크립트가 만들기 때문에, 창에서 고친 것은 다음에 만들 때 지워집니다. 아래 파일을 고칩니다.

| 바꿀 것 | 고칠 파일 |
|---|---|
| 전압, 전류, 선 굵기, 모터 라벨 전류와 Vref | `power_budget.py` |
| 모듈 기호와 핀 | `generator/symbol_library.py` |
| 전체 회로 한 장 | `generator/whole_circuit_sheet.py` |
| 전원, 제어, 무선 장 | `generator/`의 `power_sheet.py`, `control_sheet.py`, `radio_sheet.py` |
| 도면 날짜와 판 번호 | `generator/sheet_tools.py` |
| 배선 한눈에 보기 그림 | `make_wiring_overview.py` |

그다음 이 명령 하나로 모두 다시 만듭니다.

```bash
sh export_schematic.sh
```

1. `build_schematic.py`가 두 프로젝트의 회로도 파일을 만듭니다.
2. 프로젝트마다 넷리스트를 뽑습니다. 어느 핀끼리 이어졌는지 적은 목록입니다.
3. `merge_schematic_pdf.py`가 PDF를 합치고 용량을 8 MB에서 1 MB로 줄입니다. 쪽마다 PNG도 만듭니다.
4. `check_netlist_against_wiring.py`가 두 넷리스트를 배선표와 비교합니다. 다른 곳이 있으면 오류로 끝납니다.

필요한 것은 pypdf를 설치한 python3, kicad-cli 7, poppler-utils, Noto Sans CJK KR 글꼴입니다. KiCad 기본 기호가 `/usr/share/kicad/symbols`에 없으면 환경 변수 `KICAD7_SYMBOL_DIR`로 폴더를 알려 줍니다.

고친 것 없이 다시 만들면 넷리스트 두 개의 날짜 줄만 달라집니다. 이때는 커밋하지 않습니다.

배선을 바꿀 때는 배선표를 먼저 고칩니다. 그다음 `check_netlist_against_wiring.py`의 목록, 전체 회로 장, 기능별 장을 모두 고칩니다. 이 목록은 회로도를 그리는 코드와 따로 적은 것입니다. 그래서 회로도를 잘못 그리면 비교에서 드러납니다.

### 전원 계산과 그림

아래 명령은 따로 돌립니다. 그림에는 matplotlib과 numpy가, 시뮬레이션에는 ngspice가 더 필요합니다.

| 명령 | 결과 |
|---|---|
| `python3 power_budget.py` | 전류, 전압 강하, 여유를 화면에 보여 줍니다 |
| `python3 make_power_overview.py` | `전원_한눈에_보기.png` |
| `python3 make_power_overview.py --tables` | 회로 설계 문서에 넣는 표 |
| `python3 make_wiring_overview.py` | `배선_한눈에_보기.png` |
| `python3 simulation/run_power_simulation.py` | 전원을 켤 때와 부하가 바뀔 때의 전압 · 전류 그림 |

지금 계산은 모터 라벨 1.3 A 기준입니다. 모터 전류의 최대는 Vref를 상한 0.51 V까지 올렸을 때의 값입니다. 받은 모터의 라벨이 1.5 A이면 `power_budget.py`의 `MOTOR_LABEL_A`를 1.5로 바꿉니다. 그리고 `export_schematic.sh`와 위 표의 명령을 모두 다시 돌립니다.

## 그리는 규칙

공개된 지침 네 개를 2026-12-22에 읽고 정했습니다. [Lathrop의 글](https://electrical.codidact.com/q/278601), [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics), [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics), [KiCad 7 설명서](https://docs.kicad.org/7.0/en/eeschema/eeschema.html)입니다.

- 왼쪽에서 오른쪽으로 읽습니다. 전체 회로의 제어 부분만 반대 방향입니다.
- 높은 전압은 위에, GND는 아래에 둡니다.
- 글은 가로로 쓰고, 부품마다 번호와 값을 적습니다.
- 선이 갈라지는 곳은 T 모양으로 그리고 점을 찍습니다. 점이 없으면 이어지지 않은 것입니다.
- 선을 교차시키지 않습니다. 멀리 가는 전원은 선 대신 전원 기호로 잇습니다.
- 핀은 기능별로 모읍니다. 와고 단자와 전체 회로의 Pico H는 꽂을 자리를 세기 쉽게 실물 순서로 그립니다. 이 예외는 우리가 정했습니다.
- 전체 회로를 먼저 보이고, 기능별 장을 뒤에 둡니다.
- 계산값과 주의할 점을 장 안에 적습니다.

## 한계

- 전기 규칙 검사(ERC)를 아직 돌리지 않았습니다. KiCad 7 명령줄에는 이 기능이 없어서, KiCad 창에서 두 프로젝트를 따로 열어 돌려야 합니다.
- 넷리스트 비교는 배선만 봅니다. 장에 적은 글과 숫자가 맞는지는 사람이 확인합니다.
- PD 트리거, 벅, TMC2209, ADXL345는 핀 번호를 확인할 자료가 없어 핀 이름만 적었습니다. 부품을 받은 뒤 확인합니다.
- 와고의 구멍 번호는 회로도에서 붙인 것입니다.
- SP16T 포트 이름(B1 ~ L4)은 기판 위 자리입니다. 스위치 채널 번호와의 짝은 부품을 받은 뒤 확인합니다.
- 전원선 위의 작은 마름모(PWR_FLAG)는 부품이 아닙니다. ERC의 거짓 경고를 막는 표시입니다.
- 전압과 전류는 계산값입니다. 시뮬레이션은 모듈 안쪽을 단순한 모형으로 바꿔 계산했습니다.
- PDF에서 한글은 검색되지 않습니다. KiCad 7이 한글을 글자가 아닌 도형으로 내보냅니다.
