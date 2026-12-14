#!/bin/bash
# prints one guarded job line per result file: make_job_lines.sh <home|std> <tag> <cfg> <band> <scenes,> <seeds,> "<env prefix>"
tool=$1; tag=$2; cfg=$3; band=$4; IFS=, read -ra SC <<< "$5"; IFS=, read -ra SD <<< "$6"; envp=$7
for s in "${SC[@]}"; do for k in "${SD[@]}"; do
  f=results3d/$tag/$cfg/${s}_${band}_s$k.npz
  if [ "$tool" = home ]; then p=localization_3d/run_move_closer.py; else p=localization_3d/run_room_localization.py; fi
  echo "[ -f $f ] || $envp \$PY $p $s design $band $k $cfg $tag"
done; done
