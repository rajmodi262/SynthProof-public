#!/usr/bin/env bash
# W30 driver (docs/prereg/W30_scale.md). One fit at a time, nothing alongside.
#   "C:/Program Files/Git/bin/bash.exe" scripts/run_w30.sh pilot   # 5 timing fits per cell
#   "C:/Program Files/Git/bin/bash.exe" scripts/run_w30.sh         # scored cells (after A1)
# Rules as the W24/W25 drivers: 30-minute fit limit, single attempt, 5-crash stop; the 3-hour
# cell cap and the 20-failure stop live in run_w15.run_cell. Resumable. Ends with the analysis.
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
MODE=${1:-scored}
FLAG=; [ "$MODE" = pilot ] && FLAG=--pilot
REC=results/w30/w30.jsonl; [ "$MODE" = pilot ] && REC=results/w30/pilot/w30_pilot.jsonl
LOG=results/w30/w30_$MODE.log
DONE=results/w30/${MODE^^}_DONE
FIT_LIMIT=1800
mkdir -p results/w30/pilot
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }

run() {  # run <cell> <args...>
  local cell=$1; shift
  case "${cell%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 timeout $FIT_LIMIT docker run --rm --name w30dp -v "$(pwd -W)":/w -w /w \
                 dpsynth-audit python scripts/run_w30.py --cell "$cell" $FLAG "$@"
               local code=$?; [ $code -eq 124 ] && docker kill w30dp >/dev/null 2>&1; return $code ;;
    sn_*)      LOKY_MAX_CPU_COUNT=4 timeout $FIT_LIMIT $ENVS/snvenv/Scripts/python.exe scripts/run_w30.py --cell "$cell" $FLAG "$@" ;;
    ref_*)     timeout $FIT_LIMIT .venv311/Scripts/python.exe scripts/run_w30.py --cell "$cell" $FLAG "$@" ;;
  esac
}
cleanup() {  # A4: no-op. The orphan sweep killed the OTHER lane's timeout.exe (MSYS parents look dead),
  :         # leaving its fit running beside a new batch (duplicate runs). No loky in these cells.
}

wait_ready() {  # laptop guard: >= 3 GB available before each batch; dpsynth cells also need Docker up
  local said=
  while :; do
    local mb; mb=$(powershell.exe -NoProfile -Command "[int](Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue" | tr -d '\r')
    local ok=1; [ "${mb:-0}" -ge 3000 ] || ok=0
    case "$1" in dpsynth_*) docker info >/dev/null 2>&1 || ok=0 ;; esac
    [ $ok = 1 ] && return
    [ -z "$said" ] && say "$1: waiting (available ${mb} MB, need 3000; dpsynth needs Docker)" && said=1
    sleep 60
  done
}

[ -f data/w30_bases/texas_full.csv ] || .venv311/Scripts/python.exe scripts/run_w30.py --build >> "$LOG" 2>&1
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path '$DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

# cheap first; dpsynth (container) after the local cells
CELLS="ref_dphist__texas_full sn_mst_public__texas_full $(for c in sn_mst dpsynth_derived; do for t in texas_20k diabetes_20k texas_full diabetes_full; do echo ${c}__$t; done; done)"
for cell in $CELLS; do
  [ "$(cat "$(dirname "$REC")/w15_locks/$cell" 2>/dev/null)" = done ] && continue
  if [ "$MODE" != pilot ] && ! .venv311/Scripts/python.exe -c "import sys; sys.path.insert(0,'scripts'); import run_w30; sys.exit(run_w30.RUNS['$cell'] is None)"; then
    say "$cell: not run (no A1 run count, or too slow)"; continue
  fi
  say "$cell start"; crashes=0
  while [ $crashes -lt 5 ]; do
    before=$(nrec "$REC")
    wait_ready "$cell"
    run "$cell" --max-fits 8; code=$?
    cleanup
    if [ $code -eq 124 ] && [ "$(nrec "$REC")" = "$before" ]; then
      run "$cell" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"; continue
    fi
    [ $code -eq 124 ] && continue
    [ $code -eq 3 ] && continue
    # A3: Git Bash timeout can report 0 for an unfinished batch; only the "done" lock ends a cell
    [ "$(cat "$(dirname "$REC")/w15_locks/$cell" 2>/dev/null)" = done ] && break
    [ $code -eq 0 ] && continue
    crashes=$((crashes + 1)); say "$cell exited $code (crash $crashes of 5)"; sleep 30
  done
  say "$cell finished: $(nrec "$REC") records in file"
done
if [ "$MODE" = pilot ]; then
  .venv311/Scripts/python.exe scripts/analyse_w30.py --pilot >> "$LOG" 2>&1 || say "pilot timing FAILED"
else
  .venv311/Scripts/python.exe scripts/analyse_w30.py >> "$LOG" 2>&1 || say "analysis FAILED"
fi
touch "$DONE"
say "W30 $MODE DONE"
