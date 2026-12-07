"""W14b: the channel audit across datasets, mechanisms and target records.

Implements docs/prereg/W14b_channel_audit_extension.md. Generalises scripts/run_channel_audit.py
(which stays as it is, so W14's committed result remains reproducible) to any dataset with one
numeric column, two categorical columns and a binary label, to `pairwise` or `independent`, and to
an outlier or a typical target. Reuses W14's `audit` and `checker_verdicts`.

    python -m scripts.run_channel_audit_ext --dataset bank --mechanism independent --target typical
    python -m scripts.run_channel_audit_ext --all          # the 12 preregistered configurations

W14c (docs/prereg/W14c_channel_audit_eps.md) reruns Adult and Bank, pairwise, both targets, at
other target epsilons. `--eps` scales every budget-tied quantity by the same rule as W14b (cap
1.05 e, profiler 0.02 e, generator e) and writes to results/channel_audit/eps/. The default 1.0
leaves W14b's preregistration, output directory, file names and output fields unchanged.

    python -m scripts.run_channel_audit_ext --eps 2 --all  # W14c's 4 configurations at eps 2
    python -m scripts.run_channel_audit_ext --sweep        # all 16 W14c configurations
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from scripts.run_channel_audit import audit, checker_verdicts
from synthproof.accounting.accountant import Accountant
from synthproof.accounting.differential import cross_check_spends
from synthproof.data.dataset import TabularDataset
from synthproof.data.datasets import load_adult, load_bank_marketing, load_diabetes130
from synthproof.data.profiler import DPDomainProfiler
from synthproof.data.schema import Schema
from synthproof.frontier.experiment import MECHANISMS
from synthproof.frontier.sheet import mechanism_events_from_spends

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14b_channel_audit_extension.md"
PREREG_EPS = ROOT / "docs" / "prereg" / "W14c_channel_audit_eps.md"
N_OUT, N_HOLDOUT, SYNTH_ROWS = 300, 1000, 300
EPS, DELTA = 1.0, 1e-2

DATASETS = {
    "adult": (load_adult, "age", ("sex", "race"), "income"),
    "bank": (load_bank_marketing, "age", ("marital", "housing"), "y"),
    "diabetes": (load_diabetes130, "num_medications", ("gender", "race"), "readmitted"),
}
CONFIGS = [
    (d, m, t) for d in DATASETS for m in ("pairwise", "independent") for t in ("outlier", "typical")
]
# W14c: the subset swept over target epsilon, and the epsilons (W14b supplies epsilon 1).
EPS_CONFIGS = [(d, "pairwise", t) for d in ("adult", "bank") for t in ("outlier", "typical")]
EPS_SWEEP = (0.5, 2.0, 4.0, 8.0)


def output_path(dataset, mech, target_kind, eps=EPS):
    """Where a configuration's result goes: W14b's layout at eps 1, W14c's otherwise."""
    if eps == EPS:
        return ROOT / "results" / "channel_audit" / "ext" / f"{dataset}_{mech}_{target_kind}.json"
    return (
        ROOT
        / "results"
        / "channel_audit"
        / "eps"
        / f"{dataset}_{mech}_{target_kind}_eps{eps:g}.json"
    )


class Cfg:
    def __init__(self, dataset):
        loader, self.num, self.cats, self.label = DATASETS[dataset]
        full = loader()
        self.cols = [self.num, *self.cats, self.label]
        self.schema = Schema(columns=[c for c in full.schema.columns if c.name in self.cols])
        spec = next(c for c in self.schema.columns if c.name == self.num)
        self.bounds = (float(spec.lower), float(spec.upper))
        self.df = full.df[self.cols].dropna().reset_index(drop=True)


def instance(cfg, target_kind):
    df, key = cfg.df, [*cfg.cats, cfg.label]
    num = pd.to_numeric(df[cfg.num])
    pick = num == (num.max() if target_kind == "outlier" else num.median())
    if not pick.any():  # a median that is not an observed value: take the nearest observed one
        pick = (num - num.median()).abs() == (num - num.median()).abs().min()
    rows = df[pick]
    combos = rows.groupby(key).size().sort_values(kind="stable", ascending=target_kind == "outlier")
    combo = combos.index[0]
    cand = rows[(rows[key] == pd.Series(combo, index=key)).all(axis=1)]
    target = cand.sort_values(key, kind="stable").iloc[[0]]
    same = (df[cfg.cols] == target[cfg.cols].iloc[0]).all(axis=1)
    pool = df[~same]
    d_out = pool.sample(n=N_OUT, random_state=7)
    holdout = pool.drop(d_out.index).sample(n=N_HOLDOUT, random_state=8)
    return (
        target,
        d_out.reset_index(drop=True),
        pd.concat([d_out, target]).reset_index(drop=True),
        holdout,
    )


