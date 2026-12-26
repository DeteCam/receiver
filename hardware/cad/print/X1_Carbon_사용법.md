# X1 Carbon 사용법

> **이 문서로 알 수 있는 것**: Bambu Lab X1 Carbon을 처음 쓰는 사람이 필라멘트를 넣고, SD 카드의 파일을 뽑고, 부품을 떼어 낼 때까지 누를 버튼과 확인할 것.
> **상태**: 제조사 위키와 대학 메이커스페이스 안내서를 보고 썼다(2026-12-23). 학교 프린터에서 직접 본 것에는 "실물에서 확인"이라고 적었다.

어느 판을 어떤 색으로 언제 뽑는지는 [3D 출력 안내](README.md)에 있다. 이 문서에서 **바닥판**은 부품이 붙는 금속 판, **실**은 필라멘트, **08판** 같은 번호는 한 번에 뽑는 부품 묶음이다.

그림은 설명서를 보고 그린 것이다. 펌웨어에 따라 실제 화면의 글자와 자리가 조금 다를 수 있다. 화면 그림 속 한국어는 뜻을 풀어 적은 것이다.

## 1. 한눈에 보는 순서

| 차례 | 할 일 | 화면에서 누를 것 | 자세히 |
|---|---|---|---|
| 1 | 바닥판을 씻어 얹는다 | 없음 | [3절](#3-바닥판-준비하기) |
| 2 | 필라멘트를 넣는다 | Filament, 스풀 칸, Edit, PLA, Confirm, Load, Done | [4절](#4-필라멘트-넣기) |
| 3 | 앞문을 열고 윗유리를 뗀다 | Settings, Print Options, Open Door Detection 끄기 | [5절](#5-앞문과-윗유리-열기) |
| 4 | SD 카드를 꽂고 파일을 고른다 | Print Files, MicroSD Card, 파일, Next | [6절](#6-sd-카드로-출력-시작하기) |
| 5 | 필라멘트를 고르고 시작한다 | 스풀 칸, Print | [6절](#6-sd-카드로-출력-시작하기) |
| 6 | 6 ~ 7분 기다렸다가 첫 층을 지켜본다 | 이상하면 Stop | [7절](#7-첫-층-지켜보기) |
| 7 | 35 °C 아래로 식으면 부품을 뗀다 | OK | [9절](#9-떼어-내고-정리하기) |
| 8 | 찌꺼기를 버리고 필라멘트를 뺀다 | Filament, 스풀 칸, Unload, Done | [9절](#9-떼어-내고-정리하기) |

처음 연습은 08판(다리와 레일)으로 한다. 1시간 1분으로 가장 짧다(계산값).

## 2. 프린터 살펴보기

![프린터 앞모습과 뒷모습에 부분 이름을 붙인 그림](printer_guide/프린터_앞과_뒤.png)

화면 왼쪽에 그림 단추가 다섯 개 있다. 위에서부터 이 차례다.

| 그림 | 이름 | 하는 일 |
|---|---|---|
| 집 | Home | 출력을 시작하고 진행을 본다 |
| 과녁 | Controls | 온도, 조명, 속도를 바꾼다 |
| 실타래 | Filament | 필라멘트를 넣고 뺀다 |
| 톱니 | Settings | 출력 옵션, SD 카드, 보정, 언어를 다룬다 |
| 종 | HMS | 경고 목록을 본다 |

**안전**

- **뜨겁다.** 노즐은 300 °C, 바닥판은 110 °C까지 올라간다. 화면의 온도가 내려가기 전에는 만지지 않는다.
- **움직인다.** 출력하거나 보정하는 동안 안에 손을 넣지 않는다.
- **레이저가 있다.** 노즐 옆 센서는 2등급 레이저다. 빛을 들여다보지 않는다.
- **비상이면 전원을 끊는다.** 연기나 타는 냄새가 나면 뒤판 왼쪽 아래의 전원 스위치를 끄거나 플러그를 뽑는다. 뒤쪽이라 손이 잘 안 닿으니 첫 출력 전에 자리를 봐 둔다.
- **곁에서 지켜본다.** SD 카드로 시작한 출력은 휴대폰 알림이 보통 오지 않는다. 처음 몇 판은 옆에 있고, 밤새 혼자 돌리지 않는다.

## 3. 바닥판 준비하기

1. **꺼낸다.** 자석으로 붙어 있으니 앞쪽 가장자리를 들어 올린다. 윗면은 만지지 않는다. 손기름이 묻으면 부품이 잘 붙지 않는다.
2. **씻는다.** 따뜻한 물과 주방세제로 문질러 씻고, 물로 헹군 뒤 키친타월로 말린다. 알코올은 쓰지 않는다. 기름을 없애지 못하고 퍼뜨릴 수 있다.
3. **종류를 본다.** 우리 파일은 모두 **Textured PEI** 판용이다. 양면이 사포처럼 거칠다. 학교 프린터의 판이 이것이다(실물에서 확인).
4. **얹는다.** 뒤쪽 모서리를 안쪽 돌기 두 개에 먼저 대고, 앞쪽을 천천히 내려놓는다. 네 귀퉁이가 다 붙었는지 본다.

프린터는 바닥판에 인쇄된 표식을 읽어 종류와 자리를 확인한다. 종류가 다르거나 비뚤게 놓이면 출력을 멈춘다. 윗면을 만졌거나 첫 층이 붙지 않았으면 다시 씻는다.

## 4. 필라멘트 넣기

### 뒤쪽 스풀 걸이에 걸 때

1. 스풀(실이 감긴 통)을 뒤쪽 걸이에 끼우고, 실 끝을 붙잡아 둔 테이프를 뗀다. **끝을 손에서 놓지 않는다.** 놓치면 감긴 실이 풀려 엉킨다.
2. 끝을 45°로 비스듬히 자른다.
3. 뒤쪽 흰 튜브에 끝을 넣고, 더 들어가지 않을 때까지 민다.
4. 화면에서 종류를 정하고 넣는다.

![필라멘트를 넣을 때 누르는 화면 네 장](printer_guide/화면_필라멘트_넣기.png)

- **Edit를 빠뜨리지 않는다.** Bambu 정품이 아닌 스풀은 프린터가 종류를 읽지 못한다. 브랜드는 Generic, 종류는 PLA, 색은 비슷한 것으로 고른다. 종류가 파일과 다르면 출력할 때 그 칸을 고를 수 없다.
- **Confirm을 누른 뒤에는 스풀 칸을 다시 누르고 Load를 누른다.** 노즐을 데우고, 실을 끌어들이고, 조금 밀어낸다. 노즐 끝에서 새 실이 나오면 된 것이다. 나오지 않으면 Retry로 한두 번 더 밀어낸다.
- **색을 바꿨으면** 앞 색이 섞여 나온다. 새 색만 나올 때까지 Retry로 밀어낸 뒤 Done을 누른다. 우리 파일이 시작할 때 스스로 밀어내는 실은 105 mm뿐이다.

### AMS에 넣을 때

AMS는 스풀 네 개를 넣어 두고 자동으로 골라 쓰는 상자다. 프린터에 AMS가 달려 있을 때만 본다.

- 폭이 50 ~ 68 mm인 스풀만 넣는다. 종이 스풀은 넣지 않는다.
- 끝을 45°로 자르고, 칸 앞의 회색 탭을 누르면서 2 cm쯤 밀어 넣는다. 그다음은 AMS가 끌어간다.
- 화면에서 그 칸을 눌러 Edit로 PLA와 색을 고른다.
- AMS가 달린 프린터에서 뒤쪽 스풀을 쓰려면, 뒤쪽 튜브 입구에 꽂힌 AMS 튜브를 뽑고 그 자리에 실을 넣는다.

### 실이 모자라지 않는지 재기

Bambu 정품이 아니면 프린터가 남은 양을 모른다. 큰 판을 뽑기 전에 저울로 잰다.

- 남은 양은 스풀 전체 무게에서 빈 스풀 무게를 뺀 값이다.
- 빈 스풀은 종이가 약 125 ~ 190 g, 플라스틱이 약 150 ~ 280 g이다. 같은 회사의 빈 스풀이 있으면 그것을 잰다.
- 판마다 드는 양은 [3D 출력 안내](README.md) 2절 표와 비교한다.

## 5. 앞문과 윗유리 열기

PLA는 낮은 온도에서 물러진다. 프린터 안이 더워지면 실이 노즐 위쪽에서 미리 물러져 막힌다. Bambu는 바닥판이 45 °C를 넘는 PLA 출력에서 앞문을 열고 윗유리를 떼라고 권한다. 우리 파일은 모두 55 °C다.

1. 윗유리를 두 손으로 들어 올려 평평한 곳에 둔다.
2. 앞문을 활짝 연다.
3. Settings의 Print Options에서 **Open Door Detection을 끈다.** 켜져 있으면 문이 열렸다고 알림을 띄우거나 출력을 멈춘다.

AMS가 윗유리 위에 놓여 있으면 AMS를 옆으로 내려놓고 유리를 뗀다. 내려놓기 어려우면 앞문만 활짝 연다. 이 경우의 제조사 안내는 찾지 못했다.

**방도 환기한다.** 문을 열고 뽑으면 냄새와 아주 작은 알갱이가 방으로 나온다. 창문을 열거나 환풍기를 켜고, 뽑는 동안에는 프린터에서 떨어져 있는다([미국 NIOSH 안내](https://www.cdc.gov/niosh/docs/2024-103/pdfs/2024-103.pdf)).

## 6. SD 카드로 출력 시작하기

카드에 넣을 파일을 만들고 카드를 포맷하는 법은 [3D 출력 안내](README.md) 4절에 있다.

1. 카드를 화면 오른쪽 옆 구멍에 딸깍 걸릴 때까지 넣는다. 뺄 때는 한 번 눌렀다 놓는다. 출력하는 동안에는 빼지 않는다.
2. Home에서 그림 차례대로 누른다.

![출력을 시작할 때 누르는 화면 네 장](printer_guide/화면_출력_시작.png)

- **파일**: 이름 앞의 숫자가 판 번호다. 뽑는 차례가 아니다.
- **옵션**: Bed Leveling(바닥 높이 재기)과 Flow Calibration(실의 양 맞추기)은 켠다. Timelapse(영상 남기기)는 끈다.
- **필라멘트**: 실이 든 칸을 고른다. 뒤쪽에 건 스풀은 AMS 칸과 따로 떨어져 나온다.
- 예전 펌웨어는 Next 없이 한 화면에서 Print now를 누른다.
- 경고가 뜨면 [10절](#10-잘-안-될-때) 표를 본다.

## 7. 첫 층 지켜보기

Print를 눌러도 6 ~ 7분은 부품이 나오지 않는다. 그동안 노즐 끝을 닦고, 바닥 높이를 재고, 윙 소리를 내며 떨고, 앞쪽에 긴 선을 긋는다. 모두 정상이다.

첫 층을 까는 몇 분은 문 앞에서 본다. 화면에 `Inspecting first layer`가 잠깐 뜨는 것도 정상이다. 레이저로 첫 층을 살피는 것이다.

![좋은 첫 층과 나쁜 첫 층 세 가지를 견준 그림](printer_guide/첫_층_비교.png)

선이 끌리거나 들뜨거나, 노즐에 실이 뭉치면 바로 **Stop**을 누른다. 정말 멈출지 한 번 더 묻는다. 그다음은 이 차례로 한다.

1. 바닥판을 세제로 씻고, Textured PEI 판인지 본다.
2. Bed Leveling을 켜고 다시 시작한다.
3. 그래도 같으면 Settings의 Print Calibration에서 Start를 눌러 다시 보정한다.

## 8. 출력하는 동안

- **진행 보기**: Home에 진행률, 지금 층과 전체 층, 남은 시간이 나온다. Pause는 잠깐 멈추기, Stop은 그만두기다.
- **조명 켜 두기**: Controls의 Light를 켜 둔다. 프린터가 카메라로 실이 엉켰는지 살피는데, 어두우면 보지 못한다.
- **속도 그대로 두기**: Speed는 Standard(100%)로 둔다.
- **화면 옆의 단추 조심하기**: 단추 두 개 가운데 하나는 화면을 켜고, 다른 하나는 출력을 멈춘다. 무심코 누르지 않는다.
- **실이 다 떨어졌을 때**: 출력이 저절로 멈춘다. 새 스풀의 끝을 튜브에 끝까지 밀어 넣고 Retry나 Resume을 누르면 이어서 뽑는다.

## 9. 떼어 내고 정리하기

1. `Print Ended`가 뜨면 OK를 누른다. 소리가 안 날 수 있으니 화면으로 확인한다. 제조사 위키는 소리가 난다고 하고, 사용자들은 안 난다고 한다.
2. 바닥판이 **35 °C 아래로** 식을 때까지 기다린다. 덜 식으면 잘 떨어지지 않고, 얇은 부품은 휜다. 35 °C는 한 메이커스페이스의 경험값이다.
3. 가장자리를 잡고 바닥판을 꺼내 책상 위에서 살짝 휜다. 부품이 떨어진다. 칼로 긁거나 세게 비틀지 않는다.
4. 뒤쪽 배출구에 쌓인 실 찌꺼기를 버린다.
5. 바닥판을 3절 4번처럼 다시 얹는다.
6. 부품을 [3D 출력 안내](README.md) 5절 표대로 확인한다.

**필라멘트를 빼거나 색을 바꿀 때**

1. Filament에서 칸을 고르고 Unload를 누른다. 노즐을 데우고, 실을 자르고, 뒤로 뺀다.
2. 끝나면 Done을 누르고, 뒤쪽 튜브에서 실을 당겨 뺀다.
3. 실을 스풀에 감고, **끝을 스풀 옆의 작은 구멍에 끼운다.** 이렇게 해야 엉키지 않는다.
4. 남은 스풀은 습기 제거제와 함께 지퍼백에 넣는다. 실이 잘 부러지거나 부품 겉이 거칠어지면 건조기에서 55 °C로 8시간 말린다. 전자레인지와 주방 오븐은 쓰지 않는다.

**노즐 끝을 닦을 때**

눌어붙은 실이 노즐 끝에 남아 있으면 부품 겉이 지저분해진다. 걸기 전에 보고, 묻어 있으면 닦는다. 학교 프린터는 관리자에게 먼저 말한다.

1. 압출기의 앞 덮개를 떼고, 노즐을 감싼 실리콘 덮개를 뺀다.
2. 화면에서 노즐을 200 °C로 데운다.
3. **내열 장갑을 끼고** 휴지나 천, 핀셋으로 노즐 겉을 닦는다. 맨손으로 만지지 않는다.
4. 노즐 닦개에 붙은 실 찌꺼기를 떼어 낸다.
5. 노즐이 식으면 두 덮개를 다시 끼운다.

실이 가늘게 나오거나 끊겨 나오면 안쪽이 막힌 것이다. 노즐을 250 °C로 데우고 화면에서 손으로 실을 밀어낸다. 그대로면 관리자에게 맡긴다.

## 10. 잘 안 될 때

| 증상 | 흔한 원인 | 할 일 |
|---|---|---|
| 첫 층이 붙지 않거나 끌림 | 기름 묻은 바닥판, 오래된 보정 | 7절의 세 가지를 차례로 한다 |
| 모서리가 들림 | 붙는 힘이 약함 | 바닥판을 씻는다. 그래도 들리면 브림(둘레에 까는 얇은 테)을 달아 다시 슬라이스한다 |
| 선 사이가 벌어짐 | 실의 양이 안 맞음, 젖은 실 | Flow Calibration을 켠다. 실을 말린다 |
| 딸깍 소리가 나고 실이 안 나옴 | 안이 더워 노즐 위쪽이 막힘 | Stop을 누르고 관리자에게 막힘을 풀어 달라고 한다. 다시 뽑을 때는 앞문과 윗유리를 연다 |
| 실이 엉켜 풀리지 않음 | 끝을 놓쳐 감긴 실이 풀림 | Unload한 뒤 스풀을 꺼내 다시 감는다 |
| 파일이 목록에 없음 | 폴더 안에 넣음, 미리보기 그림이 없음 | 카드 맨 위에 넣는다. [3D 출력 안내](README.md) 4절의 방법으로 만든 파일을 쓴다 |
| 카드를 읽지 못함 | 다른 기기에서 포맷함 | 프린터에서 포맷한다. 안의 파일은 지워지므로 다시 넣는다 |

화면에 뜨는 말은 이렇게 다룬다.

| 화면의 말 | 뜻 | 할 일 |
|---|---|---|
| `The current build plate is not the same as in G-code` | 바닥판 종류가 파일과 다름 | Textured PEI 판으로 바꾼다. 맞는 판인데도 뜨면 Resume을 누른다 |
| `The current nozzle setting does not match the slicing file` | 노즐 설정이 파일과 다름. 잘못 뜨는 일이 잦음 | 0.4 mm 기본 노즐 그대로면 Ignore를 누른다. 노즐을 바꿨으면 멈춘다 |
| `External filament has run out` | 실이 다 떨어짐 | 새 스풀을 넣고 Retry나 Resume을 누른다 |
| `External filament is missing` | 실이 노즐 위 기어까지 닿지 않음 | 튜브에 끝까지 밀어 넣고 Retry나 Resume을 누른다 |
| `Possible spaghetti defects` | 실이 엉킨 것처럼 보임 | 안을 본다. 정말 엉켰으면 Stop, 멀쩡하면 닫는다 |

- HMS에 뜨는 번호는 끝자리로 급한 정도를 안다. `0001`은 멈춤, `0002`는 일시 정지, `0003`은 알림이다.
- 기름칠과 부품 교체는 관리자에게 맡긴다. 노즐 끝을 닦는 법은 9절에 있다. 노즐이 오가는 검은 탄소 막대에는 기름을 바르지 않는다.
- 부품의 맞춤이 빡빡하거나 헐거운 문제는 [3D 출력 안내](README.md) 6절에 있다.

## 11. 새 프린터거나 자리를 옮겼을 때

설치가 끝난 프린터라면 건너뛴다.

- **새 프린터**: 안의 포장재를 모두 빼고, 빨간 화살표 스티커가 붙은 나사 세 개를 푼 다음에 전원을 켠다. 나사를 풀지 않으면 바닥판이 움직이지 못한다. 첫 보정은 약 26분 걸린다(한 메이커스페이스의 기록).
- **자리를 옮긴 프린터**: Settings의 Print Calibration에서 Start를 눌러 다시 보정한다. 평평하고 흔들리지 않는 자리에 둔다.

## 12. 찾지 못한 것과 출처

찾지 못한 것은 셋이다. 뒤쪽 스풀 칸이 화면에 어떤 글자로 나오는지(그림에는 Ext로 적었다), 옵션의 처음 값, Stop을 누르면 노즐이 바로 식는지다.

- Bambu 위키: [화면 조작](https://wiki.bambulab.com/en/x1/manual/screen-operation), [필라멘트별 온도와 문 열기](https://wiki.bambulab.com/en/x1/manual/compatibility-and-parameter-settings-of-filaments), [노즐 위쪽 막힘](https://wiki.bambulab.com/en/filament-acc/filament/heat-creep), [노즐 막힘 풀기](https://wiki.bambulab.com/en/x1/troubleshooting/nozzle-clog), [PEI 판 씻기](https://wiki.bambulab.com/en/filament-acc/acc/pei-plate-clean-guide), [바닥판 검사](https://wiki.bambulab.com/en/studio-handy/print-options)
- Bambu 위키: [필라멘트 바꾸기](https://wiki.bambulab.com/en/x1/manual/replacing-filament), [AMS에 넣기](https://wiki.bambulab.com/en/x1/manual/ams-setup-and-filament-loading), [엉킴](https://wiki.bambulab.com/en/filament-acc/filament/tangle-stuck-filament), [말리기](https://wiki.bambulab.com/en/filament-acc/filament/dry-filament), [Micro SD 카드](https://wiki.bambulab.com/en/general/micro-sd-faq)
- Bambu 위키: [첫 층이 안 붙을 때](https://wiki.bambulab.com/en/knowledge-sharing/first-layer-not-sticking), [첫 층 보고 원인 찾기](https://wiki.bambulab.com/en/knowledge-sharing/identify-and-fix-first-layer-issues-with-a-test-print), [HMS 번호](https://wiki.bambulab.com/x1/troubleshooting/intro-hms), [정비와 노즐 닦기](https://wiki.bambulab.com/en/x1/maintenance/basic-maintenance), [전원 스위치 자리](https://wiki.bambulab.com/en/x1/maintenance/replace-power-switch-assembly), [포장 풀기](https://wiki.bambulab.com/x1/manual/unboxing-x1-x1c)
- 제조사 [빠른 시작 안내서(PDF)](https://cdn1.bambulab.com/documentation/Quick%20Start%20Guide%20for%20X1-Carbon%20Combo.pdf): 최고 온도, 레이저 등급, AMS에 넣을 수 있는 스풀
- UNBC 메이커스페이스: [필라멘트 넣기](https://sparklab.unbc.ca/?p=688), [SD 카드로 뽑기](https://sparklab.unbc.ca/?p=705), [화면과 설정](https://sparklab.unbc.ca/?p=689), [바닥판과 35 °C](https://sparklab.unbc.ca/?p=701), [설치와 첫 보정](https://sparklab.unbc.ca/?p=687)
- 사용자 포럼: [준비 시간과 소리](https://forum.bambulab.com/t/x1c-homing-tool-noise-during-preparing-to-print/256065), [노즐 경고](https://forum.bambulab.com/t/x1c-firmware-01-11-00-00-bug-nozzle-warning/211311), [바닥판 경고](https://forum.bambulab.com/t/the-current-build-plate-is-not-the-same-as-in-g-code/36736), [바닥판 맞추기](https://forum.bambulab.com/t/am-i-the-only-one-having-trouble-lining-up-the-build-plate-correctly/22015), [끝나는 소리](https://forum.bambulab.com/t/end-of-print-sound-not-working/100249)
- 빈 스풀 무게: [Sovol 블로그](https://www.sovol3d.com/blogs/news/how-much-filament-is-left-on-my-spool-a-quick-check-before-you-print)
