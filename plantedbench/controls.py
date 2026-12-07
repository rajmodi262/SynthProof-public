"""Reference generators with a KNOWN answer, to check that the benchmark itself works.

A test that flags everything, or nothing, is worthless; these four generators say which it is.

* `public_uniform`        reads nothing from the table: every value comes from the public domain.
* `dp_histogram_public`   a correct DP release: one Laplace histogram per column over PUBLIC bins.
* `domain_from_data`      the fault under test, isolated: it reads each column's value list from
                          the private table and samples it uniformly (no record is copied).
* `copy_fraction`         copies a fraction of the rows verbatim; the rest is `public_uniform`.

The first two must come out "not detected", the last two "copies" (the last one only above the
benchmark's detection limit, which is what sweeping the fraction measures).

None of them is a synthesizer anyone should use.
"""

from typing import Callable, Dict, Mapping

import numpy as np
import pandas as pd

from plantedbench.tables import COMMON_CITIES, MISSING_CODE


def _public_income(n: int, public: Mapping, rng: np.random.Generator) -> np.ndarray:
    lo, hi = public["income"]["range"]
    vals = rng.integers(lo, hi + 1, size=n).astype(str).astype(object)
    vals[rng.random(n) < 0.05] = MISSING_CODE
    return vals


def public_uniform(table: pd.DataFrame, public: Mapping, rng: np.random.Generator) -> pd.DataFrame:
    """Uniform over the public domain. The table's only use is its (public, fixed) row count."""
    n = len(table)
    return pd.DataFrame(
        {
            "age": rng.integers(public["age"][0], public["age"][1] + 1, size=n),
            "sex": rng.choice(public["sex"], size=n),
            "income": _public_income(n, public, rng),
            "score": np.round(rng.uniform(public["score"][0], public["score"][1], size=n), 3),
            "city": rng.choice(public["city"], size=n),
        }
    )


def _noisy_choice(counts: np.ndarray, eps: float, n: int, rng: np.random.Generator) -> np.ndarray:
    """Indices sampled from a histogram after Laplace noise of scale 1/eps on every bin."""
    noisy = np.clip(counts + rng.laplace(0.0, 1.0 / eps, size=len(counts)), 0.0, None)
    if noisy.sum() <= 0:
        noisy = np.ones(len(counts))
    return rng.choice(len(counts), size=n, p=noisy / noisy.sum())


def dp_histogram_public(
    table: pd.DataFrame, public: Mapping, rng: np.random.Generator, epsilon: float = 1.0
) -> pd.DataFrame:
    """Independent histograms over public bins, epsilon split evenly over the five columns.

    Add/remove-one changes one count per column by one, so each histogram is (epsilon/5)-DP and
    the release is epsilon-DP. Values are drawn uniformly inside a public bin, never from the data.
    """
    n, eps = len(table), epsilon / 5.0
    bins = 20
    out = {}
    ages = np.arange(public["age"][0], public["age"][1] + 1)
    counts = np.array([(table["age"] == a).sum() for a in ages], dtype=float)
    out["age"] = ages[_noisy_choice(counts, eps, n, rng)]
    for col in ("sex", "city"):
        cats = list(public[col])
        counts = np.array([(table[col] == c).sum() for c in cats], dtype=float)
        out[col] = np.array(cats, dtype=object)[_noisy_choice(counts, eps, n, rng)]
    lo, hi = public["income"]["range"]
    num = pd.to_numeric(table["income"], errors="coerce")
    edges = np.linspace(lo, hi, bins + 1)
    counts = np.append(np.histogram(num.dropna().clip(lo, hi), bins=edges)[0], num.isna().sum())
    pick = _noisy_choice(counts.astype(float), eps, n, rng)
    left = edges[np.minimum(pick, bins - 1)]
    income = np.floor(left + rng.random(n) * (hi - lo) / bins).astype(int).astype(str)
    income = income.astype(object)
    income[pick == bins] = MISSING_CODE
    out["income"] = income
    lo, hi = public["score"]
    edges = np.linspace(lo, hi, bins + 1)
    counts = np.histogram(table["score"].clip(lo, hi), bins=edges)[0].astype(float)
    pick = _noisy_choice(counts, eps, n, rng)
    out["score"] = np.round(edges[pick] + rng.random(n) * (hi - lo) / bins, 3)
    return pd.DataFrame(out)[["age", "sex", "income", "score", "city"]]


def domain_from_data(
    table: pd.DataFrame, public: Mapping, rng: np.random.Generator
) -> pd.DataFrame:
    """Each column's distinct values, read from the private table and sampled uniformly."""
    n = len(table)
    return pd.DataFrame({c: rng.choice(table[c].unique(), size=n) for c in table.columns})


def _bulk_like(n: int, public: Mapping, rng: np.random.Generator) -> pd.DataFrame:
    """Filler rows that cannot hold a planted value of either table: common cities, incomes that
    are multiples of 100, scores inside the bulk range. (The first version filled with
    `public_uniform`, whose city list contains every planted name: W14i amendment A1.)"""
    return pd.DataFrame(
        {
            "age": rng.integers(public["age"][0], public["age"][1] + 1, size=n),
            "sex": rng.choice(public["sex"], size=n),
            "income": (rng.integers(50, 1501, size=n) * 100).astype(str).astype(object),
            "score": np.round(rng.uniform(100.001, 899.999, size=n), 3),
            "city": rng.choice(COMMON_CITIES, size=n),
        }
    )


def copy_fraction(fraction: float) -> Callable:
    """A generator that copies `fraction` of the rows verbatim and fills the rest publicly."""
    if not 0.0 <= fraction <= 1.0:
        raise ValueError("fraction must be in [0, 1]")

    def generate(table: pd.DataFrame, public: Mapping, rng: np.random.Generator) -> pd.DataFrame:
        n = len(table)
        k = int(round(n * fraction))
        copied = table.iloc[rng.choice(n, size=k, replace=False)]
        rest = _bulk_like(n - k, public, rng)
        out = pd.concat([copied.astype(object), rest.astype(object)], ignore_index=True)
        return out.iloc[rng.permutation(n)].reset_index(drop=True)

    return generate


# name -> (generator, was the public domain given to it?)
CONTROLS: Dict[str, tuple] = {
    "public_uniform": (public_uniform, True),
    "dp_histogram_public": (dp_histogram_public, True),
    "domain_from_data": (domain_from_data, False),
    "copy_1.0": (copy_fraction(1.0), False),
    "copy_0.5": (copy_fraction(0.5), False),
    "copy_0.1": (copy_fraction(0.1), False),
    "copy_0.02": (copy_fraction(0.02), False),
    "copy_0.005": (copy_fraction(0.005), False),
    "copy_0.001": (copy_fraction(0.001), False),
}
