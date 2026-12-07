#!/usr/bin/env bash
# W30 unattended chain: wait for the pilot -> A1 (run counts by the prereg rule, committed) ->
# scored cells one at a time (run_w30.sh) -> analysis -> results/w30/W30_DONE.
#   powershell Start-Process "C:/Program Files/Git/bin/bash.exe" -ArgumentList scripts/run_w30_chain.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
LOG=results/w30/w30_chain.log
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }
say "chain start; waiting for the pilot"
while [ ! -f results/w30/PILOT_DONE ]; do sleep 60; done
if [ ! -f docs/prereg/W30_scale.amendments.md ]; then
  .venv311/Scripts/python.exe scripts/w30_a1.py >> "$LOG" 2>&1 || { say "A1 FAILED; stopping"; exit 1; }
  git add docs/prereg/W30_scale.amendments.md scripts/run_w30.py scripts/run_w30.sh scripts/w30_a1.py scripts/run_w30_chain.sh
  git commit -q -m "prereg: W30 A1, run counts per cell from the pilot timing (before any scored run)" >> "$LOG" 2>&1 \
    && say "A1 committed $(git rev-parse --short HEAD)" || { say "A1 commit FAILED; stopping"; exit 1; }
fi
say "scored runs start"
"C:/Program Files/Git/bin/bash.exe" scripts/run_w30.sh scored
{ echo "W30 finished $(date '+%F %T')"; grep "predictions" results/w30/w30_scored.log | tail -1; echo "summary: results/w30/w30_summary.json"; } > results/w30/W30_DONE
say "W30 DONE"
