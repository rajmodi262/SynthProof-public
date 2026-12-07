"""A certified, output-only lower bound on epsilon from planted canaries (W14l).

One-run auditing (Steinke, Nasr & Jagielski 2023): plant m canaries, include each independently
with probability 1/2, run the mechanism once, and guess for each canary whether it was included.
If the mechanism is (epsilon, delta)-DP, the number of correct guesses among r guesses fixed in
advance is dominated by Binomial(r, e^epsilon / (1 + e^epsilon)), up to a delta term charged here by
a union bound. A count of correct guesses too large for that binomial rules epsilon out.

The channel this exploits: when a generator reads a category list from its input, a value whose
only holder is absent cannot appear in the release. So "guess *included* when the value appears,
otherwise abstain" is almost never wrong, and the bound approaches the instrument's ceiling.

Validity rests on three choices, each enforced below or by the caller:

* **Fresh canaries per run.** A canary reused in R runs is protected by R*epsilon, not epsilon, so
  pooling would overstate the bound. `make_canaries` draws values that no earlier run has used.
* **A fixed number of guesses.** The guess count must not depend on the output. `guess` always
  makes exactly k guesses: if fewer canaries appear, each missing guess counts as incorrect.
* **Inclusion at random with probability 1/2,** independent per canary, recorded so the audit can be
  re-scored.

This module needs numpy and pandas only. `epsilon_lower_bound` uses an exact binomial
tail summed in log space; tests check it against the project's scipy-based
implementation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set

import numpy as np
import pandas as pd

DEFAULT_ALPHA = 0.05


def binomial_tail(k: int, n: int, p: float) -> float:
    """P(X >= k) for X ~ Binomial(n, p), exact, summed in log space.

    The plain sum of comb(n, i) * p**i * (1-p)**(n-i) overflows a float once n reaches the
    thousands (found scoring W14m at 2,000 guesses); log-gamma terms do not.
    """
    if k <= 0:
        return 1.0
    if k > n or p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0
    log_p, log_q = math.log(p), math.log1p(-p)
    terms = [
        math.lgamma(n + 1)
        - math.lgamma(i + 1)
        - math.lgamma(n - i + 1)
        + i * log_p
        + (n - i) * log_q
        for i in range(k, n + 1)
    ]
    top = max(terms)
    return min(1.0, math.exp(top) * sum(math.exp(t - top) for t in terms))


def p_correct(epsilon: float) -> float:
    """The most an epsilon-DP mechanism lets one guess succeed: e^eps / (1 + e^eps)."""
    return math.exp(epsilon) / (1.0 + math.exp(epsilon))


def epsilon_lower_bound(
    correct: int,
    guesses: int,
    alpha: float = DEFAULT_ALPHA,
    delta: float = 0.0,
    max_eps: float = 30.0,
) -> float:
    """The largest epsilon ruled out, at confidence 1 - alpha, by `correct` of `guesses`.

    Returns 0.0 when nothing is ruled out, which is an answer and not a failure. The delta term is
    charged by a union bound over the guesses; if it consumes alpha, nothing can be certified.
    """
    if guesses <= 0 or correct <= 0:
        return 0.0
    correct = min(int(correct), int(guesses))
    alpha_eff = alpha - guesses * delta
    if alpha_eff <= 0:
        return 0.0

    def rejects(eps: float) -> bool:
        return binomial_tail(correct, guesses, p_correct(eps)) <= alpha_eff

    if not rejects(0.0):
        return 0.0
    if rejects(max_eps):
        return max_eps
    lo, hi = 0.0, max_eps
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if rejects(mid):
            lo = mid
        else:
            hi = mid
    return lo


def ceiling(guesses: int, alpha: float = DEFAULT_ALPHA, delta: float = 0.0) -> float:
    """The most `guesses` guesses can ever certify: every one of them correct."""
    return epsilon_lower_bound(guesses, guesses, alpha=alpha, delta=delta)


@dataclass
class CanarySet:
    """One run's canaries: their values, rows, and which were included."""

    run: int
    column: List[str]  # the column each canary's value sits in
    values: List[Any]  # an int for an amount canary, a str for a name canary
    rows: pd.DataFrame  # one row per canary, in canary order
    included: np.ndarray  # bool, one per canary
    kinds: List[str] = field(default_factory=list)  # "amount" or "name"

    def __len__(self) -> int:
        return len(self.values)

    def input_table(self, base: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
        """The base table plus the included canary rows, rows shuffled."""
        table = pd.concat([base, self.rows.loc[self.included]], ignore_index=True)
        return table.iloc[rng.permutation(len(table))].reset_index(drop=True)


def _present_amounts(values: Iterable) -> Set[Any]:
    numbers = pd.to_numeric(pd.Series(list(values), dtype="object"), errors="coerce").dropna()
    return set(numbers.astype(float))


def make_canaries(
    run: int,
    base: pd.DataFrame,
    rng: np.random.Generator,
    taken: Set[Any],
    amount_col: Optional[str] = "income",
    name_col: Optional[str] = "city",
    n_amounts: int = 50,
    n_names: int = 30,
    amount_range: tuple = (1_000, 250_000),
    inclusion_prob: float = 0.5,
) -> CanarySet:
    """Fresh canaries for one run, none of them used before (`taken` is updated in place).

    An amount canary is an integer that occurs nowhere in `base` and is never a multiple of 100 (the
    base table's common amounts are). A name canary is a string no other run uses. Every other
    column of a canary row is copied from a base row drawn at random.
    """
    if not 0.0 < inclusion_prob < 1.0:
        raise ValueError("inclusion_prob must be strictly between 0 and 1")
    columns: List[str] = []
    values: List[Any] = []
    kinds: List[str] = []
    if n_amounts:
        if amount_col is None:
            raise ValueError("amount canaries need amount_col")
        existing = _present_amounts(base[amount_col])
        lo, hi = amount_range
        chosen: List[int] = []
        while len(chosen) < n_amounts:
            v = int(rng.integers(lo, hi))
            if v % 100 == 0 or float(v) in existing or v in taken or v in chosen:
                continue
            chosen.append(v)
        columns += [amount_col] * n_amounts
        values += chosen
        kinds += ["amount"] * n_amounts
    if n_names:
        if name_col is None:
            raise ValueError("name canaries need name_col")
        names = [f"Canary_r{run:02d}_{i:02d}" for i in range(n_names)]
        clash = set(names) & (taken | set(base[name_col].astype(str)))
        if clash:
            raise ValueError(f"name canaries already in use: {sorted(clash)[:3]}")
        columns += [name_col] * n_names
        values += names
        kinds += ["name"] * n_names
    donors = base.iloc[rng.integers(0, len(base), size=len(values))].reset_index(drop=True)
    rows = donors.astype(object).copy()
    for i, (col, val) in enumerate(zip(columns, values, strict=True)):
        rows.at[i, col] = val
    included = rng.random(len(values)) < inclusion_prob
    taken.update(values)
    return CanarySet(run, columns, values, rows, included, kinds)


def appearances(release: pd.DataFrame, canaries: CanarySet) -> np.ndarray:
    """For each canary, whether its value appears in the release (amounts compared as numbers)."""
    present: Dict[str, Set[Any]] = {}
    out = np.zeros(len(canaries), dtype=bool)
    for i, (col, val, kind) in enumerate(
        zip(canaries.column, canaries.values, canaries.kinds, strict=True)
    ):
        if col not in release.columns:
            continue
        if col not in present:
            present[col] = (
                _present_amounts(release[col])
                if kind == "amount"
                else set(release[col].astype(str))
            )
        out[i] = (float(val) if kind == "amount" else str(val)) in present[col]
    return out


def guess(release: pd.DataFrame, canaries: CanarySet, k: int) -> dict:
    """Exactly k guesses: "included" for the k lowest-index canaries that appear.

    If fewer than k appear, the missing guesses count as incorrect, so the guess count never
    depends on the output. Also reports how often excluded canaries appeared: the false-positive
    channel the bound relies on being (nearly) closed.
    """
    if k <= 0:
        raise ValueError("k must be positive")
    seen = appearances(release, canaries)
    appeared = np.flatnonzero(seen)
    guessed = appeared[:k]
    return {
        "run": canaries.run,
        "k": int(k),
        "included": int(canaries.included.sum()),
        "appeared": int(len(appeared)),
        "appeared_included": int(canaries.included[appeared].sum()),
        "appeared_excluded": int((~canaries.included[appeared]).sum()),
        "guessed": int(len(guessed)),
        "correct": int(canaries.included[guessed].sum()),
    }


def pooled_bound(per_run: List[dict], alpha: float = DEFAULT_ALPHA, delta: float = 0.0) -> dict:
    """Pool runs with disjoint canaries (parallel composition) into one certified bound.

    A run that failed contributes its k guesses as incorrect: pass {"k": k, "correct": 0}.
    """
    r = sum(int(x["k"]) for x in per_run)
    correct = sum(int(x["correct"]) for x in per_run)
    return {
        "runs": len(per_run),
        "guesses": r,
        "correct": correct,
        "alpha": alpha,
        "delta": delta,
        "epsilon_lower_bound": epsilon_lower_bound(correct, r, alpha=alpha, delta=delta),
        "ceiling": ceiling(r, alpha=alpha, delta=delta),
        "appeared_excluded": sum(int(x.get("appeared_excluded", 0)) for x in per_run),
    }
