# 수신기 회로도 (KiCad)

마지막 수정 2026-12-22(같은 회로를 두 가지로 다시 그렸다. 모든 모듈과 선이 한 장에 이어진 전체 회로도와, 전원 · 제어 · 무선으로 나눈 기능별 세 장이다. KiCad 프로젝트와 넷 목록이 둘씩이 됐고, `회로도.pdf`는 1쪽이 전체 회로도, 2~4쪽이 기능별 장이다. 제목란의 판은 3이다. 배선과 숫자는 바뀌지 않았고 그림 표현만 바뀌었다. "그리는 규칙과 근거" 절을 더했다). 그 앞의 수정은 2026-12-22 밤(제조사 자료를 다시 보고 회로도 표의 글 세 곳을 고쳐 다시 내보냈다: 와고 정격에 UL 값을 더하고, Pico 3V3(OUT)의 300 mA를 "권장 300 mA 아래"로 적었다. 넷 목록 파일도 지금 회로도 파일에서 다시 뽑았다. 그에 앞서 전압 · 전류 숫자를 `power_budget.py`에 모으고, 와고를 작은 단자대 기호로 다시 그리고, 제목란을 한글로 바꾸고, 켤 때 시뮬레이션을 범위로 다시 셈했다). **설계값이며 실물로 잇고 확인한 것이 아니다.** [회로 설계](../회로_설계.md) 0절에 넣은 회로도, 3.3절의 전압 · 전류 표, 3.5절의 전원 시뮬레이션을 만드는 파일이다. 수신기는 기판을 만들지 않고 기성 모듈을 선으로 꽂아 잇는 장치라서 모듈 수준 회로도다(모듈 안쪽 회로는 그리지 않는다). 핀 번호 · 핀 이름 · 선 이름은 [배선표](../배선표.md)와 같다.

## 구성

같은 회로를 두 가지로 그렸고, KiCad 프로젝트가 둘이다.

| 회로도 | KiCad 프로젝트 | 장 | 쓰임 |
|---|---|---|---|
| 전체 회로도 | `detecam_receiver` | 한 장(A3) | 모든 모듈과 선이 한 장에 이어져 있다. 모듈 하나가 기호 하나다. 무엇이 무엇에 이어지는지 한눈에 본다 |
| 기능별 세 장 | `detecam_receiver_by_function` | 차례 장(A4)과 전원 · 제어 · 무선 장(각 A3) | 기능 하나를 크게 그리고, 표(전력 예산, 선마다의 전류, 정격 확인, 신호 전압)와 주의 글을 실었다 |

