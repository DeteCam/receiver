"""DeteCam receiver, printed parts (design values, not measured).  CadQuery 2.8.
World frame = hardware/cad/receiver_geometry.py: mm, origin = ring centre, +x = room side (front), -x = wall side, z up,
the head nods about the y axis through PIVOT = (0, 0, -117.025), poses 0 and +-40 deg.
Every part is built in the world frame at nod 0 deg; PRINT gives the turn that puts it flat on the bed.
Head geometry that the simulations use (simulation/localization_3d/head_antenna_nec2.py layout "xrk2j" = XT40W40r, 2026-12-01): 16 film
antennas on a 120 mm circle, alternately 40 mm above (even k) and below (odd k) the centre plane, each leaning
+45 (even) / -45 (odd) deg in its tangential plane; reference antenna upright at the centre; cables in the two tier
planes to the spine y = -11.25, bundle at (-45, -11.25) down to the box top z -88.9; pivot through the box middle.
check_part_geometry.py compares the parts with these values (receiver_geometry.py).  The frame and box are PLA; the simulation has only the
metal of the parts.
12-02 night (user request): no glue and no tape except the films' own 3M 9077. Fins lock with a twist ring under
each ring plate, posts and plates with plastic countersunk M3 screws, the rails are caught between the lid and the
upper plate, the centre fin is pinned to the column, the loose parts sit in printed seats, pockets, straps and guides
(plastic screws in the head, plastic or steel in the base). The antenna, cable and metal positions do not move.
12-12 review (user request: looks, physics, real part sizes): the base is 160 mm deep (was 130; tip-over, weight_torque_tipover.py),
the SP16T shelf stands 1.5 mm higher and is open over the CM4 heat sink, the box has exhaust slots high on its back wall,
the TMC2209 pocket is open through the floor, and the head cover H21 gets a skirt that ends in the outline of the box
(held by the four lid screws; two soffit strips H22 close the gaps in front of and behind the lid).
12-15 (print fixes of the two outside reviews, hardware/cad/README.md section 9): GC-01, 02, 04, 06, 07, 08, 10, 12 and
MECH-03, and the top end of the groove cover B8 (it ended inside the trunnion shaft). Head, antennas, box outside and
exterior do not change.
12-16 (outside parts-spec report, hardware/cad/README.md section 9): the TMC2209 sits on two ribs without its heat sink
(trimmer and soldered pin rows clear, both ends open through the floor), and the hold-down finger moved 1.5 mm.
Run:  python3 hardware/cad/printed_parts.py   (writes hardware/cad/stl/*.stl)"""
import math
import os
import cadquery as cq
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- fixed head geometry (from receiver_geometry.py, do not change)
Z_TOP, BOX_H = -88.9, 56.25
Z_BOT = Z_TOP - BOX_H                       # -145.15
ZP = Z_TOP - BOX_H / 2.0                    # -117.025 pivot height
BX, BY = 67.5, 78.75                        # box half sizes
PLATE_R, PLATE_Z0, PLATE_Z1 = 70.0, -4.0, -1.0       # PLATE_Z0/1: the centre strip (reference antenna), as the old plate
FIN_R0, FIN_R1, FIN_T, FIN_Z = 52.0, 67.0, 1.8, 20.0
# XT40W40 (plan simulation/계획_2026-12-01_3차원_최선_구조.md, additions 9 and 14): tiers and lean of the 16 ring fins
TIER_DZ, SLANT, NOD_MAX = 40.0, 45.0, 40.0
UP_Z0, UP_Z1 = TIER_DZ - 4.0, TIER_DZ - 1.0          # upper ring plate 36..39 (upper-tier cables on its top)
LO_Z0, LO_Z1 = -TIER_DZ - 4.0, -TIER_DZ - 1.0        # lower ring plate -44..-41 (lower-tier cables on its top)
POST_PTS = ((12.68, 27.19), (12.68, -27.19), (-15.0, -25.98))   # three posts, r 30 at 65, 295, 240 deg (clear of the cables)
POST_W0, POST_W1 = 6.0, 4.5                         # post 6 x 6 lid..lower plate (shoulder), 4.5 x 4.5 above
STRIP = (-54.0, 12.0, -21.0, 12.0)                  # centre strip x0, x1, y0, y1 (holds the centre fin and the reference cable)


def tier_z(k):
    return TIER_DZ if k % 2 == 0 else -TIER_DZ


def slant(k):
    return SLANT if k % 2 == 0 else -SLANT


COL_R = 9.0
G = (-45.0, -11.25)                         # cable bundle goes down here
RAILS = ((-17.25, -15.75), (-6.75, -5.25))  # y ranges of the two rails
RAIL_X = (-48.0, -40.0)                     # 12-02 night: was -50..-40, whose outer corner cut 2 mm3 into lower fin 9

# ---------------------------------------------------------------- 12-02 night: no glue (fixed by screws, pins, grooves)
FIN_TAIL = -30.0            # fin tail end along the element axis (the 11-27 fin ended at -20; the film ends at -17.5)
EAR_U = (FIN_R1, 69.5)      # outer ear: stop that rests on the plate top (fin inserted from above, film already on)
EAR_W0 = (FIN_T / 2.0 * math.sin(math.radians(SLANT)) - 1.0) / math.cos(math.radians(SLANT))   # -0.514: lowest ear edge
EAR_W1 = 2.0                # ... lies on the plate top (film centre stays 1 mm above the plate top, as before)
LOCK_U, LOCK_W, LOCK_R = 59.5, -26.0, 1.5     # tangential lock hole in the fin tail (8.5 mm below the film end)
PEG_D, PEG_L, TAB_GAP, TAB_W = 1.1, 4.0, 0.8, 5.0   # diamond peg (half diagonal), its length, tab gap and depth
RING_R = (56.0, 66.0)       # twist ring under each ring plate
RING_T = 3.0
RING_TOP = {1: 17.0, -1: -63.0}               # ring top under the upper / lower plate (1.2 mm under the lowest fin tail)
TWIST_MM = 4.6              # tab travel from open to locked at r LOCK_U
TWIST = math.degrees(TWIST_MM / LOCK_U)       # 4.43 deg
BOSS_R = 4.5                # 3 bosses under each plate take the ring screws (plastic M3 x 10 from below)
BOSS_A = {1: (10.5, 145.5, 280.5), -1: (12.0, 147.0, 282.0)}  # between the fin tails and clear of the tab sweep
BOSS_RAD = 60.0
RELIEF = (55.0, 65.0, 1.5)  # film-side pocket in the plate slots (u0, u1, depth): the film never touches the plate
CS_R = 3.0                  # countersink radius at the surface, plastic M3 flat head (FM-3X10, head about 5.5-6 mm)
RAIL_TEN = (-48.0, -42.0)   # x range of the rail tenons through the lid and the upper plate
RAIL_TOP = UP_Z0            # rail shoulder on the upper plate (12-19: was 0.2 mm under it, so the rail could lift)
CPIN_Z = -24.0              # centre-fin cross pin (plastic M3 x 20) through the column, under the film (film ends -17.5)
CFIN_TAIL = -28.0
# splitters (parts list 3 and 4: 65 x 36 mm board, 3 SMA, seller picture) slide into guides under the lid
# 12-23: the board is thin. Two photos of the seller, each with the 65 x 36 mm outline as the scale, give 0.62 .. 0.68 mm
# (the drawing has no thickness; 1.6 mm was an assumption). The groove keeps its 2.2 mm; the pillars SPLIT_PIL hold the board
SPLIT_L, SPLIT_W, SPLIT_T, SPLIT_G = 65.0, 36.0, 0.65, 1.1  # SPLIT_G: half height of the guide groove
SPLIT_Z = -101.6            # middle of the groove. 12-15 (GC-12): was -101.5; the guide groove now ends on
                            # 0.2 mm layers of the upside-down lid (print z 11.6 and 13.8)
SPLIT_MID = SPLIT_Z - SPLIT_G + SPLIT_T / 2.0   # -102.375: board mid plane = axis of its SMA jacks (it lies on the jaw)
SPLIT_Y = ((14.5, 50.5), (-52.5, -16.5))     # W1 (reference splitter), W2 (combiner)
SPLIT_PORT = 9.0            # the two split ports of a board sit this far in from its long edges
SPLIT_X = (-32.5, 32.5)
# 12-03 fit re-check: the second 6 dB attenuator goes back onto the W2 sum port (with the right-angle plug of J4), and W2
# moves 5 mm toward -x so that it keeps 6 mm from the front wall; at the pigtail end it made a 51 mm stack that did not
# fit under the lid. The guide grooves are 0.9 mm wider than the board on each side and the stop / bump leave 1 mm of
# play along x, so a board up to 37.8 x 66 mm slides in (12-15, GC-07: up to 37.2 mm wide, see SPLIT_FILLET).
SPLIT_XS = (SPLIT_X, (SPLIT_X[0] - 5.0, SPLIT_X[1] - 5.0))
SPLIT_SIDE, SPLIT_STOP = 0.9, 0.6
SPLIT_FILLET = 0.9          # 12-15 (GC-07): 45 deg fillet in the groove corner under the jaw (the side-play zone), so that
                            # the jaw hangs 1.0 mm instead of 1.9 mm when the lid is printed upside down
# SP16T Core Board (parts list 2; seller photos checked 2026-12-03 with Chrome): 60 x 100 mm board, edge-mount SMA jacks
# that hang 2.4 mm under the board, 8 on the back long edge, 4 on each short edge (13..46 mm from the back edge), the
# common port in the middle of the front edge, the 2 x 8 control header about 16 mm from the back edge (photo estimates,
# measure on arrival). 12-03: the board moves 7 mm toward -x so that the 6 dB attenuator + a right-angle jumper plug fit on
# the common port, and it stands 2.6 mm over the shelf plate on 4 corner posts and 2 ribs, so that the jacks, their legs
# and the through-hole pins clear the plate; the plate is open under the adapter nuts of the short edges.
# 12-23: 6.5 mm further toward -x (was -37 .. 23). The attenuator and the right-angle plug on the common port are 47.25 mm
# long together, not 40.6 (see ATT_LEN and RA_BODY below): the plug would have stood 5 mm deep in the front wall. Now it
# ends 1.25 mm in front of that wall, and the U.FL plugs behind the back edge end 2.3 mm in front of the other one
SP_X = (-43.5, 16.5)
SP_Y = 50.0
# 12-12: board and shelf 1.5 mm higher. The CM4 heat sink (55 x 40 x 5 mm plate, parts list 9) may reach 12.6 mm over
# the carrier (CM4 on 3.0 mm stacking connectors + 1 mm pad; 10.1 mm on 1.5 mm connectors without a pad): its top then
# stood 0.05 mm under the old shelf plate; now 1.45 mm under the plate and 2.25 mm under the adapter nuts. The dupont
# plugs on the header keep 3.4 mm to the lid (was 4.9; 3 mm are needed to bend the wires).
SP_Z0 = -113.4                                  # board underside
SP_ZM = SP_Z0 + 0.8                             # board mid plane = axis of the SMA jacks
# 12-23: read again on the seller's photo taken straight from above (60 x 100 mm board as the scale, about +-0.4 mm):
# 10.5 mm between the back-edge ports (was 11.2), the short-edge ports 14.8 / 25.2 / 35.6 / 46.0 mm from the back edge (was
# 13.0 / 24.5 / 35.0 / 45.5), the header 16.3 mm. The +5 V XH socket sits on the common-port edge, 18 mm from the short edge
# of RF1..RF4 (y -50, the side of the hollow trunnion), and takes its plug from the side.
SP_PORTS_B = tuple(-36.75 + 10.5 * k for k in range(8))         # y of the 8 back-edge ports
SP_PORTS_S = tuple(SP_X[0] + d for d in (14.8, 25.2, 35.6, 46.0))   # x of the 4 ports on each short edge
SP_HDR_X = SP_X[0] + 16.0                       # x of the control header centre
SP_PWR_Y = -31.8                                # y of the +5 V socket on the common-port edge
SH_NUTS = (SP_X[0] + 9.0, SP_X[0] + 50.5)       # x range of the shelf openings under the nuts of the short edges
SH_Z0, SH_Z1 = -118.0, -116.0                   # shelf plate (2.6 mm under the board)
SH_X = (-46.0, 27.0)                            # shelf plate x range; it lies on a rest block near each corner (SHELF_BLK)
CLIP_GAP = 0.2                                  # 12-15 (MECH-03): underside of the clips' snap edge over the board top (was 0.05)
# SMA chain lengths along the port axis from the board edge (u, mm). 12-23: read again on the seller photos with a camera
# fitted to them (about +-0.3 mm), because three parts stood shorter in this file than they are: the right-angle plug
# (parts list 7, SMAJJW; the letters of two makers' drawings of the same type agree within 5 %), the attenuator (parts
# list 5) and the SMA-U.FL adapter (parts list 1). Every plug meets the end face of the jack (u = 9.5) and its nut covers
# about 3 mm of the jack's thread. Pieces are (u0, u1, radius); an 8 mm hex nut is 4.62 mm from its centre to a corner
SMA_JACK = (0.0, 9.5, 3.2)                      # edge-mount jack: legs, body, thread
SMA_ADP_HEX, SMA_ADP_BACK = (7.1, 15.1, 4.62), (15.1, 16.7, 3.5)       # SMA-U.FL adapter: nut, back disc ...
SMA_UFL = (16.7, 19.2, 2.5)                                            # ... and the U.FL plug on it (was up to 17.5)
ATT_HEX, ATT_BODY, ATT_END = (6.9, 15.3, 4.62), (15.3, 24.2, 3.8), (24.2, 33.05, 3.2)     # 6 dB attenuator (was up to 29.1)
ATT_LEN = 23.55                                 # from the end face of the jack it sits on to the end face of its own jack
# right-angle plug, u from the end face of the jack it sits on: nut, neck, square body (width RA_W), axis of the cable, and
# the shrink tube that leaves the body sideways (distance from the plug's axis, radius)
RA_NUT, RA_NECK, RA_BODY, RA_W, RA_AT, RA_TUBE = (-3.1, 5.6, 4.62), (5.6, 8.1, 3.1), (8.1, 14.2), 6.5, 11.2, (13.0, 2.0)
RG316_R = 1.25                                  # jumper cable
# deg: these plugs are turned on their jacks, so that the cable leaves upward (+) or downward (-) of the way given in rf_plugs
RA_TILT = {"J2a": 15.0, "J2b": 10.0, "J3b": -15.0, "J4a": 15.0}
JUMPER_PLUGS = 26.0                             # an RA-RA jumper of nominal length L has L - 26 mm of cable between the tubes

# ---------------------------------------------------------------- new exterior (11-27 exterior plan, kept in commit f446f4a)
WALL_T, LID_T = 2.5, 3.0
Z_RIM = Z_TOP - LID_T                       # -91.9 top of the tray walls
FLOOR = Z_BOT + WALL_T                      # -142.65 inside floor of the box
# right drive: 5840 worm gearbox over a NEMA17 (42 x 42 x 48); output shaft on the pivot axis
# 12-23: numbers from the maker's drawing on the page of the bought item ("Wl5840 single axis size", AliExpress
# 1005008325671689, read 12-23): body 58 x 40 x 26.8; six flat bosses (7.8 mm, four of them with the M6 holes) stand
# 2.0 mm over each body face (30.8 over them); a round boss on the output axis (18.5 mm) stands 2.5 mm over the flat
# bosses (35.8); the D8 x 15 shaft is counted from the round boss, 20.2 mm from the far end; the worm (= motor) axis is
# 9.15 mm from the far body face. Until then the wall had a square relief that ended 3 mm below the top of the round
# boss, so the gearbox would have stood 2.5 mm off its seat, and the shaft was drawn 2.5 mm longer than it is. The
# whole drive is now 2.5 mm further out (+y): the shaft ends where the hub H4 always expected it (y 79.5).
GB_PLANE = 97.0                             # y of the wall face that the flat bosses of the gearbox rest on
GB_PAD, GB_BODY, GB_HUB = 2.0, 26.8, 2.5    # flat bosses over the body face, body thickness, round boss over the flat ones
GB_HUB_R, GB_HUB_SEAT = 9.25, 10.2          # round boss: radius on the drawing; radius of its round recess in the wall
GB_SHAFT_END = GB_PLANE - GB_HUB - 15.0     # 79.5: free end of the output shaft, in the bore of the hub H4
GB_TOP, GB_BOT = ZP + 20.2, ZP - 37.8       # -96.825, -154.825
MOTOR_BOT = GB_BOT - 48.0                   # -202.825
MOTOR_Y = GB_PLANE + GB_PAD + GB_BODY - 9.15    # 116.65: motor axis
HUB_FACE = 88.5                             # outer face of the right hub (1 mm from the tower wall at 89.5)
TOWER_R_Y0, TOWER_R_Y1 = 89.3, 141.0        # right tower, wall side .. open side (closed by the cover). 12-19: 89.5 -> 89.3,
                                            # the hub face now stands 0.8 mm from the wall (gap gauge T1, ball plungers 0.2 mm in)
COVER_Y1 = 143.5
TOWER_L_Y0, TOWER_L_Y1 = -91.0, -83.0       # left tower (8 mm), bearing for the hollow trunnion
TRUN_END = -93.5
CLIP_GROOVE = (-91.2, -93.0)                # y range of the clip groove in the trunnion (the clip H6 is -91.35..-92.95)
WIRE_SLOT = 55.0                            # half-angle of the wire slot under the hollow trunnion (12-02: 35 -> 55 for the +-40 nod)
WIRE_SLOT_TOP = 40.0                        # ... narrowing to this at the outer end, so the print needs no long bridge
WIRE_SLOT_Y = (-84.2, -88.4, -90.5)         # y: full width from the box side to the 2nd value, then narrowing to the 3rd
TOWER_GROOVE_X = 4.5                        # half-width of the wire groove under the left bearing (fixed, x -4.5..4.5)
GROOVE_Y1 = -84.0                           # inner end of the groove, the run and the drop hole (1 mm of tower wall left)
WIRE_RUN_Z = (-162.0, -156.0)               # horizontal wire run: floor, roof at the inner side (the roof rises 45 deg
                                            # toward the open face)
WIRE_RUN_X1 = 55.0                          # the run ends over the drop hole
WIRE_DROP_X = (45.0, WIRE_RUN_X1)           # drop hole through the deck into the front strip
B8_PLUG = 1.5                               # depth of the groove-cover plugs in the groove mouth
# 12-15: top end of the groove cover B8. It used to end at z -124.0 / -124.5, inside the trunnion shaft (r 9, lowest
# point ZP - 9: 16.8 mm3 of overlap that no check looked at). Now the plug ends 1.0 mm and the plate 0.6 mm under the
# shaft. The plate is full width only below the clip H6 (r 13); above that it is a tongue that stands in the opening of
# the clip (x +-6.75), so the clip can only go on with its opening down and does not turn with the head
B8_TOP_PLUG, B8_TOP_TONGUE, B8_TOP_PLATE = ZP - 10.0, ZP - 9.6, ZP - 14.0
B8_TONGUE_X = 6.0                           # half-width of the tongue (0.75 mm from the edges of the clip opening)
# base
# 12-12: half depth 80 (was 65). With the cover on, the head leans up to 171 mm in front of the nod axis at +40 deg and
# the 130 mm base tipped forward at a 22 deg slope or a 3 N push at the top (weight_torque_tipover.py); the towers, the bay and the
# metal stay where they were, only the tray and the deck grow to the front and to the back.
PL_X = 80.0
PL_Y0, PL_Y1 = -94.0, COVER_Y1
BASE_DROP = 30.0                            # 12-02: base 30 mm lower than the 11-27 exterior, so that the box clears the
                                            # deck at +-40 deg and the power bank top is more than 200 mm under the ring plane
