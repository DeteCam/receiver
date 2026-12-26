"""Sizes and positions of the printed parts and of the bought parts they hold (design values, mm).
Frame of every part: origin = ring centre, +x = room side (front), -x = wall side, z up; the head nods about the y axis
through (0, 0, ZP). The antenna, cable and box values repeat receiver_geometry.py; check_part_geometry.py compares the two.
Only numbers live here: change a size here and every module that builds or checks a part sees it.
Lengths of the RF connectors and the cable runs in the head box are in rf_cabling.py."""
import math

# ---------------------------------------------------------------- fixed head geometry (from receiver_geometry.py, do not change)
Z_TOP, BOX_H = -88.9, 56.25
Z_BOT = Z_TOP - BOX_H                       # -145.15
ZP = Z_TOP - BOX_H / 2.0                    # -117.025 pivot height
BX, BY = 67.5, 78.75                        # box half sizes
PLATE_R, PLATE_Z0, PLATE_Z1 = 70.0, -4.0, -1.0       # ring plates r 70; PLATE_Z0/1: the centre strip (reference antenna)
FIN_R0, FIN_R1, FIN_T, FIN_Z = 52.0, 67.0, 1.8, 20.0
# tiers and lean of the 16 ring fins (called XT40W40 in the simulation, see simulation/결과_위치_추정.md)
TIER_DZ, SLANT, NOD_MAX = 40.0, 45.0, 40.0
UP_Z0, UP_Z1 = TIER_DZ - 4.0, TIER_DZ - 1.0          # upper ring plate 36..39 (upper-tier cables on its top)
LO_Z0, LO_Z1 = -TIER_DZ - 4.0, -TIER_DZ - 1.0        # lower ring plate -44..-41 (lower-tier cables on its top)
POST_PTS = ((12.68, 27.19), (12.68, -27.19), (-15.0, -25.98))   # three posts, r 30 at 65, 295, 240 deg (clear of the cables)
POST_W0, POST_W1 = 6.0, 4.5                         # post 6 x 6 lid..lower plate (shoulder), 4.5 x 4.5 above
# a post is two pieces. Its shoulder and its head are 8 mm wide and the hole in the lower plate is 4.8 mm, so a post in one piece
# goes through the plate from neither end. The upper piece comes from above when the plate is in place: its tongue goes through
# the hole into a socket of the lower piece, and one plastic M3 x 10 beside it holds the foot, the plate and the shoulder together
POST_FOOT, POST_CORNER = 2.2, 3.4                   # foot of the upper piece on the lower plate, corner cut off for a cable
POST_ROOF = 1.8                                     # plastic over the shoulder nut: foot, plate, roof and nut take 9.4 mm of the screw
POST_BACK = 1.6                                     # the lower piece reaches this far behind the upper one: back wall of the socket
POST_TONGUE, POST_SOCKET = 6.2, 6.6                 # length of the tongue under the plate, depth of its socket
POST_RIB = 0.25                                     # ribs on the side walls of the socket (0.1 mm press), as COL_RIB
POST_HEAD = 7.5                                     # head of the upper piece along x: a driver of 5 mm passes it to the foot screw
POST_KEY = (2.4, 1.2, 0.15, 1.5)                    # key under the foot: width, height; gap round it and depth of its slot in the lid
STRIP = (-54.0, 12.0, -21.0, 12.0)                  # centre strip x0, x1, y0, y1 (holds the centre fin and the reference cable)


def tier_z(k):
    return TIER_DZ if k % 2 == 0 else -TIER_DZ


def slant(k):
    return SLANT if k % 2 == 0 else -SLANT


COL_R = 9.0
G = (-45.0, -11.25)                         # cable bundle goes down here
# holes of the bundle, x0, x1, y0, y1. The plug at the end of an antenna cable is 3.0 x 2.1 x 4 mm, and the last of the 17 has to
# pass beside the 16 cables that are already there. In a ring plate the six cables from the front bend down over the front edge and
# two over the back edge, so its hole is longer: between them the 7 mm between the rails stay free for the cables from above
BUNDLE = (-50.2, -39.2, -14.5, -8.0)        # lid, foot of the rails, centre strip
BUNDLE_RING = (-51.0, -37.0, -14.5, -8.0)   # the two ring plates
BUTTRESS_PTS = ((-45.0, -24.0), (-47.0, 1.5))   # screws of the rail foot H12: turned round, it does not fit on the lid
RAILS = ((-17.25, -15.75), (-6.75, -5.25))  # y ranges of the two rails
RAIL_X = (-48.0, -40.0)                     # not further out: an outer corner at x -50 would cut into lower fin 9

# ---------------------------------------------------------------- antenna frame: no glue (screws, pins, grooves)
FIN_TAIL = -30.0            # fin tail end along the element axis (the film ends at -17.5, the lock hole is below it)
EAR_U = (FIN_R1, 69.5)      # outer ear: stop that rests on the plate top (fin inserted from above, film already on)
EAR_W0 = (FIN_T / 2.0 * math.sin(math.radians(SLANT)) - 1.0) / math.cos(math.radians(SLANT))   # -0.514: lowest ear edge
EAR_W1 = 2.0                # ... lies on the plate top (film centre 1 mm above the plate top)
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
RAIL_TOP = UP_Z0            # rail shoulder touches the upper plate, so the rail cannot lift
RAIL_RIB = 0.25             # ribs on both edges of the rail tenons: 0.1 mm press in the 0.15 mm gaps of their slots, as COL_RIB
# clip H25 under the lid: height, outer radius, end of its arms behind the column axis, how far the two noses stand into the
# way (they close behind the tenon), half height of its peg in the r 1.6 cross hole (0.15 mm press at the bottom)
CLIP_H, CLIP_R, CLIP_END, CLIP_NOSE, CLIP_PEG = 6.0, 8.75, 8.0, 0.7, 1.75
CPIN_Z = -24.0              # centre-fin cross pin (plastic M3 x 20) through the column, under the film (film ends -17.5)
CFIN_TAIL = -28.0
# splitters (parts list 3 and 4: 65 x 36 mm board, 3 SMA, seller picture) slide into guides under the lid
# the board is thin: two photos of the seller, with the 65 x 36 mm outline as the scale, give 0.62 .. 0.68 mm (the drawing has
# no thickness). The groove is 2.2 mm high; the pillars SPLIT_PIL hold the board in it
SPLIT_L, SPLIT_W, SPLIT_T, SPLIT_G = 65.0, 36.0, 0.65, 1.1  # SPLIT_G: half height of the guide groove
SPLIT_Z = -101.6            # middle of the groove; its faces lie on 0.2 mm layers of the upside-down lid (print z 11.6, 13.8)
SPLIT_MID = SPLIT_Z - SPLIT_G + SPLIT_T / 2.0   # -102.375: board mid plane (it lies on the jaw)
SPLIT_JACK = SPLIT_MID + SPLIT_T / 2.0 + 0.5    # -101.55: axis of its SMA jacks. Their pins lie on the side with the traces (seller
                                                # photo), and this side looks up to the lid: more room over the nuts of the SP16T
