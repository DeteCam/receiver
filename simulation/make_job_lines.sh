#!/bin/bash
# Prints one guarded job line per result file (finished files are skipped), for run_job_pool.sh.
#   bash make_job_lines.sh <home|std> <tag> <cfg> <cond design|real2> <band 2g4|5g> <room,room> <seed,seed> ["VAR=value ..."] > jobs.txt
#   std  = localization_3d/run_room_localization.py (hand-placed spots)
#   home = localization_3d/run_move_closer.py (close measurement)
#   rooms are names (motel_a), not the sets A / B / C / D: every room and seed is a line of its own
# The paths in the lines start at simulation/, where run_job_pool.sh runs them.  An OUT_ROOT that is set here has to be
# set for run_job_pool.sh as well.
stop() { echo "$1" >&2; exit 1; }
[ $# -ge 7 ] && [ $# -le 8 ] || stop "$(sed -n '2,/^stop/s/^# \{0,1\}//p' "$0")"
tool=$1; tag=$2; cfg=$3; cond=$4; band=$5; IFS=, read -ra SC <<< "$6"; IFS=, read -ra SD <<< "$7"; envp=$8
case $tool in
  home) p=localization_3d/run_move_closer.py;;
  std) p=localization_3d/run_room_localization.py;;
  *) stop "unknown first argument $tool | possible: home, std";;
esac
case $cond in design|real2) ;; *) stop "unknown condition $cond | possible: design, real2";; esac
case $band in 2g4|5g) ;; *) stop "unknown band $band | possible: 2g4, 5g";; esac
for s in "${SC[@]}"; do case $s in A|B|C|D|all) stop "give room names instead of the set $s";; esac; done
for s in "${SC[@]}"; do for k in "${SD[@]}"; do
  f=${OUT_ROOT:-results3d}/$tag/$cfg/${s}_${band}_s$k.npz
  echo "[ -f $f ] || $envp \$PY $p $s $cond $band $k $cfg $tag"
done; done