BASE_DEEPER = 4.0                           # 12-02 exterior: the base is 4 mm deeper (power bank bay 35 mm high)
PL_Z0, DECK_Z0, DECK_Z1 = -206.0 - BASE_DROP - BASE_DEEPER, -172.5 - BASE_DROP, -170.0 - BASE_DROP
PL_WALL, PL_FLOOR = 2.4, 2.5
PLAN_R = 18.0                               # 12-02 exterior: plan corner radius of the base (was 10)
GRIP_C = 6.0                                # 12-02 exterior: 45 deg chamfer along the front and back bottom edges (finger grip)
# 12-02 night: screw-on rubber feet (parts list: radio feet 18 x 10 mm) instead of adhesive pads
FOOT_HOLE, FOOT_SEAT_R, FOOT_SEAT_D = 1.7, 9.3, 0.0   # 12-03: no recess (its ring ceiling printed as a 7.6 mm cantilever)
FEET = ((-64.0, -84.0), (64.0, -84.0), (-64.0, 133.0), (64.0, 133.0))   # 12-12: as far out as the flat bottom allows
FLARE_R = 14.0                              # 12-02 exterior: concave flare where the towers meet the deck
# 12-23: room for the motor plug. On every photo of the bought set (three views) the connector of the motor looks to
# the side: with the shaft toward the head and the motor down, it looks to the back (-x), where the cavity left 1.85 mm.
# Measured on a photo with the drawing as the scale: the socket stands about 6 mm and the plug about 8.4 mm over the motor
# side, 2 to 9 mm over the rear end (the size of a JST PH 6-pin). The foot of the right tower is now a bell with a pocket
# on both sides (the front one is for a motor mounted the other way round), open to the tray through the deck and to +y,
# so that the set slides in with its plug on. S-curve from the tower wall to the skirt; 45 deg roof inside.
PLUG_X, PLUG_Y0 = 37.0, 101.0               # pocket: outer end (|x|), inner end (y); 14 mm beside the motor plug side
PLUG_Z = -192.0                             # height of the pocket at its outer wall (the roof rises 45 deg from there)
BELL_X, BELL_Z = 39.4, (-191.0, -166.0)     # outside of the bell: half width of the skirt, z of its S-curve (foot, top)
# 12-02 power switch (user request): KCD1-type 2-pin rocker (bezel 21 x 15 mm) on the front face of the tray at the right
# end. Cut-out for a 2.0-3.0 mm panel: 19.6 x 13.0 mm (Wuerth WS-RSTV 21 x 15 drawing: 19.4-19.8 for 2-3 mm panels).
LID_SX, LID_SY, LID_BOSS_R = 61.5, 72.75, 4.5   # 12-02: lid screws 3.5 mm from both inner walls
SW_Y, SW_CUT_Y, SW_CUT_Z = 106.0, 13.0, 19.6
SW_Z = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0     # middle of the vertical band of the front face
SW_BODY = (24.0, 15.0, 21.0)                # room kept behind the wall for the body + tabs + spade plugs (x depth, y, z)
BAY_X = 39.75                               # battery bay half width (inside)
BAY_Y1 = 82.0                               # bay ends at the motor cavity wall
DOOR_GAP, DOOR_BUMP = 0.3, 0.4              # battery door: bar top under the deck underside; the two bumps press this much
MOTOR_CAV = (-23.0, 23.0, 84.5, TOWER_R_Y1)  # x0, x1, y0, y1 of the motor cavity under the gearbox
GB_POCKET_X = 20.25                         # half-width of the gearbox pocket (58 x 40 profile + 0.25)
# 12-15 (GC-01): the cavity (x +-23) used to end in a flat step 0.3 mm under the gearbox pocket (x +-20.25): a 2.75 mm
# ledge that starts in mid-air and overlapped the top corners of the NEMA17 (x +-21, top GB_BOT) by 18.3 mm3. Now the
# cavity is full width up to MOTOR_CAV_Z[0] and narrows at 45 deg to the pocket width at MOTOR_CAV_Z[1]; under the
# wall in front of the gearbox (y < GB_PLANE) it keeps its full width up to MOTOR_CAV_Z[1] (a 46 mm bridge, as before)
MOTOR_CAV_Z = (GB_BOT + 0.3, GB_BOT + 0.3 + (MOTOR_CAV[1] - GB_POCKET_X))   # -154.525, -151.775
# 12-15 (GC-02): the roof over the gearbox is a 40.5 mm bridge that sags; 1.2 mm of room for it (was 0.8) under a 2 mm roof
GB_ROOF_GAP, GB_ROOF_T = 1.2, 2.0
TOWER_R_TOP = GB_TOP + GB_ROOF_GAP + GB_ROOF_T   # -93.625: top of the right tower (B2) and of its cover (B3); was GB_TOP + 2.8
# 12-19: the drive must not rattle. The gearbox + motor (0.57 kg) had nothing under them: they hung on the output shaft in
# the hub, and the shaft only came to rest in the 10 mm wall hole after about 1 mm of sag; the gearbox body stood
# 0.25 mm off each pocket wall (it could turn about 0.4 deg on its shaft). Now the wall hole is the right bearing of the
# nod axis (8.2 mm round, 45 deg pointed top so that it prints without a bridge, 0.4 mm entry chamfer on the gearbox
# side), and two crush ribs on each side wall of the pocket hold the body without a gap (0.15 mm into the 40 mm body).
SHAFT_BRG_R = 4.1                           # right bearing in the tower wall: D8 shaft, 0.1 mm gap on the radius
SHAFT_BRG_CH = 0.4                          # entry chamfer on the gearbox side (12-23: the bearing is y 89.3..93.9, 4.6 mm long)
GB_RIB_Z = (ZP + 14.0, ZP - 30.0)           # heights of the crush ribs on the pocket side walls (two per wall)
GB_RIB_H = 0.4                              # rib height: tip at x +-19.85, 0.15 mm into the body (58 x 40 x 30.8)
GB_RIB_FLAT = 0.6                           # flat top of a rib (3 layers of 0.2 mm touch the body, 45 deg flanks)
GB_RIB_Y = (97.0, 124.0, 128.0)             # full height from the 1st to the 2nd value, lead-in to the 3rd (insertion side);
                                            # the body itself is y 99.0..125.8
HUB_S2B_DEG = 345.0                         # second set screw S2b in the hub (0 = +x, 90 = up): front, a little low
# 12-19 evening (user request: nothing may rattle when the receiver is shaken by hand with every screw tight, or when the
# motor runs; only parts that are sold as they are, no torsion spring). The worm gearbox has 0.5-2 deg of backlash, and
# gravity on the head changes sign near 0 deg (weight_torque_tipover.py), so the head could knock from one flank of the
# gear to the other. A cord on a drum ring H23 on the hub boss runs down through the motor cavity, round two V-groove
# bearings under the deck and along the back strip of the tray to an extension spring: it pulls the head toward -theta
# (top toward the wall) at every nod, so the gear always rests on the same flank. All of it is hidden in the base.
DRUM_R = (13.15, 22.5)                      # drum ring H23: bore on the hub boss (r 13, 0.15 mm), outer rim
DRUM_Y = (BY + 4.0 + 0.1, HUB_FACE - 0.1)   # 82.85..88.4: from the hub flange to 0.9 mm before the tower wall
DRUM_ARC = (112.0, 325.0)                   # C ring; the 147 deg opening leaves S1 (45 deg), S2 (90) and S2b (345) free
DRUM_END = 6.0                              # end block without groove (112..118 deg); the cord's stopper knot sits on its 112 deg face
GROOVE_R, GROOVE_Y = 21.6, (86.0, 86.6)     # cord groove: flat floor, 45 deg roof on the +y side (prints without support)
CORD_D = 0.33                               # PE braided line #4 (0.33 mm, about 20 kg)
CORD_R = GROOVE_R + CORD_D / 2.0                                        # 21.765: cord centre on the drum
CORD_Y = GROOVE_Y[1] + CORD_D / 2.0 - CORD_D / 2.0 * math.sqrt(2.0)     # 86.53: in the corner of the floor and the roof
SLIT = (21.2, 86.05, 86.85)                 # slit through the end block: bottom r, y range (4 layers of 0.2 mm in the print)
KEY_DEG, KEY_W, KEY_R = 160.0, 3.0, 15.0    # key rib on the hub boss (r 13..15); the cord pull keeps the notch on one face
S1_POCKET_R, S1_POCKET_Y = 3.3, 85.5        # loose pockets in the drum over the S1 pan heads at 135, 225, 315 deg
PUL_R = 4.5 + CORD_D / 2.0 * math.sqrt(2.0)  # 4.733: cord centre radius on a 623VV (3 x 12 x 4) with a 90 deg V on 9 mm
PUL_D, PUL_B = 12.0, 4.0                    # bearing outside diameter, width
PUL_Y = CORD_Y                              # mid plane of pulley 1 = plane of the cord on the drum: the cord drops straight
                                            # down (2.2 mm from the motor in the cavity) and does not push the drum along y
PUL1 = (-CORD_R - PUL_R, PUL_Y, DECK_Z0 - 2.8 - PUL_D / 2.0)            # (-26.50, 86.53, -211.3): axle along y
CORD_Z = PUL1[2] - PUL_R                                                # -216.03: level of the cord under the deck
SPRING_X = -56.0                                                        # spring axis in the back strip (no wires there)
PUL2 = (SPRING_X + PUL_R, PUL_Y - PUL_R)                                # (-51.27, 81.80): upright axle
PUL2_POST_R = 6.0                                                       # post under pulley 2 (cord pull up to 34 N)
PUL1_BOSS, PUL1_CHEEK_Y1 = 1.0, 95.0                                    # pulley 1: boss on the bay side of the end wall, cheek end
SPRING = (10.0, 1.2, 75.0, 0.60, 5.49)      # extension spring: OD, wire, length over the hooks, rate N/mm, initial tension N
ANCHOR_Y = (-35.0, -40.0, -45.0)            # three holes for the far hook; the first is the normal one
ANCHOR_TOP = CORD_Z - 0.72                  # the far hook lies flat on the anchor block (wire centre on the spring axis)
PLUNGER_R, PLUNGER_DEG, PLUNGER_HOLE = 8.5, (30.0, 210.0), 2.15   # M5 x 8 ball plungers through the hub, set from the back
V_HALF = 45.0                               # left bearing: two flats at +-45 deg from the bottom, tangent to r 9.0
GAUGE_T = 0.8                               # gap gauge T1 between the hub face and the tower wall while S2 / S2b are tightened:
                                            # the hub plungers (bodies flush with the hub face, balls 1.0 mm proud) go 0.2 mm in
TIE_P4 = (32.0, 112.0)                      # tie point on the tray floor for the motor cable (it then runs on to the front strip)
# 12-19 evening: press and spring features against rattle (design values, PLA; check_part_geometry.py rattle_checks).
# A face that sets a press across the print layers is put on the 0.2 mm layer grid, as in layer_checks
PEG_DZ = 1.7        # twist-ring peg: half height at its root in the r 1.5 fin hole (0.2 mm into the top and the bottom)
PEG_LEAD = 1.5      # ... tapering to PEG_D at the tip over this length, so that the twist pushes it in
SLOT_RIB = 0.2      # fin slots: two ribs on the tab-side face reach 0.2 mm into the 0.15 mm gap (0.05 mm press)
COL_RIB = 0.25      # column holes of the lid (r 6.15) and the centre strip (r 8.15): 3 ribs reach 0.25 mm in (0.1 mm press)
SOF_TRI = 1.15      # soffit pin holes: triangles with this inradius for the r 1.2 pins (0.05 mm press on 3 faces)
SPLIT_GAP = 0.4     # splitter grooves (12-23, before: ridges on the groove roof for a 1.6 mm board): two pillars per rail stand on the
                    # inner face of the rail and end 0.4 mm (2 layers) over the plane of the jaw, just beside the jaw. They
                    # press a 0.65 mm board by 0.25 mm (0.15..0.4 for 0.55..0.8 mm); its edge shaves them to its own
                    # thickness when it slides in. A thicker board needs their tips cut back with a knife
SPLIT_PIL = (3.0, 1.05, 1.9)    # ... flat length of a tip along x (45 deg ends), y range from the board edge (the jaw ends at 1.0)
BANK_LEAF = (12.0, 28.0, 0.8)    # bank frame B6: 4 leaves in its top: width, root to post centre, nominal press on the bank
BANK_LEAF_X = 20.0               # ... x of the leaf centre lines (on the flat top of the bank, clear of its rounded edges)
DECK_POCKET = 1.5                # pockets in the deck underside over the leaf ends (room for the leaves to bend up)
SHELF_BUMP = 0.2    # SP16T shelf: 1-layer bumps on 4 spring tongues press up on the lid pillars (pillar end 0.1 over the plate)
BOARD_PAD = 0.2     # SP16T board: 1-layer pads on the 4 corner posts lift it to the snap edges of the clips
TIE_COIL = (54.0, 5.0)                      # tie point in the front strip for the coiled slack of the motor cable
# power bank (parts list 21, ValueM PD 45W prime 20,000 mAh, seller picture 2026-12-02): 70 x 109 x 28 mm, ports on a
# 70 mm end facing the battery door. A printed sleeve (B6) holds it at the door end of the bay.
BANK = (70.0, 109.0, 28.0)
BANK_Y0 = -79.6                             # port end of the bank (room for the elbow USB-C plug toward the door)
# AR markers (12-02 night, user request): two paper markers in printed holders on the front face of the base,
# 135 mm apart, so that the phone gets the receiver position, heading and tilt (app spec FR-4)
MARK_Y = (-55.0, 80.0)
MARK_Z = -218.0                             # holder z -233.5..-203.5 inside the flat band of the front face
MARK_CARD = 28.0                            # card 28 x 28 mm, ArUco 4x4 marker 18 mm (hardware/ar_markers)
# wall bracket: wall plane 175 mm behind the pivot (the upper fins clear the wall by 10 mm at -40 deg; 120 mm at +-20 deg)
WALL_X = -175.0
BOSS_PTS = ((-68.0, -70.0), (68.0, -70.0), (-68.0, 30.0), (68.0, 30.0), (-68.0, 121.0), (68.0, 121.0))   # 12-12: near the long edges
PEG_PTS = ((-50.0, 60.0), (50.0, 60.0))
# head floor (12-02 night layout, every loose part has a seat): WAGO 221-415 (WAGO datasheet: 30 mm along the 5 poles,
# 18.6 mm deep along the wires, 8.4 mm high). A, B, C in a row with the wire entries toward +y, D across the wiring
# band with its entries toward -y (four in one row do not fit the 130 mm box)
WAGO_W, WAGO_D, WAGO_H = 30.0, 18.6, 8.4
# 12-23: A stands 3.5 mm further toward +y: the cable of pigtail B turns behind it (PIG_B)
WAGO_POS = {"A": (-62.5, -11.5, 1), "B": (-29.7, -15.0, 1), "C": (3.1, -15.0, 1), "D": (4.0, 28.0, -1)}   # x0, y0, entries +y / -y
WAGO_A_CUT = -50.0                          # its back wall starts at this x: the shrink tube of pigtail B turns in the gap
# 12-23: the driver end of the bought motor cable is four bare wires (seller photo, confirmed by the user on the part). Each one
# meets a cut dupont jumper in a WAGO 221-412 (13.2 mm wide, 18.6 deep, 8.4 high). Two stacks of two stand between the buck
# and the right wall, both with the entries toward +x; the wires of the first stack turn up in front of the second one
MWAGO = (13.3, 18.8, 8.4)                   # pocket width (0.2 mm crush ribs on both sides), depth, height of one connector
MWAGO_Y0 = 59.8                             # y of the pocket side next to the buck
MWAGO_X = (-64.9, -35.6)                    # closed (back) end of the two stacks
MWAGO_H = 13.0                              # height of the pocket walls: the upper connector is held over 4.6 mm
# potted 5 V buck (parts list 15). 12-03 fit re-check: the seller's drawing (RCNUN WG-1224S05xx, description images,
# Chrome 12-03) gives 63 x 32 x 18 mm over the ears, a 46 mm body and two ears at the bottom with 4 mm slots 54 mm apart;
# the four wires leave one long side at the bottom. The 12-02 room (63 x 32) had no clearance and its cable tie needed
# about 160 mm, so the buck now stands on two 3 mm pads and two plastic M3 x 10 (N10) go through the ear slots into nuts
# pressed into the pads from under the floor. Wires toward -y (the WAGO row).
BUCK = (63.0, 32.0, 18.0, 46.0, 54.0)       # length over the ears, width, height, body length, slot spacing
BUCK_C = (-31.5, 41.0)                      # centre (ears along x); 12-23: 3 mm toward -y, room for MWAGO
BUCK_EAR_T, BUCK_PAD = 4.5, 3.0             # ear thickness (drawing estimate, measure on arrival), pad height
BUCK_ROOM = (-64.5, 1.5, 23.5, 58.5)        # x0, x1, y0, y1 kept free round the buck (0.75 mm or more on every side)
TIE_W, TIE_D = 3.6, 1.4                     # tie channel width and depth (ties up to 3.6 x 1.3 mm)
ADXL_BOARD = (5.0, 25.4, 49.1, 64.9)        # GY-291 20.4 x 15.8 mm, holes 3 mm, 15 mm apart (seller text)
ADXL_HOLES = ((7.7, 62.4), (22.7, 62.4))
ADXL_SO = 2.0                               # standoffs; plastic M3 x 6 into nuts pressed into the floor from below
# CM4-IO-BASE-A (Waveshare drawing, 2026-12-02): 85 x 56 mm, holes 58 x 49. 12-02 night: 3 mm further to -x than the
# 12-02 layout, so that the plugs fit at both ends: a straight USB-C power plug (21 + 3 mm to the wall at -x) and an
# angled USB-A plug to the Pico (14 mm to the wall at +x)
CARRIER = (-39.0, 46.0, -74.0, -18.0)
CARRIER_HOLES = ((-35.5, -70.5), (22.5, -70.5), (-35.5, -21.5), (22.5, -21.5))
SHELF_BLK = ((20.0, 28.0), (-46.0, -40.0))  # x of the rest blocks of the shelf on both side walls: between CAM1 and the slide
                                            # switch, and (12-23) behind the carrier screw at x -35.5 (a driver of 9 mm fits)
# the four spring tongues of the shelf: (x, y) where the lid pillar presses, x range, y range, side of the root. 12-23: one near
# each corner. The two at the -y side stand clear of the wall: the jumpers J3 and J4 run along that wall and turn in the corner
SHELF_SPRINGS = (((24.4, -62.0), (14.0, SH_X[1]), (-64.25, -59.75), "x0"),
                 ((-40.4, -60.0), (-42.65, -38.15), (-70.25, -57.0), "y0"),
                 ((24.4, 69.5), (14.0, SH_X[1]), (67.5, 71.5), "x0"),
                 ((-43.4, 69.5), (SH_X[0], -34.0), (67.5, 71.5), "x1"))
SHELF_PINS = tuple(q[0] for q in SHELF_SPRINGS)     # where the lid pillars press on the shelf
SHELF_STOP = 0.3                            # gap between the shelf ends and the ridges on the blocks that keep it in place in x
CM4_SINK = 12.6                             # 12-12: highest top of the CM4 heat sink over the carrier top (see SP_Z0)
PICO_SO = 6.0                               # Pico H standoffs (board upside down, micro-USB plug under it)
# 12-03 fit re-check: under the carrier. Waveshare M.2 M-key -> A-key adapter (parts list 19, Waveshare size drawing,
# Chrome 12-03): 22.5 mm wide, 80 mm long, break lines at 51 mm (through the "2242" ring) and 60 mm, A-key socket
# 11.5 mm and the AX210 stud 42 mm from the gold fingers; made for 2260/2280 M-key slots. The CM4-IO-BASE-A slot is on
# the underside (Waveshare photo: socket about 61.5 mm from the USB-C edge, 2230/2242 nuts toward the USB-C edge, card
# axis about 26 mm from the 40-pin edge). The adapter is broken at the 51 mm line; its tail then rests on a floor post
# (the socket spring presses it down onto the post; the card may tilt up to about 2 deg if the socket is lower than
# 4.2 mm), and the AX210 + its MHF4 plugs hang under it over a 1.6 mm pocket in the floor (the stack height is an
# estimate: socket 2.25..4.2 + adapter 0.8 + stud 2 + card 0.8 + shield / plugs 1.5 mm).
M2_U0, M2_V, M2_LEN, M2_W = 61.0, 26.0, 51.0, 22.5   # gold-finger edge u, axis v (u from the USB-C edge, v from the 40-pin edge)
M2_POST = (-28.0, -24.0, -47.0, -41.0, 4.0)          # tail post x0, x1, y0, y1, top above the floor
AX_POCKET = (-23.0, 14.0, -57.0, -31.0, 1.6)         # x0, x1, y0, y1, depth (0.9 mm floor left, the vents stay open)
# the two MHF4 - SMA pigtail ends (parts list 6, SMA-K bulkheads). 12-23: they lie on the floor behind the carrier, their
# jacks toward -y (before: upright in a block in the corner). Attenuator 2 now sits on the end of pigtail B, right in front
# of chain B as the spec asks: with the real part lengths it does not fit on the sum port of splitter 2 any more, and
# upright on the pigtail it would be 51 mm tall under a lid 50.75 mm over the floor. Each bulkhead drops from above into an
# open slot of a 3 mm wall, hex flange on the +y side, washer and nut on the -y side. J1 (chain A), and attenuator 2 with J4
# (chain B), are screwed on before that. The axis of B is so low because the power plug of the carrier (U2) reaches over it
# (8.4 mm over the floor): a round trough 1 mm deep in the floor makes room for the hex nuts.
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
# 12-23: the six RF cables in the closed head box, so that their real lengths are checked too (until now they were not drawn):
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
# 12-03: the lid holds the shelf down with pillars, so the shelf needs no screw and can be put in after the antenna cables are
# on the SP16T (N7 is no longer used). 12-23: four pillars, one near each corner (SHELF_PINS); before, two pillars at the +x end
# and two lips of the box at the -x end, under which the shelf had to slide by 3.5 mm. There is no room to slide any more
LID_PIN_R, LID_PIN_GAP = 3.5, 0.1        # 12-19: 0.2 -> 0.1 (print z 27.0, on the grid); the shelf tongues press up on it
# base front strip: PD trigger (parts list 14; seller text 12-03: board 11 x 28 mm, USB-C at one end, a 2-pole screw
# terminal at the other) between two low walls, one cable tie over its middle through a floor channel; USB-C toward
# the battery door, so that the straight plug of P1 and its bend fit before the deck boss; WAGO E in a pocket
PD_BOARD = (11.0, 29.0)                     # board width, length with the USB-C overhang
PD_C = (49.5, -35.0)                        # centre of the board
PD_ROOM = (PD_C[0] - 6.0, PD_C[0] + 6.0, PD_C[1] - 15.0, PD_C[1] + 15.0)
PD_TIE_Y = PD_C[1]
WAGO_E = (43.0, 56.3, 70.0, 88.6)             # 12-12: 13.3 mm pocket for the 13.2 mm 221-412 (WAGO data sheet; was 13.1)


# ---------------------------------------------------------------- head cover (2026-12-08 exterior, user request)
# A thin PLA shell over the unchanged antenna head. Nothing the simulations use moves (antennas, cables, metal, box
# outside). Its effect on the antenna responses is computed in simulation/ (cover study 2026-12-08, not the 15 mm rule).
COV_R_IN = 72.5                     # inside radius: the fin tails reach r 70.46, the ring plates r 70
COV_WALL = 1.2                      # three 0.4 mm lines (style "rib": 0.925..1.475, mean 1.2)
COV_ROOF_IN, COV_ROOF = 60.0, 1.2   # roof underside (upper film tips reach z 53.2, upper fins 54.78), roof thickness
COV_BEVEL_T = 0.8                   # thickness of the top bevel, normal to it (two lines; keeps 1 mm to the fin corners)
COV_WALL_GAP = 10.2                 # wall-bracket rule 10 mm to the wall plane at nod -40: the bevel follows the 10.2 mm line
COV_RIBS, COV_RIB_H = 120, 0.55     # style "rib": number of fine vertical ribs, their depth
COV_STYLE = "rib"                   # "rib" (user choice 12-08) | "round" (plain, used by the checks)
# 12-12 (user request: best possible look): the shell flares out below the belt line into a skirt that joins the drum
# to the box. Its foot is a rounded rectangle that covers the whole lid (0.5 mm proud of the box sides, 7 mm over its
# front and back, where the drum is wider than the box), cut by a 45 deg cone that ends at the rib tips. The skirt is
# the same 1.2 mm shell as the drum (not a solid block): under the belt line the plastic only moves away from the
# films, so there is no more of it near the antennas than in the cover the 12-08 study computed. Printed upside down
# the cone is a 45 deg overhang. The four lid screws N1 (M3 x 15, already in the parts list) go through bosses in its
# corners and hold cover + lid, so the cover needs no screws or nuts of its own and the lid stays as it was. All of
# the skirt is outside r 72.5 and below z -56.9 (the lowest film tips are at z -52.4, r 61).
COV_SK_X, COV_SK_Y, COV_SK_R = 74.5, 79.25, 15.5    # foot outline: half sizes, corner radius
COV_SK_H = 32.0                     # skirt height (the cone leaves a 4 mm upright band at the corners)
COV_LIP_X = 66.5                    # under the front and back eaves a 45 deg lip closes the foot in to here (1 mm onto the lid)
COV_BOSS_R = 6.0                    # corner bosses round the wells (= the plan corner radius of the lid)
COV_WELL_R = 3.6                    # wells over the lid screws (pan heads up to 6 mm)
COV_SEAT = 0.6                      # material under the 45 deg head seat
COV_EMB = ((21.0, 24.0), (10.5, 12.75), 4.5, 0.4)   # roof emblem: two rings, dot radius, depth (as the box front, x 1.5)
# two soffit strips (H22) close the crescents between the lid edge (x +-67.5) and the inside of the cover (r 72.5) at
# the front and the back; they lie on the lid (two pins each in blind holes of the lid top) and their arc is caught
# under the foot of the cover. Nothing of them shows below the foot plane.
SOF_T, SOF_R, SOF_X = 1.0, 73.6, 57.0              # thickness, outer arc radius (1.1 mm under the foot), inner straight edge (the rail buttress ends at x -56)
SOF_Y = 43.0                                       # blunt ends
SOF_PIN = (61.5, 18.0, 1.2, 1.7)                   # pins under the strip: x, +-y, radius, length (lid holes r 1.4 x 2.0 deep)