SPLIT_Y = ((14.5, 50.5), (-52.5, -16.5))     # W1 (reference splitter), W2 (combiner)
SPLIT_PORT = 9.0            # the two split ports of a board sit this far in from its long edges
SPLIT_X = (-32.5, 32.5)
# W2 stands 5 mm nearer the back wall than W1, which gives the right-angle plug of J4 on its sum port more room in front. The
# guide grooves are 0.9 mm wider than the board on each side and leave about 1 mm of play along x, so a board up to
# 37.2 x 66 mm slides in (the width is set by SPLIT_FILLET)
SPLIT_XS = (SPLIT_X, (SPLIT_X[0] - 5.0, SPLIT_X[1] - 5.0))
SPLIT_SIDE, SPLIT_STOP = 0.9, 0.6
SPLIT_FILLET = 0.9          # 45 deg fillet in the groove corner at the jaw (the side-play zone): the lid is printed upside down,
                            # and with the fillet only 1.0 mm of the jaw hangs free instead of 1.9 mm
# SP16T Core Board (parts list 2): 60 x 100 mm board, edge-mount SMA jacks that hang 2.4 mm under the board, 8 on the back long
# edge, 4 on each short edge, the common port in the middle of the front edge, the 2 x 8 control header about 16 mm from the
# back edge. The board stands 2.6 mm over the shelf plate on 4 corner posts
# and 2 ribs, so that the jacks, their legs and the through-hole pins clear the plate; the plate is open under the adapter
# nuts of the short edges.
# x position: the attenuator and the right-angle plug on the common port are 47.25 mm long together (ATT_LEN and RA_BODY in
# rf_cabling.py). The plug ends 1.25 mm before the front wall, the U.FL plugs behind the back edge 2.3 mm before the back wall
SP_X = (-43.5, 16.5)
SP_Y = 50.0
# height: a CM4 heat sink may reach 12.6 mm over the carrier. Its top then stays 0.45 mm under the shelf plate. The one in use (the
# professor's, 14 x 14 mm with its own pad) reaches 11.0 +-0.3 mm, read on two photos of the bought boards. The dupont plugs on the
# header keep 4.4 mm to the lid (3 mm are needed to bend the wires). Upward the hex nut of the adapter on RF6 (y -26.25) limits the
# board: the nut of the plug J2b on splitter 2 is right over it, and with a corner of each nut toward the other 1.5 mm are left
SP_Z0 = -114.4                                  # board underside
SP_ZM = SP_Z0 + 2.1                             # axis of the SMA jacks: 0.5 mm over the top of the board, where the pin of the
                                                # jack lies on the board (0.4 .. 1.0 mm on a photo of the bought board)
# read on the seller's photo taken straight from above (60 x 100 mm board as the scale, about +-0.4 mm) and found again within 1 mm
# on the bought board: 10.5 mm between the back-edge ports, the short-edge ports 14.8 / 25.2 / 35.6 / 46.0 mm from the back edge,
# the header 16.3 mm. The +5 V XH socket sits on the common-port edge, 18 mm from the short edge of RF1..RF4 (y -50, the side of
# the hollow trunnion), and takes its plug from the side
SP_PORTS_B = tuple(-36.75 + 10.5 * k for k in range(8))         # y of the 8 back-edge ports
SP_PORTS_S = tuple(SP_X[0] + d for d in (14.8, 25.2, 35.6, 46.0))   # x of the 4 ports on each short edge
SP_HDR_X = SP_X[0] + 16.0                       # x of the control header centre
SP_PWR_Y = -31.8                                # y of the +5 V socket on the common-port edge
SH_NUTS = (SP_X[0] + 9.0, SP_X[0] + 50.5)       # x range of the shelf openings under the nuts of the short edges
SH_Z0, SH_Z1 = -119.0, -117.0                   # shelf plate (2.6 mm under the board)
SH_X = (-46.0, 27.0)                            # shelf plate x range; it lies on a rest block near each corner (SHELF_BLK)
CLIP_GAP = 0.2                                  # underside of the clips' snap edge over the board top: one 0.2 mm layer

# ---------------------------------------------------------------- box shell, nod drive and base
WALL_T, LID_T = 2.5, 3.0
Z_RIM = Z_TOP - LID_T                       # -91.9 top of the tray walls
FLOOR = Z_BOT + WALL_T                      # -142.65 inside floor of the box
# right drive: 5840 worm gearbox over a NEMA17 (42 x 42 x 48); output shaft on the pivot axis
# numbers from the maker's drawing on the page of the bought item ("Wl5840 single axis size", AliExpress 1005008325671689): body
# 58 x 40 x 26.8; six flat bosses (7.8 mm, four of them with the M6 holes) stand 2.0 mm over each body face (30.8 over them); a
# round boss on the output axis (18.5 mm) stands 2.5 mm over the flat bosses (35.8); the D8 x 15 shaft is counted from the
# round boss, 20.2 mm from the far end; the worm (= motor) axis is 9.15 mm from the far body face. The flat bosses rest on the
# wall and the round boss stands in a recess of the wall, so the shaft ends in the bore of the hub H4 (y 79.5)
GB_PLANE = 97.0                             # y of the wall face that the flat bosses of the gearbox rest on
GB_PAD, GB_BODY, GB_HUB = 2.0, 26.8, 2.5    # flat bosses over the body face, body thickness, round boss over the flat ones
GB_HUB_R, GB_HUB_SEAT = 9.25, 10.2          # round boss: radius on the drawing; radius of its round recess in the wall
GB_SHAFT_END = GB_PLANE - GB_HUB - 15.0     # 79.5: free end of the output shaft, in the bore of the hub H4
GB_TOP, GB_BOT = ZP + 20.2, ZP - 37.8       # -96.825, -154.825
MOTOR_BOT = GB_BOT - 48.0                   # -202.825
MOTOR_Y = GB_PLANE + GB_PAD + GB_BODY - 9.15    # 116.65: motor axis
HUB_FACE = 88.5                             # outer face of the right hub, 0.8 mm from the tower wall (gap gauge T1)
TOWER_R_Y0, TOWER_R_Y1 = 89.3, 141.0        # right tower, wall side .. open side (closed by the cover)
COVER_Y1 = 143.5
TOWER_L_Y0, TOWER_L_Y1 = -91.0, -83.0       # left tower (8 mm), bearing for the hollow trunnion
TRUN_END = -93.5
CLIP_GROOVE = (-91.2, -93.0)                # y range of the clip groove in the trunnion (the clip H6 is -91.35..-92.95)
WIRE_SLOT = 55.0                            # half-angle of the wire slot under the hollow trunnion (wide enough for the +-40 deg nod)
WIRE_SLOT_TOP = 40.0                        # ... narrowing to this at the outer end, so the print needs no long bridge
WIRE_SLOT_Y = (-84.2, -88.4, -90.5)         # y: full width from the box side to the 2nd value, then narrowing to the 3rd
TOWER_GROOVE_X = 4.5                        # half-width of the wire groove under the left bearing (fixed, x -4.5..4.5)
GROOVE_Y1 = -84.0                           # inner end of the groove, the run and the drop hole (1 mm of tower wall left)
WIRE_RUN_Z = (-162.0, -156.0)               # horizontal wire run: floor, roof at the inner side (the roof rises 45 deg
                                            # toward the open face)
