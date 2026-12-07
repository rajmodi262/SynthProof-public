#!/usr/bin/env bash
# W26 driver (docs/prereg/W26_dp_domain.md + amendments A1). Lane c: sn_mst_dpdom x3, then the F3
# utility releases. Lane d: dpsynth_dpdom x3, then mostly_dpdom diabetes on the GPU once W25's
# mostlyai cell is done. Same rules as the W25 driver. Launch with the full Git Bash path.
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LANE=${1:-c}
REC=results/w26/w26.jsonl; [ "$LANE" = d ] && REC=results/w26/w26_d.jsonl
LOG=results/w26/w26_$LANE.log
FIT_LIMIT=1800
mkdir -p results/w26
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }

cleanup_loky() {  # mostlyai leaves orphaned joblib/loky workers on Windows; they crashed the laptop 22 Nov
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | ? { \$_.CommandLine -match 'loky' -and -not (Get-Process -Id \$_.ParentProcessId -EA SilentlyContinue) } | % { Stop-Process -Id \$_.ProcessId -Force -EA SilentlyContinue }" >/dev/null 2>&1
}
run() {
  local cell=$1; shift
  case "${cell%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 timeout $FIT_LIMIT docker run --rm --name w26dp -v "$(pwd -W)":/w -w /w \
                 dpsynth-audit python scripts/run_w26.py --cell "$cell" --records "$REC" "$@"
               local code=$?; [ $code -eq 124 ] && docker kill w26dp >/dev/null 2>&1; return $code ;;
    sn_*)      timeout $FIT_LIMIT $ENVS/snvenv/Scripts/python.exe scripts/run_w26.py --cell "$cell" --records "$REC" "$@" ;;
    mostly_*)  LOKY_MAX_CPU_COUNT=4 timeout $FIT_LIMIT $ENVS/w18_mostly/Scripts/python.exe scripts/run_w26.py --cell "$cell" --records "$REC" "$@"
               local code=$?; cleanup_loky; return $code ;;
  esac
}
mark() {
  case "${1%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)":/w -w /w dpsynth-audit \
                 python scripts/run_w26.py --cell "$1" --records "$REC" --mark-timeout ;;
    *) run "$1" --mark-timeout ;;
  esac
}
cell_loop() {
  local cell=$1 crashes=0 before code
  [ "$(cat results/w26/w15_locks/$cell 2>/dev/null)" = done ] && return  # finished before a restart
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
}

powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path 'results/w26/LANE_${LANE}_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

if [ "$LANE" = c ]; then
  for t in diabetes_diag crc_ma crc_tx; do cell_loop sn_mst_dpdom__$t; done
  say "utility start"
  $ENVS/snvenv/Scripts/python.exe scripts/run_w26.py --utility >> "$LOG" 2>&1 || say "utility FAILED"
  say "utility finished"
else
  for t in diabetes_diag crc_ma crc_tx; do cell_loop dpsynth_dpdom__$t; done
  # A1: one GPU job at a time -- wait for W25's mostlyai cell (lane b) to finish
  while [ ! -f results/w25/LANE_b_DONE ]; do sleep 120; done
  cell_loop mostly_dpdom__diabetes_diag
fi
touch results/w26/LANE_${LANE}_DONE
if [ -f results/w26/LANE_c_DONE ] && [ -f results/w26/LANE_d_DONE ]; then
  .venv311/Scripts/python.exe scripts/analyse_w26.py >> "$LOG" 2>&1 || say "analysis FAILED"
  touch results/w26/W26_DONE
fi
say "lane $LANE DONE"
