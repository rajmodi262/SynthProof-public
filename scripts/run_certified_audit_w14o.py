"""W14o runner: DPSynth on its documented path and on the path its documentation warns against.

Preregistered in docs/prereg/W14o_dpsynth_two_arms.md (commit 96fd1f9), BEFORE this file was
written. DPSynth needs Python 3.12 or later, so the two cells run in a Linux container that has
the library installed; --summarise needs only numpy and pandas.

    <dpsynth env>/python  scripts/run_certified_audit_w14o.py --cell declared
    <dpsynth env>/python  scripts/run_certified_audit_w14o.py --cell data_derived
    <project>/python      scripts/run_certified_audit_w14o.py --summarise

Every fit appends one record (counts only) to results/planted_bench/certified_audit_w14o.jsonl.
"""

from __future__ import annotations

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
sys.path.insert(0, str(ROOT / "scripts"))
import run_certified_audit as w14l  # noqa: E402

from plantedbench import audit  # noqa: E402

PREREG = ROOT / "docs" / "prereg" / "W14o_dpsynth_two_arms.md"
RECORDS = w14l.OUT / "certified_audit_w14o.jsonl"
RESULT = w14l.OUT / "certified_audit_w14o.json"

# Fixed by the preregistration.
RUNS = 200
K = 5
NAMES = 30
ALPHA = 0.05
EPSILON = 1.0
DELTA = 1e-6
FIT_SEED = 20261500
CANARY_SEED = {"declared": 20261116, "data_derived": 20261117}
PACKAGES = ("dpsynth", "jax", "mbi", "dp-accounting", "numpy", "pandas")


def canary_sets(cell: str, base: pd.DataFrame) -> list:
    rng = np.random.default_rng(CANARY_SEED[cell])
    taken: set = set()
    sets = []
    for r in range(RUNS):
        cs = audit.make_canaries(
            r, base, rng, taken, amount_col=None, name_col="city", n_amounts=0, n_names=NAMES
        )
        # Never reused across arms either: the arm is part of the name.
        cs.values = [f"{v}_{cell}" for v in cs.values]
        cs.rows["city"] = cs.values
        sets.append(cs)
    return sets


def release(cell: str, table: pd.DataFrame, seed: int) -> pd.DataFrame:
    """One DPSynth release, every option at its default; only the city domain differs by arm."""
    import dpsynth
    from dpsynth import domain

    df = table.copy()
    df["income"] = pd.to_numeric(df["income"], errors="coerce")  # the text code N becomes missing
    if cell == "declared":
        city = domain.OpenSetCategoricalAttribute()
    else:
        city = domain.CategoricalAttribute(possible_values=sorted(df["city"].astype(str).unique()))
    domains = {
        "age": domain.NumericalAttribute(min_value=18, max_value=90, dtype="int"),
        "sex": domain.CategoricalAttribute(possible_values=["F", "M"]),
        "income": domain.NumericalAttribute(min_value=0, max_value=200000, dtype="int"),
        "score": domain.NumericalAttribute(min_value=0, max_value=1000, dtype="float"),
        "city": city,
    }
    mechanism = dpsynth.calibrate(dpsynth.TabularConfig(), domains, epsilon=EPSILON, delta=DELTA)
    return mechanism(np.random.default_rng(seed), df).synthetic_data


def _records() -> list:
    if not RECORDS.exists():
        return []
    return [json.loads(x) for x in RECORDS.read_text(encoding="utf-8").splitlines() if x.strip()]


def _versions() -> dict:
    out = {"python": platform.python_version(), "platform": platform.system()}
    for name in PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "not installed"
    freeze = Path("/pip_freeze.txt")  # written when the container image is built
    if freeze.exists():
        lines = freeze.read_text(encoding="utf-8").splitlines()
        out["installed_from_git"] = sorted(x for x in lines if "git+" in x)
    return out


