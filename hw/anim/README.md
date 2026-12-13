# 조립 영상 · 그림을 그리는 코드

`hw/조립_시뮬레이션.mp4` · `.gif`와 `hw/img/`의 그림을 만든 코드다. **설계값으로 그린 그림이며 실물 사진이나 측정이 아니다.**

| 파일 | 내용 |
|---|---|
| `make_video.py` | 조립 영상. 출력 부품은 `hw/cad/parts.py`에서 그대로 가져오고, 전자 부품 · 나사 · 선은 단순한 모양으로 그린다. SP16T · SMA 커넥터 · 감쇠기 · ㄱ자 플러그 · 와고는 `parts.py`의 자리 상수(문서 · 판매 사진으로 잡은 치수)로 그린다. 단계 52개([조립 순서](../조립_순서.md)의 A~H)를 단계마다 mp4로 만든 뒤 잇는다. VTK로 그리고 PIL로 한글 자막을 넣는다 |
| `make_stills.py` | 조립된 모습 그림(`hw/img/수신기_외형_*.png`): 정면, 비스듬히, 뒤, 숙임, 덮개 없이, 벽, 투명 배경 |
| `make_wiring.py` | 배선 그림(`hw/img/배선도.png`) |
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
```

- 이미 만든 단계 파일(`out/sNN_*.mp4`)이 있으면 `all`은 그 단계를 건너뛰고 잇기만 한다. 다시 그리려면 그 파일을 지우거나 단계 이름을 적어 돌린다.
- 단계가 많아 한 번에 그리면 오래 걸린다. 단계 이름을 쉼표로 나눠 여러 개를 동시에 돌린 뒤 `all`로 이으면 빠르다.
- `out/`은 저장소에 올리지 않는다(`.gitignore`). 다 이은 `out/assembly.mp4`를 `hw/조립_시뮬레이션.mp4`로 복사하고, gif는 끄덕이기 · 덮개 씌우기 · 완성 장면만 잘라 만든다.
