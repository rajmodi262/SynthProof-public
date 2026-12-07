"""G01: does SynthProof's own release leak the private value set when its domain is inferred?

results/CRC_CHANNEL_AUDIT.md found that smartnoise-synth and synthcity read categorical domains
from the private table at no charge. The same flaw exists here whenever a schema comes from
`Schema.infer_nonprivate`: a numeric column holding a text code ("N") becomes a categorical column
whose levels ARE the private values, single-person incomes included. This runner measures that on
one small synthetic table, three ways:

  * inferred      -- `Schema.infer_nonprivate`; RB6 flags it.
  * inferred-numeric -- the same table without its "N" rows, so income is inferred NUMERIC and
                     its bounds are the private minimum and maximum (the numeric form of the
                     leak); RB6 flags it too.
  * declared      -- income numerical [0, 2e5] with missing_codes ["N"], region declared without
                     the singleton value.
  * dp-estimated  -- income `dp-estimate` inside a public outer range, region `dp-estimate`
                     (thresholded histogram), both charged to the budget.

For each arm and seed it counts, as integers: the private distinct values and singletons of each
column, the domain the profile released, and how many private-only singleton values appear in the
released table. A count of 0 in the declared and DP arms means "not detected by this measurement";
it is not a statement that a release is safe.

The exact-match count applies to a CATEGORICAL income only. A numeric income is released as a
continuous float, which almost never equals a private integer, so the count would read 0 whatever
the bounds were; for a numeric income it is reported as null (not measurable by exact match) and
the numeric channel is measured instead: how many endpoints of the profile's income range equal
the private minimum or maximum (`range_endpoints_at_private_extreme`, 0-2).

    python -m scripts.run_g01_domain_leak          # a few minutes: 4 arms x 3 seeds
"""

import argparse
import json
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import Schema, release_domain_source
from synthproof.frontier.experiment import run_cell

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "domain_leak" / "g01_domain_leak.json"

N_ROWS = 600
N_CODES = 25
SINGLETON = "Atlantis"
MECHANISM = "independent"
TARGET_EPS = 4.0
DELTA = 1e-5
RELEASE_ROWS = 2000
NUM_CANARIES = 10
SEEDS = (0, 1, 2)

