"""Still pictures of the assembled receiver (no captions) for the docs and slides.  Design values, not photos.
xvfb-run -a -s "-screen 0 1600x1200x24" python3 hardware/assembly_visuals/make_exterior_stills.py  ->  hardware/images/수신기_외형_*.png
Views: front, three-quarter, back, nodded forward, without the head cover, on the wall bracket, and one with a transparent
background."""
import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_assembly_video as V  # noqa: E402
import vtk  # noqa: E402
from PIL import Image  # noqa: E402
from vtk.util.numpy_support import vtk_to_numpy  # noqa: E402

P = V.P
OUT = os.path.join(V.HERE, "..", "images")
W, H = 1200, 900
V.W, V.H = W, H
V.REN = vtk.vtkRenderer()
V.REN.SetBackground(1.0, 1.0, 1.0)
V.REN.SetBackground2(0.90, 0.92, 0.95)
V.REN.GradientBackgroundOn()
V.RW = vtk.vtkRenderWindow()
V.RW.SetOffScreenRendering(1)
V.RW.AddRenderer(V.REN)
V.RW.SetSize(W, H)
V.RW.SetMultiSamples(8)
# studio lights: key from the upper left front, soft fill from the right, rim from behind, a little from above
V.REN.AutomaticLightCreationOff()
for (pos, inten, col) in (((700, -500, 900), 0.80, (1.0, 0.98, 0.95)), ((500, 900, 300), 0.40, (0.93, 0.96, 1.0)),
                          ((-800, 300, 500), 0.35, (1.0, 1.0, 1.0)), ((0, 0, 1500), 0.30, (1.0, 1.0, 1.0))):
    lg = vtk.vtkLight()
    lg.SetLightTypeToSceneLight()
    lg.SetPosition(*pos)
    lg.SetFocalPoint(0, 20, -100)
    lg.SetIntensity(inten)
    lg.SetColor(*col)
    lg.PositionalOff()
    V.REN.AddLight(lg)
hl = vtk.vtkLight()
hl.SetLightTypeToHeadlight()
hl.SetIntensity(0.42)
V.REN.AddLight(hl)
try:                                   # soft contact shadows (skipped where the OpenGL driver has no SSAO)
    V.REN.UseSSAOOn()
    V.REN.SetSSAORadius(28.0)
    V.REN.SetSSAOBias(1.0)
    V.REN.SetSSAOKernelSize(128)
    V.REN.SSAOBlurOn()
except Exception as e:  # noqa: BLE001
    print("no SSAO", e)

V.build()
ground = vtk.vtkRegularPolygonSource()                      # a large soft disc under the feet
ground.SetNumberOfSides(96)
ground.SetRadius(1500)
ground.SetCenter(0, 20, P.PL_Z0 - 10.0 - 0.5)
ground.Update()
g_it = V.add("ground", ground.GetOutput(), (0.955, 0.96, 0.97), spec=0.0)
g_it.actor.GetProperty().SetAmbient(0.55)
g_it.actor.GetProperty().SetDiffuse(0.5)
for it in V.SCENE.values():                                 # matte plastic
    if it.name.startswith(("H", "B", "W1")):
        it.actor.GetProperty().SetSpecular(0.10)

st = V.State()
V.apply(st, 1.0, V.STEPS[0], None)                          # the finished receiver, cover on
FINAL = set(st.visible) - {"ground"}
COVER = set(V.COVER_SET) | {f"N1c_{i}" for i in range(4)}
LID_SCREWS = {f"N1_{i}" for i in range(4)}
WALL = {"wall", "W1_wall_bracket", "cup_0", "cup_1", "lanyard"}


def shot(name, view, cover=True, nod=0.0, wall=False, floor=True):
    st.visible = set(FINAL) | (WALL if wall else set()) | ({"ground"} if floor and not wall else set())
    if not cover:
        st.visible = (st.visible - COVER) | LID_SCREWS
    st.nod = nod
    V.apply(st, 1.0, dict(ops=[], dur=1.0), None)
    V.set_cam(view, None, 1.0, None)
    if name:
        V.grab().save(os.path.join(OUT, f"수신기_외형_{name}.png"))


def transparent(name, view, size=(1600, 1200)):
    """The same picture with a transparent background (for slides)."""
    shot(None, view, floor=False)
    V.RW.SetSize(*size)
    V.RW.SetAlphaBitPlanes(1)
    V.REN.GradientBackgroundOff()
    V.REN.SetBackground(1.0, 1.0, 1.0)
    V.REN.SetBackgroundAlpha(0.0)
    V.set_cam(view, None, 1.0, None)
    V.RW.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(V.RW)
    w2i.SetInputBufferTypeToRGBA()
    w2i.ReadFrontBufferOff()
    w2i.Update()
    a = vtk_to_numpy(w2i.GetOutput().GetPointData().GetScalars()).reshape(size[1], size[0], 4)[::-1]
    img = Image.fromarray(np.ascontiguousarray(a), "RGBA")
    img.crop(img.getbbox()).save(os.path.join(OUT, f"수신기_외형_{name}.png"))


if __name__ == "__main__":
    front, hero = V.cam((0, 25, -92), 28, 16, 900), V.cam((0, 25, -95), 38, 11, 860)
    shot("정면", front)
    shot("비스듬히", hero)
    shot("뒤", V.cam((0, 25, -92), 205, 18, 900))
    shot("숙임", V.cam((0, 25, -92), 78, 8, 900), nod=P.NOD_MAX)
    shot("덮개_없이", front, cover=False)
    shot("벽", V.cam((-60, 25, -140), 35, 12, 1080), wall=True)
    transparent("투명", hero)
    print("ok")