WIRE_RUN_X1 = 55.0                          # the run ends over the drop hole
WIRE_DROP_X = (45.0, WIRE_RUN_X1)           # drop hole through the deck into the front strip
B8_PLUG = 1.5                               # depth of the groove-cover plugs in the groove mouth
# top end of the groove cover B8, under the trunnion shaft (r 9, lowest point ZP - 9): the plug ends 1.0 mm and the plate 0.6 mm
# under the shaft. The plate is full width only below the clip H6 (r 13); above that it is a tongue that stands in the opening
# of the clip (x +-6.75), so the clip can only go on with its opening down and does not turn with the head
B8_TOP_PLUG, B8_TOP_TONGUE, B8_TOP_PLATE = ZP - 10.0, ZP - 9.6, ZP - 14.0
B8_TONGUE_X = 6.0                           # half-width of the tongue (0.75 mm from the edges of the clip opening)
# base
# half depth 80: with the cover on, the head leans up to 171 mm in front of the nod axis at +40 deg, and a base of half depth 65
# tipped forward at a 22 deg slope or a 3 N push at the top (weight_torque_tipover.py)
PL_X = 80.0
PL_Y0, PL_Y1 = -94.0, COVER_Y1
BASE_DROP = 30.0                            # lowers the base so that the box clears the deck at +-40 deg and the top of the power
                                            # bank is more than 200 mm under the ring plane
BASE_DEEPER = 4.0                           # extra depth of the base: the power bank bay is 35 mm high
PL_Z0, DECK_Z0, DECK_Z1 = -206.0 - BASE_DROP - BASE_DEEPER, -172.5 - BASE_DROP, -170.0 - BASE_DROP
PL_WALL, PL_FLOOR = 2.4, 2.5
PLAN_R = 18.0                               # plan corner radius of the base
GRIP_C = 6.0                                # 45 deg chamfer along the front and back bottom edges (finger grip)
# screw-on rubber feet (parts list: radio feet 18 x 10 mm)
FOOT_HOLE, FOOT_SEAT_R, FOOT_SEAT_D = 1.7, 9.3, 0.0   # depth 0: the ceiling of a recess would print as a 7.6 mm cantilever
FEET = ((-64.0, -84.0), (64.0, -84.0), (-64.0, 133.0), (64.0, 133.0))   # as far out as the flat bottom allows
FLARE_R = 14.0                              # concave flare where the towers meet the deck
# room for the motor plug. On every photo of the bought set (three views) the connector of the motor looks to the side: with the
# shaft toward the head and the motor down, it looks to the back (-x). Measured on a photo with the drawing as the scale: the
# socket stands about 6 mm and the plug about 8.4 mm over the motor side, 2 to 9 mm over the rear end (the size of a JST PH
# 6-pin). The foot of the right tower is a bell with a pocket on both sides (the front one is for a motor mounted the other way
# round), open to the tray through the deck and to +y, so that the set slides in with its plug on. S-curve from the tower wall
# to the skirt; 45 deg roof inside
PLUG_X, PLUG_Y0 = 37.0, 101.0               # pocket: outer end (|x|), inner end (y); 14 mm beside the motor plug side
PLUG_Z = -192.0                             # height of the pocket at its outer wall (the roof rises 45 deg from there)
BELL_X, BELL_Z = 39.4, (-191.0, -166.0)     # outside of the bell: half width of the skirt, z of its S-curve (foot, top)
# power switch: KCD1-type 2-pin rocker (bezel 21 x 15 mm) on the front face of the tray at the right
# end. Cut-out for a 2.0-3.0 mm panel: 19.6 x 13.0 mm (Wuerth WS-RSTV 21 x 15 drawing: 19.4-19.8 for 2-3 mm panels).
LID_SX, LID_SY, LID_BOSS_R = 61.5, 72.75, 4.5   # lid screws 3.5 mm from both inner walls
LID_BOSS_H = 10.8                           # their height: 1.6 mm under the nut slot, then a 45 deg cone to the corner
LID_BOSS_CUT = 59.0                         # they end at this distance from the middle (0.8 mm beside the screw hole):
                                            # the motor driver goes straight down beside the front right one
