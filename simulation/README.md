# 시뮬레이션

> **이 문서로 알 수 있는 것**: 위치 추정 계산이 어떻게 이루어지는지, 스크립트마다 무엇을 하는지, 다시 돌리는 방법.
> **상태**: 2026-12-23 기준 2.4 GHz에서 근접 측정까지 계산했습니다. 대표 숫자는 실제로 놓을 수 있는 자리만 쓴 값입니다(U23). 지금 머리의 5 GHz는 아직 계산하지 않았습니다. 모두 계산이며 실물로 잰 값은 없습니다.

결과 숫자는 이 문서에 적지 않습니다. 아래 문서에 있습니다.

| 문서 | 담은 것 |
|---|---|
| [놓을 수 있는 자리만 쓴 근접 측정](결과_놓을_수_있는_자리.md) | 대표 숫자, 자리를 고르는 규칙, 목표를 넘는지의 판정 |
| [위치 추정 결과](결과_위치_추정.md) | 계산 조건, 머리 비교, 시험실, 약한 신호, 한계와 남은 계산 |
| [부호와 단자를 가리는 새 규칙](결과_부호와_단자_구분.md) | 실물 AX210의 성질을 넣은 계산의 계획과 결과 |
| [머리 덮개 결과](결과_머리_덮개.md) | 덮개를 씌웠을 때의 영향 |
| [방 그림](시뮬레이션_방_그림.md) | 계산에 쓴 방의 생김새 |

## 1. 무엇을 계산하나

![계산 흐름](images/계산_흐름.png)

1. **방을 만듭니다.** 벽, 가구, 조명을 재료가 정해진 상자로 놓고, 숨길 만한 곳에 카메라 40대를 둡니다.
2. **전파가 오는 길을 구합니다.** 광선 추적 도구 Sionna RT를 씁니다. 반사 4회, 투과, 회절, 난반사를 넣습니다.
3. **안테나의 반응을 구합니다.** 필름 안테나 16개와 기준 안테나를 케이블, 부품 금속과 함께 NEC2로 계산합니다.
4. **수신기가 받을 CSI를 만듭니다.** CSI는 주파수마다의 세기와 위상입니다. 잡음, 보정 오차, 놓은 자리의 오차를 넣습니다.
5. **위치를 추정합니다.** 3차원 격자마다 CSI와 맞는 정도를 구하고, 여러 자리의 지도를 더해 가장 잘 맞는 점을 고릅니다.
6. **채점합니다.** 추정한 위치와 참 위치의 3차원 거리를 오차로 씁니다.

추정기는 CSI, 방 크기, 수신기 자세, 안테나 표만 봅니다. 카메라의 자리와 방 안의 물건은 모릅니다.

## 2. 폴더와 스크립트

### 2.1 `localization_3d/`: 위치 추정

