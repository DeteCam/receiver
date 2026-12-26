"""The SMA jumpers J1, J3 and J4 before the lid comes.  From C3 (J1, J4) and C10 (J3) on, one plug of each is on and the other
end hangs over the wall of the box; in D7a that end is pushed onto a splitter under the lid, which then stands on four batteries
(LIFT over its place).

Each of them goes through a few shapes: outside the box, one or two in the hand, NEAR in front of its jack, plugged.
key_shapes() gives them as point lists of the same length and plug_at() the place of the loose plug, so wire and plug stay
together."""
import numpy as np

from parts_common import P
from scene_items import stretch_pts
from scene_places import LIFT
from shapes import polyline_len, smooth_pts

NEAR = 12.0                 # the plug waits this far in front of its jack before it is pushed on
N_PTS = 72                  # points of every shape
PER_SHAPE = 100.0           # what assembly_play.State.pull and the viewer count from one shape to the next
STRAIGHT = 9.0              # the last centimetre in front of a plug is straight

# jumper -> its loose plug, whether that is the last end of the wire, and its shapes up to the one in front of the jack:
# (turn of the plug about its jack axis (deg), points from the plug that is on to the loose one: x, y, z over the floor).
# The one in front of the jack ends where the jack wants it, so its points stop before.
LOOSE = {
    "jumper1": ("J1a", False, (
        (90.0, ((-50.0, -62.0, 34.0), (-54.0, -57.0, 49.0), (-66.0, -51.0, 59.5), (-82.0, -45.0, 60.0), (-94.0, -39.0, 51.5),
                (-98.0, -35.0, 41.0), (-98.0, -34.0, 30.0))),            # clear of the wall while the board comes in (C3b)
        (0.0, ((-50.0, -61.0, 36.0), (-56.0, -52.0, 56.0), (-70.0, -38.0, 72.0), (-88.0, -24.0, 82.0), (-97.0, -10.0, 85.0))),
        (0.0, ((-50.0, -61.0, 36.0), (-54.0, -54.0, 54.0), (-61.0, -36.0, 70.0), (-66.0, -14.0, 83.0))))),
    "jumper3": ("J3b", True, (
        (90.0, ((55.5, -38.0, 30.6), (46.0, -56.0, 32.7), (30.0, -67.0, 32.6), (12.0, -72.0, 36.0), (-2.0, -73.5, 48.0),
                (-12.0, -78.0, 58.0), (-23.0, -89.0, 59.0), (-31.0, -96.0, 47.0), (-32.0, -96.0, 33.0))),
        (45.0, ((55.5, -38.0, 30.6), (46.0, -56.0, 32.7), (30.0, -67.0, 33.0), (12.0, -72.0, 41.0), (-1.0, -76.0, 57.0),
                (-9.0, -87.0, 70.0), (-17.0, -101.0, 79.0), (-27.0, -110.0, 80.0), (-34.0, -107.0, 78.0))),
        (0.0, ((55.5, -38.0, 30.6), (46.0, -56.0, 32.7), (30.0, -67.0, 33.0), (12.0, -72.0, 41.0), (-6.0, -73.0, 55.0),
               (-22.0, -74.0, 62.0), (-38.0, -74.0, 65.0), (-50.0, -66.0, 66.0), (-54.0, -56.0, 66.0))),
        (0.0, ((55.5, -38.0, 30.6), (46.0, -56.0, 32.7), (30.0, -67.0, 33.0), (12.0, -72.0, 41.0), (-6.0, -73.0, 55.0),
               (-24.0, -70.0, 66.0), (-42.0, -66.0, 75.0), (-58.0, -64.0, 83.0))))),
    "jumper4": ("J4a", False, (
        (-90.0, ((-61.7, -71.1, 25.8), (-62.7, -66.9, 33.8), (-59.0, -63.5, 42.0), (-53.0, -66.5, 52.0), (-48.0, -75.0, 60.0),
                 (-47.0, -88.0, 61.0), (-51.0, -100.0, 56.0), (-62.0, -107.0, 50.0), (-78.0, -108.0, 46.0), (-91.0, -106.0, 40.0),
                 (-97.0, -104.0, 28.0))),
        (-45.0, ((-61.7, -71.1, 25.8), (-62.7, -66.9, 33.8), (-58.0, -64.0, 43.0), (-49.0, -70.0, 59.0), (-37.0, -86.0, 70.0),
                 (-20.0, -100.0, 76.0), (2.0, -106.0, 80.0), (22.0, -102.0, 84.0), (31.0, -91.0, 83.0))),
        (0.0, ((-61.7, -71.1, 25.8), (-62.7, -66.9, 33.8), (-58.0, -64.0, 43.0), (-46.0, -68.0, 58.0), (-29.0, -76.0, 64.0),
               (-6.0, -80.0, 68.0), (16.0, -81.0, 70.0), (36.0, -79.0, 72.0), (46.0, -70.0, 74.0))),
        (0.0, None))),
}


def rotated(v, axis, deg):
    """The vector v turned about a unit axis."""
    a, v, q = np.asarray(axis, float), np.asarray(v, float), np.radians(deg)
    return v * np.cos(q) + np.cross(a, v) * np.sin(q) + a * a.dot(v) * (1.0 - np.cos(q))


def even(pts, n=N_PTS):
    """n points at equal steps along a curve."""
    s = polyline_len(pts)
    u = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(u, s, np.asarray(pts)[:, i]) for i in range(3)], axis=1)


def key_shapes(name):
    """The shapes of a loose jumper, (shapes, N_PTS, 3), points in the order of the wire (P.rf_cable)."""
    code, last, ways = LOOSE[name]
    u, h = (np.array(v, float) for v in P.rf_plugs()[code][1:])
    curve = np.array(P.rf_cable(code[:2], 3.0), float)
    plugged = even(stretch_pts(curve, LIFT, last))
    fixed, jack = (curve[0], plugged[-1]) if last else (curve[-1], plugged[0])
    out = []
    for i, (turn, way) in enumerate(ways):
        if way is None:                                          # the plugged shape with its end pulled off the jack
            out.append(stretch_pts(plugged, NEAR, last, d=u))
            continue
        pts = [fixed] + [np.array([x, y, P.FLOOR + z]) for x, y, z in way]
        leave = rotated(h, u, turn)                              # the way the cable leaves the loose plug
        if i == len(ways) - 1:
            pts += [jack + NEAR * u + STRAIGHT * leave, jack + NEAR * u]
        else:
            pts.append(pts[-1] - STRAIGHT * leave)
        shape = even(smooth_pts(np.array(pts), 0.9)[0])
        out.append(shape if last else shape[::-1])
    return np.array(out + [plugged])


def plug_at(name, shapes, v):
    """(offset, turn) of the loose plug at the point v (0 .. shapes - 1) of the way: from its place in the closed receiver."""
    code, last, ways = LOOSE[name]
    m, u, h = (np.array(x, float) for x in P.rf_plugs()[code])
    turns = [turn for turn, _ in ways] + [0.0]
    i = min(int(v), len(shapes) - 2)
    f = v - i
    k = -1 if last else 0
    end = shapes[i][k] * (1.0 - f) + shapes[i + 1][k] * f
    turn = turns[i] * (1.0 - f) + turns[i + 1] * f
    return end - P.RA_AT * u - P.RA_TUBE[0] * rotated(h, u, turn) - m, turn
