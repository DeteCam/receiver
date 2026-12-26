"""Plays a step: where every item stands, what is shown and how far a wire has grown at time t (State, apply())."""
import math

import numpy as np
import vtk

from assembly_steps import STRETCH
from loose_jumpers import LOOSE, PER_SHAPE, plug_at
from parts_common import P, ZP
from parts_drive import PIN_LOCKED, PIN_UP
from scene_items import SCENE, stretch_pts, wire_pd
from scene_places import WRAP
from scene_props import TOOLS, tool_for
from shapes import partial, polyline_len


RIDER = {f"{n}_park": f"jplug_{LOOSE[n][0].lower()}" for n in LOOSE}      # a loose jumper -> the plug that hangs on it


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def along(points, t):
    """The value at time t of something that goes through (time, value) points, slowly at each of them."""
    if t <= points[0][0]:
        return points[0][1]
    for (ta, a), (tb, b) in zip(points[:-1], points[1:]):
        if t <= tb:
            return a + (b - a) * ease((t - ta) / max(1e-6, tb - ta))
    return points[-1][1]


class State:
    def __init__(self):
        self.visible = set()
        self.opacity = {}
        self.lift = {}            # name -> z offset (exploded lid group)
        self.head_dz = 0.0        # head away from the base (E steps)
        self.head_dx = 0.0        # head toward the room (F1-F3: it stands on the table in front of the base)
        self.whole = np.zeros(3)  # whole receiver offset (H1)
        self.nod = 0.0
        self.swapped = set()
        self.drive_dy = 0.0
        self.persist = {}         # name -> offset kept after a step (screws left half way)
        self.spin = {}            # name -> turn kept after a step (twist rings)
        self.grow = {}            # wire name -> grown part (0..1), kept between steps (a cable grows over D7b-d)
        self.pull = {}            # loose jumper -> how far it is through its shapes (loose_jumpers.py), kept between steps


def head_names():
    return [n for n, it in SCENE.items() if it.group == "head"]


def place(it, st, extra=(0, 0, 0), spin=0.0):
    """Set the user transform of an item: nod (head), lifts, offsets."""
    t = vtk.vtkTransform()
    t.PostMultiply()
    if spin and getattr(it, "axis", None) is not None:
        t.Translate(*(-it.head))
        t.RotateWXYZ(spin, *it.axis)
        t.Translate(*it.head)
    off = np.array(extra, float) + np.array([0, 0, st.lift.get(it.name, 0.0)])
    if it.group == "drive":
        off = off + np.array([0, st.drive_dy, 0])
    t.Translate(*off)
    if it.group == "head":
        t.Translate(0, 0, -ZP)
        t.RotateY(st.nod)
        t.Translate(0, 0, ZP)
        t.Translate(st.head_dx, 0, st.head_dz)
    if it.group != "wallplane" and it.group != "wall":
        t.Translate(*st.whole)
    it.actor.SetUserTransform(t)


