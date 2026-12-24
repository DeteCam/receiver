"""Still pictures of the assembled receiver (no captions) for the docs and slides.  Design values, not photos.
xvfb-run -a -s "-screen 0 1600x1200x24" python3 hardware/assembly_visuals/make_exterior_stills.py  ->  hardware/images/수신기_외형_*.png
Views: front, three-quarter, back, nodded forward, without the head cover, on the wall bracket, and one with a transparent
background."""
import os

import numpy as np
import vtk
from PIL import Image
from vtk.util.numpy_support import vtk_to_numpy

import make_assembly_video as V
from assembly_play import State, apply
from assembly_steps import STEPS
from assembly_views import cam
from parts_common import P
from scene_build import build
from scene_items import REN, SCENE, add
from scene_places import COVER_SET
from scene_style import HERE

OUT = os.path.join(HERE, "..", "images")
W, H = 1200, 900
V.SIZE[:] = W, H
WINDOW = V.window()                                         # the room and the light of studio.py
REN.SetBackground(1.0, 1.0, 1.0)
REN.SetBackground2(0.90, 0.92, 0.95)

build()
ground = vtk.vtkRegularPolygonSource()                      # a large soft disc under the feet
ground.SetNumberOfSides(96)
ground.SetRadius(1500)
ground.SetCenter(0, 20, P.PL_Z0 - 10.0 - 0.5)
ground.Update()
add("ground", ground.GetOutput(), (0.955, 0.96, 0.97), look="matte")

st = State()
apply(st, 1.0, STEPS[0], None)                          # the finished receiver, cover on
FINAL = set(st.visible) - {"ground"}
COVER = set(COVER_SET) | {f"N1c_{i}" for i in range(4)}
LID_SCREWS = {f"N1_{i}" for i in range(4)}
WALL = {n for n, it in SCENE.items() if it.group in ("wall", "wallplane")}
LOWER = Image.new("L", (W, H), 255)                         # mask of the part with the shadow of the feet
LOWER.paste(0, (0, 0, W, 560))
LOWER.paste(Image.linear_gradient("L").resize((W, 80)), (0, 560))


def shot(name, view, cover=True, nod=0.0, wall=False, floor=True):
    st.visible = set(FINAL) | (WALL if wall else set()) | ({"ground"} if floor and not wall else set())
    if not cover:
        st.visible = (st.visible - COVER) | LID_SCREWS
    st.nod = nod
    apply(st, 1.0, dict(ops=[], dur=1.0), None)
    V.set_cam(view, None, 1.0, None)
    if name:
        picture = V.grab()
        if "ground" in st.visible:              # the far edge of the disc shows as a faint line: leave it out up there
            st.visible.discard("ground")
            apply(st, 1.0, dict(ops=[], dur=1.0), None)
            picture = Image.composite(picture, V.grab(), LOWER)
        picture.save(os.path.join(OUT, f"수신기_외형_{name}.png"))


def transparent(name, view, size=(1600, 1200)):
    """The same picture with a transparent background (for slides)."""
    shot(None, view, floor=False)
    WINDOW.SetSize(*size)
    WINDOW.SetAlphaBitPlanes(1)
    REN.GradientBackgroundOff()
    REN.SetBackground(1.0, 1.0, 1.0)
    REN.SetBackgroundAlpha(0.0)
    V.set_cam(view, None, 1.0, None)
    V.follow_parts()
    WINDOW.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(WINDOW)
    w2i.SetInputBufferTypeToRGBA()
    w2i.ReadFrontBufferOff()
    w2i.Update()
    a = vtk_to_numpy(w2i.GetOutput().GetPointData().GetScalars()).reshape(size[1], size[0], 4)[::-1]
    img = Image.fromarray(np.ascontiguousarray(a), "RGBA")
    img.crop(img.getbbox()).save(os.path.join(OUT, f"수신기_외형_{name}.png"))


if __name__ == "__main__":
    front, hero = cam((0, 25, -92), 28, 16, 900), cam((0, 25, -95), 38, 11, 860)
    shot("정면", front)
    shot("비스듬히", hero)
    shot("뒤", cam((0, 25, -92), 205, 18, 900))
    shot("숙임", cam((0, 25, -92), 78, 8, 900), nod=P.NOD_MAX)
    shot("덮개_없이", front, cover=False)
    shot("벽", cam((-60, 25, -140), 35, 12, 1080), wall=True)
    transparent("투명", hero)
    print("ok")
