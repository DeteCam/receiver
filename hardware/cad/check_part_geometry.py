"""Geometry checks of the printed parts [CAD check, design values, nothing measured]. Runs the checks of checks/ in this order:

A  the frame holds the 16 film antennas, the reference antenna, the box and the nod axis where receiver_geometry.py (and so the
   simulations) has them; plastic, cables and metal keep their distance to the films (checks/antenna_layout.py); every bought part
   finds its room in the base (checks/base_rooms.py); gearbox, bias cord and bearings (checks/nod_drive.py); the way of the six
   wires from the head to the base (checks/wire_path.py)
B  the head swept from -40 to +40 deg keeps 3 mm from the base, except the bearings, and 10 mm from the wall
   (checks/nod_sweep.py). This section takes most of the time
C  every part gets to its place past all that stands there by then (checks/ways_in.py); the head goes together without glue:
   no overlap, fins and twist rings go in, screws and nuts fit, bought parts find their room (checks/assembly_fit.py), RF
   connectors and cables fit (checks/rf_fit.py), the air vents of the box go through and are large enough (checks/vents.py),
   fit gaps on the print layers and plastic beside the loaded screws (checks/print_rules.py), room for the screws that carry
   load and for the levers of the suction cups (checks/screw_rooms.py)
D  the head cover stands on the lid only and slides on over the finished head (checks/cover_fit.py)
E  every STL is closed, fits the printer and holds all its parts (checks/print_rules.py)
F  weight, nod torque against the motor, tipping, load on the wall bracket (checks/stability.py, weight_torque_tipover.py)
G  presses and springs that keep every loose part from rattling (checks/rattle.py)

Run:  python3 hardware/cad/check_part_geometry.py [A] [B] [C] [D] [E] [F] [G]     (no letter = all)
Exit code 1 if a check fails. WARN lines wait for a decision or a measurement and do not fail."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import printed_parts as P  # noqa: E402
from checks import (antenna_layout, assembly_fit, base_rooms, cover_fit, nod_drive, nod_sweep, print_rules, rattle,  # noqa: E402
                    rf_fit, screw_rooms, stability, vents, ways_in, wire_path)
from checks.bought_parts import head_rooms  # noqa: E402
from checks.common import FAILS, WARNS, clearance_world, film_grids  # noqa: E402


def section_a(W):
    print("A. antenna geometry (sim layout xrk2j via receiver_geometry.py), clearances, metal")
    allfilm = np.concatenate(film_grids())
    antenna_layout.antennas_and_box(W)
    antenna_layout.film_and_cable_gaps(W, allfilm)
    antenna_layout.metal_to_films(allfilm)
    base_rooms.power_bank(W)
    base_rooms.motor_plug(W)
    base_rooms.loose_parts(W)
    base_rooms.ar_markers(W)
    nod_drive.drive_checks(W)
    nod_drive.bias_checks(W)
    base_rooms.motor_cavity(W)
    wire_path.wire_path_checks(W)
    print_rules.base_fix_checks(W)
    antenna_layout.base_plastic_to_films(W, allfilm)


def section_c(W):
    print("C. assembly fit at nod 0 (no glue: twist rings, screws, seats)")
    ways_in.ways_in(W)
    rooms = head_rooms()
    assembly_fit.antenna_frame(W)
    assembly_fit.head_box_parts(W, rooms)
    rf_fit.rf_checks(W, rooms)
    rf_fit.cable_checks(W, rooms)
    assembly_fit.lid_pillars(W)
    vents.vent_checks(W)
    print_rules.layer_checks(W)
    print_rules.screw_edge_checks(W)
    screw_rooms.screw_checks(W)
    screw_rooms.cup_checks(W)


def main():
    secs = set(a.upper() for a in sys.argv[1:]) or set("ABCDEFG")
    W = P.all_world()                                   # the parts as printed
    Wc = clearance_world(W)                             # the same without the features that press on purpose
    if "A" in secs:
        section_a(Wc)
    if "B" in secs:
        nod_sweep.section_b(Wc)
    if "C" in secs:
        section_c(Wc)
    if "D" in secs:
        cover_fit.cover_checks(Wc)
    if "E" in secs:
        print_rules.stl_files(W)
    if "F" in secs:
        stability.stability_checks()
    if "G" in secs:
        rattle.rattle_checks(W, Wc)
    print("WARN:", WARNS if WARNS else "none")
    print("FAILED:", FAILS if FAILS else "none")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
