#!/usr/bin/env bash
# W15 end to end, independent of any Claude session: drivers in parallel, synthcity alone, up to
# three passes to finish leftovers (complete, failed-stopped or capped cells exit at once), then
# analysis, generated tables and a local commit. Resumable: just start it again.
#   powershell Start-Process bash -ArgumentList scripts/run_w15_supervise.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
B=results/planted_bench
LOG=$B/w15_supervisor.log
PROJ=.venv311/Scripts/python.exe
say() { echo "$(date '+%F %T') $*" >> "$LOG"; }

docker_up() {
  docker info >/dev/null 2>&1 && return 0
  say "docker down: starting Docker Desktop"
  powershell.exe -NoProfile -Command "Start-Process 'C:\Program Files\Docker\Docker\Docker Desktop.exe'"
  for _ in $(seq 60); do sleep 10; docker info >/dev/null 2>&1 && return 0; done
  say "docker did not come up in 10 minutes"; return 1
}

# hold the laptop awake (same call video players use; no setting changed) until W15_DONE exists
powershell.exe -NoProfile -WindowStyle Hidden -Command "
  Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);';
  while (-not (Test-Path '$B/W15_DONE')) { [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; Start-Sleep 60 }" &

for pass in 1 2 3; do
  say "pass $pass start"
  { docker_up && bash scripts/run_w15_all.sh docker >> $B/w15_docker.log 2>&1; } & d=$!
  bash scripts/run_w15_all.sh local 0 2 >> $B/w15_local0.log 2>&1 & l0=$!
  bash scripts/run_w15_all.sh local 1 2 >> $B/w15_local1.log 2>&1 & l1=$!
  wait $d $l0 $l1  # the three drivers only (not the keep-awake loop)
  bash scripts/run_w15_all.sh sc >> $B/w15_sc.log 2>&1  # synthcity alone (~9 GB per fit)
  say "pass $pass end"
done

say "analysis"
$PROJ scripts/analyse_w15.py >> "$LOG" 2>&1 \
  && $PROJ scripts/build_w15_figure_data.py >> "$LOG" 2>&1 \
  && $PROJ scripts/build_cost_table.py >> "$LOG" 2>&1 \
  && $PROJ scripts/build_prereg_table.py >> "$LOG" 2>&1 \
  && git add $B/w15*.jsonl $B/w15_summary.json research/paper_tool/tables/ \
  && git commit -q -m "results(W15): certified delta for data-derived metadata, all cells" \
  && say "committed $(git log --oneline -1)" || say "analysis or commit FAILED: see above"
touch $B/W15_DONE
say "W15 DONE"
