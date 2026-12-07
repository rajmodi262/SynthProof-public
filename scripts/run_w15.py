"""W15 runner: one canary per run, categorical + numeric channel. Preregistered in
docs/prereg/W15_certified_delta_metadata.md BEFORE this file ran on any real fit.

    python scripts/run_w15.py --cell sn_mst__adult [--max-fits 8] [--records PATH]
    python scripts/run_w15.py --list
Exit code 0 = cell complete, 3 = stopped after --max-fits (rerun to resume).
Library calls on the default path are the W14g runners, unchanged. Prints counts only, never
outcomes (prereg). DPSynth cells need the Python 3.12 container (as W14o).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

RECORDS = ROOT / "results" / "planted_bench" / "w15.jsonl"
RUNS, ROWS, EPSILON = 200, 2000, 1.0
BASE_SEED, CANARY_SEED, FIT_SEED = 20261800, 20261800, 20261900
DPSYNTH_DELTA = 1e-6  # as W14o
FAIL_STOP = 20  # prereg: a cell whose first 20 runs all fail is stopped, "not tested"
CELL_SECONDS = 4 * 3600  # prereg: a cell stops after 4 hours of fit time
LOCK_STALE = 45 * 60  # A4: a claim untouched this long (> the 30-min fit limit) is abandoned
WAIT_SECONDS = 20 * 60  # A4: wait for another worker's cell at most this long per call (< fit limit)


def claim(cell: str, records: Path) -> bool:
    """A4: one writer per cell. True if this records file may fit the cell now."""
    f = records.parent / "w15_locks" / cell
    held = f.exists() and f.read_text() not in (records.name, "done")
    if held and time.time() - f.stat().st_mtime < LOCK_STALE:
        return False
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(records.name)
    return True

# table -> (categorical target, numeric target)
TABLES = {
    "planted": ("city", "age"),
    "adult": ("occupation", "capital_gain"),
    "diabetes": ("insulin", "num_lab_procedures"),
    "texas": ("PAT_AGE", "TOTAL_CHARGES"),
}
# config -> (role, library, algorithm)
CONFIGS = {
    "sn_mst": ("derived", "smartnoise", "mst"),
    "dpmm_mst": ("derived", "dpmm", "mst"),
    "sc_privbayes": ("derived", "synthcity", "privbayes"),
    "ds_correlated": ("derived", "datasynthesizer", "correlated"),
    "dpsynth_derived": ("derived", "dpsynth", "mst"),
    "dpsynth_declared": ("control", "dpsynth", "mst"),
    "sn_mst_public": ("control", "smartnoise", "mst"),
    "ref_dphist": ("control", "plantedbench", "dp_histogram_public"),
}
PACKAGE = {"smartnoise": "smartnoise-synth", "dpmm": "dpmm", "synthcity": "synthcity",
           "datasynthesizer": "DataSynthesizer", "dpsynth": "dpsynth"}
CELLS = [f"{c}__{t}" for c in CONFIGS for t in TABLES]


# ------------------------------------------------------------------ inputs


BASES = ROOT / "data" / "w15_bases"  # built once by the project env; library envs read them


def base_table(table: str) -> pd.DataFrame:
    csv, types = BASES / f"{table}.csv", BASES / f"{table}.dtypes.json"
    if csv.exists():
        str_cols = [c for c, t in json.loads(types.read_text()).items() if t == "str"]
        return pd.read_csv(csv, dtype={c: str for c in str_cols}, keep_default_na=False)
    df = _build_base(table)
    BASES.mkdir(parents=True, exist_ok=True)
    df.to_csv(csv, index=False)
    types.write_text(json.dumps({c: "num" if pd.api.types.is_numeric_dtype(df[c]) else "str"
                                 for c in df.columns}))
    return base_table(table)  # read back, so every env sees exactly the same table


def _build_base(table: str) -> pd.DataFrame:
    if table == "planted":
        df = pd.read_csv(ROOT / "data" / "planted" / "planted_A.csv", dtype={"income": str})
        df = df[df["income"] != "N"].reset_index(drop=True)  # DataSynthesizer crashes on N (W14n)
        df["income"] = df["income"].astype(int)
    else:
        from synthproof.data.datasets import load

        d = load(table)
        df = d.df if hasattr(d, "df") else d.data
    if len(df) > ROWS:
        df = df.sample(n=ROWS, random_state=BASE_SEED).reset_index(drop=True)
    return df


def canary(run: int, base: pd.DataFrame, table: str) -> dict:
    """A real row with two planted values; included with probability 1/2."""
    rng = np.random.default_rng(CANARY_SEED + run)
    cat, num = TABLES[table]
    row = base.iloc[[int(rng.integers(len(base)))]].copy()
    token = f"w15_{run}_{int(rng.integers(16 ** 8)):08x}"
    num_max = float(pd.to_numeric(base[num]).max())
    value = math.ceil(1.5 * num_max) + int(rng.integers(1, 1001))
    row[cat] = token
    row[num] = value
    return dict(row=row, token=token, num_max=num_max, value=value,
                included=bool(rng.random() < 0.5))


def input_table(base: pd.DataFrame, c: dict, seed: int) -> pd.DataFrame:
    df = pd.concat([base, c["row"]], ignore_index=True) if c["included"] else base.copy()
    return df.sample(frac=1.0, random_state=seed).reset_index(drop=True)


def public_domain(base: pd.DataFrame, c: dict, table: str) -> dict:
    """Public domain for the controls: every canary value is in it, included or not."""
    cat, num = TABLES[table]
    out = {}
    for col in base.columns:
        if pd.api.types.is_numeric_dtype(base[col]):
            # the target's public range covers every possible canary value
            hi = math.ceil(1.5 * c["num_max"]) + 1000 if col == num else base[col].max()
            out[col] = ("num", float(base[col].min()), float(hi))
        else:
            vals = sorted(set(base[col].astype(str)) | ({c["token"]} if col == cat else set()))
            out[col] = ("cat", vals)
    return out


# ------------------------------------------------------------------ releases


def dp_histogram_generic(df: pd.DataFrame, public: dict, rng, epsilon: float) -> pd.DataFrame:
    """Independent noisy histograms over PUBLIC bins, epsilon split evenly over columns."""
    from plantedbench.controls import _noisy_choice

    eps, n, out = epsilon / len(public), ROWS, {}  # prereg: release size 2,000
    for col, spec in public.items():
        if spec[0] == "cat":
            cats = spec[1]
            counts = df[col].astype(str).value_counts().reindex(cats, fill_value=0).to_numpy(float)
            out[col] = np.array(cats, dtype=object)[_noisy_choice(counts, eps, n, rng)]
        else:
            lo, hi, bins = spec[1], spec[2], 20
            edges = np.linspace(lo, hi, bins + 1)
            counts = np.histogram(pd.to_numeric(df[col]).clip(lo, hi), bins=edges)[0].astype(float)
            pick = _noisy_choice(counts, eps, n, rng)
            out[col] = edges[pick] + rng.random(n) * (hi - lo) / bins
    return pd.DataFrame(out)


def sn_mst_public(df: pd.DataFrame, public: dict) -> pd.DataFrame:
    """The W14j repair, generalised: every column's domain is public, nothing read from data."""
    from snsynth import Synthesizer
    from snsynth.transform import BinTransformer, TableTransformer
    from run_repair_and_sweep import _public_label

    cols = list(public)
    tt = TableTransformer([BinTransformer(lower=s[1], upper=s[2], bins=20) if s[0] == "num"
                           else _public_label(s[1]) for s in (public[c] for c in cols)])
    d = df[cols].copy()
    for c in cols:
        d[c] = pd.to_numeric(d[c]) if public[c][0] == "num" else d[c].astype(str)
    synth = Synthesizer.create("mst", epsilon=EPSILON)
    synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    return synth.sample(ROWS)


