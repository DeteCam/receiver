# 시뮬레이션 (`simulation/`)

**이 폴더의 숫자는 모두 시뮬레이션(계산값)이며 실측이 아니다.** 설계를 고르는 근거로만 쓰고 "성능"이나 "목표 달성"으로 쓰지 않는다. 규칙은 [docs/AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md) 5장이다. 계획서를 결과 전에 고정하고, 시드 3개 이상, 방마다 카메라 40곳 이상으로 돌리고, 결과를 본 뒤 더한 것은 "사후 추가"로 표시한다.

마지막 수정: 2026-12-22

## 1. 무엇이 있나

지금 만드는 수신기와 가장 가까운 3차원 계산 하나와, 그 위에서 돌린 계산(머리 덮개, 체인 B 잡음 민감도, 시험실 의심 책상 채점, 시험실 행 가르기 규칙과 U38 사다리, 핵심 위험 빠른 어림)만 있다. 그 밖의 계산은 2026-12-13에 모두 지웠다.

| 항목 | 내용 |
|---|---|
| 머리 | 기울인 지그재그 두 단(XT40W40). 필름 안테나 16개와 가운데 기준 안테나, 안테나 케이블, 상자 안 부품의 금속을 넣은 NEC2 모형이다(`localization_3d/head_antenna_nec2.py`의 배치 `xrk2j`, 안테나 표 이름 `d120_16xrk2j`) |
| 설정 | `XT40W40r_p2`. 끄덕이는 자세 0° · +40° · −40°, 두 편파 추정기(`localization_3d/head_config.py`) |
| 방 | 실제와 비슷하게 만든 방 17개(숙박 7, 화장실 4, 탈의실 5, 목욕탕 1). 사람 없음, 방마다 카메라 40곳, 시드 3개. 시험실 3개(사람 착석)는 시험실 채점에만 쓴다 |
| 전파 | Sionna RT 광선 추적(반사 4회까지, 투과, 회절, 난반사), 2.437 GHz |
| 채점 | 위치는 3차원 거리, 방향은 방위각과 고각 |
| 재는 절차 | 벽 · 가구 위 네 자리(`localization_3d/run_room_localization.py`), 다가가 재기(`localization_3d/run_move_closer.py`) |
| 머리 덮개 | 덮개 H21을 씌우면 안테나 응답과 위치 추정이 얼마나 바뀌는지(`head_cover/`, Meep FDTD) |

결과 문서는 아래와 같다.

