"""Witness audits: certify a lower bound on delta for ANY parameter a generator reads from its input.

A generator that takes a category list, a numeric range or its release size from the data can
emit, when a record x is present, something that is impossible when x is absent. For such an
event E, (eps, delta)-DP forces P[E | x in] <= e^eps P[E | x out] + delta. One canary per run,
included with probability 1/2, turns that into a bound from the generator's output alone:
    delta >= L1 - e^eps * U0     (Clopper-Pearson, alpha/2 each side; joint confidence 1 - alpha)
Three events, one per channel:
    category  the canary's new token appears in the categorical column
    range     a released value exceeds the base table's maximum in the numeric column
    rows      the release has exactly one row more than the base table
Black box: the generator is any command that turns an input CSV into a release CSV.
"""

from __future__ import annotations

import math
import shlex
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from plantedbench.audit import DEFAULT_ALPHA, binomial_tail

CHANNELS = ("category", "range", "rows")


def _solve(f, lo: float = 0.0, hi: float = 1.0) -> float:
    """Root of a function that is increasing on [lo, hi], by bisection (60 steps ~ 1e-18)."""
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def cp_lower(x: int, n: int, a: float) -> float:
    """One-sided Clopper-Pearson lower bound: P[Bin(n, p) >= x] = a."""
    return 0.0 if x == 0 else _solve(lambda p: binomial_tail(x, n, p) - a)


def cp_upper(x: int, n: int, a: float) -> float:
    """One-sided Clopper-Pearson upper bound: P[Bin(n, p) <= x] = a."""
    return 1.0 if x >= n else _solve(lambda p: binomial_tail(x + 1, n, p) - (1.0 - a))


def canary(base: pd.DataFrame, run: int, seed: int, cat_col, num_col) -> dict:
    """A real row with a new category token and a value above the column maximum."""
    rng = np.random.default_rng(seed + run)
    row = base.iloc[[int(rng.integers(len(base)))]].copy()
    out = dict(included=bool(rng.random() < 0.5), row=row)
    if cat_col:
        out["token"] = f"wit_{run}_{int(rng.integers(16 ** 8)):08x}"
        row[cat_col] = out["token"]
    if num_col:
        out["max"] = float(pd.to_numeric(base[num_col]).max())
        row[num_col] = math.ceil(1.5 * abs(out["max"])) + 1 + int(rng.integers(1000))
    return out


def events(release: pd.DataFrame, c: dict, base_rows: int, cat_col, num_col) -> dict:
    e = {"rows": len(release) == base_rows + 1}
    if cat_col:
        e["category"] = cat_col in release and bool((release[cat_col].astype(str) == c["token"]).any())
    if num_col:
        e["range"] = num_col in release and bool(
            (pd.to_numeric(release[num_col], errors="coerce") > c["max"]).any())
    return e


def certify(records: list, epsilon: float, alpha: float = DEFAULT_ALPHA) -> dict:
    """records: dicts with 'included', 'failed' and one boolean per channel.
    A failed run counts as no event when included (exact) and as an event when excluded
    (conservative)."""
    out = {}
    for ch in CHANNELS:
        rs = [r for r in records if r["failed"] or ch in r]
        if not rs:
            continue
        hit = [(not r["included"]) if r["failed"] else r[ch] for r in rs]
        n1 = sum(r["included"] for r in rs)
        x1 = sum(h for h, r in zip(hit, rs) if r["included"])
        n0, x0 = len(rs) - n1, sum(h for h, r in zip(hit, rs) if not r["included"])
        if not (n1 and n0):
            continue
        l1, u0 = cp_lower(x1, n1, alpha / 2), cp_upper(x0, n0, alpha / 2)
        out[ch] = dict(n1=n1, x1=x1, n0=n0, x0=x0, L1=l1, U0=u0,
                       delta_lb=max(0.0, l1 - math.exp(epsilon) * u0))
    return out


def run(base: pd.DataFrame, cmd: str, runs: int, seed: int, cat_col=None, num_col=None) -> list:
    """Run the generator once per canary. `cmd` holds {input} and {output} placeholders."""
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(runs):
            c = canary(base, i, seed, cat_col, num_col)
            df = pd.concat([base, c["row"]], ignore_index=True) if c["included"] else base
            src, dst = Path(tmp) / f"in_{i}.csv", Path(tmp) / f"out_{i}.csv"
            df.sample(frac=1.0, random_state=seed + i).to_csv(src, index=False)
            # posix=False keeps Windows backslashes; strip the quotes it leaves on quoted paths
            argv = [a.strip('"').format(input=src, output=dst) for a in shlex.split(cmd, posix=False)]
            rec = dict(run=i, included=c["included"], failed=True)
            try:
                if subprocess.run(argv, capture_output=True, timeout=1800).returncode == 0:
                    rec.update(failed=False, **events(pd.read_csv(dst), c, len(base), cat_col, num_col))
            except (subprocess.TimeoutExpired, OSError, pd.errors.ParserError, FileNotFoundError):
                pass
            records.append(rec)
    return records
