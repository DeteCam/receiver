#!/bin/sh
# Rebuild the schematic files of both KiCad projects, then export the two netlists, the PDF and the page images,
# and compare both netlists with the wiring table.
#
#   detecam_receiver              one sheet with every module and every wire (page 1 of 회로도.pdf)
#   detecam_receiver_by_function  index sheet and the power, control and radio sheets (pages 2 to 4, the index sheet is left out)
#
# Needs python3 with pypdf, kicad-cli 7, pdftoppm (poppler-utils) and the Noto Sans CJK KR font.
# kicad-cli 7.0 has no ERC command.
set -e
cd "$(dirname "$0")"

python3 build_schematic.py

# Temporary files go to a folder of their own. It is removed when the script ends, also when a step fails.
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

for project in detecam_receiver detecam_receiver_by_function; do
    kicad-cli sch export netlist --format kicadsexpr -o "$tmp/$project.net" "$project.kicad_sch"
    # kicad-cli writes the full path of the schematic and of the project library into the netlist. Keep the file names only.
    sed -e 's|(source "[^"]*/\([^/"]*\)")|(source "\1")|' \
        -e 's|(uri "[^"]*/detecam_modules.kicad_sym")|(uri "${KIPRJMOD}/detecam_modules.kicad_sym")|' "$tmp/$project.net" > "$project.net"
    kicad-cli sch export pdf -o "$tmp/$project.pdf" "$project.kicad_sch"
done
python3 merge_schematic_pdf.py "$tmp/detecam_receiver.pdf" "$tmp/detecam_receiver_by_function.pdf" 회로도.pdf

# One image per page of 회로도.pdf. pdftoppm adds ".png" to the name.
page=1
for name in 회로도_0_전체 회로도_1_전원 회로도_2_제어 회로도_3_무선; do
    pdftoppm -png -r 200 -f $page -l $page -singlefile 회로도.pdf "../images/$name"
    page=$((page + 1))
done

# Compare each netlist with the wiring table. The second one is compared even when the first one differs.
status=0
for project in detecam_receiver detecam_receiver_by_function; do
    echo "== $project.net"
    python3 check_netlist_against_wiring.py "$project.net" || status=1
done
exit $status
