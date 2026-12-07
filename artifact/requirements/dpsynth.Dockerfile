# The environment of experiment W14o. DPSynth needs Python 3.12 or later.
#   docker build -t dpsynth-audit -f artifact/requirements/dpsynth.Dockerfile .
#   docker run --rm -v "$PWD":/w -w /w dpsynth-audit python scripts/run_certified_audit_w14o.py --cell declared
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir \
    "dpsynth @ git+https://github.com/google-parfait/dpsynth.git@c3acc070fb5b2a8f1918eddbb0938c8f064e4146" \
    pandas numpy
RUN pip freeze > /pip_freeze.txt
