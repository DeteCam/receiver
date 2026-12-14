# 조립 영상 · 그림을 그리는 코드

`hw/조립_시뮬레이션.mp4` · `.gif`, 3D 조립 뷰어(`web/`)와 `hw/img/`의 그림을 만든 코드다. **설계값으로 그린 그림이며 실물 사진이나 측정이 아니다.**

| 파일 | 내용 |
|---|---|
| `make_video.py` | 조립 영상. 출력 부품은 `hw/cad/parts.py`에서 그대로 가져오고, 전자 부품 · 나사 · 선은 단순한 모양으로 그린다. SP16T · SMA 커넥터 · 감쇠기 · ㄱ자 플러그 · 와고는 `parts.py`의 자리 상수(문서 · 판매 사진으로 잡은 치수)로 그린다. 단계 52개([조립 순서](../조립_순서.md)의 A~H)를 단계마다 mp4로 만든 뒤 잇는다. VTK로 그리고 PIL로 한글 자막을 넣는다 |
| `make_stills.py` | 조립된 모습 그림(`hw/img/수신기_외형_*.png`): 정면, 비스듬히, 뒤, 숙임, 덮개 없이, 벽, 투명 배경 |
| `make_wiring.py` | 배선 그림(`hw/img/배선도.png`) |
| `export_web.py` | 조립 영상의 부품 322개 · 단계 52개 · 움직임을 3D 조립 뷰어 자료(`web/scene.js`)로 뽑는다. 장면과 움직임은 `make_video.py`를 그대로 쓰고, 부품 · 나사 · 선 설명은 [조립 순서](../조립_순서.md)의 0.1 · 0.2 · 4절 표, [출력 판 목록](../cad/print/README.md), `web_info.py`에서 가져온다. 설명이 없는 부품이 있으면 멈춘다 |
| `web_info.py` | 뷰어에 넣는 전자 부품 · 선 설명(이름, 하는 일, 양 끝, 케이블 종류), 나사 조이는 정도, SD 카드 순서 |
| `web/` | 3D 조립 뷰어. `index.html`을 브라우저로 연다(three.js r128을 CDN에서 받으므로 인터넷이 필요하다) |
| `model.py` | 머리(고리 · 날개 · 기둥 · 레일 · 상자 · 축 자리)의 기준 치수. `hw/cad/check.py`가 출력 부품을 이 값과 견준다 |
| `r3d.py` | 작은 3D 그리기 도구(`model.py`가 쓴다) |

```bash
pip install vtk pillow cadquery==2.8 trimesh matplotlib    # ffmpeg, xvfb, Noto Sans CJK 글꼴(fonts-noto-cjk)이 필요하다
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py test       # 단계마다 마지막 장면 한 장씩 out/test_*.png
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py all        # out/assembly.mp4 (1280 × 720, 30 fps)
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py C13        # 한 단계만
xvfb-run -a -s "-screen 0 1280x720x24" python3 make_video.py G1,G2,G3   # 몇 단계만(쉼표로)
xvfb-run -a -s "-screen 0 1600x1200x24" python3 make_stills.py
python3 make_wiring.py
python3 export_web.py                                                   # web/scene.js (약 40초, 화면 없이 돈다)
```

- 이미 만든 단계 파일(`out/sNN_*.mp4`)이 있으면 `all`은 그 단계를 건너뛰고 잇기만 한다. 다시 그리려면 그 파일을 지우거나 단계 이름을 적어 돌린다.
- 단계가 많아 한 번에 그리면 오래 걸린다. 단계 이름을 쉼표로 나눠 여러 개를 동시에 돌린 뒤 `all`로 이으면 빠르다.
- `out/`은 저장소에 올리지 않는다(`.gitignore`). 다 이은 `out/assembly.mp4`를 `hw/조립_시뮬레이션.mp4`로 복사하고, gif는 끄덕이기 · 덮개 씌우기 · 완성 장면만 잘라 만든다.

## 3D 조립 뷰어 (`web/`)

- 왼쪽은 3D 장면, 오른쪽은 이 단계의 동작 · 준비물 · 부품 사전 · 단계 목록이다. 끌어서 돌리고 휠로 확대한다. 키: ← → 단계, 스페이스 재생.
- **자세히**를 켜면 나사 · 너트 · 선마다 카메라가 가까이 가서 천천히 보여 주고, 그 앞을 가리는 부품은 잠시 흐리게 한다. 끄면 영상과 같은 빠르기다.
- 동작 322개: 나사는 "N5 나사 2/3 · M3 × 10 나일론 둥근머리 · 2~3바퀴만 넣어 둡니다"처럼 몇 번째인지와 조이는 정도를, 선은 "D6 · Pico 핀 10 (GP7) → SP16T CTRL6"처럼 양 끝을 적는다. A1에서는 출력 판을 누르면 그 판의 부품이 조립된 자리에서 빛난다.
- `make_video.py`의 단계 · 부품이나 문서의 표를 고치면 `export_web.py`를 다시 돌려 `web/scene.js`를 같이 올린다. 영상과 뷰어가 같은 장면을 쓰므로 둘이 어긋나지 않게 한다.