| 단계 | 파일 | 하는 일 |
|---|---|---|
| 방 | `realistic_rooms.py` | 방 하나를 조립합니다(`build_real`) |
| | `room_tables.py`, `room_parts.py` | 방 그룹 · 크기 · 수신기 자리 표, 벽과 조명 같은 공통 부품 |
| | `rooms_lodging.py`, `rooms_restroom.py`, `rooms_locker_and_bath.py`, `rooms_exam.py` | 방마다의 벽, 가구, 카메라 후보 |
| | `scene_builder.py` | 상자와 사람을 Sionna 장면으로 바꿉니다 |
| | `room_metadata.py`, `make_object_boxes.py` | 방 점검, 시야를 가리는 물건 상자 목록 |
| | `real_spots.py` | 수신기를 실제로 놓을 수 있는 자리(가구 윗면, 벽 거치대)의 규칙 |
| 광선 추적 | `raytrace_rooms.py`, `raytrace_dense_spots.py` | 정해 둔 자리의 경로, 근접 측정에서 고를 자리(공중 0.6 m 간격 또는 실제로 놓을 수 있는 자리)의 경로 |
| | `path_tracing.py` | 둘이 함께 쓰는 광선 추적 설정 |
| 안테나 | `head_antenna_nec2.py`, `ring_antenna_nec2.py` | 지금 머리의 안테나 표와 NEC2 모형 |
| | `add_front_end_gain.py` | 표에 스위치 뒤 회로의 이득을 곱합니다 |
| | `antenna_pattern_3d.py`, `cable_length_budget.py` | 표 읽기, 케이블 길이 계산 |
| 신호 | `synthesize_csi.py`, `signal_model.py` | CSI 합성과 하드웨어 위험 모형, 조건과 장면 |
| | `measured_card.py` | 두 단자의 신호를 실물 AX210처럼 적은 뒤, 수신기의 프로그램으로 되돌립니다 |
| 추정 | `grid_estimator.py`, `array_backend.py` | 격자 추정기, GPU와 CPU 전환 |
| | `estimator_engine.py`, `head_config.py` | 위 모듈을 한 번에 불러오는 파일, 머리 설정 |
| 실행 | `run_room_localization.py`, `run_move_closer.py` | 정해 둔 자리의 추정, 공중 자리의 근접 측정 |
| | `run_move_closer_real_spots.py` | 가구 윗면과 벽 거치대만 쓰는 근접 측정 |
| 채점 | `score_3d_error.py`, `score_move_closer.py` | 3차원 오차, 근접 측정과 화장실 절차 |
| | `score_real_spots.py` | 놓을 수 있는 자리의 채점, 다른 계산과의 짝 차이 |
| | `score_exam_room_desks.py`, `summarize_exam_room_scores.py` | 시험실 책상 채점, 시험실 표와 짝 비교 |
| 진단 | `diagnose_errors.py` | 높이 · 고각 · 원인 · 방향별 오차 |
| | `count_sign_errors.py` | 근접 측정과 같은 측정에서 부호와 행이 틀린 비율만 셉니다 |
| | `check_nod_parallax.py` | 끄덕임 시차의 합성과 추정 확인 |
| | `sweep_hardware_risks_single_site.py`, `diagnose_calibration_polarization.py` | 하드웨어 위험을 하나씩 키운 계산, 보정 때 송신 편파 |
| 그림 | `draw_room_figures.py`, `room_figure_style.py`, `room_figure_views.py` | 방 그림과 계산 흐름 그림 |

신호를 만드는 코드와 추정하는 코드는 섞지 않습니다. 추정기가 참값을 보게 되면 결과를 믿을 수 없습니다.

조건은 이름으로 고릅니다. `design`은 설계 조건, `real2`는 현실 조건입니다. `design_card`와 `real2_card`는 여기에 실물 AX210의 성질과 수신기의 규칙을 더한 것입니다. 이 둘은 `../csi_capture/tools/`의 파일을 불러 쓰므로 저장소를 통째로 받아야 돕니다.

### 2.2 나머지

| 자리 | 하는 일 |
|---|---|
| `head_cover/` | 머리 덮개 계산입니다. 파일과 명령은 [머리 덮개 결과](결과_머리_덮개.md) 7절에 있습니다 |
| `make_job_lines.sh`, `run_job_pool.sh` | 긴 계산을 방과 시드로 나눈 작업 목록을 만들고 여러 개씩 돌립니다 |
| `results/` | 짧은 확인 계산의 출력입니다. 파일마다의 뜻은 아래 표에 있습니다 |
| `images/` | 방 그림 20장, 모아 보기, 계산 흐름 |

| `results/`의 파일 | 담은 것 |
|---|---|
| `cable_length_budget_XT40W40.txt` | 가장 긴 안테나 케이블이 287.6 mm라 300 mm 케이블로 만들 수 있다는 근거 |
| `hardware_risk_sweep_single_site.txt` | 방 없이 한 자리만 본 계산. 단자를 가르는 새 규칙이 여기서 나왔지만, 방 계산에서는 더 나빴습니다([위치 추정 결과](결과_위치_추정.md) 3.7절) |
| `nod_parallax_synthesis_check.txt` | 고친 신호 합성에 끄덕임 시차가 들어갔는지 본 확인([위치 추정 결과](결과_위치_추정.md) 3.8절) |
| `nod_shift_free_space_check.txt` | 빈 공간에서 추정기 네 가지를 견준 출력. 같은 절의 2.65°와 0.63°가 둘째 묶음에 있습니다 |

각 스크립트의 자세한 사용법은 파일 맨 위 설명에 있습니다.

## 3. 준비

