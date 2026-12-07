#!/usr/bin/env bash
# One venv per (library, version) for W17 Part 2 and the W18 packages not already in ../envs.
# Install outcome is a reported result (prereg: "not installable" is reported, never scored).
#   bash scripts/setup_w17_w18_envs.sh
set -u
cd "$(dirname "$0")/.."
ENVS=../envs
LOG=results/w17/w17_installs.log
mkdir -p results/w17 results/w18
# old sdists (crlibm, pandas 1.4) need a setuptools that still has distutils.command.upload and
# pkg_resources; applies to pip's isolated build envs too
echo "setuptools<70" > results/w17/build_constraints.txt
export PIP_CONSTRAINT="$(pwd -W)/results/w17/build_constraints.txt"
mk() {  # mk <env> <python-version> <pip spec...>
  local env=$1 pyv=$2; shift 2
  if [ -x "$ENVS/$env/Scripts/python.exe" ] && "$ENVS/$env/Scripts/python.exe" -c "import pandas" 2>/dev/null; then
    echo "$(date '+%F %T') $env exists" >> "$LOG"; return 0
  fi
  py -"$pyv" -m venv "$ENVS/$env" &&
  "$ENVS/$env/Scripts/python.exe" -m pip install -q --upgrade pip >/dev/null 2>&1
  if "$ENVS/$env/Scripts/python.exe" -m pip install -q "$@" >> "$ENVS/$env.pip.log" 2>&1; then
    echo "$(date '+%F %T') $env OK: $*" >> "$LOG"
  else
    echo "$(date '+%F %T') $env NOT INSTALLABLE: $* (see $ENVS/$env.pip.log)" >> "$LOG"
  fi
}
# W17 Part 2: oldest version with the signature (results/w17/w17_static.json)
# smartnoise: oldest with the signature that installs, trying 0.3.0 upwards (prereg Part 2)
for v in 0.3.0 0.3.0.1 0.3.0.2 0.3.1 0.3.2 0.3.3 0.3.4 0.3.5 0.3.5.1 0.3.6 0.3.6.1 0.3.6.2 0.3.7 1.0.0 1.0.1 1.0.2 1.0.3 1.0.4 1.0.5 1.0.6 1.0.8; do
  grep -q "w17_sn_oldest NOT INSTALLABLE: smartnoise-synth==$v " "$LOG" && continue  # tried already
  rm -rf "$ENVS/w17_sn_oldest"
  mk w17_sn_oldest 3.10 "smartnoise-synth==$v"
  "$ENVS/w17_sn_oldest/Scripts/python.exe" -c "import snsynth" 2>/dev/null && break
done
mk w17_ds_0.1.0   3.10 "DataSynthesizer==0.1.0" "pandas<2" "numpy<2"
mk w17_dpmm_0.1.1 3.11 "dpmm==0.1.1"
mk w17_sc_0.1.1   3.10 "synthcity==0.1.1" "pandas<2" "numpy<2"
# W18 packages not in ../envs
mk w18_dpart      3.10 "dpart==0.1.2"
mk w18_mostly     3.11 "mostlyai-engine==2.4.0"
echo "$(date '+%F %T') setup done" >> "$LOG"
