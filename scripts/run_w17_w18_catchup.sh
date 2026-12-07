#!/usr/bin/env bash
# Amendments W18 A3 / W17 A6 (20 Nov 2026): after run_w17_w18_queue.sh finishes, run every cell it
# logged "not started, deadline passed", in the queue's order and with its limits, then re-analyse
# and commit. Resumable: start it again. --dry-run lists what it would run and exits.
#   powershell Start-Process bash -ArgumentList scripts/run_w17_w18_catchup.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
PROJ=.venv311/Scripts/python.exe
LOG=results/w18/queue.log
PENDING=results/w18/W17_W18_CATCHUP_PENDING
FIT_LIMIT=1800
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }  # records written so far

skipped() {  # "env cell" pairs the queue skipped, in log order, without duplicates
  grep -E ': not started, deadline passed$' "$LOG" | sed -E 's/^[0-9-]+ [0-9:]+ ([^ ]+) ([^:]+): .*/\1 \2/' | awk '!s[$0]++'
}
if [ "${1:-}" = "--dry-run" ]; then skipped; exit 0; fi

touch "$PENDING"
while [ ! -f results/w18/W17_W18_DONE ]; do sleep 300; done

# same keep-awake call as the queue, until the catch-up is done
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (Test-Path 'results/w18/W17_W18_CATCHUP_PENDING') { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

cell_loop() {  # identical to run_w17_w18_queue.sh
  local py=$ENVS/$1/Scripts/python.exe script=$2 cell=$3 rec=$4 crashes=0 code
  if ! "$py" -c "import pandas" 2>/dev/null; then say "$1 $cell: environment missing (not installable), skipped"; return; fi
  say "$1 $cell start (catch-up, after the submission cut)"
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

list=$(skipped)
if [ -z "$list" ]; then say "catch-up: nothing was skipped"; rm -f "$PENDING"; exit 0; fi
say "catch-up start: $(echo "$list" | wc -l) cells"
while read -r env cell; do
  case $env in
    w17_*) cell_loop "$env" scripts/run_w17.py "${cell}__planted" "results/w17/$env.jsonl" ;;
    *)     cell_loop "$env" scripts/run_w18.py "${cell}__planted" "results/w18/w18_$cell.jsonl" ;;
  esac
done <<< "$list"

say "catch-up analysis"
$PROJ scripts/analyse_w17_w18.py >> "$LOG" 2>&1 \
  && git add results/w17/*.jsonl results/w17/w17_part2.json results/w17/w17_installs.log \
             results/w18/*.jsonl results/w18/w18_summary.json \
  && git commit -q -m "results(W17 A6, W18 A3): cells run after the submission cut" \
  && say "committed $(git log --oneline -1)" || say "catch-up analysis or commit FAILED: see above"
rm -f "$PENDING"
say "W17/W18 CATCH-UP DONE"