- Python 3.13에서 돌렸습니다. `pip install sionna-rt==2.2.0 PyNEC==2.4.1 numpy`로 설치합니다.
- NVIDIA GPU와 CuPy가 있으면 추정이 GPU로 돕니다. CPU만 쓰려면 `ENG_GPU=0`을 줍니다.
- 덮개 계산만 `pymeep==1.36.0`이 필요합니다. 그림은 `matplotlib`과 Noto Sans CJK 글꼴이 필요합니다.

지금 머리의 안테나 표 `localization_3d/nec_cab8_2g4_H4.npy`(2.2 MB)는 저장소에 있습니다. 수신기 프로그램도 이 파일을 읽습니다. 아래 자료는 커서 올리지 않았습니다. 4절의 명령으로 다시 만들 수 있습니다.

| 자리 | 내용 | 크기 |
|---|---|---|
| `data_real/nop/`, `data_real/dense_nop/` | 방 17개의 광선 추적(정해 둔 자리, 촘촘한 자리) | 약 40 MB, 약 0.9 GB |
| `data_real/real_nop/` | 검증용 방 8개의 실제로 놓을 수 있는 자리 | 약 130 MB |
| `data_real/base/` | 사람이 앉은 시험실 3개의 광선 추적 | 약 12 MB |
| `localization_3d/nec_*.npy` | 견줄 때 쓰는 다른 머리의 안테나 표 | 작음 |
| `results3d/`, `results3d_cover/`, `head_cover/out*/` | 계산 결과 | 돌린 만큼 |

자료를 다른 곳에 두면 환경 변수 `DATA_ROOT`와 `OUT_ROOT`로 알려 줍니다.

## 4. 다시 돌리는 순서

`simulation/` 폴더에서 돌립니다. 먼저 공통 설정을 합니다.

```bash
export PYTHONHASHSEED=0 ENG_RNG=v2 OMP_NUM_THREADS=1
export NEC_FILES=localization_3d/nec_cab8_2g4_H4.npy
HELD=goshiwon_a,studio_b,restroom_e,sauna_locker,bathhouse_h,motel_e,restroom_g,locker_h   # 검증용 방 8개
ROOMS=motel_a,pension_a,restroom_d,fitting_a,hotel_c,guesthouse_d,restroom_f,pool_locker,fitting_b,$HELD
```

**1) 방과 안테나 표**

```bash
python3 localization_3d/room_metadata.py                      # 방 점검(광선 추적 없음)
python3 localization_3d/raytrace_rooms.py --variants nop --scenes $ROOMS --bands 2g4 --seeds 0,1,2
python3 localization_3d/raytrace_dense_spots.py --scenes $ROOMS --bands 2g4 --seeds 0,1,2
python3 localization_3d/make_object_boxes.py nop
python3 localization_3d/make_object_boxes.py nop nocam        # 카메라를 숨긴 상자를 뺀 판, 3)에서 씁니다
python3 localization_3d/head_antenna_nec2.py
python3 localization_3d/add_front_end_gain.py localization_3d/nec_cab8_2g4_H4.npy localization_3d/nec_cab8_2g4.npy
```

**2) 위치 추정과 채점**

```bash
# 벽과 가구 위 네 자리
python3 localization_3d/run_room_localization.py $ROOMS design 2g4 0,1,2 XT40W40r_p2 wall4
python3 localization_3d/score_3d_error.py XT40W40r=wall4/XT40W40r_p2
# 근접 측정(검증용 방, 공중 자리)
export HOME_SEE=1 HOME_REFINE=1 HOME_POL=pair:2
python3 localization_3d/run_move_closer.py $HELD design 2g4 0,1,2 XT40W40r_p2 close2
python3 localization_3d/score_move_closer.py --ref 1 --scenes $HELD close2/XT40W40r_p2
# 화장실 칸마다 한 번씩 재는 절차
HOME_POL=stall:2 python3 localization_3d/run_move_closer.py restroom_e,restroom_g design 2g4 0,1,2 XT40W40r_p2 stall
python3 localization_3d/score_move_closer.py --scenes restroom_e,restroom_g --stalls 1 stall/XT40W40r_p2
```

**3) 지금 머리와 평평한 고리의 비교, 놓을 수 있는 자리만 쓴 대표 숫자**

