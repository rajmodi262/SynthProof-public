#!/usr/bin/env bash
# W18 amendment A5: re-run the mostly_argn cell with the fixed runner, after the queue
# (W17_W18_DONE) and the catch-up (W17_W18_CATCHUP_PENDING removed) have both finished.
#   powershell Start-Process bash -ArgumentList scripts/run_w18_mostly_rerun.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
PROJ=.venv311/Scripts/python.exe
LOG=results/w18/queue.log
FLAG=results/w18/W18_A5_RERUN_PENDING
FIT_LIMIT=1800
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }  # records written so far

touch "$FLAG"
while [ ! -f results/w18/W17_W18_DONE ] || [ -f results/w18/W17_W18_CATCHUP_PENDING ]; do sleep 300; done
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (Test-Path 'results/w18/W18_A5_RERUN_PENDING') { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

# cell_loop identical to run_w17_w18_queue.sh
py=$ENVS/w18_mostly/Scripts/python.exe; cell=mostly_argn__planted; rec=results/w18/w18_mostly_argn.jsonl; crashes=0
say "w18_mostly $cell start (A5 re-run after a library API defect)"
while [ $crashes -lt 5 ]; do
  before=$(nrec "$rec")
  timeout $FIT_LIMIT "$py" scripts/run_w18.py --cell "$cell" --records "$rec" --max-fits 8; code=$?
  if [ $code -eq 124 ] && [ "$(nrec "$rec")" = "$before" ]; then  # A6/A7: no record in 30 min = that fit failed
    "$py" scripts/run_w18.py --cell "$cell" --records "$rec" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"
    continue
  fi
  if [ $code -eq 124 ]; then
    timeout $FIT_LIMIT "$py" scripts/run_w18.py --cell "$cell" --records "$rec" --max-fits 1; code=$?
    [ $code -eq 124 ] && "$py" scripts/run_w18.py --cell "$cell" --records "$rec" --mark-timeout && say "$cell: one fit > 30 min, recorded failed"
    continue
  fi
  [ $code -eq 3 ] && continue
  [ $code -eq 0 ] && break
  crashes=$((crashes + 1)); say "$cell: exited $code (crash $crashes of 5)"; sleep 30
done
say "w18_mostly $cell finished (A5)"

$PROJ scripts/analyse_w17_w18.py >> "$LOG" 2>&1 \
  && git add results/w18/*.jsonl results/w18/a5_superseded results/w18/w18_summary.json \
  && git commit -q -m "results(W18 A5): mostly_argn re-run after the library API defect" \
  && say "committed $(git log --oneline -1)" || say "A5 analysis or commit FAILED: see above"
rm -f "$FLAG"
say "W18 A5 RE-RUN DONE"
