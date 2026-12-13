# AGENTS.md (receiver)

**작업 전에 [DeteCam/docs의 AGENTS.md](https://github.com/DeteCam/docs/blob/main/AGENTS.md)를 먼저 끝까지 읽는다.** 목표, 요구사항, 시뮬레이션 규칙, 검증 · 조사 · 구매 규칙은 그 파일이 기준이며 여기에 다시 적지 않는다. 지금 고른 설계는 [docs/현재_방향.md](https://github.com/DeteCam/docs/blob/main/현재_방향.md)에 있다.

이 저장소에만 해당하는 규칙:

1. 지금 설계는 [`specs/002-switch-ring-receiver`](specs/002-switch-ring-receiver/spec.md)다. 바꾸려면 스펙부터 고친다.
2. 시뮬레이션은 `sim/` 아래에 둔다. 새 계산을 돌리기 전에 `sim/plan_YYYYMMDD_이름.md`에 수신기 · 카메라 자리, 조건, 평가 장면, 판정 기준을 먼저 적는다. 결과 보고는 docs AGENTS.md 5.5절 형식을 따르고, 공간(5.2절)과 도구(5.3절) 규칙을 지킨다. 계산 목록 · 결과 · 다시 돌리는 법은 [`sim/README.md`](sim/README.md)에 모은다. `sim/`에는 지금 만드는 머리(XT40W40r)의 3차원 계산과 그 위에서 돌린 계산만 둔다. 머리나 절차를 바꿔 지난 계산이 지금 설계와 맞지 않게 되면 그 코드와 문서는 지우고, 남은 결론과 마지막 커밋을 README에 적는다.
3. 신호를 만드는 코드(`sim/mysim/gen_*.py`, `risk_synth.py`, `eng3d.py`의 합성 부분)와 추정기(`eng3d.py`의 추정 부분)는 서로의 내부 값을 읽지 않는다. 추정기는 사용자가 실제로 알 수 있는 방 정보만 받는다.
4. 큰 데이터(`sim/data_*/`, `sim/results3d*/`, `*.npy`)는 올리지 않는다. 다시 만드는 명령을 README에 적는다.
5. 스크립트에 내 컴퓨터의 경로를 적지 않는다. 자료 · 결과 · 안테나 표의 자리는 환경 변수(`DATA_ROOT`, `OUT_ROOT`, `NEC_FILES`)로 준다.
6. v6 코드와 숫자는 커밋 `75b2f11`(main 기록 안에 있음. 그 커밋을 가리키던 브랜치 `archive/v6-nano2`는 2026-12-13에 지웠다)에만 있다. 재현 말고는 쓰지 않는다.
7. 커밋 · PR은 [CONTRIBUTING](https://github.com/DeteCam/.github/blob/main/CONTRIBUTING.md) 규칙을 따르고 AI 도구 흔적을 남기지 않는다.
