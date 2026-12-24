# 라즈베리파이 microSD 준비

> **이 문서로 알 수 있는 것**: 화면과 키보드 없이 Raspberry Pi를 수신기로 만드는 법. 카드를 굽고, 노트북에서 스크립트를 한 번 돌리고, 꽂아서 켭니다.
> **상태**: 2026-12-23에 CM4용 카드를 굽고, 화면 없이 켜서 수신기 프로그램과 CSI 드라이버까지 넣어 보았습니다. 4B용 카드로는 아직 켜 보지 않았습니다. 확인한 것과 남은 것은 8절에 있습니다.

카드는 두 가지로 만들 수 있습니다.

| 역할 | 보드 | 켜면 하는 일 |
|---|---|---|
| `fake-receiver` | Raspberry Pi 4B | 가짜 수신기를 돌립니다. 수신기 없이 앱을 만들 때 씁니다([데몬 README](../README.md)) |
| `receiver` | CM4 | 진짜 수신기를 돌립니다. 커널을 묶고, CSI 드라이버와 프로그램까지 넣습니다 |

AX210을 처음 시험할 때는 [첫 관문 시험](../../csi_capture/첫_관문_시험.md)을 따라 합니다. 카드 굽기부터 부품 꽂기, 재기까지 한 차례로 이어져 있습니다.

## 1. 준비물

