"""P1, the USB-C cable between the power bank and the PD trigger, with the power switch on its CC wire.

The sheath of P1 is open for 6 cm in its middle.  Only the thin CC wire (blue) is cut there: its half on the side of the power
bank goes into WAGO E, its half on the side of the PD trigger into WAGO F (two 221-412), and each of the two takes one lead of
the switch.  So the switch joins the CC wire, and no 15 V runs through it (hardware/배선표.md 3, 4).
Points are world millimetres; the heights in the ways are over the floor of the base tray.  The ways are a suggestion that keeps
clear of the bosses, the PD trigger and the motor cable, drawn with the length of the cable (0.3 m)."""
import numpy as np

from parts_common import Body, P, along_x, frame
from parts_power import PD_PORT, Z_BASE, bank, bank_port, lever_nut, p1_elbow, p1_straight, pswitch, pswitch_tabs
from scene_style import CREAM, WIRE
from shapes import smooth_pts, tube

SHEATH, R_P1, R_CC, R_LEAD = (0.10, 0.10, 0.11), 1.9, 0.45, 0.8
P1_END, ELBOW_END = np.array([-24.5, 0.0, 0.0]), np.array([-7.6, 0.0, 25.0])     # where the cable leaves its two plugs (plug frames)

# the join: WAGO F and WAGO E lie on their side, back to back, their wires go in at the two far ends; the open piece of P1 runs over them
JOIN = np.array([70.4, -33.45])                # x of the open piece, y of the middle between the two WAGOs
NUT_W, GAP = 13.2, 0.9                         # width of a WAGO 221-412, gap between the two
NUT_X = -6.4                                   # its back, from JOIN; the levers look at the front wall
OPEN = (-16.5, 19.5)                           # the open piece of the sheath, from JOIN along y
H_OVER = NUT_W + 0.3 + R_P1                    # the cable lies on the two WAGOs
HOLES = (9.9, 3.3)                             # heights of the two holes: the upper one takes the CC wire, the lower one the switch


def nut_mouth(which, k):
    """Where wire k (0 the CC wire, 1 the lead of the switch) goes into WAGO E (+y end) or F (-y end), from JOIN, height included."""
    s = 1.0 if which == "E" else -1.0
    return np.array([NUT_X + 3.5, s * (GAP / 2.0 + P.WAGO_D + 0.5), HOLES[k]])


# the ways of P1: from the PD trigger round the corner boss to the join, and from the join round the front strip to the power bank
FROM_PD = [(51.0, -83.5, 5.6), (54.0, -87.6, 7.2), (59.0, -89.2, 8.4), (65.0, -88.4, 9.0), (70.6, -85.0, 9.2), (74.2, -79.0, 9.4), (75.2, -70.0, 9.8),
           (74.6, -61.5, 11.4), (72.0, -55.5, 13.8)]
TO_BANK = [(72.5, -6.0, 13.2), (74.4, 1.5, 10.4), (74.6, 10.0, 8.4), (72.3, 18.0, 6.8), (66.0, 22.8, 5.2), (58.8, 22.0, 4.4), (53.2, 17.0, 5.2), (51.2, 9.0, 5.7),
           (51.6, 0.8, 5.6), (54.4, -7.4, 4.4), (58.6, -16.0, 6.4), (60.2, -26.6, 14.6), (60.2, -37.4, 24.2), (60.2, -48.6, 28.6), (60.0, -60.0, 27.0), (59.2, -70.0, 21.4),
           (57.0, -78.6, 16.6), (52.6, -85.4, 14.4)]
# ... with the plug out of the door of the bay and beside it, as long as the power bank is not in the bay (E2 to F10)
TO_DOOR = [(73.0, -6.6, 12.6), (74.2, 0.6, 9.0), (71.6, 8.0, 6.8), (65.6, 12.6, 5.0), (58.6, 12.2, 5.1), (53.2, 8.0, 6.0), (51.5, 1.4, 5.8), (53.6, -6.0, 4.0),
           (57.8, -14.0, 2.4), (60.3, -24.0, 2.0), (60.3, -44.0, 2.2), (60.3, -55.0, 4.0), (60.3, -64.0, 7.0), (59.6, -72.0, 10.0), (56.0, -79.6, 12.0),
           (49.6, -84.6, 12.4), (42.6, -86.0, 11.6), (36.6, -88.6, 9.8), (33.6, -94.4, 7.0), (35.0, -101.2, 3.6)]
