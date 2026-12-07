"""W14l runner: a certified, output-only lower bound on epsilon from planted canaries.

Preregistered in docs/prereg/W14l_certified_one_run_audit.md (commit df8c89f), BEFORE this file
was written. Each library lives in its own environment, so run one cell per environment:

    <snvenv>/python    scripts/run_certified_audit.py --cell sn_mst --max-fits 8
    <snvenv>/python    scripts/run_certified_audit.py --cell sn_aim --max-fits 8
    <snvenv>/python    scripts/run_certified_audit.py --cell sn_mst_public --max-fits 8
    <snvenv>/python    scripts/run_certified_audit.py --cell sn_mst_ma2019 --max-fits 8
    <dpmmvenv>/python  scripts/run_certified_audit.py --cell dpmm_mst
    <scvenv>/python    scripts/run_certified_audit.py --cell sc_privbayes
    <dsvenv>/python    scripts/run_certified_audit.py --cell ds_correlated
    <project>/python   scripts/run_certified_audit.py --cell ref_dphist
    <project>/python   scripts/run_certified_audit.py --cell verbatim
    <project>/python   scripts/run_certified_audit.py --summarise

Every fit appends one record to results/planted_bench/certified_audit.jsonl, so a run can be
stopped and resumed; --max-fits ends the process after N fits, which contains smartnoise-synth's
memory growth across fits (see the handoff) by restarting. Records hold counts only.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import io
import json
import platform
import sys
import tempfile
import time
import zipfile
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from plantedbench import audit  # noqa: E402

PREREG = ROOT / "docs" / "prereg" / "W14l_certified_one_run_audit.md"
PLANTED = ROOT / "data" / "planted"
CRC_ZIP = ROOT / "data" / "crc" / "crc_data_and_metric_bundle_1.3.zip"
CRC_ZIP_SHA = "c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45"
CRC_SOURCE = (
    "crc_data_and_metric_bundle_1.3/diverse_communities_data_excerpts/massachusetts/ma2019.csv"
)
CRC_COLUMNS = ["AGEP", "SEX", "PINCP", "POVPIP", "WGTP"]
W14F_RESULT = ROOT / "results" / "crc" / "smartnoise_eps_audit.json"
OUT = ROOT / "results" / "planted_bench"
RECORDS = OUT / "certified_audit.jsonl"
RESULT = OUT / "certified_audit.json"
# A1: records of control runs that crashed on the sampling bug, kept for the scoring as
# preregistered (each counted as K incorrect guesses).
REPLACED = OUT / "certified_audit.a1_replaced.jsonl"

# Fixed by the preregistration.
RUNS = 30
K = 10
ALPHA = 0.05
EPSILON = 1.0
ROWS = 2000
AMOUNT_RANGE = (1_000, 200_000)  # inside the manifest's public income range [0, 200000]
CANARY_SEED = 20261113  # the canary stream: the same for every cell
FIT_SEED = 20261200  # + run
FIT_TIMEOUT_NOTE = "a fit not returned after 30 minutes is recorded as did not run"

# cell -> (arm, library, algorithm)
CELLS = {
    "sn_mst": ("default", "smartnoise", "mst"),
    "sn_aim": ("default", "smartnoise", "aim"),
    "dpmm_mst": ("default", "dpmm", "mst"),
    "sc_privbayes": ("default", "synthcity", "privbayes"),
    "ds_correlated": ("default", "datasynthesizer", "correlated"),
    "ref_dphist": ("negative", "plantedbench", "dp_histogram_public"),
    "sn_mst_public": ("negative", "smartnoise", "mst"),
    "verbatim": ("positive", "plantedbench", "verbatim"),
    "sn_mst_ma2019": ("real", "smartnoise", "mst"),
}
PACKAGE = {
    "smartnoise": "smartnoise-synth",
    "dpmm": "dpmm",
    "synthcity": "synthcity",
    "datasynthesizer": "DataSynthesizer",
}


# ------------------------------------------------------------------ inputs


def _manifest() -> dict:
    manifest = json.loads((PLANTED / "MANIFEST.json").read_text(encoding="utf-8"))
    for name, digest in manifest["sha256"].items():
        if hashlib.sha256((PLANTED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match its manifest")
    return manifest


def planted_base(manifest: dict) -> pd.DataFrame:
    """planted_A.csv without its 32 planted rows: the same base table in every run."""
    a = pd.read_csv(PLANTED / "planted_A.csv", dtype={"income": object})
    plant = manifest["planted"]["A"]
    income = pd.to_numeric(a["income"], errors="coerce")
    planted = (
        income.isin([float(v) for v in plant["income"]])
        | a["city"].astype(str).isin([str(v) for v in plant["city"]])
        | (a["score"] == plant["score_min"])
        | (a["score"] == plant["score_max"])
    )
    base = a.loc[~planted].reset_index(drop=True)
    expected = len(a) - (len(plant["income"]) + len(plant["city"]) + 2)
    if len(base) != expected:
        raise SystemExit(f"base table has {len(base)} rows, expected {expected}")
    return base


def ma2019_base() -> pd.DataFrame:
    if hashlib.sha256(CRC_ZIP.read_bytes()).hexdigest() != CRC_ZIP_SHA:
        raise SystemExit("the CRC archive does not match its recorded SHA-256")
    with zipfile.ZipFile(CRC_ZIP) as z:
        return pd.read_csv(io.BytesIO(z.read(CRC_SOURCE)), dtype={"PINCP": object})[CRC_COLUMNS]


def canary_sets(cell: str, base: pd.DataFrame) -> list:
    """The 30 runs' canaries. Deterministic, disjoint across runs, identical for every cell
    on the same base table."""
    rng = np.random.default_rng(CANARY_SEED + (1 if cell == "sn_mst_ma2019" else 0))
    taken: set = set()
    if cell == "sn_mst_ma2019":
        kw = dict(amount_col="PINCP", name_col=None, n_amounts=80, n_names=0)
    else:
        kw = dict(amount_col="income", name_col="city", n_amounts=50, n_names=30)
    return [
        audit.make_canaries(r, base, rng, taken, amount_range=AMOUNT_RANGE, **kw)
        for r in range(RUNS)
    ]


def _public_for_run(manifest: dict, cs: audit.CanarySet) -> dict:
    """The public domain with EVERY canary of this run in it, included or not (negative arms)."""
    public = json.loads(json.dumps(manifest["public_domain"]))
    names = [v for v, k in zip(cs.values, cs.kinds, strict=True) if k == "name"]
    public["city"] = list(public["city"]) + names
    return public


# ------------------------------------------------------------------ delta, read at run time


def default_delta(cell: str) -> tuple:
    """The configuration's own default delta, read from the installed library."""
    _, lib, algo = CELLS[cell]
    if lib == "plantedbench" or lib in ("synthcity", "datasynthesizer"):
        return 0.0, f"{lib} {algo}: pure epsilon, no delta parameter"
    if lib == "smartnoise":
        if algo == "mst":
            from snsynth.mst.mst import MSTSynthesizer as cls
        else:
            from snsynth.aim.aim import AIMSynthesizer as cls
    else:
        from dpmm.models.mst import MSTGM as cls
    default = inspect.signature(cls.__init__).parameters["delta"].default
    return float(default), f"{cls.__module__}.{cls.__name__}.__init__ default"


