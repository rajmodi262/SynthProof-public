"""Certify a delta violation from published releases alone (no generator access, no re-running).

Setting: a generator reads a column's category list from its private input. For a record j whose
value v_j is unique in the input (a one-person value), removing j removes v_j from the list, so
v_j cannot appear: P[v_j appears | D - j] = 0. (eps, delta)-DP for the pair (D, D - j) then gives
P[v_j appears | D] <= delta. Summing over the S one-person values, the number M that appear in
one release has E[M] <= S * delta, with no assumption on how appearances depend on each other.
  One release (Markov):       P[M >= m] <= S delta / m   =>  delta >= alpha * m / S.
  R independent releases of the same configuration, shares f_r = M_r / S in [0, 1] with
  E[f_r] <= delta (Hoeffding):  delta >= mean(f) - sqrt(ln(1/alpha) / (2R)).
Both hold at confidence 1 - alpha. The structural premise (domain read from the data) must be
established from the library's code, not from the releases.
"""

from __future__ import annotations

import math
from typing import Iterable


def markov_lb(m: int, s: int, alpha: float) -> float:
    """Lower bound on delta from one release with m of s one-person values present."""
    if s <= 0 or not 0 <= m <= s:
        raise ValueError("need 0 <= m <= s and s > 0")
    return alpha * m / s


def hoeffding_lb(shares: Iterable[float], alpha: float) -> float:
    """Lower bound on delta from independent releases' shares m_r / s_r."""
    f = list(shares)
    if not f or any(not 0.0 <= x <= 1.0 for x in f):
        raise ValueError("need at least one share in [0, 1]")
    return max(0.0, sum(f) / len(f) - math.sqrt(math.log(1 / alpha) / (2 * len(f))))


def certify(releases: list, alpha: float = 0.05) -> dict:
    """releases: [(m, s), ...] from independent runs of ONE configuration on ONE input.
    Returns the larger of the two bounds, each at alpha/2 (Bonferroni)."""
    mk = max(markov_lb(m, s, alpha / 2) for m, s in releases)
    hf = hoeffding_lb([m / s for m, s in releases], alpha / 2)
    return dict(releases=len(releases), markov=mk, hoeffding=hf, delta_lb=max(mk, hf))
