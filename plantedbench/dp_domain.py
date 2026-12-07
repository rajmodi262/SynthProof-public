"""A category list that is (eps, delta)-differentially private, for columns with no public list.

The thresholded Laplace histogram (Korolova et al., WWW 2009; Gopi et al., ICML 2020): add
Laplace(1/eps) noise to each observed category's count and keep it only if the noisy count
reaches tau = 1 + ln(1/(2 delta)) / eps. Under add/remove neighbours one record changes one count
by 1 (eps-DP part); a category only that record holds has count 1 and is kept with probability
exactly 1/2 exp(-eps (tau - 1)) = delta (the delta part). Values whose category is dropped are
recoded to OTHER, a public token, so the generator never sees them.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

OTHER = "__other__"


def threshold(eps: float, delta: float) -> float:
    if not (eps > 0 and 0 < delta < 0.5):
        raise ValueError("need eps > 0 and 0 < delta < 1/2")
    return 1.0 + math.log(1.0 / (2.0 * delta)) / eps


def pass_probability(count: int, eps: float, delta: float) -> float:
    """Pr[count + Laplace(1/eps) >= tau], the chance a category with this count is kept."""
    gap = threshold(eps, delta) - count
    return 0.5 * math.exp(-eps * gap) if gap >= 0 else 1.0 - 0.5 * math.exp(eps * gap)


def dp_categories(values: pd.Series, eps: float, delta: float, rng: np.random.Generator) -> list:
    counts = values.astype(str).value_counts()
    noisy = counts.to_numpy(float) + rng.laplace(0.0, 1.0 / eps, len(counts))
    return sorted(counts.index[noisy >= threshold(eps, delta)].tolist())


def dp_domain(df: pd.DataFrame, column: str, eps: float, delta: float,
              rng: np.random.Generator) -> tuple[pd.DataFrame, list]:
    """Return (table with dropped categories recoded to OTHER, the declared list incl. OTHER)."""
    kept = dp_categories(df[column], eps, delta, rng)
    out = df.copy()
    col = out[column].astype(str)
    out[column] = col.where(col.isin(kept), OTHER)
    return out, kept + [OTHER]