- **전체 회로도의 배치.** 위 띠가 전원이고, 왼쪽 보조배터리에서 오른쪽으로 읽는다. 가운데가 무선이다. 안테나에서 SP16T, 감쇠기와 윌킨슨, AX210, M.2 어댑터를 거쳐 CM4 보드로 간다. 아래가 제어다. CM4 보드의 USB에서 Pico H로 가고, Pico H에서 SP16T 제어선, TMC2209와 모터, ADXL345로 간다.
- **기능별 세 장의 모듈 나누기.** 여러 곳에 그려야 하는 모듈은 기호 하나를 여러 단위로 나눠 한 조각씩 그렸다. TMC2209(A4)는 전원 장과 제어 장에, CM4 보드(A6)와 SP16T(A7)는 세 장 모두에 한 조각씩 있다. Pico H(A3)는 제어 장에만 있고 기호 하나다(마이크로 USB 단자가 기호의 왼쪽 위에 있다). KiCad는 조각마다 참조 번호 뒤에 글자를 붙여 보여 준다(A6A · A6B · A6C).
- **프로젝트가 둘인 까닭.** KiCad에서는 한 프로젝트 안에서 참조 번호가 겹칠 수 없다. KiCad 7 설명서에 "Reference designators must be unique"라고 적혀 있다([회로도 편집기 설명서](https://docs.kicad.org/7.0/en/eeschema/eeschema.html), 2026-12-22 읽음). 같은 부품(예: A3 Pico H)을 전체 회로도에 한 번, 기능별 장에 또 한 번 그리면 한 프로젝트에 A3이 둘이 된다. 그래서 두 그림을 한 프로젝트에 넣지 않고 프로젝트를 둘로 나눴다.
- **두 그림이 같은 회로인지.** 넷 목록을 프로젝트마다 하나씩 뽑아, 배선표에서 옮긴 같은 기대 표와 각각 견준다. 둘 다 맞아야 한다(아래 "넷 대조 결과").

## 파일

| 파일 | 내용 |
|---|---|
| `detecam_receiver.kicad_pro` · `detecam_receiver.kicad_sch` | 전체 회로도의 KiCad 7 프로젝트와 그 한 장(A3) |
| `detecam_receiver_by_function.kicad_pro` · `detecam_receiver_by_function.kicad_sch` | 기능별 세 장의 KiCad 7 프로젝트와 차례 장(A4). 차례 장의 상자 셋이 아래 세 장으로 들어가는 문이다 |
| `power.kicad_sch` · `control.kicad_sch` · `radio.kicad_sch` | 기능별 프로젝트의 전원 · 제어 · 무선 장(각 A3) |
| `detecam_modules.kicad_sym` · `sym-lib-table` | 모듈 기호 라이브러리와 그 등록. 두 프로젝트가 같이 쓴다. 기능별 장에 쓰는 기호와 전체 회로도에만 쓰는 기호(이름 끝이 `_one_sheet`)가 같이 들어 있다 |
| `detecam_title_block.kicad_wks` | 도면 틀과 한글 제목란(Noto Sans CJK KR 글꼴 지정). 두 프로젝트 파일이 모두 이 파일을 가리킨다 |
| `build_schematic.py` | 위 파일을 모두 만드는 스크립트. 기호 · 자리 · 선 · 글이 다 여기 있다 |
| `power_budget.py` | 전압 · 전류 · 선 굵기 · 허용 전류 · 전력 예산 숫자를 한곳에 모은 파일. `python3 power_budget.py`로 표를 찍어 본다. 전체 회로도와 전원 · 제어 장의 전압 · 전류 글씨와 표가 여기서 나온다 |
| `make_power_overview.py` | `../images/전원_한눈에_보기.png`를 그린다. `--tables`를 붙이면 회로 설계 3.3절의 표를 마크다운으로 찍는다(matplotlib 필요) |
| `check_netlist_against_wiring.py` | 넷 목록 하나를 배선표에서 옮긴 기대 연결 표와 견준다. 넷 목록 둘을 각각 견준다 |
| `export_schematic.sh` | 다시 만들기, 넷 목록 둘 · PDF · 그림 넷 내보내기, 넷 대조 둘을 한 번에 한다 |
| `detecam_receiver.net` | `kicad-cli`로 뽑은 전체 회로도의 넷 목록(대조에 쓴 것) |
| `detecam_receiver_by_function.net` | `kicad-cli`로 뽑은 기능별 세 장의 넷 목록(대조에 쓴 것) |
| `회로도.pdf` | 인쇄용 4쪽(모두 A3). 1쪽이 전체 회로도, 2~4쪽이 전원 · 제어 · 무선 장이다 |
| `simulation/switch_on_inrush.cir` | ngspice 넷리스트: 전원 스위치를 켤 때. 전류 한도가 있는 전원 모델이고, 가정한 값은 `.param` 줄에 있다 |
| `simulation/load_steps.cir` | ngspice 넷리스트: 켠 뒤 캡처만 → 모터 전류 계단 → 5 V 쪽 최대 부하 → 둘 다(이름을 `power_on_and_load.cir`에서 바꿈) |
| `simulation/en_pin_levels.cir` | ngspice 넷리스트: 펌웨어 전 EN 핀 전압 |
| `simulation/run_power_simulation.py` | 켤 때를 가정 세 묶음(순한 쪽 · 가운데 · 거친 쪽)으로 돌리고, 나머지 두 넷리스트를 돌린 뒤 `../images/전원_켤_때_*.png` · `전원_모터와_*.png`를 그린다 |

## 열기

KiCad 7 이상에서 파일 > 프로젝트 열기로 아래 둘 가운데 하나를 고른 뒤 회로도 편집기를 연다.

| 여는 파일 | 보이는 것 |
|---|---|
| `detecam_receiver.kicad_pro` | 전체 회로도 한 장 |
| `detecam_receiver_by_function.kicad_pro` | 차례 장. 전원 · 제어 · 무선 상자를 두 번 누르면 그 장으로 들어간다 |

한글은 Noto Sans CJK KR 글꼴로 적었다(없으면 KiCad가 다른 글꼴로 바꿔 보여 준다). KiCad가 없으면 `회로도.pdf`나 아래 표의 그림을 본다.

## `회로도.pdf`의 쪽 구성

| 쪽 | 내용 | 나온 파일 | 종이 | 같은 그림(`hardware/images/`) |
|---|---|---|---|---|
| 1 | 전체 회로도(모든 모듈과 선이 한 장) | `detecam_receiver.kicad_sch` | A3 | [`회로도_0_전체.png`](../images/회로도_0_전체.png) |
| 2 | 전원 장 | `power.kicad_sch` | A3 | [`회로도_1_전원.png`](../images/회로도_1_전원.png) |
| 3 | 제어 장 | `control.kicad_sch` | A3 | [`회로도_2_제어.png`](../images/회로도_2_제어.png) |
| 4 | 무선 장 | `radio.kicad_sch` | A3 | [`회로도_3_무선.png`](../images/회로도_3_무선.png) |

기능별 프로젝트의 차례 장은 PDF에 넣지 않는다. 그림은 PDF의 쪽을 200 dpi로 뽑은 것이다. 그림 이름의 번호(0~3)는 PDF의 쪽 번호(1~4)보다 하나씩 작다. 기능별 세 장은 서로를 번호 없이 전원 장 · 제어 장 · 무선 장이라고 부른다. 제목란의 "장: 2/4" · "3/4" · "4/4"는 `회로도.pdf`의 쪽 번호와 같다(전체 회로도가 "1/4").

## 고치고 다시 만들기

회로도 파일을 KiCad에서 손으로 고치지 않고 `build_schematic.py`를 고친 뒤 다시 만든다(손으로 고친 것은 다시 만들 때 지워진다). 같은 회로를 두 번 그렸으므로 배선을 바꿀 때는 전체 회로도와 기능별 장을 같이 고친다.

```bash
sh export_schematic.sh          # kicad-cli 7, poppler-utils(pdftoppm · pdfseparate · pdfunite), Noto Sans CJK 글꼴이 필요하다
```

스크립트는 아래 일을 차례로 한다.

1. `build_schematic.py`로 두 프로젝트의 파일을 모두 다시 만든다.
2. 넷 목록 둘(`detecam_receiver.net` · `detecam_receiver_by_function.net`)을 뽑는다. kicad-cli는 넷 목록의 `source` 줄에 회로도 파일의 전체 경로를 적으므로, 스크립트가 그 줄에 파일 이름만 남긴다(만든 컴퓨터의 폴더 이름이 저장소에 들어가지 않게).
3. PDF 둘을 임시 폴더에 내보낸다. 전체 회로도는 1쪽이고, 기능별 프로젝트는 차례 장까지 4쪽이다. 기능별 PDF의 2~4쪽을 떼어 전체 회로도 뒤에 붙여 `회로도.pdf`(4쪽)를 만든다. 임시 폴더는 스크립트가 끝날 때 지운다.
4. `회로도.pdf`의 쪽마다 그림 하나를 `../images/`에 만든다.
5. 넷 목록 둘을 각각 배선표와 대조한다. 한쪽이 달라도 다른 쪽까지 견주고, 하나라도 다르면 스크립트가 0이 아닌 값으로 끝난다.

- 표준 기호(전원 기호, 콘덴서, 스위치, 스텝 모터, 안테나)는 설치된 KiCad 라이브러리에서 복사한다. 라이브러리 자리가 `/usr/share/kicad/symbols`가 아니면 환경 변수 `KICAD7_SYMBOL_DIR`로 준다.
- 좌표 단위는 2.54 mm다. 다시 만들어도 파일이 같게 나오도록 UUID는 이름에서 만든다.
- 바꾼 것 없이 다시 만들면 회로도 파일(`*.kicad_sch` · `*.kicad_sym` · `*.kicad_pro`)과 그림(PNG)은 그대로 나오고, 넷 목록 둘의 날짜 줄과 `회로도.pdf` 맨 끝의 문서 ID만 달라진다(2026-12-22에 두 번 돌려 확인). 이 세 파일만 바뀌었으면 커밋하지 않는다(PDF는 7 MB가 넘는다).
- 배선을 바꾸면 [배선표](../배선표.md)를 먼저 고치고, `check_netlist_against_wiring.py`의 표와 `build_schematic.py`를 같이 고친다. 대조 스크립트의 표는 생성 스크립트에서 가져오지 않고 배선표에서 따로 옮겨 적은 것이다.

## 넷 대조 결과 (2026-12-22)

넷 목록 둘을 각각 같은 기대 표와 견줬고, 둘 다 배선표와 맞았다. 아래는 `check_netlist_against_wiring.py`가 찍은 대조 결과다.

| 대조 항목 | `detecam_receiver.net`(전체 회로도) | `detecam_receiver_by_function.net`(기능별 세 장) |
|---|---|---|
| 선(가닥) 끝 대조 | 맞음 90개, 다름 0개 | 맞음 90개, 다름 0개 |
| 핀 번호와 핀 이름 대조 | 맞음 31개, 다름 0개 | 맞음 31개, 다름 0개 |
| 비워 둘 핀 | 비어 있음 36개, 이어져 있음 0개 | 비어 있음 36개, 이어져 있음 0개 |
| 전압이 다른 넷 7개가 서로 떨어져 있음 | 예 | 예 |
| 넷 묶음 대조 | 배선표에서 만든 묶음 73개, 회로도 넷 73개, 같은 것 73개 | 배선표에서 만든 묶음 73개, 회로도 넷 73개, 같은 것 73개 |
| 결과 | 회로도와 배선표가 맞는다 | 회로도와 배선표가 맞는다 |

두 넷 목록에는 같은 부품 58개가 들어 있다(센 값).

대조 표에 넣은 가정: 와고는 구멍이 모두 한 도체다. 벅의 입력−와 출력−, TMC2209 판의 GND 두 핀, Pico의 GND 핀들, CM4 보드의 GND, SP16T의 GND는 모듈 안에서 이어져 있다고 보았다(벅은 추정).

## 그리는 규칙과 근거

회로도를 다시 그릴 때 아래 여덟 가지를 따랐다. 근거로 든 글은 모두 2026-12-22에 읽었고, 따옴표 안의 영어는 그 글에 그대로 있는 말이다. 읽은 글의 목록은 이 절 끝에 있다.

1. **전원과 신호는 왼쪽에서 오른쪽으로 흐르게 그린다.** 전원은 왼쪽 보조배터리에서 오른쪽으로, 무선은 왼쪽 안테나에서 오른쪽 AX210으로 읽는다. 전체 회로도의 제어 띠만 오른쪽에서 왼쪽으로 읽는다. 제어는 오른쪽의 CM4 보드에서 Pico H를 거쳐 왼쪽의 스위치와 모터 쪽으로 되돌아가기 때문이다. 기능별 장에서는 제어 장도 왼쪽(CM4 보드의 USB)에서 오른쪽으로 읽고, 무선 장은 왼쪽 안테나에서 AX210을 거쳐 오른쪽 끝의 CM4 보드까지 읽는다.
   - 근거(2026-12-22 읽음): [Lathrop](https://electrical.codidact.com/q/278601)은 "put higher voltages towards the top, lower voltages towards the bottom, and logical flow left to right"라고 적었다. [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics)에는 "Signals flow from left to right"가 있다. [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics)도 들어오는 신호를 왼쪽에, 나가는 신호를 오른쪽에 두라고 한다.
2. **높은 전압은 위에, 접지는 아래에 둔다.** 전원 띠의 위 가로선이 +(15 V, 벅 뒤로는 5 V)이고 아래 가로선이 GND다. +15V · +5V · +3V3 기호는 위를 향하고 GND 기호는 아래를 향한다.
   - 근거(2026-12-22 읽음): 1번에 옮긴 [Lathrop](https://electrical.codidact.com/q/278601)의 문장이 이 규칙도 말한다. [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics)은 양(+) 전원선을 위에, 접지선을 아래에 두라고 한다. [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics)은 VCC · 5V · 3V3 표지를 기호 위에, GND 표지를 기호 아래에 두라고 한다.
3. **글씨는 가로로 쓰고, 부품마다 참조 번호와 값을 적는다.** 설명 글, 참조 번호, 값은 모두 가로다. 부품마다 참조 번호(A7 · C1 · AT1 …)와 값이나 모듈 이름(100 µF 35 V, 6 dB, SP16T Core Board)을 적었다. 같은 것이 17개인 U.FL–SMA 어댑터(CP)만 종류를 옆에 한 번 적었다. 기호의 위아래로 나가는 핀의 이름은 세로인데, KiCad가 핀 방향을 따라 그리기 때문이다.
   - 근거(2026-12-22 읽음): [Lathrop](https://electrical.codidact.com/q/278601)은 부품에 참조 번호를 붙이고 글씨 자리를 손보라고 하며, 세로 글씨는 회로도를 읽기 어렵게 한다고 적었다. [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics)은 표준 참조 문자(R · C · U …)를 쓰고 부품 값을 또렷이 적으라고 한다.
4. **선이 이어진 곳에는 접점에 점을 찍고, 네 갈래 접점 대신 T 꼴로 그린다.** 점 없이 교차한 선은 이어지지 않은 것이다. 네 장 모두 선이 갈라지는 곳은 T 꼴이고 점이 있다. 네 갈래 접점과 점 없는 갈래는 없다(2026-12-22에 회로도 파일 넷에서 선과 접점을 세어 확인: 네 갈래 0곳, 점 없는 갈래 0곳).
   - 근거(2026-12-22 읽음): [Lathrop](https://electrical.codidact.com/q/278601)은 접점마다 점을 찍고 네 갈래 접점은 만들지 말라고 한다. [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics)은 점이 없으면 교차한 선을 이어지지 않은 것으로 보며, 헷갈리는 교차는 T 접점 둘로 나누라고 한다. [KiCad 7 설명서](https://docs.kicad.org/7.0/en/eeschema/eeschema.html)에는 "Wires that cross are not implicitly connected."라고 적혀 있다.
5. **교차를 줄인다. 길게 돌아가 엉키는 선은 긋지 않고 넷 이름이나 전원 기호로 잇는다.** 네 장 모두 교차하는 선이 없다(2026-12-22에 회로도 파일 넷에서 세어 확인: 교차 0곳). 전체 회로도에서 멀리 가는 전원선 여섯(L1 · L2 · X1 · U2 · D14 · D18)은 선을 긋지 않고 전원 기호(+15V · +5V · +3V3 · GND)로 잇고, 기호 옆에 그 선의 이름을 적었다. 신호선은 선으로 바로 잇고 배선표의 선 이름(D1 …)을 붙였다.
   - 근거(2026-12-22 읽음): [Lathrop](https://electrical.codidact.com/q/278601)은 엉킨 선 뭉치보다 잘 고른 넷 이름이 낫다고 하며, 끊어 그린 넷에는 조각마다 넷 이름을 적으라고 한다. [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics)에는 "Nets should always have names"가 있다. [KiCad 7 설명서](https://docs.kicad.org/7.0/en/eeschema/eeschema.html)에 따르면 핀 이름이 같은 전원 기호는 어느 장에 있든 서로 이어진다.
6. **모듈의 핀은 기능별 자리에 둔다. 다만 실물 순서를 보고 꽂아야 하는 단자대와 헤더는 실물 순서로 그린다.** 모듈 기호는 전원 단자, 신호 단자, 무선 단자를 기능별로 모았다. 와고는 구멍 번호 차례로, 전체 회로도의 Pico H는 위에서 본 핀 순서로 그렸다. 제어 장의 Pico H는 쓰는 핀과 안 쓰는 핀을 갈라 모아 그렸다(실물 순서는 전체 회로도에서 본다). SP16T 제어 헤더는 실물 순서가 아니라 CTRL 번호 차례로 그렸고, 실물 자리(줄 번호와 왼쪽 L · 오른쪽 R)는 핀 번호로 적었다.
   - 근거(2026-12-22 읽음): [Lathrop](https://electrical.codidact.com/q/278601)은 "Show pins of ICs in a position relevant to their function"이라고 적었다. 칩에서 핀이 나온 차례대로 그리지 말라는 뜻이다. 실물 순서로 그리는 예외는 이 회로도에서 정했다. 사람이 선을 하나씩 꽂아 잇는 장치라서 꽂을 자리를 세기 쉬워야 하기 때문이다.
7. **큰 설계는 기능별 장으로 나눈다. 이 설계는 작아서, 모든 것이 이어진 한 장을 맨 앞에 둔다.** 전원 · 제어 · 무선 세 장이 기능별 장이다. 그런데 이 수신기는 안테나 17개와 그 어댑터 17개를 빼면 부품이 스물네 개이고(센 값), 장을 나누면 세 장에 걸친 모듈(A6 · A7)의 선을 장을 넘겨 가며 따라가야 한다. 그래서 모든 모듈과 선을 한 장에 이은 전체 회로도를 1쪽에 두고, 기능별 장을 그 뒤에 두었다. 한 장에 다 넣으려고 종이는 A3으로 했다.
   - 근거(2026-12-22 읽음): [델프트 공대 지침](https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics)은 큰 회로도를 기능 블록으로 나누라고 하며, 맨 위 블록도와 블록마다의 회로도로 짜는 방법을 든다. [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics)은 기능마다 장 하나를 쓰는 것이 좋다고 한다. [Lathrop](https://electrical.codidact.com/q/278601)은 큰 종이 한 장보다 보통 크기 종이 여러 쪽이 낫다고 한다. [KiCad 7 설명서](https://docs.kicad.org/7.0/en/eeschema/eeschema.html)에 따르면 KiCad의 여러 장 회로도는 맨 위 장과 아래 장으로 짠다. 실제 보기로, [라즈베리 파이 CM4 IO 보드 데이터시트](https://pip-assets.raspberrypi.com/categories/756-raspberry-pi-compute-module-4-io-board/documents/RP-008172-DS-1-cm4io-datasheet.pdf) 4장의 공식 회로도는 맨 위 장을 넣어 일곱 장(USB2 허브, RTC · 깨우기 · 팬, CM4 고속 신호, CM4 GPIO, PCIe, 전원)이고 장마다 A4다.
8. **계산과 주의 글을 회로도에 적는다.** 전력 예산, 선마다의 전류, 신호 전압은 표로, 경로 손실과 주의(5 V를 넣으면 안 되는 핀 등)는 글로 장에 적었다. 전압 · 전류 숫자는 `power_budget.py`에서 가져온다.
   - 근거(2026-12-22 읽음): [Altium 글](https://resources.altium.com/p/creating-elegant-and-readable-schematics)은 간단한 계산과 요약을 설명 글로 회로도에 적으면 좋다고 한다. 주의 글까지 적는 것은 이 회로도에서 정했다.

읽은 글(모두 2026-12-22에 읽음).

- Lathrop: Olin Lathrop, "Rules and guidelines for drawing schematics?"(Codidact 전기공학 게시판의 물음과 그 답). https://electrical.codidact.com/q/278601
- 델프트 공대 지침: 델프트 공대(TU Delft) 서버에 있는 "Guidelines for Drawing Schematics". 글의 첫머리에 "Good schematics show you the circuit. Bad schematics make you decipher them."이라고 적혀 있다. https://icdvm5.ewi.tudelft.nl/parts/appendices/schematics
- Altium 글: Mark Harris, "Easy Schematics Creation for Elegance and Readability"(Altium 자료실. 주소와 그림 설명에는 "Creating Elegant and Readable Schematics"라고 적혀 있다). https://resources.altium.com/p/creating-elegant-and-readable-schematics
- KiCad 7 설명서: KiCad 7.0 회로도 편집기(Schematic Editor) 설명서. https://docs.kicad.org/7.0/en/eeschema/eeschema.html
- 라즈베리 파이 CM4 IO 보드 데이터시트: "Raspberry Pi Compute Module 4 IO Board" 4장 Circuit diagram. https://pip-assets.raspberrypi.com/categories/756-raspberry-pi-compute-module-4-io-board/documents/RP-008172-DS-1-cm4io-datasheet.pdf

## 한계

- 전기 규칙 검사(ERC)는 돌리지 못했다(KiCad 7.0 명령줄에 없다). KiCad 창에서 검사 > 전기 규칙 검사로 돌릴 수 있다. 프로젝트가 둘이므로 둘을 따로 열어 각각 돌려야 한다.
- 전체 회로도와 기능별 세 장은 같은 회로를 따로 그린 것이다. 넷 대조는 둘의 배선이 배선표와 같은지만 본다. 장에 적은 글이 서로 같은지는 보지 않으므로 글을 고칠 때는 두 쪽을 같이 본다.
- `회로도.pdf`에는 책갈피와 문서 제목이 없다. PDF 둘을 `pdfunite`로 합칠 때 빠진다.
- 도면 제목란은 한글이다(`detecam_title_block.kicad_wks`). 핀 이름은 영어다: 판에 인쇄된 이름 그대로이고, KiCad 7은 핀 이름을 한글이 없는 기본 글꼴로 그린다.
- 핀 번호를 확인하지 못한 모듈(TMC2209 판, 벅, PD 트리거, ADXL345 판)은 배선표에도 데이터시트에도 판의 핀 번호가 없어 이름만 적고 장에 "받은 뒤 확인"이라고 썼다. MKS TMC2209 판은 배선표에 이름이 나오는 핀만 그렸다.
- 와고의 구멍 번호는 이 회로도에서 붙인 것이다(배선표 2.4절의 ① ② ③ 차례, 콘덴서 다리는 끝 구멍인 5번). 대조 스크립트는 한 와고의 구멍이 모두 한 넷인지만 본다.
- 전압 · 전류 숫자는 계산값 · 판매 표기 · 데이터시트 값 · 가정이고 잰 값이 아니다. 근거는 [회로 설계](../회로_설계.md) 3.3절에 있다.
- 전체 회로도와 전원 장에 PWR_FLAG 기호가 둘씩 있다(P2 · P3 위의 작은 마름모). KiCad 창에서 ERC를 돌릴 때 "전원 핀을 모는 것이 없다"는 경고를 막으려는 것이고 실제 부품이 아니다.
- SP16T 무선 포트 이름(B1~B8 · R1~R4 · L1~L4)은 기판 위 자리다. 기판에 인쇄된 채널 번호와의 짝은 받은 뒤 확인한다.
- 시뮬레이션은 계산값이고 모듈 안쪽은 어림 모델이다. 가정한 값은 [회로 설계](../회로_설계.md) 3.5절의 표에 있다. `ngspice -b`로 바로 돌리면 결과 파일(`load_steps.txt` · `switch_on_inrush.txt`)이 그 폴더에 생기는데 저장소에 올리지 않는다.
