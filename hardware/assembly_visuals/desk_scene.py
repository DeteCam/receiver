"""Puts everything of the bench tests into the scene (scene_items.SCENE), as it lies when the test runs.  Every item belongs to a
rig that desk_play.pose() can move; what has none stays where it is."""
import numpy as np
from vtk.util.numpy_support import numpy_to_vtk

import vtk

import desk_parts as D
import parts_boards as B
import studio
from desk_play import add_cable, add_wave
from parts_common import Body, frame
from scene_items import add_body

FLOOR = D.Z_DESK - 730.0
ANTENNAS = np.array([D.BOX[0] - 24.0, D.BOX_Y, D.JACK_Z + 90.0])      # the middle between the two antennas
ROUTER = np.array([330.0, ANTENNAS[1] - 2100.0, FLOOR + 900.0])
LENS = np.array([0.0, 37.0, 72.0])                                    # of the camera, above the middle of its foot
SCREW = (D.AX1 - 41.7, D.AY1 - 11.45)
PORT = (D.JACKS["A"][0] - 9.75, D.JACKS["A"][1], D.JACK_Z)
CABLE = (0.05, 0.05, 0.055)


def picture(name, img):
    """Makes a drawn picture known to studio.picture(), as if it were a file of the textures."""
    a = np.ascontiguousarray(np.asarray(img.convert("RGB"))[::-1])
    data = vtk.vtkImageData()
    data.SetDimensions(a.shape[1], a.shape[0], 1)
    data.GetPointData().SetScalars(numpy_to_vtk(a.reshape(-1, 3), deep=True))
    tex = vtk.vtkTexture()
    tex.UseSRGBColorSpaceOn()
    tex.SetInputData(data)
    tex.InterpolateOn()
    tex.MipmapOn()
    studio._pictures[name] = tex


def camera_at(metres):
    """Where the foot of the camera stands when its lens is that far from the antennas."""
    return np.array([ANTENNAS[0], ANTENNAS[1] - 1000.0 * metres, D.Z_DESK]) - [0.0, LENS[1], 0.0]


def item(name, body, rig=None):
    it = add_body(name, body)
    it.rig = rig
    return it


