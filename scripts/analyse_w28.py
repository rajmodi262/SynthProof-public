"""W28 analysis (docs/prereg/W28_threshold_boundary.md + A1): T1-T4.
    .venv311/Scripts/python.exe scripts/analyse_w28.py   # writes results/w28/w28_summary.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_w15 as a15  # noqa: E402

R = Path(__file__).resolve().parents[1] / "results" / "w28"


def main() -> None:
    recs = [json.loads(l) for f in ("w28.jsonl", "w28_m.jsonl") if (R / f).exists()  # never the pilot
            for l in (R / f).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = a15.analyse(recs)
    out["prereg"] = "docs/prereg/W28_threshold_boundary.md"
    out.pop("predictions")
    cells = out["cells"]
    for s in cells.values():
        s.pop("num", None)
    tested = lambda pre: [k for k in cells if k.startswith(pre) and cells[k]["tested"]]  # noqa: E731
    lb = lambda k: cells[k]["cat"]["delta_lb_eps1"]  # noqa: E731
    t1, t2 = tested("mostly_vp__") , tested("ref_supp10__")
    t1 = [k for k in t1 if k.endswith("-k5")]
    t2 = [k for k in t2 if k.endswith("-k10")]
    ctrl = [k for k, s in cells.items() if s["role"] == "control" and s["tested"]]
    out["predictions"] = dict(
        T1=dict(tested=len(t1), held=sum(lb(k) > 1e-3 for k in t1)),
        T2=dict(tested=len(t2), held=sum(lb(k) > 1e-3 for k in t2)),
        T3=dict(tested=len(ctrl), held=sum(lb(k) == 0.0 for k in ctrl)),
        T4=dict(tested=len(t1 + t2), held=sum(cells[k]["cat"]["x0_completed"] == 0 for k in t1 + t2)),
        not_tested=sorted(k for k, s in cells.items() if not s["tested"]),
    )
    (R / "w28_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["predictions"]))


if __name__ == "__main__":
    main()