SW_Y, SW_CUT_Y, SW_CUT_Z = 106.0, 13.0, 19.6
SW_Z = (PL_Z0 + GRIP_C + DECK_Z0) / 2.0     # middle of the vertical band of the front face
SW_BODY = (24.0, 15.0, 21.0)                # room kept behind the wall for the body + tabs + spade plugs (x depth, y, z)
BAY_X = 39.75                               # battery bay half width (inside)
BAY_Y1 = 82.0                               # bay ends at the motor cavity wall
DOOR_GAP, DOOR_BUMP = 0.3, 0.4              # battery door: bar top under the deck underside; the two bumps press this much
MOTOR_CAV = (-23.0, 23.0, 84.5, TOWER_R_Y1)  # x0, x1, y0, y1 of the motor cavity under the gearbox
GB_POCKET_X = 20.25                         # half-width of the gearbox pocket (58 x 40 profile + 0.25)
# the cavity (x +-23) is full width up to MOTOR_CAV_Z[0] and narrows at 45 deg to the width of the gearbox pocket (x +-20.25) at
# MOTOR_CAV_Z[1]: a flat step there would start in mid-air in the print and cut into the top corners of the NEMA17 (x +-21, top
# GB_BOT). Under the wall in front of the gearbox (y < GB_PLANE) it keeps its full width up to MOTOR_CAV_Z[1] (a 46 mm bridge)
MOTOR_CAV_Z = (GB_BOT + 0.3, GB_BOT + 0.3 + (MOTOR_CAV[1] - GB_POCKET_X))   # -154.525, -151.775
# the roof over the gearbox is a 40.5 mm bridge that sags: 1.2 mm of room for it under a 2 mm roof
GB_ROOF_GAP, GB_ROOF_T = 1.2, 2.0
TOWER_R_TOP = GB_TOP + GB_ROOF_GAP + GB_ROOF_T   # -93.625: top of the right tower (B2)
# the four cover screws stand in the walls beside the gearbox pocket. The first cover was as wide as the tower and had 0.5 to
# 0.7 mm of plastic beside its holes. The open end of the tower and the cover B3 have a rim that stands TOWER_R_RIM out all
# round: 3.3 mm beside the holes, 1.75 mm beside the nuts
TOWER_R_RIM = 3.4
COVER_NUT = (134.0, 136.8)                  # slots for the steel M3 nuts of the cover screws: y range. The nuts go in from the pocket
TOWER_R_RIM_Y = 129.0                       # the rim of the tower is full from here to TOWER_R_Y1 (the screws reach y 131.5)
COVER_PTS = ((-23.4, -101.0), (23.4, -101.0), (-23.4, -150.0), (23.4, -150.0))   # x, z of the cover screws
# the drive must not rattle (the gearbox and the motor weigh 0.57 kg). The wall hole is the right bearing of the nod axis: 8.2 mm
# round, 45 deg pointed top so that it prints without a bridge, 0.4 mm entry chamfer on the gearbox side. It carries the shaft,
# so the drive does not hang in the hub. Two crush ribs on each side wall of the pocket hold the body without a gap (0.15 mm into
# the 40 mm body); without them the body could turn on its shaft in the 0.25 mm gaps
SHAFT_BRG_R = 4.1                           # right bearing in the tower wall: D8 shaft, 0.1 mm gap on the radius
SHAFT_BRG_CH = 0.4                          # entry chamfer on the gearbox side (the bearing is y 89.3..93.9, 4.6 mm long)
GB_RIB_Z = (ZP + 14.0, ZP - 30.0)           # heights of the crush ribs on the pocket side walls (two per wall)
GB_RIB_H = 0.4                              # rib height: tip at x +-19.85, 0.15 mm into the body (58 x 40 x 30.8)
GB_RIB_FLAT = 0.6                           # flat top of a rib (3 layers of 0.2 mm touch the body, 45 deg flanks)
GB_RIB_Y = (97.0, 124.0, 128.0)             # full height from the 1st to the 2nd value, lead-in to the 3rd (insertion side);
                                            # the body itself is y 99.0..125.8
HUB_FRONT_DEG = 345.0                       # second set screw in the hub (0 = +x, 90 = up): front, a little low
# the screws of the two flanges are not evenly spaced: turned by 180 deg (hub, drum ring) or 120 deg (trunnion) a hole is 10 deg off,
# about 3 mm, so each part goes on only one way round. 60 and 240 leave 3 mm of plastic to the M5 nuts in the hub
HUB_SCREW_DEG = (60.0, 135.0, 240.0, 305.0)      # the four screws of the hub on r 17
TRUN_SCREW_DEG = (100.0, 210.0, 330.0)           # the three screws of the trunnion on r 15; its wire slot must face down
TRUN_NUT = 1.0                                   # their nuts lie this deep in the wall: they cannot turn, a finger holds them
# bias cord. Nothing may rattle when the receiver is shaken by hand with every screw tight, or when the motor runs. The worm
# gearbox has 0.5-2 deg of backlash, and gravity on the head changes sign near 0 deg (weight_torque_tipover.py), so the head
# could knock from one flank of the gear to the other. A cord on a drum ring H23 on the hub boss runs down through the motor
# cavity, round two V-groove bearings under the deck and along the back strip of the tray to an extension spring: it pulls the
# head toward -theta (top toward the wall) at every nod, so the gear always rests on the same flank. All of it is hidden in the base
DRUM_R = (13.15, 22.5)                      # drum ring H23: bore on the hub boss (r 13, 0.15 mm), outer rim
DRUM_Y = (BY + 4.0 + 0.1, HUB_FACE - 0.1)   # 82.85..88.4: from the hub flange to 0.9 mm before the tower wall
DRUM_LEAD = 0.8                             # 45 deg chamfer at the foot of the bore: a corner of the M5 nut at 217 deg reaches r 13.5
DRUM_ARC = (112.0, 325.0)                   # C ring; its 147 deg opening leaves a hub screw (60 deg) and both set screws free
DRUM_END = 6.0                              # end block without groove (112..118 deg); the cord's stopper knot sits on its 112 deg face
GROOVE_R, GROOVE_Y = 21.6, (86.0, 86.6)     # cord groove: flat floor, 45 deg roof on the +y side (prints without support)
CORD_D = 0.33                               # PE braided line #4 (0.33 mm, about 20 kg)
CORD_R = GROOVE_R + CORD_D / 2.0                                        # 21.765: cord centre on the drum
CORD_Y = GROOVE_Y[1] + CORD_D / 2.0 - CORD_D / 2.0 * math.sqrt(2.0)     # 86.53: in the corner of the floor and the roof
SLIT = (21.2, 86.05, 86.85)                 # slit through the end block: bottom r, y range (4 layers of 0.2 mm in the print)
KEY_DEG, KEY_W, KEY_R = 160.0, 3.0, 15.0    # key rib on the hub boss (r 13..15); the cord pull keeps the notch on one face
DRUM_POCKET_R, DRUM_POCKET_Y = 3.3, 85.5    # loose pockets in the drum over the heads of the hub screws at 135, 240, 305 deg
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
                                            # (MISUMI AUS10-75). 70 mm of the same wire pulls the same, the cord gets 5 mm longer