def release(cfg, mech, df, seed, eps=EPS):
    acc = Accountant(budget_eps=eps * 1.05, budget_delta=DELTA)
    ds = TabularDataset(df.reset_index(drop=True), name="d", schema=cfg.schema)
    prof = DPDomainProfiler(accountant=acc, eps_budget=eps * 0.02, schema_declared=True).profile(
        ds, seed=seed
    )
    gen = MECHANISMS[mech](seed=seed)
    gen.fit(ds, prof, acc, target_eps=eps)
    return gen.generate(num_samples=SYNTH_ROWS).reset_index(drop=True), float(acc.total(DELTA)), acc


def _encode(cfg, df, levels):
    out = pd.DataFrame({cfg.num: pd.to_numeric(df[cfg.num], errors="coerce").astype(float)})
    for c in cfg.cats:
        for v in levels[c]:
            out[f"{c}={v}"] = (df[c].astype(str) == v).astype(float)
    return out


def _accuracy(cfg, train, test, levels):
    pos = levels[cfg.label][-1]
    y_tr = (train[cfg.label].astype(str) == pos).astype(int)
    if y_tr.nunique() < 2:
        return float("nan")
    clf = LogisticRegression(max_iter=1000).fit(_encode(cfg, train, levels), y_tr)
    y_te = (test[cfg.label].astype(str) == pos).astype(int)
    return float((clf.predict(_encode(cfg, test, levels)) == y_te).mean())


def _corr_error(cfg, real, synth, levels):
    def mat(df):
        x = _encode(cfg, df, levels).copy()
        x[cfg.label] = (df[cfg.label].astype(str) == levels[cfg.label][-1]).astype(float).values
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.nan_to_num(np.corrcoef(x.to_numpy(dtype=float), rowvar=False))

    a, b = mat(real), mat(synth)
    iu = np.triu_indices_from(a, k=1)
    return float(np.mean(np.abs(a[iu] - b[iu])))


def table_stats(cfg, synth, target, levels, hi):
    v = pd.to_numeric(synth[cfg.num], errors="coerce")
    t = target.iloc[0]
    near = (v - float(t[cfg.num])).abs() <= 0.05 * (cfg.bounds[1] - cfg.bounds[0])
    match = near.copy()
    for c in (*cfg.cats, cfg.label):
        match &= synth[c].astype(str) == str(t[c])
    feats = [float(match.mean()), float((v >= hi).mean())]
    for c in (*cfg.cats, cfg.label):
        feats += [float((synth[c].astype(str) == x).mean()) for x in levels[c]]
    return feats