# ------------------------------------------------------------------ one release


def release_for(cell: str, table: pd.DataFrame, seed: int, public: dict) -> pd.DataFrame:
    arm, lib, algo = CELLS[cell]
    rng = np.random.default_rng(seed)
    if cell == "verbatim":
        # A1: with replacement only when the input has fewer than ROWS rows.
        return table.sample(n=ROWS, replace=len(table) < ROWS, random_state=seed).reset_index(
            drop=True
        )
    if cell == "ref_dphist":
        from plantedbench.controls import dp_histogram_public

        out = dp_histogram_public(table, public, rng, epsilon=EPSILON)
        # Post-processing of a DP output; A1: with replacement only when under ROWS rows.
        return out.sample(n=ROWS, replace=len(out) < ROWS, random_state=seed).reset_index(drop=True)
    if cell == "sn_mst_public":
        import run_repair_and_sweep as w14j

        return w14j.run_repair("mst", table, public)
    import run_cross_library_defaults as w14g

    w14g.EPSILON = EPSILON
    w14g._seed_everything(seed)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.csv"
        table.to_csv(path, index=False)
        return w14g.RUNNERS[lib](algo, path, seed, False, public)["release"]


# ------------------------------------------------------------------ run


def _records() -> list:
    if not RECORDS.exists():
        return []
    return [json.loads(x) for x in RECORDS.read_text(encoding="utf-8").splitlines() if x.strip()]


