#!/usr/bin/env bash
# W28 driver (+A1) and W27. Lane m: mostly_vp cells (GPU). Lane r: ref_supp10 cells, then W27.
# Same rules as the W25 driver. Launch with the full Git Bash path. Never edit while it runs.
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LANE=${1:-r}
REC=results/w28/w28.jsonl; [ "$LANE" = m ] && REC=results/w28/w28_m.jsonl
LOG=results/w28/w28_$LANE.log
FIT_LIMIT=1800
mkdir -p results/w28 results/w27
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }
cleanup_loky() {
  powershell.exe -NoProfile -Command "Get-CimInstance Win32_Process | ? { \$_.CommandLine -match 'loky' -and -not (Get-Process -Id \$_.ParentProcessId -EA SilentlyContinue) } | % { Stop-Process -Id \$_.ProcessId -Force -EA SilentlyContinue }" >/dev/null 2>&1
}
run() {
  local cell=$1; shift
  case "${cell%%__*}" in
    mostly_*) LOKY_MAX_CPU_COUNT=4 timeout $FIT_LIMIT $ENVS/w18_mostly/Scripts/python.exe scripts/run_w28.py --cell "$cell" --records "$REC" "$@"
              local code=$?; cleanup_loky; return $code ;;
    *)        timeout $FIT_LIMIT $ENVS/snvenv/Scripts/python.exe scripts/run_w28.py --cell "$cell" --records "$REC" "$@" ;;
  esac
}
cell_loop() {
  local cell=$1 crashes=0 before code
  [ "$(cat results/w28/w15_locks/$cell 2>/dev/null)" = done ] && return
  say "$cell start"
  while [ $crashes -lt 5 ]; do
    before=$(nrec "$REC")
    run "$cell" --max-fits 8; code=$?
    if [ $code -eq 124 ] && [ "$(nrec "$REC")" = "$before" ]; then
      run "$cell" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"; continue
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
  while (-not (Test-Path 'results/w28/LANE_${LANE}_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &
if [ "$LANE" = m ]; then
  for t in diabetes_diag crc_ma crc_tx; do cell_loop mostly_vp__$t-k5; done
  cell_loop mostly_vp__diabetes_diag-k1
  cell_loop mostly_vp__diabetes_diag-k8
else
  for t in diabetes_diag crc_ma crc_tx; do cell_loop ref_supp10__$t-k10; cell_loop ref_supp10__$t-k1; done
  say "W27 releases start"; $ENVS/snvenv/Scripts/python.exe scripts/run_w27.py --releases >> "$LOG" 2>&1 || say "W27 releases FAILED"
  say "W27 metrics start"; $ENVS/w27_metrics/Scripts/python.exe scripts/run_w27.py --metrics >> "$LOG" 2>&1 || say "W27 metrics FAILED"
  say "W27 finished"
fi
touch results/w28/LANE_${LANE}_DONE
say "lane $LANE DONE"
