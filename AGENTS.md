# receiver 작업 규칙

> **이 문서로 알 수 있는 것**: receiver 저장소에만 해당하는 규칙. 목표, 요구사항, 시뮬레이션 · 검증 · 구매 · 문서 규칙은 [docs의 AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md)가 기준이다.

## 먼저 읽을 것

1. [docs README](https://github.com/DeteCam/docs/blob/main/README.md): 무엇을 만들고 어디까지 왔나
2. [docs AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md): 목표와 지킬 것
3. [할 일](https://github.com/DeteCam/docs/blob/main/할_일.md): 지금 할 일과 기다리는 것
4. [결정과 근거](https://github.com/DeteCam/docs/blob/main/design/결정과_근거.md), [버린 방향](https://github.com/DeteCam/docs/blob/main/design/버린_방향.md): 하드웨어나 계산이 왜 이런지. 바꾸자고 하기 전에 반드시 읽는다.
5. 이 저장소의 [README](README.md)와 [수신기 스펙](specs/002-switch-ring-receiver/spec.md)

## 설계와 하드웨어

1. 수신기 설계의 기준은 [스펙](specs/002-switch-ring-receiver/spec.md)이다. 바꾸려면 스펙부터 고친다.
2. 출력 부품의 모양을 바꾸면 `hardware/cad/check_part_geometry.py`를 모두 돌려 다른 출력 부품, 산 부품과 맞는지 먼저 본다. 통과하면 STL, G-code, 그림, 조립 순서, 조립 영상도 함께 맞춘다.
3. 사서 쓰는 부품의 치수와 근거는 docs의 [부품 치수와 무게](https://github.com/DeteCam/docs/blob/main/research/부품_치수와_무게.md)에 적는다. CAD가 그 표와 다른 값을 쓰면 [`hardware/cad/README.md`](hardware/cad/README.md) 4절에 이유와 함께 적는다.

## 시뮬레이션

4. 새 계산은 돌리기 전에 계획을 적는다. 수신기와 카메라의 자리, 조건, 평가할 방, 판정 기준을 `simulation/결과_위치_추정.md` 6절에 적어 먼저 커밋하고, 결과를 본 뒤에는 바꾸지 않는다. 계획 문서를 따로 만들지 않는다.
5. `simulation/`에는 지금 머리(기울인 지그재그 고리)의 계산만 둔다. 지금 설계와 맞지 않게 된 계산은 지우고, 결론과 마지막 커밋을 [`simulation/README.md`](simulation/README.md)에 남긴다.
6. 신호를 만드는 코드와 추정기는 서로의 내부 값을 읽지 않는다. 추정기는 사용자가 실제로 알 수 있는 방 정보만 받는다.
   - 방을 만드는 쪽: `realistic_rooms.py`, `scene_builder.py`, `make_object_boxes.py`, `real_spots.py`
   - 전파를 구하는 쪽: `raytrace_rooms.py`, `raytrace_dense_spots.py`, `path_tracing.py`
   - CSI를 만드는 쪽: `synthesize_csi.py`, `signal_model.py`, `measured_card.py`
   - 추정하는 쪽: `grid_estimator.py`
   - `estimator_engine.py`는 CSI를 만드는 쪽과 추정하는 쪽을 한 번에 불러오는 파일이다. 새 계산 코드를 여기에 넣지 않는다.
7. 큰 데이터(`simulation/data_*/`, `simulation/results3d*/`, `*.npy`)는 올리지 않는다. 다시 만드는 명령을 적어 둔다.
8. 스크립트에 내 컴퓨터의 경로를 적지 않는다. 자료, 결과, 안테나 표의 자리는 환경 변수 `DATA_ROOT`, `OUT_ROOT`, `NEC_FILES`로 준다.
9. v6 코드와 숫자는 커밋 `75b2f11`에만 있다. 재현할 때 말고는 쓰지 않는다.

## 이름과 커밋

10. 폴더는 줄이지 않은 영어 소문자와 밑줄로 짓는다. 예: `localization_3d`.
11. 사람이 읽는 문서와 그림은 내용을 그대로 말하는 한국어와 밑줄로 짓는다. 차례 번호는 두 자리다. 예: `01판_받침통`.
12. 코드 이름은 영어로 짓는다. 실행하는 스크립트는 동사로, 가져다 쓰는 모듈은 명사로 시작한다. 예: `make_assembly_video.py`, `estimator_engine.py`.
13. 커밋 범위는 맨 위 폴더 이름(`hardware`, `simulation`, `specs`, `firmware`, `csi-capture`, `daemon`)이다. 범위에는 밑줄을 쓸 수 없어 붙임표로 적는다.
14. 커밋과 PR에 AI 도구 흔적을 남기지 않는다.
