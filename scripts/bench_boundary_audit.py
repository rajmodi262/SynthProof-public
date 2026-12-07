"""How long the boundary auditor takes, on the sheets the paper discusses.

Two kinds of sheet: the six real releases (documentation only, no noisy-step list), and a
SynthProof console release, whose RB5 check recomposes epsilon from the signed event list with two
accountants. Writes results/boundary_audit_timing.json; the paper quotes runtime only from it.

    python -m scripts.bench_boundary_audit
"""

import json
import platform
import statistics
import time
from pathlib import Path

from fastapi.testclient import TestClient

from synthproof.api.main import app
from synthproof.audit.boundary import audit_sheet

ROOT = Path(__file__).resolve().parents[1]
REPEATS = 200


def _console_sheet() -> dict:
    body = {"dataset": "toy", "mechanism": "pairwise", "target_eps": 1.0, "rows": 300, "seed": 1}
    text = TestClient(app).post("/api/run", json=body).text
    for frame in text.split("\n\n"):
        lines = frame.split("\n")
        if "event: done" in lines:
            data = "\n".join(line[6:] for line in lines if line.startswith("data: "))
            return json.loads(data)["sheet"]
    raise SystemExit("the run produced no done frame")


def _time(sheets) -> dict:
    ms = []
    for _ in range(REPEATS):
        for s in sheets:
            t0 = time.perf_counter()
            audit_sheet(s)
            ms.append((time.perf_counter() - t0) * 1000.0)
    ms.sort()
    return {
        "audits": len(ms),
        "median_ms": statistics.median(ms),
        "p99_ms": ms[int(len(ms) * 0.99) - 1],
        "max_ms": ms[-1],
    }


def main() -> None:
    corpus = json.loads((ROOT / "research/real_releases/releases.json").read_text(encoding="utf-8"))
    out = {
        "repeats_per_sheet": REPEATS,
        "machine": {"python": platform.python_version(), "processor": platform.processor()},
        "real_release_sheets": _time([r["sheet"] for r in corpus["releases"]]),
        "console_sheet_with_event_recomposition": _time([_console_sheet()]),
    }
    path = ROOT / "results" / "boundary_audit_timing.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
