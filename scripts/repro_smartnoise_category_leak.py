"""W14e follow-up: reproduce the SmartNoise category leak from the library's default path.

Runs smartnoise-synth MST on the public CRC Massachusetts source, read the way a user would read it
(`pandas.read_csv`, no dtype), with NO column types given, so the library infers them. Records
which columns the library typed categorical, whether the income column's category list equals the
private table's value set, and whether the released incomes copy it. A second arm passes income as
a continuous column with its PUBLIC range (the data dictionary), the fix.

Needs smartnoise-synth, which is NOT a project dependency: run it from a separate environment,
    <env>/python scripts/repro_smartnoise_category_leak.py
and it writes results/crc/smartnoise_repro.json.
"""

import argparse
import hashlib
import io
import json
import platform
import zipfile
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ZIP_SHA = "c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45"
SOURCE = "crc_data_and_metric_bundle_1.3/diverse_communities_data_excerpts/massachusetts/ma2019.csv"
COLUMNS = ["AGEP", "SEX", "PINCP", "POVPIP", "WGTP"]
ARMS = [(1.0, 0.3), (10.0, 3.0)]  # (epsilon, preprocessor_eps), as in the CRC variant labels
SEED = 20261105


def _num(values):
    return set(pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().tolist())


def _income_check(private: pd.DataFrame, release: pd.DataFrame) -> dict:
    priv = pd.to_numeric(private["PINCP"], errors="coerce").dropna()
    counts = priv.value_counts()
    singles = set(counts[counts == 1].index.tolist())
    rel = _num(release["PINCP"])
    own = set(priv.tolist())
    return {
        "distinct_released": len(rel),
        "share_in_private_set": len(rel & own) / len(rel) if rel else None,
        "private_singletons_released": len(rel & singles),
        "private_singletons": len(singles),
        "private_max_released": float(priv.max()) in rel,
    }


def run_default(df: pd.DataFrame, eps: float, pre: float, seed: int = SEED) -> dict:
    from snsynth import Synthesizer

    np.random.seed(seed)
    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(df, preprocessor_eps=pre)  # no column types: the library infers them
    tt = synth._transformer
    types = {c: type(t).__name__ for c, t in zip(df.columns, tt.transformers, strict=True)}
    inc = tt.transformers[list(df.columns).index("PINCP")]
    cats = getattr(inc, "categories", None)
    cat_set = _num([c for c in cats if c is not None]) if isinstance(cats, list) else None
    priv_set = set(pd.to_numeric(df["PINCP"], errors="coerce").dropna().tolist())
    release = synth.sample(len(df))
    return {
        "epsilon": eps,
        "preprocessor_eps": pre,
        "transformer_per_column": types,
        "income_categories": len(cat_set) if cat_set is not None else None,
        "income_categories_equal_private_value_set": cat_set == priv_set if cat_set else None,
        "release_income": _income_check(df, release),
    }


def run_fixed(df: pd.DataFrame, eps: float, pre: float, seed: int = SEED) -> dict:
    """Income as continuous with the PUBLIC range from the data dictionary; N -> missing."""
    from snsynth import Synthesizer
    from snsynth.transform import BinTransformer, LabelTransformer, TableTransformer

    np.random.seed(seed)
    d = df.copy()
    d["PINCP"] = pd.to_numeric(d["PINCP"], errors="coerce")
    tt = TableTransformer(
        [
            BinTransformer(lower=0, upper=99, bins=20, nullable=False),  # AGEP, public range
            LabelTransformer(nullable=False),  # SEX
            BinTransformer(lower=-9000, upper=1341000, bins=20, nullable=True),  # PINCP, public
            LabelTransformer(nullable=False),  # POVPIP as before (not the subject here)
            BinTransformer(lower=0, upper=9999, bins=20, nullable=False),  # WGTP, public
        ]
    )
    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    release = synth.sample(len(d))
    return {"epsilon": eps, "release_income": _income_check(d, release)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", default="data/crc/crc_data_and_metric_bundle_1.3.zip")
    ap.add_argument("--out", default=None)
    ap.add_argument(
        "--seeds",
        type=int,
        default=0,
        help="repeat every arm over this many seeds (SEED, SEED+1, ...) and write the per-seed "
        "results to results/crc/smartnoise_repro_seeds.json instead",
    )
    args = ap.parse_args()
    zp = Path(args.zip) if Path(args.zip).is_absolute() else ROOT / args.zip
    h = hashlib.sha256(zp.read_bytes()).hexdigest()
    if h != ZIP_SHA:
        raise SystemExit("archive SHA-256 does not match the W14e preregistration")
    df = pd.read_csv(io.BytesIO(zipfile.ZipFile(zp).read(SOURCE)))[COLUMNS]
    out = {
        "what": "SmartNoise MST on the public CRC ma2019 source; default path vs public-range fix",
        "smartnoise_synth": metadata.version("smartnoise-synth"),
        "mbi": metadata.version("mbi"),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "python": platform.python_version(),
        "columns": COLUMNS,
        "income_dtype_as_read": str(df["PINCP"].dtype),
    }
    if args.seeds:
        seeds = [SEED + i for i in range(args.seeds)]
        out["seeds"] = seeds
        out["default_path"] = [
            {"epsilon": e, "runs": [run_default(df, e, p, sd) for sd in seeds]} for e, p in ARMS
        ]
        out["public_range_fix"] = [
            {"epsilon": e, "runs": [run_fixed(df, e, p, sd) for sd in seeds]} for e, p in ARMS
        ]
        default_out = ROOT / "results" / "crc" / "smartnoise_repro_seeds.json"
    else:
        out["seed"] = SEED
        out["default_path"] = [run_default(df, e, p) for e, p in ARMS]
        out["public_range_fix"] = [run_fixed(df, e, p) for e, p in ARMS]
        default_out = ROOT / "results" / "crc" / "smartnoise_repro.json"
    path = Path(args.out) if args.out else default_out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
