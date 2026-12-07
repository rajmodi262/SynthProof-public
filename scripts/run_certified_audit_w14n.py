"""W14n runner: a confirmatory replication, small canary sets, and natural targets.

Preregistered in docs/prereg/W14n_replication_small_canaries_targets.md (commit 9cb5a7f), BEFORE
this file was written. It reuses the W14l runner's inputs and library calls unchanged and changes
only what the preregistration lists.

    <snvenv>/python   scripts/run_certified_audit_w14n.py --cell sn_mst --max-fits 8
    <snvenv>/python   scripts/run_certified_audit_w14n.py --cell sn_mst_ma2019 --max-fits 8
    <snvenv>/python   scripts/run_certified_audit_w14n.py --cell sn_mst_public --max-fits 8
    <snvenv>/python   scripts/run_certified_audit_w14n.py --cell sn_mst_natural --max-fits 8
    <dsvenv>/python   scripts/run_certified_audit_w14n.py --cell ds_small
    <scvenv>/python   scripts/run_certified_audit_w14n.py --cell sc_small
    <project>/python  scripts/run_certified_audit_w14n.py --cell ref_dphist
    <project>/python  scripts/run_certified_audit_w14n.py --cell ref_dphist_small
    <project>/python  scripts/run_certified_audit_w14n.py --summarise

Every fit appends one record (counts only) to results/planted_bench/certified_audit_w14n.jsonl.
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

PREREG = ROOT / "docs" / "prereg" / "W14n_replication_small_canaries_targets.md"
RECORDS = w14l.OUT / "certified_audit_w14n.jsonl"
RESULT = w14l.OUT / "certified_audit_w14n.json"
ALPHA = 0.05
CANARY_SEED = 20261115
FIT_SEED = 20261400
MISSING_CODE = "N"
SMALL_NAMES = 12
NATURAL_TARGETS = 80

# cell -> the W14l cell whose library call it uses, part, targets, base table, runs, k.
# Fixed by the preregistration.
DESIGN = {
    "sn_mst": dict(call="sn_mst", part="A", targets="standard", base="planted", runs=400, k=5),
    "sn_mst_ma2019": dict(
        call="sn_mst_ma2019", part="A", targets="standard", base="ma2019", runs=300, k=4
    ),
    "sn_mst_public": dict(
        call="sn_mst_public", part="A", targets="standard", base="planted", runs=200, k=5
    ),
    "ref_dphist": dict(
        call="ref_dphist", part="A", targets="standard", base="planted", runs=400, k=5
    ),
    "ds_small": dict(
        call="ds_correlated", part="B", targets="small", base="planted_no_code", runs=200, k=2
    ),
    "sc_small": dict(call="sc_privbayes", part="B", targets="small", base="planted", runs=200, k=2),
    "ref_dphist_small": dict(
        call="ref_dphist", part="B", targets="small", base="planted", runs=200, k=2
    ),
    "sn_mst_natural": dict(
        call="sn_mst", part="C", targets="natural", base="planted", runs=100, k=5
    ),
}
# Cells where guess rule B (nearest record) is also scored.
RULE_B = ("sn_mst", "sn_mst_natural")


# ------------------------------------------------------------------ inputs


def base_table(cell: str, manifest: dict) -> pd.DataFrame:
    kind = DESIGN[cell]["base"]
    if kind == "ma2019":
        return w14l.ma2019_base()
    base = w14l.planted_base(manifest)
    if kind == "planted_no_code":
        base = base[base["income"].astype(str) != MISSING_CODE].reset_index(drop=True)
    return base


def natural_targets(run: int, base: pd.DataFrame, rng: np.random.Generator) -> audit.CanarySet:
    """Rows whose every value is drawn, column by column, from the base table's own column."""
    rows = pd.DataFrame(
        {
            col: base[col].to_numpy()[rng.integers(0, len(base), size=NATURAL_TARGETS)]
            for col in base.columns
        }
    ).astype(object)
    included = rng.random(NATURAL_TARGETS) < 0.5
    return audit.CanarySet(run, [], [], rows, included, [])


