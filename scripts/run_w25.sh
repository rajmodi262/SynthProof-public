#!/usr/bin/env bash
# W25 driver (docs/prereg/W25_natural_targets.md): every cell, one fit at a time, each library in
# its own environment. Rules as the W24 driver (single attempt: a 30-minute fit limit, 5-crash
# stop); the 4-hour cap and the 20-failure stop live in run_w15.run_cell. Resumable. Ends with
# the analysis.   powershell Start-Process bash -ArgumentList scripts/run_w25.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LANE=${1:-a}  # A1: lane a = ref/sn cells, lane b = dpsynth then mostly diabetes
REC=results/w25/w25.jsonl; [ "$LANE" = b ] && REC=results/w25/w25_b.jsonl
LOG=results/w25/w25_$LANE.log
FIT_LIMIT=1800
mkdir -p results/w25
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }

cleanup_loky() {  # mostlyai leaves orphaned joblib/loky workers on Windows; they crashed the laptop 22 Nov
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | ? { \$_.CommandLine -match 'loky' -and -not (Get-Process -Id \$_.ParentProcessId -EA SilentlyContinue) } | % { Stop-Process -Id \$_.ProcessId -Force -EA SilentlyContinue }" >/dev/null 2>&1
}
run() {  # run <cell> <args...>
  local cell=$1; shift
  case "${cell%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 timeout $FIT_LIMIT docker run --rm --name w25dp -v "$(pwd -W)":/w -w /w \
                 dpsynth-audit python scripts/run_w25.py --cell "$cell" --records "$REC" "$@"
               local code=$?; [ $code -eq 124 ] && docker kill w25dp >/dev/null 2>&1; return $code ;;
    sn_*)      timeout $FIT_LIMIT $ENVS/snvenv/Scripts/python.exe scripts/run_w25.py --cell "$cell" --records "$REC" "$@" ;;
    mostly_*)  LOKY_MAX_CPU_COUNT=4 timeout $FIT_LIMIT $ENVS/w18_mostly/Scripts/python.exe scripts/run_w25.py --cell "$cell" --records "$REC" "$@"
               local code=$?; cleanup_loky; return $code ;;
    ref_*)     timeout $FIT_LIMIT .venv311/Scripts/python.exe scripts/run_w25.py --cell "$cell" --records "$REC" "$@" ;;
  esac
}
mark() {  # record the hung fit as failed, in the cell's own environment
  case "${1%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)":/w -w /w dpsynth-audit \
                 python scripts/run_w25.py --cell "$1" --records "$REC" --mark-timeout ;;
    *) run "$1" --mark-timeout ;;
  esac
}

powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path 'results/w25/LANE_${LANE}_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

# A1: sn_aim dropped; mostly_argn on diabetes_diag only (8-hour cap, set in run_w25.py)
if [ "$LANE" = a ]; then CELLS="ref_dphist sn_mst_public sn_mst"; else CELLS="dpsynth_declared dpsynth_derived mostly_argn"; fi
for cfg in $CELLS; do
  for t in diabetes_diag crc_ma crc_tx; do
    [ "$cfg" = mostly_argn ] && [ "$t" != diabetes_diag ] && continue
    cell=${cfg}__$t; crashes=0
    [ "$(cat results/w25/w15_locks/$cell 2>/dev/null)" = done ] && continue  # finished before a restart
    say "$cell start"
    while [ $crashes -lt 5 ]; do
      before=$(nrec "$REC")
      run "$cell" --max-fits 8; code=$?
      if [ $code -eq 124 ] && [ "$(nrec "$REC")" = "$before" ]; then
        mark "$cell" && say "$cell: one fit > 30 min, recorded failed"; continue
      fi
      [ $code -eq 124 ] && continue
      [ $code -eq 3 ] && continue
      [ $code -eq 0 ] && break
      crashes=$((crashes + 1)); say "$cell exited $code (crash $crashes of 5)"; sleep 30
    done
    say "$cell finished"
  done
done
touch results/w25/LANE_${LANE}_DONE
if [ -f results/w25/LANE_a_DONE ] && [ -f results/w25/LANE_b_DONE ]; then
  .venv311/Scripts/python.exe scripts/analyse_w25.py >> "$LOG" 2>&1 || say "analysis FAILED"
  touch results/w25/W25_DONE
fi
say "lane $LANE DONE"
