"""W15 analysis: certified lower bounds on delta for data-derived metadata.

Implements docs/prereg/W15_certified_delta_metadata.md exactly. One record per run (JSONL):
    {"cell": str, "role": "derived"|"control", "included": bool, "status": "ran"|"failed",
     "appeared_cat": bool|null, "appeared_num": bool|null}

    python scripts/analyse_w15.py [records.jsonl ...]   ->  results/planted_bench/w15_summary.json
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from scipy.stats import beta

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "results" / "planted_bench" / "w15.jsonl"
SUMMARY = ROOT / "results" / "planted_bench" / "w15_summary.json"
ALPHA = 0.05            # joint; alpha/2 for each side (Bonferroni)
MIN_COMPLETED = 150     # cells with fewer completed runs are "not tested"
Q1_THRESHOLD = 1e-3
EPS_GRID = [i / 2 for i in range(21)]  # 0, 0.5, ..., 10


def lower(x: int, n: int, a: float) -> float:
    """One-sided Clopper-Pearson lower bound."""
    return 0.0 if x == 0 else float(beta.ppf(a, x, n - x + 1))


def upper(x: int, n: int, a: float) -> float:
    """One-sided Clopper-Pearson upper bound."""
    return 1.0 if x == n else float(beta.ppf(1 - a, x + 1, n - x))


def delta_lb(l1: float, u0: float, eps: float) -> float:
    return max(0.0, l1 - math.exp(eps) * u0)


def counts(runs: list, channel: str) -> dict:
    """Prereg rule: a failed run counts as A=0 if included and A=1 if excluded (conservative)."""
    c = dict(n1=0, x1=0, n0=0, x0=0, x0_completed=0)
    for r in runs:
        failed = r["status"] != "ran"
        a = (not r["included"]) if failed else bool(r[f"appeared_{channel}"])
        side = "1" if r["included"] else "0"
        c["n" + side] += 1
        c["x" + side] += a
        if side == "0" and not failed:
            c["x0_completed"] += a
    return c


def cell_summary(runs: list) -> dict:
    out = dict(role=runs[0]["role"], runs=len(runs),
               completed=sum(r["status"] == "ran" for r in runs))
    out["tested"] = out["completed"] >= MIN_COMPLETED
    for ch in ("cat", "num"):
        c = counts(runs, ch)
        assert c["n1"] and c["n0"], "a cell needs runs on both sides"
        l1, u0 = lower(c["x1"], c["n1"], ALPHA / 2), upper(c["x0"], c["n0"], ALPHA / 2)
        out[ch] = dict(**c, L1=l1, U0=u0, delta_lb_eps1=delta_lb(l1, u0, 1.0),
                       curve=[[e, delta_lb(l1, u0, e)] for e in EPS_GRID],
                       # conditional on the cited source, not on statistics
                       every_eps_if_source_confirms=l1 if c["x0_completed"] == 0 else None)
    return out


def score(cells: dict) -> dict:
    q1 = [k for k, s in cells.items() if s["role"] == "derived" and s["tested"]]
    q2 = [k for k, s in cells.items() if s["role"] == "control" and s["tested"]]
    return dict(
        Q1=dict(tested=len(q1), held=sum(cells[k]["cat"]["delta_lb_eps1"] > Q1_THRESHOLD for k in q1)),
        Q2=dict(tested=len(q2), held=sum(cells[k]["cat"]["delta_lb_eps1"] == 0.0 for k in q2)),
        Q3=dict(tested=len(q1), held=sum(cells[k]["cat"]["x0_completed"] == 0 for k in q1)),
        not_tested=sorted(k for k, s in cells.items() if not s["tested"]),
    )


def analyse(records: list) -> dict:
    # A3: drivers ran twice at once for a while, so a (cell, run) can appear more than once.
    # Same seed, same input; keep the FIRST record (file order, then line order), never by outcome.
    by_cell, seen, dropped = defaultdict(list), set(), 0
    for r in records:
        key = (r["cell"], r.get("run"))
        if key[1] is not None and key in seen:  # every real record carries its run number
            dropped += 1
            continue
        seen.add(key)
        by_cell[r["cell"]].append(r)
    cells = {k: cell_summary(v) for k, v in sorted(by_cell.items())}
    return dict(prereg="docs/prereg/W15_certified_delta_metadata.md", alpha=ALPHA,
                duplicates_dropped=dropped, cells=cells, predictions=score(cells))


def main() -> None:
    # default: w15.jsonl (local libraries) + w15_dpsynth.jsonl (container), written in parallel
    paths = [Path(p) for p in sys.argv[1:]] or sorted(RECORDS.parent.glob("w15*.jsonl"))
    records = [json.loads(line) for p in paths
               for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    SUMMARY.write_text(json.dumps(analyse(records), indent=2), encoding="utf-8")
    print("wrote", SUMMARY.relative_to(ROOT))


if __name__ == "__main__":
    main()
