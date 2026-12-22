#!/bin/sh
# Rebuild the schematic files, then export the PDF, the page images and the netlist and compare the netlist with the wiring table.
# Needs kicad-cli 7 and pdftoppm (poppler-utils). kicad-cli 7.0 has no ERC command.
set -e
cd "$(dirname "$0")"
python3 build_schematic.py
kicad-cli sch export netlist --format kicadsexpr -o detecam_receiver.net detecam_receiver.kicad_sch
kicad-cli sch export pdf -o schematic_export.pdf detecam_receiver.kicad_sch
pdftoppm -png -r 200 -f 1 -l 1 -singlefile schematic_export.pdf page_0
pdftoppm -png -r 200 -f 2 -l 2 -singlefile schematic_export.pdf page_1
pdftoppm -png -r 200 -f 3 -l 3 -singlefile schematic_export.pdf page_2
pdftoppm -png -r 200 -f 4 -l 4 -singlefile schematic_export.pdf page_3
mv schematic_export.pdf 회로도.pdf
mv page_0.png ../images/회로도_0_전체.png
mv page_1.png ../images/회로도_1_전원.png
mv page_2.png ../images/회로도_2_제어.png
mv page_3.png ../images/회로도_3_무선.png
python3 check_netlist_against_wiring.py detecam_receiver.net
