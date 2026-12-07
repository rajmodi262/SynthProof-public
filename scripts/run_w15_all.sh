#!/usr/bin/env bash
# Run the W15 cells, one fit at a time per process, each library in its own environment.
# Resumable: rerun after any interruption. Modes (each writes its own records file):
#   docker       the DPSynth cells, in the container            -> w15_dpsynth.jsonl
#   local K N    worker K of N over the other non-synthcity cells -> w15.jsonl (K=0), w15_localK.jsonl
#   sc           synthcity alone, AFTER the local workers finish  -> w15_sc.jsonl
#   e.g. bash scripts/run_w15_all.sh local 1 2 >> results/planted_bench/w15_local1.log 2>&1
# Time rules (prereg; clock only, never outcomes): a fit with no release after 30 minutes is
# recorded as failed; a cell stops after 4 hours of wall time with the runs it has.
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
PROJ=.venv311/Scripts/python.exe
FIT_LIMIT=1800
CELL_LIMIT=$((4 * 3600))
MODE=${1:-local} K=${2:-0} N=${3:-1}
case "$MODE" in
  docker) REC=results/planted_bench/w15_dpsynth.jsonl ;;
  sc)     REC=results/planted_bench/w15_sc.jsonl ;;
  *)      REC=results/planted_bench/w15.jsonl; [ "$K" -gt 0 ] && REC=results/planted_bench/w15_local$K.jsonl ;;
esac
py() {  # interpreter for a config
  case "$1" in
    sn_mst|sn_mst_public) echo "$ENVS/snvenv/Scripts/python.exe" ;;
    dpmm_mst)             echo "$ENVS/dpmmvenv/Scripts/python.exe" ;;
    sc_privbayes)         echo "$ENVS/scvenv/Scripts/python.exe" ;;
    ds_correlated)        echo "$ENVS/dsvenv/Scripts/python.exe" ;;
    ref_dphist)           echo "$PROJ" ;;
  esac
}
runner() {  # runner() <cell> <args...>
  local cell=$1; shift
  if [ "$MODE" = docker ]; then
    MSYS_NO_PATHCONV=1 timeout $FIT_LIMIT docker run --rm --name w15dp -v "$(pwd -W)":/w -w /w \
      dpsynth-audit python scripts/run_w15.py --cell "$cell" --records "$REC" "$@"
    local code=$?; [ $code -eq 124 ] && docker kill w15dp >/dev/null 2>&1; return $code
  fi
  timeout $FIT_LIMIT "$(py "${cell%%__*}")" scripts/run_w15.py --cell "$cell" --records "$REC" "$@"
}
ALL=$($PROJ scripts/run_w15.py --list)
case "$MODE" in
  docker) CELLS=$(echo "$ALL" | grep '^dpsynth_') ;;
  # synthcity alone: one privbayes fit can take ~9 GB and freeze a 16 GB laptop
  sc)     CELLS=$(echo "$ALL" | grep '^sc_') ;;
  *)      CELLS=$(echo "$ALL" | grep -v '^dpsynth_' | grep -v '^sc_' | awk -v k="$K" -v n="$N" '(NR - 1) % n == k') ;;
esac
for cell in $CELLS; do
  start=$SECONDS crashes=0
  while [ $crashes -lt 5 ]; do
    if [ $((SECONDS - start)) -ge $CELL_LIMIT ]; then echo "$cell: 4-hour cell limit reached"; break; fi
    runner "$cell" --max-fits 8; code=$?
    if [ $code -eq 124 ]; then              # a batch hit 30 min: retry one fit alone
      runner "$cell" --max-fits 1; code=$?
      if [ $code -eq 124 ]; then             # that single fit hung: record it as failed
        if [ "$MODE" = docker ]; then
          MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W)":/w -w /w dpsynth-audit \
            python scripts/run_w15.py --cell "$cell" --records "$REC" --mark-timeout
        else
          "$(py "${cell%%__*}")" scripts/run_w15.py --cell "$cell" --records "$REC" --mark-timeout
        fi
        echo "$cell: one fit exceeded 30 minutes, recorded as failed"
      fi
      continue
    fi
    [ $code -eq 3 ] && continue            # 8 fits done, more to do
    [ $code -eq 0 ] && break               # cell complete (or stopped by the failure rule)
    crashes=$((crashes + 1))
    echo "$cell: runner exited $code (crash $crashes of 5); retrying in 30 s"; sleep 30
  done
  echo "$(date '+%F %T') $cell finished"
done
echo "$(date '+%F %T') W15 $MODE CELLS DONE"
