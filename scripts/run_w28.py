"""W28 (docs/prereg/W28_threshold_boundary.md): a suppression threshold moves the structural zero
to its boundary. Target: a natural value held by exactly k rows of the W25 base. B=1 keeps all k
holders; B=0 removes one holder chosen at random. Event: the value appears in the release.

Configurations
  mostly_vp   mostlyai-engine 2.4.0 default call WITHOUT DP: value protection on (a category is
              kept iff its count >= a threshold drawn uniformly from {5, 6, 7})
  ref_supp10  reference: categories held by fewer than 10 rows are recoded to a public token, then
              smartnoise-synth mst at eps = 1 on its declared-list path (a "suppress, then DP" pipeline)
    <lib env> scripts/run_w28.py --cell mostly_vp__diabetes_diag-k5 [--max-fits 8]
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_w15 as w15  # noqa: E402
import run_w25 as w25  # noqa: E402

TARGET_SEED, FIT_SEED = 20263200, 20263300  # fresh
SUPP_K = 10
OTHER = "__other__"
KS = {"mostly_vp": (1, 5, 8), "ref_supp10": (1, 10)}
ROLE = {("mostly_vp", 5): "derived", ("ref_supp10", 10): "derived"}  # the boundary cells
CONFIGS = {"mostly_vp": ("derived", "mostlyai", "argn_vp"), "ref_supp10": ("derived", "smartnoise", "mst_supp")}
CELLS = [f"{c}__{t}-k{k}" for c in KS for t in w25.TABLES for k in KS[c]]
RECORDS = w15.ROOT / "results" / "w28" / "w28.jsonl"


def split(table: str) -> tuple[str, int]:
    base, k = table.rsplit("-k", 1)
    return base, int(k)


def base_table(table: str) -> pd.DataFrame:
    return w25.base_table(split(table)[0])


def canary(run: int, base: pd.DataFrame, table: str) -> dict:
    t, k = split(table)
    rng = np.random.default_rng(TARGET_SEED + run)
    col = w25.TABLES[t][0]
    counts = base[col].value_counts()
    pool = sorted(counts.index[counts == k])
    value = pool[int(rng.integers(len(pool)))]
    holders = sorted(base.index[base[col] == value])
    return dict(token=str(value), index=int(holders[int(rng.integers(k))]),
                included=bool(rng.random() < 0.5))


def input_table(base: pd.DataFrame, c: dict, seed: int) -> pd.DataFrame:
    df = base if c["included"] else base.drop(index=c["index"])  # B=0: one holder removed
    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def public_domain(base: pd.DataFrame, c: dict, table: str) -> dict:
    return w25.public_domain(base, c, split(table)[0])


def appeared(rel: pd.DataFrame, c: dict, table: str) -> tuple:
    col = w25.TABLES[split(table)[0]][0]
    return (bool((rel[col].astype(str) == c["token"]).any()) if col in rel else False), None


def release(config: str, table: str, df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    col = w25.TABLES[split(table)[0]][0]
    if config == "ref_supp10":
        import run_w26
        counts = df[col].astype(str).value_counts()
        kept = sorted(counts.index[counts >= SUPP_K])  # deterministic suppression, read from the data
        rec = df.copy()
        rec[col] = rec[col].astype(str).where(rec[col].astype(str).isin(kept), OTHER)
        return run_w26.sn_mst_declared(rec, {**public, col: ("cat", kept + [OTHER])}, w15.EPSILON)
    from mostlyai.engine import TabularARGN, set_random_state
    set_random_state(seed)
    with tempfile.TemporaryDirectory() as tmp:  # the default call, as a CSV round trip like W18
        path = Path(tmp) / "input.csv"
        df.to_csv(path, index=False)
        model = TabularARGN()  # no DP: value protection on by default
        model.fit(pd.read_csv(path))
        return model.sample(n_samples=w15.ROWS)


def install() -> None:
    w25.install()
    w15.TABLES = {t: w25.TABLES[split(t)[0]] for t in (c.split("__")[1] for c in CELLS)}
    w15.CONFIGS, w15.CELLS, w15.RECORDS, w15.FIT_SEED = CONFIGS, CELLS, RECORDS, FIT_SEED
    w15.base_table, w15.canary, w15.input_table = base_table, canary, input_table
    w15.public_domain, w15.appeared, w15.release = public_domain, appeared, release
    w15.PACKAGE = {**w15.PACKAGE, "mostlyai": "mostlyai-engine"}


def role(cell: str) -> str:
    config, table = cell.split("__")
    return ROLE.get((config, split(table)[1]), "control")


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
    # run_w15 stamps CONFIGS[config][0] as the role; W28's role depends on k, so patch per cell
    w15.CONFIGS = {**CONFIGS, a.cell.split("__")[0]: (role(a.cell),) + CONFIGS[a.cell.split("__")[0]][1:]}
    if a.mark_timeout:
        w15.mark_timeout(a.cell, a.records)
        return
    sys.exit(w15.run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