DOOR_PORT = np.array([68.4, -113.8, 1.5])      # the mouth of the socket that the plug waits for there


def over_floor(pts, z0=Z_BASE, shift=(0.0, 0.0)):
    return [np.array([x + shift[0], y + shift[1], z + z0]) for x, y, z in pts]


def run(pd_at, elbow_at, first, second, join=JOIN, z0=Z_BASE):
    """The curve of P1 from the straight plug at pd_at along `first` to the join and along `second` to the elbow at elbow_at, and the
    two indices between which its sheath is open."""
    (r0, o0), (r1, o1) = pd_at, elbow_at
    a, z = r0 @ P1_END + o0, r1 @ ELBOW_END + o1
    top = [np.array([join[0], join[1] + y, z0 + H_OVER]) for y in (OPEN[0], 0.0, OPEN[1])]
    way = np.array([a, a - 3.0 * r0[:, 0]] + over_floor(first, z0) + top + over_floor(second, z0) + [z + 3.0 * r1[:, 2], z])
    curve, knot = smooth_pts(way, 0.9)
    return curve, knot[len(first) + 2], knot[len(first) + 4]


def joined(pd_at, elbow_at, first, second, join=JOIN, z0=Z_BASE):
    """P1 with its two WAGOs, as one body (the ways as in run())."""
    b, (curve, i, j) = Body(), run(pd_at, elbow_at, first, second, join, z0)
    b.put(p1_straight(), pd_at).put(p1_elbow(), elbow_at)
    b.add("matte", SHEATH, tube(curve, R_P1))
    b.add("matte", CREAM, tube(curve[i:j + 1], R_P1 + 0.3))                          # masking tape round the open piece
    at = np.array([join[0], join[1], z0])
    b.put(lever_nut(2, NUT_W), frame(at + [NUT_X, GAP / 2.0, NUT_W], (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)))
    b.put(lever_nut(2, NUT_W), frame(at + [NUT_X, -GAP / 2.0, 0.0], (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)))
    for which, y, s in (("E", OPEN[1], 1.0), ("F", OPEN[0], -1.0)):                  # the two halves of the CC wire
        m = nut_mouth(which, 0)
        pts = [(-0.9, y - 1.0 * s, H_OVER), (-2.4, y + 3.6 * s, H_OVER - 0.8), (-3.6, y + 5.8 * s, H_OVER - 3.4), (m[0] - 0.2, m[1] + 4.0 * s, m[2] + 0.4), m]
        b.add("plastic", WIRE["blue"], tube(smooth_pts(at + np.array(pts, float), 0.9)[0], R_CC, 8))
    return b


PD_AT = frame(PD_PORT, (0.0, 1.0, 0.0))
IN_BANK = (PD_AT, frame(bank_port(0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)), FROM_PD, TO_BANK)
OUT_OF_DOOR = (PD_AT, frame(DOOR_PORT + [0.0, 0.0, Z_BASE], (0.0, -1.0, 0.0), (-1.0, 0.0, 0.0)), FROM_PD, TO_DOOR)


# ... and with its elbow parked in the window of the bay wall while the power bank goes in (F10): P1 is 3.8 mm thick, more than the gap
# beside the bank.  The elbow (15.2 x 8 mm, read on the seller photo) passes the window (11.6 x 15 mm) only along its sleeve and with
# the shell 30 degrees off the vertical (0.45 mm all round, calculated), so it stays there, its end level with the inside of the wall
TO_WINDOW = TO_BANK[:14] + [(63.5, -60.0, 28.0), (69.0, -70.0, 25.0), (72.6, -78.5, 21.0)]
IN_WINDOW = (PD_AT, frame((42.8, -87.6, Z_BASE + 11.6), (0.0, -0.5, -0.866), (1.0, 0.0, 0.0)), FROM_PD, TO_WINDOW)


