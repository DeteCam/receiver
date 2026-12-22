#!/bin/sh
# Rebuild the schematic files of both KiCad projects, then export the two netlists, the PDF and the page images,
# and compare both netlists with the wiring table.
#
#   detecam_receiver              one sheet with every module and every wire (page 1 of 회로도.pdf)
#   detecam_receiver_by_function  index sheet and the power, control and radio sheets (pages 2 to 4, the index sheet is left out)
#
# Needs python3, kicad-cli 7 and pdftoppm, pdfseparate and pdfunite (all three in poppler-utils).
# The sheets use the Noto Sans CJK KR font. kicad-cli 7.0 has no ERC command.
set -e
cd "$(dirname "$0")"

python3 build_schematic.py

# Temporary files go to a folder of their own. It is removed when the script ends, also when a step fails.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

kicad-cli sch export netlist --format kicadsexpr -o detecam_receiver.net detecam_receiver.kicad_sch
kicad-cli sch export netlist --format kicadsexpr -o detecam_receiver_by_function.net detecam_receiver_by_function.kicad_sch
# kicad-cli writes the full path of the schematic file into the netlist. Keep the file name only.
for netlist in detecam_receiver.net detecam_receiver_by_function.net; do
    sed 's|(source "[^"]*/\([^/"]*\)")|(source "\1")|' "$netlist" > "$tmp/netlist"
    mv "$tmp/netlist" "$netlist"
done

kicad-cli sch export pdf -o "$tmp/one_sheet.pdf" detecam_receiver.kicad_sch
kicad-cli sch export pdf -o "$tmp/by_function.pdf" detecam_receiver_by_function.kicad_sch
# The by-function PDF has four pages (index, power, control, radio). Pages 2 to 4 go behind the one-sheet page.
pdfseparate -f 2 -l 4 "$tmp/by_function.pdf" "$tmp/by_function_%d.pdf"
pdfunite "$tmp/one_sheet.pdf" "$tmp/by_function_2.pdf" "$tmp/by_function_3.pdf" "$tmp/by_function_4.pdf" 회로도.pdf

# One image per page of 회로도.pdf. pdftoppm adds ".png" to the name.
pdftoppm -png -r 200 -f 1 -l 1 -singlefile 회로도.pdf ../images/회로도_0_전체
pdftoppm -png -r 200 -f 2 -l 2 -singlefile 회로도.pdf ../images/회로도_1_전원
pdftoppm -png -r 200 -f 3 -l 3 -singlefile 회로도.pdf ../images/회로도_2_제어
pdftoppm -png -r 200 -f 4 -l 4 -singlefile 회로도.pdf ../images/회로도_3_무선

# Compare each netlist with the wiring table. The second one is compared even when the first one differs.
status=0
for netlist in detecam_receiver.net detecam_receiver_by_function.net; do
    echo "== $netlist"
    python3 check_netlist_against_wiring.py "$netlist" || status=1
done
exit $status