def B(x0, x1, y0, y1, z0, z1, rz=0.0, rbot=0.0, rtop=0.0):
    w = cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
    if rz:
        w = w.edges("|Z").fillet(rz)
    if rbot:
        w = w.faces("<Z").edges().fillet(rbot)
    if rtop:
        w = w.faces(">Z").edges().fillet(rtop)
    return w.val().translate(cq.Vector((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def C(r, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCylinder(r, d.Length, a, d.normalized())


def K(r0, r1, p0, p1):
    a = cq.Vector(*p0)
    d = cq.Vector(*p1) - a
    return cq.Solid.makeCone(r0, r1, d.Length, a, d.normalized())


def XZ(pts, y0, y1):
    """Prism of a polygon given in (x, z), from y0 to y1."""
    return cq.Workplane("XZ").polyline(pts).close().extrude(y1 - y0).val().translate(cq.Vector(0, y1, 0))


def YZ(pts, x0, x1):
    """Prism of a polygon given in (y, z), from x0 to x1."""
    return cq.Workplane("YZ").polyline(pts).close().extrude(x1 - x0).val().translate(cq.Vector(x0, 0, 0))


def XY(pts, z0, z1):
    """Prism of a polygon given in (x, y), from z0 to z1."""
    return cq.Workplane("XY").polyline(pts).close().extrude(z1 - z0).val().translate(cq.Vector(0, 0, z0))


def U(a, *bs):
    return a.fuse(*bs).clean() if bs else a


def D(a, *bs):
    return a.cut(*bs) if bs else a


def rotz(shape, deg):
    return shape.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), deg)


def hexnut(x, y, z, axis, depth, af=5.7):
    """Hexagonal pocket for an M3 nut (across flats af), axis 'x' | 'y' | 'z', starting at the point, depth along +axis."""
    r = af / math.sqrt(3.0)
    pts = [(r * math.cos(math.radians(30 + 60 * k)), r * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
    if axis == "z":
        return cq.Workplane("XY").polyline(pts).close().extrude(depth).val().translate(cq.Vector(x, y, z))
    if axis == "y":
        s = cq.Workplane("XZ").polyline(pts).close().extrude(-depth).val()
        return s.translate(cq.Vector(x, y, z))
    s = cq.Workplane("YZ").polyline(pts).close().extrude(depth).val()
    return s.translate(cq.Vector(x, y, z))


def csink(x, y, z, down=True, r_hole=1.7, depth=8.0):
    """Hole for a plastic M3 flat-head screw entering at the surface z: countersink + through hole.
    down=True: the head is on the top surface (screw goes down), False: head on a bottom surface (screw goes up)."""
    s = -1.0 if down else 1.0
    return U(C(r_hole, (x, y, z - s * 0.1), (x, y, z + s * depth)),
             K(CS_R, r_hole, (x, y, z - s * 0.01), (x, y, z + s * (CS_R - r_hole))))


def ring_xy(k, r):
    a = 2.0 * math.pi * k / 16
    return r * math.cos(a), r * math.sin(a)


def text(s, size, depth, at, plane="YZ", rot=0.0):
    """Raised text on a face: plane 'YZ' (front face, reading along +y) or 'XY'."""
    w = cq.Workplane(plane).text(s, size, depth, kind="bold", halign="center", valign="center")
    v = w.val()
    if rot:
        v = v.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), rot)
    return v.translate(cq.Vector(*at))


def rf_plugs():
    """12-23: the eight right-angle plugs of the RF jumpers as {name: (m, u, h)}: m the end face of the jack each one sits on,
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
    """12-23: points along an RF cable of RF_CABLES (jumpers "J1".."J4", pigtails "A", "B"), about every step mm, as an array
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


# ================================================================ head (nods)
def box_tray():
    """H1: the electronics box without its lid. Same outside as the simulated box.
    12-02 night: printed seats for every loose part (no tape): WAGO pockets with crush ribs, ribs + a cable-tie channel
    for the buck, ADXL345 standoffs (nuts from under the floor), a lug for the TMC2209 hold-down finger, rest blocks
    for the SP16T shelf; the CM4 carrier 6 mm further to -x (angled plugs at both ends).
    12-23: the shelf is lowered straight down onto four rest blocks (no lips, no sliding), the two pigtail ends lie on the
    floor in two slotted walls (attenuator 2 on pigtail B), pockets for the four WAGO 221-412 of the motor cable."""
    outer = B(-BX, BX, -BY, BY, Z_BOT, Z_RIM, rz=6.0, rbot=4.5)   # 12-02 exterior: bottom edges R4.5 (was 3)
    inner = B(-BX + WALL_T, BX - WALL_T, -BY + WALL_T, BY - WALL_T, FLOOR, Z_RIM + 1.0, rz=3.5)
    s = D(outer, inner)
    add, cut, post_add, post_cut = [], [], [], []
    # lid screw bosses in the four corners (M3 nylon screw from the lid, nut slid in from the side)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * LID_SX, sy * LID_SY
            add.append(C(LID_BOSS_R, (cx, cy, Z_RIM - 15.0), (cx, cy, Z_RIM)))
            # 12-02: 45 deg cone that starts in the corner (touching both walls) and grows to the boss: no floating tip
            ax, ay = sx * (BX - WALL_T - 1.5), sy * (BY - WALL_T - 1.5)
            far = math.hypot(cx - ax, cy - ay) + LID_BOSS_R
            add.append(K(1.5, far, (ax, ay, Z_RIM - 15.0 - (far - 1.5)), (ax, ay, Z_RIM - 15.0)).intersect(
                B(-BX + WALL_T - 0.5, BX - WALL_T + 0.5, -BY + WALL_T - 0.5, BY - WALL_T + 0.5, FLOOR, Z_RIM)).intersect(
                B(cx - 12.0 if sx > 0 else cx - LID_BOSS_R, cx + LID_BOSS_R if sx > 0 else cx + 12.0,
                  cy - 12.0 if sy > 0 else cy - LID_BOSS_R, cy + LID_BOSS_R if sy > 0 else cy + 12.0, FLOOR, Z_RIM)))
            cut.append(C(1.7, (cx, cy, Z_RIM - 13.0), (cx, cy, Z_RIM + 0.1)))
            cut.append(B(cx - 6.5 if sx > 0 else cx - 3.3, cx + 3.3 if sx > 0 else cx + 6.5,
                         cy - 2.85, cy + 2.85, Z_RIM - 9.2, Z_RIM - 6.4))     # nut slot opens toward the inside (12-12: the
            # closed end 3.3 mm past the axis, was 2.85: a nut is 3.18 mm from its centre to a corner)
    # right wall: pad around the pivot, 4 x M3 for the D-shaft hub (nuts inside), on a 34 mm circle
    add.append(C(21.0, (0, BY - WALL_T - 3.0, ZP), (0, BY - WALL_T + 0.1, ZP)))
    for a in (45, 135, 225, 315):
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 6.0, z), (x, BY + 0.1, z)))
        cut.append(hexnut(x, BY - WALL_T - 3.0 - 0.01, z, "y", 2.6))
    # left wall: 3 x M3 for the trunnion flange (countersunk from outside, nuts inside) and the wire hole
    cut.append(C(6.25, (0, -BY - 0.1, ZP), (0, -BY + WALL_T + 0.1, ZP)))
    for a in (90, 210, 330):
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY - 0.1, z), (x, -BY + WALL_T + 0.1, z)))
    # seats of the SP16T shelf: a rest block near each corner with a 45 deg support to the wall, and short ledges beside the
    # +x blocks (12-03: the long ledges of 12-02 met the trunnion flange nuts on the left wall). 12-15 (GC-08): the blocks
    # are solid. 12-23: blocks at the -x end too, in place of the ledges and lips there. One of those ledges stood over the
    # carrier screw at (-35.5, -70.5), so that no driver could reach it
    yl = -BY + WALL_T                                    # left wall inside face
    yr = BY - WALL_T                                     # right wall inside face (the pad stands 3 mm out of it)
    add.append(B(17.0, SH_X[1], yl - 0.01, yl + 3.0, SH_Z0 - 2.0, SH_Z0))
    add.append(YZ([(yl - 0.01, SH_Z0 - 2.0), (yl + 3.0, SH_Z0 - 2.0), (yl - 0.01, SH_Z0 - 5.0)], 17.0, SH_X[1]))
    add.append(B(17.0, SH_X[1], yr - 6.0, yr + 0.01, SH_Z0 - 2.0, SH_Z0))
    add.append(YZ([(yr + 0.01, SH_Z0 - 2.0), (yr - 6.0, SH_Z0 - 2.0), (yr + 0.01, SH_Z0 - 8.0)], 17.0, SH_X[1]))
    for (xa, xb) in SHELF_BLK:
        for (wall, sgn) in ((yl, 1.0), (yr, -1.0)):
            d = (8.0 if xa > 0 else 6.0) if sgn > 0 else 10.0
            ya, yb = (wall - 0.01, wall + d) if sgn > 0 else (wall - d, wall + 0.01)
            add.append(B(xa, xb, ya, yb, SH_Z0 - 5.0, SH_Z0))
            add.append(YZ([(wall, SH_Z0 - 4.99), (wall + sgn * d, SH_Z0 - 4.99), (wall, SH_Z0 - 5.0 - d)], xa, xb))
            # 12-23: ridge at the end of the shelf, so that it cannot creep along x (0.3 mm of play, 45 deg lead-in)
            e, o = (SH_X[1], 1.0) if xa > 0 else (SH_X[0], -1.0)          # end of the plate, direction out of it
            face, back = (xb, max(xb, e + 1.6)) if o > 0 else (xa, e - SHELF_STOP - 1.1)
            over = abs(back - face)
            ya, yb = (wall - 0.01, wall + 6.0) if sgn > 0 else (wall - 6.0, wall + 0.01)
            add.append(XZ([(face - o * 0.01, SH_Z0 - over - 0.01), (back, SH_Z0), (back, SH_Z1 - 0.2), (e + o * (SHELF_STOP + 0.6), SH_Z1 - 0.2),
                           (e + o * SHELF_STOP, SH_Z1 - 0.8), (e + o * SHELF_STOP, SH_Z0 - 0.01), (face - o * 0.01, SH_Z0 - 0.01)], ya, yb))
            # 12-19: 0.6 mm pockets in the rest blocks under the tips of the shelf's spring tongues (12-23: right wall only; the
            # tongues at the left wall reach past their blocks)
            if sgn < 0:
                ty0, ty1 = SHELF_SPRINGS[2][2]
                tx = (xa - 0.5, SH_X[1] + SHELF_STOP - 0.01) if o > 0 else (SH_X[0] - SHELF_STOP + 0.01, xb + 0.5)
                cut.append(B(tx[0], tx[1], ty0 - 0.35, ty1 + 0.35, SH_Z0 - 0.6, SH_Z0 + 0.01))
    # carrier (CM4-IO-BASE-A) standoffs, Pi 4 pattern 58 x 49, board 9 mm above the floor, M2.5 self-tapping
    for (x, y) in CARRIER_HOLES:
        add.append(C(3.0, (x, y, FLOOR - 0.1), (x, y, FLOOR + 9.0)))
        cut.append(C(1.05, (x, y, FLOOR + 2.0), (x, y, FLOOR + 9.1)))
    # Pico H (upside down, pins up) standoffs: holes 11.4 x 47 mm, M2 self-tapping. 12-02 night: 6 mm (was 4), so that
    # the micro-USB plug under the board (USB end at y 5) clears the floor
    for x in (42.8, 54.2):
        for y in (7.0, 54.0):
            add.append(C(2.4, (x, y, FLOOR - 0.1), (x, y, FLOOR + PICO_SO)))
            cut.append(C(0.8, (x, y, FLOOR + 1.0), (x, y, FLOOR + PICO_SO + 0.1)))
    # 12-03: the micro-USB socket (about 7.5 x 5.5 x 2.7 mm, under the upside-down board between the two holes at the USB
    # end) needs 0.6 mm of each standoff top there (1.0 mm wall left round the M2 hole)
    post_cut.append(B(44.6, 52.4, 3.4, 9.8, FLOOR + PICO_SO - 3.0, FLOOR + PICO_SO + 0.2))
    # TMC2209 cradle (module upside down: printed side with the trimmer down, pins up)
    cx0, cx1, cy0, cy1 = TMC_SEAT
    add.append(B(cx0 - 1.6, cx1 + 1.6, cy0 - 1.6, cy1 + 1.6, FLOOR - 0.1, FLOOR + 11.0))
    cut.append(B(cx0, cx1, cy0, cy1, FLOOR + 10.0, FLOOR + 11.1))                 # PCB seat
    # 12-16: no heat sink (the one in the bag is about 15 x 14.5 x 13 mm, wider than the old pocket, and 0.28 A warms the
    # chip by well under 0.1 W). The trimmer sits at the EN/VM end next to the edge and the header pins are soldered under
    # both rows (seller photo), so the board rests only on two ribs across its middle, clear of both. Both ends and the
    # space under the rows are open through the floor; the trimmer is turned from below (Vref). No side air slots.
    xm, ym = (cx0 + cx1) / 2.0, (cy0 + cy1) / 2.0
    ribs = [(xm + a, xm + b) for (a, b) in TMC_RIBS]
    for (a, b) in ((cx0, ribs[0][0]), (ribs[0][1], ribs[1][0]), (ribs[1][1], cx1)):
        cut.append(B(a, b, cy0, cy1, Z_BOT - 0.1, FLOOR + 10.1))
    for (a, b) in ribs:                                                            # ribs 2.5 mm lower under the pin rows
        cut.append(B(a - 0.1, b + 0.1, cy0, ym - TMC_RIB_HALF, FLOOR + 7.5, FLOOR + 10.1))
        cut.append(B(a - 0.1, b + 0.1, ym + TMC_RIB_HALF, cy1, FLOOR + 7.5, FLOOR + 10.1))
    # 12-02 night: lug at the -x end for the hold-down finger (H20): a channel keeps the finger straight, plastic
    # M3 x 10 into a nut slid in from -y
    lx0, ly = TMC_LUG
    add.append(B(lx0, cx0 - 1.5, ly - 4.0, ly + 4.5, FLOOR - 0.1, FLOOR + 11.6))
    cut.append(B(lx0 - 0.1, cx0 - 1.4, ly - 3.1, ly + 3.1, FLOOR + 10.6, FLOOR + 11.7))   # finger channel 1 mm deep
    cut.append(C(1.7, (lx0 + 3.5, ly, FLOOR + 11.7), (lx0 + 3.5, ly, FLOOR + 1.0)))
    cut.append(B(lx0 + 3.5 - 2.85, lx0 + 3.5 + 2.85, ly - 4.1, ly + 3.3, FLOOR + 5.0, FLOOR + 7.8))   # nut flats on the walls
    # 12-02 night: ADXL345 (GY-291) on two 2 mm standoffs at its holes, plastic M3 x 6 through the board into nuts
    # pressed into hex pockets under the floor (x arrow of the board toward the room)
    for (hx, hy) in ADXL_HOLES:
        add.append(C(3.0, (hx, hy, FLOOR - 0.1), (hx, hy, FLOOR + ADXL_SO)))
        cut.append(C(1.7, (hx, hy, Z_BOT - 0.1), (hx, hy, FLOOR + ADXL_SO + 0.1)))
        cut.append(hexnut(hx, hy, Z_BOT - 0.01, "z", 2.5))
    # 12-02 night: WAGO 221-415 pockets (press fit with crush ribs on the short ends, levers up), open on the entry side
    # with a 1 mm lip in front of the entries
    for (x0, y0, sgn) in WAGO_POS.values():
        x1, y1 = x0 + WAGO_W, y0 + WAGO_D
        ya, yb = (y0 - 1.2, y1 + 0.5) if sgn > 0 else (y0 - 0.5, y1 + 1.2)
        add.append(B(x0 - 1.4, x1 + 1.4, ya, yb, FLOOR - 0.1, FLOOR + 4.5))
        cut.append(B(x0, x1, y0 - (1.0 if sgn < 0 else 0.0), y1 + (1.0 if sgn > 0 else 0.0), FLOOR, FLOOR + 4.6))
        if sgn > 0:
            post_add.append(B(x0 - 0.01, x1 + 0.01, y1, y1 + 0.5, FLOOR - 0.1, FLOOR + 1.0))
        else:
            post_add.append(B(x0 - 0.01, x1 + 0.01, y0 - 0.5, y0, FLOOR - 0.1, FLOOR + 1.0))
        for yy in (y0 + 5.0, y1 - 5.0):                                    # ribs 0.2 mm into the pocket on both ends
            post_add.append(C(0.6, (x0 - 0.4, yy, FLOOR), (x0 - 0.4, yy, FLOOR + 4.5)))
            post_add.append(C(0.6, (x1 + 0.4, yy, FLOOR), (x1 + 0.4, yy, FLOOR + 4.5)))
    # 12-03: buck on two 3 mm pads under its ear slots; plastic M3 x 10 (N10) through the slots into nuts pressed into the
    # pads from under the floor (the pocket stops 0.6 mm under the pad top)
    for sx in (-1, 1):
        x = BUCK_C[0] + sx * BUCK[4] / 2.0
        add.append(C(4.2, (x, BUCK_C[1], FLOOR - 0.1), (x, BUCK_C[1], FLOOR + BUCK_PAD)))
        cut.append(C(1.7, (x, BUCK_C[1], Z_BOT - 0.1), (x, BUCK_C[1], FLOOR + BUCK_PAD + 0.1)))
        cut.append(hexnut(x, BUCK_C[1], Z_BOT - 0.01, "z", WALL_T + BUCK_PAD - 0.6))
    # 12-03: under the carrier, a 1.6 mm pocket for the AX210 + MHF4 plugs and a post under the tail of the M.2 adapter
    ax0, ax1, ay0, ay1, adp = AX_POCKET
    cut.append(B(ax0, ax1, ay0, ay1, FLOOR - adp, FLOOR + 0.1))
    mx0, mx1, my0, my1, mtop = M2_POST
    post_add.append(B(mx0, mx1, my0, my1, FLOOR - 0.01, FLOOR + mtop))
    # 12-23: the two pigtail ends on the floor (see PIG_A, PIG_B): the trough in the floor first, then the slotted walls
    (axb, hzb, jyb), (trr, spans) = PIG_B, PIG_TROUGH
    for (ya, yb) in spans:
        cut.append(C(trr, (axb, ya, FLOOR + hzb), (axb, yb, FLOOR + hzb)).intersect(B(-BX, 0.0, -BY, BY, Z_BOT, FLOOR + 0.02)))
    for (ax_, hz_, jy_), (xa, xb, top) in ((PIG_A, PIG_WALL_A), (PIG_B, PIG_WALL_B)):
        y1 = jy_ + PIG_THREAD                                                      # the flange lies on this face
        post_add.append(D(B(xa, xb, y1 - PIG_WALL, y1, FLOOR - 0.1, FLOOR + top),
                          C(PIG_SLOT, (ax_, y1 - 9.0, FLOOR + hz_), (ax_, y1 + 9.0, FLOOR + hz_)),
                          B(ax_ - PIG_SLOT, ax_ + PIG_SLOT, y1 - 9.0, y1 + 9.0, FLOOR + hz_, FLOOR + 20.0)))
    rx0, rx1, ry0, ry1, rtop = PIG_RIB
    post_add.append(B(rx0, rx1, ry0, ry1, FLOOR - 0.1, FLOOR + rtop))
    ax0_, ay0_ = WAGO_POS["A"][0], WAGO_POS["A"][1]
    cut.append(B(ax0_ - 2.0, WAGO_A_CUT, ay0_ - 1.3, ay0_ - 0.01, FLOOR, FLOOR + 5.0))
    # 12-23: two pockets for the stacked WAGO 221-412 of the motor cable. The connectors go in from above, two over each
    # other; the ends of the side walls turn in by 0.9 mm in front of them, so that they cannot slide out along x
    mw, md, mh = MWAGO
    for i, x0 in enumerate(MWAGO_X):
        x1, y0, y1 = x0 + md, MWAGO_Y0, MWAGO_Y0 + mw
        post_add.append(B(x0 - 1.2, x1 + 1.2, y0 - 1.2, y0, FLOOR - 0.1, FLOOR + MWAGO_H))                # beside the buck
        post_add.append(B(x0 - 1.2, x1 + 1.2, y1, yr + 0.01, FLOOR - 0.1, FLOOR + MWAGO_H))               # up to the box wall
        if i:
            post_add.append(B(x0 - 1.2, x0, y0 - 1.2, yr + 0.01, FLOOR - 0.1, FLOOR + MWAGO_H))           # back wall
        for (ya, yb) in ((y0 - 0.01, y0 + 0.9), (y1 - 0.9, y1 + 0.01)):
            post_add.append(B(x1, x1 + 1.2, ya, yb, FLOOR - 0.1, FLOOR + MWAGO_H))
        for xx in (x0 + 4.0, x1 - 4.0):                                             # crush ribs, 0.2 mm into the pocket
            for yy in (y0 - 0.4, y1 + 0.4):
                post_add.append(C(0.6, (xx, yy, FLOOR), (xx, yy, FLOOR + MWAGO_H)))
    # vents: bottom under the CM4, back wall low
    for k in range(6):
        y = -62.0 + 6.0 * k
        cut.append(B(-25.0, 11.0, y - 1.25, y + 1.25, Z_BOT - 1, FLOOR + 0.1))
    for k in range(8):
        y = -52.5 + 15.0 * k
        cut.append(B(-BX - 1, -BX + WALL_T + 0.1, y - 1.5, y + 1.5, -140.0, -126.0))
        # 12-12: exhaust slots high on the same wall. With the cover on, the holes of the lid no longer lead outside, and
        # every other vent was low; warm air now leaves under the lid (heat of the CM4, AX210 and buck: about 5-8 W)
        cut.append(B(-BX - 1, -BX + WALL_T + 0.1, y - 1.5, y + 1.5, VENT_HI[0], VENT_HI[1]))
    s = U(s, *add)
    s = D(s, *cut)
    s = U(s, *post_add)
    s = D(s, *post_cut)
    # 12-02 exterior: emblem on the front face (the side that looks into the room): two rings and a dot, engraved 0.8 mm
    try:
        e = []
        for r0, r1 in ((14.0, 16.0), (7.0, 8.5)):
            e.append(D(C(r1, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)), C(r0, (BX - 1.0, 0, ZP), (BX + 0.7, 0, ZP))))
        e.append(C(3.0, (BX - 0.8, 0, ZP), (BX + 0.5, 0, ZP)))
        s = D(s, *e)
    except Exception:
        pass
    return s


