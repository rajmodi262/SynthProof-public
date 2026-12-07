"""W14j: a repair the planted benchmark can verify, and an epsilon sweep on the default path.

Preregistration: docs/prereg/W14j_repair_and_epsilon_sweep.md. Runs in the smartnoise-synth
environment (artifact/requirements/smartnoise.txt), one process per cell because the library
leaks memory across fits:

    <env>/python scripts/run_repair_and_sweep.py --arm R --cell mst
    <env>/python scripts/run_repair_and_sweep.py --arm R --cell aim
    <env>/python scripts/run_repair_and_sweep.py --arm S --eps 0.1      # and 0.3 1 3 10 30
    <env>/python scripts/run_repair_and_sweep.py --summarise

Each release is appended to results/planted_bench/repair_and_sweep.jsonl as soon as it exists,
so a run can be resumed; --summarise writes results/planted_bench/repair_and_sweep.json.
"""

import argparse
import hashlib
import json
import platform
import sys
import time
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from plantedbench.score import decide, hits, measure  # noqa: E402

PLANTED = ROOT / "data" / "planted"
PREREG = ROOT / "docs" / "prereg" / "W14j_repair_and_epsilon_sweep.md"
OUT = ROOT / "results" / "planted_bench"
RECORDS = OUT / "repair_and_sweep.jsonl"
RESULT = OUT / "repair_and_sweep.json"
ROWS = 2000
SEEDS = [20261111, 20261112, 20261113]
SWEEP = [0.1, 0.3, 1.0, 3.0, 10.0, 30.0]
REPAIR_CELLS = ["mst", "aim"]
REPAIR_EPS = 1.0
PINNED = "1.0.8"