```bash
export NEC_FILES=localization_3d/nec_cab8_2g4_H4.npy,localization_3d/nec_cab6_2g4_H4.npy
export ENG_CAL_PER_UNIT=1 HOME_BOXES=boxes_nop_nocam.npy HOME_DENSE_VAR=nop
for c in design real2; do
  python3 localization_3d/run_move_closer.py $HELD $c 2g4 0,1,2 XT40W40r_p2_near_disp,P0r_near_disp heads_$c
done
# 가구 윗면과 벽 거치대만 쓰는 근접 측정(U23). 둘째 폴더는 공중 자리와 짝지어 견줄 결과입니다
python3 localization_3d/raytrace_dense_spots.py --spots real --scenes $HELD --bands 2g4 --seeds 0,1,2
for c in design real2; do
  python3 localization_3d/run_move_closer_real_spots.py $HELD $c 0,1,2 XT40W40r_p2_near_disp real_$c
  python3 localization_3d/score_real_spots.py results3d/real_$c/XT40W40r_p2_near_disp results3d/heads_$c/XT40W40r_p2_near_disp
done
# 같은 측정을 실물 카드의 성질과 수신기의 규칙으로. 지금 대표 숫자가 이 값입니다. 가운데 두 줄은 부호와 행이 틀린 비율만 셉니다
for c in design real2; do
  python3 localization_3d/run_move_closer_real_spots.py $HELD ${c}_card 0,1,2 XT40W40r_p2_near_disp real_${c}_card
  python3 localization_3d/count_sign_errors.py $HELD ${c}_card 0,1,2 results3d/real_${c}_card/XT40W40r_p2_near_disp signs
  python3 localization_3d/count_sign_errors.py table results3d/signs/${c}_card
  python3 localization_3d/score_real_spots.py results3d/real_${c}_card/XT40W40r_p2_near_disp results3d/real_$c/XT40W40r_p2_near_disp
done
# 시험실 앞벽 두 자리(사람이 앉은 방의 광선 추적은 4)의 첫 줄)
for h in XT40W40r_p2_near_disp P0r_near_disp; do for c in design real2; do
  python3 localization_3d/score_exam_room_desks.py --pair-only $h $c none base exam_${h}_$c.npz
done; done
python3 localization_3d/summarize_exam_room_scores.py compare --groups pair "real2=exam_XT40W40r_p2_near_disp_real2.npz,exam_P0r_near_disp_real2.npz"
# 4)와 5)로 가기 전에 되돌립니다
unset ENG_CAL_PER_UNIT HOME_BOXES HOME_DENSE_VAR
export NEC_FILES=localization_3d/nec_cab8_2g4_H4.npy
```

비교용 고리 `P0r`의 표는 1)에서 만들어지지 않습니다. 커밋 `f446f4a`의 `sim/mysim/rod_heads.py`로 따로 만듭니다. 배치 이름은 `d120_16rk2i`와 끄덕인 두 자세입니다. 그다음 `add_front_end_gain.py`를 거칩니다.

**4) 시험실의 광선 추적과 원인 나누기**

```bash
python3 localization_3d/raytrace_rooms.py --variants base --scenes exam_s,lecture_c,seminar_g --bands 2g4 --seeds 0,1,2
python3 localization_3d/score_exam_room_desks.py XT40W40r_p2 design none base exam_design.npz
python3 localization_3d/summarize_exam_room_scores.py table 설계=exam_design.npz
# 앞벽 두 자리만, 현실 조건의 요소를 하나씩 되돌리기
mkdir -p ladder
python3 localization_3d/score_exam_room_desks.py --pair-only XT40W40r_p2 real2 none base ladder/XT40W40r_p2__real2__all.npz
python3 localization_3d/score_exam_room_desks.py --pair-only XT40W40r_p2 real2_no_cal none base ladder/XT40W40r_p2__real2_no_cal__all.npz
python3 localization_3d/summarize_exam_room_scores.py ladder ladder
```

**5) 약한 신호, 케이블, 위험 점검**

```bash
python3 localization_3d/run_room_localization.py $HELD design 2g4 0,1,2 XT40W40r_p2_base,XT40W40r_p2_pad6,XT40W40r_p2_pad6_m10,XT40W40r_p2_pad6_p10 snr
python3 localization_3d/cable_length_budget.py xt2 88.9
python3 localization_3d/sweep_hardware_risks_single_site.py 1200 all
```