def build(screen, idle):
    """screen, idle: the pictures on the laptop while it shows a test, and else (PIL)."""
    picture("laptop", screen)
    picture("laptop_idle", idle)
    item("desk", D.desk(-420.0, 660.0, -420.0, 560.0, FLOOR))
    item("room", D.room(-5000.0, 720.0, -9000.0, 3500.0, FLOOR, 2600.0))
    item("books", D.book(-62.0, 92.0, -26.0, 96.0, (0.17, 0.33, 0.55), 1).put(D.book(-62.0, 92.0, -188.0, -66.0, (0.56, 0.20, 0.18), -1)))
    item("board", B.carrier().put(B.hdr40_pins()), "board")
    item("cm4", B.cm4(), "cm4")
    item("sink", B.heatsink(), "sink")
    item("memory", D.memory_card(), "memory")
    item("adapter", D.adapter(), "kit")
    item("card", D.wireless_card(), "card")
    item("screw", D.card_screw(), "screw")
    item("driver", D.screwdriver(), "driver")
    item("tape", D.board_tape(), "board")
    item("box", D.holder_box())
    item("bracket", D.bracket().put(D.bracket_jack(), frame(D.JACKS["A"], (-1.0, 0.0, 0.0))).put(D.bracket_jack(), frame(D.JACKS["B"], (-1.0, 0.0, 0.0))), "bracket")
    item("bracket_tapes", D.bracket_tapes(), "bracket")
    z = D.CARD[2] - 0.6
    ways = {"A": [(-22.0, -48.2, z), (-42.0, -48.4, z - 1.0), (-64.0, -51.0, z - 3.0), (-86.0, -68.0, z + 8.0), (-101.0, -98.0, -114.0), (-103.0, -126.0, -110.0)],
            "B": [(-22.0, -52.75, z), (-42.0, -53.2, z - 1.0), (-62.0, -57.0, z - 3.0), (-79.0, -80.0, z + 6.0), (-90.0, -112.0, -113.0), (-99.0, -160.0, -110.5)]}
    for nm in "AB":
        x, y, zj = D.JACKS[nm]
        item("plug_" + nm, D.snap_plug(nm), "plug_" + nm)
        add_cable("cable_" + nm, ways[nm] + [(x + 25.0, y - 0.5, zj), (x + 14.6, y, zj)], 0.6, CABLE, "plug_" + nm, "bracket", held=5.0, loose=0.85)
        at = frame(D.JACKS[nm], (-1.0, 0.0, 0.0))
        item("foot_" + nm, Body().put(D.antenna_foot(), at), "foot_" + nm)
        item("stick_" + nm, Body().put(D.antenna_stick(), at), "stick_" + nm)

    x, y, zp = D.POWER_AT
    item("power", D.power_plug(), "power")
    item("strip", D.socket_strip(40.0, 190.0, 3))
    top = D.Z_DESK + 38.0 + 54.0
    CHARGER[:] = 40.0, 190.0, top
    item("charger", Body().put(D.charger(), frame(CHARGER, (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0))), "charger")
    add_cable("power_cable", [(x - 19.0, y, zp), (x - 40.0, y, zp - 4.0), (x - 72.0, y + 12.0, D.Z_DESK + 3.0), (x - 92.0, y + 60.0, D.Z_DESK + 2.0),
                              (x - 80.0, y + 140.0, D.Z_DESK + 2.0), (x - 20.0, 175.0, D.Z_DESK + 2.0), (12.0, 200.0, D.Z_DESK + 60.0), (32.0, 194.0, top + 34.0),
                              (40.0, 190.0, top + 22.0), (40.0, 190.0, top - 1.0)], 1.7, (0.93, 0.93, 0.92), "power", "charger", held=6.0, loose=0.45)
    x, y, zl = D.LAN_AT
    item("lan", D.lan_plug(), "lan")
    add_cable("lan_cable", [(x + 14.0, y, zl), (x + 40.0, y - 2.0, zl - 5.0), (x + 80.0, y - 20.0, D.Z_DESK + 4.0), (x + 170.0, y - 110.0, D.Z_DESK + 3.0),
                            (520.0, -250.0, D.Z_DESK + 3.0), (664.0, -300.0, D.Z_DESK - 2.0), (690.0, -330.0, D.Z_DESK - 120.0), (700.0, -600.0, FLOOR + 60.0),
                            (700.0, ROUTER[1] + 420.0, FLOOR + 40.0), (640.0, ROUTER[1] + 330.0, FLOOR + 500.0), (560.0, ROUTER[1] + 190.0, ROUTER[2] + 30.0),
                            (470.0, ROUTER[1] + 60.0, ROUTER[2] + 14.0), (400.0, ROUTER[1] + 30.0, ROUTER[2] + 14.0)], 2.6, (0.16, 0.36, 0.70), "lan", held=6.0, loose=0.12)
    item("laptop", D.laptop("laptop"))
    item("laptop_idle", D.laptop("laptop_idle"))
    item("reader", Body().put(D.card_reader(), frame(READER, (0.0, -1.0, 0.0), (0.0, 0.0, 1.0))), "reader")
    item("reader_card", Body().put(MEMORY_FLAT, frame((READER[0], READER[1] + 46.0, READER[2]), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))), "reader_card")
    item("router", D.router(ROUTER))
    item("shelf", D.shelf(ROUTER[0] - 130.0, 700.0, ROUTER[1] - 260.0, ROUTER[1] + 260.0, ROUTER[2], FLOOR))
    item("camera", D.camera_on_stand(0.0, 0.0, 0.0, FLOOR - D.Z_DESK), "camera")
    item("person", D.person(), "person")
    item("roll", Body().put(D.tape_roll(), frame((-300.0, -62.0, D.Z_DESK), (1.0, 0.0, 0.0))), "roll")
    low = D.Z_DESK + 2.0
    add_cable("power_cable_laid", [(-179.0, -190.0, low + 1.5), (-190.0, -191.0, low), (-202.0, -204.0, low), (-190.0, -222.0, low), (-158.0, -228.0, low),
                                   (-124.0, -214.0, low), (-110.0, -180.0, low), (-122.0, -146.0, low + 5.0), (-138.0, -130.0, low + 13.0), (-140.0, -101.0, low + 13.0)],
              1.7, (0.93, 0.93, 0.92))
    a = np.linspace(0.0, 2 * np.pi * 3.2, 60)
    add_cable("lan_cable_laid", np.vstack([[(-262.0, -190.0, low + 1.0), (-282.0, -193.0, low + 1.0)],
                                           np.column_stack([-300.0 + 36.0 * np.cos(a + 0.6), -150.0 - 36.0 * np.sin(a + 0.6), low + 1.0 + 0.55 * a])]), 2.6, (0.16, 0.36, 0.70))
    for i in range(WAVES):
        add_wave(f"wave{i}")


def lay_cables(name, plugs, over, bracket):
    """The antenna cables again, for a step in which the plugs and the bracket lie on the desk.  plugs: {"A", "B"} -> the ends of
    the cables; over: the height that they have to clear next to them; bracket: how far it is from its place on the box.  They
    move with the rigs hose_A and hose_B."""
    for nm, far, wide in (("A", 0.0, 0.0), ("B", 10.0, 7.0)):
        p, j = np.asarray(plugs[nm], float), np.array(D.JACKS[nm]) + bracket
        low = D.Z_DESK + 2.0
        way = [p, p + [-6.0, -0.3, 0.6], p + [-11.0 - wide, -6.0 - wide, 2.0], [p[0] - 7.0 - wide, p[1] - 17.0 - wide, over + 2.0],
               [p[0] + 5.0, p[1] - 31.0 - 0.5 * wide, 0.7 * over + 0.3 * low], [j[0] + 50.0 + far, 0.55 * (p[1] - 31.0) + 0.45 * j[1], low],
               [j[0] + 46.0 + far, j[1] + 10.0, low + 4.0], [j[0] + 28.0, j[1], j[2]], [j[0] + 14.6, j[1], j[2]]]
        add_cable(f"{name}_{nm}", way, 0.6, CABLE, "hose_" + nm, held=5.0, loose=0.5)


CHARGER = np.zeros(3)                                                  # its end with the cable
BRACKET_WORK = np.array([-100.0, 66.0, D.Z_DESK - D.JACK_Z + 9.0])      # from the box to where the bracket lies on its edge on the desk
WAVES = 7
READER = (D.LAPTOP[0] + 60.0, D.LAPTOP[1] + 162.6, D.Z_DESK + 8.5)    # the USB socket on the left side of the laptop
MEMORY_FLAT = Body().put(D.memory_card(), (np.diag([1.0, -1.0, -1.0]), np.array([-D.SD_AT[0] - 7.5, D.SD_AT[1] - 5.5, D.SD_AT[2] + 0.4])))
