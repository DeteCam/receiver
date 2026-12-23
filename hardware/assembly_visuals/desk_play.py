"""Plays a step of a bench test: where every part stands at time t, the camera, and what is written over the picture.

A step is a dict made by T().  Its parts are the items of scene_items.SCENE; an item belongs to a rig (item.rig), and
moves(t) of the step gives the place of every rig as a 4 x 4 matrix (identity: where the part is in the finished set-up).
A cable follows the rig of its plug with one end and another rig with the other (add_cable)."""
import numpy as np
import vtk

from assembly_overlay import Pen, overlay
from assembly_play import ease
from make_assembly_video import set_cam
from scene_items import REN, SCENE, add
from shapes import polyline_len, smooth_pts, tube

READ = 17.0                                        # letters of a caption that are read in a second
STILL = np.eye(4)


def T(code, title, text, dur, view, show, moves=None, labels=(), note=None, draw=None, changes=(), orbit=0.0, cut=False):
    """show: names of items, or (name, from, to) in seconds.  draw(pen, t): what is drawn over the picture.  changes: when
    that changes.  orbit: how far the camera turns (deg).  cut: the camera jumps to this step."""
    return dict(code=code, title=title, text=text, dur=max(dur, len(text) / READ), view=view, show=list(show), moves=moves or (lambda t: {}),
                labels=list(labels), note=note, draw=draw, changes=list(changes), orbit=orbit, cut=cut, ops=[])


# ---------------------------------------------------------------- places
def shift(x, y, z):
    m = np.eye(4)
    m[:3, 3] = x, y, z
    return m


def turn(axis, deg, at=(0.0, 0.0, 0.0)):
    """A turn about the line through `at` along x, y or z."""
    a, m = np.radians(deg), np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    m[i, i] = m[j, j] = np.cos(a)
    m[i, j], m[j, i] = -np.sin(a), np.sin(a)
    m[:3, 3] = np.asarray(at, float) - m[:3, :3] @ np.asarray(at, float)
    return m


def then(*moves):
    """One move after another."""
    out = np.eye(4)
    for m in moves:
        out = m @ out
    return out


def ramp(t, t0, t1, a=0.0, b=1.0):
    """From a to b between t0 and t1: numbers or points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a + (b - a) * ease((t - t0) / max(1e-6, t1 - t0))


def hop(t, t0, t1, high):
    """A lift between t0 and t1: a part that is carried from one place to another."""
    return high * float(np.sin(np.pi * ease((t - t0) / max(1e-6, t1 - t0)))) if t0 < t < t1 else 0.0


def moved_to(m, p):
    return tuple(m[:3, :3] @ np.asarray(p, float) + m[:3, 3])


# ---------------------------------------------------------------- items
def add_cable(name, points, r, colour, rig=None, far=None, held=15.0, loose=0.6):
    """A cable through the points.  rig: moves its first `held` mm; from there on the cable follows less and less, and the part
    beyond the share `loose` of its length not at all: that one goes with the rig `far`."""
    curve = smooth_pts(points, 0.9)[0]
    it = add(name, tube(curve, r), colour)
    s = polyline_len(curve)
    f = np.clip((s - held) / max(1e-6, loose * s[-1] - held), 0.0, 1.0)
    it.rig, it.far, it.cable, it.cable_r = rig, far, curve, r
    it.weight = (1.0 - f * f * (3 - 2 * f))[:, None]
    return it


def add_wave(name):
    """A radio wave on its way; moves(t)["waves"] gives {name: (its sender, radius, opacity, where it goes or None: all round)}."""
    it = add(name, tube([(0, 0, 0), (1, 0, 0)], 0.1), (1.0, 0.62, 0.08), look="glossy")
    it.rig, it.wave = "waves", True
    return it


def ring(centre, r, to=None):
    """All round: a flat ring.  To a place: an upright arc on the way there, as in the sign for Wi-Fi."""
    if to is None:
        a = np.linspace(0.0, 2 * np.pi, 97)
        return tube(np.asarray(centre, float) + r * np.column_stack([np.cos(a), np.sin(a), 0 * a]), 0.008 * r + 1.0, 8)
    way = np.asarray(to, float) - np.asarray(centre, float)
    a = np.linspace(-1.0, 1.0, 33) * min(0.7, float(np.arcsin(min(1.0, 260.0 / r))))
    line = np.asarray(centre, float) + r * (np.outer(np.cos(a), way / np.linalg.norm(way)) + np.outer(np.sin(a), [0.0, 0.0, 1.0]))
    return tube(line, 0.0035 * float(np.linalg.norm(way)) + 2.0, 8)


def put(it, places):
    """Moves an item to the place of its rig."""
    m = places.get(it.rig, STILL)
    if hasattr(it, "cable"):
        p, far = it.cable, places.get(it.far, STILL)
        near, away = p @ m[:3, :3].T + m[:3, 3], p @ far[:3, :3].T + far[:3, 3]
        shown = tuple(np.round([m, far], 3).ravel())
        if shown != it.shown:
            it.mapper.SetInputData(tube(it.weight * near + (1.0 - it.weight) * away, it.cable_r))
            it.shown = shown
        return
    v, q = vtk.vtkTransform(), vtk.vtkMatrix4x4()
    for i in range(4):
        for j in range(4):
            q.SetElement(i, j, m[i, j])
    v.SetMatrix(q)
    it.actor.SetUserTransform(v)


def visible(step, t):
    return {e if isinstance(e, str) else e[0] for e in step["show"]
            if isinstance(e, str) or e[1] <= t < (e[2] if len(e) > 2 else 1e9)}


def pose(step, t, last_view=None):
    """Moves the parts and the camera.  Gives back what writes the words on the picture (for make_assembly_video.pictures)."""
    places, on = step["moves"](t), visible(step, t)
    waves = places.get("waves", {})
    for name, it in SCENE.items():
        seen = name in on or name in waves
        it.actor.SetVisibility(seen)
        if name in waves:
            centre, r, opacity, to = waves[name]
            it.mapper.SetInputData(ring(centre, r, to))
            it.actor.GetProperty().SetOpacity(opacity)
            it.shown = (round(r, 2), round(opacity, 3))
        elif seen:
            put(it, places)
    set_cam(step["view"], None if step["cut"] else last_view, t, step, extra_az=step["orbit"] * ease(t / step["dur"]))
    lens = REN.GetActiveCamera()
    lens.SetWindowCenter(0.0, 0.0)
    away = lens.GetDistance()
    lens.SetClippingRange(max(lens.GetClippingRange()[0], 0.2 * away), lens.GetClippingRange()[1])      # the floor goes on behind the camera
    REN.SetSSAORadius(18.0 if away < 1500.0 else 90.0)                                                  # the soft shade: in gaps of this size
    REN.SetSSAOBias(0.4 if away < 1500.0 else away / 400.0)

    def words(img):
        out = overlay(img, step, t)
        if step["draw"]:
            step["draw"](Pen(out), t)
        return out
    return words
