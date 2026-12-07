"""W30 A1 (docs/prereg/W30_scale.md): write the run counts fixed by the preregistered rule from the
pilot timing into run_w30.py and W30_scale.amendments.md. No outcome is read.
    .venv311/Scripts/python.exe scripts/w30_a1.py
"""
import datetime
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
timing = json.loads((ROOT / "results/w30/pilot/w30_pilot_timing.json").read_text(encoding="utf-8"))
runner = ROOT / "scripts/run_w30.py"
import sys; sys.path.insert(0, str(ROOT / "scripts"))  # noqa: E401,E702
import run_w30  # noqa: E402

runs = {c: (timing[c]["R"] if c in timing else None) for c in run_w30.CELLS}
src = runner.read_text(encoding="utf-8")
src, n = re.subn(r"RUNS = \{c: None for c in CELLS\}", "RUNS = " + json.dumps(runs, indent=4).replace("null", "None"), src)
assert n == 1, "RUNS line not found (A1 already applied?)"
runner.write_text(src, encoding="utf-8")

rows = "\n".join(f"| `{c}` | {timing[c]['fits'] if c in timing else 0} | "
                 f"{timing[c]['median_seconds'] if c in timing else 'n/a'} | "
                 f"{runs[c] if runs[c] is not None else 'not run (too slow or no pilot fit)'} |"
                 for c in run_w30.CELLS)
(ROOT / "docs/prereg/W30_scale.amendments.md").write_text(f"""# W30 amendments

## A1 ({datetime.date.today().isoformat()}): run counts from the pilot, before any scored run

Written by `scripts/w30_a1.py` from `results/w30/pilot/w30_pilot_timing.json` (fit seconds only;
the pilot's outcomes were never read). Rule as preregistered:
R = min(1000, max(200, 100 * floor(7200 / (100 * t)))), not run if 200 * t > 3 hours.

| cell | pilot fits | median seconds | R |
|---|---|---|---|
{rows}

Operational change, no effect on outcomes: `scripts/run_w30.sh` waits before each batch until at
least 3 GB of memory is available and, for dpsynth cells, until Docker is up (the laptop had about
0.5 GB free and Docker was off when the pilot started on 26 Nov). The pilot and the scored runs
were started by `scripts/run_w30_chain.sh` so they run with no supervising session.
""", encoding="utf-8")
print(json.dumps(runs))
