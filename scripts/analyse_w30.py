"""W30 analysis (docs/prereg/W30_scale.md).

    .venv311/Scripts/python.exe scripts/analyse_w30.py --pilot   # median fit time + R per cell (timing only)
    .venv311/Scripts/python.exe scripts/analyse_w30.py           # S1-S5 -> results/w30/w30_summary.json
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_w15 import ALPHA, Q1_THRESHOLD, cell_summary, delta_lb  # noqa: E402
from analyse_w24 import largest_eps  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
W30 = ROOT / "results" / "w30"
W15_SUMMARY = ROOT / "results" / "planted_bench" / "w15_summary.json"


def load(p: Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def median(xs: list):
    xs = sorted(xs)
    return (xs[(len(xs) - 1) // 2] + xs[len(xs) // 2]) / 2 if xs else None


def runs_for(t: float):
    """Prereg rule. None = not run (200 runs would exceed 3 hours)."""
    if 200 * t > 3 * 3600:
        return None
    return min(1000, max(200, 100 * math.floor(7200 / (100 * t)))) if t > 0 else 1000


def pilot() -> dict:
    """Seconds only: the pilot's outcomes are never read (prereg)."""
    by = {}
    for r in load(W30 / "pilot" / "w30_pilot.jsonl"):
        by.setdefault(r["cell"], []).append(float(r.get("seconds") or 0))
    return {c: dict(fits=len(s), median_seconds=median(s), R=runs_for(median(s))) for c, s in sorted(by.items())}


def rate(cat: dict) -> float:
    return cat["x1"] / cat["n1"]


def analyse(records: list, w15: dict) -> dict:
    by, seen = {}, set()
    for r in records:  # first record per (cell, run) wins, as W15 A3
        if (r["cell"], r["run"]) not in seen:
            seen.add((r["cell"], r["run"]))
            by.setdefault(r["cell"], []).append(r)
    cells = {k: cell_summary(v) for k, v in sorted(by.items())}
    for k, s in cells.items():
        c = s["cat"]
        s["largest_eps"] = largest_eps(c["L1"], c["U0"])
        s["delta_lb_eps3"] = delta_lb(c["L1"], c["U0"], 3.0)
        s["rate_included"] = rate(c)
        s["median_seconds"] = median([float(r["seconds"]) for r in by[k] if r.get("seconds") is not None])
    der = {k: s for k, s in cells.items() if s["role"] == "derived" and s["tested"]}
    ctl = {k: s for k, s in cells.items() if s["role"] == "control" and s["tested"]}
    s5 = {}
    for k, s in der.items():
        cfg, table = k.split("__")
        src, size = table.rsplit("_", 1)
        ref = w15["cells"].get(f"{cfg}__{src}")
        if size == "full" and ref and ref["tested"]:
            s5[k] = dict(w30=rate(s["cat"]), w15_2000_rows=rate(ref["cat"]),
                         held=rate(s["cat"]) >= rate(ref["cat"]) - 0.10)

    def verdict(items: list) -> str:
        return "not tested" if not items else ("held" if all(items) else "did not hold")

    pred = dict(
        S1=verdict([s["cat"]["delta_lb_eps1"] > Q1_THRESHOLD for s in der.values()]),
        S2=verdict([s["cat"]["x0_completed"] == 0 for s in der.values()]),
        S3=verdict([s["cat"]["delta_lb_eps1"] == 0.0 for s in ctl.values()]),
        S4=verdict([s["delta_lb_eps3"] > 0 for s in der.values() if s["completed"] >= 600]),
        S5=verdict([v["held"] for v in s5.values()]),
    )
    return dict(prereg="docs/prereg/W30_scale.md", alpha=ALPHA, cells=cells, s5=s5, predictions=pred,
                not_tested=sorted(k for k, s in cells.items() if not s["tested"]))


def _self_check() -> None:
    assert runs_for(5.0) == 1000 and runs_for(30.0) == 200 and runs_for(20.0) == 300
    assert runs_for(60.0) is None and runs_for(54.0) == 200


def main() -> None:
    _self_check()
    if "--pilot" in sys.argv:
        out = pilot()
        (W30 / "pilot" / "w30_pilot_timing.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(json.dumps(out, indent=1))
        return
    out = analyse(load(W30 / "w30.jsonl") + load(W30 / "w15_w30_lane.jsonl"), json.loads(W15_SUMMARY.read_text(encoding="utf-8")))
    (W30 / "w30_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("predictions", "not_tested")}))


if __name__ == "__main__":
    main()