ANCHOR_Y = (-35.0, -40.0, -45.0)            # three holes for the far hook; the first is the normal one
ANCHOR_TOP = CORD_Z - 0.72                  # the far hook lies flat on the anchor block (wire centre on the spring axis)
HUB_R, TRUN_FLANGE_R = 22.5, 20.5           # flanges of the hub H4 (screws at r 17) and of the trunnion H5 (r 15): 3.8 mm of
                                            # plastic beside every screw hole; with r 20 and 19 it was only 1.3 and 2.3 mm
# steel nuts take the threads of the drive (a screw that cuts its own thread in PLA wears the hole out and can split a thin wall).
# M5 ball plungers through the hub, set from the back: the nut lies in a hexagon in the back face and stands on the box wall,
# which takes the push of the ball. In front of it the body runs in a tight 5.0 mm hole, so it cannot turn back
PLUNGER_R, PLUNGER_DEG, PLUNGER_HOLE = 9.3, (37.0, 217.0), 2.5
PLUNGER_NUT = (8.2, 4.2)                    # hexagon for an M5 nut (8 mm across the flats, 4 mm high): across the flats, depth
SET_NUT = (5.9, 8.7)                        # slots for the M3 nuts of the set screws, open at the face of the hub: radii from the axis
CAP_NUT = (13.2, 17.5, 4.1)                 # slot for the M5 nut of the plunger in the cap B5: z over the axis, half width
PLUNGER_FREE = 2.7                          # ... and the hole over it: the plunger drops through to the nut
PLUNGER_L = 8.0                             # their body (MISUMI C-BPK5-20P): it goes flush with the hub face, only the ball stands out
PLUNGER_L_MAX = 10.0                        # longest body that fits the 9.75 mm thick hub: flush with its box side, 0.25 mm out of the face
V_HALF = 45.0                               # left bearing: two flats at +-45 deg from the bottom, tangent to r 9.0
GAUGE_T = 0.8                               # gap gauge T1 between the hub face and the tower wall while the set screws are tightened:
                                            # the balls of the hub plungers (1.0 mm proud) go 0.2 mm in with 8 mm bodies, 0.45 with 10
TIE_P4 = (32.0, 112.0)                      # tie point on the tray floor for the motor cable (it then runs on to the front strip)
# press and spring features against rattle (design values, PLA; checked in checks/rattle.py). A face that sets a press across the
# print layers lies on the 0.2 mm layer grid (checked in checks/print_rules.py)
PEG_DZ = 1.7        # twist-ring peg: half height at its root in the r 1.5 fin hole (0.2 mm into the top and the bottom)
PEG_LEAD = 1.5      # ... tapering to PEG_D at the tip over this length, so that the twist pushes it in
SLOT_RIB = 0.2      # fin slots: two ribs on the tab-side face reach 0.2 mm into the 0.15 mm gap (0.05 mm press)
COL_RIB = 0.25      # column holes of the lid (r 6.15) and the centre strip (r 8.15): 3 ribs reach 0.25 mm in (0.1 mm press)
SOF_TRI = 1.15      # soffit pin holes: triangles with this inradius for the r 1.2 pins (0.05 mm press on 3 faces)
SPLIT_GAP = 0.4     # splitter grooves: two pillars per rail stand on the inner face of the rail and end 0.4 mm (2 layers) over
                    # the plane of the jaw, just beside the jaw. They press a 0.65 mm board by 0.25 mm (0.15..0.4 for 0.55..0.8 mm);
                    # its edge shaves them to its own thickness when it slides in. A thicker board needs their tips cut back with
                    # a knife
SPLIT_PIL = (3.0, 1.05, 1.9)    # ... flat length of a tip along x (45 deg ends), y range from the board edge (the jaw ends at 1.0)
BANK_LEAF = (12.0, 28.0, 0.8)    # bank frame B6: 4 leaves in its top: width, root to post centre, nominal press on the bank
BANK_LEAF_X = 20.0               # ... x of the leaf centre lines (on the flat top of the bank, clear of its rounded edges)
BANK_WALL = 3.25                 # ... walls of B6: 8 lines of the 0.4 mm nozzle, so they are solid (3.65 mm is all the room there is)
BANK_FOOT = 4.0                  # ... 45 deg foot of the side walls under the top
BANK_RIB = 3.4                   # ... ribs under the top (1.6 mm over the bank)
BANK_MIDDLE = (-42.0, -6.0)      # ... y of the middle plate, between the ends of the leaves
BANK_SLOPE = (10.0, 50.0)        # ... side walls at the door end: depth under the top, length of the slope down to the floor
DECK_POCKET = 1.5                # pockets in the deck underside over the leaf ends (room for the leaves to bend up)
SHELF_BUMP = 1.2    # SP16T shelf: pads this high on 4 spring tongues press up on the lid pillars (they end LID_PIN_GAP over the plate)
BOARD_PAD = 0.2     # SP16T board: 1-layer pads on the 4 corner posts lift it to the snap edges of the clips
TIE_COIL = (54.0, 5.0)                      # tie point in the front strip for the coiled slack of the motor cable
# power bank (parts list 21, ValueM PD 45W prime 20,000 mAh, seller picture 2026-12-02): 70 x 109 x 28 mm, ports on a
# 70 mm end facing the battery door. A printed sleeve (B6) holds it at the door end of the bay.
BANK = (70.0, 109.0, 28.0)
BANK_Y0 = -79.6                             # port end of the bank (room for the elbow USB-C plug toward the door)
# AR markers: two paper markers in printed holders on the front face of the base,
# 135 mm apart, so that the phone gets the receiver position, heading and tilt (app spec FR-4)
MARK_Y = (-55.0, 80.0)
MARK_Z = -218.0                             # holder z -233.5..-203.5 inside the flat band of the front face
MARK_CARD = 28.0                            # card 28 x 28 mm, ArUco 4x4 marker 18 mm (hardware/ar_markers)
# wall bracket: wall plane 175 mm behind the pivot (the upper fins clear the wall by 10 mm at -40 deg; 120 mm at +-20 deg)
WALL_X = -175.0
BOSS_PTS = ((-68.0, -70.0), (68.0, -70.0), (-68.0, 30.0), (68.0, 30.0), (-68.0, 121.0), (68.0, 121.0))   # near the long edges
PEG_PTS = ((-50.0, 60.0), (50.0, 60.0))
# lever suction cup with an M6 thread (bought part 39), measured in the seller photos to about 2 mm: radius of the cup, height
# of the threaded post over the wall, pin of the lever from the axis of the post, how far the locked cam stands over the post
CUP_R, CUP_POST_H, CUP_PIN, CUP_CAM = 32.5, 28.0, 20.8, 8.5
LEVER_NOTCH = (30.0, 11.5)                  # notch for the upper lever: width, floor over the axis of the bolt

