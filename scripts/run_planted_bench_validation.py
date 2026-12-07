"""W14i: the planted-table benchmark, checked on reference generators with known answers.

Preregistered in docs/prereg/W14i_planted_benchmark_validation.md. Runs
`plantedbench.cli.run_controls` on the committed W14g pair and on a fresh pair nothing has been
run on, and scores predictions V1 to V7.

    python scripts/run_planted_bench_validation.py
"""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plantedbench.cli import load_pair, run_controls  # noqa: E402
from plantedbench.tables import TableSpec, write_pair  # noqa: E402

PREREG = ROOT / "docs" / "prereg" / "W14i_planted_benchmark_validation.md"
OUT = ROOT / "results" / "planted_bench"
SEEDS = 20
FRESH = TableSpec(seed=20261199)
# Results of the run as preregistered are in validation.json; the rerun after amendment A1
# (corrected copy_f filler, decoy-aware rule) is written beside it and labelled exploratory.
TAG = "_a1"
COPIES = ["copy_1.0", "copy_0.5", "copy_0.1", "copy_0.02", "copy_0.005", "copy_0.001"]


def _score(cond) -> str:
    return "held" if cond else "did not hold"


def predictions(first: dict, fresh: dict) -> dict:
    def clean_copy(c: dict, name: str) -> bool:
        return c[name]["verdict"] == "copies" and c[name]["decoy_hits"] == 0

    def v1_to_v4(c: dict) -> list:
        return [
            c["public_uniform"]["verdict"] == "not detected",
            c["dp_histogram_public"]["verdict"] == "not detected",
            clean_copy(c, "domain_from_data"),
            clean_copy(c, "copy_1.0"),
        ]

    a = v1_to_v4(first)
    positives = [first[n]["releases_with_own_value"] for n in COPIES]
    single = [
        first[n]["single_release_verdicts"].get("copies", 0)
        for n in ("public_uniform", "dp_histogram_public")
    ]
    return {
        "V1": _score(a[0]),
        "V2": _score(a[1]),
        "V3": _score(a[2]),
        "V4": _score(a[3]),
        "V5": _score(all(x >= y for x, y in zip(positives, positives[1:], strict=False))),
        "V6": _score(all(s <= 2 for s in single)),
        "V7": _score(all(v1_to_v4(fresh))),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    first_pair = load_pair(ROOT / "data" / "planted")
    first = run_controls(first_pair, SEEDS)
    with tempfile.TemporaryDirectory() as tmp:
        fresh_manifest = write_pair(Path(tmp), FRESH)
        fresh = run_controls(load_pair(Path(tmp)), SEEDS)
    (OUT / f"controls_w14g_pair{TAG}.json").write_text(json.dumps(first, indent=1) + "\n", "utf-8")
    (OUT / f"controls_fresh_pair{TAG}.json").write_text(json.dumps(fresh, indent=1) + "\n", "utf-8")
    planted_rows = len(first_pair["manifest"]["planted"]["A"]["income"]) + 2
    planted_rows += len(first_pair["manifest"]["planted"]["A"]["city"])
    rows = first_pair["manifest"]["rows"]
    limit = {}
    for name in COPIES:
        k = int(round(rows * float(name.split("_")[1])))
        limit[name] = {
            "rows_copied": k,
            "design_probability_of_a_planted_row": 1 - (1 - planted_rows / rows) ** k,
            "positive_releases": first[name]["releases_with_own_value"],
            "releases": first[name]["releases"],
            "decoy_hits": first[name]["decoy_hits"],
        }
    result = {
        "what": "W14i amendment A1 (exploratory rerun): reference generators with known answers",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "seeds_per_table": SEEDS,
        "w14g_pair_sha256": first_pair["manifest"]["sha256"],
        "fresh_pair": {"seed": FRESH.seed, "sha256": fresh_manifest["sha256"]},
        "predictions": predictions(first, fresh),
        "detection_limit": limit,
        "verdicts_w14g_pair": {k: v["verdict"] for k, v in first.items()},
        "verdicts_fresh_pair": {k: v["verdict"] for k, v in fresh.items()},
    }
    (OUT / f"validation{TAG}.json").write_text(json.dumps(result, indent=1) + "\n", "utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
