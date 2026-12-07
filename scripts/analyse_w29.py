"""W29 analysis (docs/prereg/W29_ds_index_range.md): D1 and D2, with W20's cells as the paired arm.
Written before any W29 result exists.
    .venv311/Scripts/python.exe scripts/analyse_w29.py   # writes results/w29/w29_summary.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_w15 as a15  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results" / "w29"


def load(*paths):
    return [json.loads(l) for p in paths if p.exists()
            for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def w20_scored(records: list) -> dict:
    """Score each cell exactly as W20 does (the prereg: "identical to W20 ... scoring"): tested at
    >= 90 completed runs of 100. Amendment A1 (23 Nov 19:50) corrects the first version of this
    script, which reused W15's 200-run rule (>= 150) by mistake; no prediction changes."""
    import analyse_w20 as a20
    by, seen = {}, set()
    for r in records:  # first record of a run wins, as in run_w15
        key = (r["cell"], r["run"])
        if key not in seen:
            seen.add(key)
            by.setdefault(r["cell"], []).append(r)
    return {k: a20.cell(v) for k, v in by.items()}


def main() -> None:
    first = w20_scored(load(R / "w29.jsonl"))
    w20 = json.loads((ROOT / "results/w20/w20_summary.json").read_text(encoding="utf-8"))["cells"]
    out = dict(prereg="docs/prereg/W29_ds_index_range.md", cells={})
    held1 = held2 = tested = 0
    for t in ("planted", "texas"):
        f, last = first.get(f"ds_correlated_public_first__{t}"), w20[f"ds_correlated_public__{t}"]
        if not f or not f["tested"]:
            out["cells"][t] = dict(tested=False)
            continue
        tested += 1
        d1 = f["cat"]["delta_lb_eps1"] == 0.0
        d2 = f["cat"]["x0"] >= 1
        held1 += d1
        held2 += d2
        out["cells"][t] = dict(tested=True, sorts_first=f["cat"], sorts_last_w20=last["cat"], D1=d1, D2=d2)
    out["predictions"] = dict(D1=dict(tested=tested, held=held1), D2=dict(tested=tested, held=held2))
    (R / "w29_summary.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out["predictions"]))


if __name__ == "__main__":
    main()