걸리는 시간의 예입니다.

- 고시원 하나의 광선 추적: CPU 4코어로 6초, 촘촘한 자리는 27초
- 네 자리 추정의 방 하나: 노트북 GPU 8 ~ 9초, CPU 한 코어 약 50초
- 근접 측정의 방 하나: 노트북 GPU 4 ~ 9분, CPU 한 코어로 고시원 26분
- 메모리가 4 GB인 GPU는 `ENG_GPU_MEM=4.0e8`을 줍니다

## 5. 장면

방 17개는 사람이 없고, 시험실 3개는 사람이 앉아 있습니다. 방마다 카메라 40대를 시드 3개로 뽑습니다. 카메라의 35%는 작은 상자 안에, 10%는 얇은 유리 뒤에 숨깁니다.

| 방 그룹 | 방 | 쓰임 |
|---|---|---|
| A | `motel_a`, `pension_a`, `restroom_d`, `fitting_a` | 머리와 추정기를 고를 때 쓴 개발용 방 |
| C | `hotel_c`, `guesthouse_d`, `restroom_f`, `pool_locker`, `fitting_b` | 첫 확인 |
| B | `goshiwon_a`, `studio_b`, `restroom_e`, `sauna_locker` | 검증용 방. 판정에 씀 |
| D | `bathhouse_h`, `motel_e`, `restroom_g`, `locker_h` | 검증용 방. 판정에 씀 |
| 시험실 | `exam_s`, `lecture_c`, `seminar_g` | 의심 책상 채점 |

B와 D는 규칙을 고칠 때 쓰지 않기로 나눠 둔 방입니다. 머리를 고르는 판정에 여러 번 썼으므로 완전히 새 방은 아닙니다. 새 규칙은 A에서 고치고 B와 D로 확인합니다. 처음 보는 방에서 확인한 값은 아직 없습니다.

## 6. 알아 둘 함정

- **광선 추적은 돌릴 때마다 조금 다릅니다.** 고시원 하나를 다시 만들었더니 네 자리의 0.5 m 안 비율은 95.0%로 같았습니다. 두 자리에서는 67.5%가 60.0%와 62.5%로 달라졌습니다. 같은 숫자를 내려면 같은 자료를 씁니다.
- **`run_move_closer.py`는 가구가 없는 공중 자리에서 고릅니다.** 머리끼리 견줄 때만 씁니다. 목표와 견줄 값은 `run_move_closer_real_spots.py`로 냅니다(U23).
- **끄덕임 시차는 `_near_disp`와 `_near_full` 설정에서만 다룹니다.** 기본 설정은 평면파 신호이고, 추정기도 세 자세가 같은 자리에 있다고 봅니다. 실물 자료에는 `look_disp`를 켭니다.
- **보정 오차는 기본값에서 자리와 카메라마다 새로 뽑습니다.** 실물 한 대에 가까운 것은 `ENG_CAL_PER_UNIT=1`입니다.
- **`boxes_nop.npy`에는 카메라를 숨긴 상자가 섞여 있습니다.** 새 계산에는 `nocam` 판을 씁니다.
- **안테나 표는 2.4 GHz뿐입니다.** 막대 다이폴로 필름 안테나를 대신하고, PLA 뼈대는 넣지 않았습니다. 그래서 실물 보정표가 중요합니다.
- **유리 뒤 카메라는 실제보다 불리하게 나옵니다.** Sionna RT는 6 mm 유리 뒤에서 직접파를 내지 않습니다.
- **계산에서는 거리가 멀어져도 신호 대 잡음비가 나빠지지 않게 두었습니다.** 기준 안테나 쪽을 16.5 dB로 고정합니다. `design`과 `design_card`는 단자 B 앞 감쇠기의 손실 6 dB도 잡음에 넣지 않습니다. 그래서 멀거나 가려진 카메라는 실제로 더 나쁠 수 있습니다.
- **합격선은 결과를 본 뒤 바꾸지 않습니다.** 공간 종류마다 0.5 m 안 80%입니다.

구조를 고를 때 비교한 다른 머리와 배선의 계산은 커밋 [`f446f4a`](https://github.com/DeteCam/receiver/tree/f446f4a/sim)에 있습니다.