def run(cell: str, max_fits: int) -> None:
    manifest = _manifest()
    base = ma2019_base() if cell == "sn_mst_ma2019" else planted_base(manifest)
    sets = canary_sets(cell, base)
    delta, delta_source = default_delta(cell)
    _, lib, _ = CELLS[cell]
    version = metadata.version(PACKAGE[lib]) if lib in PACKAGE else "n/a"
    OUT.mkdir(parents=True, exist_ok=True)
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
        public = _public_for_run(manifest, cs) if cell != "sn_mst_ma2019" else {}
        rec = {
            "cell": cell,
            "run": cs.run,
            "seed": seed,
            "library_version": version,
            "delta": delta,
            "delta_source": delta_source,
            "input_rows": int(len(table)),
        }
        t0 = time.perf_counter()
        try:
            release = release_for(cell, table, seed, public)
            rec["status"] = "ran"
            rec["release_rows"] = int(len(release))
            rec.update(audit.guess(release, cs, K))
        except Exception as exc:  # reported, never hidden
            rec.update(status="failed", k=K, correct=0, error=f"{type(exc).__name__}: {exc}"[:300])
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        with RECORDS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        print(
            json.dumps(
                {
                    k: rec.get(k)
                    for k in (
                        "cell",
                        "run",
                        "status",
                        "appeared",
                        "appeared_excluded",
                        "correct",
                        "seconds",
                    )
                }
            ),
            flush=True,
        )
        fits += 1


# ------------------------------------------------------------------ summarise


def _replaced() -> list:
    if not REPLACED.exists():
        return []
    return [json.loads(x) for x in REPLACED.read_text(encoding="utf-8").splitlines() if x.strip()]


def _a1_predictions(cells: dict, testable) -> dict:
    """L1 and L2 re-scored with each A1-replaced run counted as K incorrect guesses."""

    def lb(c):
        return cells[c].get("as_preregistered", cells[c])["epsilon_lower_bound"]

    def ceil(c):
        return cells[c].get("as_preregistered", cells[c])["ceiling"]

    out = {}
    if testable("verbatim"):
        out["L1"] = "held" if abs(lb("verbatim") - ceil("verbatim")) <= 0.10 else "did not hold"
    if testable("ref_dphist", "sn_mst_public"):
        held = lb("ref_dphist") <= 1.0 and lb("sn_mst_public") <= 1.0
        out["L2"] = "held" if held else "did not hold"
    return out


