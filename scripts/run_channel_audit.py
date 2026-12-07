"""W14: audit every channel a DP release publishes, one at a time, and check the static checker.

Implements docs/prereg/W14_channel_audit.md. For one outlier target record, each published channel
(the synthetic table, the row count, the column bounds, the seed, and four utility scores) is fed
on its own to the W9 GDP estimator, in a naive release and in a mitigated one. Each channel's
audited epsilon lower bound is then set beside the verdict `audit_sheet` gives on the sheet that
release would publish.

    python -m scripts.run_channel_audit --runs 2000
"""

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from synthproof.accounting.accountant import Accountant
from synthproof.accounting.differential import cross_check_spends
from synthproof.audit.boundary import audit_sheet
from synthproof.audit.gdp import eps_for_mu, max_provable_mu, mu_lower_bound_heldout
from synthproof.data.dataset import TabularDataset
from synthproof.data.datasets import load_adult
from synthproof.data.profiler import DPDomainProfiler
from synthproof.data.schema import Schema
from synthproof.frontier.sheet import mechanism_events_from_spends
from synthproof.generators.pairwise import PairwiseMarginalGenerator

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14_channel_audit.md"
COLS = ["age", "sex", "race", "income"]
N_OUT, N_HOLDOUT, SYNTH_ROWS = 300, 1000, 300
EPS, DELTA, ALPHA = 1.0, 1e-2, 0.05
DECLARED_BOUNDS = (15.0, 100.0)


# ------------------------------------------------------------------------- the instance


def instance():
    full = load_adult()
    schema = Schema(columns=[c for c in full.schema.columns if c.name in COLS])
    df = full.df[COLS].reset_index(drop=True)
    old = df[df["age"] == 90]
    combos = old.groupby(["race", "sex", "income"]).size().sort_values(kind="stable")
    rarest = combos.index[0]
    cand = old[
        (old["race"] == rarest[0]) & (old["sex"] == rarest[1]) & (old["income"] == rarest[2])
    ]
    target = cand.sort_values(["race", "sex", "income"], kind="stable").iloc[[0]]
    same = (df[COLS] == target[COLS].iloc[0]).all(axis=1)
    pool = df[~same]
    d_out = pool.sample(n=N_OUT, random_state=7)
    holdout = pool.drop(d_out.index).sample(n=N_HOLDOUT, random_state=8)
    d_in = pd.concat([d_out, target])
    return schema, target, d_out.reset_index(drop=True), d_in.reset_index(drop=True), holdout


def _ds(df, schema, name):
    return TabularDataset(df.reset_index(drop=True), name=name, schema=schema)


def release(df, schema, seed):
    """One DP release of `df`. Returns (synthetic table, proved epsilon, accountant)."""
    acc = Accountant(budget_eps=EPS * 1.05, budget_delta=DELTA)
    ds = _ds(df, schema, "d")
    prof = DPDomainProfiler(accountant=acc, eps_budget=EPS * 0.02, schema_declared=True).profile(
        ds, seed=seed
    )
    gen = PairwiseMarginalGenerator(seed=seed)
    gen.fit(ds, prof, acc, target_eps=EPS)
    return gen.generate(num_samples=SYNTH_ROWS).reset_index(drop=True), float(acc.total(DELTA)), acc


# ------------------------------------------------------------------------- channel values


def _encode(df, levels):
    out = pd.DataFrame({"age": pd.to_numeric(df["age"], errors="coerce").astype(float)})
    for c in ("sex", "race"):
        for v in levels[c]:
            out[f"{c}={v}"] = (df[c].astype(str) == v).astype(float)
    return out


def _accuracy(train, test, levels):
    y_tr = (train["income"].astype(str) == levels["income"][-1]).astype(int)
    if y_tr.nunique() < 2:
        return float("nan")
    clf = LogisticRegression(max_iter=1000).fit(_encode(train, levels), y_tr)
    y_te = (test["income"].astype(str) == levels["income"][-1]).astype(int)
    return float((clf.predict(_encode(test, levels)) == y_te).mean())