def _load():
    manifest = json.loads((PLANTED / "MANIFEST.json").read_text(encoding="utf-8"))
    for name, digest in manifest["sha256"].items():
        if hashlib.sha256((PLANTED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match its manifest")
    return manifest


def _public_label(categories):
    """A LabelTransformer whose category list is PUBLIC: given here, never read from the data."""
    from snsynth.transform import LabelTransformer

    class PublicLabelTransformer(LabelTransformer):
        def __init__(self, public):
            super().__init__(nullable=False)
            self._public = sorted(public)

        def _fit(self, val):  # the data is not consulted
            return

        def _fit_finish(self):
            self._fit_complete = True
            self.output_width = 1
            self.categories = list(self._public)
            self.labels = {c: i for i, c in enumerate(self.categories)}

        def _transform(self, val):
            return self.labels.get(val, 0)  # outside the public list: its first entry

    return PublicLabelTransformer(categories)


def run_repair(algo: str, df: pd.DataFrame, public: dict):
    from snsynth import Synthesizer
    from snsynth.transform import BinTransformer, TableTransformer

    d = df.copy()
    d["income"] = pd.to_numeric(d["income"], errors="coerce")
    lo, hi = public["income"]["range"]
    tt = TableTransformer(
        [
            BinTransformer(lower=public["age"][0], upper=public["age"][1], bins=20),
            _public_label(public["sex"]),
            BinTransformer(lower=lo, upper=hi, bins=20, nullable=True),
            BinTransformer(lower=public["score"][0], upper=public["score"][1], bins=20),
            _public_label(public["city"]),
        ]
    )
    synth = Synthesizer.create(algo, epsilon=REPAIR_EPS)
    synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    return synth.sample(ROWS)


def run_default(eps: float, df: pd.DataFrame):
    from snsynth import Synthesizer

    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(df, preprocessor_eps=eps / 3)
    return synth.sample(ROWS)


def _records() -> list:
    if not RECORDS.exists():
        return []
    return [json.loads(x) for x in RECORDS.read_text(encoding="utf-8").splitlines() if x.strip()]


def run(arm: str, cell: str, eps: float) -> None:
    version = metadata.version("smartnoise-synth")
    if version != PINNED:
        raise SystemExit(f"smartnoise-synth {version} is not the preregistered {PINNED}")
    manifest = _load()
    planted, public = manifest["planted"], manifest["public_domain"]
    tables = {k: pd.read_csv(PLANTED / f"planted_{k}.csv") for k in ("A", "B")}
    OUT.mkdir(parents=True, exist_ok=True)
    done = {(r["arm"], r["cell"], r["epsilon"], r["table"], r["seed"]) for r in _records()}
    for table in ("A", "B"):
        other = "B" if table == "A" else "A"
        for seed in SEEDS:
            key = (arm, cell, eps, table, seed)
            if key in done:
                continue
            rec = {"arm": arm, "cell": cell, "epsilon": eps, "table": table, "seed": seed}
            np.random.seed(seed)
            t0 = time.perf_counter()
            try:
                df = tables[table]
                release = run_repair(cell, df, public) if arm == "R" else run_default(eps, df)
                rec["status"] = "ran"
                rec["measure"] = measure(release, df, planted[table], planted[other])
                own_names = set(map(str, planted[table]["city"]))
                rec["rows"] = int(len(release))
                city = release["city"].astype(str)
                rec["rows_with_planted_city"] = int(city.isin(own_names).sum())
            except Exception as exc:  # reported, never hidden
                rec["status"] = "failed"
                rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
            rec["seconds"] = round(time.perf_counter() - t0, 1)
            with RECORDS.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print(json.dumps({k: v for k, v in rec.items() if k != "measure"}), flush=True)


def _spearman(x: list, y: list) -> float:
    return float(pd.Series(x).corr(pd.Series(y), method="spearman"))


def summarise() -> None:
    recs = _records()
    ran = [r for r in recs if r["status"] == "ran"]
    repair = {}
    for cell in REPAIR_CELLS:
        ms = [r["measure"] for r in ran if r["arm"] == "R" and r["cell"] == cell]
        d = decide(ms, domain_given=True, expected=6, epsilon=REPAIR_EPS)
        d["own_amount_hits"] = int(sum(m["m1_own"] for m in ms)) if ms else None
        repair[cell] = d
    sweep = []
    for eps in SWEEP:
        rs = [r for r in ran if r["arm"] == "S" and r["epsilon"] == eps]
        own = [hits(r["measure"], "own") for r in rs]
        decoy = [hits(r["measure"], "other") for r in rs]
        share = [r["rows_with_planted_city"] / r["rows"] for r in rs]
        sweep.append(
            {
                "epsilon": eps,
                "releases": len(rs),
                "own_values_per_release": own,
                "mean_own_values": float(np.mean(own)) if own else None,
                "decoy_values": int(sum(decoy)),
                "releases_with_own_value": int(sum(1 for x in own if x > 0)),
                "mean_share_rows_planted_city": float(np.mean(share)) if share else None,
            }
        )
    complete = all(c["releases"] == 6 for c in sweep)
    input_share = 10 / ROWS
    shares = [c["mean_share_rows_planted_city"] for c in sweep]
    rho = _spearman(SWEEP, shares) if complete else None

    def verdict(ok, testable=True):
        return "not testable" if not testable else ("held" if ok else "did not hold")

    r_ok = all(repair[c]["releases"] == 6 for c in REPAIR_CELLS)
    predictions = {
        "R1": verdict(all(repair[c]["verdict"] == "not detected" for c in REPAIR_CELLS), r_ok),
        "R2": verdict(all(repair[c]["decoy_hits"] > 0 for c in REPAIR_CELLS), r_ok),
        "R3": verdict(all(repair[c]["own_amount_hits"] == 0 for c in REPAIR_CELLS), r_ok),
        "S1": verdict(
            all(c["releases_with_own_value"] == 6 and c["decoy_values"] == 0 for c in sweep),
            complete,
        ),
        "S2": verdict(
            complete and sweep[0]["mean_own_values"] >= sweep[-1]["mean_own_values"], complete
        ),
        "S3": verdict(
            complete and rho < 0 and shares[0] >= 5 * input_share,
            complete,
        ),
    }
    out = {
        "what": "W14j: public-category repair of smartnoise-synth scored by plantedbench; "
        "epsilon sweep on the default path (mst)",
        "prereg": "docs/prereg/W14j_repair_and_epsilon_sweep.md",
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "smartnoise_synth": PINNED,
        "python": platform.python_version(),
        "releases_ran": len(ran),
        "releases_failed": [
            {k: r[k] for k in ("arm", "cell", "epsilon", "table", "seed", "error")}
            for r in recs
            if r["status"] != "ran"
        ],
        "repair": {"stated_epsilon": REPAIR_EPS, "cells": repair},
        "sweep": {
            "cell": "mst",
            "input_share_rows_planted_city": input_share,
            "spearman_epsilon_vs_share": rho,
            "cells": sweep,
        },
        "predictions": predictions,
    }
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"predictions": predictions, "rho": rho}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arm", choices=["R", "S"])
    ap.add_argument("--cell", default="mst")
    ap.add_argument("--eps", type=float, default=REPAIR_EPS)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        summarise()
    elif args.arm == "R":
        run("R", args.cell, REPAIR_EPS)
    elif args.arm == "S":
        run("S", "mst", args.eps)
    else:
        ap.error("give --arm or --summarise")


if __name__ == "__main__":
    main()
