# CSI를 받아 두 단자의 위상 차를 내는 소프트웨어

> **이 문서로 알 수 있는 것**: 공개된 프로그램과 드라이버에서 무엇을 왜 바꿨나, CM4에 설치하고 돌리는 순서, 라이선스, 확인한 것과 남은 것.
> **상태**: 2026-12-23에 CM4와 실물 AX210에서 처음 돌렸습니다. 1 m 안쪽에서 두 단자의 위상 차가 5° 안에 머물러 합격했습니다. 3 m와 6 m는 아직입니다. 숫자와 새로 알아낸 것은 [첫 관문 시험 결과](첫_관문_시험_결과.md)에 있습니다.

CSI는 무선 카드가 패킷을 받을 때마다 재는 부반송파별 세기와 위상입니다. 이 폴더는 AX210이 잰 CSI를 파일로 남기고, 패킷마다 안테나 번호를 붙여 위상 차를 계산합니다.

## 1. 무엇을 바탕으로 했나

| 맡은 일 | 바탕 | 커밋 | 라이선스 |
|---|---|---|---|
| 드라이버: 카드를 움직이고 CSI를 넘기기 | [FeitCSI-iwlwifi](https://github.com/KuskoSoft/FeitCSI-iwlwifi) | `729678ca` | GPL-2.0 |
| 프로그램: CSI를 받아 파일로 적기 | [VesperCSI](https://github.com/technicaluserx/vespercsi) 1.0.0-alpha.83 | `707e6bcc` | GPL-3.0 |
| 도구: 파일을 읽고 계산하기 | 우리가 새로 쓴 Python | 이 저장소 | 아직 안 정함 |

원본 소스는 이 저장소에 넣지 않았습니다. `fetch_sources.sh`가 위 커밋을 그대로 받아 우리 패치를 붙입니다.

## 2. 무엇을 왜 바꿨나

바쁜 채널에서 기록을 잃는 곳을 원본 코드에서 찾아 고쳤습니다. 자세한 경로와 줄 번호는 [기록이 지나는 길](기록이_지나는_길.md)에 있습니다.

| 패치 | 원래 문제 | 바꾼 뒤 |
|---|---|---|
| `driver/0001` | 알림 하나를 잃으면 멀쩡한 다음 기록까지 버림 | 덜 모인 기록만 버리고 수를 셈 |
| `driver/0001` | 조각 16개짜리 기록은 끝내 완성되지 않음 | 16개까지 받음 |
| `driver/0002` | Raspberry Pi OS의 커널에서 빌드가 끝에서 멈춤 | 커널에 없는 잠자기 기능을 부르지 않음 |
| `program/0001` | 커널의 대기 칸이 작고, 넘쳐도 알려 주지 않음 | 칸을 키우고 잃은 수를 셈 |
| `program/0002` | 멈추는 순간 아직 적지 않은 기록을 버림 | 남은 기록을 모두 적고 끝냄 |
| `program/0003` | 넓은 패킷의 큰 기록을 말없이 버림(Wi-Fi 6의 80 MHz) | 160 MHz까지 받음 |

가장 확실한 방법은 필요 없는 기록을 처음부터 만들지 않는 것입니다. 드라이버에는 펌웨어에 송신기 주소를 20개까지 알려 주는 기능이 이미 있습니다. VesperCSI는 이 기능을 쓰지 않으므로 `tools/card_filter.py`가 대신 켭니다.

## 3. 폴더

| 이름 | 내용 |
|---|---|
| `첫_관문_시험.md`, `첫_관문_시험_결과.md` | 책상 위에서 하는 첫 시험의 순서와, 실물로 잰 결과 |
| `install_csi.sh` | 아래 둘과 VesperCSI의 빌드, 설치를 한 번에 하는 스크립트 |
| `fetch_sources.sh`, `build_driver.sh` | 원본을 받아 패치하기, 드라이버 빌드 |
| `driver/`, `program/` | 드라이버 패치, 프로그램 패치와 코어 설정 |
| `tools/` | 아래 표의 Python 도구. 표준 라이브러리와 numpy만 사용 |
| `tests/` | 합성 기록으로 하는 시험, 패치 앞뒤를 견주는 시험 |
| `build/` | 받은 원본이 놓이는 곳. 저장소에는 올라가지 않음 |

| 도구 | 하는 일 |
|---|---|
| `card_filter.py` | 카드가 정한 송신기의 CSI만 만들게 하기 |
| `check_two_ports.py` | 첫 시험: 두 단자가 나오는지, 위상 차가 안정한지 보기 |
| `check_phase_direction.py` | 첫 시험: 카드가 채널 값을 적는지, 그 켤레를 적는지 보기 |
| `process_capture.py` | 기록과 스위치 기록을 합쳐 패킷마다 위상 차 내기 |
| `csi_record.py` | 파일에서 기록을 하나씩 읽기. 잘리거나 깨진 곳은 건너뜀 |
| `source_filter.py` | 이미 받은 기록에서 송신기 고르기 |
| `antenna_tagger.py` | 두 시계를 맞춰 안테나 번호 붙이기 |
| `phase_difference.py` | 기준 행을 고르고 두 단자의 비 계산하기 |
| `flip_corrector.py` | 앵커 값으로 180° 뒤집힘 되돌리기 |

## 4. CM4에 설치하기

**카드를 [microSD 준비 스크립트](../daemon/pi_setup/README.md)로 만들면 처음 켤 때 아래를 모두 저절로 합니다.** 이 절은 손으로 할 때나 도중에 멈췄을 때 봅니다.

5번부터 7번까지는 스크립트 하나로도 됩니다. 관리자가 아닌 사용자로 돌리고, 끝나면 다시 부팅합니다. 커널이나 패치가 바뀌었을 때만 다시 빌드합니다.

```
/opt/detecam/receiver/csi_capture/install_csi.sh
```

1. Raspberry Pi OS 2026-04-13 이미지를 굽습니다. `uname -r`이 `6.12.75`로 시작하는지 봅니다. 커널과 헤더가 올라가지 않게 `apt-mark hold`로 묶습니다.
2. `cmdline.txt`에 `pcie_aspm=off`를 넣습니다.
3. **CM4에는 유선 랜으로 접속합니다.** 이 드라이버는 Wi-Fi 공통 모듈(`cfg80211`)까지 바꿉니다. 그래서 CM4 내장 Wi-Fi는 올라오지 않습니다(실물로 확인). 머리 상자에 넣은 뒤에는 랜 단자 앞이 14.4 mm뿐이라 랜선을 꽂을 수 없습니다. 그때는 블루투스 네트워크(PAN)로 SSH에 들어갑니다. 내장 블루투스는 Wi-Fi와 다른 길(UART)로 이어져 있고, 드라이버를 넣은 뒤에도 서비스가 켜져 있었습니다. 노트북과 잇는 것은 Raspberry Pi 4B로 먼저 시험합니다.
4. 필요한 패키지를 설치합니다.

   ```
   sudo apt install git build-essential flex bison libnl-3-dev libnl-genl-3-dev libconfig-dev python3-numpy python3-serial iw
   ```

5. 원본을 받고 드라이버를 빌드합니다. 펌웨어는 드라이버에 든 것을 씁니다.

   ```
   ./fetch_sources.sh
   ./build_driver.sh
   sudo make -C build/feitcsi-iwlwifi install
   sudo cp build/feitcsi-iwlwifi/firmware/iwlwifi-ty-a0-gf-a0* /lib/firmware/
   ```

6. 프로그램을 빌드합니다. `make`는 관리자 권한으로 돌리면 멈춥니다. 설정에 `CONFIG_VESPERCSI_CSI_LIMITS=y`를 넣지 않습니다. 넣으면 두 단자 기록을 버립니다.

   ```
   cd build/vespercsi && ./configure --targets=vespercsi && make && sudo make install
   ```

7. 다시 부팅하고 `dmesg | grep iwlwifi`에서 펌웨어가 올라왔는지 봅니다.

## 5. 돌리기

**첫 시험.** 스위치 없이 안테나 두 개로 합니다. 명령 하나로 1분을 재고 합격인지 말해 줍니다. 준비와 차례는 [첫 관문 시험](첫_관문_시험.md)에 있습니다.

```
cd ../daemon
sudo python3 record_two_ports.py <송신기 MAC> --channel 6
```

이 명령이 하는 일을 하나씩 손으로 하면 아래와 같습니다. 원본 기록을 파일로 남겨 자세히 볼 때 씁니다. 채널과 프레임 형식은 볼 송신기에 맞춥니다.

```
sudo rfkill unblock wifi
sudo iw reg set KR
sudo python3 tools/card_filter.py <송신기 MAC>
sudo vespercsi -i <카드 MAC> -f 2437 -w 20 -F HT -u -c program/runners.conf -o first.csi
python3 tools/check_two_ports.py first.csi --source <송신기 MAC>
```

- Wi-Fi가 꺼져 있으면(`rfkill`에서 `blocked`) `vespercsi`는 채널을 맞추지 못한 채 끝없이 기다립니다. 그래서 첫 줄에서 풉니다.
- 1분쯤 뒤 Ctrl-C로 멈춥니다. 끝에 잃은 기록의 수가 나옵니다.
- 파일 이름은 매번 새로 짓습니다. 있는 이름을 쓰면 그 뒤에 이어 적습니다.
- `-u`를 빼면 정한 형식과 다른 기록을 말없이 버립니다.
- 드라이버가 버린 기록의 수는 `/sys/kernel/debug/iwlwifi/<장치>/iwlmvm/csi_incomplete`에 있습니다.

`check_two_ports.py`는 [스펙](../specs/002-switch-ring-receiver/spec.md)의 두 기준을 잽니다. 두 단자 기록이 초당 30개 이상인지(FR-1), 위상 차가 1분 동안 5° 안인지(FR-2)입니다. 기준 행은 두 규칙으로 각각 계산해 보여 줍니다.

위상 차는 두 값으로 봅니다. `spread`는 기록 전체의 표준편차입니다. `drift`(코드 이름 `drift_deg`)는 1초 평균이 기록 동안 움직인 폭입니다. 둘 다 5° 이하면 `steady`, 하나라도 넘으면 `NOT STEADY`라고 나옵니다. 천천히 도는 위상은 표준편차만으로는 걸러지지 않아 폭을 함께 봅니다. 기록이 55초보다 짧으면 판정하지 않습니다. 셈법의 기준은 [만드는 순서](../specs/002-switch-ring-receiver/plan.md) 2.1절입니다.

**위상의 방향.** 공유기를 40 MHz로 바꾸고 1분쯤 받아 아래처럼 봅니다. `record_two_ports.py`를 `--width 40+`로 돌려도 같은 답이 나옵니다. 공개 표본은 채널 값의 켤레였고, 수신기 프로그램은 켤레로 보고 읽습니다. 다르게 나오면 `daemon/detecam/responses.py`의 `CONJUGATED`를 바꿉니다.

```
sudo vespercsi -i <카드 MAC> -f 2437 -w 40 -F HT -u -c program/runners.conf -o wide.csi
python3 tools/check_phase_direction.py wide.csi
```

**스위치와 함께.** `firmware/host/head_link.py`의 `switch()`가 돌려준 `time`과 `state`를 `switches.csv`에 `time_s,state`로 적습니다. `HeadLink`의 시계는 기본값 `time.time`을 그대로 씁니다. 재는 동안 CM4의 시계를 고치지 않습니다.

```
python3 tools/process_capture.py room.csi --switches switches.csv --source <카메라 MAC> --anchor 0.30-0.15j --out packets.csv
```

- `--anchor`는 보정 때 저장한 앵커 값입니다. 빼면 전체 위상이 함께 180° 틀릴 수 있습니다.
- `packets.csv`에는 MAC 주소 대신 `--source`에 적은 순서가 번호로 들어갑니다.
- **`.csi` 파일에는 다른 사람 기기의 MAC 주소가 들어 있습니다.** 저장소에 올리지 않습니다.

## 6. 계산하는 규칙

1. **안테나 번호.** 프로그램이 적은 시각은 기록이 대기한 만큼 늦습니다. 카드의 µs 시계는 늦지 않으므로, 앞뒤 2.5초에서 가장 덜 늦은 패킷에 두 시계를 맞춥니다. 전환 앞뒤 10 ms에 온 패킷은 버립니다. 이 폭은 `--guard-ms`로 바꿉니다. 기록이 늦게 도착하면 20 ms까지 늘립니다. 재는 도중의 규칙은 데몬의 [재는 순서와 기록 파일](../daemon/재는_순서와_기록_파일.md)에 있습니다.
2. **기준 행.** 단자 A는 기준 안테나, 단자 B는 스위치와 앵커입니다. 감쇠기로 A를 늘 더 세게 만들었으므로 센 행을 기준으로 읽습니다. **실물에서는 이 규칙이 맞지 않습니다.** 카드가 두 행의 크기를 맞춰 내주므로 CSI의 크기로는 센 단자를 알 수 없습니다. 센 단자의 행이 먼저 나오므로 머리글의 RSSI와 증폭 값으로 고르게 바꿉니다([이유](첫_관문_시험_결과.md) 3절). 바꿀 때까지는 `--reference-row 0`이 센 단자의 행입니다.
3. **위상 차와 세기 비.** 부반송파마다 스위치 행에 기준 행의 켤레를 곱해 평균하고, 기준 행의 세기로 나눕니다.
4. **180° 뒤집힘.** 카드는 패킷마다 부호를 뒤집을 수 있습니다. 앵커는 회로 안에서 단자 B에 섞은 기준 신호입니다. 고리 안테나보다 세므로 앵커에 가까운 부호를 고릅니다. 앵커보다 센 신호가 들어온 포트에서는 틀릴 수 있습니다. 지금 머리에서 맞게 고른 비율은 약 93%로(계산값) 기준 95%(FR-4)에 못 미칩니다. 실물의 뒤집힘은 1초에 2번 아래로 드물었으므로, 앞뒤 패킷의 부호를 함께 보는 방법으로 바꿉니다.
5. **고리 안테나만 남기기.** 모두 끔 상태에서 잰 앵커 값을 뺍니다.

## 7. 시험

```
python3 -m unittest discover tests
```

`./fetch_sources.sh`를 먼저 하면 패치 앞뒤의 원본 코드도 함께 견줍니다. 공개 표본으로 파서를 시험하려면 환경 변수 `CSI_SAMPLES`에 표본 폴더를 넣습니다. 표본은 [CSIKit](https://github.com/Gi-z/CSIKit/tree/d2705ab65d179732ec53627469371f23b34e0d7f/CSIKit/data/feitcsi)에 있고, 다른 사람 기기의 MAC 주소가 들어 있어 여기에 복사하지 않았습니다.

## 8. 라이선스

- 패치는 고친 파일의 라이선스를 그대로 따릅니다. 드라이버는 GPL-2.0, 프로그램은 GPL-3.0입니다. 원본의 저작권 표시는 지우지 않습니다.
- VesperCSI는 TechnicalUserX가 만들었고 Miroslav Hutar의 FeitCSI에서 갈라져 나왔습니다. FeitCSI-iwlwifi는 인텔의 iwlwifi를 Miroslav Hutar가 고친 것입니다.
- 패치마다 바꾼 사람과 날짜, 바탕 커밋을 적었습니다.
- 빌드한 프로그램이나 microSD 이미지를 남에게 주면 소스도 줘야 합니다. 원본 커밋, 패치, 빌드 스크립트를 함께 줍니다.
- Python 도구에는 GPL 코드를 옮겨 적지 않았습니다. 이 저장소의 라이선스는 아직 정하지 않았습니다.
- 발표 자료에는 FeitCSI 저자가 부탁한 인용을 넣습니다. "Miroslav Hutar, Peter Brida and Juraj Machaj. FeitCSI, the 802.11 CSI tool."

## 9. 확인한 것과 남은 것

**실물에서 확인했습니다**(CM4, AX210, 펌웨어 -89. 숫자는 [결과](첫_관문_시험_결과.md)에 있습니다).

- 두 패치를 붙인 드라이버와 VesperCSI가 CM4에서 빌드되고 돕니다. 이날의 모든 기록에서 잃은 기록이 0개였습니다.
- AX210이 두 단자 기록을 냅니다. 1 m 안쪽에서 위상 차가 1분 동안 5° 안에 머뭅니다.
- 주소 거르기가 다른 기기의 기록을 없앱니다.
- 두 행은 신호가 센 단자부터 나옵니다(U13).
- 모니터 모드로 갔다가 다시 부팅하지 않고 CSI 기록으로 돌아옵니다(U48).
- 가장 늦은 기록도 5.9 ms 안에 왔습니다. 버리는 폭 10 ms로 넉넉합니다.

**PC에서 확인했습니다.**

- 드라이버의 조립 코드와 VesperCSI의 기록 코드를 떼어 내 돌렸습니다. 기록 5개에서 조각 하나를 잃으면 원본은 3개, 고친 것은 4개를 넘깁니다. 기록 9,000개를 넣고 멈추면 원본은 일부를 버리고, 고친 것은 모두 적습니다. 80 MHz와 160 MHz의 Wi-Fi 6 기록 50개씩을 넣으면 원본은 하나도 적지 않고, 고친 것은 모두 적습니다.
- 파서가 공개 표본 319개를 모두 읽습니다. 어느 카드로 받은 표본인지는 적혀 있지 않습니다. 이 표본의 위상은 채널 값의 켤레이고, 파일럿 부반송파의 칸은 0입니다.

**아직 모릅니다.**

- 3 m와 6 m에서도 위상 차가 안정한지.
- 기록의 0번 단자가 카드의 어느 단자인지, 40 MHz 기록이 채널 값인지 그 켤레인지.
- 데몬이 다른 일을 함께 할 때도 버리는 폭 10 ms와 코어 배정이 맞는지. 코어 배정은 시작값입니다.
- CM4 내장 블루투스가 재는 동안 폰과 이어져 있어도 측정이 같은지(U7).