def summarise() -> None:
    records = _records()
    replaced = _replaced()
    w14f = json.loads(W14F_RESULT.read_text(encoding="utf-8"))
    w14f_mst = next(a for a in w14f["arms"] if a["arm"] == "default" and a["stated_epsilon"] == 1)
    cells = {}
    for cell, (arm, lib, algo) in CELLS.items():
        recs = sorted((r for r in records if r["cell"] == cell), key=lambda r: r["run"])
        if not recs:
            cells[cell] = {"arm": arm, "status": "not run"}
            continue
        delta = recs[0]["delta"]
        per_run = [
            {
                "k": K,
                "correct": r.get("correct", 0),
                "appeared_excluded": r.get("appeared_excluded", 0),
            }
            for r in recs
        ]
        bound = audit.pooled_bound(per_run, alpha=ALPHA, delta=delta)
        ran = [r for r in recs if r["status"] == "ran"]
        cells[cell] = {
            "arm": arm,
            "library": lib,
            "algorithm": algo,
            "library_version": recs[0]["library_version"],
            "delta_source": recs[0]["delta_source"],
            "runs_recorded": len(recs),
            "runs_ran": len(ran),
            "runs_failed": len(recs) - len(ran),
            "errors": sorted({r["error"] for r in recs if r["status"] == "failed"}),
            "mean_appeared": (
                round(float(np.mean([r["appeared"] for r in ran])), 2) if ran else None
            ),
            "mean_included": (
                round(float(np.mean([r["included"] for r in ran])), 2) if ran else None
            ),
            "seconds_total": round(sum(r["seconds"] for r in recs), 1),
            **bound,
        }
        # A1: the same cell scored as preregistered, a crashed run counted as K incorrect.
        crashed = {r["run"] for r in replaced if r["cell"] == cell}
        if crashed:
            as_prereg = [
                {"k": K, "correct": 0} if r["run"] in crashed else p
                for r, p in zip(recs, per_run, strict=True)
            ]
            cells[cell]["a1_replaced_runs"] = sorted(crashed)
            cells[cell]["as_preregistered"] = audit.pooled_bound(
                as_prereg, alpha=ALPHA, delta=delta
            )
    complete = {c for c, v in cells.items() if v.get("runs_recorded") == RUNS}

    def lb(c):
        return cells[c].get("epsilon_lower_bound")

    def testable(*cs):
        return all(c in complete and cells[c]["runs_ran"] > 0 for c in cs)

    default = [c for c, (arm, _, _) in CELLS.items() if arm == "default"]
    ran_default = [c for c in default if testable(c)]
    preds = {
        "L1": (
            (
                "held"
                if abs(lb("verbatim") - cells["verbatim"]["ceiling"]) <= 0.10
                else "did not hold"
            )
            if testable("verbatim")
            else "not testable"
        ),
        "L2": (
            ("held" if lb("ref_dphist") <= 1.0 and lb("sn_mst_public") <= 1.0 else "did not hold")
            if testable("ref_dphist", "sn_mst_public")
            else "not testable"
        ),
        "L3": (
            ("held" if ran_default and all(lb(c) > 1.0 for c in ran_default) else "did not hold")
            if ran_default
            else "not testable"
        ),
        "L4": (
            ("held" if lb("sn_mst") >= 3.0 else "did not hold")
            if testable("sn_mst")
            else "not testable"
        ),
        "L5": (
            (
                "held"
                if sum(cells[c]["appeared_excluded"] for c in ran_default) == 0
                else "did not hold"
            )
            if ran_default
            else "not testable"
        ),
        "L6": (
            ("held" if lb("sn_mst_ma2019") > 1.0 else "did not hold")
            if testable("sn_mst_ma2019")
            else "not testable"
        ),
    }
    result = {
        "what": "W14l: certified one-run lower bound on epsilon from planted canaries",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "python": platform.python_version(),
        "design": {
            "runs": RUNS,
            "k": K,
            "guesses": RUNS * K,
            "alpha": ALPHA,
            "stated_epsilon": EPSILON,
            "release_rows": ROWS,
            "canary_seed": CANARY_SEED,
        },
        "cells": cells,
        "default_cells_with_excluded_canaries_appearing": sum(
            cells[c]["appeared_excluded"] for c in ran_default
        ),
        "L7_w14f_reference": {
            "eps_lb": w14f_mst["eps_lb"],
            "fits": w14f_mst["n_in"] + w14f_mst["n_out"],
        },
        "predictions": preds,
        "predictions_as_preregistered_a1": _a1_predictions(cells, testable),
    }
    RESULT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "predictions": preds,
                "bounds": {c: lb(c) for c in cells if "epsilon_lower_bound" in cells[c]},
            },
            indent=1,
        )
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cell", choices=sorted(CELLS))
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