VENT_HI = (-106.0, -96.0)                   # 12-12: z range of the exhaust slots (4.1 mm of wall left under the rim)
TMC_SEAT = (39.45, 60.55, 57.95, 74.05)     # PCB seat of the TMC2209 cradle
TMC_RIBS = ((-4.0, -2.8), (2.8, 4.0))       # 12-16: x of the two ribs under the TMC2209, from the seat centre
TMC_RIB_HALF = 4.6                          # 12-16: the ribs touch the board within this of the seat centre in y (pin rows at 6.35)
TMC_LUG = (30.5, 67.5)                      # x0 of the lug, y of the hold-down finger (12-16: 1.5 mm toward the EN row,
                                            # away from the extra pin at the VM corner)
# 12-23, read on two straight photos of the bought MKS TMC2209 V2.0 (its 2.54 mm pin grid as the scale): the board is about
# 19.7 x 14.9 mm, the trimmer reaches 3.4 mm in from the short edge, and two single pins stand on the chip side in the
# column of VM and EN, three and four steps from the motor row
TMC_SINGLE = ((41.11, 67.27), (41.11, 69.81))
TMC_SPACER_TOP = 14.1                       # top of the pin spacers over the floor: ribs 10.0 + board 1.6 + spacer 2.5


def tmc_finger():
    """H20: clamp of the TMC2209 on the lug beside its seat; one plastic M3 x 10 into the lug nut.
    12-23: the photos of the bought driver (MKS TMC2209 V2.0) show two single pins with their spacer at the VM/EN edge, where
    the old finger came down, and small capacitors all along the DIR edge, where its end pressed. The clamp now rests on the
    plastic spacers of the pins only: on the spacer of the two single pins (they stand in a notch) and on the inner 0.6 mm of
    the EN row beside the free pins MS1 .. NC. It leaves the plugs, the chip and the capacitors alone. A heel at the far end
    and 0.6 mm of air under the screw let it follow a board of 1.2 .. 2.0 mm (1.6 mm by design)."""
    lx0, ly = TMC_LUG
    xs = lx0 + 3.5                                  # the screw
    z0 = FLOOR + 10.6                               # floor of the lug channel
    zc, zt = FLOOR + TMC_SPACER_TOP, FLOOR + TMC_SPACER_TOP + 2.5
    zh = FLOOR + 14.6                               # under the screw head (as deep as before, so the screw fills the nut)
    x1 = TMC_SEAT[0] - 1.5
    (px, pa), (_, pb) = TMC_SINGLE
    en = pb + 2.54                                  # y of the EN row
    s = U(B(lx0, lx0 + 1.2, ly - 3.0, ly + 3.0, z0, zc),                                     # heel
          B(lx0, x1, ly - 3.0, ly + 3.0, z0 + 0.6, zc),                                      # in the channel
          B(lx0 - 0.6, x1 + 0.3, ly - 4.5, ly + 4.5, FLOOR + 12.2, zt),                      # over the lug
          XY([(x1, pa - 4.8), (47.0, pa - 4.8), (47.0, pa - 0.7), (49.0, en - 3.75), (px + 13.54, en - 3.75),
              (px + 13.54, en - 0.65), (px + 1.54, en - 0.65), (px + 1.54, en - 1.7), (x1, en - 1.7)], zc, zt))
    head = C(3.2, (xs, ly, zh), (xs, ly, zt + 0.1))
    # printed on its flat top, the head recess closes over two layers bridged crosswise before the round hole starts
    slot = C(3.2, (xs, ly, zh - 0.2), (xs, ly, zh + 0.1)).intersect(B(xs - 1.7, xs + 1.7, ly - 4.0, ly + 4.0, zh - 0.3, zh + 0.2))
    return D(s, B(px - 0.65, px + 0.65, pa - 0.65, en, zc - 0.1, zt + 0.1),                  # notch for the two single pins
             C(1.7, (xs, ly, z0 - 0.1), (xs, ly, zt + 0.1)), head, slot,
             B(xs - 1.7, xs + 1.7, ly - 1.7, ly + 1.7, zh - 0.4, zh))


def box_lid(press=True):
    """H2: lid; carries the column, the two rails, the three posts and the bundle hole.
    12-02 night: post feet held by plastic flat-head screws from under the lid (countersunk, nothing hangs down), rail
    tenons, and two pairs of guides underneath that take the Wilkinson splitters (slid in from the front before the lid
    goes on). 12-19 night: two crush points per rail press each board onto the jaw of its groove; the 0.45 mm bump at
    the open end is gone (it only makes the board lift at its end; press=False keeps it for the clearance sweeps).
    12-23: they are pillars beside the jaw (SPLIT_GAP), because the board turned out to be 0.65 mm thin."""
    s = B(-BX, BX, -BY, BY, Z_RIM, Z_TOP, rz=6.0, rtop=2.0)        # 12-02 exterior: top edge R2
    add, cut = [], [C(6.15, (0, 0, Z_RIM - 1), (0, 0, Z_TOP + 1))]               # column tenon
    for y0, y1 in RAILS:
        cut.append(B(RAIL_TEN[0] - 0.15, RAIL_TEN[1] + 0.15, y0 - 0.15, y1 + 0.15, Z_RIM - 1, Z_TOP + 1))
    cut.append(B(-48.5, -41.5, -14.5, -8.0, Z_RIM - 1, Z_TOP + 1))              # cable bundle
    for sx in (-1, 1):
        for sy in (-1, 1):
            cut.append(C(1.7, (sx * LID_SX, sy * LID_SY, Z_RIM - 1), (sx * LID_SX, sy * LID_SY, Z_TOP + 1)))
    for a in (90, 210, 330):                                                     # column sleeve, 38 mm circle
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_RIM - 1), (x, y, Z_TOP + 1)))
    for y in (-24.0, 1.5):                                                       # rail buttress
        cut.append(C(1.7, (-45.0, y, Z_RIM - 1), (-45.0, y, Z_TOP + 1)))
    for i in range(len(POST_PTS)):                                               # post feet (flat head from below)
        fx, fy = post_screws(i)[0]
        cut.append(csink(fx, fy, Z_RIM, down=False, depth=LID_T + 0.2))
    for (x, y) in soffit_pins():                                                 # 12-12: pins of the soffit strips (H22), blind
        if press:                                                                # 12-19: triangle, inradius SOF_TRI: the pin
            ro = 2.0 * SOF_TRI                                                   # presses on its 3 faces (was a r 1.4 hole)
            tri = [(x + ro * math.cos(math.radians(a)), y + ro * math.sin(math.radians(a))) for a in (0.0, 120.0, 240.0)]
            cut.append(XY(tri, Z_TOP - 2.0, Z_TOP + 1))
        else:
            cut.append(C(SOF_PIN[2] + 0.2, (x, y, Z_TOP - 2.0), (x, y, Z_TOP + 1)))
    # splitter guides: walls along x hanging under the lid, a 2.2 mm groove at the board plane. 12-03: W2 5 mm toward -x,
    # grooves 0.9 mm deeper than the board edge, the stop 0.6 mm and the bump 1.05 mm past the nominal board ends
    # 12-15 (GC-07): the lid is printed upside down, so the jaw under each groove hung 1.9 mm in mid-air. A 45 deg fillet
    # fills the groove corner between the web and the jaw over the side-play zone (SPLIT_FILLET = SPLIT_SIDE); the jaw
    # still carries 1.0 mm of board edge and the groove is still 2.2 mm high there. A board wider than its drawing rides
    # up the two fillets: it fits up to +1.2 mm (was +1.8)
    ridges = []
    for (ya, yb), (sx0, sx1) in zip(SPLIT_Y, SPLIT_XS):
        e, st, fl = SPLIT_SIDE, SPLIT_STOP, SPLIT_FILLET
        zj = SPLIT_Z - SPLIT_G                                                   # top of the jaw
        for (r0, r1, g0, g1, web, sgn) in ((ya - e - 1.6, ya + 1.0, ya - e, ya + 1.1, ya - e, 1.0),
                                           (yb - 1.0, yb + e + 1.6, yb - 1.1, yb + e, yb + e, -1.0)):
            rail = B(sx0 - st - 1.0, sx1 + 1.5, r0, r1, SPLIT_Z - SPLIT_G - 1.6, Z_RIM + 0.01)
            rail = D(rail, B(sx0 - st, sx1 + 1.6, g0, g1, SPLIT_Z - SPLIT_G, SPLIT_Z + SPLIT_G))
            rail = U(rail, YZ([(web - sgn * 0.01, zj - 0.01), (web + sgn * fl, zj - 0.01), (web + sgn * fl, zj),
                               (web, zj + fl), (web - sgn * 0.01, zj + fl)], sx0 - st, sx1 + 1.5))
            if not press:                                                        # 12-19: the crush points hold the board; the
                rail = U(rail, B(sx1 + 0.45, sx1 + 1.5, g0 - 0.01, g1 + 0.01, SPLIT_Z - SPLIT_G - 0.01,   # end bump would
                                 SPLIT_Z - SPLIT_G + 0.45))                      # make the board lift 0.45 mm at its end
            add.append(rail)
            # 12-23: two pillars on the inner face of the rail, from the lid down to SPLIT_GAP over the jaw plane (on the layer
            # grid). They stand beside the jaw, not over it, so in the upside-down print nothing hangs over their tips; they
            # reach the board wherever it lies in its 0.9 mm side play; 45 deg ends, the board slides in along x
            zt_, zr1 = zj + (SPLIT_GAP if press else SPLIT_T + 0.01), SPLIT_Z + SPLIT_G
            fl_, o0, o1 = SPLIT_PIL
            ye, hl, hw = (ya if sgn > 0 else yb), fl_ / 2.0, fl_ / 2.0 + zr1 - zt_
            ya_, yb_ = sorted((ye + sgn * o0, ye + sgn * o1))
            yc_, yd_ = sorted((ye + sgn * 0.9, ye + sgn * o1))
            for xc in (sx0 + 12.0, sx1 - 12.0):
                ridges += [XZ([(xc - hw, zr1 + 0.01), (xc - hl, zt_), (xc + hl, zt_), (xc + hw, zr1 + 0.01)], ya_, yb_),
                           B(xc - hw, xc + hw, yc_, yd_, zr1, Z_RIM + 0.01)]
    # 12-03: pillars hold the SP16T shelf down (12-19: 0.1 mm over the plate, on the layer grid; spring tongues of the shelf
    # press up on them). 12-23: four, one near each corner; the two at the -x end replace the lips of the box
    for (x, y) in SHELF_PINS:
        add.append(C(LID_PIN_R, (x, y, SH_Z1 + LID_PIN_GAP), (x, y, Z_RIM + 0.01)))
    if press:                                                                    # 12-19: crush ribs for the column tenon
        ridges += col_ribs(6.15, Z_RIM, Z_TOP - 0.5)                             # (after the cuts: they stand in the hole)
    s = U(s, *add)
    s = D(s, *cut)
    return U(s, *ridges) if ridges else s


def sp16t_bridge(press=True):
    """H3: shelf for the SP16T Core Board (60 x 100). 12-12: plate z -118.0..-116.0 (1.5 mm higher, open over the CM4
    heat sink between the ribs). 12-03: the board 2.6 mm above the plate on 4 corner posts and 2 ribs (the SMA jacks hang
    2.4 mm under the board, their legs and the through-hole pins less), held by 4 corner clips with a 0.3 mm snap edge
    (12-15: with a 45 deg lead-in, 0.2 mm over the board). The plate is open under the adapter nuts of the short edges,
    under the common jack and behind the back edge; big windows let the CM4 breathe.
    12-23: lowered straight down onto four rest blocks of the box; ridges on the blocks keep it in place along x, the side
    walls along y, and the four lid pillars hold it down (12-03: no shelf screws). It used to slide under two lips; with the
    real lengths of the plugs only 3.5 mm of play is left between the front wall and the back wall, all chains counted."""
    z0, z1 = SH_Z0, SH_Z1
    yl, yr = -BY + WALL_T, BY - WALL_T
    xb0, xb1 = SP_X
    s = B(SH_X[0], SH_X[1], yl + 0.3, yr - 3.3, z0, z1, rz=2.0)
    cut = [B(xb0 + 8.0, xb1 - 15.0, -40.0, 40.0, z0 - 1, z1 + 1, rz=3.0),        # air window between the ribs
           B(xb0 + 8.0, xb1 - 15.0, -52.0, -38.0, z0 - 1, z1 + 1),               # 12-12: joined to the nut opening over the CM4 heat sink
           B(xb1 - 11.0, 21.0, -44.0, -8.0, z0 - 1, z1 + 1, rz=2.0),             # 12-23: second window over the heat sink (the board and
                                                                                 # its first window moved off its +x part)
           B(SH_X[0] - 1, xb0 + 0.5, -45.0, 45.0, z0 - 1, z1 + 1),               # behind the back edge (8 jacks)
           B(xb1 - 0.5, SH_X[1] + 1, -5.5, 5.5, z0 - 1, z1 + 1),                  # under the common jack and the attenuator's nut
           B(-9.5, 9.5, yl - 1.0, yl + 5.0, z0 - 1, z1 + 1),                      # wires at the trunnion
           B(25.0, SH_X[1] + 1, -38.0, -17.0, z0 - 1, z1 + 1),                    # RJ45 while the shelf is lowered
           B(25.4, SH_X[1] + 1, -55.0, -37.0, z0 - 1, z1 + 1)]                    # 12-23: USB-A too (x 29.7 in the maker's STEP)
    for sy in (-1, 1):                                                           # adapter nuts and back discs on the short edges
        ya, yb = sorted((sy * (SP_Y - 0.5), sy * (SP_Y + SMA_ADP_BACK[1] + 0.8)))
        cut.append(B(SH_NUTS[0], SH_NUTS[1], ya, yb, z0 - 1, z1 + 1, rz=2.0))
    if press:
        # 12-19: spring tongues (slots 0.8 mm) with bumps on top under the lid pillars. A tongue bends down (into a 0.6 mm
        # pocket of the rest block, or past the block) and pushes the plate onto the blocks: the shelf cannot lift. 12-23: one
        # near each corner (at the -x end there were two across the edge, under the lips)
        for (_, (x0, x1), (y0, y1), root) in SHELF_SPRINGS:
            if root == "y0":                                                     # inside the plate: slots on three sides
                cut += [B(x0 - 0.8, x0, y0, y1 + 0.8, z0 - 1, z1 + 1), B(x1, x1 + 0.8, y0, y1 + 0.8, z0 - 1, z1 + 1),
                        B(x0 - 0.8, x1 + 0.8, y1, y1 + 0.8, z0 - 1, z1 + 1)]
            else:                                                                # open at the edge of the plate
                xa, xb = (x0, x1 + 1) if root == "x0" else (x0 - 1, x1)
                cut += [B(xa, xb, y0 - 0.8, y0, z0 - 1, z1 + 1), B(xa, xb, y1, y1 + 0.8, z0 - 1, z1 + 1)]
    else:
        for (x, y) in SHELF_PINS:
            cut.append(C(1.7, (x, y, z0 - 1), (x, y, z1 + 1)))
    s = D(s, *cut)
    add = []
    if press:
        for (x, y) in SHELF_PINS:                                                # bumps under the pillars (1 layer)
            add.append(B(x - 1.5, x + 1.5, y - 1.5, y + 1.5, z1 - 0.01, z1 + SHELF_BUMP))
    zb = SP_Z0                                                                   # board underside
    for (xa, xb) in ((xb0, xb0 + 5.2), (xb1 - 5.2, xb1)):                        # corner posts
        for sy in (-1, 1):
            ya, yb = sorted((sy * (SP_Y - 4.5), sy * SP_Y))
            add.append(B(xa, xb, ya, yb, z1 - 0.01, zb))
    for (xa, xb) in ((xb0 + 5.5, xb0 + 7.5), (xb1 - 15.0, xb1 - 13.0)):          # ribs under the middle of the board
        add.append(B(xa, xb, -42.0, 42.0, z1 - 0.01, zb))
    if press:                                                                    # 12-19: 1-layer pads on the corner posts lift
        for cx in (xb0 + 1.2, xb1 - 1.2):                                        # the board to the snap edges (CLIP_GAP)
            for sy in (-1, 1):
                add.append(C(0.9, (cx, sy * (SP_Y - 1.2), zb - 0.01), (cx, sy * (SP_Y - 1.2), zb + BOARD_PAD)))
    zt = zb + 1.6                                                                # board top

    def clip(xa, xb, ya, yb, lip):
        """Clip wall from the plate to 0.7 mm over the board top, with a 0.3 mm snap edge toward the board.
        12-15 (MECH-03): the underside of the edge is 0.2 mm over the board (was 0.05: no gap left after the layer
        rounding) and its top is cut at 45 deg, so that the board finds its way in when it is pressed down."""
        w = B(xa, xb, ya, yb, z1 - 0.01, zt + 0.7)
        dx, dy = lip
        za, zb_, zc = zt + CLIP_GAP, zt + 0.7 - abs(dx + dy), zt + 0.7          # underside, start of the lead-in, top
        if dx:
            f = xb if dx > 0 else xa                                             # wall face that looks at the board
            e = XZ([(f - dx / 30.0, za), (f + dx, za), (f + dx, zb_), (f, zc), (f - dx / 30.0, zc)], ya, yb)
        else:
            f = yb if dy > 0 else ya
            e = YZ([(f - dy / 30.0, za), (f + dy, za), (f + dy, zb_), (f, zc), (f - dy / 30.0, zc)], xa, xb)
        return U(w, e)
    for sy in (-1, 1):
        y_in, y_out = sorted((sy * (SP_Y + 0.2), sy * (SP_Y + 2.2)))
        y_a, y_b = sorted((sy * (SP_Y - 4.5), sy * (SP_Y + 2.2)))
        add.append(clip(xb0 - 2.2, xb0 - 0.2, y_a, y_b, (0.3, 0.0)))             # back edge
        add.append(clip(xb0 - 2.2, xb0 + 5.2, y_in, y_out, (0.0, -0.3 * sy)))    # short edge, back corner
        add.append(clip(xb1 + 0.2, xb1 + 2.2, y_a, y_b, (-0.3, 0.0)))            # front edge
        add.append(clip(xb1 - 5.2, xb1 + 2.2, y_in, y_out, (0.0, -0.3 * sy)))    # short edge, front corner
    return U(s, *add)


def about_axis(shape, deg):
    """Turn a shape about the nod axis (y through x 0, z ZP) so that a feature built at angle 0 (+x) lands at angle deg
    (0 = +x, 90 = up, in the x-z plane seen with x to the right)."""
    return shape.rotate(cq.Vector(0, 0, ZP), cq.Vector(0, 1, ZP), -deg)


def sector(a0, a1, y0, y1, r=40.0):
    """Pie slice about the nod axis from angle a0 to a1 (deg, a1 > a0), y0..y1: used to cut rings to an arc."""
    n = max(2, int(math.ceil((a1 - a0) / 4.0)))
    pts = [(0.0, ZP)] + [(r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), ZP + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
                         for i in range(n + 1)]
    return XZ(pts, y0, y1)


def hub_right():
    """H4: D-shaft hub on the right wall; 4 x M3 x 12 into the nuts of the wall pad; two M3 set screws.
    12-19: S2 on the flat is an M3 x 12 (the M3 x 10 ended exactly on the flat: 0 mm to spare, so it could not clamp and
    the D could turn about +-4.5 deg in its 0.1 mm gaps); S2b, an M3 x 10 from the front a little low (HUB_S2B_DEG),
    presses on the round part, so that the two together push the shaft into the back of the hole.
    12-19 evening: a key rib for the drum ring H23 (KEY_DEG) and two through holes for M5 x 8 ball plungers (PLUNGER_*):
    set from the back before the hub goes on the box, their balls press the tower wall, so the head is pushed toward -y
    and the output shaft and the gearbox body rest against the wall without axial play."""
    s = U(C(20.0, (0, BY, ZP), (0, BY + 4.0, ZP)), C(13.0, (0, BY + 4.0, ZP), (0, HUB_FACE, ZP)),
          about_axis(B(12.8, KEY_R, BY + 4.0 - 0.01, HUB_FACE, ZP - KEY_W / 2.0, ZP + KEY_W / 2.0), KEY_DEG))
    cut = []
    for a in PLUNGER_DEG:                                                        # M5 ball plungers, self-threading (4.3 mm)
        x, z = PLUNGER_R * math.cos(math.radians(a)), ZP + PLUNGER_R * math.sin(math.radians(a))
        cut.append(C(PLUNGER_HOLE, (x, BY - 0.1, z), (x, HUB_FACE + 0.1, z)))
        cut.append(K(PLUNGER_HOLE + 0.4, PLUNGER_HOLE, (x, BY - 0.01, z), (x, BY + 0.4, z)))     # lead-in at the back
    for a in (45, 135, 225, 315):
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, BY - 0.1, z), (x, BY + 4.1, z)))
    # D hole: 8.2 mm round with the flat 3.1 mm above the axis (shaft D8 with 7 mm across the flat), 9.3 mm deep
    dh = D(C(4.1, (0, HUB_FACE + 0.1, ZP), (0, HUB_FACE - 9.3, ZP)),
           B(-5, 5, HUB_FACE - 9.4, HUB_FACE + 0.2, ZP + 3.1, ZP + 5))
    cut.append(dh)
    ys = (BY + 4.0 + HUB_FACE) / 2.0
    cut.append(C(1.3, (0, ys, ZP + 2.5), (0, ys, ZP + 13.1)))                    # S2: M3 x 12 set screw, self-tapping (2.6 mm)
    a = math.radians(HUB_S2B_DEG)                                                # S2b: M3 x 10, self-tapping (2.6 mm)
    cut.append(C(1.3, (3.5 * math.cos(a), ys, ZP + 3.5 * math.sin(a)), (13.1 * math.cos(a), ys, ZP + 13.1 * math.sin(a))))
    return D(s, *cut)