- Raspberry Pi 4B(또는 캐리어 보드에 얹은 CM4)와 전원
- microSD 카드(16 GB 이상)와 카드 리더. **카드에 있던 것은 모두 지워집니다.**
- 인터넷이 되는 공유기와 랜선. 처음 켤 때 프로그램을 내려받습니다.
- 우분투 노트북과 `git`. 카드는 우분투에 들어 있는 "디스크" 앱이나 [Raspberry Pi Imager](https://www.raspberrypi.com/software/)로 굽습니다.

노트북에 SSH 키가 없으면 만듭니다. `ls ~/.ssh/*.pub`에 아무것도 안 나오면 없는 것입니다. 비밀번호로는 접속할 수 없으므로 꼭 필요합니다.

```
ssh-keygen -t ed25519
```

## 2. 카드 굽기

**CM4용은 2026-04-13판이어야 합니다.** 저장소에 넣어 둔 CSI 드라이버는 그 판의 커널(6.12.75)에서만 돕니다. 지금 판은 커널이 6.18입니다.

1. [이미지 파일](https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-04-14/2026-04-13-raspios-trixie-arm64-lite.img.xz)을 받습니다(563 MB). 4B에도 이 파일을 쓸 수 있습니다.
2. "디스크" 앱을 열고 왼쪽에서 microSD 카드를 고릅니다. 용량을 보고 노트북의 디스크가 아닌지 확인합니다.
3. 오른쪽 위 점 세 개에서 "디스크 이미지 복구…"를 고릅니다. 받은 파일을 그대로 고르고 "복구 시작…"을 누릅니다. 압축은 풀지 않아도 됩니다. 노트북의 로그인 암호를 물으면 넣습니다.
4. 다 구우면 카드를 뺐다가 다시 꽂습니다. 파일 관리자에 `bootfs`가 보이면 됩니다.

Imager로 구울 때는 같은 파일을 "사용자 정의 이미지"로 고릅니다. Imager가 설정을 묻는 화면은 건너뜁니다. 설정은 3절의 스크립트가 넣습니다. 4B는 Imager 목록에 있는 지금 판의 Raspberry Pi OS **Lite (64-bit)** 를 써도 됩니다.

## 3. 스크립트 돌리기

노트북에서 돌립니다. `sudo`는 붙이지 않습니다.

```
git clone https://github.com/DeteCam/receiver.git
cd receiver
python3 daemon/pi_setup/prepare_card.py --role fake-receiver
```

CM4용 카드는 끝을 `--role receiver`로 바꿉니다. 저장소를 전에 받아 두었으면 `git pull`로 새로 고칩니다.

- 스크립트는 노트북에 꽂힌 카드의 `bootfs`를 스스로 찾아 거기에만 씁니다. Raspberry Pi OS Lite의 카드가 아니면 아무것도 쓰지 않고 멈춥니다.
- 카드가 둘 꽂혀 있거나 찾지 못하면 멈춥니다. 그때는 폴더를 직접 적습니다. 예: `prepare_card.py /media/$USER/bootfs --role receiver`. 우분투 26.04에서는 `/run/media/$USER/bootfs`입니다.
- **화면에 나온 6자리 번호를 받침 밑에 적습니다.** 앱이 수신기에 붙을 때 물어보는 번호이고, 다시 보여 주지 않습니다. 잊었으면 스크립트를 다시 돌려 새 번호를 받습니다.
- 라즈베리파이는 지금 노트북에 있는 커밋을 GitHub에서 받습니다. 아직 올리지 않은 커밋이면 멈추고 알려 줍니다.

| 옵션 | 뜻 |
|---|---|
| `--serial DC-02` | 일련번호. 앱에는 `DeteCam DC-02`로 보입니다. 빼면 가짜는 `DC-FAKE`, 진짜는 `DC-01` |
| `--pin 482913` | 받침 밑에 이미 적은 번호가 있을 때 그대로 씁니다 |
| `--wifi 이름` | 랜선 대신 Wi-Fi로도 잇습니다. 4B만 됩니다. 비밀번호는 따로 물어봅니다 |
| `--scenario 파일` | 가짜 수신기가 흉내 낼 시나리오. `daemon/scenarios/`의 파일 이름 |
| `--commit 번호` | 다른 커밋을 넣습니다 |
| `--ssh-key 파일.pub` | `~/.ssh`에 없는 공개키를 씁니다 |

**Wi-Fi 비밀번호는 카드에 그대로 적힙니다.** 처음 켜서 설치가 끝나면, 아무 컴퓨터에서나 읽히는 `bootfs`에서는 지우고 관리자만 읽는 곳(`/etc/netplan`)에만 남깁니다. 지운 파일도 복구 프로그램으로는 읽힐 수 있으니, 카드를 남에게 줄 때는 새로 굽습니다.

## 4. 켜기

1. 파일 관리자에서 카드를 꺼내기(eject) 한 뒤 뽑습니다.
2. 카드를 Raspberry Pi에 꽂고, 랜선을 꽂고, 전원을 넣습니다. **CM4 보드는 먼저 BOOT 스위치가 OFF인지 봅니다.** 금색 HDMI 단자 옆의 작은 미닫이 스위치입니다. ON이면 카드를 읽지 않습니다.
3. 저절로 설정하고 프로그램을 받아 설치합니다. 네트워크가 끊기거나 도중에 전원이 꺼져도 다시 이어서 합니다.
   - 켠 뒤 3분쯤 걸립니다(추정). CM4는 저장소에 든 CSI 드라이버를 넣고 그 자리에서 바꿉니다. 다시 켜지지 않습니다. 끝날 때까지 전원을 빼지 않습니다.
4. 노트북에서 들어가 봅니다. 노트북은 같은 공유기에 붙어 있어야 합니다.

   ```
   ssh detecam@detecam-fake.local
   journalctl -fu detecam-setup
   ```

   `detecam-fake`는 일련번호가 `DC-FAKE`일 때의 이름입니다. `DC-01`이면 `detecam-01`입니다. 스크립트가 끝날 때 맞는 명령을 보여 줍니다.
5. `Done. detecam-receiver.service is active.`가 나오면 끝입니다. 폰의 블루투스 찾기나 앱에 `DeteCam DC-FAKE`가 보이는지 확인합니다.

프로그램을 새 판으로 바꿀 때는 카드를 다시 굽지 않아도 됩니다. Raspberry Pi에서 이렇게 합니다.

```
sudo detecam-install-receiver main
```

## 5. CM4에서 손으로 할 일

아래는 실물에서 확인한 뒤에 할 일이라 스크립트가 하지 않습니다. 차례대로 합니다.

1. 커널이 맞는지 봅니다. `uname -r`이 `6.12.75`로 시작해야 합니다. `apt-mark showhold`에 `linux-image`와 `linux-headers`가 있어야 합니다.
2. `lspci`에 AX210이 보이는지 봅니다. `pcie_aspm=off`는 스크립트가 이미 넣었습니다.
3. CSI 드라이버가 들어갔는지 봅니다. `/opt/detecam/receiver/csi_capture/install_csi.sh`를 `sudo` 없이 다시 돌립니다. `already installed`가 나오면 된 것입니다. 처음 켤 때 실패했으면 이 명령이 다시 설치하고 이유를 보여 줍니다. 그때 `the AX210 is ready`가 나오면 바로 쓸 수 있습니다.
4. 상자에 넣기 전에 6절의 블루투스 네트워크를 켭니다. 그러면 상자를 닫은 뒤에도 랜선 없이 들어갈 수 있습니다.
5. 여기까지 되면 카드를 통째로 복사해 둡니다. 방법은 [처음 켜기와 점검](../../hardware/처음_켜기와_점검.md) 3.8절에 있습니다. 루트를 읽기 전용으로 바꾸는 일은 그다음입니다([할 일](../../specs/002-switch-ring-receiver/tasks.md)).

- 데몬은 처음 켤 때부터 돕니다. 드라이버가 들어가기 전에는 재지 못하고, 앱의 상태 화면에 AX210이 고장으로 나옵니다.
- 무선 카드는 한 번에 한 프로그램만 쓸 수 있습니다. CSI 프로그램이나 `list_devices.py`를 손으로 돌릴 때는 `sudo systemctl stop detecam-receiver`로 데몬부터 멈춥니다. `record_two_ports.py`는 스스로 멈춥니다.
- 설치 스크립트는 네트워크 관리 프로그램(NetworkManager)이 AX210을 쓰지 않게 해 둡니다. 설정은 `/etc/NetworkManager/conf.d/90-detecam.conf`에 있습니다.
- CM4를 가짜 수신기로 쓰려면 `--role fake-receiver`로 카드를 만듭니다.
- 코어를 나누는 설정은 [`runners.conf`](../../csi_capture/program/runners.conf)에 시작값이 있습니다. 재 보고 정합니다.

## 6. 블루투스로 SSH 들어가기

블루투스 네트워크(PAN)를 켜면 랜선 없이 노트북에서 SSH로 들어갑니다. 앱이 쓰는 것과 같은 블루투스 장치를 함께 씁니다. 앱은 저전력 블루투스(BLE)를, PAN은 클래식 블루투스를 씁니다. 그래서 `/etc/bluetooth/main.conf`에 `ControllerMode = le`를 넣으면 안 됩니다.

**수신기에서.** 랜선으로 SSH에 들어가 한 번만 합니다. 노트북을 옆에 둡니다.

```
sudo /opt/detecam/receiver/daemon/pi_setup/enable_bluetooth_network.sh
```

`Controller` 뒤에 나온 주소를 적어 둡니다. 스크립트는 노트북이 짝지을 때까지 기다립니다.

**노트북에서.** 다른 터미널을 열어 `bluetoothctl`을 켜고 한 줄씩 넣습니다. `주소`는 위에서 본 값으로 바꿉니다. `scan` 다음에는 그 주소가 보일 때까지 기다립니다.

```
pairable on
scan bredr
pair 주소
trust 주소
quit
```

이어서 노트북에 연결을 하나 만듭니다.

```
nmcli connection add type bluetooth con-name detecam ifname '*' bluetooth.type panu bluetooth.bdaddr 주소
```

수신기의 화면으로 돌아가 Enter를 누릅니다. 그다음부터는 노트북에서 이것만 하면 됩니다.

```
nmcli connection up detecam
ssh detecam@10.55.0.1
```

- 랜선을 뺀 채로 수신기를 껐다 켜고 다시 들어가 봅니다. 이것이 안 되면 조립한 뒤에는 상자 앞벽의 창으로 랜선을 꽂습니다.
- 데몬이 멈춰 있어도 붙습니다. 하지만 수신기의 블루투스 서비스를 다시 켜면 네트워크가 닫힌 채로 남습니다. 수신기를 껐다 켜거나 `sudo nmcli connection up detecam-bluetooth`로 다시 엽니다.
- 노트북이 붙어 있어도 앱은 그대로 쓸 수 있습니다. 데몬은 폰만 셉니다.
- 재는 동안 데몬은 폰과의 연결과 광고를 끄지만 노트북은 끊지 않습니다. 붙어 있으면 측정에 섞일 수 있으므로, 제대로 잴 때는 `nmcli connection down detecam`으로 끊습니다. 끊지 않고 재면 로그에 경고가 남습니다.
- 수신기에는 화면이 없어 누구나 짝지을 수 있습니다. 하지만 짝지은 것만으로는 이 네트워크에 붙지 못합니다. 스크립트에서 Enter를 누를 때 짝지어져 있던 기기만 믿는 기기로 등록됩니다. 붙은 뒤에도 SSH 키가 있어야 들어갑니다.

## 7. 안 될 때

| 보이는 것 | 볼 것 |
|---|---|
| `ssh`가 이름을 못 찾는다 | 공유기 관리 화면에서 `detecam`으로 시작하는 기기의 IP를 찾아 `ssh detecam@IP`로 들어갑니다. 노트북과 같은 공유기인지 봅니다 |
| 공유기에도 안 보인다 | CM4 보드면 **BOOT 스위치가 OFF인지** 봅니다. ON이면 카드를 읽지 않고 멈춰 있습니다. OFF인데도 안 보이면 랜 단자의 불을 봅니다. 켜고 몇 분이 지나도 그대로면 전원을 껐다 켭니다. 처음 켤 때 설정을 못 읽는 [알려진 문제](https://github.com/RPi-Distro/rpi-cloud-init-mods/issues/2)가 있습니다 |
| `Permission denied (publickey)` | 카드를 만든 노트북이 맞는지 봅니다. 아니면 그 노트북에서 스크립트를 다시 돌립니다 |
| `detecam-setup`이 되풀이해 실패한다 | `journalctl -u detecam-setup`의 마지막 줄을 봅니다. 인터넷이 안 되거나 시계가 맞지 않으면 30초마다 다시 합니다 |
| 설치는 끝났는데 앱에 안 보인다 | `systemctl status detecam-receiver bluetooth`와 `journalctl -u detecam-receiver`를 봅니다. `rfkill`에서 `bluetooth`가 `blocked`이면 `sudo rfkill unblock bluetooth`로 풉니다 |
| 앱에 기기가 하나도 안 나온다 | `journalctl -u detecam-receiver`에서 `a scan failed` 아래를 봅니다. `no AX210`이면 `lspci`에 카드가 보이는지부터 봅니다 |
| 설정을 바꾸고 싶다 | 카드를 노트북에 꽂고 3절을 다시 합니다. 새로 굽지 않아도 됩니다. 다음에 켤 때 처음부터 다시 설정합니다. 시나리오만 바꿀 때는 아래의 방법이 빠릅니다 |

가짜 수신기의 시나리오는 `/etc/default/detecam-receiver`의 `OPTIONS`에 적혀 있습니다. Raspberry Pi에서 `sudo nano /etc/default/detecam-receiver`로 고치고 `sudo systemctl restart detecam-receiver`를 합니다. 빨리 돌리려면 같은 줄 끝에 `--speed 10`을 붙입니다.

로그는 껐다 켜도 남습니다. 앞서 켰을 때의 로그는 `journalctl -b -1`로 봅니다.

## 8. 확인한 것과 남은 것

이 이미지가 처음 켤 때 `bootfs`의 `user-data`, `meta-data`, `network-config`를 읽는다는 것(cloud-init)은 [Raspberry Pi의 글](https://www.raspberrypi.com/news/cloud-init-on-raspberry-pi-os/)과 이미지를 만드는 [pi-gen](https://github.com/RPi-Distro/pi-gen/tree/2026-04-13-raspios-trixie-arm64/stage2/04-cloud-init)의 소스에서 확인했습니다.

**실물로 확인했습니다.**

- CM4가 화면 없이 처음 켜져 저절로 설정하고, 프로그램을 내려받고, CSI 드라이버를 빌드했습니다. 켠 뒤 9분쯤 걸렸고 그 가운데 6분이 빌드였습니다. 지금은 그때 빌드한 드라이버를 저장소에서 받아 넣습니다.
- 드라이버를 넣은 뒤에도 내장 블루투스 서비스가 켜져 있습니다. 내장 Wi-Fi는 올라오지 않습니다.
- 다시 켤 때 한 번 멈춘 채 돌아오지 않았습니다. 전원을 뺐다 꽂으니 켜졌습니다. 이유는 아직 모릅니다. 그래서 드라이버를 넣은 뒤 다시 켜지 않고 그 자리에서 바꾸게 고쳤습니다. 손으로 바꿔 보니 5초쯤 걸렸습니다.
- 처음 켰을 때의 로그가 그다음에 켰을 때 남아 있지 않았습니다. 설치 전의 로그는 메모리에만 있기 때문입니다. 이제 설치 스크립트가 그 로그도 카드로 옮깁니다.
- 16 GB 카드에 이미지를 쓰고 다시 읽으니 원본과 같았습니다. 쓰는 데 3분 19초 걸렸습니다. "디스크" 앱이 쓰는 서비스(udisks)로 썼습니다. 이어서 스크립트가 그 카드에 설정을 모두 넣었습니다(우분투 26.04 노트북).

**컴퓨터 안의 시험으로 확인했습니다.**

- 이미지의 원래 부트 파일에 스크립트를 돌린 결과를 cloud-init 26.2가 받아들입니다. 가상 컴퓨터(우분투)에서 첫 부팅 단계를 돌리면 사용자, 키, 호스트 이름, 설치 서비스가 만들어집니다. 두 번째 부팅에서는 아무것도 바꾸지 않습니다.
- 설치 스크립트가 GitHub에서 필요한 폴더만 받습니다. 나머지 단계는 흉내 낸 명령으로 돌렸습니다. CSI 드라이버를 넣지 못해도 데몬은 켜지고, 실패했다고 알립니다.
- 데몬은 Debian 13에 든 것과 같은 판의 블루투스 라이브러리(dbus-fast 2.44.1)로 가상 블루투스 시험을 통과했습니다. BlueZ는 5.72와 5.85로 시험했고, Debian 13에 든 판은 그 사이입니다.
- 6절의 차례를 가상 블루투스 장치 두 개로 해 보았습니다(BlueZ 5.72, NetworkManager 1.46). 가짜 수신기가 광고하는 동안 노트북 쪽이 짝짓고, 주소를 받고, 파일을 받았습니다. 데몬을 멈춘 뒤에도 다시 붙었습니다. SSH 접속은 해 보지 않았습니다.

**아직 모릅니다.**

- 저장소의 드라이버를 넣는 새 설치가 실물 CM4에서 처음부터 끝까지 되는지, 얼마나 걸리는지
- 4B가 화면 없이 처음 켜져 광고까지 가는지, 얼마나 걸리는지
- 노트북이 실제 블루투스로 붙는지, 앱과 함께 쓸 때 느려지는지
- CM4의 내장 블루투스가 폰과 이어지는지

시험은 `daemon/`에서 `python3 -m unittest tests/test_pi_setup.py`로 돌립니다. `cloud-init`이 깔려 있으면 카드의 파일도 함께 검사합니다.
