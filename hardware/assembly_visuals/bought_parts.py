"""All bought parts of the receiver as 3-D bodies that look like the ones on their seller pages, under the names of the scene.

The parts themselves are in parts_boards.py (boards), parts_power.py (power), parts_radio.py (radio) and parts_drive.py
(gearbox, motor, feet, suction cups); parts_common.py has what they share (Body, colours, places).  parts() gives every part
that stands still in the receiver under the name it has in make_assembly_video.py; the wires and cables between them are drawn
there.  Sizes and places are those of hardware/cad (printed_parts.py, check_part_geometry.py); shapes smaller than those are
read off the photos and only draw the picture."""
from parts_common import (ADXL_PINS, BLACK, CAST, CM4, CREAM, CX0, CX1, CY0, CY1, DARK, EDGE_BLUE, EDGE_FR4, EDGE_GREEN, FLOOR,
                          GOLD, HDR, HOLE, LEVER, NYLON, O, P, PIN, PTFE, RG316, RUBBER, SILVER, SINK_TOP, STEEL, TMC_ROW1,
                          TMC_ROW2, X, XH_AXIS, XH_D, XH_H, XH_IN, XH_W, XH_Y, Z, Z_ADXL, Z_CARRIER, Z_CM4, Z_CTOP, Z_PICO, Z_SHELF,
                          Z_TMC, ZP, adxl_pin, along_x, angle_plug, arrays, attenuator, block, board, Body, edge_jack, Face, frame,
                          hdr40_pin, header, hex_body, jack_mouth, lettering, loft, moved_body, pico_pin, pillow, pin, pin_block,
                          pins, relief_rings, screw_slot, sp_pin, sp_ports, surface_polydata, thread, tmc_pin, ufl_adapter,
                          usb_a_shell, usb_c_shell)  # noqa: F401
from parts_boards import (HDR40, TMC_BOARD, adxl, adxl_pins, ax210, carrier, cm4, fpc, hdmi, hdr40_pins, heatsink, pico, pico_pins,
                          adapter_tail, microsd, pig_plugs, pig_sma, pigtail_jack, pigtails, rj45, tmc, tmc_pins, usb_a_pair)  # noqa: F401
from parts_power import (BANK_PORTS, BUCK_LEADS, CAP_GAP, CAP_L, CAP_PITCH, CAP_PORTS, CAP_R, MOTOR_NUTS, ORANGE, PD_GREEN, PD_PORT,
                         PD_SCREWS, PD_WIRES, PD_X0, PD_Y0, PD_Z1, SLEEVE, U2_AXIS, Z_BASE, _pd_faces, bank, bank_port, buck, cap,
                         cap_axis, cap_stripe, dip, lever_nut, motor_nut, p1_elbow, p1_straight, pdtrig, pswitch, pswitch_tabs,
                         usb_pico_ways, usb_plug_a, usb_plug_micro, usbc_plug, wago, wago_entry, wago_port)  # noqa: F401
from power_cable import bank_at_door, cable_p1, cable_p1_in, cable_p1_out, table_bank, table_cable, tape_strips
from parts_radio import (SP_SCREWS, adapters, att1, att2, film, jumper_plugs, sp16t, sp16t_sma, sp_jack_frames, sp_pins, splitter,
                         wilk1_adp)  # noqa: F401
from parts_drive import (GB_M6, UP, dshaft, feet, gearbox, motor, motor_caps, octagon, suction_cup)  # noqa: F401


# the plugs of the SMA jumpers: J2 between the splitters (D5) and the two ends of the other three.  J1b and J4b go on the
# pigtails (C3), J3a on attenuator 1 (C10a, rides on the shelf of the SP16T), J1a, J3b and J4a on the splitters (D7a)
JUMPER_PLUGS = {"jplugs": ("J2a", "J2b"), **{f"jplug_{c.lower()}": (c,) for c in ("J1a", "J1b", "J3a", "J3b", "J4a", "J4b")}}
# the first power test (C14) stands on the table: the PD trigger beside the left axle, P1 with its switch and the power bank
TEST_PD_AT = (-(PD_X0 + 5.5), -114.0 - PD_WIRES[0][1], P.Z_BOT - Z_BASE)


def parts():
    """name of the scene -> Body, for every bought part (the suction cups are placed on the wall by build_scene)."""
    out = {f"film_{k:02d}": film(k) for k in range(17)}
    out.update(carrier=carrier(), hdr40_pins=hdr40_pins(), cm4=cm4(), heatsink=heatsink(), ax210=ax210(), pigtails=pigtails(),
               pigtails_park=pig_plugs(), pig_sma=pig_sma("A"), pig_sma_b=pig_sma("B"), prop_adapter_tail=adapter_tail(),
               microsd=microsd(), pico=pico(), pico_pins=pico_pins(), tmc=tmc(), tmc_pins=tmc_pins(), adxl=adxl(), adxl_pins=adxl_pins())
    out.update({f"wago_{w}": wago(w) for w in P.WAGO_POS})
    out.update({f"mwago_{phase}": motor_nut(phase)[0] for phase in MOTOR_NUTS})
    out.update(buck=buck(), cap=cap(), cap_stripe=cap_stripe(), usb_plug_a=usb_plug_a(), usb_plug_micro=usb_plug_micro(), usbc_plug=usbc_plug())
    out.update(wilk1=splitter(0), wilk2=splitter(1), wilk1_adp=wilk1_adp(), att1=att1(), att2=att2(), sp16t=sp16t(), sp16t_sma=sp16t_sma(),
               sp_pins=sp_pins(), adapters=adapters())
    out.update({name: jumper_plugs(plugs) for name, plugs in JUMPER_PLUGS.items()})
    out.update(bank=bank(), pdtrig=pdtrig(), dip=dip(), pswitch=pswitch(), pswitch_on=pswitch(True), pswitch_tabs=pswitch_tabs(),
               gearbox=gearbox(), dshaft=dshaft(), motor=motor(), motor_caps=motor_caps(), feet=feet())
    out.update(usbc_cable=cable_p1(), usbc_cable_out=cable_p1_out(), usbc_cable_in=cable_p1_in(), p1_tape=tape_strips(), test_bank_door=bank_at_door())
    out.update(test_bank=table_bank(), test_p1=table_cable(TEST_PD_AT), test_pd=moved_body(Body().put(out["pdtrig"]).put(out["dip"]), TEST_PD_AT))
    return out