def drum():
    """H23 (12-19 evening): drum ring of the bias cord, slid onto the hub boss after S1 is tight and before the head goes
    into the towers. A C ring (DRUM_ARC) keyed on the rib of the hub; loose pockets over three S1 pan heads; the cord
    groove (floor r GROOVE_R, 45 deg roof on the +y side) ends at a block whose slit takes the cord, and the stopper knot
    of the cord sits on the 112 deg face of the block in the opening. The cord pull presses the ring onto the boss and the
    key, so it cannot rattle; along y it stays between the hub flange (0.1 mm) and the tower wall (0.9 mm)."""
    r0, r1 = DRUM_R
    y0, y1 = DRUM_Y
    a0, a1 = DRUM_ARC
    prof = [(r0, y0), (r1, y0), (r1, GROOVE_Y[0]), (GROOVE_R, GROOVE_Y[0]), (GROOVE_R, GROOVE_Y[1]),
            (r1, GROOVE_Y[1] + (r1 - GROOVE_R)), (r1, y1), (r0, y1)]
    ring = cq.Workplane("XY").polyline(prof).close().revolve(360.0, (0, 0, 0), (0, 1, 0)).val().translate(cq.Vector(0, 0, ZP))
    full = D(C(r1, (0, y0, ZP), (0, y1, ZP)), C(r0, (0, y0 - 1.0, ZP), (0, y1 + 1.0, ZP)))
    s = U(ring.intersect(sector(a0 + DRUM_END, a1, y0 - 1.0, y1 + 1.0)), full.intersect(sector(a0, a0 + DRUM_END + 0.01, y0 - 1.0, y1 + 1.0)))
    cut = [about_axis(B(r0 - 0.3, KEY_R + 0.25, y0 - 0.1, y1 + 0.1, ZP - KEY_W / 2.0 - 0.15, ZP + KEY_W / 2.0 + 0.15), KEY_DEG)]
    for a in (135, 225, 315):
        x, z = 17.0 * math.cos(math.radians(a)), ZP + 17.0 * math.sin(math.radians(a))
        cut.append(C(S1_POCKET_R, (x, y0 - 0.1, z), (x, S1_POCKET_Y, z)))
    slit = D(C(r1 + 1.0, (0, SLIT[1], ZP), (0, SLIT[2], ZP)), C(SLIT[0], (0, SLIT[1] - 0.1, ZP), (0, SLIT[2] + 0.1, ZP)))
    cut.append(slit.intersect(sector(a0 - 2.0, a0 + DRUM_END + 0.5, SLIT[1] - 0.1, SLIT[2] + 0.1)))
    return D(s, *cut)


def cord_path(deg=0.0):
    """Centre line of the bias cord at nod deg (design values): list of (name, points). On the drum from the end block to
    the tangent point at 180 deg (world), straight down to pulley 1, a quarter round it, along -x to pulley 2, a quarter
    round it, along -y to the near hook of the spring. Used by check_part_geometry.py and weight_torque_tipover.py."""
    out = []
    a_knot = DRUM_ARC[0] - deg                                                  # world angle of the knot face
    n = 24
    arc = [(CORD_R * math.cos(math.radians(a_knot + (180.0 - a_knot) * i / n)), CORD_Y,
            ZP + CORD_R * math.sin(math.radians(a_knot + (180.0 - a_knot) * i / n))) for i in range(n + 1)]
    out.append(("drum", arc))
    out.append(("drop", [(-CORD_R, CORD_Y, ZP), (-CORD_R, PUL_Y, PUL1[2])]))
    q1 = [(PUL1[0] + PUL_R * math.cos(math.radians(-90.0 * i / 8)), PUL_Y, PUL1[2] + PUL_R * math.sin(math.radians(-90.0 * i / 8)))
          for i in range(9)]
    out.append(("pulley 1", q1))
    out.append(("run -x", [(PUL1[0], PUL_Y, CORD_Z), (PUL2[0], PUL_Y, CORD_Z)]))
    q2 = [(PUL2[0] + PUL_R * math.cos(math.radians(90.0 + 90.0 * i / 8)), PUL2[1] + PUL_R * math.sin(math.radians(90.0 + 90.0 * i / 8)),
           CORD_Z) for i in range(9)]
    out.append(("pulley 2", q2))
    out.append(("run -y", [(SPRING_X, PUL2[1], CORD_Z), (SPRING_X, spring_hook_y(deg), CORD_Z)]))
    return out


def spring_stretch(deg):
    """Extension of the spring beyond its free length at nod deg (mm): zero at -NOD_MAX (the cord is tied so that the
    spring just starts to pull there), CORD_R x angle above it."""
    return CORD_R * math.radians(deg + NOD_MAX)


def spring_hook_y(deg):
    """y of the near hook of the spring (the cord end) at nod deg, with the far hook on the first anchor hole."""
    return ANCHOR_Y[0] + SPRING[2] + spring_stretch(deg)


def gap_gauge():
    """T1 (tool, 12-19 evening): a GAUGE_T (0.8 mm) strip that stands between the hub face and the tower wall at x -11..-5 while S2
    and S2b are tightened (assembly guide F8), with a handle above the tower top. Clear of the ball plungers and the S2
    head. Not part of the receiver: kept out of all_world()."""
    strip = B(-11.0, -5.0, HUB_FACE, HUB_FACE + GAUGE_T, ZP + 1.0, TOWER_R_TOP + 6.0)
    handle = B(-20.0, 4.0, HUB_FACE - 2.0, HUB_FACE + GAUGE_T, TOWER_R_TOP + 6.0 - 0.01, TOWER_R_TOP + 20.0, rz=0.0)
    s = U(strip, handle)
    try:                                                                         # mark it, so that it is not taken for scrap
        s = D(s, text(f"{GAUGE_T:.1f}", 6.0, 0.6, (-8.0, HUB_FACE - 2.0 + 0.5, TOWER_R_TOP + 13.0), plane="XZ"))
    except Exception:
        pass
    return s


def trunnion_left():
    """H5: hollow trunnion on the left wall: the 6 wires (15 V, GND, motor x 4) pass inside it."""
    s = U(C(19.0, (0, -BY, ZP), (0, -BY - 3.0, ZP)), C(9.0, (0, -BY - 3.0, ZP), (0, TRUN_END, ZP)))
    cut = [C(6.25, (0, -BY + 0.1, ZP), (0, TRUN_END - 0.1, ZP))]
    for a in (90, 210, 330):                                                     # M3 countersunk, nuts inside the box
        x, z = 15.0 * math.cos(math.radians(a)), ZP + 15.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, -BY + 0.1, z), (x, -BY - 3.1, z)))
        cut.append(K(1.7, 3.2, (x, -BY - 1.5, z), (x, -BY - 3.05, z)))
    # wire slot at the bottom, inside the bearing (wires leave downward into the tower groove). It turns with the head:
    # +-WIRE_SLOT deg still overlaps the fixed groove (+-29 deg at the bearing) by 44 deg at +-40 deg, so the 6 wires
    # are not caught between the slot edge and the groove wall (check_part_geometry.py, part A). Toward the outer end it narrows to
    # +-WIRE_SLOT_TOP in 8 steps (about 48 deg overhang when printed flange down). 12-02 test: Bambu Studio reports a
    # 100-110 deg flat roof as a floating cantilever, not a 90 deg one or this narrowing slot.
    r_out = 10.5                                                                # past the 9 mm shaft over the whole angle

    def sector(half, y0, y1):
        pts = [(0.0, 0.0)] + [(r_out * math.sin(math.radians(a)), -r_out * math.cos(math.radians(a)))
                              for a in (-half + half * i / 11.0 for i in range(23))]
        return XZ([(p[0], ZP + p[1]) for p in pts], min(y0, y1), max(y0, y1))
    ya, yb, yc = WIRE_SLOT_Y
    cut.append(sector(WIRE_SLOT, ya, yb))
    for k in range(8):
        cut.append(sector(WIRE_SLOT + (WIRE_SLOT_TOP - WIRE_SLOT) * (k + 1) / 8.0,
                          yb + (yc - yb) * k / 8.0, yb + (yc - yb) * (k + 1) / 8.0))
    # groove for the clip
    # 12-02 night: inner core longer (it cut the shaft in 3). 12-15 (GC-10): the groove starts at CLIP_GROOVE[0] = -91.2
    # (was -91.3): printed flange down in 0.2 mm layers it came out 1.6 mm wide, the same as the clip H6; now 1.8 mm
    cut.append(D(C(9.5, (0, CLIP_GROOVE[0], ZP), (0, CLIP_GROOVE[1], ZP)),
                 C(8.0, (0, CLIP_GROOVE[0] + 0.1, ZP), (0, CLIP_GROOVE[1] - 0.1, ZP))))
    return D(s, *cut)


def trunnion_clip():
    """H6: C clip that keeps the trunnion in the left tower."""
    s = D(C(13.0, (0, -91.35, ZP), (0, -92.95, ZP)), C(8.1, (0, -91.0, ZP), (0, -93.3, ZP)))
    return D(s, B(-6.75, 6.75, -94, -90, ZP - 14, ZP))                            # opening (snaps over the 16 mm groove)


def column():
    """H7: column r 9 (unchanged), tenons into the centre strip (r 8) and the lid (r 6), slot for the centre fin.
    12-02 night: the fin slot goes down to -28.3 with a 1.5 mm pocket on the film side (+x), and a plastic M3 x 20
    crosses the column and the fin at z -24 (under the film, which ends at -17.5)."""
    s = U(C(COL_R, (0, 0, Z_TOP), (0, 0, PLATE_Z0)),
          C(8.0, (0, 0, PLATE_Z0), (0, 0, PLATE_Z1)),
          C(6.0, (0, 0, Z_TOP - 8.0), (0, 0, Z_TOP)))
    cut = [B(-1.05, 1.05, -7.15, 7.15, CFIN_TAIL - 0.3, PLATE_Z1 + 0.1),         # lower half of the centre fin
           B(1.0, 1.05 + RELIEF[2], -5.0, 5.0, -18.5, PLATE_Z1 + 0.1),           # film-side pocket (film 9 x 35 on +x)
           C(1.6, (-7, 0, Z_TOP - 5.5), (7, 0, Z_TOP - 5.5)),                    # cross pin below the lid
           C(1.7, (-10, 0, CPIN_Z), (10, 0, CPIN_Z)),                            # centre-fin pin
           B(-10, -8.5, -3.5, 3.5, CPIN_Z - 3.5, CPIN_Z + 3.5), B(8.5, 10, -3.5, 3.5, CPIN_Z - 3.5, CPIN_Z + 3.5)]  # flats
    return D(s, *cut)


def rails():
    """H8: two cable rails 8 x 1.5 (12-02 night: x -48..-40), from the lid through the lower plate and the centre strip to the upper plate.
    12-02 night: 6 mm tenons at both ends; the shoulders sit on the lid and 0.2 mm under the upper plate (caught, no glue)."""
    out = []
    for y0, y1 in RAILS:
        out.append(U(B(RAIL_X[0], RAIL_X[1], y0, y1, Z_TOP, RAIL_TOP),
                     B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, Z_RIM, Z_TOP + 0.01),
                     B(RAIL_TEN[0], RAIL_TEN[1], y0, y1, RAIL_TOP - 0.01, UP_Z1)))
    return out


def _fin_local(lower=False):
    """A ring fin before it is placed: radial plate r 52..67, 1.8 thick, along the element axis (local z) from FIN_TAIL
    to +20. Notches mark the film corners (film 9 x 35, centred). 12-02 night: outer ear (stop on the plate top),
    10 mm longer tail with the tangential lock hole. The hole leans the other way in the lower fins (H10b)."""
    s = U(B(FIN_R0, FIN_R1, -FIN_T / 2, FIN_T / 2, FIN_TAIL, FIN_Z),
          B(EAR_U[0] - 0.01, EAR_U[1], -FIN_T / 2, FIN_T / 2, EAR_W0, EAR_W1))
    cut = [B(r - 0.4, r + 0.4, -2, 2, FIN_Z - 0.8, FIN_Z + 1) for r in (55.5, 64.5)]
    cut += [B(FIN_R1 - 0.8, FIN_R1 + 1, -2, 2, z - 0.4, z + 0.4) for z in (-17.5, 17.5)]
    dz = -1.0 if lower else 1.0                   # local direction of the world tangent: (0, 1, dz) / sqrt 2
    d = 4.0 / math.sqrt(2.0)
    for du in (0.0, 0.4, 0.8, 1.2):              # 12-03: slot 1.2 mm long toward +u (the peg travels on an arc of r 62)
        cut.append(C(LOCK_R, (LOCK_U + du, -d, LOCK_W - dz * d), (LOCK_U + du, d, LOCK_W + dz * d)))
    if lower:                                     # mark: corner notch at the tail end, outer edge
        cut.append(B(FIN_R1 - 2.0, FIN_R1 + 1, -2, 2, FIN_TAIL - 1, FIN_TAIL + 2.0))
    return D(s, *cut)


def place_ring(shape, k):
    """Lean a shape built along +x about its radial (x) axis so that its local z leans +-45 deg toward the
    tangent (as ring_antenna_nec2 elem_slant_deg), lift it to its tier and turn it to element k."""
    v = shape.rotate(cq.Vector(0, 0, 0), cq.Vector(1, 0, 0), -slant(k))
    v = v.translate(cq.Vector(0, 0, tier_z(k)))
    return v.rotate(cq.Vector(0, 0, 0), cq.Vector(0, 0, 1), 22.5 * k)


def _fin_slot(k):
    """Slanted slot of fin k through its plate (0.15 mm clearance on every side) + a 1.5 mm pocket on the film side.
    The film is on the face of the fin that looks up: -t on the upper fins (+45 deg), +t on the lower fins (-45 deg);
    the twist-ring tabs come from the other face."""
    a = B(FIN_R0 - 0.15, FIN_R1 + 0.15, -FIN_T / 2 - 0.15, FIN_T / 2 + 0.15, -FIN_Z - 20, FIN_Z + 10)
    if k % 2 == 0:
        b = B(RELIEF[0], RELIEF[1], -FIN_T / 2 - 0.15 - RELIEF[2], -FIN_T / 2 - 0.1, -FIN_Z - 20, FIN_Z + 10)
    else:
        b = B(RELIEF[0], RELIEF[1], FIN_T / 2 + 0.1, FIN_T / 2 + 0.15 + RELIEF[2], -FIN_Z - 20, FIN_Z + 10)
    return place_ring(U(a, b), k)


def _slot_ribs(ks, z0, z1):
    """12-19: two ribs in each fin slot on the tab-side face (away from the film pocket), near the inner and the outer
    edge of the fin, reaching SLOT_RIB into the 0.15 mm gap: the fin is pressed onto the film-side wall and cannot
    rattle in its slot. Cut to the plate thickness."""
    out = []
    slab = C(PLATE_R + 1.0, (0, 0, z0), (0, 0, z1))
    for k in ks:
        sg = 1.0 if k % 2 == 0 else -1.0             # film on -t (upper fins) / +t (lower fins): ribs on the other face
        t0 = sg * (FIN_T / 2 + 0.15 - SLOT_RIB)
        t1 = sg * (FIN_T / 2 + 0.15 + 0.3)
        for (u0, u1) in ((FIN_R0 + 0.6, FIN_R0 + 2.6), (FIN_R1 - 2.6, FIN_R1 - 0.6)):
            out.append(place_ring(B(u0, u1, min(t0, t1), max(t0, t1), -FIN_Z - 20, FIN_Z + 10), k).intersect(slab))
    return out


def _common_holes(z0, z1, tenon=False):
    cut = [B(-48.5, -41.5, -14.5, -8.0, z0 - 1, z1 + 1)]                              # cable bundle
    for y0, y1 in RAILS:
        if tenon:
            cut.append(B(RAIL_TEN[0] - 0.15, RAIL_TEN[1] + 0.15, y0 - 0.15, y1 + 0.15, z0 - 1, z1 + 1))
        else:
            cut.append(B(RAIL_X[0] - 0.15, RAIL_X[1] + 0.15, y0 - 0.15, y1 + 0.15, z0 - 1, z1 + 1))
    return cut


def _bosses(tier, z_plate_bottom):
    """3 bosses under a ring plate down to its twist ring; nut slot open outward, plastic M3 x 10 from below."""
    add, cut = [], []
    zr = RING_TOP[tier]
    for a in BOSS_A[tier]:
        b = C(BOSS_R, (BOSS_RAD, 0, z_plate_bottom + 0.01), (BOSS_RAD, 0, zr))
        h = C(1.7, (BOSS_RAD, 0, zr - 0.1), (BOSS_RAD, 0, zr + 10.5))
        n = B(BOSS_RAD - 3.3, BOSS_RAD + BOSS_R + 0.1, -2.85, 2.85, zr + 2.4, zr + 5.2)
        add.append(rotz(b, a))
        cut += [rotz(h, a), rotz(n, a)]
    return add, cut


def upper_plate(press=True):
    """H9: upper ring plate r 70, z 36..39: slanted slots for the 8 upper fins (even k, +45 deg) with film-side relief,
    bundle hole, rail tenon slots, post screws (countersunk from the top), 3 bosses for the twist ring.
    Printed upside down (top face on the bed: smooth for the cables)."""
    s = C(PLATE_R, (0, 0, UP_Z0), (0, 0, UP_Z1))
    add, cut = _bosses(1, UP_Z0)
    s = U(s, *add)
    cut += _common_holes(UP_Z0, UP_Z1, tenon=True) + [_fin_slot(k) for k in range(0, 16, 2)]
    for i in range(len(POST_PTS)):
        tx, ty = post_screws(i)[2]
        cut.append(csink(tx, ty, UP_Z1, down=True, depth=4.0))
    s = D(s, *cut)
    return U(s, *_slot_ribs(range(0, 16, 2), UP_Z0, UP_Z1)) if press else s


def lower_plate(press=True):
    """H16: lower ring plate r 70, z -44..-41: slanted slots for the 8 lower fins (odd k, -45 deg) with film-side relief;
    the column passes its centre; it rests on the post shoulders and is screwed to them (countersunk from the top);
    3 bosses for the twist ring. Printed upside down."""
    s = C(PLATE_R, (0, 0, LO_Z0), (0, 0, LO_Z1))
    add, cut = _bosses(-1, LO_Z0)
    s = U(s, *add)
    cut += _common_holes(LO_Z0, LO_Z1) + [_fin_slot(k) for k in range(1, 16, 2)]
    cut.append(C(COL_R + 0.2, (0, 0, LO_Z0 - 1), (0, 0, LO_Z1 + 1)))
    for i in range(len(POST_PTS)):
        b = post_box(i, "up", 0.15)
        cut.append(B(b[0], b[1], b[2], b[3], LO_Z0 - 1, LO_Z1 + 1))
        sx, sy = post_screws(i)[1]
        cut.append(csink(sx, sy, LO_Z1, down=True, depth=4.0))
    s = D(s, *cut)
    return U(s, *_slot_ribs(range(1, 16, 2), LO_Z0, LO_Z1)) if press else s


def lock_ring(tier, opened=False, crush=True):
    """H17 (upper, tier 1) / H18 (lower, tier -1): twist ring under a ring plate. Each of its 8 tabs carries a diamond
    peg that enters the tangential hole of a fin tail when the ring is turned by TWIST (upper: clockwise seen from above,
    lower: counter-clockwise). Its 3 screw holes are arc slots: the plastic M3 x 10 (from below into the plate bosses)
    hold the ring loosely while the fins go in, then the ring is turned and the screws are tightened. The pegs stop the
    fin both ways along its slanted axis; the ear on the plate top sets its height. opened=True: before the turn.
    12-19: crush=True (as printed): the root of each peg is PEG_DZ high (the hole is r 1.5), so it presses 0.2 mm into
    the top and the bottom of the fin hole and the fin cannot move along its axis (it could lift 0.57 mm). The tip keeps
    PEG_D and a PEG_LEAD taper joins them. crush=False gives the old peg for the clearance sweep of the twist."""
    zt = RING_TOP[tier]
    s = D(C(RING_R[1], (0, 0, zt - RING_T), (0, 0, zt)), C(RING_R[0], (0, 0, zt - RING_T - 1), (0, 0, zt + 1)))
    ks = range(0, 16, 2) if tier > 0 else range(1, 16, 2)
    sg = 1.0 if tier > 0 else -1.0                  # tab on the +y side (upper) / -y side (lower) of the fin, k = 0 frame
    tz = tier * TIER_DZ
    a = math.radians(45.0)
    th = FIN_T / 2.0 / math.cos(a)                  # half width of the fin's horizontal section (1.273)
    zh = tz + LOCK_W * math.cos(a)                  # height of the fin hole

    def yface(z):                                   # tab face, parallel to the fin, TAB_GAP (horizontal) away from it
        return sg * (z - tz) + sg * (th + TAB_GAP)
    z0, z1 = zt - 0.01, zh + 1.5
    yf0, yf1 = yface(z0), yface(z1)
    yfar = yf1 + sg * TAB_W
    tab = YZ([(yf0, z0), (yfar, z0), (yfar, z1), (yf1, z1)], LOCK_U - 3.0, LOCK_U + 3.0)
    yp = yface(zh)
    q = [(LOCK_U - PEG_D, zh), (LOCK_U, zh - PEG_D), (LOCK_U + PEG_D, zh), (LOCK_U, zh + PEG_D)]
    if crush:
        ln = PEG_L + 0.3

        def dia(y, hz):
            return [cq.Vector(LOCK_U - PEG_D, y, zh), cq.Vector(LOCK_U, y, zh - hz), cq.Vector(LOCK_U + PEG_D, y, zh),
                    cq.Vector(LOCK_U, y, zh + hz)]
        w0, w1, w2 = (cq.Wire.makePolygon(dia(y, hz), close=True) for y, hz in ((0.0, PEG_DZ), (ln - PEG_LEAD, PEG_DZ), (ln, PEG_D)))
        peg = U(cq.Solid.makeLoft([w0, w1], True), cq.Solid.makeLoft([w1, w2], True))  # along +y from y = 0
    else:
        peg = cq.Workplane("XZ").polyline(q).close().extrude(-PEG_L - 0.3).val()   # along +y from y = 0
    if sg > 0:
        peg = peg.mirror("XZ").translate(cq.Vector(0, yp + 0.3, 0))           # toward -y from the tab face
    else:
        peg = peg.translate(cq.Vector(0, yp - 0.3, 0))                         # toward +y
    unit = U(tab, peg)
    s = U(s, *[rotz(unit, 22.5 * k) for k in ks])
    cut = []
    for ang in BOSS_A[tier]:                        # arc slots from the opened to the locked screw position
        for i in range(9):
            a1 = ang - sg * TWIST * i / 8.0
            cut.append(rotz(C(1.7, (BOSS_RAD, 0, zt - RING_T - 1), (BOSS_RAD, 0, zt + 1)), a1))
    s = D(s, *cut)
    if opened:
        s = rotz(s, sg * TWIST)
    return s


