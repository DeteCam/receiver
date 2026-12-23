# 수신기 데몬: 측정을 이끌고 앱에 답하는 프로그램

> **이 문서로 알 수 있는 것**: 데몬이 하는 일, 수신기 없이 앱을 만들 때 쓰는 가짜 수신기를 켜는 법, 시나리오를 고르고 만드는 법, 파일마다 맡은 일, 시험하는 법. 카드를 만드는 법은 [microSD 준비](pi_setup/README.md)에, 폰으로 시험하는 법은 [폰 시험](phone_test/README.md)에, 재는 규칙은 [재는 순서와 기록 파일](재는_순서와_기록_파일.md)에 있습니다.
> **상태**: 2026-12-23 기준 맡은 일을 모두 코드로 만들었습니다. 앱과 블루투스(BLE)로 이야기하기, 주변 기기 찾기, 한 자리를 재어 파일로 남기기, 위치 계산입니다. 가상 블루투스, 가상 무선랜, 흉내 낸 부품으로 확인했습니다. 실물에서는 무선 카드로 두 단자의 위상 차를 재는 것까지 해 보았습니다([결과](../csi_capture/첫_관문_시험_결과.md)).

데몬은 수신기 안의 CM4에서 늘 도는 프로그램입니다. 폰이 보낸 요청을 받아 주변 기기를 훑고, 자리마다 재게 하고, 계산한 위치와 다음 자리를 돌려줍니다. 주고받는 메시지는 app 저장소의 [API 계약](https://github.com/DeteCam/app/blob/main/docs/앱_수신기_API_계약.md)과 [필드 문서](https://github.com/DeteCam/app/blob/main/docs/앱_수신기_API_필드.md)를 따릅니다.

**가짜 수신기**는 이 데몬을 시나리오 파일로 돌린 것입니다. 블루투스와 답하는 부분은 진짜와 같고, 재는 부품과 계산만 흉내 냅니다. 그래서 수신기가 없어도 앱을 처음부터 끝까지 만들어 볼 수 있습니다.

## 1. 가짜 수신기 켜기

Raspberry Pi 4B나 블루투스가 있는 리눅스 노트북에서 돌립니다. **4B는 [microSD 준비](pi_setup/README.md)를 따르는 편이 쉽습니다.** 그 카드로 켜면 아래 일을 저절로 하고 가짜 수신기까지 돕니다.

노트북에서는 손으로 켭니다. Python 3.11 이상이 필요합니다. 우분투 26.04와 Raspberry Pi OS(Debian 13)에서는 이렇게 합니다.

```
sudo apt install bluez python3-dbus-fast python3-numpy git
git clone https://github.com/DeteCam/receiver.git
cd receiver/daemon
sudo cp --backup=numbered bluetooth_main.conf /etc/bluetooth/main.conf
sudo systemctl restart bluetooth
sudo python3 run_receiver.py --fake scenarios/숙소_카메라_한_대.json --serial DC-01 --pin 482913
```

`ready on /org/bluez/hci0 as DeteCam DC-01`이 나오면 켜진 것입니다. 앱은 이 이름으로 광고하는 수신기를 찾아 붙고, 첫 요청에 번호 `482913`을 넣습니다. 멈출 때는 Ctrl-C를 누릅니다. 폰이 붙어 있으면 연결을 끊고 끝나느라 3초쯤 걸립니다.

쓰던 노트북에서 돌려도 됩니다. 노트북에 이어 둔 마우스나 이어폰은 그대로 붙어 있습니다. 노트북의 블루투스 이름은 돌리는 동안만 `DeteCam DC-01`로 바뀌고, 멈추면 돌아옵니다. 그동안에는 옆 사람의 기기도 노트북에 묻지 않고 짝지을 수 있습니다. 화면이 없는 수신기처럼 움직이기 때문입니다. 그래도 수신기의 메시지 말고는 아무것도 쓰지 못하고, 메시지에는 번호가 필요합니다.

앱이 아직 없어도 [폰 시험 페이지](phone_test/README.md)로 실제 폰에서 말을 걸어 볼 수 있습니다. 시험을 다 마치면 노트북의 블루투스 설정을 되돌립니다.

```
sudo mv /etc/bluetooth/main.conf.~1~ /etc/bluetooth/main.conf
sudo systemctl restart bluetooth
```

| 옵션 | 뜻 |
|---|---|
| `--fake 파일` | 이 시나리오로 가짜 수신기를 돌립니다. 빼면 진짜 수신기로 켜집니다 |
| `--speed 10` | 훑기, 재기, 계산을 열 배 빨리 합니다. 화면을 여러 번 볼 때 씁니다 |
| `--serial`, `--pin` | 일련번호와 6자리 번호. 빼면 설정 파일에서 읽습니다 |
| `--settings 파일` | 설정 파일. 기본은 `/etc/detecam/receiver.json` |
| `--data 폴더` | 받은 판별 모델, 보정표, 기록 파일을 두는 곳. 기본은 `/var/lib/detecam` |
| `--adapter hci0` | 블루투스 장치가 여럿일 때 고릅니다 |

- `bluetooth_main.conf`는 리눅스의 블루투스 서비스(BlueZ)에 주는 설정입니다. 폰이 짝을 잊어도 다시 짝지을 수 있게 하고, 답이 빨리 가게 합니다. 원래 파일은 `main.conf.~1~`로 남습니다.
- 설정 파일은 `{"serial": "DC-01", "pin": "482913"}` 한 줄입니다.
- `sudo`는 기본 폴더에 쓰려고 붙였습니다. `--data`에 내 폴더를 주면 일반 사용자로도 돌 것으로 봅니다(아직 확인하지 않음). BlueZ가 거절하면 그 사용자를 `bluetooth` 그룹에 넣습니다.
- 앱에서 끄기를 누르면 프로그램이 끝납니다. 진짜 수신기가 꺼지는 것을 흉내 낸 것이므로 다시 켜면 됩니다.
- 진짜 수신기로 켜려면 [ai 저장소](https://github.com/DeteCam/ai)가 `receiver` 폴더 옆에 있어야 합니다. 카메라인지 가리는 코드가 거기에 있습니다. [microSD 준비](pi_setup/README.md)의 카드로 켜면 저절로 받습니다. AX210이 아닌 무선 카드는 건드리지 않습니다.
- 배포판에 `python3-dbus-fast`가 없으면 가상 환경에 `pip install dbus-fast numpy`로 넣습니다. dbus-fast 2.44.1(Raspberry Pi OS의 바탕인 Debian 13에 든 판), 4.0(우분투 26.04에 든 판), 5.2로 시험을 돌려 보았습니다.

## 2. 시나리오

시나리오는 `scenarios/`의 JSON 파일 하나입니다. 주변에 무엇이 있고, 얼마나 걸리고, 무엇이 잘못되는지를 적습니다.

| 파일 | 흉내 내는 것 |
|---|---|
| `숙소_카메라_한_대.json` | 숙소 방. 네 자리에서 끝나는 점검 |
| `시험실_카메라_한_대.json` | 시험실. 앞벽 두 자리에서 재고 의심 책상을 냅니다 |
| `실패와_잃은_답.json` | 측정이 이유마다 하나씩 실패하고, 시작의 답을 한 번 잃습니다 |

새로 만들 때는 하나를 베껴 고칩니다.

| 이름 | 뜻 |
|---|---|
| `about` | 무엇을 흉내 내는지 한 줄 |
| `scan_s`, `measure_s` | 채널을 한 바퀴 훑는 시간과 한 자리를 재는 시간(초) |
| `compute_s` | 계산하는 시간(초). 첫 자리, 둘째 자리의 차례로 적습니다 |
| `errors` | 그 자리까지 합친 추정 위치가 참값에서 벗어난 만큼(m). `[x, y, z]`를 자리마다 하나씩 |
| `spreads` | 합친 지도의 퍼짐(m). 자리마다 하나씩 |
| `devices` | 주변 기기의 목록. 아래 표 |
| `fail` | 실패할 측정 번호와 이유. 예: `{"2": "few_packets"}` |
| `lost_answers` | 시작의 답을 잃을 측정 번호. 예: `[3]` |
| `vague_spots` | 지도가 흐릿해 믿기 어려운 자리 번호 |
| `turned_by` | 현장 각도 맞춤이 찾아낼 방향 차이(°). 빼면 1.4 |

`compute_s`, `errors`, `spreads`는 마지막 값을 그 뒤의 자리에도 씁니다. `fail`부터 아래의 네 이름은 빼도 됩니다.

| 기기의 이름 | 뜻 |
|---|---|
| `address` | 지어낸 MAC 주소. `02:`로 시작하게 적습니다. 실제 기기의 주소를 적지 않습니다 |
| `band`, `channel`, `packets_per_s` | 대역, 채널, 초당 패킷 수 |
| `camera_prob`, `judged`, `reasons` | 카메라 확률, 판정, 근거. 앱에 그대로 갑니다 |
| `csi_available` | 위치를 잴 수 있는 기기인지. 빼면 `true` |
| `after_s` | 훑기 시작하고 몇 초 뒤에 나타나는지 |
| `at` | 숨은 자리. 방의 가로 · 세로 · 높이에 대한 비율(0 ~ 1)이라 어떤 방에도 맞습니다. 시험실에서는 가장 가까운 책상에 숨습니다 |

결과는 지어낸 값입니다. 앱이 맞게 움직이는지만 보고, 성능으로 말하지 않습니다.

## 3. 파일마다 맡은 일

블루투스로 온 조각은 `session.py`가 요청 하나로 합칩니다. `api.py`는 요청의 필드를 꺼내 `receiver.py`에 시키고 답을 만듭니다. `receiver.py`는 재는 부품과 추정기를 차례로 부립니다. 재는 부품과 추정기는 `interfaces.py`에 적은 모습만 갖추면 되므로, 진짜와 가짜를 바꿔 끼울 수 있습니다. 재지 않는 동안에는 `scanner.py`가 채널을 돌며 주변 기기를 찾습니다. 훑는 규칙은 [plan.md](../specs/002-switch-ring-receiver/plan.md) 4.3절에 있습니다.

| 파일 | 맡은 일 |
|---|---|
| `run_receiver.py` | 설정을 읽고 아래 부분을 이어 켭니다 |
| `bluetooth_main.conf` | BlueZ에 주는 설정 |
| `detecam/contract.py` | 계약에서 정한 UUID, 한도, 고를 수 있는 값 |
| `detecam/bluetooth.py` | 광고, 짝짓기, 조각 주고받기. 재는 동안 블루투스 끄기 |
| `detecam/bluetooth_links.py` | 붙은 기기가 폰인지, 노트북의 마우스나 SSH로 붙은 노트북인지 커널에 묻기 |
| `detecam/fragments.py` | 메시지를 조각으로 나누고 합치기 |
| `detecam/session.py` | 연결 하나를 맡습니다. 번호 확인, 요청과 답, 받음 |
| `detecam/api.py`, `fields.py` | 메시지 14가지를 처리하고 필드가 맞는지 보기 |
| `detecam/receiver.py` | 점검을 이끕니다. 훑기, 재기, 계산의 차례 |
| `detecam/inspection.py` | 점검 하나의 기억: 기기 번호, 자리, 측정 |
| `detecam/room_frame.py` | 폰의 좌표를 벽에 맞춘 방의 좌표로 옮기고 되돌리기 |
| `detecam/next_spot.py` | 다음에 놓을 자리 고르기 |
| `detecam/models.py` | 폰이 가져온 판별 모델을 확인하고 보관 |
| `detecam/interfaces.py` | 재는 부품과 추정기가 갖춰야 할 모습 |
| `detecam/scanner.py` | 채널을 돌며 기기를 찾고, 기기마다 카메라인지 판정받기 |
| `detecam/monitor.py` | 무선 카드를 모니터 모드로 열고 채널을 바꾸기. 프레임의 내용은 커널에서 잘라 버립니다 |
| `detecam/frames.py` | 프레임의 머리글 읽기: 누가 누구에게, 얼마나, 어떤 형식으로 |
| `detecam/hardware.py` | 진짜 부품. 카드와 머리를 부려 한 자리를 재고 파일로 남깁니다 |
| `detecam/sweep.py` | 자세와 스위치 상태를 도는 순서, 모자란 상태 다시 재기 |
| `detecam/capture.py` | CSI 프로그램을 켜고, 커지는 기록 파일을 이어 읽기 |
| `detecam/subcarriers.py` | CSI 값마다의 주파수 |
| `detecam/recording.py` | 자리마다 남기는 자료 파일(`.npz`)의 꼴 |
| `detecam/neighbours.py` | `firmware/`, `csi_capture/`, ai 저장소의 모듈을 불러오게 하기 |
| `detecam/estimator.py` | 진짜 추정기. 자료 파일을 받아 위치, 의심 구역, 의심 책상을 냅니다 |
| `detecam/estimator_worker.py` | 머리의 자세 하나를 맡아 계산하는 프로세스. 셋이 돕니다 |
| `detecam/locate.py` | 격자점마다 신호와 맞는 정도 계산. 모델은 `simulation/localization_3d/`의 코드를 그대로 씁니다 |
| `detecam/responses.py` | 자료 파일에서 안테나마다의 응답 만들기. 부호 되돌리기, 앵커 빼기, 보정 |
| `detecam/calibration.py` | 보정표를 읽고 채널과 놓는 면에 맞는 것 고르기. 없으면 설계값으로 계산하고 믿기 어렵다고 알립니다 |
| `detecam/fake.py` | 시나리오대로 재는 부품과 추정기를 흉내 내기 |
| `detecam-receiver.service` | 켤 때마다 데몬을 돌리고, 멈추면 2초 뒤에 다시 켜는 서비스 |
| `ai_version.conf` | 가져다 쓰기로 정한 ai 저장소의 커밋 |
| `list_devices.py` | 폰 없이 주변 기기를 화면에 보여 주기. 벤치에서 씁니다 |
| `record_two_ports.py` | [첫 관문 시험](../csi_capture/첫_관문_시험.md)에서 두 단자의 위상 차를 1분 재고 합격인지 말하기 |
| `measure_switch.py` | [SP16T 도착 시험](../hardware/SP16T_도착_시험.md)에서 포트마다 손실과 격리를 재고 합격인지 말하기 |
| `measure_estimator_time.py` | 위치 계산에 걸리는 시간과 메모리 재기 |
| `pi_setup/` | Raspberry Pi의 microSD 카드를 만들고 데몬을 설치하는 스크립트 |
| `phone_test/` | 안드로이드 폰의 크롬으로 가짜 수신기를 시험하는 페이지 |

**고칠 때 지킬 것**

- `contract.py`의 값이나 메시지를 바꾸면 app의 계약 문서 두 개와 [서버 스펙](https://github.com/DeteCam/docs/blob/main/specs/001-server-cloud/spec.md)도 같은 변경에서 고칩니다.
- ai 저장소의 `model/`이 바뀌면 `ai_version.conf`의 커밋도 바꿉니다. 설치 스크립트와 자동 검사가 그 커밋을 받습니다.
- **MAC 주소를 수신기 밖으로 내보내지 않습니다.** 폰에는 임시 번호와, 주소를 되돌려 알 수 없게 바꾼 값(해시)만 갑니다. 기록 파일과 로그에도 주소를 적지 않습니다.
- 점검은 메모리에만 둡니다. 데몬이 다시 켜지면 폰이 다시 보냅니다(계약 5절).
- `next_spot.py`의 규칙은 시뮬레이션이 채점받은 규칙과 같아야 합니다([놓을 수 있는 자리 결과](../simulation/결과_놓을_수_있는_자리.md)).

## 4. 시험하기

`daemon/`에서 돌립니다. ai 저장소를 `receiver` 옆에 받아 둡니다. 앞의 두 가지는 어느 컴퓨터에서나 됩니다.

| 명령 | 보는 것 |
|---|---|
| `python3 -m unittest discover tests` | 블루투스 없이 메모리로 이은 앱과 수신기. 점검 한 번, 실패, 끊김, 방의 축, 다음 자리. 지어낸 트래픽에서 카메라 찾기. 흉내 낸 카드와 머리로 한 자리 재기. 시뮬레이션의 신호로 위치 찾기. 1분쯤 걸립니다 |
| `APP_DOCS=../../app/docs python3 -m unittest discover tests` | 위에 더해, 계약 문서의 JSON 예를 그대로 보내 답의 꼴을 견줍니다. app 저장소를 receiver 옆에 받아 둡니다 |
| `sudo tests/virtual_radio/run_bluetooth_tests.sh` | 메모리에만 있는 블루투스 장치 넷을 만들어 가짜 수신기 프로그램을 통째로 시험합니다 |
| `sudo tests/virtual_radio/run_wifi_tests.sh` | 메모리에만 있는 무선랜 카드 다섯으로 공유기 둘과 카메라 둘을 만들고, 진짜 수신기의 코드로 찾습니다 |
| `tests/virtual_radio/run_in_vm.sh 스크립트` | 위의 두 스크립트 가운데 하나를 작은 가상 컴퓨터 안에서 돌립니다 |

`run_bluetooth_tests.sh`가 도는 동안 그 컴퓨터의 블루투스는 꺼집니다. 커널에 가상 장치의 모듈(`hci_vhci`, `mac80211_hwsim`)이 없으면 `run_in_vm.sh`를 씁니다. 필요한 패키지는 파일마다 머리글에 있습니다.

## 5. 확인한 것과 남은 것

**확인했습니다.** 모두 컴퓨터 안의 시험이고, 결과로 나온 위치는 지어낸 값입니다.

- 숙소 방에서 벽 쪽 두 자리부터 멈추라는 답까지 점검 한 번이 이어집니다. 시험실에서는 의심 책상 여덟 곳이 나옵니다.
- 폰의 좌표가 벽과 30°, −135° 어긋난 방에서도 결과와 다음 자리가 같습니다(U47).
- 계약의 필드 문서에 있는 예시를 모두 보냈고, 답의 필드가 문서와 같습니다.
- 가상 블루투스 장치와 BlueZ 5.72 · 5.85로 광고, 찾기, 짝짓기, 암호화, 요청과 답, 경보가 됩니다. 한 장치가 수신기, 다른 장치가 폰 노릇을 했습니다. 숙소 방 점검이 첫 자리부터 멈춤까지 이어지고, 끊고 다시 붙기를 20번 해도 다시 짝짓지 않습니다.
- 가상 무선랜 카드에서 카메라 두 대를 찾아 카메라로 판정합니다. 하나는 2.4 GHz의 20 MHz 채널, 하나는 5 GHz의 80 MHz 채널에 있습니다. 공유기는 카메라로 판정하지 않습니다. 트래픽은 지어낸 것이라 판별 성능을 말해 주지는 않습니다.
- 흉내 낸 카드와 머리로 한 자리를 재면 패킷에 붙은 안테나 번호가 모두 맞습니다. 초당 26패킷에서 23초 안에 끝납니다. 조용한 기기, 걸린 머리, 낮은 전압은 이유를 붙여 실패로 끝납니다. 펌웨어 에뮬레이터를 머리 대신 이어도 됩니다.
- 시뮬레이션이 만든 신호를 자료 파일로 바꿔 추정기에 넣으면 시뮬레이션과 같은 위치가 나옵니다. x86 컴퓨터에서는 방 크기 세 가지 모두 5초와 2 GB 안에 끝났습니다([표](../specs/002-switch-ring-receiver/plan.md)의 4.4절).

**아직 못 했습니다.**

- Raspberry Pi 4B와 실제 폰에서 돌려 보기. 주고받는 속도와 다시 붙기 100회의 실패 횟수도 그때 잽니다(U31). 카드를 만드는 [스크립트](pi_setup/README.md)와 폰으로 재는 [시험 페이지](phone_test/README.md)는 만들어 두었습니다.
- 실물 머리로 재기. 실물 카드로는 안테나 두 개의 위상 차를 쟀고, 스위치와 머리는 아직입니다.
- 위치 계산이 Raspberry Pi 4B에서도 5초 안에 끝나는지 재기(U30). `python3 measure_estimator_time.py`를 돌립니다. numpy만 있으면 됩니다.
- 5 GHz의 위치 계산. 지금 머리의 5 GHz 안테나 표가 없어 실패로 답합니다(U43).
- 실제 AX210으로 기기 찾기(U48). CSI용 드라이버에서 모니터 모드가 되고 CSI 기록으로 바로 돌아오는 것은 실물로 보았습니다. `list_devices.py`로 모든 채널을 훑는 것이 남았습니다.
- 실제 카메라 가려내기. 학습한 모델이 없어 규칙으로 판정하고, 규칙의 기준은 시작값입니다([ai SPEC-001](https://github.com/DeteCam/ai/blob/main/specs/001-camera-classifier/spec.md)).

만드는 순서와 규칙은 [plan.md](../specs/002-switch-ring-receiver/plan.md) 4절에, 끝났다고 보는 조건은 [tasks.md](../specs/002-switch-ring-receiver/tasks.md)에 있습니다. U로 시작하는 번호는 [위험과 확인할 것](https://github.com/DeteCam/docs/blob/main/design/위험과_확인할_것.md)의 항목입니다.
