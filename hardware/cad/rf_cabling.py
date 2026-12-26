"""RF connectors and cables of the head box: sizes of the SMA / U.FL / attenuator bodies, the two pigtail ends on the floor,
and one possible lay of the six cables. Bought parts only; nothing here is printed, but the box is built round these sizes."""
import math

import numpy as np

from dimensions import FLOOR, SPLIT_JACK, SPLIT_PORT, SPLIT_XS, SPLIT_Y, SP_X, SP_ZM

# SMA chain lengths along the port axis from the board edge (u, mm), read on the seller photos with a camera fitted to them (about
# +-0.3 mm): the right-angle plug (parts list 7, SMAJJW; the letters of two makers' drawings of the same type agree within 5 %),
# the attenuator (parts list 5) and the SMA-U.FL adapter (parts list 1). Every plug meets the end face of the jack (u = 9.5) and
# its nut covers about 3 mm of the jack's thread. Pieces are (u0, u1, radius); an 8 mm hex nut is 4.62 mm from its centre to a corner
SMA_JACK = (0.0, 9.5, 3.2)                      # edge-mount jack: legs, body, thread
SMA_ADP_HEX, SMA_ADP_BACK = (7.1, 15.1, 4.62), (15.1, 16.7, 3.5)       # SMA-U.FL adapter: nut, back disc ...
SMA_UFL = (16.7, 19.2, 2.5)                                            # ... and the U.FL plug on it
ATT_HEX, ATT_BODY, ATT_END = (6.9, 15.3, 4.62), (15.3, 24.2, 3.8), (24.2, 33.05, 3.2)     # 6 dB attenuator
ATT_LEN = 23.55                                 # from the end face of the jack it sits on to the end face of its own jack
# right-angle plug, u from the end face of the jack it sits on: nut, neck, square body (width RA_W), axis of the cable, and
# the shrink tube that leaves the body sideways (distance from the plug's axis, radius)
RA_NUT, RA_NECK, RA_BODY, RA_W, RA_AT, RA_TUBE = (-3.1, 5.6, 4.62), (5.6, 8.1, 3.1), (8.1, 14.2), 6.5, 11.2, (13.0, 2.0)
RG316_R = 1.25                                  # jumper cable
# deg: these plugs are turned on their jacks, so that the cable leaves upward (+) or downward (-) of the way given in rf_plugs
RA_TILT = {"J2a": 15.0, "J2b": 10.0, "J3b": -15.0, "J4a": 15.0}
JUMPER_PLUGS = 26.0                             # an RA-RA jumper of nominal length L has L - 26 mm of cable between the tubes


# the two MHF4 - SMA pigtail ends (parts list 6, SMA-K bulkheads) lie on the floor behind the carrier, their jacks toward -y.
# Attenuator 2 sits on the end of pigtail B, right in front of chain B as the spec asks: it does not fit on the sum port of
# splitter 2, and upright on the pigtail it would be 51 mm tall under a lid 50.75 mm over the floor. Each bulkhead drops from
# above into an open slot of a 3 mm wall, hex flange on the +y side, washer and nut on the -y side. J1 (chain A), and attenuator 2
# with J4 (chain B), are screwed on before that. The axis of B is so low because the power plug of the carrier (U2) reaches over
# it (8.4 mm over the floor): a round trough 1 mm deep in the floor makes room for the hex nuts
PIG_A = (-49.8, 5.4, -51.3)                 # x of the axis, its height over the floor, y of the end face of the jack
PIG_B = (-60.0, 3.9, -37.45)
PIG_THREAD = 10.0                           # from the end face of the jack back to the hex flange (photo)
PIG_BACK = ((0.0, 2.0, 4.62), (2.0, 3.8, 3.5), (3.8, 8.9, 1.35), (8.9, 19.6, 1.15))   # behind the flange face: flange, small
                                            # hex, shrink tube over the crimp (stiff), shrink tube over the cable (bends)
PIG_NUT = (0.6, 2.0, 4.62)                  # washer, nut, radius
PIG_WALL, PIG_SLOT = 3.0, 3.35              # wall thickness, half width of its slot (thread r 3.18)
PIG_WALL_A = (-54.9, -43.0, 9.5)            # x0, x1, top over the floor
PIG_WALL_B = (-65.1, -52.5, 7.6)            # ... under U2
PIG_TROUGH = (4.85, ((-75.8, -57.3), (-44.0, -23.4)))    # radius round the axis of B, y ranges (between them the body of the
                                            # attenuator, r 3.8, lies on the floor)
