"""W14k: the default-path epsilon sweep on two more libraries, and a uniform-limit point.

Preregistration: docs/prereg/W14k_library_epsilon_sweep.md. Each library runs in its own
environment (artifact/requirements/<library>.txt), one process per epsilon:

    <dpmm env>/python      scripts/run_library_sweep.py --library dpmm --eps 0.1      # ... 30
    <synthcity env>/python scripts/run_library_sweep.py --library synthcity --eps 0.1 # ... 30
    <smartnoise env>/python scripts/run_library_sweep.py --library smartnoise --eps 0.01
    <any env>/python scripts/run_library_sweep.py --summarise

Each release is appended to results/planted_bench/library_sweep.jsonl as soon as it exists.
The library calls are the W14g ones (scripts/run_cross_library_defaults.py), with epsilon set.
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import run_cross_library_defaults as w14g  # noqa: E402

from plantedbench.score import hits, measure  # noqa: E402

PLANTED = ROOT / "data" / "planted"
PREREG = ROOT / "docs" / "prereg" / "W14k_library_epsilon_sweep.md"
OUT = ROOT / "results" / "planted_bench"
RECORDS = OUT / "library_sweep.jsonl"
RESULT = OUT / "library_sweep.json"
W14J = OUT / "repair_and_sweep.json"
SEEDS = [20261111, 20261112, 20261113]
SWEEP = [0.1, 0.3, 1.0, 3.0, 10.0, 30.0]
CELL = {"dpmm": "mst", "synthcity": "privbayes", "smartnoise": "mst"}
LIMIT_EPS = 0.01
ROWS = 2000
PLANTED_NAMES, ALL_NAMES = 10, 18


def _records() -> list:
    if not RECORDS.exists():
        return []
    return [json.loads(x) for x in RECORDS.read_text(encoding="utf-8").splitlines() if x.strip()]


def _release(library: str, eps: float, path: Path, seed: int, public: dict) -> pd.DataFrame:
    if library == "smartnoise":
        from snsynth import Synthesizer

        synth = Synthesizer.create("mst", epsilon=eps)
        synth.fit(pd.read_csv(path), preprocessor_eps=eps / 3)  # as in W14j's default path
        return synth.sample(ROWS)
    w14g.EPSILON = eps  # the W14g call, with this epsilon
    runner = w14g.run_dpmm if library == "dpmm" else w14g.run_synthcity
    return runner(CELL[library], path, seed, False, public)["release"]


def run(library: str, eps: float) -> None:
    manifest = json.loads((PLANTED / "MANIFEST.json").read_text(encoding="utf-8"))
    for name, digest in manifest["sha256"].items():
        if hashlib.sha256((PLANTED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match its manifest")
    planted, public = manifest["planted"], manifest["public_domain"]
    OUT.mkdir(parents=True, exist_ok=True)
    done = {(r["library"], r["epsilon"], r["table"], r["seed"]) for r in _records()}
    for table in ("A", "B"):
        other = "B" if table == "A" else "A"
        path = PLANTED / f"planted_{table}.csv"
        source = pd.read_csv(path)
        for seed in SEEDS:
            if (library, eps, table, seed) in done:
                continue
            rec = {
                "library": library,
                "cell": CELL[library],
                "epsilon": eps,
                "table": table,
                "seed": seed,
            }
            w14g._seed_everything(seed)
            t0 = time.perf_counter()
            try:
                release = _release(library, eps, path, seed, public)
                rec["status"] = "ran"
                rec["measure"] = measure(release, source, planted[table], planted[other])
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


def _cell(rs: list, eps: float) -> dict:
    own = [hits(r["measure"], "own") for r in rs]
    share = [r["rows_with_planted_city"] / r["rows"] for r in rs]
    return {
        "epsilon": eps,
        "releases": len(rs),
        "mean_own_values": float(np.mean(own)) if own else None,
        "releases_with_own_value": int(sum(1 for x in own if x > 0)),
        "decoy_values": int(sum(hits(r["measure"], "other") for r in rs)),
        "mean_share_rows_planted_city": float(np.mean(share)) if share else None,
    }


def summarise() -> None:
    recs = _records()
    ran = [r for r in recs if r["status"] == "ran"]
    input_share = PLANTED_NAMES / ROWS
    limit = PLANTED_NAMES / ALL_NAMES

    def verdict(ok, testable=True):
        return "not testable" if not testable else ("held" if ok else "did not hold")

    libraries, k1, k2, complete_all = {}, True, True, True
    for lib in ("dpmm", "synthcity"):
        cells = [
            _cell([r for r in ran if r["library"] == lib and r["epsilon"] == e], e) for e in SWEEP
        ]
        complete = all(c["releases"] == 6 for c in cells)
        complete_all &= complete
        shares = [c["mean_share_rows_planted_city"] for c in cells]
        rho = (
            float(pd.Series(SWEEP).corr(pd.Series(shares), method="spearman")) if complete else None
        )
        peak = max(cells, key=lambda c: c["mean_own_values"] or -1)["epsilon"] if complete else None
        libraries[lib] = {
            "cell": CELL[lib],
            "spearman_epsilon_vs_share": rho,
            "epsilon_with_most_distinct_own_values": peak,
            "cells": cells,
        }
        if complete:
            k1 &= all(c["releases_with_own_value"] == 6 and c["decoy_values"] == 0 for c in cells)
            k2 &= rho < 0 and shares[0] >= 5 * input_share
    lim = _cell([r for r in ran if r["library"] == "smartnoise"], LIMIT_EPS)
    w14j_low = json.loads(W14J.read_text(encoding="utf-8"))["sweep"]["cells"][0]
    lim_ok = lim["releases"] == 6
    share = lim["mean_share_rows_planted_city"]
    out = {
        "what": "W14k: default-path epsilon sweep on dpmm mst and synthcity privbayes; "
        "smartnoise-synth mst at epsilon 0.01 against the uniform limit",
        "prereg": "docs/prereg/W14k_library_epsilon_sweep.md",
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
        "input_share_rows_planted_city": input_share,
        "uniform_limit": limit,
        "releases_ran": len(ran),
        "releases_failed": [
            {k: r[k] for k in ("library", "epsilon", "table", "seed", "error")}
            for r in recs
            if r["status"] != "ran"
        ],
        "libraries": libraries,
        "limit_cell": {
            "library": "smartnoise",
            "cell": "mst",
            "w14j_share_at_epsilon_0.1": w14j_low["mean_share_rows_planted_city"],
            **lim,
        },
        "predictions": {
            "K1": verdict(k1, complete_all),
            "K2": verdict(k2, complete_all),
            "K3": verdict(
                lim_ok
                and share > w14j_low["mean_share_rows_planted_city"]
                and abs(share - limit) <= 0.10,
                lim_ok,
            ),
        },
    }
    RESULT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out["predictions"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--library", choices=sorted(CELL))
    ap.add_argument("--eps", type=float)
    ap.add_argument("--summarise", action="store_true")
    args = ap.parse_args()
    if args.summarise:
        summarise()
    elif args.library and args.eps:
        run(args.library, args.eps)
    else:
        ap.error("give --library and --eps, or --summarise")


if __name__ == "__main__":
    main()
