"""RF connectors and cables of the head box: sizes of the SMA / U.FL / attenuator bodies, the two pigtail ends on the floor,
and one possible lay of the six cables. Bought parts only; nothing here is printed, but the box is built round these sizes."""
import math

import numpy as np

from dimensions import FLOOR, SPLIT_MID, SPLIT_PORT, SPLIT_XS, SPLIT_Y, SP_X, SP_ZM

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
# the MHF4 plugs on the AX210 under the carrier: where the cable leaves the plug (toward -x), height over the floor
PIG_MHF = {"A": (-19.6, -48.2, 0.9), "B": (-19.6, -52.75, 0.9)}
PIG_CABLE_R = 0.41                          # 0.81 mm coax of the pigtails
# the six RF cables in the closed head box, so that their real lengths are checked too:
# name: (free length between the stiff ends, points (x, y, height over the floor) between its two ends at equal steps of the
# length). The curve is the clamped cubic spline through them (rf_cable). One possible lay, found with elastic rods of these
# lengths among all the parts (calculated, not measured): J3 and J4 follow the -y wall, J1 the back wall, J2 stores its spare
# length in one loop between the splitters
RF_CABLES = {
    "J1": (124, ((-54.94, 2.59, 41.1), (-57.37, -4.3, 44.75), (-56.25, -11.52, 48.19), (-52.06, -18.44, 48.94),
        (-48.97, -25.65, 46.73), (-49.64, -33.57, 45.28), (-54.11, -40.32, 45.69), (-60, -45.68, 47.63),
        (-63.26, -52.94, 49.03), (-62.43, -60.95, 48.77), (-58.51, -67.21, 45.79), (-53.69, -69.93, 40.11),
        (-50.07, -68.4, 33.18), (-49.1, -64.23, 26.28))),
    "J2": (124, ((-54.57, 22.18, 45.9), (-57.46, 15.69, 47.54), (-59.55, 8.81, 48.58), (-59, 1.62, 49.01),
        (-54.84, -4.24, 49.01), (-48.2, -6.96, 48.7), (-41.16, -5.71, 47.99), (-35.95, -0.87, 46.93),
        (-34.22, 6.03, 45.89), (-36.51, 12.8, 45.02), (-42.1, 17.29, 44.44), (-49.23, 18.1, 44.12), (-55.69, 14.95, 43.8),
        (-59.55, 8.87, 43.44), (-60.35, 1.67, 43.12), (-59.25, -5.53, 43.1))),
    "J3": (174, ((60.91, -22.15, 30.25), (60.9, -31.29, 30.74), (59.93, -40.37, 31.29), (57.35, -49.13, 31.62),
        (52.86, -57.08, 31.6), (46.49, -63.6, 31.19), (38.74, -68.42, 30.61), (30.17, -71.6, 30.46),
        (21.26, -73.41, 31.46), (12.34, -74.27, 33.3), (3.32, -74.54, 34.89), (-5.81, -74.55, 35.51),
        (-14.94, -74.54, 34.96), (-23.97, -74.55, 33.52), (-32.98, -74.55, 31.89), (-42.07, -74.1, 31.07),
        (-50.58, -71.03, 31.82), (-56.43, -64.54, 34.2))),
    "J4": (174, ((49.44, -55.97, 45.09), (49.01, -64.77, 43.13), (44.66, -71.52, 39.03), (37.12, -74.49, 35.07),
        (28.31, -73.31, 33.41), (20.33, -69.22, 34.82), (13.27, -65.46, 39.2), (5.64, -64.91, 44.08),
        (-2.29, -67.85, 47.4), (-10.19, -72.3, 48.37), (-19, -74.51, 48.05), (-27.96, -72.97, 48.04),
        (-36.01, -68.72, 48.59), (-43.83, -64.05, 49.04), (-52.36, -61.96, 46.88), (-59.35, -63.07, 41.33),
        (-62.55, -66.72, 33.74), (-61.53, -70.92, 25.75))),
    "A": (70.3, ((-49.52, -27.39, 5.41), (-48.24, -22.55, 5.33), (-45.49, -18.41, 4.97), (-41.27, -15.92, 4.21),
        (-36.45, -16.08, 3.13), (-32.65, -19.03, 2.03), (-31.06, -23.66, 1.23), (-31.44, -28.63, 0.85),
        (-32.64, -33.5, 0.76), (-33.46, -38.44, 0.77), (-32.64, -43.35, 0.8), (-29.4, -47.07, 0.85), (-24.61, -48.36, 0.89))),
    "B": (70.3, ((-58.81, -14.48, 3.33), (-55.39, -12.3, 2), (-51.21, -12.74, 1), (-47.35, -14.74, 0.75),
        (-44.15, -17.73, 0.77), (-41.9, -21.48, 0.82), (-40.57, -25.66, 0.88), (-39.92, -29.99, 0.94), (-39.52, -34.37, 1),
        (-38.88, -38.71, 1.03), (-37.6, -42.9, 1.05), (-35.36, -46.66, 1.03), (-32.17, -49.65, 0.99),
        (-28.26, -51.6, 0.95), (-23.98, -52.55, 0.91))),
}


def rf_plugs():
    """The eight right-angle plugs of the RF jumpers as {name: (m, u, h)}: m the end face of the jack each one sits on,
    u the direction out of that jack, h the way its cable leaves (unit vectors). J1: splitter 1 - pigtail A, J2: splitter 1 -
    splitter 2, J3: attenuator 1 (common port of the SP16T) - splitter 2, J4: splitter 2 - attenuator 2 on pigtail B; "a" is the
    first end named, "b" the second. RA_TILT turns a plug up or down: the J2 plug on splitter 1 must point up, because its
    cable passes over the J1 plug, whose port is only 18 mm away."""
    (w1a, w1b), (w2a, w2b) = SPLIT_Y
    (x10, _), (x20, x21) = SPLIT_XS
    j, z = SMA_JACK[1], SPLIT_MID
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