def run(cell: str, max_fits: int) -> None:
    manifest = w14l._manifest()
    base = w14l.planted_base(manifest)
    sets = canary_sets(cell, base)
    versions = _versions()
    w14l.OUT.mkdir(parents=True, exist_ok=True)
    done = {(r["cell"], r["run"]) for r in _records()}
    fits = 0
    for cs in sets:
        if (cell, cs.run) in done:
            continue
        if fits >= max_fits:
            print(f"stopping after {fits} fits; rerun to resume", flush=True)
            return
        seed = FIT_SEED + cs.run
        table = cs.input_table(base, np.random.default_rng(seed))
        rec = {
            "cell": cell,
            "run": cs.run,
            "seed": seed,
            "versions": versions,
            "delta": DELTA,
            "input_rows": int(len(table)),
            "targets": int(len(cs.included)),
        }
        t0 = time.perf_counter()
        try:
            out = release(cell, table, seed)
            rec["status"] = "ran"
            rec["release_rows"] = int(len(out))
            rec.update(audit.guess(out, cs, K))
        except Exception as exc:  # reported, never hidden
            rec.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:300])
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        with RECORDS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        shown = ("cell", "run", "status", "appeared", "appeared_excluded", "correct", "seconds")
        print(json.dumps({key: rec.get(key) for key in shown}), flush=True)
        fits += 1


def summarise() -> None:
    records = _records()
    cells = {}
    for cell in CANARY_SEED:
        recs = sorted((r for r in records if r["cell"] == cell), key=lambda r: r["run"])
        if not recs:
            cells[cell] = {"status": "not run"}
            continue
        ran = [r for r in recs if r["status"] == "ran"]
        per_run = [
            {
                "k": K,
                "correct": r.get("correct", 0),
                "appeared_excluded": r.get("appeared_excluded", 0),
            }
            for r in recs
        ]
        cells[cell] = {
            "library": "dpsynth",
            "versions": recs[0]["versions"],
            "runs_planned": RUNS,
            "k": K,
            "runs_recorded": len(recs),
            "runs_ran": len(ran),
            "runs_failed": len(recs) - len(ran),
            "errors": sorted({r["error"] for r in recs if r["status"] == "failed"}),
            "included_canaries": sum(r["included"] for r in ran),
            "excluded_canaries": sum(r["targets"] - r["included"] for r in ran),
            "appeared_included": sum(r["appeared_included"] for r in ran),
            "mean_release_rows": (
                round(float(np.mean([r["release_rows"] for r in ran])), 1) if ran else None
            ),
            "seconds_total": round(sum(r["seconds"] for r in recs), 1),
            **audit.pooled_bound(per_run, alpha=ALPHA, delta=DELTA),
        }

    def ok(c):
        return cells[c].get("runs_recorded") == RUNS

    def verdict(cond, c):
        return ("held" if cond() else "did not hold") if ok(c) else "not testable"

    preds = {
        "O1": verdict(lambda: cells["declared"]["epsilon_lower_bound"] <= 1.0, "declared"),
        "O2": verdict(lambda: cells["data_derived"]["epsilon_lower_bound"] > 1.0, "data_derived"),
        "O3": verdict(lambda: cells["data_derived"]["appeared_excluded"] == 0, "data_derived"),
    }
    result = {
        "what": "W14o: DPSynth, declared (open-set) domain against a data-derived category list",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "alpha": ALPHA,
        "stated_epsilon": EPSILON,
        "delta": DELTA,
        "cells": cells,
        "predictions": preds,
    }
    RESULT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    bounds = {
        c: [round(v["epsilon_lower_bound"], 2), round(v["ceiling"], 2)]
        for c, v in cells.items()
        if "ceiling" in v
    }
    print(json.dumps({"predictions": preds, "bounds": bounds}, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", choices=sorted(CANARY_SEED))
    ap.add_argument("--max-fits", type=int, default=10_000)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        summarise()
    elif args.cell:
        run(args.cell, args.max_fits)
    else:
        ap.error("give --cell or --summarise")


if __name__ == "__main__":
    main()