# pegs of the wall bracket W1 and their holes in the tray B1
PEG_R, PEG_TIP = 3.9, 4.1                   # wall-bracket pegs: radius, distance of the 45 deg tip from the axis (toward -x)
PEG_H = 5.0                                 # height of the pegs over the shelf (5.0 mm into the 6.0 mm holes of the tray)
# the pegs lie horizontal in the print and only their root touches the upright shelf face, so the tip line of a peg alone would be
# a 4.8 mm cantilever of one layer. A 45 deg rib under the tip (world -x = print down) carries the whole tip line from the shelf
# face. The tray has a slot of the same shape at the mouth of each peg hole, PEG_SLOT_C wider all round, and a small pad inside
# so that its floor stays closed over the slot
PEG_RIB_T, PEG_SLOT_C = 1.6, 0.3

# head floor: every loose part has a seat. WAGO 221-415 (WAGO datasheet: 30 mm along the 5 poles,
# 18.6 mm deep along the wires, 8.4 mm high). A, B, C in a row with the wire entries toward +y, D across the wiring
# band with its entries toward -y (four in one row do not fit the 130 mm box)
WAGO_W, WAGO_D, WAGO_H = 30.0, 18.6, 8.4
# A stands 3.5 mm further toward +y than B and C: the cable of pigtail B turns behind it (PIG_B)
WAGO_POS = {"A": (-62.5, -11.5, 1), "B": (-29.7, -15.0, 1), "C": (3.1, -15.0, 1), "D": (4.0, 28.0, -1)}   # x0, y0, entries +y / -y
WAGO_A_CUT = -50.0                          # its back wall starts at this x: the shrink tube of pigtail B turns in the gap
# the driver end of the bought motor cable is four bare wires (seen on the part). Each one
# meets a cut dupont jumper in a WAGO 221-412 (13.2 mm wide, 18.6 deep, 8.4 high). Two stacks of two stand between the buck
# and the right wall, both with the entries toward +x; the wires of the first stack turn up in front of the second one
MWAGO = (13.3, 18.8, 8.4)                   # pocket width (0.2 mm crush ribs on both sides), depth, height of one connector
MWAGO_Y0 = 59.8                             # y of the pocket side next to the buck
MWAGO_X = (-64.9, -35.6)                    # closed (back) end of the two stacks
MWAGO_H = 13.0                              # height of the pocket walls: the upper connector is held over 4.6 mm
# potted 5 V buck (parts list 15). The seller's drawing (RCNUN WG-1224S05xx) gives 63 x 32 x 18 mm over the ears, a 46 mm body and
# two ears at the bottom with 4 mm slots 54 mm apart; the four wires leave one long side at the bottom. The buck stands on two
# 3 mm pads, and two steel M3 x 10 go through the ear slots into nuts pressed into the pads from under the floor. Wires
# toward -y (the WAGO row)
BUCK = (63.0, 32.0, 18.0, 46.0, 54.0)       # length over the ears, width, height, body length, slot spacing
BUCK_C = (-31.5, 41.0)                      # centre (ears along x); its y leaves room for MWAGO
BUCK_EAR_T, BUCK_PAD = 4.5, 3.0             # ear thickness (drawing estimate, measure on arrival), pad height
BUCK_ROOM = (-64.5, 1.5, 23.5, 58.5)        # x0, x1, y0, y1 kept free round the buck (0.75 mm or more on every side)
TIE_W, TIE_D = 3.6, 1.4                     # tie channel width and depth (ties up to 3.6 x 1.3 mm)
ADXL_BOARD = (5.0, 25.4, 49.1, 64.9)        # GY-291 20.4 x 15.8 mm, holes 3 mm, 15 mm apart (seller text)
ADXL_HOLES = ((7.7, 62.4), (22.7, 62.4))
ADXL_SO = 2.0                               # standoffs; plastic M3 x 6 into nuts pressed into the floor from below

# air vents of the box: upright slots with round ends (estimate_box_temperature.py says how warm the box gets with
# them). Cool air comes in through a low row in the back and the left wall and through two rows in the floor: under
# the CM4 and in front of the WAGO 221-415. Warm air leaves through a high row in the back wall and both side walls:
# with the cover on, the holes of the lid do not lead outside. The front wall has only the window (WIN_Y), and at
# the right wall the motor driver and the motor WAGO would stand in front of a low row. The slots keep clear of the
# hub, the trunnion flange, the rest blocks of the shelf (SHELF_BLK) and the lid bosses. If the box still gets too
# warm, a 40 mm fan (holes 32 mm apart) can be screwed on from outside: its M3 screws go through the slots of the
# back wall (five pitches apart)
VENT_W, VENT_PITCH = 4.0, 6.5
VENT_LO, VENT_HI = (-140.5, -122.5), (-111.5, -97.0)        # z of the two rows (5.1 mm of wall left under the rim)
VENT_BACK_Y = tuple(VENT_PITCH * k for k in range(-8, 9))           # back wall, low row: y of the slots
VENT_LEFT_X = tuple(s * x for s in (-1, 1) for x in (31.0, 37.5, 50.5, 57.0))               # left wall, low row: x of the slots
VENT_SIDE_X = tuple(s * x for s in (-1, 1) for x in (24.5, 31.0, 37.5, 44.0, 50.5))         # both side walls, high row
VENT_HIGH_Y = tuple(VENT_PITCH * k for k in range(-9, 10))          # back wall, high row: one more slot at each end
VENT_FLOOR = ((-25.0, 11.0), tuple(-62.0 + 6.0 * k for k in range(6)), 2.5)                 # floor: x range, y of the slots, width
# and under the loose wires in front of the WAGO 221-415, across the box: y range, x of the slots, width
VENT_FLOOR_MID = ((9.5, 25.5), tuple(-57.0 + 6.0 * k for k in range(15)), 2.5)
# pigtail B and attenuator 2 lie on the floor against the back wall and go down along it (y range): no low slots
# there (they would be behind these parts anyway) and no ribs. The window cover has slots instead (WIN_VENT)
VENT_PIG = (-54.0, -24.0)
VENT_LOW_Y = tuple(y for y in VENT_BACK_Y if not VENT_PIG[0] < y < VENT_PIG[1])
# a grid of ribs inside the back wall (depth, width): one on every web between the low slots, a band over them (z,
# its ends in y), a band under the rim (its lower side) and between the two bands a rib on each web that no cable of
# the SP16T bends up along (y range, on both sides of the middle). Beside the buck (BUCK_ROOM) there are no low
# ribs, and the band starts over it
VENT_RIB = (1.4, 2.5, (-122.0, -115.0), (-23.5, 50.0), -96.9)
VENT_RIB_HI = ((2.0, 3.5), (8.5, 11.0), (21.5, 24.0), (28.0, 30.5), (41.0, 43.5), (47.5, 50.0))

