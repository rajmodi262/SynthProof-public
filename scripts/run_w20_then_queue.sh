#!/usr/bin/env bash
# W20 cells first (prereg W20, "Order"), then the W17/W18 queue resumes where it stopped.
# Started after the queue's wrapper was stopped between batches: it first waits for any W17/W18 fit
# that is still running to finish, so two generators never fit at once.
#   powershell Start-Process bash -ArgumentList scripts/run_w20_then_queue.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LOG=results/w18/queue.log
FIT_LIMIT=1800
DEADLINE=$(date -d "2026-11-21 06:00" +%s)
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
mkdir -p results/w20

busy() { powershell.exe -NoProfile -Command "@(Get-CimInstance Win32_Process | ? { \$_.CommandLine -match 'run_w1[78]\.py' }).Count" | tr -d '\r'; }
while [ "$(busy)" != "0" ]; do sleep 20; done
say "W20 start (queue paused between batches; prereg W20 Order)"

cell_loop() {  # same rules as run_w17_w18_queue.sh
  local py=$ENVS/$1/Scripts/python.exe cell=$2 rec=results/w20/w20.jsonl crashes=0 code
  [ "$(date +%s)" -ge "$DEADLINE" ] && { say "W20 $cell: not started, deadline passed"; return; }
  say "W20 $cell start"
  while [ $crashes -lt 5 ]; do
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
  say "W20 $cell finished"
}
cell_loop dsvenv ds_correlated_public__planted
cell_loop dpmmvenv dpmm_mst_public__planted
cell_loop dsvenv ds_correlated_public__texas
cell_loop dpmmvenv dpmm_mst_public__diabetes

.venv311/Scripts/python.exe scripts/analyse_w20.py >> "$LOG" 2>&1 \
  && git add results/w20/w20.jsonl results/w20/w20_summary.json \
  && git commit -q -m "results(W20): declared public domain in dpmm and DataSynthesizer, all cells" \
  && say "W20 committed $(git log --oneline -1)" || say "W20 analysis or commit FAILED: see above"
touch results/w20/W20_DONE
say "W20 DONE; resuming the W17/W18 queue"
exec bash scripts/run_w17_w18_queue.sh