- [시뮬레이션_방_그림.md](시뮬레이션_방_그림.md): 계산에 쓴 방 20개(방 17개와 시험실 3개)가 어떻게 생겼는지 보여 주는 그림과, 계산을 어떻게 했는지 · 오차가 어디서 오는지를 쉬운 말로 적은 설명. 방 정의 코드에서 그대로 그린 그림이며 사진이나 실측이 아니다. 2026-12-22.
- [3차원_최선_구조_결과.md](3차원_최선_구조_결과.md): 3차원 위치 오차를 줄이는 방법(다가가 재기, 멈춤 규칙, 케이블과 부품 금속 모형)과 머리 XT40W40을 고른 판정(17절). 2026-12-01~02.
- [머리_덮개_결과.md](머리_덮개_결과.md): 머리 덮개 H21의 영향. 2026-12-08에 계산했고, 덮개를 치마 모양으로 바꾼 뒤 12-13에 다시 확인했다.
- [계획_2026-12-16_체인_B_잡음_민감도.md](계획_2026-12-16_체인_B_잡음_민감도.md): 체인 B의 잡음(감쇠기 2와 카메라 세기)이 위치 추정에 주는 영향. 계획서와 결과가 한 문서에 있다.
- [계획_2026-12-16_시험실_책상_채점.md](계획_2026-12-16_시험실_책상_채점.md): 시험실(사람 착석)에서 진짜 책상이 의심 책상 3곳 안에 드는 비율(G4 지표)을 지금 머리로 다시 매긴 것과, 3차원 오차가 큰 까닭(사람 가림 · 반사 · 거리), 가구 위 자리, 평평한 고리와의 비교. 계획서와 결과가 한 문서에 있다.
- [계획_2026-12-18_행_가르기_규칙과_U38_사다리.md](계획_2026-12-18_행_가르기_규칙과_U38_사다리.md): 시험실(사람 착석, 앞벽 두 자리)에서 CSI 두 행을 가르는 규칙 세 가지와 패킷 합치기 두 가지를 견준 것(지금 규칙을 그대로 둠)과, 현실 조건의 요소를 하나씩 설계 값으로 되돌려 지금 머리와 평평한 고리의 차이(docs 현재_방향 U38)가 어디서 나는지 본 사다리. 계획서와 결과가 한 문서에 있다.
- [계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md](계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md): 바깥 종합 감사 보고서(2026-12-22)에서 맞다고 판정한 계산 코드 오류 네 가지(추정기가 끄덕임 고리 이동을 버림, 보정 오차를 자리마다 새로 뽑음, 숨김 상자가 가구 상자에 섞임, U38 사다리의 빈 두 칸)의 고침과 작은 확인 두 가지의 결과, 고친 뒤 다시 할 계산 네 가지의 판정 기준. 다시 할 계산은 아직 돌리지 않았고, 새 키의 기본값은 모두 옛 동작이다.
- [계획_2026-12-22_평평한_고리와_지금_머리_비교.md](계획_2026-12-22_평평한_고리와_지금_머리_비교.md): 지금 머리와 평평한 고리 가운데 어느 쪽이 3차원 위치를 더 잘 찾는지를 같은 방 · 같은 절차 · 같은 지표로 견주는 계획(옛 방식과 바로잡은 방식, 설계 조건과 현실 조건, 결과 전에 고정한 판정 기준)과, 그 전에 고친 구면파 합성의 확인. 결과(2026-12-22, 계산값, 2.4 GHz, 사람 없는 방, 따로 둔 방 8개 · 카메라 960대, 다가가 재기 자리 4곳): 바로잡은 방식의 3차원 0.5 m 안 비율이 설계 조건에서 80.8% 대 78.2%(+2.6%p, 95% 구간 +0.9 ~ +4.1, 8방 중 6방), 현실 조건에서 76.9% 대 76.9%(0.0%p, −2.9 ~ +2.9)다. 미리 정한 기준(+3.0%p 이상 · 구간 아래 끝 0 초과 · 6방 이상)으로 두 조건 모두 "가를 수 없다"(9.3 · 9.4절). 옛 방식의 현실 조건도 75.8% 대 75.1%(+0.7%p, −2.0 ~ +3.4, 5방)로 "가를 수 없다"(9.5절). 시험실(사람 착석 3방, 앞벽 두 자리, 카메라 360대, 다가가 재기 없음)에서는 3차원 0.5 m 안이 네 벌 모두 지금 머리가 높거나 같고(바로잡은 방식 · 현실 조건 23.3% 대 16.9%, +6.4%p, −0.8 ~ +14.2) 구간이 0을 포함하거나 0에 닿는다. 미리 정한 시험실 주 지표(의심 책상 3곳 안)는 바로잡은 방식 · 현실 조건에서 86.7% 대 91.4%(−4.7%p, −10.0 ~ −0.3, 3방 모두)로 "평평한 고리가 낫다", 나머지 세 벌은 "가를 수 없다"(9.6절). 구면파 조향 보조 묶음은 끝내지 않고 멈췄다. 사용자 결정(2026-12-22): 머리는 지금 머리를 그대로 두고, 앞으로의 비교는 시험실도 3차원 위치를 기준으로 본다(9.7절).
- [results/hardware_risk_sweep_single_site.txt](results/hardware_risk_sweep_single_site.txt): 핵심 위험 네 가지의 빠른 어림(평면파 한 자리, 방 반사 없음, docs AGENTS.md 5.3절의 빠른 확인) 출력 원본. 읽는 법은 docs [research/핵심_위험_네_가지_점검.md](https://github.com/DeteCam/docs/blob/main/research/핵심_위험_네_가지_점검.md) 5절에 있다.

지금 고른 설계와 결정 이력은 [docs/현재_방향.md](https://github.com/DeteCam/docs/blob/main/현재_방향.md)와 [docs/인수인계.md](https://github.com/DeteCam/docs/blob/main/인수인계.md)에 있다.

### 지운 계산

머리를 고르기까지 거친 계산은 코드, 계획서, 결과 문서, 결과 표를 모두 지웠다. 그 계산에서 나와 지금 설계에 남아 있는 결론과 기록이 있는 곳은 아래와 같다. 기록은 지우기 직전 커밋 [`f446f4a`](https://github.com/DeteCam/receiver/tree/f446f4a/sim)의 `sim/` 폴더에 있다.

| 지운 계산 | 지금 설계에 남은 결론 | 기록(커밋 `f446f4a`) |
|---|---|---|
| 고리 대 레거시 돌판 (11-26) | 한 자리 방위각이 고리 8.4°, 돌판 18.3°였다. 고리(위상) 방식을 쓴다 | `plan_20261126_plate.md` |
| 실제와 비슷한 방 16개 (11-26) | 체인 B 입력에 6 dB 감쇠기를 넣고 "센 쪽이 기준 체인" 규칙을 쓴다 | `실제-방-시뮬레이션-결과.md` |
| 안테나 케이블 배선 (11-27) | 기준 안테나를 고리 가운데에 두고, 케이블을 소자가 있는 면 안에서 뒤쪽으로 모아 내린다(등뼈 배선) | `안테나-케이블-배선-결과.md` |
| 남은 위험 점검 (11-27) | 스위치 17상태, 5패킷마다 넘어가기, 가드 10 ms. 끄덕일 때 고리 중심이 움직이는 것을 추정기에 넣는다 | `위험-점검-결과.md` |
| 외형 변경 점검 (11-27) | 받침 안 보조배터리와 구동 탑 안 감속기 · 모터는 2.4 GHz에서 통과했다(평평한 고리 머리로 한 계산). 5 GHz는 받침 금속 때문에 경계에서 불합격 사이였다 | `외형-변경-점검-결과.md` |
| 3차원 채점과 머리 후보 16가지 (11-30) | 모터 없는 머리는 방위각이 나빠 떨어졌다. 지그재그와 끄덕이기가 3차원에서 유리했다 | `3차원-구조-비교-결과.md` |

그보다 앞선 v6 · 회전 수신기 계산은 커밋 [`e66aed2`](https://github.com/DeteCam/receiver/tree/e66aed2/sim)에 있다.

수신기 구조를 다시 바꾸거나 확정할 때는 레거시 돌판을 같은 장면에서 같이 돌려야 한다(docs AGENTS.md 3.2절 8번, 5.1절 7번). 돌판을 돌리는 코드(`mysim/plate_eval.py`, `plate_pos.py`, `plate_real.py`)도 지웠으므로, 그때는 커밋 `f446f4a`에서 되살린다. 돌판의 표와 설계는 [receiver-legacy](https://github.com/DeteCam/receiver-legacy)에 있다.

## 2. 폴더

| 경로 | 내용 |
|---|---|
| `localization_3d/` | 방 만들기와 광선 추적(Sionna RT), 안테나 표(NEC2), 신호 합성, 추정기, 채점 |
| `head_cover/` | 머리 덮개 계산(Meep FDTD, 덮개를 넣은 안테나 표, 위치 추정 비교) |
| `시뮬레이션_방_그림.md`, `images/` | 계산에 쓴 방 20개의 그림(방마다 한 장, 모아 보기 한 장, 계산 흐름 한 장)과 그 설명. `localization_3d/draw_room_figures.py`가 방 정의 코드(`realistic_rooms.py`)에서 그린다. 다시 만드는 명령은 그 문서 1절에 있다 |
| `계획_2026-12-01_3차원_최선_구조.md`, `3차원_최선_구조_결과.md` | 3차원 위치 오차를 줄이는 방법의 계획서와 결과 |
| `계획_2026-12-08_머리_덮개.md`, `머리_덮개_결과.md` | 머리 덮개 계산의 계획서와 결과 |
| `계획_2026-12-16_체인_B_잡음_민감도.md` | 체인 B의 잡음(감쇠기 2와 카메라 세기)이 3차원 위치 추정에 주는 영향의 계획서와 결과 |
| `계획_2026-12-16_시험실_책상_채점.md` | 시험실 의심 책상 채점을 지금 머리로 다시 한 계획서와 결과(사람 효과 진단, 가구 위 자리, 머리 비교) |
| `계획_2026-12-18_행_가르기_규칙과_U38_사다리.md` | 시험실에서 체인 행을 가르는 규칙 세 가지와 패킷 합치기 두 가지를 견주고, 현실 조건의 요소를 하나씩 뺀 사다리로 지금 머리와 평평한 고리의 차이(U38)를 나눈 계획서와 결과 |
| `계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md` | 확인된 계산 코드 오류 네 가지의 고침, 작은 확인의 결과, 다시 할 계산의 판정 기준 |
| `계획_2026-12-22_평평한_고리와_지금_머리_비교.md` | 지금 머리와 평평한 고리의 3차원 위치 비교 계획(비교 설계, 판정 기준, 계산 순서, 돌리는 명령), 구면파 합성 고침의 확인, 결과(9절. 시험실 밖은 설계 조건 · 현실 조건 모두 "가를 수 없다", 시험실은 9.6절, 사용자 결정은 9.7절) |
| `results/hardware_risk_sweep_single_site.txt` | 핵심 위험 네 가지의 빠른 어림(평면파 한 자리, `localization_3d/sweep_hardware_risks_single_site.py`)의 출력 |
| `results/nod_shift_free_space_check.txt` | 작은 구면파 확인(빈 공간 한 자리, `localization_3d/compare_nod_shift_estimators.py`)의 출력. 구면파 합성을 고치기 전과 뒤 두 묶음 |
| `results/nod_parallax_synthesis_check.txt` | 구면파 합성의 끄덕임 시차 확인(`localization_3d/check_nod_parallax_synthesis.py`)의 출력 |
| `results/cable_length_budget_XT40W40.txt` | 안테나 케이블 길이 셈(`hardware/`의 조립 문서가 쓴다) |
| `run_queue.sh`, `add_to_queue.sh`, `make_job_lines.sh`, `run_job_pool.sh` | 계산을 줄 세워 돌리는 도구 |

저장소에 넣지 않는 것은 아래와 같다. 모두 4절의 명령으로 다시 만들 수 있다.

- 광선 추적 자료 `data_real/`: 벽 · 가구 위 자리 `nop/`(파일 51개, 약 40 MB), 다가가 재기용 촘촘한 자리 `dense_nop/`(파일 51개, 약 0.9 GB), 물체 상자 `boxes_nop.npy`, 사람이 앉은 시험실 `base/`(exam_s · lecture_c · seminar_g, 2.4 · 5 GHz, 시드 3개, 파일 18개, 약 12 MB, 2026-11-26에 만든 것)
- 안테나 표 `localization_3d/nec_*.npy`
- 결과 `results3d/`, `results3d_cover/`, `head_cover/out*/`
- 실행 기록 `logs/`

## 3. 준비

- 도구: Python 3.13, Sionna RT 2.2.0(Mitsuba 3.9.1, Dr.Jit 1.5.0), PyNEC 2.4.1, NumPy 2.5. Sionna RT는 CPU(LLVM)로도 돈다.
- 추정기(`localization_3d/estimator_engine.py`)는 CuPy가 있으면 GPU로, 없거나 `ENG_GPU=0`이면 NumPy로 돈다. 같은 파일에서 두 쪽의 결과가 숫자까지 같은 것을 확인했다(goshiwon_a 시드 0).
- 덮개 계산을 다시 돌릴 때만 Meep 1.36.0이 더 필요하다.

```
pip install sionna-rt==2.2.0 PyNEC==2.4.1 numpy
pip install pymeep==1.36.0          # 덮개 계산(head_cover/)을 다시 돌릴 때만
```

- 아래 명령은 모두 `simulation/` 폴더에서 돌린다.
- 환경 변수는 `PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1`로 둔다. `run_queue.sh`와 `run_job_pool.sh`는 스스로 맞춘다.
- 추정기는 여러 스레드로 빨라지지 않는다. CPU에서는 코어 수만큼 프로세스를 따로 띄운다(`run_job_pool.sh`).

## 4. 다시 돌리는 순서

방 17개의 이름은 아래와 같다. 뒤의 명령은 이 변수를 쓴다.

```
ROOMS=motel_a,pension_a,restroom_d,fitting_a,goshiwon_a,studio_b,restroom_e,sauna_locker,hotel_c,guesthouse_d,restroom_f,pool_locker,fitting_b,bathhouse_h,motel_e,restroom_g,locker_h
HELD=goshiwon_a,studio_b,restroom_e,sauna_locker,bathhouse_h,motel_e,restroom_g,locker_h    # 머리 판정에 쓴, 따로 둔 방 8개
```

### 4.1 광선 추적 자료

```
python3 localization_3d/room_metadata.py                                                    # 방 정의 점검(광선 추적 없음)
PYTHONHASHSEED=0 python3 localization_3d/raytrace_rooms.py --variants nop --scenes $ROOMS --bands 2g4 --seeds 0,1,2  # 벽 · 가구 위 자리
PYTHONHASHSEED=0 python3 localization_3d/raytrace_dense_spots.py --scenes $ROOMS --bands 2g4 --seeds 0,1,2           # 다가가 재기용 촘촘한 자리
python3 localization_3d/make_object_boxes.py nop                                            # "추정 위치가 보이는 자리" 규칙에 쓰는 물체 상자
```

가장 작은 방(goshiwon_a)은 CPU 4코어에서 벽 · 가구 위 자리가 6초, 촘촘한 자리가 27초 걸린다. 큰 방은 자리 수만큼 더 걸린다.

### 4.2 안테나 표 (NEC2)

```
PYTHONHASHSEED=0 python3 localization_3d/head_antenna_nec2.py                                                       # localization_3d/nec_cab8_2g4.npy (자세 0° · +40° · −40°, 약 1분 반)
python3 localization_3d/add_front_end_gain.py localization_3d/nec_cab8_2g4_H4.npy localization_3d/nec_cab8_2g4.npy  # 앞단 이득을 넣고 표 이름을 맞춤
```

`run_room_localization.py`와 `run_move_closer.py`는 따로 주지 않으면 `localization_3d/nec_cab8_2g4_H4.npy`를 읽는다. 다른 표는 `NEC_FILES=a.npy,b.npy`로 준다.

### 4.3 벽 · 가구 위 네 자리

```
python3 localization_3d/run_room_localization.py $ROOMS design 2g4 0,1,2 XT40W40r_p2 wall4
python3 localization_3d/score_3d_error.py XT40W40r=wall4/XT40W40r_p2          # 3차원 채점. 항목을 둘 넘게 주면 첫 항목과 짝 비교
python3 localization_3d/diagnose_error_sources.py XT40W40r=wall4/XT40W40r_p2  # 오차가 어디서 나는지(직접파가 보이는 자리 수, 숨긴 방식, 높이)
```

결과는 `results3d/<태그>/<설정>/<방>_<대역>_s<시드>.npz`에 쌓인다. 방 하나에 노트북 GPU(MX570)로 8~9초, CPU 코어 하나(NumPy)로 goshiwon_a가 50초다. 조건 `design`은 사람 없는 방(`nop`)을 쓴다. `real2`는 측정자가 한 명 있는 방(`raytrace_rooms.py --variants op1`)에 하드웨어 위험 값을 더한 조건이다.

### 4.4 다가가 재기

벽 쪽 두 자리로 대강 찾은 뒤, 추정 위치가 보이는 0.8 m쯤 떨어진 곳에서 두 번 더 잰다. 머리 판정(결과 문서 17절)에 쓴 명령이다.

```
HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2 python3 localization_3d/run_move_closer.py $HELD design 2g4 0,1,2 XT40W40r_p2 home_fin
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD home_fin/XT40W40r_p2  # 채점, 멈춤 규칙, 공간 종류별 표
python3 localization_3d/direction_error_move_closer.py --ref 1 home_fin/XT40W40r_p2       # 합친 위치를 마지막 자리에서 본 방향 오차
python3 localization_3d/diagnose_by_camera_height.py $HELD home_fin/XT40W40r_p2           # 카메라 높이별
```

- `HOME_POL=pair:2`는 벽 쪽 두 자리에서 시작해 가까이 두 곳을 더 잰다는 뜻이다. `pair:4`는 네 곳까지 재서 멈춤 규칙을 채점할 때 쓴다. `stall:2`는 칸마다 한 번 재는 절차이고 `score_toilet_stall_procedure.py`로 채점한다.
- `HOME_SEE=1`은 추정 위치가 보이는 자리를 먼저 고른다. `HOME_REFINE=1`은 0.25 m 격자 아래로 국소 정밀 추정을 한다.
- `HOME_POSE=0.10,0.05,5,2`처럼 주면 놓은 자리와 자세 오차를 키운 민감도 계산이 된다.
- 파일 하나(방 하나, 시드 하나)에 노트북 GPU(4 GB)로 걸리는 시간은 머리와 방에 따라 다르다. `HOME_REFINE=1`을 켜면 평평한 고리(`P0r`)는 1 ~ 3분, 지금 머리는 4 ~ 9분쯤이다(2026-12-01 · 12-22 노트북 기록에서 잰 시간. 예전에 적은 "1~2분"은 지금 머리에는 맞지 않았다). 4 GB GPU에서는 `ENG_GPU_MEM`(카메라 한 묶음의 임시 메모리, 기본값 `1.0e9`)을 줄여야 한다: `XT40W40r_p2_near_disp`는 `6.0e8`에서 고운 격자 계산이 메모리가 모자라 멈췄고 `4.0e8`에서 돌았다(GPU 메모리 약 3.1 GB, 2026-12-22). CPU 코어 하나(NumPy)로는 가장 작은 방(goshiwon_a)이 26분 걸렸다.

### 4.5 줄 세워 돌리기

```
mkdir -p logs
bash make_job_lines.sh home home_fin XT40W40r_p2 2g4 $HELD 0,1,2 "HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2" > logs/jobs.txt  # 파일마다 한 줄, 있는 결과는 건너뜀
PY=python3 bash run_job_pool.sh logs/jobs.txt 4 logs/cpu_pool.log  # CPU 4줄
```

GPU 한 줄로 돌릴 때는 `bash run_queue.sh &`로 줄을 열고 `bash add_to_queue.sh "<명령>"`으로 일을 더한다. `touch logs/queue.stop`으로 멈춘다.

### 4.6 머리 덮개

명령은 [머리_덮개_결과.md](머리_덮개_결과.md) 9절에 있다. 덮개를 넣은 안테나 표를 만든 뒤 `head_cover/run_cover_localization.py`로 같은 방, 같은 난수에서 덮개가 있을 때와 없을 때를 견준다.

### 4.7 안테나 케이블 길이 셈

```
python3 localization_3d/cable_length_budget.py xt2 88.9  # 출력: results/cable_length_budget_XT40W40.txt
```

### 4.8 체인 B 잡음 민감도와 보정 송신 편파 진단

계획과 결과는 [계획_2026-12-16_체인_B_잡음_민감도.md](계획_2026-12-16_체인_B_잡음_민감도.md)에 있다.

```
python3 localization_3d/run_snr_sensitivity.py $HELD 2g4 0,1,2 base,pad6,pad6_m10,pad6_p10 snr_sens
python3 localization_3d/score_3d_error.py --scenes $HELD base=snr_sens/XT40W40r_p2_base pad6=snr_sens/XT40W40r_p2_pad6 m10=snr_sens/XT40W40r_p2_pad6_m10 p10=snr_sens/XT40W40r_p2_pad6_p10
python3 localization_3d/diagnose_calibration_polarization.py  # 보정 송신 편파마다 기준 안테나 세기와 체인 가르기 여유(평면파 하나, 방 반사 없음)
```

### 4.9 시험실 의심 책상 채점

계획과 결과는 [계획_2026-12-16_시험실_책상_채점.md](계획_2026-12-16_시험실_책상_채점.md)에 있다. 안테나 표는 지금 머리(`nec_cab8_2g4_H4.npy`)와, 비교용 평평한 고리 표(`nec_h3d_2g4_1.npy`, `nec_cab6_2g4_H4.npy`, 커밋 `f446f4a`의 코드로 만든 것)를 쓴다.

```
PYTHONHASHSEED=0 python3 localization_3d/raytrace_rooms.py --variants base --scenes exam_s,lecture_c,seminar_g --bands 2g4 --seeds 0,1,2   # 사람 착석
python3 localization_3d/score_exam_room_desks.py XT40W40r_p2 design none base r_XT_design.npz      # 조건 real2, 진단 los_only · dyn0, 머리 P0 · P0r · XT40W40r_p0도 같은 꼴
python3 localization_3d/summarize_exam_room_scores.py --detail XT=r_XT_design.npz
# 사람 효과: base와 nop을 같은 날 같은 도구로 새로 만든 자료(DATA_ROOT)로
python3 localization_3d/score_exam_room_desks.py XT40W40r_p2 design none nop r_XT_rtnop.npz
python3 localization_3d/count_blocked_direct_paths.py
```

GPU로 한 벌(방 3개 × 시드 3개)이 약 12분 걸린다. `EXAM_SCENES`, `EXAM_SEEDS`로 나눠 돌리면 요약 스크립트가 glob으로 합친다.

### 4.10 행 가르기 규칙과 U38 사다리(시험실), 핵심 위험 빠른 어림

계획과 결과는 [계획_2026-12-18_행_가르기_규칙과_U38_사다리.md](계획_2026-12-18_행_가르기_규칙과_U38_사다리.md)에 있다. 광선 추적은 4.9절의 사람 착석 자료(`base`)를 쓴다. 평평한 고리 `P0r`의 표(`nec_cab6_2g4_H4.npy`)는 커밋 `f446f4a`의 `sim/mysim/rod_heads.py`와 `ring_pynec.py`로 만든다.

```
mkdir -p /tmp/f446 ladder && git show f446f4a:sim/mysim/rod_heads.py > /tmp/f446/rod_heads.py && git show f446f4a:sim/mysim/ring_pynec.py > /tmp/f446/ring_pynec.py
PYTHONHASHSEED=0 python3 /tmp/f446/rod_heads.py localization_3d/nec_cab6_2g4.npy d120_16rk2i,d120_16rk2i_ty+20,d120_16rk2i_ty-20 2g4
python3 localization_3d/add_front_end_gain.py localization_3d/nec_cab6_2g4_H4.npy localization_3d/nec_cab6_2g4.npy
export NEC_FILES=localization_3d/nec_cab6_2g4_H4.npy,localization_3d/nec_cab8_2g4_H4.npy
EXAM_SCENES=exam_s python3 localization_3d/score_exam_room_ladder.py XT40W40r_p2 real2 ladder/XT40W40r_p2__real2__exam_s.npz   # 머리 2 × 조건 13 × 방 3 = 78개를 같은 꼴로
python3 localization_3d/summarize_exam_room_ladder.py ladder
OMP_NUM_THREADS=1 python3 localization_3d/sweep_hardware_risks_single_site.py 1200 all > /tmp/hardware_risk_sweep.txt   # 빠른 어림, 한 코어 약 9분. 저장소 파일은 이 출력 맨 위에 설명 두 줄을 붙인 것
```

조건 이름은 `score_exam_room_ladder.py`의 `VARIANTS`에 있다. 파일 하나(머리 하나, 조건 하나, 방 하나, 시드 3개)가 클라우드 CPU 한 코어에서 지금 머리 약 5~12분, `P0r` 약 2~4분 걸린다. 오래 걸리면 `EXAM_SEEDS=0`처럼 시드를 나눠 돌리고 파일 이름 끝에 `_s0`을 붙여도 된다. 요약이 glob으로 합치며, 나눠 돌려도 값이 같다(2026-12-19 지금 머리 `real2` lecture_c 시드 0으로 비트 단위 확인).

### 4.11 확인된 오류 네 가지의 고침과 다시 할 계산 (2026-12-22)

계획과 판정 기준은 [계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md](계획_2026-12-22_추정기_끄덕임_이동과_계산_오류_네_가지.md)에 있다. 새 키의 기본값은 모두 옛 동작이라, 4.3 ~ 4.10절의 명령은 고치기 전과 같은 값을 낸다(같은 입력으로 고치기 전 코드와 비트 단위로 견줌, 계획서 8.1절).

| 키 | 주는 곳 | 켜면 |
|---|---|---|
| `look_disp` | 설정의 `est`(`head_config.py`의 `<머리>_near_disp` · `<머리>_near_full`) | 추정기가 자세마다 고리 중심(자리 추정값 + 끄덕임 이동)을 쓴다. 구면파 합성(`near`)과 실물에만 켠다. 평면파 자료에는 켜지 않는다 |
| `cal_per_unit` | 환경 변수 `ENG_CAL_PER_UNIT=1` | 보정 오차를 장면 · 대역 · 시드마다 한 번만 뽑아 모든 자리 · 카메라에 쓴다(수신기 1기) |
| `nocam`, `HOME_BOXES` | `make_object_boxes.py`의 둘째 인자, `run_move_closer.py`의 환경 변수 | 카메라를 숨긴 상자(`camcase` · `camglass`)를 뺀 물체 상자 `boxes_nop_nocam.npy`를 만들고 읽는다 |
| `real2_no_pad`, `real2_trim_weighted` | `score_exam_room_ladder.py`의 조건 | 감쇠기 2만 설계 값으로 되돌림, 버린 평균과 같은 패킷을 남긴 뒤 가중 켤레곱 평균 |

설정 이름: `<머리>_near`(구면파 신호 + 지금 추정기), `<머리>_near_disp`(+ `look_disp`), `<머리>_near_full`(+ 구면파 조향). 머리는 `XT40W40r_p2`와 비교용 `P0r`이다.

```
# 작은 구면파 확인: 빈 공간 한 자리, 광선 추적 없음. 끝의 4는 프로세스 수. 출력에 설명 줄을 붙인 것이 results/nod_shift_free_space_check.txt
python3 localization_3d/compare_nod_shift_estimators.py XT40W40r_p2 0,1,2 4
# 구면파 합성이 끄덕임의 시차를 다 넣는지(자세마다 고리 중심에서 본 방향). 출력에 설명 줄을 붙인 것이 results/nod_parallax_synthesis_check.txt
python3 localization_3d/check_nod_parallax_synthesis.py XT40W40r_p2

# ① 지금 머리의 구면파 확인: 4.4절과 같은 방 · 절차. 기준은 4.4절의 home_fin/XT40W40r_p2. 계획서 8.4절의 구면파 합성은 2026-12-22에 고쳤다(8.7절)
for C in XT40W40r_p2_near XT40W40r_p2_near_disp XT40W40r_p2_near_full; do
  HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2 python3 localization_3d/run_move_closer.py $HELD design 2g4 0,1,2 $C home_near
done
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD home_near/XT40W40r_p2_near_disp home_near/XT40W40r_p2_near home_near/XT40W40r_p2_near_full home_fin/XT40W40r_p2  # 첫 항목 − 나머지(짝)

# ② 두 머리의 현실 조건 비교(docs 현재_방향 U38의 남은 계산): 사람 없는 방에 real2의 하드웨어 위험. 평평한 고리 표는 4.10절
export NEC_FILES=localization_3d/nec_cab6_2g4_H4.npy,localization_3d/nec_cab8_2g4_H4.npy
for C in XT40W40r_p2 P0r XT40W40r_p2_near_disp P0r_near_disp; do   # 뒤의 둘은 ①에서 look_disp를 고른 경우
  HOME_DENSE_VAR=nop HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2 python3 localization_3d/run_move_closer.py $HELD real2 2g4 0,1,2 $C home_real2
done
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD home_real2/XT40W40r_p2 home_real2/P0r
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD home_real2/XT40W40r_p2_near_disp home_real2/P0r_near_disp

# 보정 오차를 수신기마다 한 번 뽑고 숨김 상자를 뺀 다가가 재기(③ U23의 준비. 가구 위 자리만 고르는 규칙은 아직 없다)
python3 localization_3d/make_object_boxes.py nop nocam
ENG_CAL_PER_UNIT=1 HOME_BOXES=boxes_nop_nocam.npy HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2 python3 localization_3d/run_move_closer.py $HELD design 2g4 0,1,2 XT40W40r_p2 home_unit_nocam

# 사다리 두 칸: 4.10절과 같은 꼴로 두 머리 × 방 3개
EXAM_SCENES=exam_s python3 localization_3d/score_exam_room_ladder.py XT40W40r_p2 real2_no_pad ladder/XT40W40r_p2__real2_no_pad__exam_s.npz
EXAM_SCENES=exam_s python3 localization_3d/score_exam_room_ladder.py XT40W40r_p2 real2_trim_weighted ladder/XT40W40r_p2__real2_trim_weighted__exam_s.npz
```

①과 ②는 표준 광선 추적 자료(`data_real/nop` · `dense_nop` · `boxes_nop.npy`)가 있어야 한다. ③(가구 위 자리만)과 ④(한 칸씩 띄워 앉힌 시험실)는 자리 · 장면을 만드는 코드가 아직 없다(계획서 5절). 걸리는 시간 어림은 계획서 9절에 있다.

### 4.12 평평한 고리와 지금 머리의 비교 (2026-12-22)

계획 · 판정 기준 · 계산 순서와 묶음마다의 명령은 [계획_2026-12-22_평평한_고리와_지금_머리_비교.md](계획_2026-12-22_평평한_고리와_지금_머리_비교.md) 10절에 있다. 두 머리(`XT40W40r_p2`, `P0r`)를 따로 둔 방 8개의 다가가 재기와 시험실 3방에서, 옛 방식(평면파 + 지금 추정기)과 바로잡은 방식(구면파 + `look_disp`, `ENG_CAL_PER_UNIT=1`, `boxes_nop_nocam.npy`)으로 견준다. 평평한 고리 표는 4.10절의 명령으로 만든다. 결과 태그는 `head_compare_2026-12-22/<묶음>`이고, 설계 조건의 옛 방식은 4.4절의 `home_fin`을 그대로 쓴다. 시험실 밖 바로잡은 방식의 결과와 판정은 계획서 9.3 · 9.4절에 있다(설계 조건 +2.6%p, 현실 조건 0.0%p, 둘 다 "가를 수 없다"). 옛 방식의 현실 조건은 9.5절(+0.7%p, "가를 수 없다"), 시험실 여덟 벌은 9.6절에 있다. 구면파 조향 보조 묶음(F)은 끝내지 않았다(9.7절).

```
export NEC_FILES=localization_3d/nec_cab6_2g4_H4.npy,localization_3d/nec_cab8_2g4_H4.npy
ENG_CAL_PER_UNIT=1 HOME_BOXES=boxes_nop_nocam.npy HOME_DENSE_VAR=nop HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2 python3 localization_3d/run_move_closer.py $HELD design 2g4 0,1,2 XT40W40r_p2_near_disp,P0r_near_disp head_compare_2026-12-22/fix_design
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD head_compare_2026-12-22/fix_design/XT40W40r_p2_near_disp head_compare_2026-12-22/fix_design/P0r_near_disp
```

시험실 묶음(E)은 `score_exam_room_desks.py`로 머리 · 조건마다 채점 파일을 만든 뒤, 두 파일을 카메라마다 짝지어 견준다(첫 파일 − 둘째 파일, 구간은 2026-12-18 계획 3절의 부트스트랩):

```
E=$OUT_ROOT/head_compare_2026-12-22/exam
python3 localization_3d/compare_exam_room_heads.py "fix_real2=$E/r_XT40W40r_p2_near_disp_real2.npz,$E/r_P0r_near_disp_real2.npz" "old_real2=$E/r_XT40W40r_p2_real2.npz,$E/r_P0r_real2.npz"
```

## 5. 장면

- 방은 `localization_3d/realistic_rooms.py`에 있다. 네모가 아닌 방(욕실이 딸린 숙박 방, ㄱ자 방, 칸막이 화장실), 추정기가 모르는 금속(조명, 에어컨, 라디에이터, 창틀, 가전), 손으로 정한 수신 자리(벽 고리 약 2 m, 가구 위, 탁자 높이, 욕실 안), 숨긴 카메라(작은 상자 안 35%, 얇은 유리 뒤 10%)가 들어 있다.
- 종류별 방: 숙박 7(motel_a, pension_a, goshiwon_a, studio_b, hotel_c, guesthouse_d, motel_e), 화장실 4(restroom_d · e · f · g), 탈의실 5(fitting_a, sauna_locker, pool_locker, fitting_b, locker_h), 목욕탕 1(bathhouse_h).
- 묶음: A(규칙을 고치는 데 쓴 방 4개: motel_a, pension_a, restroom_d, fitting_a), B(goshiwon_a, studio_b, restroom_e, sauna_locker), C(hotel_c, guesthouse_d, restroom_f, pool_locker, fitting_b), D(bathhouse_h, motel_e, restroom_g, locker_h). 머리 판정(결과 문서 17절)은 따로 둔 B와 D의 방 8개에서 했다. `run_room_localization.py`와 `run_move_closer.py`는 첫 인자로 `A` · `B` · `C` 또는 방 이름을 받는다.
- 시험실 3개: exam_s(9 × 7.5 m, 24석에 26명), lecture_c(12 × 9 m 계단식, 70석에 37명), seminar_g(7.2 × 6 m, 20석에 21명). 사람이 앉은 `base`가 기본이고, 사람을 뺀 `nop`은 진단에만 쓴다. 수신 자리는 앞벽 · 뒷벽 벽 거치대(고리 중심 2.0 m, lecture_c 뒷벽 2.6 m)와 앞쪽 가구 위(교탁 · 교사 책상 · 강의대 · TV 수레)다. 2026-12-16에 지금 머리로 의심 책상을 채점했다([계획_2026-12-16_시험실_책상_채점.md](계획_2026-12-16_시험실_책상_채점.md)).
- 방마다 카메라 40곳(실제로 숨기는 자리), 광선 10만 개, 경로는 센 것 80개까지 남긴다.
- 시드마다 바뀌는 것은 카메라 자리와 방향, 숨긴 방식이다. 방 크기, 벽, 가구, 수신 자리는 같다.
- 다가가 재기용 촘촘한 자리는 가로세로 0.6 m 간격, 높이 0.6 · 1.25 · 1.9 m이고, 물체에 닿지 않고 바닥까지 비어 있는 곳만 남긴다.

## 6. 스크립트

`localization_3d/`:

| 파일 | 하는 일 |
|---|---|
| `realistic_rooms.py`, `scene_builder.py`, `room_metadata.py` | 방 정의, 방을 만드는 도구(재질과 사람 모형), 방 정의 점검 |
| `raytrace_rooms.py`, `raytrace_dense_spots.py`, `make_object_boxes.py` | 광선 추적(손으로 정한 자리, 촘촘한 자리)과 물체 상자 |
| `ring_antenna_nec2.py`, `head_antenna_nec2.py`, `add_front_end_gain.py` | NEC2 안테나 표: 선 모형과 풀이, 머리 XT40W40r의 소자 · 케이블 · 부품 금속, 앞단 이득과 표 이름 |
| `antenna_pattern_3d.py`, `synthesize_csi.py` | 안테나 응답 보간, 신호 합성(AX210의 패킷마다 위상 뒤집힘과 기준 체인, 보정 잔차, 잡음)과 하드웨어 위험 모형 |
| `estimator_engine.py` | 3차원 추정기(방 지도를 반영한 우도, 두 편파, 국소 정밀 추정). 평면파가 기본이고 구면파도 된다 |
| `head_config.py`, `run_room_localization.py`, `score_3d_error.py`, `diagnose_error_sources.py`, `compare_map_fusion_rules.py` | 설정 `XT40W40r_p2`, 벽 · 가구 위 네 자리 실행, 3차원 채점과 짝 부트스트랩, 오차 원인 진단, 자리별 지도를 합치는 규칙 비교 |
| `run_move_closer.py`, `score_move_closer.py`, `direction_error_move_closer.py`, `score_toilet_stall_procedure.py`, `diagnose_by_elevation.py`, `diagnose_visible_spot.py`, `diagnose_by_camera_height.py` | 다가가 재기 실행, 채점, 방향 오차, 칸마다 한 번 절차 채점, 진단(고각별, 보이는 자리, 높이별) |
| `cable_length_budget.py` | 안테나 케이블 길이 셈 |
| `score_exam_room_desks.py`, `summarize_exam_room_scores.py`, `compare_exam_room_heads.py`, `count_blocked_direct_paths.py` | 시험실 3차원 오차와 의심 책상 채점(자리 묶음별), 그 표와 나눠 본 표, 채점 결과 두 개를 카메라마다 짝지은 차이와 95% 구간(머리 비교), 앉은 사람이 직접파를 얼마나 가리는지(사람 있음 · 없음 광선 추적 비교) |
| `run_snr_sensitivity.py`, `diagnose_calibration_polarization.py` | 체인 B 잡음 민감도 실행(감쇠기 2를 잡음에 넣고 안테나 출력 SNR을 ±10 dB 바꾼 변형), 보정 송신 편파(세로 · 가로 · ±45°)마다 기준 안테나 세기와 앵커 · 체인 가르기 여유 진단 |
| `score_exam_room_ladder.py`, `summarize_exam_room_ladder.py`, `sweep_hardware_risks_single_site.py` | 시험실 앞벽 두 자리만 합성해 행 가르기 규칙과 현실 조건 사다리를 두 머리로 채점, 그 표와 짝 부트스트랩, 핵심 위험 네 가지의 빠른 어림(평면파 한 자리, 결론 근거 아님) |
| `compare_nod_shift_estimators.py`, `check_nod_parallax_synthesis.py` | 빈 공간 한 자리에서 구면파 신호를 만들어 끄덕임 고리 이동을 넣은 추정기와 안 넣은 추정기의 방향 · 위치 오차를 견주는 작은 확인, 구면파 합성이 끄덕임의 시차를 다 넣는지 보는 확인(둘 다 결론 근거 아님) |

`head_cover/`:

| 파일 | 하는 일 |
|---|---|
| `cover_far_field_fdtd.py`, `thin_wall_medium.py` | 덮개가 있을 때와 없을 때의 먼 거리 전계(Meep FDTD), 격자보다 얇은 벽을 유효 매질로 넣기 |
| `make_cover_tables.py`, `cover_sensitivity_table.py`, `compare_cover_pair.py`, `check_grid_resolution.py` | 덮개 영향의 크기, 덮개를 넣은 안테나 표, 경우별 표, 격자 확인 |
| `check_slab_normal_incidence.py`, `check_slab_oblique_incidence.py`, `check_thin_shell_2d.py` | 얇은 판과 껍질로 한 계산 검증 |
| `antenna_detune_fdtd.py`, `antenna_detune_table.py` | 가까운 PLA가 필름 안테나의 공진을 옮기는 정도(어림) |
| `run_cover_localization.py`, `score_cover_localization.py`, `compare_single_vs_17_source.py` | 덮개가 있을 때와 없을 때의 위치 추정 비교와 판정 |

추정기는 광선 추적 결과를 직접 읽지 않는다. 합성한 신호와, 사용자가 실제로 알 수 있는 것(방의 벽 · 천장 · 바닥 위치, 수신기 자세와 그 오차, 안테나 표)만 받는다.

## 7. 핵심 결과 (계산값)

| 물은 것 | 결과 | 근거 |
|---|---|---|
| 벽 · 가구 위 네 자리 | 3차원 0.5 m 안 63.3% (따로 둔 방 8개, 카메라 960대) | 3차원-최선-구조-결과 17절 |
| 다가가 재기(벽 쪽 두 자리 뒤 가까이 두 곳) | 0.5 m 안 80.6%, 0.3 m 안 73.0%, 0.2 m 안 62.9%, 오차 중앙값 0.13 m | 같은 곳 |
| 공간 종류별(다가가 재기, 0.5 m 안) | 목욕탕 94.2%, 숙박 89.4%, 탈의실 80.0%, 화장실 61.3% | 같은 곳 |
| 덮개 H21을 씌우면 | 방 17개, 카메라 2,040대에서 63.5% 대 63.4%. 차이 −0.1 %p(95% 구간 −0.9~+0.8)로, 미리 적은 기준에서 "차이 없음" | 머리-덮개-결과 0절 |
| 덮개가 안테나 응답을 바꾸는 크기 | 2.4 GHz에서 위상 2.6°, 세기 0.33 dB. 5 GHz는 그 세 배쯤(7.8°, 1.0 dB)으로 어림 | 머리-덮개-결과 4절 |
| 체인 B 잡음(벽 · 가구 위 네 자리, 따로 둔 방 8개, 시드 0, 카메라 320대) | 감쇠기 2를 잡음에 넣어도 0.5 m 안 64.4%(넣지 않은 것 63.4%)로 같다. 카메라가 10 dB 약하면 58.1%(짝 차이 −6.2%p, 95% 구간 −11.2~−0.9), 10 dB 세면 63.7%(−0.6%p) | 계획-2026-12-16-체인-B-잡음-민감도 5절 |
| 시험실 의심 책상(앞벽 벽 거치대 두 자리, 사람 착석, 방 3개, 카메라 360대) | 한 칸씩 띄운 자리의 진짜 책상이 의심 책상 3곳 안 94.4%(exam_s 95.8 · lecture_c 88.3 · seminar_g 99.2%), 현실 조건 85.8%(90.0 · 70.0 · 97.5%). 3차원 0.5 m 안 36.9%로 낮은 것은 먼 책상 때문이다(사람을 빼도 그대로). 앞쪽 가구 위 70.8% | 계획-2026-12-16-시험실-책상-채점 7절 |
| 시험실 행 가르기 규칙과 U38 사다리(앞벽 두 자리, 사람 착석, 방 3개, 카메라 360대, 광선 추적 새로 만듦) | 현실 조건 G4 지표 지금 머리 87.2%, 평평한 고리 92.8%. "모두 끔 기준 세기에 가까운 행" 규칙은 지금 머리 −6.4%p(95% 구간 −11.1 ~ −1.4)라 "센 쪽 = 기준"을 그대로 둔다. 가중 켤레곱 평균 − 버린 평균은 +1.4%p(−1.7 ~ +4.4)로 차이 없음. 머리 차이 −5.6%p(−11.7 ~ +0.0)를 혼자서 절반 넘게 줄이는 요소는 없다(가장 큰 것이 행 순서 +2.2%p). 자세 오차를 설계 값으로 줄이면 3차원 0.5 m 안 19.7 → 23.3% | 계획-2026-12-18-행-가르기-규칙과-U38-사다리 7절 |
| 평평한 고리와 지금 머리(다가가 재기 자리 4곳, 따로 둔 방 8개, 카메라 960대, 사람 없는 방. 바로잡은 방식: 구면파 합성 + `look_disp` + 수신기마다 한 번 뽑는 보정 오차 + 숨김 상자를 뺀 물체 상자) | 3차원 0.5 m 안이 설계 조건에서 지금 머리 80.8% 대 평평한 고리 78.2%(+2.6%p, 95% 구간 +0.9 ~ +4.1, 8방 중 6방), 현실 조건에서 76.9% 대 76.9%(0.0%p, −2.9 ~ +2.9, 3방). 미리 정한 기준(+3.0%p 이상 · 구간 아래 끝 0 초과 · 6방 이상)으로 두 조건 모두 "가를 수 없다". 옛 방식 · 설계 조건에서는 80.6% 대 77.0%(+3.6%p, 8방 모두)였다. 0.2 m 안은 두 조건 모두 지금 머리가 높고(64.5 대 55.7%, 52.6 대 46.2%, 8방 모두), 현실 조건에서 오차의 95% 지점은 평평한 고리가 짧다(2.30 대 2.95 m). 옛 방식 · 현실 조건은 75.8% 대 75.1%(+0.7%p, −2.0 ~ +3.4, 5방)로 역시 "가를 수 없다" | 계획-2026-12-22-평평한-고리와-지금-머리-비교 9.3 ~ 9.5절 |
| 평평한 고리와 지금 머리, 시험실(사람 착석 3방, 앞벽 두 자리, 카메라 360대, 다가가 재기 없음. 옛 방식과 바로잡은 방식 × 설계 조건과 현실 조건 네 벌) | 3차원 0.5 m 안은 네 벌 모두 지금 머리가 높거나 같다(바로잡은 방식 설계 조건 38.6 대 31.4%, 현실 조건 23.3 대 16.9%. 차이 +0.3 ~ +9.2%p, 95% 구간은 0을 포함하거나 0에 닿음). 높이 오차 중앙값은 지금 머리가 작고(현실 조건 0.22 대 0.51 m) 수평 0.5 m 안은 평평한 고리가 높다(31.4 대 39.7%). 미리 정한 주 지표인 의심 책상 3곳 안은 바로잡은 방식 · 현실 조건에서 86.7 대 91.4%(−4.7%p, −10.0 ~ −0.3, 3방 모두)로 "평평한 고리가 낫다", 나머지 세 벌은 "가를 수 없다". 사용자 결정(2026-12-22): 머리는 지금 머리 그대로 | 계획-2026-12-22-평평한-고리와-지금-머리-비교 9.6 · 9.7절 |

- 금속 칸막이 화장실은 종류마다 0.5 m 안 80%라는 목표(G4)에 못 미친다.
- 5 GHz에서는 이 머리로 위치 추정을 계산하지 않았다.
- 실물 보정 정확도, 폰 AR이 주는 수신기 자세의 정확도는 계산에 가정으로만 들어 있다.

## 8. 정리한 뒤 확인한 것 (2026-12-13)

코드를 덜어낸 뒤에도 같은 값이 나오는지, 같은 입력으로 다시 돌려 정리 전 결과와 견줬다. 클라우드 CPU(NumPy)에서 돌렸다.

| 확인한 것 | 방법 | 결과 |
|---|---|---|
| 안테나 표 | `head_antenna_nec2.py`와 `add_front_end_gain.py`로 다시 만들어 12-01의 표와 비교 | 세 자세의 항목 63개(자세마다 21개)가 모두 비트 단위로 같다 |
| 벽 · 가구 위 네 자리 | `run_room_localization.py goshiwon_a design 2g4 0 XT40W40r_p2` | 12-08에 같은 입력으로 낸 결과와 숫자 배열 19개가 모두 같다(0.5 m 안 95.0%, 중앙값 0.23 m). 설정 이름을 적은 글자 항목만 다르다 |
| 다가가 재기 | `run_move_closer.py` 같은 방, 4.4절의 설정 | 12-01의 결과 파일과 배열 29개가 모두 같다(가까이 두 곳 더 잰 뒤 0.5 m 안 90.0%) |
| 채점 | `score_move_closer.py`를 12-01의 결과 파일 24개(따로 둔 방 8개, 시드 3개)에 돌림 | 결과 문서 17절의 숫자가 그대로 나온다(다가가 재기 0.5 m 안 80.6%, 0.3 m 안 73.0%, 0.2 m 안 62.9%, 중앙값 0.13 m, 벽 · 가구 위 네 자리 63.3%) |
| 그 밖의 채점 · 진단 | `score_3d_error.py`, `diagnose_error_sources.py`, `compare_map_fusion_rules.py`, `direction_error_move_closer.py`, `diagnose_by_camera_height.py`, `diagnose_visible_spot.py`, `diagnose_by_elevation.py`, `score_toilet_stall_procedure.py` | 모두 오류 없이 돈다 |
| 덮개 위치 추정 | `head_cover/run_cover_localization.py design BASE BASE,F12e goshiwon_a 0` | 12-08 결과와 배열 19개가 모두 같다(덮개 없음과 덮개 있음 두 결과 모두) |
| 케이블 길이 셈 | `cable_length_budget.py xt2 88.9` | `results/cable_length_budget_XT40W40.txt`와 같다 |
| 방 정의 | `room_metadata.py`의 출력 | 정리 전과 같다 |
| 광선 추적 | `raytrace_rooms.py`, `raytrace_dense_spots.py`로 goshiwon_a 시드 0을 다시 만듦 | 방 크기, 수신 자리, 카메라 자리와 숨긴 방식은 저장된 자료와 같다. 경로 값은 아래 설명처럼 비트 단위로는 같지 않다 |

광선 추적은 같은 코드를 두 번 돌려도 경로 값이 조금 다르다. Sionna RT가 광선을 뽑는 순서가 실행마다 달라서이고, 이번 정리 때문에 생긴 차이가 아니다(정리 전 코드와 정리 후 코드, 정리 후 코드 두 번을 견줘 확인했다). 노트북에서 만든 자료와 견주면 링크 세기 차이의 중앙값은 0.000 dB이고, 약한 링크 몇 개에서만 크게 다르다(벽 · 가구 위 자리에서 최대 5.2 dB, 촘촘한 자리에서 95%가 0.21 dB 안, 최대 17 dB).

이 차이가 위치 추정에 주는 영향도 같은 방에서 봤다. 새로 만든 광선 추적 자료 두 벌로 `run_room_localization.py`를 돌리면 네 자리 추정은 카메라 40대 가운데 3대가 0.14~0.29 m 움직였고 0.5 m 안 비율은 95.0%로 같았다. 두 자리 추정은 10~11대가 움직였고 0.5 m 안 비율이 67.5%에서 60.0%와 62.5%로 달라졌다. 그러므로 **이 폴더의 숫자를 그대로 다시 내려면 그때의 광선 추적 자료가 있어야 한다.** 자료를 새로 만들면 파일 하나(카메라 40대)의 값은 몇 %p 달라질 수 있다. 12-01과 12-08에 쓴 자료는 저장소에 올리지 않았다(팀 노트북에 있다). 그 자료로 다시 돌리려면 `simulation/data_real/`에 두거나(git이 올리지 않는다) 환경 변수 `DATA_ROOT`로 자리를 알려 준다.

## 9. 알아 둘 함정

- 안테나 모형은 막대 다이폴로 필름 안테나를 대신한다. 실제 필름 안테나의 패턴과 다를 수 있다.
- 부품 금속 모형은 스위치 기판, 컴퓨터 기판, 모터 덩어리를 가운데에 쌓은 가정이다. CAD의 실제 자리(구동 탑 안의 감속기와 모터, 받침 안의 보조배터리)와 다르다. PLA 뼈대와 상자도 안테나 표에 없다. 덮개 계산에서 뼈대만으로도 응답이 덮개의 두세 배 바뀌는 것으로 어림됐으므로([머리_덮개_결과.md](머리_덮개_결과.md)), 실물 보정표가 중요하다.
- 이 머리의 안테나 표는 2.4 GHz뿐이다. `head_antenna_nec2.py`는 `5g`도 받지만 이 머리로는 돌려 확인하지 않았다.
- 다가가 재기는 방마다 만든 자리 격자(높이 3층)에서 자리를 고른다. 그 자리에 가구가 있는지는 보지 않는다(삼각대가 있다고 둔 계산이다). 가구 위에만 놓는 운영은 따로 계산해야 한다.
- 기본 신호 합성은 평면파다. 끄덕이는 자세 사이에 고리 중심이 움직이는 것(시차)은 평면파 신호에 없다. 구면파는 조건에 `near=True`를 넣는다(`estimator_engine.NearPat`). 추정기도 기본값에서는 세 자세가 같은 자리에 있다고 본다. 자세마다 고리 중심을 쓰게 하려면 추정기 키 `look_disp`를 켠다(4.11절). 이 문서의 숫자는 모두 평면파 신호와 기본 추정기로 낸 것이다.
- 보정 오차는 기본값에서 카메라 · 자리 짝마다 새로 뽑는다. 수신기 1기는 어디서나 같은 오차이므로 `ENG_CAL_PER_UNIT=1`(4.11절)이 실물에 가깝다. 이 문서의 숫자는 기본값으로 낸 것이다.
- 광선 추적은 돌릴 때마다 경로 값이 조금 달라진다(8절). 같은 숫자를 다시 내려면 같은 광선 추적 자료를 쓴다.
- Sionna RT는 두께 6 mm 유리판 뒤에서 직접파를 아예 내지 않는다. 카메라에서 5 mm 안쪽에 면이 있어도 같다. 유리 뒤 카메라의 결과는 실제보다 불리하다.
- NEC2에서 굵은 선(케이블 묶음, 반지름 1.5~2 mm)을 반지름의 2.5배보다 짧게 나누면 계산이 틀어진다. `head_antenna_nec2.py`의 `thin_fix`가 이를 막는다.
- 잡음은 기준 체인 SNR(2.4 GHz 16.5 dB, `estimator_engine.ANCHOR_H4`)에 맞춰 자리 · 카메라 짝마다 고정한다. 거리나 가림에 따라 바뀌지 않는다. `synthesize_csi.py` 함수의 기본값(`snr_db=20`, `anchor_alpha=3.5`)은 쓰이지 않는다. 조건 `design`은 체인 B의 감쇠기 2를 잡음에 넣지 않는다(`sw_pad_db` 0). 그 영향은 4.8절의 계획서에 있다.
- 1기로 차례로 재는 것은 계산에서 동시에 잰 것과 같다(장면이 그대로이고 카메라가 계속 보낸다고 둔다).
- 합격선(공간 종류마다 0.5 m 안 80%)은 결과를 본 뒤 바꾸지 않는다.

## 10. 저장소에 없는 계산

- **수신기를 옮기는 횟수를 줄이는 절차 검증(2026-12-08).** 앱이 첫 자리를 고르고 멈춤 판정을 넣은 절차를 같은 머리, 같은 방에서 계산했다. 절차를 아직 정하지 않아 코드와 결과를 올리지 않았다.