# window in the front wall: with the lid on, a LAN cable and a USB plug still reach the sockets of the CM4 board
# (LAN y -36.4..-20.4, USB-A y -53.9..-38.9, z up to -116). Under the LAN plug there is room for the flat
# screwdriver that presses its latch. The upper corners are cut at 45 deg, so the box prints without support. A
# cover (H24) closes the window
WIN_Y, WIN_Z, WIN_CUT = (-57.0, -19.5), (-138.0, -110.5), 6.0
# ribs inside the front wall: y0, y1, depth, z of the lower end (the cable U1 runs along the floor under the first)
WIN_RIBS = ((-19.5, -14.6, 2.5, -137.4), (-62.0, -59.5, 1.5, -134.0), (7.5, 10.5, 2.5, -140.0))
# the front wall is thicker inside: by how much, y range (not where the USB plug goes down). Beside the J3 plug of
# the shelf (y range, above this z) it is less, so 0.8 mm of air is left
WIN_THICK, WIN_THIN = (0.8, (-37.0, 60.0)), (0.4, (-14.0, 4.2), -116.5)
WIN_HOOK = (-17.9, (-126.3, -117.6))        # recess in both for the hook of the cover (it holds behind the wall): y, z
WIN_VENT = (4.0, 6.5, (-134.0, -120.0), 5)  # slots of the cover: width, pitch, z range, number
# TMC2209 cradle
TMC_SEAT = (37.85, 58.95, 57.95, 74.05)     # seat of its board: beside the lid boss, so the board goes straight down
TMC_RIBS = ((-4.0, -2.8), (2.8, 4.0))       # x of the two ribs under the TMC2209, from the seat centre
TMC_RIB_HALF = 4.6                          # the ribs touch the board within this of the seat centre in y (pin rows at 6.35)
TMC_LUG = (28.9, 67.5)                      # x0 of the lug, y of the hold-down finger (nearer the EN row, away from the
                                            # extra pin at the VM corner)
# read on two straight photos of the bought MKS TMC2209 V2.0 (its 2.54 mm pin grid as the scale): the board is about
# 19.7 x 14.9 mm, the trimmer reaches 3.4 mm in from the short edge, and two single pins stand on the chip side in the
# column of VM and EN, three and four steps from the motor row
TMC_SINGLE = ((39.51, 67.27), (39.51, 69.81))
TMC_SPACER_TOP = 14.1                       # top of the pin spacers over the floor: ribs 10.0 + board 1.6 + spacer 2.5

# CM4-IO-BASE-A (Waveshare drawing): 85 x 56 mm, holes 58 x 49. Its x leaves room for the plugs at both ends: the right-angle USB-C
# power plug (U2) toward -x and the right-angle USB-A plug of the Pico cable (U1) toward +x
CARRIER = (-39.0, 46.0, -74.0, -18.0)
CARRIER_HOLES = ((-35.5, -70.5), (22.5, -70.5), (-35.5, -21.5), (22.5, -21.5))
# its posts, z over the floor: M3 x 10 through the board (its holes are 3.2 to 3.5 mm wide on the bought one) into a steel nut in
# a slot. Under the board a post has the 6 mm of the bare ring round the hole (solder and small parts start right beside it) and
# widens at 45 deg to the slot
CARRIER_POST = (9.0, 3.0, 7.0)              # top (underside of the board), radius of the neck, where it starts to widen
CARRIER_NUT = (2.7, 5.5)                    # slot for the nut, open toward the middle of the board
SHELF_BLK = ((20.0, 27.5), (-46.0, -40.0))  # x of the rest blocks of the shelf on both side walls: over CAM1 and the
                                            # slide switch, and behind the carrier screw at x -35.5 (a 9 mm driver fits)
SHELF_LEDGE = 2.0                           # how far the front support at the left wall stands out: the CM4 board
                                            # (y -74) passes it on its way straight down, and so does the driver of the
                                            # carrier screw (22.5, -70.5)
# the four spring tongues of the shelf, one near each corner: (x, y) where the lid pillar presses, x range, y range, side of the
# root. The two at the -y side stand clear of the wall: the jumpers J3 and J4 run along that wall and turn in the corner
SHELF_SPRINGS = (((24.4, -62.0), (14.0, SH_X[1]), (-64.25, -59.75), "x0"),
                 ((-40.4, -60.0), (-42.65, -38.15), (-70.25, -57.0), "y0"),
                 ((24.4, 69.5), (14.0, SH_X[1]), (67.5, 71.5), "x0"),
                 ((-43.4, 69.5), (SH_X[0], -34.0), (67.5, 71.5), "x1"))
