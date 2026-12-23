"""The photo studio of the assembly pictures: soft boxes in a bright room for light, physically based materials (metal,
plastic, matt PLA, clear plastic) and soft shade where parts come close to each other.  Used by make_assembly_video.py and
make_exterior_stills.py; the web viewer builds the same room in viewer.js."""
import os

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk

HERE = os.path.dirname(os.path.abspath(__file__))
TEXTURES = os.path.join(HERE, "web_viewer", "images", "textures")

# how a surface reflects light: (metal 0 / 1, roughness, opacity)
LOOKS = {"matte": (0.0, 0.85, 1.0),            # printed PLA, rubber, textile
         "plastic": (0.0, 0.42, 1.0),          # housings, wire insulation
         "board": (0.0, 0.34, 1.0),            # solder mask
         "glossy": (0.0, 0.16, 1.0),
         "metal": (1.0, 0.27, 1.0),            # plated or polished
         "cast": (1.0, 0.52, 1.0),             # die-cast or brushed
         "clear": (0.0, 0.10, 0.34)}           # the clear housing of the WAGO connectors

# the room: brightness at the horizon and how much brighter it gets upward; soft boxes (azimuth from..to, elevation from..to, light)
ROOM = (0.55, 0.25, 0.47)               # ... and the least: the light from the table (gold seen from the side is not brown)
SOFT_BOXES = ((20, 80, 25, 65, 4.0), (200, 250, 15, 60, 2.2), (290, 320, 35, 75, 3.0), (0, 360, 75, 90, 2.5))
# colours are given as they are seen (sRGB); the shader works in linear light
LINEAR = "//VTK::Color::Impl\n  diffuseColor = pow(diffuseColor, vec3(2.2));\n"
_pictures = {}


def room(h=128, w=256):
    """The room as an equirectangular picture (light, not colour)."""
    yy, xx = np.mgrid[0:h, 0:w]
    el, az = (0.5 - (yy + 0.5) / h) * 180.0, (xx + 0.5) / w * 360.0
    env = np.repeat(np.maximum(ROOM[0] + ROOM[1] * el / 90.0, ROOM[2])[..., None], 3, axis=2).astype(np.float32)
    for a0, a1, e0, e1, v in SOFT_BOXES:
        env[(az >= a0) & (az <= a1) & (el >= e0) & (el <= e1)] = v
    img = vtk.vtkImageData()
    img.SetDimensions(w, h, 1)
    a = numpy_to_vtk(env[::-1].reshape(-1, 3).copy(), deep=True)
    a.SetName("light")
    img.GetPointData().SetScalars(a)
    t = vtk.vtkTexture()
    t.SetInputData(img)
    t.SetColorModeToDirectScalars()
    t.MipmapOn()
    t.InterpolateOn()
    return t


def light_up(ren, head=0.6, shade=True):
    """Light the renderer with the room and a weak light from the camera; shade: darken gaps between parts."""
    ren.UseImageBasedLightingOn()
    ren.SetEnvironmentTexture(room())
    ren.SetEnvironmentUp(0, 0, 1)
    ren.SetEnvironmentRight(1, 0, 0)
    lamp = vtk.vtkLight()
    lamp.SetLightTypeToHeadlight()
    lamp.SetIntensity(head)
    ren.AddLight(lamp)
    if shade:
        ren.UseSSAOOn()
        ren.SetSSAORadius(18.0)
        ren.SetSSAOBias(0.4)
        ren.SetSSAOKernelSize(32)
        ren.SSAOBlurOn()
    ren.UseFXAAOn()                            # the shade pass has no multisampling
    return lamp


def picture(name):
    """A straightened seller photo (make_part_textures.py) as a texture."""
    if name not in _pictures:
        r = vtk.vtkJPEGReader()
        r.SetFileName(os.path.join(TEXTURES, name))
        t = vtk.vtkTexture()
        t.SetInputConnection(r.GetOutputPort())
        t.SetColorModeToDirectScalars()
        t.UseSRGBColorSpaceOn()
        t.MipmapOn()
        t.InterpolateOn()
        t.RepeatOff()
        t.EdgeClampOn()
        _pictures[name] = t
    return _pictures[name]


def material(actor, look, photo=None):
    """Give an actor one of the LOOKS; photo: the name of the picture its texture coordinates belong to."""
    metal, rough, opacity = LOOKS[look]
    p = actor.GetProperty()
    p.SetInterpolationToPBR()
    p.SetMetallic(metal)
    p.SetRoughness(rough)
    p.SetOpacity(opacity)
    if photo is not None:
        p.SetColor(1.0, 1.0, 1.0)
        p.SetBaseColorTexture(picture(photo))
        actor.GetMapper().ScalarVisibilityOff()
    else:
        actor.GetShaderProperty().AddFragmentShaderReplacement("//VTK::Color::Impl", True, LINEAR, False)