def target_sets(cell: str, base: pd.DataFrame) -> list:
    """Every run's targets: deterministic, and for canaries disjoint across the runs of a cell."""
    d = DESIGN[cell]
    if d["targets"] == "standard":
        # The W14l construction, at this experiment's seed and number of runs.
        w14l.RUNS, w14l.CANARY_SEED = d["runs"], CANARY_SEED
        return w14l.canary_sets(d["call"], base)
    if d["targets"] == "small":
        rng = np.random.default_rng(CANARY_SEED + 2)
        taken: set = set()
        return [
            audit.make_canaries(
                r,
                base,
                rng,
                taken,
                amount_col=None,
                name_col="city",
                n_amounts=0,
                n_names=SMALL_NAMES,
            )
            for r in range(d["runs"])
        ]
    rng = np.random.default_rng(CANARY_SEED + 3)
    return [natural_targets(r, base, rng) for r in range(d["runs"])]


# ------------------------------------------------------------------ guess rule B


def _numeric(values) -> np.ndarray:
    return pd.to_numeric(pd.Series(list(values), dtype="object"), errors="coerce").to_numpy(float)


def nearest_record_distance(release: pd.DataFrame, rows: pd.DataFrame, public: dict) -> np.ndarray:
    """For each target row, the smallest distance to any released row.

    The distance is the mean over the five columns of: |difference| / public range for age, income
    and score (a non-number is at distance 1 from a number and 0 from another non-number), and 0 or
    1 for sex and city. A column the release lacks counts as distance 1.
    """
    ranges = {
        "age": public["age"],
        "income": public["income"]["range"],
        "score": public["score"],
    }
    total = np.zeros((len(rows), len(release)))
    for col in ("age", "sex", "income", "score", "city"):
        if col not in release.columns:
            total += 1.0
            continue
        if col in ranges:
            lo, hi = ranges[col]
            t, r = _numeric(rows[col]), _numeric(release[col])
            diff = np.abs(t[:, None] - r[None, :]) / float(hi - lo)
            t_nan, r_nan = np.isnan(t)[:, None], np.isnan(r)[None, :]
            diff = np.where(t_nan & r_nan, 0.0, np.where(t_nan | r_nan, 1.0, diff))
            total += np.minimum(diff, 1.0)
        else:
            t = rows[col].astype(str).to_numpy()
            r = release[col].astype(str).to_numpy()
            total += (t[:, None] != r[None, :]).astype(float)
    return (total / 5.0).min(axis=1) if len(release) else np.ones(len(rows))


def guess_nearest(release: pd.DataFrame, targets: audit.CanarySet, k: int, public: dict) -> dict:
    """Guess rule B: "included" for the k targets nearest to a released row. Always k guesses."""
    d = nearest_record_distance(release, targets.rows, public)
    guessed = np.argsort(d, kind="stable")[:k]
    return {"b_k": int(k), "b_correct": int(targets.included[guessed].sum())}


# ------------------------------------------------------------------ run


def _records() -> list:
    if not RECORDS.exists():
        return []
    return [json.loads(x) for x in RECORDS.read_text(encoding="utf-8").splitlines() if x.strip()]


def run(cell: str, max_fits: int) -> None:
    d = DESIGN[cell]
    k = d["k"]
    manifest = w14l._manifest()
    base = base_table(cell, manifest)
    sets = target_sets(cell, base)
    delta, delta_source = w14l.default_delta(d["call"])
    lib = w14l.CELLS[d["call"]][1]
    version = metadata.version(w14l.PACKAGE[lib]) if lib in w14l.PACKAGE else "n/a"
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
        public = w14l._public_for_run(manifest, cs) if d["base"] != "ma2019" else {}
        rec = {
            "cell": cell,
            "run": cs.run,
            "seed": seed,
            "library_version": version,
            "delta": delta,
            "delta_source": delta_source,
            "input_rows": int(len(table)),
            "targets": int(len(cs.included)),
            "included": int(cs.included.sum()),
        }
        t0 = time.perf_counter()
        try:
            release = w14l.release_for(d["call"], table, seed, public)
            rec["status"] = "ran"
            rec["release_rows"] = int(len(release))
            if d["targets"] != "natural":
                rec.update(audit.guess(release, cs, k))
            if cell in RULE_B:
                rec.update(guess_nearest(release, cs, k, manifest["public_domain"]))
        except Exception as exc:  # reported, never hidden
            rec.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:300])
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        with RECORDS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        shown = ("cell", "run", "status", "appeared", "appeared_excluded", "correct", "b_correct")
        print(json.dumps({key: rec.get(key) for key in shown} | {"s": rec["seconds"]}), flush=True)
        fits += 1


