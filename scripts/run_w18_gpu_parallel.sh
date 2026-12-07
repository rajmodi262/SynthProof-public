#!/usr/bin/env bash
# W18 amendment A7: run sc_pategan then sc_dpgan on the GPU beside the main queue.
#   powershell Start-Process bash -ArgumentList scripts/run_w18_gpu_parallel.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
LOG=results/w18/queue.log
py=../envs/scvenv/Scripts/python.exe
FIT_LIMIT=1800
say() { echo "$(date '+%F %T') gpu-worker $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }
freemb() { powershell.exe -NoProfile -Command "[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)" | tr -d '\r'; }
queue_has() { grep -qE "^[0-9-]+ [0-9:]+ scvenv $1 start" "$LOG"; }

for c in sc_pategan sc_dpgan; do
  cell=${c}__planted; rec=results/w18/w18_$c.jsonl; crashes=0
  queue_has "$cell" && { say "$cell: main queue already has it; skipped"; continue; }
  say "scvenv $cell start (A7, GPU, parallel)"
  while [ $crashes -lt 5 ]; do
    queue_has "$cell" && { say "$cell: main queue reached it; worker stops, queue resumes from the records"; exit 0; }
    while [ "$(freemb)" -lt 3000 ]; do sleep 60; done   # A7 RAM guard
    before=$(nrec "$rec")
    timeout $FIT_LIMIT "$py" scripts/run_w18.py --cell "$cell" --records "$rec" --max-fits 8; code=$?
    if [ $code -eq 124 ] && [ "$(nrec "$rec")" = "$before" ]; then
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
  say "scvenv $cell finished (A7)"
done
say "done"
