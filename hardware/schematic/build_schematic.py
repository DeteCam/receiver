#!/usr/bin/env python3
"""Write the KiCad 7 schematics of the DeteCam receiver (module-level wiring, no PCB).

The same circuit is drawn twice, because KiCad cannot place one part on two sheets of one project:

  detecam_receiver              one sheet with every module and every wire; one module is one symbol (page 1 of 회로도.pdf)
  detecam_receiver_by_function  the same circuit split by function into power / control / radio sheets, with the tables
                                (pages 2 to 4). TMC2209, CM4 board and SP16T are drawn there as units of one symbol

Pins, wire names and values are those of hardware/배선표.md. Design values, not checked on the real parts.

    python3 build_schematic.py      # writes detecam_receiver.kicad_sch, detecam_receiver_by_function.kicad_sch,
                                    # power/control/radio.kicad_sch, detecam_modules.kicad_sym,
                                    # detecam_title_block.kicad_wks, the two .kicad_pro files, sym-lib-table

Where to change what:

  power_budget.py                     voltages, currents, wire limits and the driver's reference voltage (Vref)
  generator/symbol_library.py         module symbols and their pins
  generator/sheet_tools.py            how symbols, wires, notes and tables are written to a sheet, date and revision
  generator/power_sheet.py            power sheet
  generator/control_sheet.py          control sheet
  generator/radio_sheet.py            radio sheet, antenna-to-port pairs
  generator/whole_circuit_sheet.py    the sheet with every module
  generator/index_sheet.py            first sheet of the project that is split by function
"""
import json
import os

from generator.control_sheet import build_control
from generator.index_sheet import build_index
from generator.power_sheet import build_power
from generator.radio_sheet import build_radio
from generator.sheet_tools import BY_FUNCTION, ONE_SHEET, OUT_DIR
from generator.symbol_library import CUSTOM, LIB
from generator.whole_circuit_sheet import build_whole_circuit

TITLE_BLOCK = "detecam_title_block.kicad_wks"


def write_text(name, text):
    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
        f.write(text)


def write_project(name, root, subs):
    project = {"meta": {"filename": name + ".kicad_pro", "version": 1},
               "schematic": {"legacy_lib_dir": "", "legacy_lib_list": [], "page_layout_descr_file": TITLE_BLOCK},
               "sheets": [[root.uuid, ""]] + [[s.sym_uuid, s.name] for s in subs], "text_variables": {}}
    write_text(name + ".kicad_pro", json.dumps(project, indent=2, ensure_ascii=False) + "\n")


def write_symbol_library():
    symbols = "\n".join(LIB[lid]["text"].replace("%NAME%", LIB[lid]["name"]) for lid in CUSTOM)
    write_text("detecam_modules.kicad_sym",
               "(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n" + symbols + "\n)\n")
    write_text("sym-lib-table",
               '(sym_lib_table\n  (lib (name "detecam_modules")(type "KiCad")(uri "${KIPRJMOD}/detecam_modules.kicad_sym")'
               '(options "")(descr "DeteCam receiver module symbols"))\n)\n')


def write_title_block():
    """Page frame and a title block with Korean labels."""
    face = '(font (face "Noto Sans CJK KR") (size %s %s)%s)'
    write_text(TITLE_BLOCK,
               '(kicad_wks (version 20220228) (generator pl_editor)\n'
               '  (setup (textsize 1.5 1.5)(linewidth 0.15)(textlinewidth 0.15)\n'
               '  (left_margin 10)(right_margin 10)(top_margin 10)(bottom_margin 10))\n'
               '  (rect (name "") (start 0 0 ltcorner) (end 0 0) (repeat 2) (incrx 2) (incry 2))\n'
               '  (rect (name "") (start 130 30) (end 2 2))\n'
               '  (line (name "") (start 130 8) (end 2 8))\n  (line (name "") (start 130 14) (end 2 14))\n'
               '  (line (name "") (start 130 20) (end 2 20))\n'
               '  (tbtext "${COMMENT2}" (name "") (pos 128 25) %s)\n'
               '  (tbtext "제목: ${TITLE}" (name "") (pos 128 17) %s)\n'
               '  (tbtext "장: ${COMMENT1}" (name "") (pos 128 11) %s)\n'
               '  (tbtext "날짜: ${ISSUE_DATE}    판: ${REVISION}    종이: ${PAPER}    그린 곳: ${COMPANY}"'
               ' (name "") (pos 128 5) %s)\n)\n'
               % (face % ("1.5", "1.5", ""), face % ("2", "2", " bold"), face % ("1.6", "1.6", ""), face % ("1.5", "1.5", "")))


def main():
    # The order matters: identifiers are numbered as the sheets are drawn, so a rebuild gives the same files.
    by_function = [build_power(), build_control(), build_radio()]
    index = build_index(by_function)
    whole = build_whole_circuit()
    for sheet in by_function + [index, whole]:
        sheet.write()
    write_symbol_library()
    write_title_block()
    write_project(BY_FUNCTION, index, by_function)
    write_project(ONE_SHEET, whole, [])
    print("wrote the schematic files in", os.path.relpath(OUT_DIR))


if __name__ == "__main__":
    main()
