"""W20 runner: does declaring a public domain remove the leak? (docs/prereg/W20_repair_across_libraries.md)
The W15 protocol unchanged (same tables, canaries, seeds, clock rules, scoring), on two new
control arms: dpmm MST and DataSynthesizer correlated mode, each given every column's domain
through the library's own documented argument, so nothing is read from the data. The matching
data-derived arms are W15's dpmm_mst and ds_correlated cells (not re-run).

    python scripts/run_w20.py --cell dpmm_mst_public__planted [--max-fits 8] [--records PATH]
Exit codes as run_w15.py (0 complete or stopped by a prereg rule, 3 more to do).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_cross_library_defaults as w14g  # noqa: E402
import run_w15 as w15  # noqa: E402

CONFIGS = {
    "dpmm_mst_public": ("control", "dpmm", "mst"),
    "ds_correlated_public": ("control", "datasynthesizer", "correlated"),
}
TABLES = {"dpmm_mst_public": ("planted", "diabetes"), "ds_correlated_public": ("planted", "texas")}
CELLS = [f"{c}__{t}" for c, ts in TABLES.items() for t in ts]
RECORDS = w15.ROOT / "results" / "w20" / "w20.jsonl"  # A1 rerun: --records results/w20/w20_a1.jsonl


def _typed(df: pd.DataFrame, public: dict) -> pd.DataFrame:
    d = df.copy()
    for col, s in public.items():
        d[col] = d[col].astype(str) if s[0] == "cat" else pd.to_numeric(d[col])
    return d


def dpmm_public(df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    """dpmm's documented domain argument (dpmm/pipelines/base.py:56-94) for every column."""
    from dpmm.pipelines import PIPELINE_DICT

    _install_dpmm_shim()
    domain = {c: ({"categories": s[1]} if s[0] == "cat" else {"lower": s[1], "upper": s[2]})
              for c, s in public.items()}
    pipe = PIPELINE_DICT["mst"](epsilon=w15.EPSILON, n_jobs=1)  # n_jobs=1 as W14g A5
    pipe.fit(_typed(df, public), domain=domain, random_state=seed)
    return pipe.generate(n_records=w15.ROWS, random_state=seed)


def _install_dpmm_shim() -> None:
    """Same 64-bit arange shim as W14g amendment A4 (Windows numpy default int is 32-bit)."""
    import numpy as np
    import dpmm.processing.utils as u

    class _Int64Arange:
        def __getattr__(self, name):
            return getattr(np, name)

        @staticmethod
        def arange(*a, **k):
            k.setdefault("dtype", np.int64)
            return np.arange(*a, **k)

    if type(u.np).__name__ != "_Int64Arange":
        u.np = _Int64Arange()


def ds_public(df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    """DataSynthesizer's documented domain arguments (DataDescriber.py:133-150) for every column."""
    from DataSynthesizer.DataDescriber import DataDescriber
    from DataSynthesizer.DataGenerator import DataGenerator

    # A1: DataSynthesizer re-reads the CSV and turns digit codes ("14") into ints, which then miss
    # the declared category list; a one-to-one "v_" prefix keeps them text (planted has no such column)
    pre = {c for c, s in public.items() if s[0] == "cat" and any(v.lstrip("-").isdigit() for v in s[1])}
    cats = {c: [f"v_{v}" if c in pre else v for v in s[1]] for c, s in public.items() if s[0] == "cat"}
    nums = {c: [s[1], s[2]] for c, s in public.items() if s[0] == "num"}
    df = _typed(df, public)
    for c in pre:
        df[c] = "v_" + df[c]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src, dom, desc = tmp / "input.csv", tmp / "domain.json", tmp / "description.json"
        df.to_csv(src, index=False)
        dom.write_text(json.dumps(cats))
        d = DataDescriber()  # library defaults otherwise (category_threshold=20)
        d.describe_dataset_in_correlated_attribute_mode(
            str(src), epsilon=w15.EPSILON, seed=seed,
            attribute_to_is_categorical={c: True for c in cats},
            categorical_attribute_domain_file=str(dom), numerical_attribute_ranges=nums)
        d.save_dataset_description_to_file(str(desc))
        g = DataGenerator()
        g.generate_dataset_in_correlated_attribute_mode(w15.ROWS, str(desc), seed=seed)
        out = g.synthetic_dataset.copy()
    for c in pre:
        out[c] = out[c].astype(str).str.removeprefix("v_")
    return out


_w15_release = w15.release


def release(config: str, table: str, df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    w14g._seed_everything(seed)
    if config == "dpmm_mst_public":
        return dpmm_public(df, public, seed)
    if config == "ds_correlated_public":
        return ds_public(df, public, seed)
    return _w15_release(config, table, df, public, seed)


def install() -> None:
    """Point run_w15 at the W20 configurations (its functions read these module globals)."""
    w15.CONFIGS = CONFIGS
    w15.release = release
    w15.RUNS = 100  # prereg W20: 100 runs per cell (the public dpmm arm is ~2x slower)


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