def centre_strip(press=True):
    """H15: centre strip z -4..-1 (where the old ring plate was): holds the centre fin on the column top; the
    reference cable runs on it along the spine to the bundle. 12-19: 3 crush ribs in the r 8.15 hole (column r 8)."""
    x0, x1, y0, y1 = STRIP
    s = B(x0, x1, y0, y1, PLATE_Z0, PLATE_Z1, rz=4.0)
    cut = [C(8.15, (0, 0, PLATE_Z0 - 1), (0, 0, PLATE_Z1 + 1)),
           B(-1.05, 1.05, -7.15, 7.15, PLATE_Z0 - 1, PLATE_Z1 + 1)] + _common_holes(PLATE_Z0, PLATE_Z1)
    s = D(s, *cut)
    return U(s, *col_ribs(8.15, PLATE_Z0 + 0.5, PLATE_Z1)) if press else s


def col_ribs(r_hole, z0, z1, rr=0.6):
    """12-19: three vertical crush ribs (0, 120, 240 deg) that reach COL_RIB into a column hole of radius r_hole."""
    rc = r_hole - COL_RIB + rr
    return [C(rr, (rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a)), z0),
              (rc * math.cos(math.radians(a)), rc * math.sin(math.radians(a)), z1)) for a in (0.0, 120.0, 240.0)]


def fin(k, lower=None):
    """H10: fin k (0..15 leaning ring fins on their tiers, 16 = upright centre fin in the y-z plane).
    12-02 night: the centre fin is 8 mm longer at the bottom, has an ear on +y that sits on the centre strip and a
    3.4 mm hole for the pin through the column."""
    if k == 16:
        s = U(B(-FIN_T / 2, FIN_T / 2, -7.0, 7.0, CFIN_TAIL, FIN_Z),
              B(-FIN_T / 2, FIN_T / 2, 7.0 - 0.01, 9.5, PLATE_Z1, PLATE_Z1 + 2.5))
        cut = [B(-2, 2, y - 0.4, y + 0.4, FIN_Z - 0.8, FIN_Z + 1) for y in (-4.5, 4.5)]
        cut.append(C(1.7, (-2, 0, CPIN_Z), (2, 0, CPIN_Z)))
        return D(s, *cut)
    return place_ring(_fin_local(lower=(k % 2 == 1)), k)


def post_box(i, part, grow=0.0):
    """Sections of post i, all flush with its -x face (x0 = x - 3) so that it prints lying on that face:
    'low' 6 x 6 lid..lower plate, 'up' 4.5 x 4.5 lower..upper plate."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    w, z0, z1 = {"low": (POST_W0, Z_TOP, LO_Z0), "up": (POST_W1, LO_Z0, UP_Z0)}[part]
    return x0 - grow, x0 + w + grow, y - w / 2 - grow, y + w / 2 + grow, z0, z1


def post_screws(i):
    """Screw axes (x, y) of post i: foot (flat head from under the lid), shoulder (from the lower plate top),
    head (from the upper plate top). All plastic M3 x 10 flat head (FM-3X10) into nuts slid in from +x."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    return (x0 + 4.4, y), (x0 + 10.5, y), (x0 + 4.4, y)


def post(i):
    """H13: post i (3 posts): carries the lower plate on its shoulder (z -44) and the upper plate on its top (z 36).
    12-02 night: foot, shoulder and head blocks with nut slots; three flat-head screws instead of glue."""
    x, y = POST_PTS[i]
    x0 = x - POST_W0 / 2
    (fx, fy), (sx, sy), (tx, ty) = post_screws(i)
    s = U(B(x0, x0 + POST_W0, y - 3.0, y + 3.0, Z_TOP, LO_Z0),
          B(x0, x0 + POST_W1, y - 2.25, y + 2.25, LO_Z0 - 0.01, UP_Z0),
          B(x0, x0 + 8.0, y - 4.0, y + 4.0, Z_TOP, Z_TOP + 9.0),
          B(x0, x0 + 14.0, y - 4.0, y + 4.0, LO_Z0 - 10.0, LO_Z0),
          B(x0, x0 + 8.0, y - 4.0, y + 4.0, UP_Z0 - 9.0, UP_Z0))
    cut = [C(1.7, (fx, fy, Z_TOP - 0.1), (fx, fy, Z_TOP + 7.5)),
           B(fx - 3.3, x0 + 8.1, fy - 2.85, fy + 2.85, Z_TOP + 2.5, Z_TOP + 5.3),
           C(1.7, (sx, sy, LO_Z0 + 0.1), (sx, sy, LO_Z0 - 7.5)),
           B(sx - 3.3, x0 + 14.1, sy - 2.85, sy + 2.85, LO_Z0 - 5.3, LO_Z0 - 2.5),
           C(1.7, (tx, ty, UP_Z0 + 0.1), (tx, ty, UP_Z0 - 7.5)),
           B(tx - 3.3, x0 + 8.1, ty - 2.85, ty + 2.85, UP_Z0 - 5.3, UP_Z0 - 2.5)]
    return D(s, *cut)


def column_sleeve():
    """H11: removable stiffener over the foot of the column, z -88.9..-70 only (keeps 15 mm and more from the films)."""
    s = U(K(18.0, 12.0, (0, 0, Z_TOP), (0, 0, -70.0)), C(23.0, (0, 0, Z_TOP), (0, 0, Z_TOP + 2.5)))
    cut = [C(COL_R + 0.2, (0, 0, Z_TOP - 1), (0, 0, -69))]
    for a in (90, 210, 330):
        x, y = 19.0 * math.cos(math.radians(a)), 19.0 * math.sin(math.radians(a))
        cut.append(C(1.7, (x, y, Z_TOP - 1), (x, y, Z_TOP + 3.5)))
        cut.append(C(3.6, (x, y, Z_TOP + 2.5), (x, y, Z_TOP + 12)))               # room for the screw heads (12-12: 7.2 mm, pan heads up to 6 mm)
    return D(s, *cut)


def rail_buttress():
    """H12: removable stiffener at the foot of the rails, z -88.9..-70; the bundle stays free between the rails."""
    side = lambda y0, y1: XZ([(-54.0, Z_TOP), (-36.0, Z_TOP), (-39.0, -70.0), (-51.0, -70.0)], y0, y1)  # noqa: E731
    s = U(side(-20.25, -17.4), side(-5.1, -2.25),
          XZ([(-54.0, Z_TOP), (-50.2, Z_TOP), (-50.2, -70.0), (-51.0, -70.0)], -20.25, -2.25),
          B(-56.0, -34.0, -28.0, 5.5, Z_TOP, Z_TOP + 2.5, rz=3.0))
    cut = [B(-48.5, -41.5, -14.5, -8.0, Z_TOP - 1, Z_TOP + 4),
           B(-50.2, -39.8, -17.4, -5.1, Z_TOP - 1, -69.0)]                          # rails + bundle space
    for y in (-24.0, 1.5):
        cut.append(C(1.7, (-45.0, y, Z_TOP - 1), (-45.0, y, Z_TOP + 3.5)))
    return D(s, *cut)


def _cov_limit(z_roof, lim, z0, r_big):
    """Body of revolution under the wall-rule line (a point at radius r and height z reaches r cos40 + (z - ZP) sin40
    toward the wall at nod -40; that must stay below lim) and under z_roof."""
    sn, cs = math.sin(math.radians(NOD_MAX)), math.cos(math.radians(NOD_MAX))
    zb = (lim - r_big * cs) / sn + ZP
    rb = (lim - (z_roof - ZP) * sn) / cs
    return cq.Workplane("XZ").polyline([(0, z0), (r_big, z0), (r_big, zb), (rb, z_roof), (0, z_roof)]).close() \
        .revolve(360.0, (0, 0, 0), (0, 1, 0)).val()


def _cov_skin(style, z0, z1):
    """Outer skin of the drum between z0 and z1 (before the bevel and the roof cut it), and its largest radius."""
    r_out = COV_R_IN + COV_WALL
    if style == "round":
        return C(r_out, (0, 0, z0), (0, 0, z1)), r_out
    if style == "rib":
        r0, n, m, pts = COV_R_IN + COV_WALL - COV_RIB_H / 2.0, COV_RIBS, 10, []
        for i in range(n * m):
            a = 2.0 * math.pi * i / (n * m)
            r = r0 + COV_RIB_H * 0.5 * (1.0 + math.cos(n * a))
            pts.append((r * math.cos(a), r * math.sin(a)))
        return XY(pts, z0, z1), r0 + COV_RIB_H
    raise ValueError(style)


def cover_wells():
    """Axes (x, y) of the four wells of the cover = the four lid screws N1."""
    return [(sx * LID_SX, sy * LID_SY) for sx in (-1, 1) for sy in (-1, 1)]


def head_cover(style=None):
    """H21: head cover. One thin shell, printed upside down (roof on the bed, no supports): roof with the ring emblem,
    top bevel that follows the wall-bracket line, ribbed drum, and below the belt line a skirt that flares out to the
    outline of the box (12-12). It slides on from above (no part of it is inside r 72.5), stands on the lid only (never
    on the antenna frame) and is held by the four lid screws N1 through the bosses in its corners. The two soffit strips
    (H22) sit in the 1.2 mm reliefs of its foot."""
    style = style or COV_STYLE
    lim = abs(WALL_X) - COV_WALL_GAP
    z_roof, z0, t = COV_ROOF_IN + COV_ROOF, Z_TOP, COV_WALL
    zs = z0 + COV_SK_H                                     # top of the skirt = belt line where the ribs start
    r_top = COV_R_IN + COV_WALL + COV_RIB_H / 2.0          # cone radius there = the rib tips
    skin, r_max = _cov_skin(style, zs - 1.0, z_roof + 5.0)
    drum = skin.intersect(_cov_limit(z_roof, lim, zs - 1.0, r_max + 10.0))
    skirt = B(-COV_SK_X, COV_SK_X, -COV_SK_Y, COV_SK_Y, z0, zs, rz=COV_SK_R).intersect(
        K(r_top + COV_SK_H, r_top, (0, 0, z0), (0, 0, zs)))
    # inside of the skirt: the outline moved in by the wall, except the corner bosses and the lip under the eaves
    ri = r_top - t * math.sqrt(2.0)
    xi = COV_SK_X - t
    lip = XZ([(-(COV_LIP_X - 1.0), z0 - 1.0), (COV_LIP_X - 1.0, z0 - 1.0), (xi, z0 + xi - COV_LIP_X), (xi, zs + 2.0),
              (-xi, zs + 2.0), (-xi, z0 + xi - COV_LIP_X)], -COV_SK_Y, COV_SK_Y)
    room = B(-xi, xi, -(COV_SK_Y - t), COV_SK_Y - t, z0 - 1.0, zs + 1.0, rz=COV_SK_R - t).intersect(
        K(ri + COV_SK_H + 1.0, ri - 1.0, (0, 0, z0 - 1.0), (0, 0, zs + 1.0))).intersect(lip)
    room = D(room, *[C(COV_BOSS_R, (x, y, z0 - 2.0), (x, y, zs + 2.0)) for (x, y) in cover_wells()])
    hole = C(COV_R_IN, (0, 0, z0 - 2.0), (0, 0, z_roof + 5.0))
    cut = [hole.intersect(_cov_limit(COV_ROOF_IN, lim - COV_BEVEL_T, z0 - 3.0, r_max + 10.0)), room]
    for (x, y) in cover_wells():
        cut += [C(1.7, (x, y, z0 - 1.0), (x, y, z0 + COV_SEAT + 0.01)),
                K(1.7, 3.2, (x, y, z0 + COV_SEAT), (x, y, z0 + COV_SEAT + 1.5)),       # 45 deg seat, prints without support
                C(COV_WELL_R, (x, y, z0 + COV_SEAT + 1.5), (x, y, zs + 1.0))]          # well, open to the top
    for sgn in (1.0, -1.0):                                # reliefs for the soffit strips (front, back)
        rel = C(SOF_R + 0.2, (0, 0, z0 - 0.1), (0, 0, z0 + SOF_T + 0.2)).intersect(
            B(SOF_X - 0.3, SOF_R + 1.0, -SOF_R, SOF_R, z0 - 1.0, z0 + SOF_T + 1.0))
        cut.append(rel if sgn > 0 else rotz(rel, 180.0))
    (ra0, ra1), (rb0, rb1), rd, dep = COV_EMB              # emblem engraved in the roof (first layers of the print)
    zt = z_roof
    cut += [D(C(ra1, (0, 0, zt - dep), (0, 0, zt + 1.0)), C(ra0, (0, 0, zt - dep - 1.0), (0, 0, zt + 2.0))),
            D(C(rb1, (0, 0, zt - dep), (0, 0, zt + 1.0)), C(rb0, (0, 0, zt - dep - 1.0), (0, 0, zt + 2.0))),
            C(rd, (0, 0, zt - dep), (0, 0, zt + 1.0))]
    return D(U(drum, skirt), *cut)


def soffit_pins():
    """Axes (x, y) of the four blind holes in the lid top that take the pins of the two soffit strips."""
    px, py = SOF_PIN[0], SOF_PIN[1]
    return [(sx * px, sy * py) for sx in (1, -1) for sy in (1, -1)]


def cover_soffit(side=1):
    """H22 (x 2: front side = 1, back side = -1, the same part turned round): soffit strip. A 1 mm circular segment that
    lies on the lid and closes the crescent between the lid edge (x 67.5) and the inside of the cover (r 72.5). Two pins
    underneath sit in blind holes of the lid top, the arc lies in the relief under the foot of the cover. No screw, no
    glue. Laid on the lid just before the cover goes on (its centre of gravity is on the lid, so it stays there)."""
    z0 = Z_TOP
    seg = C(SOF_R, (0, 0, z0), (0, 0, z0 + SOF_T)).intersect(B(SOF_X, SOF_R + 1.0, -SOF_Y, SOF_Y, z0 - 1.0, z0 + SOF_T + 1.0))
    px, py, pr, pl = SOF_PIN
    pins = []
    for sy in (1, -1):
        pins += [C(pr, (px, sy * py, z0 - pl + 0.4), (px, sy * py, z0 + 0.01)),
                 K(pr - 0.4, pr, (px, sy * py, z0 - pl), (px, sy * py, z0 - pl + 0.4))]
    s = U(seg, *pins)
    return s if side > 0 else rotz(s, 180.0)


def gauge_height():
    """Height of the highest corner of a placed fin above the top of its plate (fin centre 1 mm above the plate top)."""
    b = fin(0).BoundingBox()
    return b.zmax - UP_Z1


# ================================================================ base (does not nod)
def _rr_prism(x0, x1, y0, y1, z0, z1, r):
    """Rounded rectangle in plan (radius r), from z0 to z1."""
    return B(x0, x1, y0, y1, z0, z1, rz=r)


def base_envelope(z0=None, z1=None):
    """12-02 exterior: outside of the base (tray + deck): plan = rounded rectangle R PLAN_R; the front and back
    bottom edges are cut at 45 deg (GRIP_C) so that the fingers get under the base from the front and the back."""
    z0 = PL_Z0 if z0 is None else z0
    z1 = DECK_Z1 if z1 is None else z1
    c = GRIP_C
    prof = XZ([(-(PL_X - c), PL_Z0), (PL_X - c, PL_Z0), (PL_X, PL_Z0 + c), (PL_X, z1 + 5.0), (-PL_X, z1 + 5.0),
               (-PL_X, PL_Z0 + c)], PL_Y0 - 1.0, PL_Y1 + 1.0)
    plan = _rr_prism(-PL_X, PL_X, PL_Y0, PL_Y1, z0, z1, PLAN_R)
    return plan.intersect(prof)


def _tray_cavity():
    """Inside of the tray: the envelope moved in by the wall (PL_WALL) and the floor (PL_FLOOR)."""
    t, f, c = PL_WALL, PL_FLOOR, GRIP_C
    zf = PL_Z0 + f
    xf = PL_X - c - t * math.sqrt(2.0) + f           # where the inside of the chamfer meets the floor
    zw = PL_Z0 + c + t * (math.sqrt(2.0) - 1.0)      # where it meets the inside of the side wall
    xi = PL_X - t
    prof = XZ([(-xf, zf), (xf, zf), (xi, zw), (xi, DECK_Z0 + 2.0), (-xi, DECK_Z0 + 2.0), (-xi, zw)], PL_Y0, PL_Y1)
    plan = _rr_prism(-xi, xi, PL_Y0 + t, PL_Y1 - t, zf, DECK_Z0 + 1.0, PLAN_R - t)
    return plan.intersect(prof)


def marker_holder(y):
    """Holder for one AR marker card (28 x 28 mm, ArUco 4x4 18 mm) on the front face: a lip around the sides and the
    bottom with an open top; the card drops in from above and is held by the lip (no glue). Two small bumps at the top."""
    x0 = PL_X - 0.01
    zc = MARK_Z
    h = MARK_CARD / 2.0
    frame = B(x0, PL_X + 1.8, y - h - 1.0, y + h + 1.0, zc - h - 1.5, zc + h + 0.5)
    slot = B(PL_X - 0.1, PL_X + 0.6, y - h - 0.25, y + h + 0.25, zc - h - 0.25, zc + h + 1.0)
    window = B(PL_X + 0.5, PL_X + 2.0, y - h + 1.0, y + h - 1.0, zc - h + 1.0, zc + h + 1.0)
    zb = zc - h - 1.5                               # 12-03: 45 deg under the frame, so it prints without a cantilever
    wedge = XZ([(x0 - 0.01, zb - 0.01), (PL_X + 1.81, zb - 0.01), (PL_X + 1.81, zb + 1.82)], y - h - 1.1, y + h + 1.1)
    s = D(frame, slot, window, wedge)
    # two small bumps on the back face of the slot near the top (the card is pressed against the front lip); 45 deg
    # underside so that they print without support (12-03: they hung from the front lip before)
    zb2 = zc + h - 2.0
    bumps = [XZ([(PL_X - 0.11, zb2), (PL_X + 0.3, zb2 + 0.41), (PL_X + 0.3, zb2 + 1.0), (PL_X - 0.11, zb2 + 1.0)], yy - 0.8, yy + 0.8)
             for yy in (y - h + 0.3, y + h - 0.3)]
    return U(s, *bumps)


def plinth_tray():
    """B1: base tray; battery bay under the head (inside 79.5 x 173.6 x 35 mm), front strip for wires (PD trigger),
    motor cavity at the right end. 12-02 exterior: round plan R18, chamfered grip along the front and back bottom edges,
    engraved name. 12-02 night: 4 screw-on rubber feet (nuts dropped into bosses inside), the PD trigger on two ribs
    held by one cable tie through a floor channel, a pocket for WAGO E, two holders for the AR marker cards.
    12-15 (GC-06): the battery-door opening is open to the top (no 76 mm bridge over the door)."""
    env = base_envelope(PL_Z0, DECK_Z0)
    s = D(env, _tray_cavity())
    zf = PL_Z0 + PL_FLOOR
    add, cut, post_add = [], [], []
    for sx in (-1, 1):                                                           # bay side walls
        x0 = BAY_X if sx > 0 else -BAY_X - 1.6
        add.append(B(x0, x0 + 1.6, PL_Y0 + PL_WALL, BAY_Y1, zf - 0.1, DECK_Z0))
        for y0, y1 in ((PL_Y0 + PL_WALL, -80.0), (72.0, BAY_Y1)):                # cable notches at both ends
            cut.append(B(x0 - 0.1, x0 + 1.7, y0, y1, zf + 6.0, zf + 21.0))
    add.append(B(-BAY_X - 1.6, BAY_X + 1.6, BAY_Y1, BAY_Y1 + 2.0, zf - 0.1, DECK_Z0))    # bay end wall
    for (x, y) in BOSS_PTS:                                                      # deck screw bosses, nut 6 mm below
        add.append(C(4.5, (x, y, zf - 0.1), (x, y, DECK_Z0)))
        cut.append(C(1.7, (x, y, DECK_Z0 - 12.0), (x, y, DECK_Z0 + 0.1)))
        cut.append(B(x - 3.3 if x < 0 else x - 6.0, x + 6.0 if x < 0 else x + 3.3, y - 2.85, y + 2.85,
                     DECK_Z0 - 9.0, DECK_Z0 - 6.3))
    for (x, y) in PEG_PTS:                                                       # wall-bracket peg holes
        add.append(C(7.0, (x, y, zf - 0.1), (x, y, zf + 7.0)))
        cut.append(C(4.2, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + 6.0)))
        # 12-16: slot for the 45 deg rib under the peg tip (toward -x), PEG_SLOT_C all round; the pad keeps the floor
        # at least 1.9 mm thick over it outside the boss (the slot is 2.5 mm high where it leaves the boss)
        w, e = PEG_RIB_T / 2 + PEG_SLOT_C, PEG_TIP + PEG_H + PEG_SLOT_C * math.sqrt(2.0)
        cut.append(XZ([(x - 3.0, PL_Z0 - 0.1), (x - e - 0.1, PL_Z0 - 0.1), (x - e + 6.0, PL_Z0 + 6.0), (x - 3.0, PL_Z0 + 6.0)],
                      y - w, y + w))                                             # ends at the top of the hole
        add.append(B(x - 9.0, x - 6.0, y - 2.6, y + 2.6, zf - 0.1, zf + 2.0))
    for (x, y) in FEET:                                                          # rubber feet: seat, hole, nut boss
        add.append(C(4.5, (x, y, zf - 0.1), (x, y, zf + 3.0)))
        cut.append(C(FOOT_HOLE, (x, y, PL_Z0 - 0.1), (x, y, zf + 3.1)))
        if FOOT_SEAT_D > 0:
            cut.append(C(FOOT_SEAT_R, (x, y, PL_Z0 - 0.1), (x, y, PL_Z0 + FOOT_SEAT_D)))
        cut.append(hexnut(x, y, zf + 0.6, "z", 2.5))
    # PD trigger (12-03: 11 x 28 mm board): it lies on the floor between two 4 mm walls (0.5 mm each side, it rests on
    # its pin tips, so no rib meets a pin), one cable tie over its middle through slots in the walls and a floor channel
    px0, px1, py0, py1 = PD_ROOM
    for (wx0, wx1) in ((px0 - 2.0, px0), (px1, px1 + 2.0)):
        add.append(B(wx0, wx1, py0 + 2.0, py1 - 2.0, zf - 0.1, zf + 4.0))
    cut.append(B(px0 - 2.5, px1 + 2.5, PD_TIE_Y - TIE_W / 2, PD_TIE_Y + TIE_W / 2, zf - TIE_D, zf + 4.1))
    # WAGO E (221-412) pocket, press fit, entries toward -y
    wx0, wx1, wy0, wy1 = WAGO_E
    add.append(B(wx0 - 1.4, wx1 + 1.4, wy0 - 0.5, wy1 + 1.2, zf - 0.1, zf + 4.5))
    cut.append(B(wx0, wx1, wy0 - 1.0, wy1, zf, zf + 4.6))
    post_add.append(B(wx0 - 0.01, wx1 + 0.01, wy0 - 0.5, wy0, zf - 0.1, zf + 1.0))
    for yy in (wy0 + 5.0, wy1 - 5.0):
        post_add.append(C(0.6, (wx0 - 0.4, yy, zf), (wx0 - 0.4, yy, zf + 4.5)))
        post_add.append(C(0.6, (wx1 + 0.4, yy, zf), (wx1 + 0.4, yy, zf + 4.5)))
    # battery door opening. 12-15 (GC-06): open up to the deck (was DECK_Z0 - 2.0, which left a 76.4 mm bridge strip
    # 2 mm high over the door that sags); the flat underside of the deck B2 is now the top of the opening
    cut.append(B(-38.2, 38.2, PL_Y0 - 1, PL_Y0 + PL_WALL + 0.1, zf, DECK_Z0 + 0.1))
    cut.append(B(-25.2, 25.2, TOWER_R_Y1 - 0.1, PL_Y1 + 1, zf, DECK_Z0 + 0.1))   # end wall opening, closed by B3
    cut.append(B(PL_X - PL_WALL - 0.5, PL_X + 0.5, SW_Y - SW_CUT_Y / 2, SW_Y + SW_CUT_Y / 2,
                 SW_Z - SW_CUT_Z / 2, SW_Z + SW_CUT_Z / 2))                       # power switch (rocker up = on)
    b_add, b_cut = bias_seats(zf)
    add += b_add
    cut += b_cut
    # 12-19 evening: two cable-tie points on the floor, so that no wire of the base can rattle or wander toward the bias
    # cord: the motor cable on its way from the motor to the front strip (tunnel along y), its coiled slack (along x)
    for (x, y), along in ((TIE_P4, "y"), (TIE_COIL, "x")):
        add.append(B(x - 4.5, x + 4.5, y - 4.5, y + 4.5, zf - 0.1, zf + 3.4))
        if along == "y":
            cut.append(B(x - 1.9, x + 1.9, y - 4.6, y + 4.6, zf + 0.6, zf + 2.2))
        else:
            cut.append(B(x - 4.6, x + 4.6, y - 1.9, y + 1.9, zf + 0.6, zf + 2.2))
    s = U(s, *add).intersect(env)                                                # nothing pokes out of the envelope
    s = D(s, *cut)
    s = U(s, *post_add)
    try:                                                                         # name, engraved 0.7 mm in the front face
        zt = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0
        s = D(s, text("DeteCam", 10.0, 1.2, (PL_X - 0.7, 24.75, zt), plane="YZ"))
    except Exception:
        pass
    s = U(s, *[marker_holder(y) for y in MARK_Y])
    return s


