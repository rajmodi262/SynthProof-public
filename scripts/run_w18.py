"""W18 runner: the W15 witness protocol (planted table) on every DP generator of the ecosystem scan.
Preregistered in docs/prereg/W18_ecosystem_scan.md (+ amendments A1) before this file ran on any fit.
Reuses run_w15.run_cell / mark_timeout unchanged; only the configuration table and two runners
(dpart, mostlyai-engine) are new. Generators already in W15 are not re-run.

    python scripts/run_w18.py --cell sn_aim__planted [--max-fits 8] [--records PATH]
    python scripts/run_w18.py --list
Exit codes as run_w15.py (0 complete or stopped by a prereg rule, 3 more to do).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_cross_library_defaults as w14g  # noqa: E402
import run_w15 as w15  # noqa: E402

CONFIGS = {
    **{f"sn_{a}": ("derived", "smartnoise", a)
       for a in ("aim", "mwem", "pacsynth", "dpctgan", "patectgan", "dpgan", "pategan")},
    **{f"sc_{a}": ("derived", "synthcity", a) for a in ("aim", "pategan", "dpgan")},
    "dpmm_aim": ("derived", "dpmm", "aim"),
    "dpmm_privbayes": ("derived", "dpmm", "priv-bayes"),
    **{f"dpart_{k}": ("derived", "dpart", k) for k in ("independent", "privbayes", "synthpop")},
    "mostly_argn": ("verdict_no", "mostlyai", "argn"),
}
TABLES = ("planted",)
CELLS = [f"{c}__{t}" for c in CONFIGS for t in TABLES]
RECORDS = w15.ROOT / "results" / "w18" / "w18.jsonl"


def run_dpart(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    from dpart.engines import DPsynthpop, Independent, PrivBayes

    engine = {"independent": Independent, "privbayes": PrivBayes, "synthpop": DPsynthpop}[algo]
    df = pd.read_csv(path)
    model = engine(epsilon=w15.EPSILON)
    model.fit(df)
    return {"release": model.sample(w15.ROWS), "note": {}}


def run_mostlyai(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    from mostlyai.engine import TabularARGN, set_random_state
    from mostlyai.engine.domain import DifferentialPrivacyConfig

    set_random_state(seed)
    df = pd.read_csv(path)
    # W18 A5: engine 2.4.0 accepts a dict here but then reads .value_protection_epsilon from it
    # (analysis.py:177) and crashes; the config object carries the same values and defaults.
    model = TabularARGN(differential_privacy=DifferentialPrivacyConfig(max_epsilon=w15.EPSILON))
    model.fit(df)
    return {"release": model.sample(n_samples=w15.ROWS), "note": {}}


def install() -> None:
    """Point run_w15 at the W18 configurations (its functions read these module globals)."""
    w15.CONFIGS = CONFIGS
    w15.PACKAGE = {**w15.PACKAGE, "dpart": "dpart", "mostlyai": "mostlyai-engine"}
    w14g.RUNNERS.update(dpart=run_dpart, mostlyai=run_mostlyai)
    w14g.EPSILON = w15.EPSILON


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cell", choices=CELLS)
    p.add_argument("--max-fits", type=int, default=10 ** 9)
    p.add_argument("--records", type=Path, default=RECORDS)
    p.add_argument("--list", action="store_true")
    p.add_argument("--mark-timeout", action="store_true")
    a = p.parse_args()
    if a.list or not a.cell:
        print("\n".join(CELLS))
        return
    install()
    if a.mark_timeout:
        w15.mark_timeout(a.cell, a.records)
        return
    sys.exit(w15.run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
