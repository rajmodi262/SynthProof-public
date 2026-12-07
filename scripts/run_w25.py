"""W25 (docs/prereg/W25_natural_targets.md): the W15 certified-delta protocol on NATURAL one-person
values. Nothing is planted: in each run one real row whose target-column value no other row holds
is kept (B=1) or removed (B=0), and the event is that its value appears in the release.

Reuses run_w15.run_cell / release / mark_timeout; only the tables, the target draw, the inclusion
rule, the public domain and the event differ.
    python scripts/run_w25.py --build                 # project env, once: writes data/w25_bases
    <lib env> scripts/run_w25.py --cell sn_mst__diabetes_diag [--max-fits 8]
    <lib env> scripts/run_w25.py --cell sn_mst__diabetes_diag --mark-timeout
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402

ROOT = w15.ROOT
BASES = ROOT / "data" / "w25_bases"
BASE_SEED, TARGET_SEED, FIT_SEED = 20262600, 20262700, 20262800  # fresh, never used before
CRC = ROOT / "data" / "crc" / "crc_data_and_metric_bundle_1.3" / "diverse_communities_data_excerpts"
CRC_COLS = ["AGEP", "SEX", "MSP", "RAC1P", "EDU", "PINCP_DECILE", "DREM", "INDP"]
DIAB_COLS = ["time_in_hospital", "num_lab_procedures", "num_medications", "number_diagnoses",
             "age", "gender", "race", "insulin", "diabetesMed", "readmitted", "diag_1"]

# table -> target column (W15 code reads TABLES[table][0] as the categorical target)
TABLES = {"diabetes_diag": ("diag_1", None), "crc_ma": ("INDP", None), "crc_tx": ("INDP", None)}
CONFIGS = {
    "sn_mst": ("derived", "smartnoise", "mst"),
    "sn_aim": ("derived", "smartnoise", "aim"),
    "dpsynth_derived": ("derived", "dpsynth", "mst"),
    "mostly_argn": ("derived", "mostlyai", "argn"),
    "dpsynth_declared": ("control", "dpsynth", "mst"),
    "sn_mst_public": ("control", "smartnoise", "mst"),
    "ref_dphist": ("control", "plantedbench", "dp_histogram_public"),
}
CELLS = [f"{c}__{t}" for c in CONFIGS for t in TABLES]
RECORDS = ROOT / "results" / "w25" / "w25.jsonl"


# ------------------------------------------------------------------ bases (built once)


def _crc(state: str) -> pd.DataFrame:
    f = {"crc_ma": "massachusetts/ma2019.csv", "crc_tx": "texas/tx2019.csv"}[state]
    df = pd.read_csv(CRC / f, dtype=str, keep_default_na=False)
    # industry codes are categories in the archive's schema; a letter prefix keeps every library
    # from reading the digits as a number (as W20 amendment A1 did for the Texas codes)
    df["INDP"] = "I" + df["INDP"]
    return df


def _sources() -> dict:
    with zipfile.ZipFile(ROOT / "data" / "diabetes_130.zip") as z:
        name = next(n for n in z.namelist() if n.endswith("diabetic_data.csv"))
        diab = pd.read_csv(z.open(name), dtype=str, keep_default_na=False)
    return {"diabetes_diag": diab, "crc_ma": _crc("crc_ma"), "crc_tx": _crc("crc_tx")}


def build() -> None:
    src = _sources()
    crc_domain = sorted(set(src["crc_ma"]["INDP"]) | set(src["crc_tx"]["INDP"])
                        | set("I" + pd.read_csv(CRC / "national/national2019.csv", dtype=str,
                                                keep_default_na=False)["INDP"]))
    BASES.mkdir(parents=True, exist_ok=True)
    for table, df in src.items():
        cols = DIAB_COLS if table == "diabetes_diag" else CRC_COLS
        base = df[cols].sample(n=w15.ROWS, random_state=BASE_SEED).reset_index(drop=True)
        num = [c for c in cols if c in ("time_in_hospital", "num_lab_procedures", "num_medications",
                                        "number_diagnoses", "AGEP")]
        types = {c: "num" if c in num else "str" for c in cols}
        base.to_csv(BASES / f"{table}.csv", index=False)
        (BASES / f"{table}.dtypes.json").write_text(json.dumps(types))
        target = TABLES[table][0]
        domain = sorted(set(df[target])) if table == "diabetes_diag" else crc_domain
        counts = base[target].value_counts()
        pool = [int(i) for i in base.index[base[target].map(counts) == 1]]
        (BASES / f"{table}.public.json").write_text(json.dumps({"target": target, "domain": domain,
                                                                "pool": pool}))
        assert pool and all(base[target].tolist().count(base.at[i, target]) == 1 for i in pool)
        assert set(base[target]) <= set(domain)  # the public list covers every target
        print(f"{table}: {len(base)} rows, {len(pool)} one-person targets, public domain {len(domain)}")


def base_table(table: str) -> pd.DataFrame:
    types = json.loads((BASES / f"{table}.dtypes.json").read_text())
    df = pd.read_csv(BASES / f"{table}.csv", dtype={c: str for c, t in types.items() if t == "str"},
                     keep_default_na=False)
    return df


def _public(table: str) -> dict:
    return json.loads((BASES / f"{table}.public.json").read_text())


# ------------------------------------------------------------------ the W25 protocol


def canary(run: int, base: pd.DataFrame, table: str) -> dict:
    """A real one-person row, kept with probability 1/2. Nothing about it is changed."""
    rng = np.random.default_rng(TARGET_SEED + run)
    pool = _public(table)["pool"]
    idx = pool[int(rng.integers(len(pool)))]
    return dict(index=idx, token=str(base.at[idx, TABLES[table][0]]),
                included=bool(rng.random() < 0.5))


def input_table(base: pd.DataFrame, c: dict, seed: int) -> pd.DataFrame:
    df = base if c["included"] else base.drop(index=c["index"])
    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def public_domain(base: pd.DataFrame, c: dict, table: str) -> dict:
    """Controls: the target's list is the full source's value set, so it holds every target."""
    target, out = TABLES[table][0], {}
    for col in base.columns:
        if pd.api.types.is_numeric_dtype(base[col]):
            out[col] = ("num", float(base[col].min()), float(base[col].max()))
        else:
            out[col] = ("cat", _public(table)["domain"] if col == target
                        else sorted(set(base[col].astype(str))))
    return out


def appeared(rel: pd.DataFrame, c: dict, table: str) -> tuple:
    target = TABLES[table][0]
    return (bool((rel[target].astype(str) == c["token"]).any()) if target in rel else False), None


def install() -> None:
    w15.TABLES, w15.CONFIGS, w15.CELLS = TABLES, CONFIGS, CELLS
    w15.base_table, w15.canary, w15.input_table = base_table, canary, input_table
    w15.public_domain, w15.appeared = public_domain, appeared
    w15.FIT_SEED, w15.RECORDS = FIT_SEED, RECORDS
    w15.PACKAGE = {**w15.PACKAGE, "mostlyai": "mostlyai-engine"}
    import run_cross_library_defaults as w14g
    import run_w18
    w14g.RUNNERS.update(mostlyai=run_w18.run_mostlyai)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cell", choices=CELLS)
    p.add_argument("--max-fits", type=int, default=10 ** 9)
    p.add_argument("--records", type=Path, default=RECORDS)
    p.add_argument("--list", action="store_true")
    p.add_argument("--build", action="store_true")
    p.add_argument("--mark-timeout", action="store_true")
    a = p.parse_args()
    if a.build:
        build()
        return
    if a.list or not a.cell:
        print("\n".join(CELLS))
        return
    install()
    if a.cell == "mostly_argn__diabetes_diag":
        w15.CELL_SECONDS = 8 * 3600  # A1
    if a.mark_timeout:
        w15.mark_timeout(a.cell, a.records)
        return
    sys.exit(w15.run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