def bias_seats(zf):
    """12-19 evening: seats of the bias cord in the tray B1 (lists to add and to cut). Pulley 1 (623VV, axle along y)
    between the bay end wall and a cheek: its M3 x 12 countersunk axle goes in from the bay side (a 1 mm boss on the
    wall) and threads itself into the cheek; 4.6 mm collars touch only the inner ring. Pulley 2 (623VV, upright) on a
    post with a collar; its M3 x 10 pan head + washer goes in from above (before the deck). The anchor block takes the
    far hook of the spring on an M3 x 10 pan head + large washer, in one of three holes (ANCHOR_Y)."""
    add, cut = [], []
    x1, z1 = PUL1[0], PUL1[2]
    yb0, yb1 = PUL_Y - PUL_B / 2.0, PUL_Y + PUL_B / 2.0                          # bearing faces 84.53, 88.53
    yw = BAY_Y1 + 2.0                                                            # +y face of the bay end wall (84.0)
    ch = (x1 - 8.5, x1 + 8.5)                                                    # cheek x -35..-18
    add.append(B(ch[0], ch[1], yb1 + 0.3, PUL1_CHEEK_Y1, zf - 0.1, DECK_Z0 - 2.0))              # +y cheek
    add.append(B(ch[0], ch[1], yw - 0.01, yb1 + 0.31, zf - 0.1, z1 - PUL_D / 2.0 - 1.3))       # block under the bearing
    add.append(C(2.3, (x1, yw - 0.01, z1), (x1, yb0, z1)))                                     # collars on the inner ring
    add.append(C(2.3, (x1, yb1, z1), (x1, yb1 + 0.31, z1)))
    add.append(C(4.5, (x1, BAY_Y1 - PUL1_BOSS, z1), (x1, BAY_Y1 + 0.01, z1)))                  # boss on the bay side
    yh = BAY_Y1 - PUL1_BOSS                                                      # head face of the axle screw (81.0)
    cut.append(K(3.3, 1.7, (x1, yh - 0.01, z1), (x1, yh + 1.6, z1)))                           # countersink (as S6)
    cut.append(C(1.7, (x1, yh - 0.1, z1), (x1, yb0 + 0.1, z1)))
    cut.append(C(1.3, (x1, yb1 - 0.1, z1), (x1, yh + 13.0, z1)))                               # pilot; the screw ends at yh + 12
    x2, y2 = PUL2
    zc = CORD_Z - PUL_B / 2.0                                                    # underside of pulley 2
    add.append(U(C(PUL2_POST_R, (x2, y2, zf - 0.1), (x2, y2, zc - 0.3)),
                 K(PUL2_POST_R + 3.0, PUL2_POST_R, (x2, y2, zf - 0.1), (x2, y2, zf + 3.0)),
                 C(2.3, (x2, y2, zc - 0.31), (x2, y2, zc))))
    cut.append(C(1.3, (x2, y2, zc - 9.0), (x2, y2, zc + 0.1)))
    ya, yz = ANCHOR_Y[0] + 4.0, ANCHOR_Y[-1] - 4.0
    add.append(B(SPRING_X - 5.0, SPRING_X + 5.0, yz, ya, zf - 0.1, ANCHOR_TOP))
    for y in ANCHOR_Y:
        cut.append(C(1.3, (SPRING_X, y, ANCHOR_TOP - 11.0), (SPRING_X, y, ANCHOR_TOP + 0.1)))
    return add, cut


def bank_leaves():
    """12-19 night: the four leaves in the top of B6: (x centre, root y, post centre y, direction) for each."""
    lw, la, _ = BANK_LEAF
    out = []
    for sx in (-1, 1):
        for (yr, sgn) in ((BANK_Y0 + 3.6, 1.0), (BANK_Y0 + BANK[1] - 1.4, -1.0)):     # roots on the end bars of the top
            out.append((sx * BANK_LEAF_X, yr, yr + sgn * la, sgn))
    return out


def bank_sleeve(press=True):
    """B6: frame round the 70 x 109 x 28 mm power bank at the door end of the bay. 12-19 night: it reaches from the bay
    floor (0.2 mm over it) to the deck underside and is printed upside down (its top on the bed). The bank (about 350 g,
    the heaviest loose part) is held by springs instead of gaps (before: 7 mm over its top, so it could jump): four
    leaves in the top press a post each onto the bank top (BANK_LEAF[2] = 0.8 mm), so the bank is pressed onto the bay
    floor and the frame is pressed up against the deck by the same force (it hangs 0.2 mm over the floor). The leaves
    bend up into shallow pockets of the deck B2 (DECK_POCKET). The side walls keep 0.8 mm to the bank (it is held there
    by the friction of the press). The posts have 45 deg ends along y, so the bank still slides in and out by the door.
    press=False: the posts just touch the bank top (clearance checks)."""
    zf = PL_Z0 + PL_FLOOR
    zt = DECK_Z0                                         # top of the frame = deck underside
    w, l, h = BANK
    g = 0.8
    xb, xw = w / 2.0 + g, BAY_X - 0.3                    # bank side + gap, bay wall - gap
    y0, yb = BANK_Y0 - g, BANK_Y0 + l + g                # bank port end, far end
    yend = BAY_Y1 - 0.3
    ft = 2.0                                             # thickness of the top
    lw, la, dtop = BANK_LEAF
    zb = zf + 0.2                                        # foot of the walls
    xr = 27.6                                            # inner edge of the long bands of the top (over the bank's edge)
    parts_ = [B(xr, xw, y0, yb + 2.0, zt - ft, zt), B(-xw, -xr, y0, yb + 2.0, zt - ft, zt),    # long bands
              B(-xw, xw, y0, BANK_Y0 + 3.6, zt - ft, zt),                                    # door-end bar (leaf roots)
              B(-xw, xw, BANK_Y0 + l - 1.4, yb + 2.0, zt - ft, zt),                          # far-end bar (leaf roots)
              B(-xw, xw, -34.0, -30.0, zt - ft, zt)]                                         # middle bar
    for sx in (-1, 1):
        parts_.append(B(xb if sx > 0 else -xb - 1.6, xb + 1.6 if sx > 0 else -xb, y0, yb + 2.0, zb, zt))   # side walls
        for yy in (y0 + 1.0, -32.0, yb - 2.0):                                   # ribs out to the bay wall
            parts_.append(B(xb + 1.59 if sx > 0 else -xw, xw if sx > 0 else -xb - 1.59, yy - 1.0, yy + 1.0, zb, zt))
        parts_.append(B(16.0 if sx > 0 else -24.0, 24.0 if sx > 0 else -16.0, yb + 1.9, yend, zt - ft, zt))   # top legs
    parts_.append(B(-xw, xw, yb, yb + 2.0, zb, zt))                              # stop bar at the far end of the bank
    parts_.append(B(-24.0, 24.0, yend - 2.0, yend, zt - ft, zt))                 # end bar on the bay end wall (top only)
    s = U(*parts_)
    # the four leaves: 2 mm strips in the top, root on an end bar, post near the free end
    for (xc, yr, yp, sgn) in bank_leaves():
        ye = yp + sgn * 3.0                                                      # free end (the post ends there)
        ya_, yz_ = min(yr, ye), max(yr, ye)
        s = U(s, B(xc - lw / 2.0, xc + lw / 2.0, ya_, yz_, zt - ft, zt))
        zp = zf + h - (dtop if press else 0.0)                                   # bottom of the post
        post = YZ([(yp - 3.0, zt - ft + 0.01), (yp + 3.0, zt - ft + 0.01), (yp + 3.0, zp + 2.0), (yp + 1.0, zp),
                   (yp - 1.0, zp), (yp - 3.0, zp + 2.0)], xc - 3.0, xc + 3.0)     # 45 deg ends along y
        s = U(s, post)
        # slots round the leaf (0.8 mm), so that it hangs from its root only
        for (x0_, x1_) in ((xc - lw / 2.0 - 0.8, xc - lw / 2.0), (xc + lw / 2.0, xc + lw / 2.0 + 0.8)):
            s = D(s, B(x0_, x1_, min(yr + sgn * 0.01, ye + sgn * 0.8), max(yr + sgn * 0.01, ye + sgn * 0.8), zt - ft - 1.0, zt + 1.0))
        s = D(s, B(xc - lw / 2.0 - 0.8, xc + lw / 2.0 + 0.8, min(ye, ye + sgn * 0.8), max(ye, ye + sgn * 0.8),
                   zt - ft - 1.0, zt + 1.0))
    return s


def deck_pockets():
    """12-19 night: pockets in the deck underside over the outer half of each leaf of B6 (DECK_POCKET deep), so that the
    leaf can bend up by its press and the tolerances (it lies flush with the deck underside)."""
    lw, la, _ = BANK_LEAF
    out = []
    for (xc, yr, yp, sgn) in bank_leaves():
        ya_, yz_ = sorted((yr + sgn * la * 0.45, yp + sgn * 4.5))
        out.append(B(xc - lw / 2.0 - 1.5, xc + lw / 2.0 + 1.5, ya_, yz_, DECK_Z0 - 0.1, DECK_Z0 + DECK_POCKET))
    return out


def _flare(x_face, sgn, y0, y1, z_base=None, r=FLARE_R):
    """Concave fillet (radius r) between a vertical tower face at x = x_face (tower on the -sgn side) and the deck."""
    z_base = DECK_Z1 if z_base is None else z_base
    xa = x_face if sgn > 0 else x_face - r
    blk = B(xa, xa + r, y0, y1, z_base - 0.1, z_base + r)
    xc = x_face + sgn * r
    return D(blk, C(r, (xc, y0 - 1, z_base + r + 0.8), (xc, y1 + 1, z_base + r + 0.8)))   # 0.8 mm foot, no knife edge


def _left_fairing_pts():
    """Front fairing of the left tower (x-z outline): smooth quarter curve from the tower front (22, -140) down to the
    deck front (60, -160) (it covers the wire channel that runs at z -162..-156 out to x 55)."""
    pts = [(22.0, DECK_Z1 - 0.1)]
    pts.append((60.0, DECK_Z1 - 0.1))
    for i in range(12, -1, -1):
        a = (math.pi / 2.0) * i / 12.0
        pts.append((22.0 + 38.0 * math.sin(a), -140.0 - 20.0 * (1.0 - math.cos(a))))
    return pts


def _bell_pts(z_foot):
    """12-23: foot of the right tower and of its cover (x-z outline, both sides): a skirt at |x| = BELL_X from z_foot up to
    BELL_Z[0], then an S-curve (vertical at both ends) in to the tower wall (|x| = 25) at BELL_Z[1]."""
    side = [(BELL_X, z_foot)]
    for i in range(0, 25):
        t = i / 24.0
        side.append((25.0 + (BELL_X - 25.0) * (1.0 + math.cos(math.pi * t)) / 2.0, BELL_Z[0] + (BELL_Z[1] - BELL_Z[0]) * t))
    return side + [(-x, z) for (x, z) in reversed(side)]


def deck_towers():
    """B2: deck (lid of the tray) with the right drive tower and the left trunnion tower.
    12-02 exterior: round plan R18 with a 2 mm top edge, concave flares at the foot of both towers, smooth left fairing.
    12-23: the foot of the right tower is a bell that holds the pockets of the motor plug."""
    deck = B(-PL_X, PL_X, PL_Y0, PL_Y1, DECK_Z0, DECK_Z1, rz=PLAN_R, rtop=2.0)
    # right tower: gearbox pocket open to +y (closed by B3), motor cavity below, wall with the shaft hole
    zt, rr = TOWER_R_TOP, 9.0                          # top of the tower, radius of its rounded top edges
    tr = U(B(-25.0, 25.0, TOWER_R_Y0, TOWER_R_Y1, DECK_Z1 - 0.1, zt - rr),
           B(-25.0 + rr, 25.0 - rr, TOWER_R_Y0, TOWER_R_Y1, zt - rr - 0.01, zt),
           C(rr, (-25.0 + rr, TOWER_R_Y0, zt - rr), (-25.0 + rr, TOWER_R_Y1, zt - rr)),
           C(rr, (25.0 - rr, TOWER_R_Y0, zt - rr), (25.0 - rr, TOWER_R_Y1, zt - rr)),
           B(-25.0, 25.0, 82.0, TOWER_R_Y0 + 1.0, DECK_Z1 - 0.1, GB_BOT - 0.3),        # lower part to the head side
           XZ(_bell_pts(DECK_Z1 - 0.1), 82.0, TOWER_R_Y1))
    # left tower: block up to the pivot (the cap B5 closes the bearing), smooth front fairing with the wire tunnel,
    # back flare
    arm = B(-22.0, 22.0, TOWER_L_Y0, TOWER_L_Y1, DECK_Z1 - 0.1, ZP)
    try:                                                # soft outer edges of the arm (the face you see from the side)
        arm = cq.Workplane(obj=arm).edges("|Z and <Y").fillet(2.5).val()
    except Exception:
        pass
    tl = U(arm,
           XZ(_left_fairing_pts(), TOWER_L_Y0, TOWER_L_Y1),
           _flare(-22.0, -1, TOWER_L_Y0, TOWER_L_Y1))
    s = U(deck, tr, tl)
    cut = []
    # gearbox pocket (58 x 40 profile + 0.3), relief for the bosses on its mounting face, shaft hole
    cut.append(B(-GB_POCKET_X, GB_POCKET_X, GB_PLANE, TOWER_R_Y1 + 1, GB_BOT - 0.3, GB_TOP + GB_ROOF_GAP))   # roof is a 40 mm bridge: room for sag
    # 12-23: round recess for the round boss (0.2 mm deeper; its top is a 45 deg roof cut flat 1 mm over the circle, a 7 mm
    # bridge), 0.6 mm less wall behind the two middle flat bosses (so that the four corner ones carry), 1 mm for the
    # heads of the four screws of the gearbox lid
    ys = GB_PLANE - GB_HUB - 0.2
    th = GB_HUB_SEAT / math.sqrt(2.0)
    cut.append(C(GB_HUB_SEAT, (0, ys, ZP), (0, GB_PLANE + 0.1, ZP)))
    cut.append(XZ([(-th, ZP + th), (th, ZP + th), (2.0 * th - GB_HUB_SEAT - 1.0, ZP + GB_HUB_SEAT + 1.0),
                   (GB_HUB_SEAT + 1.0 - 2.0 * th, ZP + GB_HUB_SEAT + 1.0)], ys, GB_PLANE + 0.1))
    cut.append(B(-10.5, 10.5, GB_PLANE - 0.6, GB_PLANE + 0.1, ZP - 20.5, ZP - 5.0))
    for (x, z) in ((-17.2, 17.3), (17.2, 17.3), (-17.2, -34.9), (17.2, -34.9)):
        cut.append(C(3.6, (x, GB_PLANE - 1.0, ZP + z), (x, GB_PLANE + 0.1, ZP + z)))
    # 12-19: the output shaft rests in the wall (right bearing of the nod axis; it was a 10 mm hole that it hung in)
    tp = SHAFT_BRG_R / math.sqrt(2.0)
    cut.append(C(SHAFT_BRG_R, (0, TOWER_R_Y0 - 1, ZP), (0, GB_PLANE + 0.1, ZP)))
    cut.append(XZ([(-tp, ZP + tp), (0.0, ZP + 2.0 * tp), (tp, ZP + tp), (0.0, ZP)], TOWER_R_Y0 - 1, GB_PLANE + 0.1))
    cut.append(K(SHAFT_BRG_R, SHAFT_BRG_R + SHAFT_BRG_CH + 0.01, (0, ys - SHAFT_BRG_CH, ZP), (0, ys + 0.01, ZP)))
    # motor cavity (through the deck into the tray). 12-15 (GC-01): full width up to MOTOR_CAV_Z[0], then 45 deg in to
    # the pocket width beside the gearbox; full width up to MOTOR_CAV_Z[1] under the wall in front of the gearbox
    mz0, mz1 = MOTOR_CAV_Z
    cut.append(B(MOTOR_CAV[0], MOTOR_CAV[1], MOTOR_CAV[2], TOWER_R_Y1 + 1, DECK_Z0 - 1, mz0))
    cut.append(B(MOTOR_CAV[0], MOTOR_CAV[1], MOTOR_CAV[2], GB_PLANE, mz0 - 0.01, mz1))
    cut.append(XZ([(MOTOR_CAV[0], mz0 - 0.01), (MOTOR_CAV[1], mz0 - 0.01), (MOTOR_CAV[1], mz0), (GB_POCKET_X, mz1),
                   (-GB_POCKET_X, mz1), (MOTOR_CAV[0], mz0)], GB_PLANE - 0.01, TOWER_R_Y1 + 1))
    # 12-23: the wall over the cavity starts as a 46 mm bridge. Its gearbox side stands 1 mm back there and comes out at
    # 45 deg up to the lower flat bosses, so that the recesses of the two lower screw heads do not cut the first bridge lines
    cut.append(YZ([(GB_PLANE - 1.0, mz1 - 0.1), (GB_PLANE + 0.1, mz1 - 0.1), (GB_PLANE + 0.1, mz1 + 2.3), (GB_PLANE - 1.0, mz1 + 1.2)],
                  -GB_POCKET_X, GB_POCKET_X))
    # 12-23: pockets for the motor plug beside the cavity, through the deck (the cable drops into the tray)
    for sx in (-1, 1):
        cut.append(XZ([(sx * 22.9, DECK_Z0 - 1), (sx * PLUG_X, DECK_Z0 - 1), (sx * PLUG_X, PLUG_Z), (sx * 22.9, PLUG_Z + PLUG_X - 22.9)],
                      PLUG_Y0, TOWER_R_Y1 + 1))
    # cover screws into the tower walls (nuts from the inside of the pocket walls)
    for (x, z) in ((-22.6, -101.0), (22.6, -101.0), (-22.6, -150.0), (22.6, -150.0)):   # M3 self-tapping
        cut.append(C(1.4, (x, TOWER_R_Y1 - 10.0, z), (x, TOWER_R_Y1 + 0.1, z)))
    # 12-19 evening: the bias cord drops through the cavity 1.24 mm from its -x wall; 1 mm more room there
    cut.append(B(-24.0, MOTOR_CAV[0] + 0.01, MOTOR_CAV[2], TOWER_R_Y0 + 0.1, DECK_Z0 - 1, GB_BOT - 0.2))
    # left tower: lower half of the bearing, cap screws (nuts slid in from the front), wire channel into the front strip.
    # 12-19 evening: the lower half is a V of two flats at +-V_HALF from the bottom, tangent to r 9.0 (the trunnion r 9 rests
    # on two lines; the ball plunger in the cap B5 presses it down), so the 0.2 mm of the 9.2 mm bore cannot rattle
    tv = 9.0 / math.cos(math.radians(V_HALF))
    vreg = XZ([(0.0, ZP - tv), (30.0, ZP - tv + 30.0 * math.tan(math.radians(V_HALF))), (30.0, ZP + 30.0), (-30.0, ZP + 30.0),
               (-30.0, ZP - tv + 30.0 * math.tan(math.radians(V_HALF)))], TOWER_L_Y0 - 1, TOWER_L_Y1 + 1)
    cut.append(C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP)).intersect(vreg))
    for x in (-16.0, 16.0):
        cut.append(C(1.7, (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP - 14.0), (x, (TOWER_L_Y0 + TOWER_L_Y1) / 2, ZP + 0.1)))
        cut.append(B(x - 2.85, x + 2.85, (TOWER_L_Y0 + TOWER_L_Y1) / 2 - 3.2, TOWER_L_Y1 + 0.1, ZP - 9.5, ZP - 6.8))   # 12-12: 3.2 (was 2.85)
    # the wire groove is open on the outer face (y = -91): wires and the motor plug are laid in, not threaded; the
    # press-fit cover B8 closes it afterwards (12-02 night, instead of tape)
    ya, yb = TOWER_L_Y0 - 0.1, GROOVE_Y1
    rz0, rz1 = WIRE_RUN_Z
    cut.append(B(-TOWER_GROOVE_X, TOWER_GROOVE_X, ya, yb, rz0, ZP - 5.0))
    # horizontal run: its roof rises 45 deg toward the open face so that it prints without a long bridge (12-02)
    cut.append(YZ([(ya, rz0), (yb, rz0), (yb, rz1), (ya, rz1 + (yb - ya))], -TOWER_GROOVE_X, WIRE_RUN_X1))
    cut.append(B(WIRE_DROP_X[0], WIRE_DROP_X[1], ya, yb, DECK_Z0 - 1, rz1))
    cut.append(B(-PLUG_X, PLUG_X, TOWER_R_Y1 - 0.01, PL_Y1 + 1, DECK_Z0 - 1, DECK_Z1 + 1))   # room for the cover B3 (12-23: and
                                                                                            # the way in for the motor plug)
    # deck screws (countersunk)
    for (x, y) in BOSS_PTS:
        cut.append(C(1.7, (x, y, DECK_Z0 - 1), (x, y, DECK_Z1 + 1)))
        cut.append(K(1.7, 3.3, (x, y, DECK_Z1 - 1.6), (x, y, DECK_Z1 + 0.01)))
    cut += deck_pockets()                                       # 12-19 night: room for the leaves of B6 to bend up
    s = D(s, *cut)
    # 12-19: crush ribs on the side walls of the gearbox pocket. A 0.6 mm flat top (on the 0.2 mm layers a pointed rib
    # would touch the body with one layer only) and 45 deg flanks (they print on the vertical wall without support); the
    # body is pushed in from the open side past a 4 mm lead-in and then stands without a gap
    ribs = []
    ya, yb, yc = GB_RIB_Y
    for sx in (-1, 1):
        w = sx * GB_POCKET_X
        for z in GB_RIB_Z:
            h = GB_RIB_FLAT / 2.0
            r = XZ([(w + sx * 0.2, z - h - GB_RIB_H - 0.2), (w - sx * GB_RIB_H, z - h), (w - sx * GB_RIB_H, z + h),
                    (w + sx * 0.2, z + h + GB_RIB_H + 0.2)], ya, yc)
            lead = XY([(w - sx * (GB_RIB_H + 0.1), yb), (w - sx * GB_RIB_H, yb), (w, yc), (w, yc + 0.1),
                       (w - sx * (GB_RIB_H + 0.1), yc + 0.1)], z - 1.0, z + 1.0)
            ribs.append(D(r, lead))
    return U(s, *ribs)


