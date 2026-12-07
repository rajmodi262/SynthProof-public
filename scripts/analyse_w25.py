"""W25 analysis (docs/prereg/W25_natural_targets.md): N1-N3 from results/w25/w25.jsonl.

N1-N3 are W15's Q1-Q3 with the same thresholds, so W15's scoring is reused unchanged; only the
numeric channel (none in W25) is dropped from the output.
    .venv311/Scripts/python.exe scripts/analyse_w25.py   # writes results/w25/w25_summary.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_w15 as a15  # noqa: E402
from analyse_w15 import delta_lb  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BASES = ROOT / "data" / "w25_bases"


def main() -> None:
    recs = [json.loads(l) for f in ("w25.jsonl", "w25_b.jsonl")  # A1: two lanes, never the pilot
            for l in (ROOT / "results/w25" / f).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = a15.analyse(recs)
    out["prereg"] = "docs/prereg/W25_natural_targets.md"
    for s in out["cells"].values():
        s.pop("num", None)
        c = s["cat"]
        c["delta_lb_eps5"] = delta_lb(c["L1"], c["U0"], 5.0)
    p = out.pop("predictions")
    out["predictions"] = {"N1": p["Q1"], "N2": p["Q2"], "N3": p["Q3"], "not_tested": p["not_tested"]}
    out["one_person_share"] = {t: len(json.loads((BASES / f"{t}.public.json").read_text())["pool"]) / 2000
                               for t in ("diabetes_diag", "crc_ma", "crc_tx")}
    (ROOT / "results/w25/w25_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["predictions"]))


if __name__ == "__main__":
    main()
