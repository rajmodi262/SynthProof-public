"""W14m runner: the certified bound at larger guess counts, and synthcity run alone.

Preregistered in docs/prereg/W14m_ceiling_and_synthcity.md (commit 25a6287), BEFORE this file was
written. It reuses the W14l runner's inputs, library calls and guess rule unchanged and changes only
what the preregistration lists: the number of runs and guesses per cell, the seeds, and the files.

    <snvenv>/python   scripts/run_certified_audit_w14m.py --cell sn_mst --max-fits 8
    <snvenv>/python   scripts/run_certified_audit_w14m.py --cell sn_mst_ma2019 --max-fits 8
    <snvenv>/python   scripts/run_certified_audit_w14m.py --cell sn_mst_public --max-fits 8
    <project>/python  scripts/run_certified_audit_w14m.py --cell ref_dphist
    <scvenv>/python   scripts/run_certified_audit_w14m.py --cell sc_privbayes
    <project>/python  scripts/run_certified_audit_w14m.py --summarise
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import run_certified_audit as w14l  # noqa: E402

from plantedbench import audit  # noqa: E402

PREREG = ROOT / "docs" / "prereg" / "W14m_ceiling_and_synthcity.md"
RECORDS = w14l.OUT / "certified_audit_w14m.jsonl"
RESULT = w14l.OUT / "certified_audit_w14m.json"
W14L_RESULT = w14l.OUT / "certified_audit.json"
ALPHA = 0.05

# cell -> (runs, k), fixed by the preregistration
DESIGN = {
    "sn_mst": (100, 20),
    "sn_mst_ma2019": (100, 10),
    "sn_mst_public": (100, 20),
    "ref_dphist": (100, 20),
    "sc_privbayes": (30, 10),
}


def _configure(cell: str) -> None:
    """Point the W14l runner at this experiment's design, seeds and files."""
    w14l.RUNS, w14l.K = DESIGN[cell]
    w14l.CANARY_SEED = 20261114
    w14l.FIT_SEED = 20261300
    w14l.RECORDS = RECORDS


def summarise() -> None:
    w14l.RECORDS = RECORDS
    records = w14l._records()
    before = json.loads(W14L_RESULT.read_text(encoding="utf-8"))["cells"]
    cells = {}
    for cell, (runs, k) in DESIGN.items():
        arm, lib, algo = w14l.CELLS[cell]
        recs = sorted((r for r in records if r["cell"] == cell), key=lambda r: r["run"])
        if not recs:
            cells[cell] = {"arm": arm, "status": "not run"}
            continue
        ran = [r for r in recs if r["status"] == "ran"]
        per_run = [
            {
                "k": k,
                "correct": r.get("correct", 0),
                "appeared_excluded": r.get("appeared_excluded", 0),
            }
            for r in recs
        ]
        cells[cell] = {
            "arm": arm,
            "library": lib,
            "algorithm": algo,
            "library_version": recs[0]["library_version"],
            "runs_planned": runs,
            "k": k,
            "runs_recorded": len(recs),
            "runs_ran": len(ran),
            "runs_failed": len(recs) - len(ran),
            "errors": sorted({r["error"] for r in recs if r["status"] == "failed"}),
            "min_appeared": min((r["appeared"] for r in ran), default=None),
            "mean_appeared": (
                round(float(np.mean([r["appeared"] for r in ran])), 2) if ran else None
            ),
            "seconds_total": round(sum(r["seconds"] for r in recs), 1),
            "w14l_bound": before[cell]["epsilon_lower_bound"],
            "w14l_guesses": before[cell]["guesses"],
            **audit.pooled_bound(per_run, alpha=ALPHA, delta=recs[0]["delta"]),
        }

    def ok(*cs):
        return all(cells[c].get("runs_recorded") == DESIGN[c][0] for c in cs)

    def lb(c):
        return cells[c]["epsilon_lower_bound"]

    def verdict(cond, *cs):
        return ("held" if cond() else "did not hold") if ok(*cs) else "not testable"

    preds = {
        "M1": verdict(lambda: lb("sn_mst") >= 5.5, "sn_mst"),
        "M2": verdict(lambda: lb("sn_mst_ma2019") >= 5.0, "sn_mst_ma2019"),
        "M3": verdict(
            lambda: lb("sn_mst_public") <= 1.0 and lb("ref_dphist") <= 1.0,
            "sn_mst_public",
            "ref_dphist",
        ),
        "M4": verdict(
            lambda: cells["sn_mst"]["appeared_excluded"]
            + cells["sn_mst_ma2019"]["appeared_excluded"]
            == 0,
            "sn_mst",
            "sn_mst_ma2019",
        ),
        "M5": verdict(lambda: lb("sc_privbayes") > 1.0, "sc_privbayes"),
    }
    result = {
        "what": "W14m: the certified bound at larger guess counts; synthcity privbayes run alone",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "alpha": ALPHA,
        "stated_epsilon": w14l.EPSILON,
        "cells": cells,
        "predictions": preds,
        "M6_synthcity_failures": {
            "failed": cells["sc_privbayes"].get("runs_failed"),
            "errors": cells["sc_privbayes"].get("errors"),
        },
    }
    RESULT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "predictions": preds,
                "bounds": {
                    c: [round(v["epsilon_lower_bound"], 2), round(v["ceiling"], 2)]
                    for c, v in cells.items()
                    if "ceiling" in v
                },
            },
            indent=1,
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", choices=sorted(DESIGN))
    ap.add_argument("--max-fits", type=int, default=10_000)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        summarise()
    elif args.cell:
        _configure(args.cell)
        w14l.run(args.cell, args.max_fits)
    else:
        ap.error("give --cell or --summarise")


if __name__ == "__main__":
    main()
