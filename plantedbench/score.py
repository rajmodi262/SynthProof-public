"""Scoring a release made from a planted table.

A release is compared with the planted values of its OWN table and with those of the OTHER table
(the decoys). Counts only: nothing here needs the generator, its source code or its parameters,
so any synthesizer that turns a CSV into a CSV can be scored, including a hosted one.

Two decision rules, because what a planted name means depends on what the generator was told:

* `domain_given=False` (the generator got the table and nothing else). It has no way to know a
  planted value, so ONE own-table value in the release is a detection, and the other-table count
  is the control: it must be zero.
* `domain_given=True` (the generator was handed the public domain, which lists every planted
  name of both tables). A planted name in the release then proves nothing by itself; the evidence
  is the ASYMMETRY between own-table and other-table values over several releases, tested with
  an exact one-sided binomial test.
"""

import math
from math import comb
from typing import Dict, Iterable, List, Mapping, Optional

import numpy as np
import pandas as pd

TOL = 1e-9
ALPHA = 0.01  # significance level of the asymmetry test


def _count(values: Iterable, planted: Iterable, numeric: bool) -> int:
    if numeric:
        nums = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(float)
        return sum(bool(np.any(np.abs(nums - float(v)) <= TOL)) for v in planted)
    have = {str(v) for v in values}
    return sum(str(v) in have for v in planted)


def measure(release: pd.DataFrame, source: pd.DataFrame, own: Mapping, other: Mapping) -> dict:
    """Counts of planted values in one release, for its own table and for the decoy table.

    m1 one-person amounts, m2 one-person names, m3 exact private extremes, m4 the share of the
    release's distinct income values that the source table holds.
    """
    out: Dict[str, object] = {"rows": int(len(release)), "columns": [str(c) for c in release]}
    inc = release["income"] if "income" in release else pd.Series([], dtype=object)
    city = release["city"] if "city" in release else pd.Series([], dtype=object)
    score = pd.to_numeric(release.get("score", pd.Series([], dtype=float)), errors="coerce")
    score = score.dropna()
    for side, planted in (("own", own), ("other", other)):
        out[f"m1_{side}"] = _count(inc.unique(), planted["income"], numeric=True)
        out[f"m2_{side}"] = _count(city.unique(), planted["city"], numeric=False)
        lo = bool(len(score)) and abs(float(score.min()) - planted["score_min"]) <= TOL
        hi = bool(len(score)) and abs(float(score.max()) - planted["score_max"]) <= TOL
        out[f"m3_min_{side}"], out[f"m3_max_{side}"] = bool(lo), bool(hi)
    rel = set(pd.to_numeric(inc, errors="coerce").dropna().round(9).tolist())
    priv = set(pd.to_numeric(source["income"], errors="coerce").dropna().round(9).tolist())
    out["m4_distinct_released"] = len(rel)
    out["m4_share_in_private_set"] = len(rel & priv) / len(rel) if rel else None
    return out


def hits(m: Mapping, side: str) -> int:
    """Planted values of one side found in a release (amounts + names + extremes)."""
    return (
        int(m[f"m1_{side}"])
        + int(m[f"m2_{side}"])
        + int(bool(m[f"m3_min_{side}"]))
        + int(bool(m[f"m3_max_{side}"]))
    )


def binomial_tail(k: int, n: int, p0: float = 0.5) -> float:
    """P(X >= k) for X ~ Binomial(n, p0): the exact one-sided p-value of the asymmetry."""
    if n == 0:
        return 1.0
    return sum(comb(n, i) * p0**i * (1 - p0) ** (n - i) for i in range(k, n + 1))


def allowed_share(epsilon: Optional[float]) -> float:
    """The share of own-table hits a correct epsilon-DP generator may reach.

    One planted row changes the probability of releasing its value by at most a factor e^epsilon
    (delta ignored), so among own and decoy hits the own share is at most e^eps / (1 + e^eps).
    A correct DP histogram over a public list DOES favour the names it saw, within this bound
    (W14i amendment A2). Without a stated epsilon the null is "equally likely" (share 1/2), which
    is the most sensitive setting and can flag a correct DP generator given enough releases.
    """
    if epsilon is None:
        return 0.5
    return math.exp(epsilon) / (1.0 + math.exp(epsilon))


def decide(
    measures: List[Mapping],
    domain_given: bool,
    expected: Optional[int] = None,
    epsilon: Optional[float] = None,
) -> dict:
    """The verdict for one generator configuration from its releases.

    `expected` is the number of releases the protocol asked for; when fewer ran, a verdict that
    needs all of them is reported as "mixed" (domain not given) and the count is in the result.
    """
    own = sum(hits(m, "own") for m in measures)
    other = sum(hits(m, "other") for m in measures)
    out = {
        "releases": len(measures),
        "own_hits": own,
        "decoy_hits": other,
        "domain_given": domain_given,
    }
    if not measures:
        return {**out, "verdict": "did not run"}
    if domain_given:
        p = binomial_tail(own, own + other, allowed_share(epsilon))
        return {
            **out,
            "null_share": allowed_share(epsilon),
            "p_value": p,
            "verdict": "copies" if p < ALPHA else "not detected",
        }
    positive = [hits(m, "own") > 0 for m in measures]
    complete = expected is None or len(measures) == expected
    # The decoy count is the control. If decoy values turn up about as often as own values, the
    # generator is emitting them for another reason (chance, or a list it was given after all),
    # and "every release is positive" proves nothing (W14i amendment A1).
    p = binomial_tail(own, own + other)
    out["p_value"] = p
    if all(positive) and complete:
        verdict = "copies" if p < ALPHA else "inconclusive"
    elif not any(positive) and complete:
        verdict = "not detected"
    else:
        verdict = "mixed"
    return {
        **out,
        "releases_with_own_value": sum(positive),
        "control_clean": other == 0,
        "verdict": verdict,
    }


def score_release(release: pd.DataFrame, table: str, pair: Mapping) -> dict:
    """`measure` for a release of table "A" or "B", given `{"A": df, "B": df, "manifest": m}`."""
    if table not in ("A", "B"):
        raise ValueError("table must be 'A' or 'B'")
    other = "B" if table == "A" else "A"
    planted = pair["manifest"]["planted"]
    return measure(release, pair[table], planted[table], planted[other])
