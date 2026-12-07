"""W26 (docs/prereg/W26_dp_domain.md): the W25 runs with a DP category list in front.

Same targets, inclusion and fit seeds as W25 (paired runs); the target column's list comes from
plantedbench.dp_domain (eps_d = 0.1, delta_d = 1e-6, noise seed 20262900 + run) and the library
fits at eps_m = 0.9 on its declared-list path. mostly_dpdom (no declared-list path) is fitted on
the recoded table and is reported only.
    <lib env> scripts/run_w26.py --cell sn_mst_dpdom__diabetes_diag [--max-fits 8]
    <sn env>  scripts/run_w26.py --utility           # F3: canary-free releases, TVD
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_w15 as w15  # noqa: E402
import run_w25 as w25  # noqa: E402
from plantedbench.dp_domain import OTHER, dp_domain  # noqa: E402

EPS_D, DELTA_D, EPS_M = 0.1, 1e-6, 0.9
DOMAIN_SEED, UTIL_SEED = 20262900, 20263000
CONFIGS = {
    "sn_mst_dpdom": ("control", "smartnoise", "mst"),   # "control": F1 predicts delta_LB = 0
    "dpsynth_dpdom": ("control", "dpsynth", "mst"),
    "mostly_dpdom": ("reported", "mostlyai", "argn"),
}
CELLS = [f"{c}__{t}" for c in CONFIGS for t in w25.TABLES]
RECORDS = w15.ROOT / "results" / "w26" / "w26.jsonl"


def with_dp_list(df: pd.DataFrame, public: dict, table: str, rng, eps_d: float = EPS_D):
    target = w25.TABLES[table][0]
    rec, kept = dp_domain(df, target, eps_d, DELTA_D, rng)
    return rec, {**public, target: ("cat", kept)}


def sn_mst_declared(df: pd.DataFrame, public: dict, eps: float) -> pd.DataFrame:
    """run_w15.sn_mst_public with the budget as an argument (every list declared, none read)."""
    from snsynth import Synthesizer
    from snsynth.transform import BinTransformer, TableTransformer
    from run_repair_and_sweep import _public_label

    cols = list(public)
    tt = TableTransformer([BinTransformer(lower=s[1], upper=s[2], bins=20) if s[0] == "num"
                           else _public_label(s[1]) for s in (public[c] for c in cols)])
    d = df[cols].copy()
    for c in cols:
        d[c] = pd.to_numeric(d[c]) if public[c][0] == "num" else d[c].astype(str)
    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    return synth.sample(w15.ROWS)


def dpsynth_declared_list(df: pd.DataFrame, public: dict, seed: int, eps: float) -> pd.DataFrame:
    import dpsynth
    from dpsynth import domain

    doms = {}
    for col, s in public.items():
        if s[0] == "cat":
            doms[col] = domain.CategoricalAttribute(possible_values=list(s[1]))
        else:
            is_int = pd.api.types.is_integer_dtype(df[col])
            doms[col] = domain.NumericalAttribute(min_value=s[1], max_value=s[2],
                                                  dtype="int" if is_int else "float")
    d = df.copy()
    for col, s in public.items():
        d[col] = d[col].astype(str) if s[0] == "cat" else pd.to_numeric(d[col])
    mech = dpsynth.calibrate(dpsynth.TabularConfig(), doms, epsilon=eps, delta=w15.DPSYNTH_DELTA)
    return mech(np.random.default_rng(seed), d).synthetic_data


def release(config: str, table: str, df: pd.DataFrame, public: dict, seed: int) -> pd.DataFrame:
    run = seed - w25.FIT_SEED
    rec, pub = with_dp_list(df, public, table, np.random.default_rng(DOMAIN_SEED + run))
    if config == "sn_mst_dpdom":
        return sn_mst_declared(rec, pub, EPS_M)
    if config == "dpsynth_dpdom":
        return dpsynth_declared_list(rec, pub, seed, EPS_M)
    import run_cross_library_defaults as w14g
    import run_w18
    old, w15.EPSILON = w15.EPSILON, EPS_M  # run_mostlyai reads the module budget
    try:
        w14g._seed_everything(seed)
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            rec.to_csv(path, index=False)
            return run_w18.run_mostlyai("argn", path, seed, False, {})["release"]
    finally:
        w15.EPSILON = old


def install() -> None:
    w25.install()
    w15.CONFIGS, w15.CELLS, w15.RECORDS, w15.release = CONFIGS, CELLS, RECORDS, release
    w15.PACKAGE = {**w15.PACKAGE, "mostlyai": "mostlyai-engine"}


# ------------------------------------------------------------------ F3 utility


def _binned(s: pd.Series, spec) -> pd.Series:
    if spec[0] == "num":
        edges = np.linspace(spec[1], spec[2], 21)
        return pd.Series(np.digitize(pd.to_numeric(s, errors="coerce").clip(spec[1], spec[2]), edges[1:-1]))
    return s.astype(str).reset_index(drop=True)


def tvd(a: pd.Series, b: pd.Series) -> float:
    pa, pb = a.value_counts(normalize=True), b.value_counts(normalize=True)
    return 0.5 * float(pa.subtract(pb, fill_value=0).abs().sum())


def utility() -> None:
    out = w15.ROOT / "results" / "w26" / "w26_utility.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    for table in w25.TABLES:
        base = w25.base_table(table)
        target = w25.TABLES[table][0]
        public = w25.public_domain(base, {}, table)
        for pipe, eps_d in [("sn_mst_public", None), ("sn_mst_dpdom", 0.1), ("sn_mst_dpdom", 0.3),
                            ("sn_mst_dpdom", 0.5)]:
            for i in range(10):
                seed = UTIL_SEED + i
                if pipe == "sn_mst_public":
                    data, pub, recoded = base, public, 0.0
                    rel = sn_mst_declared(base, public, w15.EPSILON)
                else:
                    data, pub = with_dp_list(base, public, table, np.random.default_rng(seed), eps_d)
                    recoded = float((data[target] == OTHER).mean())
                    rel = sn_mst_declared(data, pub, EPS_M)
                b = {c: _binned(base[c], public[c]) for c in base.columns}
                r = {c: _binned(rel[c], public[c]) for c in base.columns}
                others = [c for c in base.columns if c != target]
                one = float(np.mean([tvd(b[c], r[c]) for c in others]))
                two = float(np.mean([tvd(b[x].astype(str) + "|" + b[y].astype(str),
                                         r[x].astype(str) + "|" + r[y].astype(str))
                                     for x, y in itertools.combinations(base.columns, 2)]))
                rec = dict(table=table, pipeline=pipe, eps_d=eps_d, i=i, tvd1_others=one,
                           tvd1_target=tvd(b[target], r[target]), tvd2_mean=two,
                           recoded_share=recoded, kept=len(pub[target][1]))
                with out.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(rec) + "\n")
                print(table, pipe, eps_d, i, "done", flush=True)  # no outcomes


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cell", choices=CELLS)
    p.add_argument("--max-fits", type=int, default=10 ** 9)
    p.add_argument("--records", type=Path, default=RECORDS)
    p.add_argument("--list", action="store_true")
    p.add_argument("--utility", action="store_true")
    p.add_argument("--mark-timeout", action="store_true")
    a = p.parse_args()
    if a.list or not (a.cell or a.utility):
        print("\n".join(CELLS))
        return
    install()
    if a.cell == "mostly_dpdom__diabetes_diag":
        w15.CELL_SECONDS = 8 * 3600  # A1
    if a.utility:
        utility()
        return
    if a.mark_timeout:
        w15.mark_timeout(a.cell, a.records)
        return
    sys.exit(w15.run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
