#!/usr/bin/env bash
# W18 amendment A4: put the CUDA build of torch into snvenv for the smartnoise GAN cells.
# snvenv's torch DLLs are locked while any snvenv fit runs, so the GPU copy (envs/snvenv_gpu) is
# built beside it and swapped in by renaming, only in the gap while the queue runs mostly_argn
# (another environment) and no snvenv process is alive. If the gap is missed, nothing changes.
#   powershell Start-Process bash -ArgumentList scripts/swap_snvenv_gpu.sh -WindowStyle Hidden
set -u
cd "$(dirname "$0")/.."
LOG=results/w18/queue.log
E=../envs
say() { echo "$(date '+%F %T') A4 $*" >> "$LOG"; }
snvenv_busy() { powershell.exe -NoProfile -Command "@(Get-CimInstance Win32_Process | ? { \$_.CommandLine -match 'envs[\\\\/]snvenv[\\\\/]' -or \$_.CommandLine -match 'sn_(mwem|pacsynth|dpctgan|patectgan|dpgan|pategan)__' }).Count" | tr -d '\r'; }

while :; do
  grep -q "snvenv sn_dpctgan__planted start" "$LOG" && { say "gap missed (GAN cells already started); snvenv stays CPU"; exit 0; }
  if grep -qE "w18_mostly mostly_argn__planted (start|: environment missing)" "$LOG" && [ "$(snvenv_busy)" = "0" ]; then break; fi
  sleep 5
done
"$E/snvenv_gpu/Scripts/python.exe" -c "import torch, snsynth; assert torch.cuda.is_available()" \
  || { say "snvenv_gpu failed its check; snvenv stays CPU"; exit 1; }
mv "$E/snvenv" "$E/snvenv_cpu" && mv "$E/snvenv_gpu" "$E/snvenv" || { say "rename FAILED; check envs/ by hand"; exit 1; }
if "$E/snvenv/Scripts/python.exe" -c "import torch, snsynth; assert torch.cuda.is_available()"; then
  say "snvenv switched to $("$E/snvenv/Scripts/python.exe" -c 'import torch; print(torch.__version__)') (GPU); CPU copy kept as envs/snvenv_cpu"
else
  mv "$E/snvenv" "$E/snvenv_gpu" && mv "$E/snvenv_cpu" "$E/snvenv"; say "GPU snvenv failed after rename; CPU snvenv restored"
fi