def cable_p1():
    """P1 in the base, its elbow in the power bank."""
    return joined(*IN_BANK)


def cable_p1_out():
    """P1 in the base, its elbow out of the door of the bay."""
    return joined(*OUT_OF_DOOR)


def cable_p1_in():
    """P1 in the base, its elbow behind the window of the bay wall."""
    return joined(*IN_WINDOW)


def p1_points():
    """Points of the middle of P1 in the base, 1.5 mm apart, in both shapes: the motor cable lies over it."""
    return np.vstack([run(*IN_BANK)[0], run(*OUT_OF_DOOR)[0]])


def bank_at_door():
    """The power bank on the table in front of the door, its first socket on that elbow (F3: measuring the voltage)."""
    turned = (np.diag([-1.0, -1.0, 1.0]), np.zeros(3))
    port = turned[0] @ bank_port(0)
    return Body().put(bank(), (turned[0], DOOR_PORT + [0.0, 0.0, Z_BASE] - port))


# the leads of the switch as it is sold (about 20 cm, not cut): along the front wall to the join.  SW1 -> E, SW2 -> F
SWITCH_TAB = [np.array([P.PL_X - P.PL_WALL - 22.0, P.SW_Y + s * 2.6, P.SW_Z + s * 4.0]) for s in (1.0, -1.0)]


def switch_lead(k):
    """Lead k of the switch in the base (0 = SW1 to WAGO E, 1 = SW2 to WAGO F), from the switch to the join."""
    m = np.array([*JOIN, 0.0]) + nut_mouth("EF"[k], 1)
    if k == 0:
        way = [m, m + [0.6, 2.2, 0.0], (71.2, -9.6, 2.9), (73.3, -6.0, 2.6), (73.7, 2.0, 2.6), (73.7, 40.0, 2.6), (73.6, 72.0, 2.6), (72.4, 93.0, 2.6),
               (67.0, 106.0, 2.8), (58.0, 112.6, 4.4), (50.4, 113.0, 9.8), (48.4, 110.4, 17.0), (51.0, 108.8, 22.4)]
    else:
        way = [m, m + [0.6, -2.4, 0.0], (71.0, -57.2, 4.4), (74.0, -55.0, 6.2), (75.2, -49.0, 7.0), (75.2, -14.0, 7.0), (75.3, -5.0, 5.4), (75.3, 3.0, 4.4),
               (75.3, 40.0, 4.4), (75.2, 66.0, 4.4), (73.0, 84.0, 4.6), (66.4, 95.0, 5.0), (57.4, 99.6, 6.0), (51.0, 101.0, 9.2), (50.6, 102.8, 13.8)]
    return [SWITCH_TAB[k]] + over_floor(way)[::-1]


SWITCH_OUT = np.array([45.0, 0.0, 0.0])        # E2, E3: the switch before the front wall, as far from its place


def switch_lead_desk(k):
    """Lead k from the switch before the front wall over that wall into its WAGO, as it was joined on the desk (E3 pulls it out)."""
    s = 1.0 if k == 0 else -1.0
    m = np.array([*JOIN, 0.0]) + nut_mouth("EF"[k], 1)
    y0, tab = m[1], SWITCH_TAB[k] + SWITCH_OUT
    way = [(96.0, tab[1] - 10.0, 12.0), (93.0, 60.0, 16.0 - 3.0 * s), (90.0, y0 + 46.0, 27.0 - 2.0 * s), (85.0, y0 + 20.0 + 6.0 * s, 37.4),
           (78.6, y0 + 9.0 + 6.0 * s, 38.0), (73.4, y0 + 7.4 * s, 26.0), (69.6, y0 + 6.8 * s, 9.0), m + [0.4, 2.6 * s, 0.4], m]
    return [tab, tab - [7.0, 0.0, 0.0]] + over_floor(way)


def switch_lead_free(k):
    """Lead k straight behind the switch: so the two go through the hole in the front wall before the switch does (E3)."""
    t = SWITCH_TAB[k]
    return [t, t - [5.0, 0.0, 0.0], t - [24.0, 0.6, 0.8], t - [46.0, -1.0, 3.6]]


