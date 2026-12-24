"""Plays a step of a bench test: where every part stands at time t, the camera, and what is written over the picture.

A step is a dict made by T().  Its parts are the items of scene_items.SCENE; an item belongs to a rig (item.rig), and
moves(t) of the step gives the place of every rig as a 4 x 4 matrix (identity: where the part is in the finished set-up).
A cable follows the rig of its plug with one end and another rig with the other (add_cable).  Where both ends are carried
about, it is a hose (add_hose): it keeps its length, so a plug that is too far away stops the film with an error."""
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


def add_hose(name, ends, length, r, colour, low=-1e9, sag=0.0, faces=()):
    """A cable of this length (mm) between two plugs.  ends: twice (rig, where the cable begins, the way it leaves), in the
    place where the rig is at rest.  low: the height of the desk under it.  sag: how much it hangs down (0 .. 1).
    faces: undersides (rig, x0, x1, y0, y1, z at rest) that the cable lies on, not in, while they look up."""
    it = add(name, tube([(0, 0, 0), (1, 0, 0)], r), colour)
    it.rig, it.hose, it.cable_r, it.faces = None, (name, ends, length, low + r, sag), r, faces
    return it


def facing_up(faces, places, r):
    """The undersides as they lie now: (x0, x1, y0, y1, height of a cable on it, how far it is turned up: 0 .. 1)."""
    out = []
    for rig, x0, x1, y0, y1, z in faces:
        m = places.get(rig, STILL)
        turned = float(np.clip((-m[2, 2] - 0.8) / 0.2, 0.0, 1.0))
        if turned > 0.0:
            c = np.array([moved_to(m, (x, y, z)) for x in (x0, x1) for y in (y0, y1)])
            out.append((c[:, 0].min(), c[:, 0].max(), c[:, 1].min(), c[:, 1].max(), c[:, 2].mean() + r, turned))
    return out


def laid_on(p, faces, steep=1.5):
    """The points of a cable that lies on the faces under it and comes down beyond their edges, no steeper than this."""
    z = p[:, 2].copy()
    for x0, x1, y0, y1, top, turned in faces:
        on = (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)
        z[on] += turned * np.maximum(0.0, top - z[on])
    step = steep * np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1)
    for i in range(1, len(z) - 1):
        z[i] = max(z[i], z[i - 1] - step[i - 1])
    for i in range(len(z) - 2, 0, -1):
        z[i] = max(z[i], z[i + 1] - step[i])
    return np.column_stack([p[:, :2], z])


def hose_way(name, p0, d0, p1, d1, length, low=-1e9, sag=0.0, n=40, faces=()):
    """The points of a hose from p0 (it leaves along d0) to p1 (along d1, seen from that plug): the smooth curve of that length."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    away = float(np.linalg.norm(p1 - p0))
    if away > length:
        raise ValueError(f"{name}: its ends are {away:.0f} mm apart, but it is only {length:.0f} mm long")
    s = np.linspace(0.0, 1.0, n + 1)[:, None]
    h = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, 3 * s ** 2 - 2 * s ** 3, s ** 2 - s ** 3

    def way(pull):
        p = h[0] * p0 + h[1] * pull * d0 + h[2] * p1 + h[3] * pull * d1
        return laid_on(p, faces) if faces else p

    a, b = 0.0, 8.0 * length
    for _ in range(26):
        m = (a + b) / 2.0
        a, b = (m, b) if polyline_len(way(m))[-1] < length else (a, m)
    p = way(a)
    p[:, 2] -= sag * (p[:, 2] - np.interp(s[:, 0], [0.0, 1.0], [p0[2], p1[2]])) * np.sin(np.pi * s[:, 0]) ** 2
    p[:, 2] = np.maximum(p[:, 2], low)
    return p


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
    if hasattr(it, "hose"):
        name, ends, length, low, sag = it.hose
        at = [(places.get(rig, STILL), np.asarray(p, float), np.asarray(d, float)) for rig, p, d in ends]
        shown = tuple(np.round([m for m, _, _ in at], 3).ravel())
        if shown != it.shown:
            (p0, d0), (p1, d1) = ((np.array(moved_to(m, p)), m[:3, :3] @ d) for m, p, d in at)
            way = hose_way(name, p0, d0, p1, d1, length, low, sag, faces=facing_up(it.faces, places, it.cable_r))
            it.mapper.SetInputData(tube(smooth_pts(way, 0.9)[0] if it.faces else way, it.cable_r))
            it.shown = shown
        return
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