PIG_RIB = (-55.9, -54.9, -56.5, -44.8, 5.0)      # x0, x1, y0, y1, top: rib beside the body of the attenuator
# the MHF4 plugs on the AX210 under the carrier: where the cable leaves the plug (toward -x), height over the floor. Read on a
# photo of the bought card in its adapter: terminal "1 AUX" is the outer one, "2 MAIN" the one nearer to the middle. The antenna
# ring (pigtail B) goes on "1 AUX", the terminal that also takes in Bluetooth (docs: design/블루투스로_넓히기.md)
PIG_MHF = {"A": (-19.6, -49.4, 0.9), "B": (-19.6, -54.0, 0.9)}
PIG_CABLE_R = 0.41                          # 0.81 mm coax of the pigtails
# the six RF cables in the closed head box, so that their real lengths are checked too:
# name: (free length between the stiff ends, points (x, y, height over the floor) between its two ends at equal steps of the
# length). The curve is the clamped cubic spline through them (rf_cable). One possible lay, found with elastic rods of these
# lengths among all the parts (calculated, not measured): J3 and J4 follow the -y wall, J1 the back wall, J2 stores its spare
# length in one loop between the splitters, beside the hole of the antenna cables in the lid
RF_CABLES = {
    "J1": (124, ((-55.36, 2.83, 42.09), (-59.49, -3.42, 45.32), (-60.29, -10.87, 48.13), (-56.56, -17.89, 49.23),
        (-50.73, -23.54, 48.21), (-48, -31.01, 47.43), (-50.09, -38.73, 47.74), (-55.82, -44.41, 48.78),
        (-61.51, -50.21, 49.23), (-63.45, -57.94, 48.62), (-61.07, -65, 45.82), (-56.23, -68.59, 40.56),
        (-52.16, -67.74, 33.63), (-50.66, -64.21, 26.34))),
    "J2": (124, ((-53.98, 22.36, 47.47), (-56.84, 16.04, 49.19), (-59.3, 9.37, 48.82), (-58.88, 2.29, 48.92),
        (-54.78, -3.59, 49.02), (-48.15, -6.35, 48.84), (-41.1, -5.06, 48.43), (-35.92, -0.12, 47.87),
        (-34.32, 6.84, 47.27), (-36.81, 13.55, 46.72), (-42.57, 17.8, 46.2), (-49.72, 18.24, 45.47),
        (-55.88, 14.85, 43.83), (-59.24, 8.7, 41.33), (-59.68, 1.48, 40.75), (-58.77, -5.49, 42.84))),
    "J3": (174, ((59.52, -22.05, 30.3), (56.77, -30.78, 30.27), (54.51, -39.65, 30.61), (51.37, -48.15, 31.79),
        (46.32, -55.71, 32.64), (39.44, -61.72, 32.81), (31.36, -65.96, 32.36), (22.61, -68.6, 32.15),
        (13.65, -70.34, 31.47), (4.84, -72.37, 32.67), (-3.45, -72.55, 36.42), (-11.27, -69.71, 40.14),
        (-20.08, -67.58, 40.56), (-28.72, -69.21, 38.4), (-36.18, -73.16, 34.86), (-44.96, -74.88, 33.73),
        (-53.21, -71.97, 34.57), (-57.84, -64.85, 35.99))),
    "J4": (174, ((49.49, -56, 45.54), (49.1, -64.74, 43.22), (44.72, -71.44, 39), (37.07, -74.53, 35.3),
        (28.12, -73.8, 34.11), (20.12, -69.78, 35.63), (13.33, -65.58, 40.05), (5.65, -64.71, 44.78),
        (-2.36, -67.78, 47.75), (-10.18, -72.49, 47.99), (-19.04, -74.4, 47.46), (-27.88, -72.27, 47.51),
        (-35.69, -67.55, 47.95), (-44.06, -64.12, 49.2), (-52.7, -62.33, 47.17), (-59.61, -63.24, 41.42),
        (-62.74, -66.85, 33.75), (-61.66, -71.08, 25.76))),
    "A": (70.3, ((-50.79, -27.96, 6), (-49.5, -22.75, 6.64), (-45.83, -19.92, 5.39), (-41.9, -21, 3.29),
        (-39.47, -24.81, 1.81), (-36.75, -28.02, 2.53), (-34.57, -32.9, 3.46), (-36.27, -39.83, 3.73),
        (-37.6, -43.07, 3.01), (-37.4, -46.53, 2.02), (-34.31, -50.35, 0.98), (-29.44, -51.23, 0.81),
        (-24.56, -50.09, 0.87))),
    "B": (70.3, ((-58.53, -14.52, 3.56), (-54.84, -12.46, 2.75), (-50.68, -13.25, 1.91), (-47.54, -16.22, 1.41),
        (-45.65, -20.17, 1.32), (-44.49, -24.4, 1.49), (-43.69, -28.71, 1.84), (-42.96, -33.02, 2.3),
        (-42.06, -37.29, 2.78), (-40.72, -41.45, 3.17), (-38.67, -45.33, 3.26), (-35.79, -48.62, 2.92),
        (-32.24, -51.1, 2.31), (-28.23, -52.76, 1.65), (-23.97, -53.7, 1.13))),
}


