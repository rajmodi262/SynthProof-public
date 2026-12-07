#!/usr/bin/env bash
# W17 Part 2 + W18 fits, AFTER W15 (memory rule): waits for results/planted_bench/W15_DONE, then
# one cell at a time, one environment at a time (so synthcity and torch generators run alone).
# Same clock rules as run_w15_all.sh (30-min fit limit, 4-hour cell cap inside run_w15.run_cell).
# Resumable: just start it again. Ends with analysis + a local commit, then writes W17_W18_DONE.
#   powershell Start-Process bash -ArgumentList scripts/run_w17_w18_queue.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
PROJ=.venv311/Scripts/python.exe
LOG=results/w18/queue.log
FIT_LIMIT=1800
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }  # records written so far
mkdir -p results/w17 results/w18

say "waiting for W15_DONE"
while [ ! -f results/planted_bench/W15_DONE ]; do sleep 300; done
say "W15 done; starting"
[ -f results/w20/A1_DONE ] || bash scripts/run_w20_a1.sh  # W20 amendment A1 first

# keep the laptop awake until this queue finishes (same call as the W15 supervisor)
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path 'results/w18/W17_W18_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

cell_loop() {  # cell_loop <env> <script> <cell> <records>
  local py=$ENVS/$1/Scripts/python.exe script=$2 cell=$3 rec=$4 crashes=0 code
  if ! "$py" -c "import pandas" 2>/dev/null; then say "$1 $cell: environment missing (not installable), skipped"; return; fi
  say "$1 $cell start"
  while [ $crashes -lt 5 ]; do
    before=$(nrec "$rec")
    timeout $FIT_LIMIT "$py" "$script" --cell "$cell" --records "$rec" --max-fits 8; code=$?
    if [ $code -eq 124 ] && [ "$(nrec "$rec")" = "$before" ]; then  # A6/A7: no record in 30 min = that fit failed
      "$py" "$script" --cell "$cell" --records "$rec" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"
      continue
    fi
    if [ $code -eq 124 ]; then
      timeout $FIT_LIMIT "$py" "$script" --cell "$cell" --records "$rec" --max-fits 1; code=$?
      [ $code -eq 124 ] && "$py" "$script" --cell "$cell" --records "$rec" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"
      continue
    fi
    [ $code -eq 3 ] && continue
    [ $code -eq 0 ] && break
    crashes=$((crashes + 1)); say "$cell: exited $code (crash $crashes of 5)"; sleep 30
  done
  say "$1 $cell finished"
}

# Order and deadline: amendments W17 A5 / W18 A2 (19 Nov 2026, before any fit). Fast cells first,
# GANs next, synthcity last; no cell STARTS after DEADLINE (a started cell runs to its own limits).
DEADLINE=$(date -d "2026-11-21 06:00" +%s)
run17() { [ "$(date +%s)" -ge "$DEADLINE" ] && { say "$1 $2: not started, deadline passed"; return; }
          cell_loop "$1" scripts/run_w17.py "$2__planted" "results/w17/$1.jsonl"; }
run18() { [ "$(date +%s)" -ge "$DEADLINE" ] && { say "$1 $2: not started, deadline passed"; return; }
          cell_loop "$1" scripts/run_w18.py "$2__planted" "results/w18/w18_$2.jsonl"; }
run17 w17_ds_oldest ds_correlated
run17 w17_dpmm_016 dpmm_mst
run17 w17_sn_oldest sn_mst
for pair in dpmmvenv:dpmm_aim dpmmvenv:dpmm_privbayes w18_dpart:dpart_independent w18_dpart:dpart_privbayes             w18_dpart:dpart_synthpop snvenv:sn_aim snvenv:sn_mwem snvenv:sn_pacsynth w18_mostly:mostly_argn             snvenv:sn_dpctgan snvenv:sn_patectgan snvenv:sn_dpgan snvenv:sn_pategan; do
  run18 "${pair%%:*}" "${pair#*:}"
done
run17 w17_sc_0.1.1 sc_privbayes
for c in sc_aim sc_pategan sc_dpgan; do run18 scvenv "$c"; done

say "analysis"
$PROJ scripts/analyse_w17_w18.py >> "$LOG" 2>&1 \
  && git add results/w17/*.jsonl results/w17/w17_part2.json results/w17/w17_installs.log \
             results/w18/*.jsonl results/w18/w18_summary.json \
  && git commit -q -m "results(W17 part 2, W18): oldest versions and ecosystem scan, all cells" \
  && say "committed $(git log --oneline -1)" || say "analysis or commit FAILED: see above"
touch results/w18/W17_W18_DONE
say "W17/W18 DONE"
