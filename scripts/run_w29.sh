#!/usr/bin/env bash
# W29 driver (docs/prereg/W29_ds_index_range.md). Same rules as run_w28.sh: launch with the full Git
# Bash path, never edit while it runs, one heavy job at a time (start only after W28 has finished).
set -u
cd "$(dirname "$0")/.."
PY=../envs/dsvenv/Scripts/python.exe
REC=results/w29/w29.jsonl
LOG=results/w29/w29.log
FIT_LIMIT=1800
mkdir -p results/w29
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }
cell_loop() {
  local cell=$1 crashes=0 before code
  [ "$(cat results/w29/w15_locks/$cell 2>/dev/null)" = done ] && return
  say "$cell start"
  while [ $crashes -lt 5 ]; do
    before=$(nrec "$REC")
    timeout $FIT_LIMIT $PY scripts/run_w29.py --cell "$cell" --records "$REC" --max-fits 8; code=$?
    if [ $code -eq 124 ] && [ "$(nrec "$REC")" = "$before" ]; then
      $PY scripts/run_w29.py --cell "$cell" --records "$REC" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"; continue
    fi
    [ $code -eq 124 ] && continue
    [ $code -eq 3 ] && continue
    [ $code -eq 0 ] && break
    crashes=$((crashes + 1)); say "$cell exited $code (crash $crashes of 5)"; sleep 30
  done
  say "$cell finished"
}
cell_loop ds_correlated_public_first__planted
cell_loop ds_correlated_public_first__texas
touch results/w29/W29_DONE
say "W29 DONE"