def rf_plugs():
    """The eight right-angle plugs of the RF jumpers as {name: (m, u, h)}: m the end face of the jack each one sits on,
    u the direction out of that jack, h the way its cable leaves (unit vectors). J1: splitter 1 - pigtail A, J2: splitter 1 -
    splitter 2, J3: attenuator 1 (common port of the SP16T) - splitter 2, J4: splitter 2 - attenuator 2 on pigtail B; "a" is the
    first end named, "b" the second. RA_TILT turns a plug up or down: the J2 plug on splitter 1 must point up, because its
    cable passes over the J1 plug, whose port is only 18 mm away."""
    (w1a, w1b), (w2a, w2b) = SPLIT_Y
    (x10, _), (x20, x21) = SPLIT_XS
    j, z = SMA_JACK[1], SPLIT_JACK
    mx, px, up = (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)

    def side(name, sgn):
        q = math.radians(RA_TILT.get(name, 0.0))
        return (0.0, sgn * math.cos(q), math.sin(q))
    return {"J1a": ((x10 - j, w1a + SPLIT_PORT, z), mx, side("J1a", -1.0)),
            "J1b": ((PIG_A[0], PIG_A[2], FLOOR + PIG_A[1]), (0.0, -1.0, 0.0), up),
            "J2a": ((x10 - j, w1b - SPLIT_PORT, z), mx, side("J2a", -1.0)),
            "J2b": ((x20 - j, w2b - SPLIT_PORT, z), mx, side("J2b", 1.0)),
            "J3a": ((SP_X[1] + j + ATT_LEN, 0.0, SP_ZM), px, side("J3a", -1.0)),
            "J3b": ((x20 - j, w2a + SPLIT_PORT, z), mx, side("J3b", -1.0)),
            "J4a": ((x21 + j, (w2a + w2b) / 2.0, z), px, side("J4a", -1.0)),
            "J4b": ((PIG_B[0], PIG_B[2] - ATT_LEN, FLOOR + PIG_B[1]), (0.0, -1.0, 0.0), up)}


def rf_cable(name, step=0.5):
    """Points along an RF cable of RF_CABLES (jumpers "J1".."J4", pigtails "A", "B"), about every step mm, as an array
    (n, 3): the clamped cubic spline through its points, tangent to the plugs at both ends."""
    length, mid = RF_CABLES[name]
    if name in PIG_MHF:
        ax, h, jy = PIG_A if name == "A" else PIG_B
        ends = (((ax, jy + PIG_THREAD + PIG_BACK[2][1], FLOOR + h), (0.0, 1.0, 0.0)),
                ((PIG_MHF[name][0], PIG_MHF[name][1], FLOOR + PIG_MHF[name][2]), (-1.0, 0.0, 0.0)))
    else:
        ends = []
        for k in ("a", "b"):
            m, u, h = (np.array(v) for v in rf_plugs()[name + k])
            ends.append((m + u * RA_AT + h * RA_TUBE[0], h))
    p = np.array([ends[0][0]] + [(x, y, FLOOR + h) for (x, y, h) in mid] + [ends[1][0]], float)
    n = len(p)
    d = 1.0 / (n - 1)
    a = 4.0 * np.eye(n) + np.eye(n, k=1) + np.eye(n, k=-1)                       # second derivatives of the spline
    a[0, 0] = a[-1, -1] = 2.0
    r = np.empty_like(p)
    r[1:-1] = 6.0 * (p[2:] - 2.0 * p[1:-1] + p[:-2]) / d ** 2
    r[0] = 6.0 * ((p[1] - p[0]) / d - length * np.array(ends[0][1])) / d
    r[-1] = 6.0 * (-length * np.array(ends[1][1]) - (p[-1] - p[-2]) / d) / d
    m2 = np.linalg.solve(a, r)
    t = np.linspace(0.0, n - 1.0, int(round(length / step)) + 1)
    i = np.minimum(t.astype(int), n - 2)
    v = (t - i)[:, None]
    w = 1.0 - v
    return w * p[i] + v * p[i + 1] + ((w ** 3 - w) * m2[i] + (v ** 3 - v) * m2[i + 1]) * d ** 2 / 6.0