def apply(st, t, step, frames_t):
    """Draw the state of `step` at time t (s).  Ops that started before t are applied."""
    extras = {}
    spins = {}
    st.visible.difference_update(TOOLS)
    for op in step["ops"]:
        k = op[0]
        if k == "fly":
            _, n, off, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
            f = ease((t - t0) / max(1e-6, t1 - t0))
            extras[n] = (1 - f) * np.array(off, float)
            if t < t0:
                SCENE[n].actor.VisibilityOff()
        elif k == "ring_set":
            st.spin[op[1]] = op[2]
        elif k == "ring_turn":
            _, n, a0, a1, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            spins[n] = a0 + (a1 - a0) * f
            if t >= t1:
                st.spin[n] = a1
        elif k == "fly2":
            _, ns, off0, off1, t0, t1, t2 = op
            for n in ns:
                if t >= t0:
                    st.visible.add(n)
                if t < t1:
                    f = ease((t - t0) / max(1e-6, t1 - t0))
                    extras[n] = (1 - f) * np.array(off0, float) + f * np.array(off1, float)
                else:
                    f = ease((t - t1) / max(1e-6, t2 - t1))
                    extras[n] = (1 - f) * np.array(off1, float)
                if t < t0:
                    SCENE[n].actor.VisibilityOff()
        elif k == "show_fly":
            _, ns, off, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                st.visible.add(n)
                extras[n] = (1 - f) * np.array(off, float)
        elif k == "screw" or k == "screw_part":
            n, t0, t1 = op[1], op[2], op[3]
            frac_end = op[4] if len(op) > 4 else 1.0
            frac_start = op[5] if len(op) > 5 else 0.0
            it = SCENE[n]
            if t < t0 and n in extras:            # a second op on the same screw waits for its start (BP3)
                continue
            if t >= t0:
                st.visible.add(n)
            f = frac_start + (frac_end - frac_start) * ease((t - t0) / max(1e-6, t1 - t0))
            dist = (it.length + 18.0) * (1.0 - f)
            extras[n] = -it.axis * dist
            spins[n] = -720.0 * f if f > 0.4 else 0.0
            if k == "screw_part":
                st.persist[n] = extras[n] if frac_end < 1.0 else np.zeros(3)
        elif k == "carry":                    # parts held in the hand at an offset from ts, brought in between t0 and t1
            _, ns, off, ts, t0, t1 = op[:6]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                if t >= ts:
                    st.visible.add(n)
                    extras[n] = (1 - f) * np.array(off, float)
        elif k == "screw_carry":              # ... a screw turned into such a held part (t0..t1), then carried in with it (tm0..tm1);
            _, n, off, t0, t1, tm0, tm1 = op[:7]                  # with a last number below 1 it stays that far in (like screw_part)
            frac_end = op[7] if len(op) > 7 else 1.0
            it = SCENE[n]
            if t >= t0:
                st.visible.add(n)
            f = frac_end * ease((t - t0) / max(1e-6, t1 - t0))
            g = ease((t - tm0) / max(1e-6, tm1 - tm0))
            extras[n] = -it.axis * (it.length + 18.0) * (1.0 - f) + (1 - g) * np.array(off, float)
            spins[n] = -720.0 * f if f > 0.4 else 0.0
            if frac_end < 1.0:
                st.persist[n] = extras[n]
        elif k == "path":                     # ... parts taken through (t, offset) points; they stay where the last one is
            _, ns, way = op[:3]
            if t >= way[0][0]:
                off = along([(ta, np.array(o, float)) for ta, o in way], t)
                for n in ns:
                    st.visible.add(n)
                    extras[n] = st.persist[n] = off
        elif k == "hook":                     # ... a cover brought tilted to its left edge (t0..t1), `side` beside its place,
            _, n, off, side, deg, t0, t1, t2 = op                 # then swung home about that edge (t1..t2): its lip goes
            if t >= t0:                                           # behind the wall by itself
                st.visible.add(n)
                left = 1 - ease((t - t1) / max(1e-6, t2 - t1))
                extras[n] = (1 - ease((t - t0) / max(1e-6, t1 - t0))) * np.array(off, float) + left * np.array(side, float)
                spins[n] = deg * left
        elif k == "pull":                     # ... the loose end of a jumper taken through its shapes: (t, shape) points
            if t >= op[2][0][0]:
                st.pull[op[1]] = along(op[2], t)
        elif k == "unhook":                   # ... the same cover pulled open about its left edge (t0..t1) and taken away (t1..t2)
            _, n, off, side, deg, t0, t1, t2 = op
            if t >= t0:
                st.visible.add(n)
                wide = ease((t - t0) / max(1e-6, t1 - t0))
                extras[n] = wide * np.array(side, float) + ease((t - t1) / max(1e-6, t2 - t1)) * np.array(off, float)
                spins[n] = deg * wide
                if t >= t2:
                    st.visible.discard(n)
        elif k == "fly_out":                  # ... a part taken away (the gap gauge T1 after F8)
            _, n, off, t0, t1 = op[:5]
            if t >= t0:
                f = ease((t - t0) / max(1e-6, t1 - t0))
                if t < t1:
                    st.visible.add(n)
                    extras[n] = f * np.array(off, float)
                else:
                    st.visible.discard(n)
        elif k == "nod_path":                 # ... the head nodded through (t, deg) points (G1a, G1b)
            st.nod = along(op[1], t)
        elif k == "lever":                    # ... the levers of the suction cups through (t, 0 = up .. 1 = pressed down) points
            up = 1.0 - along(op[2], t)        # (after the op that moves the cups: its shift stays)
            for n in op[1]:
                spins[n] = 90.0 * up
                extras[n] = extras.get(n, np.zeros(3)) + np.array([(PIN_UP - PIN_LOCKED) * up, 0.0, 0.0])
        elif k == "reshape":                  # ... one shape of an item for another at t0 (the cord: clipped, threaded up, tied)
            _, olds, news, t0 = op[:4]
            if t >= t0:
                for n in olds:
                    st.visible.discard(n)
                for n in news:
                    st.visible.add(n)
        elif k == "draw_out":                 # ... a thread pulled out by its end: it gets shorter until it is gone (D12)
            _, n, t0, t1 = op
            if t >= t1:
                st.visible.discard(n)
            elif t >= t0:
                st.grow[n] = 1.0 - (t - t0) / (t1 - t0)
        elif k == "show_at":
            if t >= op[2]:
                for n in op[1]:
                    st.visible.add(n)
        elif k == "grow":
            _, n, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
                if SCENE[n].wire is not None:
                    st.grow[n] = min(1.0, (t - t0) / max(1e-6, t1 - t0))
        elif k == "grow_back":                # a wire plugged at its last end before grows back to its first one (-1: all of it)
            _, n, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
                st.grow[n] = -min(1.0, max(1e-3, (t - t0) / max(1e-6, t1 - t0)))
        elif k == "grow_seg":                 # grow a wire from one of its points to another (v1 = -1: to its end)
            _, n, v0, v1, t0, t1 = op
            if t >= t0:
                st.visible.add(n)
                L, kn = polyline_len(SCENE[n].curve), SCENE[n].knot
                f0, f1 = L[kn[v0]] / L[-1], (1.0 if v1 == -1 else L[kn[v1]] / L[-1])
                st.grow[n] = f0 + (f1 - f0) * min(1.0, (t - t0) / max(1e-6, t1 - t0))
        elif k == "show":
            for n in op[1]:
                st.visible.add(n)
        elif k == "drive_set":
            st.drive_dy = op[1]
        elif k == "hide_all":
            st.visible.clear()
        elif k == "hide":
            for n in op[1]:
                st.visible.discard(n)
        elif k == "hide_at":
            if t >= op[2]:
                for n in op[1]:
                    st.visible.discard(n)
        elif k == "swap":
            _, a, b, t0 = op
            if t >= t0:
                st.visible.discard(a)
                st.visible.add(b)
        elif k == "opacity":
            SCENE[op[1]].actor.GetProperty().SetOpacity(op[2])
        elif k == "opacity_at":
            if t >= op[3]:
                SCENE[op[1]].actor.GetProperty().SetOpacity(op[2])
        elif k == "lift":
            for n in op[1]:
                st.lift[n] = op[2]
        elif k == "unlift":
            _, _, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in list(st.lift):
                st.lift[n] = 70.0 * (1 - f)
            if f >= 1.0:
                st.lift = {}
        elif k == "lift_to":                  # move lifted parts (None: all of them) from h0 to h1 between t0 and t1
            _, ns, h0, h1, t0, t1 = op
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in (list(st.lift) if ns is None else ns):
                st.lift[n] = h0 + (h1 - h0) * f
                if f >= 1.0 and h1 == 0.0:
                    st.lift.pop(n, None)
        elif k == "lift_to_at":               # lift_to that waits for t0 (D12: shelf first, then the lid)
            _, ns, h0, h1, t0, t1 = op
            if t >= t0:
                f = ease((t - t0) / max(1e-6, t1 - t0))
                for n in (list(st.lift) if ns is None else ns):
                    st.lift[n] = h0 + (h1 - h0) * f
                    if f >= 1.0 and h1 == 0.0:
                        st.lift.pop(n, None)
        elif k == "away_head":
            st.head_dz = op[1]
        elif k == "head_down":
            _, _, t0, t1 = op
            st.head_dz = 260.0 * (1 - ease((t - t0) / max(1e-6, t1 - t0)))
        elif k == "head_path":                # the head goes through (t, x offset, z offset) points (F1, F4)
            pts_ = op[1]
            for (ta, xa, za), (tb, xb, zb) in zip(pts_[:-1], pts_[1:]):
                if t <= tb or tb == pts_[-1][0]:
                    f = ease((t - ta) / max(1e-6, tb - ta))
                    st.head_dx, st.head_dz = xa + (xb - xa) * f, za + (zb - za) * f
                    break
        elif k == "drive_to":                 # gearbox + motor from d0 to d1 (no nod), from t0 on (E6 test fit)
            _, d0, d1, t0, t1 = op[:5]
            if t >= t0:
                st.drive_dy = d0 + (d1 - d0) * ease((t - t0) / max(1e-6, t1 - t0))
        elif k == "deck_turn":                # items turned together about their axis (F2: the deck stood up, F3: laid down)
            _, ns, a0, a1, t0, t1 = op[:6]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                spins[n] = a0 + (a1 - a0) * f
                if t >= t1:
                    st.spin[n] = a1
        elif k == "press_in":                 # items that come in together from an offset at t0 (F4: wires into the groove)
            _, ns, off, t0, t1 = op[:5]
            f = ease((t - t0) / max(1e-6, t1 - t0))
            for n in ns:
                if t >= t0:
                    st.visible.add(n)
                    extras[n] = (1 - f) * np.array(off, float)
        elif k == "slide_drive":
            _, d0, t0, t1 = op
            st.drive_dy = d0 * (1 - ease((t - t0) / max(1e-6, t1 - t0)))
            st.nod = 4.0 * math.sin(2 * math.pi * min(1.0, max(0.0, (t - t0) / (t1 - t0))) * 2) * (1 if t < t1 else 0)
        elif k == "nod":
            T = step["dur"]
            u = t / T
            st.nod = P.NOD_MAX * math.sin(2 * math.pi * u) if u < 1.0 else 0.0
        elif k == "orbit" or k == "review":   # the camera only (camera_turn())
            pass
        elif k == "whole_fly":
            _, off, t0, t1 = op
            st.whole = (1 - ease((t - t0) / max(1e-6, t1 - t0))) * np.array(off, float)
        elif k == "show_final":
            for n, it in SCENE.items():
                if not n.endswith(("_park", "_loose", "_lo", "_out", "_on")) and it.group not in ("wall", "wallplane") \
                        and not n.startswith(("test_", "prop_", "tie_bundle", "N1_", "guide_", "cord_wall", "cord_up", "cord_marks", "cord_back", "clip_", "T1_")):
                    # N1_*: the lid screws before the cover goes on; the cord before it is tied, its pegs and the gap gauge
                    st.visible.add(n)
        elif k == "print_bed":
            pass
    if "cord_wrap" in st.visible:                 # the cord on the drum, from the knot to the tangent point at 180 + nod
        st.grow["cord_wrap"] = min(1.0, max(0.0, (180.0 + st.nod - WRAP[0]) / (WRAP[1] - WRAP[0])))
    for n, plug in RIDER.items():                  # the loose plug of a jumper stays on the end of its wire
        if n in st.visible:
            off, turn = plug_at(n[:-len("_park")], SCENE[n].keys, st.pull.get(n, 0.0))
            wire_at = np.array(extras.get(n, st.persist.get(n, (0, 0, 0))), float) + [0.0, 0.0, st.lift.get(n, 0.0)]
            st.visible.add(plug)
            extras[plug], spins[plug] = off + wire_at - [0.0, 0.0, st.lift.get(plug, 0.0)], turn
    for op in step["ops"]:                         # the screwdriver or the key stands on the head of the screw being turned
        if op[0] in ("screw", "screw_part", "screw_carry"):
            n = op[1]
            t0, t1 = (op[3], op[4]) if op[0] == "screw_carry" else (op[2], op[3])
            tool = tool_for(n, op[0] == "screw_carry")
            if tool and t0 <= t <= t1:
                st.visible.add(tool)
                extras[tool] = SCENE[n].head + extras[n] + [0.0, 0.0, st.lift.get(n, 0.0)]
    now = wires_now(step, t)                       # the wires being plugged at t (None: no wire is being plugged)
    for n, it in SCENE.items():
        if n in st.visible:
            it.actor.VisibilityOn()
            place(it, st, extras.get(n, st.persist.get(n, (0, 0, 0))), spins.get(n, st.spin.get(n, 0.0)))
            if it.wire is not None:
                look = 0 if now is None or it.wcol is None else (1 if n in now else 2)
                shape = (round(st.grow.get(n, 1.0), 4), round(stretch_of(st, n), 3), look)
                if shape != it.shown:
                    pts = partial(bent(it, shape[1]), shape[0])
                    it.mapper.SetInputData(it.pd if shape == (1.0, 0.0, 0) else wire_pd(it, pts, look))
                    it.shown = shape
        else:
            it.actor.VisibilityOff()


