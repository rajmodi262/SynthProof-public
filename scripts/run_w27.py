"""W27 (docs/prereg/W27_metric_blindness.md): do the privacy metrics practitioners use tell a release
that leaks a one-person value from one that cannot?

  --build      project env:  2,000-row holdout per table, disjoint from the W25 base (for metrics
               that need unseen real data)
  --releases   snvenv:       20 releases per (config, table), the natural W25-style target always
               included; sn_mst (data-derived list: certified leak in W25) and sn_mst_public
               (public list: certified 0 in W25). Saved with a manifest.
  --metrics    envs/w27_metrics: SDMetrics DCRBaselineProtection, DCROverfittingProtection,
               NewRowSynthesis; anonymeter singling-out (univariate) and inference (secret = target).
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "results" / "w27"
BASES = ROOT / "data" / "w25_bases"
TABLES = {"diabetes_diag": "diag_1", "crc_ma": "INDP", "crc_tx": "INDP"}
CONFIGS = ("sn_mst", "sn_mst_public")
N_REL, REL_SEED, HOLD_SEED, TARGET_SEED = 20, 20263500, 20263400, 20263600


def build() -> None:
    sys.path.insert(0, str(HERE))
    import run_w25 as w25
    src = w25._sources()
    for t, df in src.items():
        cols = w25.DIAB_COLS if t == "diabetes_diag" else w25.CRC_COLS
        base_idx = df[cols].sample(n=2000, random_state=w25.BASE_SEED).index
        hold = df.drop(index=base_idx)[cols].sample(n=2000, random_state=HOLD_SEED).reset_index(drop=True)
        base = pd.read_csv(BASES / f"{t}.csv", dtype=str, keep_default_na=False)
        assert list(base.columns) == cols and len(set(base_idx)) == 2000
        hold.to_csv(BASES / f"{t}.holdout.csv", index=False)
        print(t, "holdout", len(hold))


def releases() -> None:
    sys.path.insert(0, str(HERE))
    import run_w15 as w15
    import run_w25 as w25
    w25.install()
    (OUT / "releases").mkdir(parents=True, exist_ok=True)
    man = OUT / "manifest.jsonl"
    done = {json.loads(l)["file"] for l in man.read_text().splitlines() if l.strip()} if man.exists() else set()
    for t, col in TABLES.items():
        base = w25.base_table(t)
        pool = w25._public(t)["pool"]
        for i in range(N_REL):
            idx = pool[int(np.random.default_rng(TARGET_SEED + i).integers(len(pool)))]
            c = dict(index=idx, token=str(base.at[idx, col]), included=True)
            for cfg in CONFIGS:
                f = f"{cfg}__{t}__{i:02d}.csv"
                if f in done:
                    continue
                seed = REL_SEED + i
                rel = w15.release(cfg, t, w25.input_table(base, c, seed), w25.public_domain(base, c, t), seed)
                rel.to_csv(OUT / "releases" / f, index=False)
                with man.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(dict(file=f, config=cfg, table=t, i=i, target_index=idx, token=c["token"],
                                             target_in_release=bool((rel[col].astype(str) == c["token"]).any()))) + "\n")
                print(f, "saved", flush=True)  # no outcomes


def _meta(df: pd.DataFrame, types: dict) -> dict:
    return {"columns": {c: {"sdtype": "numerical" if types[c] == "num" else "categorical"} for c in df.columns}}


def metrics() -> None:
    from anonymeter.evaluators import InferenceEvaluator, SinglingOutEvaluator
    from sdmetrics.single_table import DCRBaselineProtection, DCROverfittingProtection, NewRowSynthesis

    out = OUT / "metrics.jsonl"
    done = {json.loads(l)["file"] for l in out.read_text().splitlines() if l.strip()} if out.exists() else set()
    for m in map(json.loads, (OUT / "manifest.jsonl").read_text().splitlines()):
        if m["file"] in done:
            continue
        t, col = m["table"], TABLES[m["table"]]
        types = json.loads((BASES / f"{t}.dtypes.json").read_text())
        read = lambda p: pd.read_csv(p, dtype={c: str for c, v in types.items() if v == "str"},  # noqa: E731
                                     keep_default_na=False)
        real, hold, syn = read(BASES / f"{t}.csv"), read(BASES / f"{t}.holdout.csv"), read(OUT / "releases" / m["file"])
        syn = syn[real.columns]
        for c, v in types.items():
            if v == "num":
                syn[c] = pd.to_numeric(syn[c], errors="coerce").round().astype("Int64").astype(float)
                real[c], hold[c] = real[c].astype(float), hold[c].astype(float)
            else:
                syn[c] = syn[c].astype(str)
        meta = _meta(real, types)
        rec = dict(file=m["file"], config=m["config"], table=t, i=m["i"])
        rec["dcr_baseline"] = float(DCRBaselineProtection.compute(real, syn, {"tables": {"t": meta}}, "t"))
        rec["dcr_overfitting"] = float(DCROverfittingProtection.compute(real, syn, hold, {"tables": {"t": meta}}, "t"))
        rec["new_row_synthesis"] = float(NewRowSynthesis.compute(real, syn, meta))
        so = SinglingOutEvaluator(ori=real, syn=syn, control=hold, n_attacks=300)
        so.evaluate(mode="univariate")
        rec["anon_singling_out"] = float(so.risk().value)
        inf = InferenceEvaluator(ori=real, syn=syn, control=hold, aux_cols=[c for c in real.columns if c != col],
                                 secret=col, n_attacks=300)
        inf.evaluate()
        rec["anon_inference"] = float(inf.risk().value)
        with out.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(m["file"], "scored", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true")
    g.add_argument("--releases", action="store_true")
    g.add_argument("--metrics", action="store_true")
    a = p.parse_args()
    build() if a.build else releases() if a.releases else metrics()
