#!/usr/bin/env bash
# W24 driver (docs/prereg/W24_large_cell.md): one cell, 2,000 runs, after W23 has finished.
# Same driver rules as the W17/W18 queue with the single-attempt amendment (30-minute fit limit,
# 5-crash stop); the 12-hour cell cap lives in run_w24.py. Resumable. Ends with the analysis.
#   powershell Start-Process bash -ArgumentList scripts/run_w24.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
py=../envs/snvenv/Scripts/python.exe
cell=sn_mst__texas
rec=results/w24/w24.jsonl
LOG=results/w24/w24.log
FIT_LIMIT=1800
mkdir -p results/w24
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
nrec() { [ -f "$1" ] && wc -l < "$1" | tr -d " " || echo 0; }

# wait for W23; the regex run_w2[3]\.py cannot match the text of this command itself
while [ "$(powershell.exe -NoProfile -Command "@(Get-CimInstance Win32_Process | ? CommandLine -match 'run_w2[3]\.py').Count" | tr -d '\r')" != "0" ]; do sleep 60; done
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path 'results/w24/W24_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

say "$cell start"
crashes=0
while [ $crashes -lt 5 ]; do
  before=$(nrec "$rec")
  timeout $FIT_LIMIT "$py" scripts/run_w24.py --cell "$cell" --max-fits 8; code=$?
  if [ $code -eq 124 ] && [ "$(nrec "$rec")" = "$before" ]; then
    "$py" scripts/run_w24.py --cell "$cell" --mark-timeout && say "one fit > 30 min, recorded failed"; continue
  fi
  [ $code -eq 124 ] && continue  # the batch wrote records before the limit: the next batch resumes
  [ $code -eq 3 ] && continue
  [ $code -eq 0 ] && break
  crashes=$((crashes + 1)); say "exited $code (crash $crashes of 5)"; sleep 30
done
say "$cell finished: $(nrec "$rec") records"
.venv311/Scripts/python.exe scripts/analyse_w24.py >> "$LOG" 2>&1 || say "analysis FAILED"
touch results/w24/W24_DONE
say "W24 DONE"