def _corr_error(real, synth, levels):
    def mat(df):
        x = _encode(df, levels).copy()
        x["income"] = (df["income"].astype(str) == levels["income"][-1]).astype(float).values
        c = np.corrcoef(x.to_numpy(dtype=float), rowvar=False)
        return np.nan_to_num(c)

    a, b = mat(real), mat(synth)
    iu = np.triu_indices_from(a, k=1)
    return float(np.mean(np.abs(a[iu] - b[iu])))


def table_stats(synth, target, levels):
    age = pd.to_numeric(synth["age"], errors="coerce")
    t = target.iloc[0]
    match = (
        (age >= 85)
        & (synth["race"].astype(str) == str(t["race"]))
        & (synth["sex"].astype(str) == str(t["sex"]))
        & (synth["income"].astype(str) == str(t["income"]))
    )
    feats = [float((age >= 85).mean()), float(match.mean())]
    for c in ("sex", "race", "income"):
        feats += [float((synth[c].astype(str) == v).mean()) for v in levels[c]]
    return feats


# ------------------------------------------------------------------------- the audit


def audit(x_in, x_out):
    x_in, x_out = np.asarray(x_in, float), np.asarray(x_out, float)
    x_in, x_out = np.nan_to_num(x_in, nan=-1.0), np.nan_to_num(x_out, nan=-1.0)
    half = len(x_in) // 2
    if np.allclose(np.vstack([x_in, x_out]), np.vstack([x_in, x_out])[0]):
        s_in, s_out = np.zeros(len(x_in) - half), np.zeros(len(x_out) - half)
    else:
        clf = GradientBoostingClassifier(random_state=0, n_estimators=60, max_depth=2)
        clf.fit(np.vstack([x_in[:half], x_out[:half]]), np.r_[np.ones(half), np.zeros(half)])
        s_in = clf.predict_proba(x_in[half:])[:, 1]
        s_out = clf.predict_proba(x_out[half:])[:, 1]
    res = mu_lower_bound_heldout(s_in, s_out, alpha=ALPHA)
    ceiling = max_provable_mu(res.n_positive, res.n_negative, ALPHA)
    return {
        "mu_emp": res.mu_emp,
        "eps_emp": eps_for_mu(res.mu_emp, DELTA),
        "eps_ceiling": eps_for_mu(ceiling, DELTA),
        "bounded_per_world": res.n_positive,
        "fpr": res.fpr,
        "fnr": res.fnr,
    }


CHECK_FOR = {"C1": "RB5", "C2": "RB2", "C3": "RB6", "C4": "RB1"}


def checker_verdicts(sheet):
    """Per channel: does the checker say this channel is published outside epsilon?"""
    findings = audit_sheet(sheet).findings
    out = {}
    for ch in ("C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8"):
        code = CHECK_FOR.get(ch, "RB4")
        fs = [f for f in findings if f.code == code]
        outside = any(f.severity in ("leak", "unverifiable") for f in fs) or (
            code == "RB4" and any(f.severity == "note" for f in fs)
        )
        out[ch] = {"outside": outside, "findings": [f"{f.code} {f.severity}" for f in fs]}
    return out


