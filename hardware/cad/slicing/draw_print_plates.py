"""Pictures of the plates: puts the STL files on the X1C bed (256 x 256 mm) at the places of PLATES in slice_bambu.py and draws them
from above at an angle.

xvfb-run -a -s "-screen 0 1280x720x24" python3 hardware/cad/slicing/draw_print_plates.py hardware/cad/stl hardware/cad/print/plates
xvfb-run is needed only without a display (OpenGL). Text is drawn in Noto Sans CJK, or in the default font if that is missing.
"""
import os
import sys

import numpy as np
import trimesh
import vtk
from PIL import Image, ImageDraw, ImageFont
from vtk.util.numpy_support import vtk_to_numpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from slice_bambu import BED, PLATES, VARIANTS  # noqa: E402

W, H = 800, 600
FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
         "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]


def font(size, bold=False):
    for f in (FONTS if bold else FONTS[1:] + FONTS[:1]):
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def poly(mesh):
    pts = vtk.vtkPoints()
    for v in mesh.vertices:
        pts.InsertNextPoint(*v)
    cells = vtk.vtkCellArray()
    for f in mesh.faces:
        cells.InsertNextCell(3)
        for i in f:
            cells.InsertCellPoint(int(i))
    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)
    nm = vtk.vtkPolyDataNormals()
    nm.SetInputData(pd)
    nm.SetFeatureAngle(35.0)
    nm.Update()
    return nm.GetOutput()


def actor(pd, rgb, spec=0.2):
    m = vtk.vtkPolyDataMapper()
    m.SetInputData(pd)
    a = vtk.vtkActor()
    a.SetMapper(m)
    a.GetProperty().SetColor(*rgb)
    a.GetProperty().SetSpecular(spec)
    a.GetProperty().SetSpecularPower(20)
    return a


def box_pd(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0))
    b.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return poly(b)


def draw(name, stl_dir, out_dir):
    desc, variant, colour, items = PLATES[name]
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.AddRenderer(ren)
    rw.SetSize(W, H)
    rw.SetMultiSamples(8)
    ren.AddActor(actor(box_pd(0, BED, 0, BED, -3.0, 0.0), (0.14, 0.15, 0.17), 0.05))           # bed
    ren.AddActor(actor(box_pd(18.0, 240.0, 0.0, 14.0, 0.0, 0.05), (0.32, 0.33, 0.36), 0.0))   # start line strip (kept free)
    zmax = 0.0
    for it in items:                                     # the picture needs only the first four values, not the part settings
        stl, cx, cy, rot = it[:4]
        m = trimesh.load(os.path.join(stl_dir, stl + ".stl"))
        if rot:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot), [0, 0, 1]))
        b = m.bounds
        m.apply_translation((cx - (b[0][0] + b[1][0]) / 2, cy - (b[0][1] + b[1][1]) / 2, -b[0][2]))
        zmax = max(zmax, float(m.bounds[1][2]))
        ren.AddActor(actor(poly(m), (0.80, 0.81, 0.80) if colour != "#1B2A57" else (0.36, 0.44, 0.68)))
    tall = max(0.0, zmax - 60.0)                        # step back so that tall parts (tower, cover, wall bracket) stay in the picture
    back = 1.0 + tall / 220.0
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(BED / 2, BED / 2 - 6, 0.4 * tall)
    cam.SetPosition(BED / 2, BED / 2 - 6 - (BED / 2 - 6 + 235.0) * back, 0.4 * tall + 400.0 * back)
    cam.SetViewUp(0, 0, 1)
    cam.SetViewAngle(30)
    ren.ResetCameraClippingRange()
    for pos, inten in (((BED * 0.2, -150.0, 420.0), 0.75), ((BED * 0.9, BED * 1.3, 300.0), 0.35)):
        light = vtk.vtkLight()
        light.SetLightTypeToSceneLight()
        light.SetPosition(*pos)
        light.SetFocalPoint(BED / 2, BED / 2, 0)
        light.SetIntensity(inten)
        ren.AddLight(light)
    head = vtk.vtkLight()
    head.SetLightTypeToHeadlight()
    head.SetIntensity(0.35)
    ren.AddLight(head)
    rw.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.ReadFrontBufferOff()
    w2i.Update()
    im = w2i.GetOutput()
    arr = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(H, W, -1)[::-1, :, :3]
    img = Image.fromarray(np.ascontiguousarray(arr))
    d = ImageDraw.Draw(img)
    d.text((18, 12), name.replace("_", " "), font=font(24, True), fill=(20, 24, 30))
    v = VARIANTS[variant]
    plate = {"Textured PEI Plate": "텍스처 PEI"}.get(v["curr_bed_type"], v["curr_bed_type"])     # every plate uses the textured PEI plate
    d.text((18, 46), f"설정: {variant} (벽 {v['wall_loops']} · 채움 {v['sparse_infill_density']}, {plate}, X1 Carbon, 판 256 × 256 mm, "
                     "앞쪽 띠는 비움)", font=font(14), fill=(60, 66, 76))
    img.save(os.path.join(out_dir, name + ".png"))


if __name__ == "__main__":
    stl_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):                       # keep only the pictures of the present plates
        if f.endswith(".png"):
            os.remove(os.path.join(out_dir, f))
    for name in PLATES:
        draw(name, stl_dir, out_dir)
        print(name)