def dpsynth_release(config: str, df: pd.DataFrame, public: dict, table: str, seed: int):
    """W14o's two arms, generalised: only the categorical target's domain differs."""
    import dpsynth
    from dpsynth import domain

    cat = TABLES[table][0]
    domains = {}
    for col, s in public.items():
        if col == cat:
            domains[col] = (domain.OpenSetCategoricalAttribute() if config == "dpsynth_declared"
                            else domain.CategoricalAttribute(
                                possible_values=sorted(df[col].astype(str).unique())))
        elif s[0] == "cat":
            domains[col] = domain.CategoricalAttribute(possible_values=s[1])
        else:
            is_int = pd.api.types.is_integer_dtype(df[col])
            domains[col] = domain.NumericalAttribute(min_value=s[1], max_value=s[2],
                                                     dtype="int" if is_int else "float")
    d = df.copy()
    for col, s in public.items():
        d[col] = d[col].astype(str) if s[0] == "cat" else pd.to_numeric(d[col])
    mech = dpsynth.calibrate(dpsynth.TabularConfig(), domains, epsilon=EPSILON, delta=DPSYNTH_DELTA)
    return mech(np.random.default_rng(seed), d).synthetic_data


def release(config: str, table: str, df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    _, lib, algo = CONFIGS[config]
    if config == "ref_dphist":
        return dp_histogram_generic(df, public, np.random.default_rng(seed), EPSILON)
    if config == "sn_mst_public":
        return sn_mst_public(df, public)
    if lib == "dpsynth":
        return dpsynth_release(config, df, public, table, seed)
    import run_cross_library_defaults as w14g

    w14g.EPSILON = EPSILON
    w14g._seed_everything(seed)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.csv"
        df.to_csv(path, index=False)
        return w14g.RUNNERS[lib](algo, path, seed, False, {})["release"]


def appeared(rel: pd.DataFrame, c: dict, table: str) -> tuple:
    cat, num = TABLES[table]
    a_cat = bool((rel[cat].astype(str) == c["token"]).any()) if cat in rel else False
    a_num = bool((pd.to_numeric(rel[num], errors="coerce") > c["num_max"]).any()) if num in rel else False
    return a_cat, a_num


# ------------------------------------------------------------------ run


def mark_timeout(cell: str, records: Path) -> None:
    """Driver killed a fit after 30 minutes: record the lowest unrecorded run as failed."""
    config, table = cell.split("__")
    done = set()
    if records.exists():
        done = {r["run"] for r in map(json.loads, filter(str.strip, records.read_text(
            encoding="utf-8").splitlines())) if r["cell"] == cell}
    run = min(set(range(RUNS)) - done)
    c = canary(run, base_table(table), table)
    rec = dict(cell=cell, role=CONFIGS[config][0], config=config, table=table, run=run,
               seed=FIT_SEED + run, included=c["included"], status="failed",
               appeared_cat=None, appeared_num=None, seconds=1800.0,
               error="TimeoutError: no release within 30 minutes (prereg rule)")
    with records.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def run_cell(cell: str, max_fits: int, records: Path) -> int:
    config, table = cell.split("__")
    role, lib, _ = CONFIGS[config]
    # runs of this cell recorded in ANY W15 file count as done (A3: no work is repeated);
    # each run counted once, first record wins (sorted file order, then line order)
    files = sorted(set(records.parent.glob("w15*.jsonl")) | ({records} if records.exists() else set()))
    seen, mine = set(), []
    for f in files:
        for r in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines())):
            if r["cell"] == cell and r["run"] not in seen:
                seen.add(r["run"])
                mine.append(r)
    done = seen
    first = sorted(mine, key=lambda r: r["run"])[:FAIL_STOP]
    if len(first) == FAIL_STOP and all(r["status"] != "ran" for r in first):
        print(f"{cell}: first {FAIL_STOP} runs all failed; stopped (prereg rule)", flush=True)
        return 0
    if sum(float(r.get("seconds") or 0) for r in mine) >= CELL_SECONDS:  # survives restarts
        print(f"{cell}: 4-hour cell limit reached (summed fit time); stopped (prereg rule)", flush=True)
        return 0
    base = base_table(table)
    try:
        version = metadata.version(PACKAGE[lib]) if lib in PACKAGE else "n/a"
    except metadata.PackageNotFoundError:
        version = "not installed"
    deadline = time.time() + WAIT_SECONDS
    while not claim(cell, records):  # another worker has it: wait, never fit it twice
        if time.time() > deadline:
            return 3  # driver calls again; the cell is not skipped
        time.sleep(30)
    fits = 0
    for run in range(RUNS):
        if run in done:
            continue
        if fits >= max_fits:
            return 3
        seed = FIT_SEED + run
        c = canary(run, base, table)
        df = input_table(base, c, seed)
        rec = dict(cell=cell, role=role, config=config, table=table, run=run, seed=seed,
                   included=c["included"], library_version=version, input_rows=len(df))
        t0 = time.perf_counter()
        try:
            rel = release(config, table, df, public_domain(base, c, table), seed)
            rec["appeared_cat"], rec["appeared_num"] = appeared(rel, c, table)
            rec.update(status="ran", release_rows=int(len(rel)))
        except Exception as exc:  # reported, never hidden
            rec.update(status="failed", appeared_cat=None, appeared_num=None,
                       error=f"{type(exc).__name__}: {exc}"[:300])
        rec["seconds"] = round(time.perf_counter() - t0, 1)
        records.parent.mkdir(parents=True, exist_ok=True)
        with records.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        fits += 1
        print(f"{cell} run {run} {rec['status']} {rec['seconds']}s", flush=True)  # no outcomes
        claim(cell, records)  # refresh the claim
    (records.parent / "w15_locks" / cell).write_text("done")
    return 0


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
    if a.mark_timeout:
        mark_timeout(a.cell, a.records)
        return
    sys.exit(run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