DECLARED = {
    "columns": [
        {
            "name": "income",
            "kind": "numerical",
            "lower": 0,
            "upper": 200000,
            "missing_codes": ["N"],
        },
        {"name": "region", "kind": "categorical", "categories": ["east", "north", "south", "west"]},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}
DP = {
    "columns": [
        {
            "name": "income",
            "kind": "numerical",
            "lower": 0,
            "upper": 10000000,
            "domain": "dp-estimate",
            "missing_codes": ["N"],
        },
        {"name": "region", "kind": "categorical", "domain": "dp-estimate"},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}


def g01_table(seed: int = 7, n: int = N_ROWS) -> pd.DataFrame:
    """Incomes as text (mostly unique, so mostly singletons) with a few "N" codes; three common
    regions plus ONE record in region SINGLETON; a binary target."""
    rng = np.random.default_rng(seed)
    income = [str(int(v)) for v in rng.integers(1000, 190000, n)]
    for i in rng.choice(n, N_CODES, replace=False):
        income[i] = "N"
    region = list(rng.choice(["east", "north", "south"], n))
    region[int(rng.integers(0, n))] = SINGLETON
    return pd.DataFrame(
        {"income": income, "region": region, "label": list(rng.choice(["yes", "no"], n))}
    )


def numeric_table(df: pd.DataFrame) -> pd.DataFrame:
    """The G01 table without its text-code rows, income as integers: what an uploader without
    the "N" code would send, and what `Schema.infer_nonprivate` reads as a numeric column."""
    out = df[df["income"] != "N"].reset_index(drop=True).copy()
    out["income"] = out["income"].astype(int)
    return out


def arm_tables(df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    return {
        "inferred": df,
        "inferred-numeric": numeric_table(df),
        "declared": df,
        "dp-estimated": df,
    }


def arm_schemas(df: pd.DataFrame) -> Dict[str, Schema]:
    return {
        "inferred": Schema.infer_nonprivate(df),
        "inferred-numeric": Schema.infer_nonprivate(numeric_table(df)),
        "declared": Schema.from_dict(DECLARED),
        "dp-estimated": Schema.from_dict(DP),
    }


def _singletons(series: pd.Series) -> List[str]:
    counts = series.astype(str).value_counts()
    return sorted(counts[counts == 1].index)


def _released_strings(series: pd.Series) -> set:
    """Released values as the strings a reader would match against private ones. A released
    float equal to an integer is written without the fractional part, so a numeric release that
    reproduced a private income exactly would still be counted."""
    if pd.api.types.is_numeric_dtype(series):
        return {str(int(v)) if float(v).is_integer() else str(v) for v in series}
    return set(series.astype(str))


def _endpoints_at_private_extreme(series: pd.Series, lo, hi) -> int:
    """How many of the profile's range endpoints (0-2) equal the private minimum or maximum."""
    values = pd.to_numeric(series, errors="coerce").dropna()
    extremes = {float(values.min()), float(values.max())}
    return sum(1 for v in (lo, hi) if v is not None and float(v) in extremes)


def run_arm(df: pd.DataFrame, arm: str, schema: Schema, seed: int) -> Dict[str, Any]:
    ds = TabularDataset(df, name="g01", schema=schema)
    out = run_cell(
        ds,
        MECHANISM,
        TARGET_EPS,
        seed=seed,
        delta=DELTA,
        num_canaries=NUM_CANARIES,
        target_col="label",
        return_artifacts=True,
        release_rows=RELEASE_ROWS,
    )
    synth, prof = out["_synth"], out["_profile"]
    row: Dict[str, Any] = {"seed": seed, "proved_eps": float(out["proved_eps"])}
    for col in ("income", "region"):
        singles = set(_singletons(df[col]))
        released = _released_strings(synth[col])
        p = prof.columns[col]
        numeric = p.dtype == "numerical"
        row[col] = {
            "private_distinct": int(df[col].astype(str).nunique()),
            "private_singletons": len(singles),
            "profile_levels": len(p.categories) if p.categories is not None else None,
            "profile_singletons": (
                len(singles & set(map(str, p.categories))) if p.categories is not None else None
            ),
            # Exact match is meaningful for categorical values only (see the module docstring).
            "released_private_singletons": None if numeric else len(singles & released),
            "released_subset_of_private": (
                None if numeric else bool(released <= set(df[col].astype(str)))
            ),
            "range_endpoints_at_private_extreme": (
                _endpoints_at_private_extreme(df[col], p.min_val, p.max_val) if numeric else None
            ),
        }
    row["singleton_region_released"] = int(SINGLETON in set(synth["region"].astype(str)))
    row["domain_events"] = sum(1 for s in out["_spends"] if str(s.run_id).startswith("profile_"))
    return row


def run(seeds=SEEDS) -> Dict[str, Any]:
    df = g01_table()
    tables = arm_tables(df)
    arms: Dict[str, Any] = {}
    for arm, schema in arm_schemas(df).items():
        arms[arm] = {
            "domain_source": release_domain_source(schema, inferred=arm.startswith("inferred")),
            "rows": int(len(tables[arm])),
            "per_seed": [run_arm(tables[arm], arm, schema, s) for s in seeds],
        }
    return {
        "experiment": "g01_domain_leak",
        "runner": "scripts/run_g01_domain_leak.py",
        "mechanism": MECHANISM,
        "target_eps": TARGET_EPS,
        "delta": DELTA,
        "rows": N_ROWS,
        "text_code_rows": N_CODES,
        "release_rows": RELEASE_ROWS,
        "num_canaries": NUM_CANARIES,
        "seeds": list(seeds),
        "arms": arms,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    t0 = time.time()
    result = run()
    result["elapsed_seconds"] = round(time.time() - t0, 1)
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path} in {result['elapsed_seconds']} s")


if __name__ == "__main__":
    main()