SHELF_PINS = tuple(q[0] for q in SHELF_SPRINGS)     # where the lid pillars press on the shelf
SHELF_STOP = 0.3                            # gap between the shelf ends and the ridges on the blocks that keep it in place in x
CM4_SINK = 12.6                             # highest top of the CM4 heat sink over the carrier top (see SP_Z0)
PICO_SO = 6.0                               # Pico H standoffs (board upside down, micro-USB plug under it)
# under the carrier: Waveshare M.2 M-key -> A-key adapter (parts list 19, Waveshare size drawing):
# 22.5 mm wide, 80 mm long, break lines at 51 mm (through the "2242" ring) and 60 mm, A-key socket
# 11.5 mm and the AX210 stud 42 mm from the gold fingers; made for 2260/2280 M-key slots. The CM4-IO-BASE-A slot is on
# the underside. The adapter is broken at the 51 mm line; its tail then rests on a floor post: the socket spring presses it down
# onto the post, tilted by about 2 deg, and the AX210 + its MHF4 plugs hang under it over a 1.6 mm pocket in the floor.
# read on a photo of the bought boards from below (the four holes of the carrier as the scale, about +-0.5 mm): the gold fingers
# end 61.9 mm from the USB-C edge, the axis of the adapter runs 26.6 mm from the 40-pin edge there and 27.2 mm at its tail. The
# side with the parts lies 3.2 mm under the carrier at the socket, the AX210 5.0..5.5 mm, its shield 6.7 mm (9 mm to the floor).
# The white 2-pin socket of the adapter (3 mm high) ends 22.4 mm from the 40-pin edge, 1.6 mm beside the post
M2_U0, M2_V, M2_LEN, M2_W = 61.9, 26.6, 51.0, 22.5   # gold-finger edge u, axis v (u from the USB-C edge, v from the 40-pin edge)
# No screw joins the adapter to the carrier: its nut (42 mm from the contacts) lies 0.7 mm beside the "2242" nut of the board (read on the
# same photo, +-0.5 mm) and both have a thread. The short screw of the card only holds the AX210 on the adapter. So the post has a ridge
# behind the broken end that keeps the adapter from walking out of the socket; the tail swings up in front of it when the board goes down
M2_POST = (-31.0, -24.0, -48.0, -42.0, 4.0)          # tail post x0, x1, y0, y1, top above the floor
M2_STOP = (-29.1, 5.8, 0.8)                          # ridge at its back end: front face x, top above the floor, 45 deg lead
AX_POCKET = (-23.0, 14.0, -57.0, -31.0, 1.6)         # x0, x1, y0, y1, depth (0.9 mm floor left, the vents stay open)

# the lid holds the shelf down with four pillars, one near each corner (SHELF_PINS), so the shelf needs no screw and can be put in
# after the antenna cables are on the SP16T. It goes straight down: the box has no room to slide it
LID_PIN_R, LID_PIN_GAP = 3.5, 1.1        # pillar end over the plate (print z 27.0, on the layer grid); the shelf tongues press up on it
# base front strip: PD trigger (parts list 14; seller text: board 11 x 28 mm, USB-C at one end, a 2-pole screw
# terminal at the other) between two low walls, one cable tie over its middle through a floor channel; USB-C toward
# the battery door, so that the straight plug of P1 and its bend fit before the deck boss; WAGO E in a pocket
PD_BOARD = (11.0, 29.0)                     # board width, length with the USB-C overhang
PD_C = (49.5, -35.0)                        # centre of the board
PD_ROOM = (PD_C[0] - 6.0, PD_C[0] + 6.0, PD_C[1] - 15.0, PD_C[1] + 15.0)
PD_TIE_Y = PD_C[1]
WAGO_E = (43.0, 56.3, 70.0, 88.6)             # 13.3 mm pocket for the 13.2 mm 221-412 (WAGO data sheet)

# ---------------------------------------------------------------- head cover
# A thin PLA shell over the antenna head. It moves nothing that the simulations use (antennas, cables, metal, box outside). Its
# effect on the antenna responses is calculated in simulation/결과_머리_덮개.md
COV_R_IN = 72.5                     # inside radius: the fin tails reach r 70.46, the ring plates r 70
COV_WALL = 1.2                      # three 0.4 mm lines (style "rib": 0.925..1.475, mean 1.2)
COV_ROOF_IN, COV_ROOF = 60.0, 1.2   # roof underside (upper film tips reach z 53.2, upper fins 54.78), roof thickness
COV_BEVEL_T = 0.8                   # thickness of the top bevel, normal to it (two lines; keeps 1 mm to the fin corners)
COV_WALL_GAP = 10.2                 # wall-bracket rule 10 mm to the wall plane at nod -40: the bevel follows the 10.2 mm line
COV_RIBS, COV_RIB_H = 120, 0.55     # style "rib": number of fine vertical ribs, their depth
COV_STYLE = "rib"                   # "rib" (the printed one) | "round" (plain, used by the checks)
# the shell flares out below the belt line into a skirt that joins the drum to the box. Its foot is a rounded rectangle that
# covers the whole lid (0.5 mm proud of the box sides, 7 mm over its front and back, where the drum is wider than the box), cut by
# a 45 deg cone that ends at the rib tips. The skirt is the same 1.2 mm shell as the drum (not a solid block): under the belt line
# the plastic only moves away from the films (the calculation with a skirt gave the same result as the straight drum). Printed
# upside down the cone is a 45 deg overhang. The four lid screws (plastic M3 x 15) go through bosses in its corners and hold cover +
# lid, so the cover needs no screws or nuts of its own. All of the skirt is outside r 72.5 and below z -56.9 (the lowest film
# tips are at z -52.4, r 61).
COV_SK_X, COV_SK_Y, COV_SK_R = 74.5, 79.25, 15.5    # foot outline: half sizes, corner radius
COV_SK_H = 32.0                     # skirt height (the cone leaves a 4 mm upright band at the corners)
COV_LIP_X = 66.5                    # under the front and back eaves a 45 deg lip closes the foot in to here (1 mm onto the lid)
COV_LIP_Y = 72.0                    # the same along the two sides, as far as the bore r 72.5 lets it
COV_BOSS_R = 6.0                    # corner bosses round the wells (= the plan corner radius of the lid)
COV_WELL_R = 3.6                    # wells over the lid screws (pan heads up to 6 mm)
COV_WELL_LEAN = 14.0                # deg: the wells open away from the drum, which stands in the way of the hand on the driver
COV_SEAT = 0.6                      # material under the 45 deg head seat
COV_EMB = ((21.0, 24.0), (10.5, 12.75), 4.5, 0.4)   # roof emblem: two rings, dot radius, depth (as the box front, x 1.5)
# two soffit strips (H22) close the crescents between the lid edge (x +-67.5) and the inside of the cover (r 72.5) at
# the front and the back; they lie on the lid (two pins each in blind holes of the lid top) and their arc is caught
# under the foot of the cover. Nothing of them shows below the foot plane.
SOF_T, SOF_R, SOF_X = 1.0, 73.6, 57.0              # thickness, outer arc radius (1.1 mm under the foot), inner straight edge (the rail buttress ends at x -56)
SOF_Y = 43.0                                       # blunt ends
SOF_PIN = (61.5, 18.0, 1.2, 1.7)                   # pins under the strip: x, +-y, radius, length (lid holes r 1.4 x 2.0 deep)