def tape_strips():
    """The two strips of masking tape that hold the WAGOs and the leads of the switch on the cable (E3), 9 mm wide."""
    b, x0, x1, top = Body(), NUT_X - 0.25, NUT_X + P.WAGO_H + 0.25, H_OVER + R_P1 + 0.55
    over = np.array([(x0, 0.6), (x0, NUT_W + 0.1), (-1.9, top - 1.0), (-0.7, top), (0.7, top), (2.0, top - 1.2), (x1, NUT_W + 1.0), (x1, 0.6)])
    under = np.array([(x0 + 0.2, 0.6), (x0 + 0.2, NUT_W), (-1.8, top - 1.25), (-0.6, top - 0.2), (0.6, top - 0.2), (1.85, top - 1.4), (x1 - 0.2, NUT_W + 0.9),
                      (x1 - 0.2, 0.6)])                                                        # (x, height) from one side to the other
    outline = np.vstack([over, under[::-1]]) * [-1.0, 1.0]
    for y in (-9.8, 9.8):
        b.put(Body().add("matte", CREAM, along_x(outline, [], -4.5, 4.5)), frame((JOIN[0], JOIN[1] + y, Z_BASE), (0.0, 1.0, 0.0)))
    return b


# the same cable on the table (C14): the join in front of the PD trigger, the power bank behind it
TABLE_JOIN = np.array([50.0, -150.0])
TABLE_FIRST = [(2.0, -178.0, 4.2), (9.0, -185.0, 3.0), (22.0, -188.0, 3.0), (36.0, -185.6, 5.6), (46.0, -178.0, 10.6), (49.6, -171.0, 14.6)]
TABLE_SECOND = [(50.4, -122.0, 11.0), (52.0, -114.0, 4.8), (56.6, -108.4, 2.2), (63.0, -107.0, 2.0), (69.0, -110.0, 2.0), (72.4, -117.0, 2.0), (73.0, -130.0, 2.0),
                (73.0, -188.0, 2.0), (70.0, -206.0, 2.2), (60.0, -218.0, 3.2), (45.0, -225.0, 6.0), (28.0, -227.0, 10.0), (15.0, -225.5, 13.0)]
TABLE_BANK = np.array([0.0, -194.0])           # the mouth of its first socket, which opens toward +x


def table_bank():
    r = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])                 # its sockets toward +x
    port = r @ bank_port(0)
    return Body().put(bank(), (r, np.array([*TABLE_BANK, P.Z_BOT + P.BANK[2] / 2.0]) - port))


def table_cable(pd_shift):
    """P1, its two WAGOs and the switch on the table; pd_shift = how far the PD trigger of the test stands from its place in the base."""
    z0 = P.Z_BOT
    mouth = np.array([*TABLE_BANK, z0 + P.BANK[2] / 2.0])
    b = joined((PD_AT[0], PD_AT[1] + pd_shift), frame(mouth, (-1.0, 0.0, 0.0), (0.0, -1.0, 0.0)), TABLE_FIRST, TABLE_SECOND, TABLE_JOIN, z0)
    d = np.array([116.0 - P.PL_X, -150.0 - P.SW_Y, z0 + 10.6 - P.SW_Z])                # the switch lies on the table, its rocker toward the camera
    b.put(pswitch(), (np.eye(3), d)).put(pswitch_tabs(), (np.eye(3), d))
    for k, c in enumerate(("black", "red")):
        s = 1.0 if k == 0 else -1.0
        m = np.array([*TABLE_JOIN, z0]) + nut_mouth("EF"[k], 1)
        t = SWITCH_TAB[k] + d
        way = [m, m + [0.0, 3.0 * s, 0.4], (58.0, m[1] + 9.0 * s, z0 + 3.0), (67.0, m[1] + 10.0 * s, z0 + 5.0), (76.0, m[1] + 8.0 * s, z0 + 5.0),
               (86.0, -150.0 + 12.0 * s, z0 + 4.0), t - [5.0, 0.0, 0.0], t]
        b.add("plastic", WIRE[c], tube(smooth_pts(np.array(way, float), 0.9)[0], R_LEAD, 10))
    return b
