# C8 (2/2). 신호선: 드라이버와 기울기 센서로 (D11 ~ D18)

이전: [C8 (1/2). 신호선: Pico에서 안테나 스위치로 (D1 ~ D10)](C8a.md) · [차례](README.md) · 다음: [C9. 머리 쪽 전원선 꽂기](C9.md)

28번째 / 모두 95단계 · C. 머리 상자 · 자세한 글은 [조립 순서](../조립_순서.md#c-머리-상자)

![C8 (2/2). 신호선: 드라이버와 기울기 센서로 (D11 ~ D18)](images/C8b.webp)

드라이버에 미리 꽂은 D11 ~ D15의 다른 끝을 Pico에 꽂습니다. EN은 핀 15, STEP은 16, DIR은 17, GND는 18, VDD는 핀 36(3.3 V)입니다. 기울기 센서의 SDA는 핀 19, SCL은 20, GND는 38에 잇고, VCC는 D14의 Y 갈래에서 받습니다.

## 손에 둘 것

| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;그림&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; | 부품 | 수&#8288;량 | 설명 |
| --- | --- | --- | --- |
| <img src="../assembly_visuals/web_viewer/images/parts/26_듀폰_점퍼선.jpg" width="110" alt=""> | 듀폰 암–암 10 cm, 검정 | 1 | D18 |
| <img src="../assembly_visuals/web_viewer/images/parts/26_듀폰_점퍼선.jpg" width="110" alt=""> | 듀폰 암–암 10 cm | 2 | D16, D17 |

**앞에서 조립해 둔 것**: 선 D11 ~ D15

**도구**: 핀셋

## 꼭 지킬 것

- 드라이버 쪽 STEP · DIR · EN은 책상에서 먼저: 상자 안에서는 못 집음
- Pico의 앞벽 쪽 플러그는 핀셋으로 맞춘 뒤 위에서 누르기
- 5 V와 15 V를 Pico와 센서 핀에 잇지 않기
- 꽂은 플러그는 하나씩 살짝 당겨 보기

## 하나씩 하기

**1. 선 잇기** · D11 · 모터 드라이버 EN에 미리 꽂은 선의 다른 끝을 Pico 15번 (GP11)에 꽂기

듀폰 암–암 10 cm

![1번을 마친 모습](images/C8b_1.webp)

**2. 선 잇기** · D12 · 모터 드라이버 STEP에 미리 꽂은 선의 다른 끝을 Pico 16번 (GP12)에 꽂기

![2번을 마친 모습](images/C8b_2.webp)

**3. 선 잇기** · D13 · 모터 드라이버 DIR에 미리 꽂은 선의 다른 끝을 Pico 17번 (GP13)에 꽂기

![3번을 마친 모습](images/C8b_3.webp)

**4. 선 잇기** · D15 · 모터 드라이버 GND (VDD 옆)에 미리 꽂은 선의 다른 끝을 Pico 18번 (GND)에 꽂기

듀폰 암–암 10 cm, 검정

![4번을 마친 모습](images/C8b_4.webp)

**5. 선 잇기** · D14 · 모터 드라이버 VDD에 미리 꽂은 선의 다른 끝을 Pico 36번 (3V3 OUT)에 꽂기

듀폰 Y 갈래(암 1 → 암 2), 주황

![5번을 마친 모습](images/C8b_5.webp)

**6. 선 잇기** · D14 · D14 Y 갈래의 다른 쪽 → 기울기 센서 VCC

듀폰 Y 갈래, 주황

![6번을 마친 모습](images/C8b_6.webp)

**7. 선 잇기** · D16 · Pico 19번 (GP14) → 기울기 센서 SDA

듀폰 암–암 10 cm

![7번을 마친 모습](images/C8b_7.webp)

**8. 선 잇기** · D17 · Pico 20번 (GP15) → 기울기 센서 SCL

![8번을 마친 모습](images/C8b_8.webp)

**9. 선 잇기** · D18 · Pico 38번 (GND) → 기울기 센서 GND

듀폰 암–암 10 cm, 검정

![9번을 마친 모습](images/C8b_9.webp)

## 끝나고 볼 것

![단계를 마친 모습: C8 (2/2). 신호선: 드라이버와 기울기 센서로 (D11 ~ D18)](images/C8b_end.webp)

---

이전: [C8 (1/2). 신호선: Pico에서 안테나 스위치로 (D1 ~ D10)](C8a.md) · [차례](README.md) · 다음: [C9. 머리 쪽 전원선 꽂기](C9.md)