def run(runs, keep_features=False):
    """The W14 audit at `runs` runs per world. With `keep_features`, the result also carries the
    per-run channel features under `_features` (W14d re-scores them with a second adversary)."""
    prereg_sha = hashlib.sha256(PREREG.read_bytes()).hexdigest()

    schema, target, d_out, d_in, holdout = instance()
    levels = {
        c: sorted(pd.concat([d_in, holdout])[c].astype(str).unique())
        for c in ("sex", "race", "income")
    }
    holdout_in = pd.concat([holdout, target]).reset_index(drop=True)
    trtr = {"in": _accuracy(d_in, holdout, levels), "out": _accuracy(d_out, holdout, levels)}

    chans = {
        k: {"in": [], "out": []}
        for k in (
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
    }
    proved, last = [], {}
    t0 = time.time()
    for i in range(runs):
        for world, df, seed in (("in", d_in, i), ("out", d_out, i + 10**6)):
            synth, p, acc = release(df, schema, seed)
            proved.append(p)
            age = pd.to_numeric(df["age"])
            chans["C1"][world].append(table_stats(synth, target, levels))
            chans["C2_naive"][world].append([float(len(df))])
            chans["C2_mit"][world].append([float(N_OUT)])
            chans["C3_naive"][world].append([float(age.min()), float(age.max())])
            chans["C3_mit"][world].append(list(DECLARED_BOUNDS))
            # Seed published: replay the generator on D_in with the release's own seed.
            replay, _, _ = release(d_in, schema, seed)
            chans["C4_naive"][world].append([float(replay.equals(synth))])
            # Seed withheld: the adversary can only replay with a seed of its own choosing.
            guess, _, _ = release(d_in, schema, seed + 7 * 10**6)
            chans["C4_mit"][world].append([float(guess.equals(synth))])
            chans["C5"][world].append([trtr[world], round(trtr[world], 3)])
            ce = _corr_error(df, synth, levels)
            chans["C6"][world].append([ce, round(ce, 3)])
            ts = _accuracy(synth, holdout, levels)
            chans["C7"][world].append([ts, round(ts, 3)])
            last[world] = (df, synth, acc, seed)
        # C8: the target in the HOLDOUT; training data is D_out in both worlds.
        s_a, _, _ = release(d_out, schema, i + 2 * 10**6)
        s_b, _, _ = release(d_out, schema, i + 3 * 10**6)
        a, b = _accuracy(s_a, holdout_in, levels), _accuracy(s_b, holdout, levels)
        chans["C8"]["in"].append([a, round(a, 3)])
        chans["C8"]["out"].append([b, round(b, 3)])
        if (i + 1) % max(1, runs // 10) == 0:
            print(f"  {i + 1}/{runs} runs  ({time.time() - t0:.0f}s)", flush=True)

    proved_eps = float(max(proved))
    results = {k: audit(v["in"], v["out"]) for k, v in chans.items()}
    for k in ("C5", "C6", "C7", "C8"):  # rounded-to-3-decimals variant of each utility score
        results[k + "_3dp"] = audit(
            [r[1:] for r in chans[k]["in"]], [r[1:] for r in chans[k]["out"]]
        )

    df, synth, acc, seed = last["in"]
    events = mechanism_events_from_spends(acc._spends)
    agreement = cross_check_spends(acc._spends, DELTA).to_dict()
    base = {
        "mechanism": "pairwise",
        "total_proved_eps": proved_eps,
        "delta": DELTA,
        "mechanism_events": events,
        "accountant_agreement": agreement,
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
        "preregistration": "docs/prereg/W14_channel_audit.md",
        "preregistration_sha256": prereg_sha,
        "runs_per_world": runs,
        "target": {k: str(v) for k, v in target.iloc[0].items()},
        "n_out": N_OUT,
        "n_holdout": N_HOLDOUT,
        "target_eps": EPS,
        "delta": DELTA,
        "alpha": ALPHA,
        "proved_eps": proved_eps,
        "trtr_accuracy": trtr,
        "channels": results,
        "checker": {"naive": checker_verdicts(naive), "mitigated": checker_verdicts(mitigated)},
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    if keep_features:
        out["_features"] = chans
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--out", default="results/channel_audit/channel_audit.json")
    args = ap.parse_args()
    out = run(args.runs)
    proved_eps, results = out["proved_eps"], out["channels"]
    path = ROOT / args.out
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    for k, r in results.items():
        print(f"{k:12s} audited eps {r['eps_emp']:.3f}  ceiling {r['eps_ceiling']:.2f}")
    print(f"proved eps {proved_eps:.4f}; wrote {args.out}")


if __name__ == "__main__":
    main()