def camera_turn(step, t):
    """How far the camera has gone round the picture at time t (deg): op orbit (one angle over the whole step, or (t, deg) points)
    and op review (once round the box at the end of a wiring step)."""
    way = next((op[1] for op in step["ops"] if op[0] == "orbit"), 0.0)
    deg = along(way, t) if isinstance(way, tuple) else way * ease(t / step["dur"])
    rv = next((op for op in step["ops"] if op[0] == "review"), None)
    return deg + (360.0 * ease((t - rv[1]) / (rv[2] - rv[1])) if rv is not None and t > rv[1] else 0.0)


WIRE_HOLD = 0.6                                    # a wire stays "the wire being plugged" this long after it is in (s)


def wire_events(step):
    """When each electric wire of a step goes in: [(t0, t1, name)], from its grow / grow_back / grow_seg / swap ops."""
    if "_wev" not in step:
        ev = []
        for op in step["ops"]:
            if op[0] in ("grow", "grow_back"):
                ev.append((op[2], op[3], op[1]))
            elif op[0] == "grow_seg":
                ev.append((op[4], op[5], op[1]))
            elif op[0] == "pull":
                ev.append((op[2][0][0], op[2][-1][0], op[1]))
            elif op[0] == "swap" and not is_pulled(step, op[1]):
                ev.append((op[3], op[3] + 0.3, op[2]))
        step["_wev"] = [e for e in ev if SCENE[e[2]].wcol is not None]
    return step["_wev"]


