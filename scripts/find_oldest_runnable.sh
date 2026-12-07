#!/usr/bin/env bash
# W17 A2/A3: oldest version that installs AND completes one smoke fit (scratch records; only the
# status/error text is read). Dependencies are resolved as of the version's PyPI upload date + 1 day
# (uv --exclude-newer), trying Python 3.10, 3.9, 3.8.
#   bash scripts/find_oldest_runnable.sh <env> <cell> <pip-name> "<extra reqs>" v1 v2 ...
set -u
cd "$(dirname "$0")/.."
ENVS=../envs LOG=results/w17/w17_installs.log
env=$1 cell=$2 pkg=$3 extra=$4; shift 4
S=$(mktemp -d)
for v in "$@"; do
  up=$(python -c "import json,sys;d=json.load(open('results/w17/w17_static.json'))['libraries'][sys.argv[1]]['signatures'];r=next(iter(d.values()))['per_version'];print(next(x['uploaded'] for x in r if x['version']==sys.argv[2]))" "$pkg" "$v")
  cut=$(python -c "import datetime,sys;print((datetime.date.fromisoformat(sys.argv[1])+datetime.timedelta(days=1)).isoformat())" "$up")
  for pyv in ${PYVERS:-3.10 3.9 3.8}; do
    rm -rf "$ENVS/$env"
    uv venv -q -p "$pyv" "$ENVS/$env" >> "$ENVS/$env.pip.log" 2>&1 || continue
    if uv pip install -q --python "$ENVS/$env/Scripts/python.exe" --exclude-newer "$cut" "$pkg==$v" $extra >> "$ENVS/$env.pip.log" 2>&1; then break; fi
    echo "$(date '+%F %T') $env NOT INSTALLABLE: $pkg==$v py$pyv deps<=$cut" >> "$LOG"; rm -rf "$ENVS/$env"
  done
  [ -x "$ENVS/$env/Scripts/python.exe" ] || continue
  rm -f "$S"/smoke.jsonl
  timeout 1800 "$ENVS/$env/Scripts/python.exe" scripts/run_w17.py --cell "$cell" --records "$S/smoke.jsonl" --max-fits 1 >/dev/null 2>&1
  st=$(python -c "import json,sys;r=json.loads(open(sys.argv[1]).read().splitlines()[-1]);print(r['status'], r.get('error','')[:150].replace(chr(10),' '))" "$S/smoke.jsonl" 2>/dev/null || echo "no record")
  echo "$(date '+%F %T') $env $pkg==$v py$pyv deps<=$cut smoke: $st" >> "$LOG"
  case "$st" in ran*) echo "$(date '+%F %T') $env OLDEST RUNNABLE: $pkg==$v py$pyv deps<=$cut" >> "$LOG"; rm -rf "$S"; exit 0;; esac
done
rm -rf "$S"; echo "$(date '+%F %T') $env: no runnable version in list" >> "$LOG"