def groove_cover():
    """B8: cover of the wire groove on the outer face of the left tower (vertical run, horizontal run, drop to the
    deck). A 1.6 mm plate on the face and 1.5 mm plugs that press into the groove mouth (ribs 0.15 mm), no tape.
    12-15: its top end is a tongue that stands in the opening of the clip H6 and ends 0.6 mm under the trunnion shaft
    (before, it ended inside the shaft), and the plug of the run ends 0.1 mm under the 45 deg roof (it was 0.9 mm in it)."""
    y0 = TOWER_L_Y0
    gx = TOWER_GROOVE_X
    rz0, rz1 = WIRE_RUN_Z
    dx0, dx1 = WIRE_DROP_X
    zr = rz1 + (GROOVE_Y1 - y0)                          # roof of the run at the open face (-149.0)
    zp = zr - B8_PLUG - 0.1                              # top of the run plug: 0.1 mm under the 45 deg roof at its inner
                                                         # edge (12-15: it was 0.9 mm inside the roof there)
    lap = 1.5                                            # the plate lies this far on the tower face round the mouth
    plate = U(B(-gx - lap, gx + lap, y0 - 1.6, y0, rz0 - lap, B8_TOP_PLATE),
              B(-B8_TONGUE_X, B8_TONGUE_X, y0 - 1.6, y0, B8_TOP_PLATE - 0.01, B8_TOP_TONGUE),
              B(-gx - lap, dx1 + 2.0, y0 - 1.6, y0, rz0 - lap, zr + 1.6),
              B(dx0 - lap, dx1 + lap, y0 - 1.6, y0, DECK_Z1 + 0.3, zr + 1.5))
    plugs = U(B(-gx + 0.1, gx - 0.1, y0 - 0.01, y0 + B8_PLUG, rz0 + 0.1, B8_TOP_PLUG),
              B(-gx + 0.1, dx1 - 0.1, y0 - 0.01, y0 + B8_PLUG, rz0 + 0.1, zp),
              B(dx0 + 0.1, dx1 - 0.1, y0 - 0.01, y0 + B8_PLUG, DECK_Z1 + 0.5, zp))
    ribs = []
    for z in (-150.0, -135.0):
        for sx in (-1, 1):
            ribs.append(C(0.5, (sx * (gx - 0.25), y0 + 0.2, z - 4), (sx * (gx - 0.25), y0 + 0.2, z + 4)))
    for xx in (15.0, 35.0):
        ribs.append(C(0.5, (xx - 4, y0 + 0.2, rz0 + 0.25), (xx + 4, y0 + 0.2, rz0 + 0.25)))
    return U(plate, plugs, *ribs)


def tower_cap():
    """B5: upper half of the left tower (pillow-block cap); 2 x M3 x 20 down into nuts in the lower half.
    12-19 evening: an M5 x 8 ball plunger, screwed in from the top at x 0, presses the trunnion into the V of the lower
    half (B2), so the left bearing has no play; it can be set from above at any time (hex key)."""
    s = D(U(B(-22.0, 22.0, TOWER_L_Y0, TOWER_L_Y1, ZP, ZP + 8.0), C(22.0, (0, TOWER_L_Y0, ZP), (0, TOWER_L_Y1, ZP))),
          B(-30, 30, TOWER_L_Y0 - 1, TOWER_L_Y1 + 1, ZP - 30, ZP))
    yc = (TOWER_L_Y0 + TOWER_L_Y1) / 2
    cut = [C(9.2, (0, TOWER_L_Y0 - 1, ZP), (0, TOWER_L_Y1 + 1, ZP)),
           C(PLUNGER_HOLE, (0, yc, ZP + 8.0), (0, yc, ZP + 22.1)),
           K(PLUNGER_HOLE + 0.4, PLUNGER_HOLE, (0, yc, ZP + 22.01), (0, yc, ZP + 21.6))]
    for x in (-16.0, 16.0):
        yc = (TOWER_L_Y0 + TOWER_L_Y1) / 2
        cut.append(C(1.7, (x, yc, ZP - 0.1), (x, yc, ZP + 22.0)))
        cut.append(C(3.4, (x, yc, ZP + 6.0), (x, yc, ZP + 22.0)))                  # screw head counterbore (12-12: 6.8 mm, pan heads up to 6 mm)
    return D(s, *cut)


def tower_cover():
    """B3: cover on the open side of the right tower and the motor opening of the tray.
    12-02 exterior: same outline as the tower (round top R9). 12-15 (GC-02): 0.4 mm taller with the tower (TOWER_R_TOP).
    12-23: the foot follows the bell of the tower; two tongues fill the gaps of the deck beside the tray opening, where
    the motor plug slides in (they stand 0.15 mm over the end wall of the tray)."""
    zt, rr = TOWER_R_TOP, 9.0
    y0, y1 = TOWER_R_Y1, COVER_Y1
    zb = PL_Z0 + PL_FLOOR + 0.2
    s = U(B(-25.0, 25.0, y0, y1, zb, zt - rr),
          B(-25.0 + rr, 25.0 - rr, y0, y1, zt - rr - 0.01, zt),
          C(rr, (-25.0 + rr, y0, zt - rr), (-25.0 + rr, y1, zt - rr)),
          C(rr, (25.0 - rr, y0, zt - rr), (25.0 - rr, y1, zt - rr)),
          XZ(_bell_pts(DECK_Z1 + 0.15), y0, y1),                                 # stands on the deck
          B(-PLUG_X + 0.2, PLUG_X - 0.2, y0, y1, DECK_Z0 + 0.15, DECK_Z1 + 0.2))
    cut = []
    for (x, z) in ((-22.6, -101.0), (22.6, -101.0), (-22.6, -150.0), (22.6, -150.0)):
        cut.append(C(1.7, (x, TOWER_R_Y1 - 0.1, z), (x, COVER_Y1 + 0.1, z)))
    # 12-12: vents as two rings of arcs round the nod axis (the motif of the box front and the cover roof)
    for (r0, r1) in ((13.8, 16.2), (6.8, 9.2)):
        for k in range(4):
            a0, a1 = math.radians(90.0 * k + 12.0), math.radians(90.0 * k + 78.0)
            n = 12
            arc = [(r1 * math.cos(a0 + (a1 - a0) * i / n), ZP + r1 * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)] + \
                  [(r0 * math.cos(a1 - (a1 - a0) * i / n), ZP + r0 * math.sin(a1 - (a1 - a0) * i / n)) for i in range(n + 1)]
            cut.append(XZ(arc, TOWER_R_Y1 - 0.1, COVER_Y1 + 0.1))
    return D(s, *cut)


def battery_door():
    """B4: door at the left end of the tray (friction fit + two bumps, finger notch). 12-02: rounded corners.
    12-02 night: two pegs on its inside stop the power bank (upper corners, clear of the ports and the plug).
    12-15 (GC-06): the opening of the tray is open up to the deck, so the bar is 2 mm taller and its two bumps now
    press 0.4 mm against the flat underside of the deck B2 (they pressed against the bridge strip of the tray). The
    plate ends level with the bar (0.2 mm higher than before), so that the bar does not hang over its edge in the print."""
    zb = DECK_Z0 - DOOR_GAP                                                      # top of the bar and of the plate
    plate = B(-40.5, 40.5, PL_Y0 - 1.6, PL_Y0, PL_Z0 + 0.5, zb)
    try:
        plate = cq.Workplane(obj=plate).edges("|Y").fillet(3.0).val()
    except Exception:
        pass
    s = U(plate, B(-37.9, 37.9, PL_Y0, PL_Y0 + PL_WALL, PL_Z0 + PL_FLOOR + 0.2, zb))
    add = [C(0.8, (x, PL_Y0 + PL_WALL - 1.2, zb), (x, PL_Y0 + PL_WALL - 1.2, zb + DOOR_GAP + DOOR_BUMP)) for x in (-25, 25)]
    zf = PL_Z0 + PL_FLOOR
    for x in (-30.0, 30.0):                                                      # pegs to the bank's port end
        add.append(B(x - 2.0, x + 2.0, PL_Y0 + PL_WALL - 0.01, BANK_Y0 - 0.4, zf + 22.0, zf + 26.0))
    s = U(s, *add)
    return D(s, B(-12.0, 12.0, PL_Y0 - 2.0, PL_Y0 - 0.8, DECK_Z0 - 9.0, zb + 0.1))       # finger notch, open to the top


# ================================================================ wall
PEG_R, PEG_TIP = 3.9, 4.1                   # wall-bracket pegs: radius, distance of the 45 deg tip from the axis (toward -x)
PEG_H = 5.0                                 # height of the pegs over the shelf (5.0 mm into the 6.0 mm holes of the tray)
# 12-16 (outside re-review): the tip line of each peg was still a 4.8 mm cantilever of one layer in the print (the peg
# sticks out of the upright shelf face, and only its root touches it). A 45 deg rib under the tip (world -x = print
# down) now carries the whole tip line from the shelf face. The tray has a slot of the same shape at the mouth of each
# peg hole, PEG_SLOT_C wider all round, and a small pad inside so that its floor stays closed over the slot.
PEG_RIB_T, PEG_SLOT_C = 1.6, 0.3


def _peg_outline(n=24):
    """Section of a wall-bracket peg about its axis: circle r PEG_R cut by the lines y = +-(x + PEG_TIP)."""
    xi = (-PEG_TIP + math.sqrt(2.0 * PEG_R ** 2 - PEG_TIP ** 2)) / 2.0           # where the lines leave the circle
    a0 = math.atan2(math.sqrt(PEG_R ** 2 - xi ** 2), xi)                        # ... and at which angle (about 93 deg)
    arc = [(PEG_R * math.cos(a0 - 2.0 * a0 * i / n), PEG_R * math.sin(a0 - 2.0 * a0 * i / n)) for i in range(n + 1)]
    return [(-PEG_TIP, 0.0)] + arc


def wall_bracket():
    """W1: wall bracket. Back on the wall (x = WALL_X), shelf under the base, pegs into the base, holes for two lever
    suction cups (12-16: the cups have an M6 female thread, so an M6 x 10 hex bolt goes in from the front with its head
    in the hex seat), two keyholes for screws / a hook, flat back (removable strips only if the wall needs them).
    12-02 exterior: rounded plate and shelf. 12-02 night: the base stands on the shelf with its own bottom (the rubber
    feet are outside the shelf). 12-12: the base is 160 mm deep and ends 11 mm in front of the shelf; the front lip is
    gone (the part would be 259 mm tall on the bed), the two pegs keep the base from sliding."""
    yc = (PL_Y0 + PL_Y1) / 2.0
    y0, y1 = yc - 55.0, yc + 55.0
    z_shelf = PL_Z0                                         # base bottom on the shelf; feet hang beyond its ends
    dz = -BASE_DROP - BASE_DEEPER                           # every height below follows the lowered base
    plate = B(WALL_X, WALL_X + 6.0, y0, y1, -262.0 + dz, -112.0 + dz)
    try:
        plate = cq.Workplane(obj=plate).edges("|X").fillet(10.0).val()
    except Exception:
        pass
    shelf = U(B(WALL_X, 69.0, y0, y1, z_shelf - 6.0, z_shelf, rz=8.0), B(WALL_X, WALL_X + 14.0, y0, y1, z_shelf - 6.0, z_shelf))
    gus = [XZ([(WALL_X + 5.0, -262.0 + dz), (WALL_X + 5.0, z_shelf - 5.0), (10.0, z_shelf - 5.0)], y, y + 5.0)
           for y in (y0 + 6.0, y1 - 11.0)]
    # 12-15 (GC-04): the pegs lie horizontal in the print (world -x is down), so their underside drooped. Teardrop
    # section: the round r PEG_R on the upper side, and on the lower side two 45 deg faces that meet PEG_TIP from the
    # axis (inside the unchanged r 4.2 hole of the tray)
    pegs = [XY([(x + px, y + py) for (px, py) in _peg_outline()], z_shelf - 0.1, z_shelf + PEG_H) for (x, y) in PEG_PTS]
    ribs = [XZ([(x - PEG_TIP + 0.4, z_shelf - 0.1), (x - PEG_TIP - PEG_H - 0.1, z_shelf - 0.1), (x - PEG_TIP - PEG_H, z_shelf),
                (x - PEG_TIP, z_shelf + PEG_H), (x - PEG_TIP + 0.4, z_shelf + PEG_H)], y - PEG_RIB_T / 2, y + PEG_RIB_T / 2)
            for (x, y) in PEG_PTS]                          # 12-16: 45 deg rib under the tip line (see PEG_RIB_T)
    s = U(plate, shelf, *gus, *pegs, *ribs)
    cut = []
    for y in (yc - 30.0, yc + 30.0):                                             # keyholes
        cut.append(C(4.5, (WALL_X - 1, y, -128.0 + dz), (WALL_X + 7, y, -128.0 + dz)))
        cut.append(B(WALL_X - 1, WALL_X + 7, y - 2.25, y + 2.25, -128.0 + dz, -120.0 + dz))
        cut.append(C(2.25, (WALL_X - 1, y, -120.0 + dz), (WALL_X + 7, y, -120.0 + dz)))
    for z in (-140.0 + dz, -250.0 + dz):                                         # suction-cup bolts (M6 x 10) + head seat
        cut.append(C(3.3, (WALL_X - 1, yc, z), (WALL_X + 7, yc, z)))
        cut.append(hexnut(WALL_X + 6.0 - 4.0, yc, z, "x", 4.1, af=10.2))
    cut.append(C(2.5, (WALL_X - 1, yc, -118.0 + dz), (WALL_X + 7, yc, -118.0 + dz)))  # lanyard
    return D(s, *cut)


# ================================================================ parts table
PARTS = {
    # name: (builder, group, print turn (axis, deg) applied before dropping onto the bed, count)
    "H1_box_tray": (box_tray, "head", None, 1),
    "H2_box_lid": (box_lid, "head", ("x", 180), 1),
    "H3_sp16t_bridge": (sp16t_bridge, "head", None, 1),
    "H4_hub_right": (hub_right, "head", ("x", 90), 1),
    "H23_drum": (drum, "head", ("x", 90), 1),                  # 12-19 evening: bias cord drum on the hub boss
    "H5_trunnion_left": (trunnion_left, "head", ("x", -90), 1),
    "H6_trunnion_clip": (trunnion_clip, "head", ("x", 90), 1),
    "H7_column": (column, "head", ("x", 180), 1),
    "H9_plate_upper": (upper_plate, "head", ("x", 180), 1),
    "H16_plate_lower": (lower_plate, "head", ("x", 180), 1),
    "H15_centre_strip": (centre_strip, "head", None, 1),
    "H11_column_sleeve": (column_sleeve, "head", None, 1),
    "H12_rail_buttress": (rail_buttress, "head", None, 1),
    "H17_lock_ring_upper": (lambda: lock_ring(1), "head", None, 1),
    "H18_lock_ring_lower": (lambda: lock_ring(-1), "head", None, 1),
    "H20_tmc_finger": (tmc_finger, "head", ("x", 180), 1),     # printed on its flat top
    "H21_head_cover": (head_cover, "head", ("x", 180), 1),     # 12-08: printed on its roof
    "H22_cover_soffit": (cover_soffit, "head", ("x", 180), 2),  # 12-12: front strip; the back one is the same part
    "B1_plinth_tray": (plinth_tray, "base", None, 1),
    "B2_deck_towers": (deck_towers, "base", None, 1),
    "B3_tower_cover": (tower_cover, "base", ("x", -90), 1),
    "B5_tower_cap": (tower_cap, "base", ("x", 90), 1),
    "B4_battery_door": (battery_door, "base", ("x", 90), 1),
    "B6_bank_sleeve": (bank_sleeve, "base", ("x", 180), 1),   # 12-19 night: printed on its top (leaves on the bed)
    "B8_groove_cover": (groove_cover, "base", ("x", 90), 1),
    "W1_wall_bracket": (wall_bracket, "wall", ("y", -90), 1),
    "T1_gap_gauge": (gap_gauge, "tool", ("x", -90), 1),        # 12-19 evening: tool for F8, not part of the receiver
}


def flat_for_print(shape, turn):
    if turn:
        ax = {"x": cq.Vector(1, 0, 0), "y": cq.Vector(0, 1, 0), "z": cq.Vector(0, 0, 1)}[turn[0]]
        shape = shape.rotate(cq.Vector(0, 0, 0), ax, turn[1])
    bb = shape.BoundingBox()
    return shape.translate(cq.Vector(-(bb.xmin + bb.xmax) / 2, -(bb.ymin + bb.ymax) / 2, -bb.zmin))


def all_world():
    """Every printed part in the world frame at nod 0: {name: shape} (fins, rails, posts, spacers expanded)."""
    out = {n: f() for n, (f, g, t, c) in PARTS.items() if g != "tool"}
    out["H22_cover_soffit_back"] = cover_soffit(-1)
    for i, r in enumerate(rails()):
        out[f"H8_rail_{i + 1}"] = r
    for k in range(17):
        out[f"H10_fin_{k:02d}"] = fin(k)
    for i in range(len(POST_PTS)):
        out[f"H13_post_{i + 1}"] = post(i)
    return out


def _sheet(shapes, cols, dx, dy):
    """Lay flat shapes on a grid (row-major) as one compound."""
    out = []
    for i, s in enumerate(shapes):
        row, col = divmod(i, cols)
        bb = s.BoundingBox()
        out.append(s.translate(cq.Vector(dx * col - (bb.xmin + bb.xmax) / 2, dy * row - (bb.ymin + bb.ymax) / 2, -bb.zmin)))
    return cq.Compound.makeCompound(out)


def export(out_dir=os.path.join(HERE, "stl")):
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):                    # only the latest set of files is kept
        if f.endswith(".stl"):
            os.remove(os.path.join(out_dir, f))
    info = {}

    def save(name, s):
        p = os.path.join(out_dir, name + ".stl")
        cq.exporters.export(cq.Workplane(obj=s), p, tolerance=0.02, angularTolerance=0.15)
        bb = s.BoundingBox()
        info[name] = (round(bb.xlen, 1), round(bb.ylen, 1), round(bb.zlen, 1), round(s.Volume() / 1000.0, 1))
    for name, (f, g, turn, cnt) in PARTS.items():
        if cnt == 1:
            save(name, flat_for_print(f(), turn))
    sof = flat_for_print(cover_soffit(1), PARTS["H22_cover_soffit"][2])        # two soffit strips side by side
    save("H22_cover_soffits_x2", _sheet([sof, sof], 2, 20.0, 0.0))
    r1, r2 = rails()
    rr = [flat_for_print(r, ("x", 90)) for r in (r1, r2)]
    save("H8_rails_x2", cq.Compound.makeCompound([rr[0].translate(cq.Vector(0, -8, 0)), rr[1].translate(cq.Vector(0, 8, 0))]))
    save("H13_posts_x3", _sheet([flat_for_print(post(i), ("y", -90)) for i in range(len(POST_PTS))], 1, 0.0, 12.0))   # lying on the flush -x face
    # fins lie with their film face up (upper -t, lower +t, centre +x): the film face is the ironed top surface, not the
    # textured plate face. Upper H10a x 8, lower H10b x 8 (corner notch), centre H10c
    save("H10a_fins_upper_x8", _sheet([flat_for_print(_fin_local(False), ("x", -90)) for _ in range(8)], 4, 24.0, 56.0))
    save("H10b_fins_lower_x8", _sheet([flat_for_print(_fin_local(True), ("x", 90)) for _ in range(8)], 4, 24.0, 56.0))
    save("H10c_fin_centre", flat_for_print(fin(16), ("y", -90)))
    return info


if __name__ == "__main__":
    for k, v in export().items():
        print(f"{k:22s} {v[0]:6.1f} x {v[1]:6.1f} x {v[2]:6.1f} mm   {v[3]:7.1f} cm3")