def is_pulled(step, n):
    """Is the loose end of this jumper plugged in this step (D7a)?"""
    return any(op[0] == "pull" and op[1] == n for op in step["ops"])


WIRE_FOCUS = ("C8a", "C8b", "C9", "C10b", "E3")     # steps that show one wire at a time: all the rest steps back (wire_focus.py)
TOGETHER = 0.25                                    # wires that start within this time go in together (the leads of one plug)


def wire_groups(step):
    """The wires of a step in the order in which they go in, those of one plug together: [(t0, t1, [names])]."""
    if "_wgr" not in step:
        out = []
        for t0, t1, n in sorted(wire_events(step)):
            if out and t0 < out[-1][0] + TOGETHER:
                out[-1] = (out[-1][0], max(t1, out[-1][1]), out[-1][2] + [n])
            else:
                out.append((t0, t1, [n]))
        step["_wgr"] = out
    return step["_wgr"]


def wires_now(step, t):
    """The electric wires being plugged at time t of a step; None before the first and after the last one (then every wire
    is drawn as it is).  In the steps of WIRE_FOCUS only the ones that started last, until the next ones start."""
    ev = wire_events(step)
    if not ev or not min(e[0] for e in ev) <= t < max(e[1] for e in ev) + WIRE_HOLD:
        return None
    if step["code"] in WIRE_FOCUS:
        return set([g for g in wire_groups(step) if g[0] <= t][-1][2])
    return {e[2] for e in ev if e[0] <= t < e[1] + WIRE_HOLD}


