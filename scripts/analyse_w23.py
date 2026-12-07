"""W23 analysis (docs/prereg/W23_mostlyai_diagnostic.md, exploratory).

Per condition: fits, token in the fitted codes, token in the release, and the appearance rate that
mostlyai-engine 2.4.0's rare-value selection implies if its value-protection budget is split equally
over the table's columns plus one (analysis.py:359-381): a count of 1 plus Laplace(splits/eps) noise,
truncated, must reach 5, so P = 0.5 * exp(-(5 - 1) * eps / splits).

    .venv311/Scripts/python.exe scripts/analyse_w23.py   # writes results/w23/w23_summary.json
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPS_VP = {"C0_default": 1.0, "C1_vp_eps10": 10.0, "C2_vp_eps025": 0.25, "C3_no_protection": None}
THRESHOLD = 5  # dp_non_rare default


def implied(eps: float | None, splits: int) -> float:
    return 1.0 if eps is None else 0.5 * math.exp(-(THRESHOLD - 1) * eps / splits)


def analyse(records: list, n_columns: int) -> dict:
    splits = n_columns + 1  # tgt mode: all columns plus the sequence length
    out = {}
    for cond, eps in EPS_VP.items():
        rs = [r for r in records if r["condition"] == cond and r["status"] == "ran"]
        out[cond] = dict(fits=len(rs), in_codes=sum(bool(r["in_codes"]) for r in rs),
                         appeared=sum(bool(r["appeared"]) for r in rs),
                         appeared_not_in_codes=sum(bool(r["appeared"]) and r["in_codes"] is False for r in rs),
                         value_protection_epsilon=eps, implied_rate=implied(eps, splits))
    return dict(prereg="docs/prereg/W23_mostlyai_diagnostic.md", n_columns=n_columns, splits=splits,
                conditions=out)


def main() -> None:
    recs = [json.loads(l) for l in (ROOT / "results/w23/w23_mostlyai.jsonl").read_text(encoding="utf-8").splitlines()]
    import pandas as pd
    n_columns = pd.read_csv(ROOT / "data/planted/planted_A.csv", nrows=1).shape[1]
    s = analyse(recs, n_columns)
    (ROOT / "results/w23/w23_summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(json.dumps(s))


if __name__ == "__main__":
    assert abs(implied(1.0, 6) - 0.5 * math.exp(-4 / 6)) < 1e-12 and implied(None, 6) == 1.0  # self-check
    main()
