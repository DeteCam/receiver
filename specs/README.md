# 스펙 목록 (`receiver`)

| 번호 | 스펙 | 상태 | 요약 |
|---|---|---|---|
| 002 | [`002-switch-ring-receiver`](002-switch-ring-receiver/spec.md) | 명세 · 시뮬레이션 단계 (실측 전) | 지름 12 cm 원 위 필름 안테나 16개를 ±40 mm 두 단에 ±45° 기울여 단 고리(XT40W40) + 기준 안테나, SP16T 스위치, Intel AX210, CM4. 머리를 0 · ±40° 끄덕이고, 수신기 1기를 벽 쪽 2자리 → 추정 위치 가까이(다가가 재기)로 옮겨 가며 잰다. 삼각대 없이 가구 위에 두고 자세는 폰 AR로. PCB 외주 없음 |
| 001 | `001-nano2-receiver` | 폐기 | v6, 84 mm 칩 안테나 PCB 2기. 브랜치 [`archive/v6-nano2`](https://github.com/DeteCam/receiver/tree/archive/v6-nano2)에 남아 있음. 그 숫자는 쓰지 않는다 |

- 002는 2026-11-24에 8소자 지름 약 10 cm 고리(움직이는 부품 없음)로 처음 적었고, 2026-11-26에 16소자 평평한 고리 + ±20° 끄덕임으로, 2026-12-02에 기울인 지그재그 고리 + ±40° 끄덕임 + 다가가 재기로 고쳤다. 바뀐 이유는 [docs/현재_방향.md](https://github.com/DeteCam/docs/blob/main/현재_방향.md) 8절(결정 기록)에 있다.
- 더 이전 구조(돌판 등)는 [receiver-legacy](https://github.com/DeteCam/receiver-legacy)에 있다.