def run_config(dataset, mech, target_kind, runs, prereg_sha, eps=EPS, keep_features=False):
    """One W14b configuration (W14c: at target epsilon `eps`). With `keep_features`, the result
    also carries the per-run channel features under `_features` (W14d re-scores them with a second
    adversary)."""
    cfg = Cfg(dataset)
    target, d_out, d_in, holdout = instance(cfg, target_kind)
    levels = {
        c: sorted(pd.concat([d_in, holdout])[c].astype(str).unique())
        for c in (*cfg.cats, cfg.label)
    }
    holdout_in = pd.concat([holdout, target]).reset_index(drop=True)
    hi = float(pd.to_numeric(d_out[cfg.num]).quantile(0.95))
    trtr = {
        "in": _accuracy(cfg, d_in, holdout, levels),
        "out": _accuracy(cfg, d_out, holdout, levels),
    }
    keys = (
        "C1",
        "C2_naive",
        "C2_mit",
        "C3_naive",
        "C3_mit",
        "C4_naive",
        "C4_mit",
        "C5",
        "C6",
        "C7",
        "C8",
    )
    ch = {k: {"in": [], "out": []} for k in keys}
    proved, last = [], {}
    t0 = time.time()
    for i in range(runs):
        for world, df, seed in (("in", d_in, i), ("out", d_out, i + 10**6)):
            synth, p, acc = release(cfg, mech, df, seed, eps=eps)
            proved.append(p)
            col = pd.to_numeric(df[cfg.num])
            ch["C1"][world].append(table_stats(cfg, synth, target, levels, hi))
            ch["C2_naive"][world].append([float(len(df))])
            ch["C2_mit"][world].append([float(N_OUT)])
            ch["C3_naive"][world].append([float(col.min()), float(col.max())])
            ch["C3_mit"][world].append(list(cfg.bounds))
            replay, _, _ = release(cfg, mech, d_in, seed, eps=eps)
            ch["C4_naive"][world].append([float(replay.equals(synth))])
            guess, _, _ = release(cfg, mech, d_in, seed + 7 * 10**6, eps=eps)
            ch["C4_mit"][world].append([float(guess.equals(synth))])
            ch["C5"][world].append([trtr[world], round(trtr[world], 3)])
            ce = _corr_error(cfg, df, synth, levels)
            ch["C6"][world].append([ce, round(ce, 3)])
            ts = _accuracy(cfg, synth, holdout, levels)
            ch["C7"][world].append([ts, round(ts, 3)])
            last[world] = (df, acc, seed)
        s_a, _, _ = release(cfg, mech, d_out, i + 2 * 10**6, eps=eps)
        s_b, _, _ = release(cfg, mech, d_out, i + 3 * 10**6, eps=eps)
        a, b = _accuracy(cfg, s_a, holdout_in, levels), _accuracy(cfg, s_b, holdout, levels)
        ch["C8"]["in"].append([a, round(a, 3)])
        ch["C8"]["out"].append([b, round(b, 3)])
    proved_eps = float(max(proved))
    results = {k: audit(v["in"], v["out"]) for k, v in ch.items()}
    for k in ("C5", "C6", "C7", "C8"):
        results[k + "_3dp"] = audit([r[1:] for r in ch[k]["in"]], [r[1:] for r in ch[k]["out"]])
    df, acc, seed = last["in"]
    base = {
        "mechanism": mech,
        "total_proved_eps": proved_eps,
        "delta": DELTA,
        "mechanism_events": mechanism_events_from_spends(acc._spends),
        "accountant_agreement": cross_check_spends(acc._spends, DELTA).to_dict(),
        "contribution_bound": 1,
    }
    naive = {
        **base,
        "num_rows": len(df),
        "seed": seed,
        "domain_source": "inferred-nonprivate",
        "evaluation": {"trtr_accuracy": 0.0, "correlation_error": 0.0, "tstr_accuracy": 0.0},
    }
    mitigated = {
        **base,
        "num_rows": N_OUT,
        "release_rows_source": "declared",
        "seed": None,
        "domain_source": "declared",
        "evaluation": {"tstr_accuracy": 0.0},
        "evaluation_privacy": "measured on the real holdout; outside epsilon",
    }
    out = {
        "preregistration": (
            "docs/prereg/W14b_channel_audit_extension.md"
            if eps == EPS
            else "docs/prereg/W14c_channel_audit_eps.md"
        ),
        "preregistration_sha256": prereg_sha,
        "dataset": dataset,
        "mechanism": mech,
        "target_kind": target_kind,
        "target": {k: str(v) for k, v in target.iloc[0].items()},
        "runs_per_world": runs,
        "target_eps": eps,
        "delta": DELTA,
        "proved_eps": proved_eps,
        "trtr_accuracy": trtr,
        "channels": results,
        "checker": {"naive": checker_verdicts(naive), "mitigated": checker_verdicts(mitigated)},
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    if keep_features:
        out["_features"] = ch
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", choices=sorted(DATASETS))
    ap.add_argument("--mechanism", choices=("pairwise", "independent"))
    ap.add_argument("--target", choices=("outlier", "typical"))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--runs", type=int, default=1000)
    ap.add_argument("--eps", type=float, default=EPS, help="target epsilon (W14c); default 1")
    ap.add_argument("--sweep", action="store_true", help="all 16 W14c configurations")
    args = ap.parse_args()
    if args.sweep:
        todo = [(*c, e) for e in EPS_SWEEP for c in EPS_CONFIGS]
    elif args.all:
        todo = [(*c, args.eps) for c in (CONFIGS if args.eps == EPS else EPS_CONFIGS)]
    else:
        todo = [(args.dataset, args.mechanism, args.target, args.eps)]
    for dataset, mech, kind, eps in todo:
        prereg_sha = hashlib.sha256((PREREG if eps == EPS else PREREG_EPS).read_bytes()).hexdigest()
        path = output_path(dataset, mech, kind, eps)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():  # resumable: a finished configuration is never re-run
            print(f"skip {path.name}", flush=True)
            continue
        res = run_config(dataset, mech, kind, args.runs, prereg_sha, eps=eps)
        path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        summary = {k: round(v["eps_emp"], 2) for k, v in res["channels"].items() if "_3dp" not in k}
        print(
            f"wrote {path.name} ({res['elapsed_seconds']}s) "
            f"proved {res['proved_eps']:.3f} {summary}",
            flush=True,
        )


if __name__ == "__main__":
    main()
