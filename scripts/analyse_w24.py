"""W24 analysis (docs/prereg/W24_large_cell.md): scores P1-P4 from results/w24/w24.jsonl.

    .venv311/Scripts/python.exe scripts/analyse_w24.py   # writes results/w24/w24_summary.json
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyse_w15 import ALPHA, cell_summary, delta_lb  # noqa: E402
from analyse_w22 import attack  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MIN_COMPLETED = 1500


def largest_eps(l1: float, u0: float) -> float:
    """Largest epsilon with delta_LB > 0, i.e. ln(L1 / U0)."""
    return math.log(l1 / u0) if l1 > 0 and u0 > 0 else (math.inf if l1 > 0 else 0.0)


def analyse(records: list) -> dict:
    runs = [r for r in records if r["cell"] == "sn_mst__texas"]
    s = cell_summary(runs)
    s["tested"] = s["completed"] >= MIN_COMPLETED  # W24's threshold, not W15's
    cat, a = s["cat"], attack(s["cat"])
    held = lambda ok: "held" if ok else "did not hold"  # noqa: E731
    pred = {"P1": held(cat["delta_lb_eps1"] >= 0.9), "P2": held(delta_lb(cat["L1"], cat["U0"], 5.0) > 0),
            "P3": held(a["fpr_upper"] <= 0.005 and a["tpr_ci95"][0] >= 0.95), "P4": held(cat["x0"] == 0)}
    if not s["tested"]:
        pred = {k: "not tested" for k in pred}
    secs = sorted(r["seconds"] for r in runs if r.get("seconds") is not None)
    return dict(prereg="docs/prereg/W24_large_cell.md", alpha=ALPHA, cell=s, attack=a, predictions=pred,
                largest_eps=largest_eps(cat["L1"], cat["U0"]), delta_lb_eps5=delta_lb(cat["L1"], cat["U0"], 5.0),
                median_seconds=secs[len(secs) // 2] if secs else None)


def main() -> None:
    recs = [json.loads(l) for l in (ROOT / "results/w24/w24.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    out = analyse(recs)
    (ROOT / "results/w24/w24_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("predictions", "largest_eps", "delta_lb_eps5", "median_seconds")}))


if __name__ == "__main__":
    main()
