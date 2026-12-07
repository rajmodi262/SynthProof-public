#!/usr/bin/env bash
# A2 lane: the four dpsynth (Docker) cells beside the main driver; locks in run_w15.run_cell stop any run being fitted twice.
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
REC=results/w30/w15_w30_lane.jsonl  # A2: name matches run_w15.run_cell's w15*.jsonl glob, so the main driver counts these runs as done and waits on this lane's lock
LOG=results/w30/w30_lane_dpsynth.log
DONE=results/w30/LANE_DPSYNTH_DONE
FIT_LIMIT=1800
mkdir -p results/w30/pilot
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }

run() {  # run <cell> <args...>
  local cell=$1; shift
  case "${cell%%__*}" in
    dpsynth_*) MSYS_NO_PATHCONV=1 timeout $FIT_LIMIT docker run --rm --name w30dp2 -v "$(pwd -W)":/w -w /w \
                 dpsynth-audit python scripts/run_w30.py --cell "$cell" $FLAG "$@"
               local code=$?; [ $code -eq 124 ] && docker kill w30dp2 >/dev/null 2>&1; return $code ;;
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
    local ok=1; [ "${mb:-0}" -ge 1500 ] || ok=0
    case "$1" in dpsynth_*) docker info >/dev/null 2>&1 || ok=0 ;; esac
    [ $ok = 1 ] && return
    [ -z "$said" ] && say "$1: waiting (available ${mb} MB, need 1500; dpsynth needs Docker)" && said=1
    sleep 60
  done
}

[ -f data/w30_bases/texas_full.csv ] || .venv311/Scripts/python.exe scripts/run_w30.py --build >> "$LOG" 2>&1
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path '$DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

# cheap first; dpsynth (container) after the local cells
CELLS="dpsynth_derived__diabetes_full dpsynth_derived__texas_full dpsynth_derived__diabetes_20k dpsynth_derived__texas_20k"  # A2: second lane, Docker cells, last-first
for cell in $CELLS; do
  [ "$(cat "$(dirname "$REC")/w15_locks/$cell" 2>/dev/null)" = done ] && continue
  if [ "$MODE" != pilot ] && ! .venv311/Scripts/python.exe -c "import sys; sys.path.insert(0,'scripts'); import run_w30; sys.exit(run_w30.RUNS['$cell'] is None)"; then
    say "$cell: not run (no A1 run count, or too slow)"; continue
  fi
  say "$cell start"; crashes=0
  while [ $crashes -lt 5 ]; do
    before=$(nrec "$REC")
    wait_ready "$cell"
    run "$cell" --max-fits 8 --records "$REC"; code=$?
    cleanup
    if [ $code -eq 124 ] && [ "$(nrec "$REC")" = "$before" ]; then
      run "$cell" --records "$REC" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"; continue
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
touch "$DONE"
say "W30 $MODE DONE"