def stretch_of(st, n):
    """How far the moving end of a wire is lifted now (the lift of the part it is plugged into).  The spring and the
    tied cord: how far the spring is stretched at this nod (0 at -40 deg, where the cord is tied, 30.4 mm at +40 deg).
    A loose jumper: how far it is through its shapes, PER_SHAPE from one to the next."""
    if n in RIDER:
        return PER_SHAPE * st.pull.get(n, 0.0)
    if n not in STRETCH:
        return 0.0
    if STRETCH[n][0] == "@drive":                 # the motor cable: how far the motor stands from its place (F6, F7)
        return st.drive_dy
    if STRETCH[n][0] == "@nod":
        return P.spring_stretch(st.nod) if "cord_tied" in st.visible else 0.0
    return st.lift.get(STRETCH[n][0], 0.0) - st.lift.get(n, 0.0)


def bent(it, h):
    """The curve of a wire whose moving end is h away from where it was drawn; of a loose jumper: between two of its shapes."""
    if it.keys is not None:
        i = min(int(h / PER_SHAPE), len(it.keys) - 2)
        f = h / PER_SHAPE - i
        return it.keys[i] * (1.0 - f) + it.keys[i + 1] * f
    return stretch_pts(it.curve, h, STRETCH[it.name][1], it.sw, it.sdir) if h else it.curve


# ---------------------------------------------------------------- rendering