# ------------------------------------------------------------------ summarise


def _cell_summary(cell: str, recs: list) -> dict:
    d = DESIGN[cell]
    k = d["k"]
    arm, lib, algo = w14l.CELLS[d["call"]]
    ran = [r for r in recs if r["status"] == "ran"]
    delta = recs[0]["delta"]
    out = {
        "part": d["part"],
        "arm": arm,
        "library": lib,
        "algorithm": algo,
        "library_version": recs[0]["library_version"],
        "targets": d["targets"],
        "base": d["base"],
        "runs_planned": d["runs"],
        "k": k,
        "runs_recorded": len(recs),
        "runs_ran": len(ran),
        "runs_failed": len(recs) - len(ran),
        "errors": sorted({r["error"] for r in recs if r["status"] == "failed"}),
        "seconds_total": round(sum(r["seconds"] for r in recs), 1),
    }
    if d["targets"] != "natural":
        per_run = [
            {
                "k": k,
                "correct": r.get("correct", 0),
                "appeared_excluded": r.get("appeared_excluded", 0),
            }
            for r in recs
        ]
        out["min_appeared"] = min((r["appeared"] for r in ran), default=None)
        out["mean_appeared"] = (
            round(float(np.mean([r["appeared"] for r in ran])), 2) if ran else None
        )
        out["excluded_canaries_in_ran_runs"] = sum(r["targets"] - r["included"] for r in ran)
        out.update(audit.pooled_bound(per_run, alpha=ALPHA, delta=delta))
    if cell in RULE_B:
        b = audit.pooled_bound(
            [{"k": k, "correct": r.get("b_correct", 0)} for r in recs], alpha=ALPHA, delta=delta
        )
        out["nearest_record"] = {
            key: b[key] for key in ("guesses", "correct", "epsilon_lower_bound", "ceiling")
        }
    return out


def summarise() -> None:
    records = _records()
    cells = {}
    for cell in DESIGN:
        recs = sorted((r for r in records if r["cell"] == cell), key=lambda r: r["run"])
        cells[cell] = (
            _cell_summary(cell, recs)
            if recs
            else {"part": DESIGN[cell]["part"], "status": "not run"}
        )

    def ok(*cs):
        return all(cells[c].get("runs_recorded") == DESIGN[c]["runs"] for c in cs)

    def lb(c):
        return cells[c]["epsilon_lower_bound"]

    def verdict(cond, *cs):
        return ("held" if cond() else "did not hold") if ok(*cs) else "not testable"

    controls = ("sn_mst_public", "ref_dphist", "ref_dphist_small")
    preds = {
        "N1": verdict(lambda: lb("sn_mst") >= 5.5, "sn_mst"),
        "N2": verdict(lambda: lb("sn_mst_ma2019") >= 5.0, "sn_mst_ma2019"),
        "N3": verdict(lambda: all(lb(c) <= 1.0 for c in controls), *controls),
        "N4": verdict(
            lambda: cells["sn_mst"]["appeared_excluded"]
            + cells["sn_mst_ma2019"]["appeared_excluded"]
            == 0,
            "sn_mst",
            "sn_mst_ma2019",
        ),
        "N5": verdict(lambda: lb("ds_small") > 1.0, "ds_small"),
        "N6": verdict(lambda: lb("sc_small") > 1.0, "sc_small"),
        "N7": verdict(
            lambda: cells["sn_mst_natural"]["nearest_record"]["epsilon_lower_bound"] <= 1.0,
            "sn_mst_natural",
        ),
    }
    result = {
        "what": "W14n: confirmatory replication, small canary sets, natural targets",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "alpha": ALPHA,
        "stated_epsilon": w14l.EPSILON,
        "canary_seed": CANARY_SEED,
        "cells": cells,
        "predictions": preds,
        "N8_reported": {
            "nearest_record_on_planted_canaries": cells["sn_mst"].get("nearest_record"),
            "failures": {c: v.get("runs_failed") for c, v in cells.items()},
        },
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
    ap.add_argument("--cell", choices=sorted(DESIGN))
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
