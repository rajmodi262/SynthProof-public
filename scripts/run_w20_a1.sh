#!/usr/bin/env bash
# W20 amendment A1: rerun ds_correlated_public__texas into results/w20/w20_a1.jsonl, then
# re-analyse and commit. Called by run_w17_w18_queue.sh before its first cell (one cell at a time).
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LOG=results/w18/queue.log
FIT_LIMIT=1800
DEADLINE=$(date -d "2026-11-21 06:00" +%s)
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
py=$ENVS/dsvenv/Scripts/python.exe cell=ds_correlated_public__texas rec=results/w20/w20_a1.jsonl crashes=0
if [ "$(date +%s)" -ge "$DEADLINE" ]; then say "W20 A1 $cell: not started, deadline passed"
else
  say "W20 A1 $cell start"
  while [ $crashes -lt 5 ]; do  # same rules as cell_loop in run_w20_then_queue.sh
    timeout $FIT_LIMIT "$py" scripts/run_w20.py --cell "$cell" --records "$rec" --max-fits 8; code=$?
    if [ $code -eq 124 ]; then
      timeout $FIT_LIMIT "$py" scripts/run_w20.py --cell "$cell" --records "$rec" --max-fits 1; code=$?
      [ $code -eq 124 ] && "$py" scripts/run_w20.py --cell "$cell" --records "$rec" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"
      continue
    fi
    [ $code -eq 3 ] && continue
    [ $code -eq 0 ] && break
    crashes=$((crashes + 1)); say "$cell: exited $code (crash $crashes of 5)"; sleep 30
  done
  say "W20 A1 $cell finished"
fi
.venv311/Scripts/python.exe scripts/analyse_w20.py >> "$LOG" 2>&1 \
  && git add results/w20/w20_a1.jsonl results/w20/w20_summary.json \
  && git commit -q -m "results(W20 A1): DataSynthesizer texas rerun with columns typed String" \
  && say "W20 A1 committed $(git log --oneline -1)" || say "W20 A1 analysis or commit FAILED: see above"
touch results/w20/A1_DONE
