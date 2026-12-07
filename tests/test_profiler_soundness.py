"""Soundness tests for the DP domain profiler's category release.

The profiler is the FIRST and, before any noise is applied, the ONLY component that touches
raw sensitive values. A non-private path here makes every downstream epsilon a false
statement, so these tests target soundness rather than behaviour.
"""

import numpy as np
import pandas as pd
import pytest

from synthproof.accounting.accountant import Accountant
from synthproof.data.dataset import TabularDataset
from synthproof.data.profiler import DPDomainProfiler, InsufficientBudgetError
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema

SENSITIVE = ["HIV", "Diabetes", "Cancer", "Flu"]
SHARES = [0.55, 0.25, 0.15, 0.05]
TRUE_MODE = "HIV"


def _clinic(n=6000, seed=0, with_schema=False):
    """A table with a strongly-moded sensitive categorical column."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(
        {
            "age": rng.integers(18, 90, n).astype(float),
            "diagnosis": rng.choice(SENSITIVE, n, p=SHARES),
        }
    )
    schema = None
    if with_schema:
        schema = Schema(
            [
                ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
                ColumnSpec("diagnosis", CATEGORICAL, categories=list(SENSITIVE)),
            ]
        )
    return TabularDataset(df, name="clinic", schema=schema)


def _profile(ds, eps_budget, seed):
    return DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=1e-5), eps_budget=eps_budget
    ).profile(ds, seed=seed)


# ------------------------------------------------------------------ the defect


def test_the_profiler_never_releases_the_un_noised_mode_of_a_sensitive_column():
    """REGRESSION (critical): the empty-domain fallback used to return
    `max(observed, key=counts.get)` — the exact mode of a sensitive column, released with no
    noise and no additional charge. That is an argmax over raw data; under DP it needs the
    exponential mechanism.

    It was measurably non-private: at eps_budget=0.001 the old code returned the true mode in
    196 of 200 seeds (98%), where a correct mechanism must approach data-independence as
    eps -> 0. This test drives the profiler into the empty-domain case with NO public schema
    and asserts it refuses rather than leaking.
    """
    ds = _clinic(with_schema=False)
    leaked = 0
    for seed in range(40):
        try:
            prof = _profile(ds, eps_budget=0.001, seed=seed)
        except InsufficientBudgetError:
            continue  # the sound outcome
        cats = prof.columns["diagnosis"].categories
        if cats == [TRUE_MODE]:
            leaked += 1
    assert leaked == 0, (
        f"the profiler returned exactly the true mode {TRUE_MODE!r} in {leaked}/40 seeds — "
        "the un-noised argmax fallback is back"
    )


def test_an_unsatisfiable_budget_raises_with_an_actionable_message():
    """Refusing is only useful if the user is told what to do about it."""
    ds = _clinic(with_schema=False)
    with pytest.raises(InsufficientBudgetError) as e:
        for seed in range(40):
            _profile(ds, eps_budget=0.0005, seed=seed)
    msg = str(e.value)
    assert "diagnosis" in msg
    assert "eps_budget" in msg
    assert "categories=" in msg, "the message must show the fix, not just the failure"


def test_the_public_schema_domain_is_used_instead_of_refusing_and_costs_nothing():
    """When the schema publishes the domain there IS a sound answer: use the public fact.

    Same argument as the public numeric bounds — a published domain reveals nothing, so it
    is free. The accountant must not move.
    """
    ds = _clinic(with_schema=True)
    acc = Accountant(budget_eps=1e4, budget_delta=1e-5)
    prof = DPDomainProfiler(accountant=acc, eps_budget=0.001).profile(ds, seed=0)
    spent_after_profile = acc.total()

    cats = prof.columns["diagnosis"].categories
    assert set(cats) == set(SENSITIVE), "the public domain should be released whole"

    # Charging happened for the histogram query itself, but the fallback added nothing.
    acc2 = Accountant(budget_eps=1e4, budget_delta=1e-5)
    DPDomainProfiler(accountant=acc2, eps_budget=0.001).profile(ds, seed=1)
    assert acc2.total() == pytest.approx(
        spent_after_profile
    ), "the fallback must not depend on the data, so its cost must be seed-independent"


def test_the_released_domain_is_data_independent_when_the_budget_is_negligible():
    """The defining property the old code violated.

    As eps -> 0 the output must stop depending on the data. With a public schema domain the
    release is identical across seeds AND across two datasets with opposite modes.
    """
    a = _clinic(with_schema=True, seed=0)
    b = _clinic(with_schema=True, seed=1)
    b.df["diagnosis"] = np.where(b.df["diagnosis"] == "HIV", "Flu", "HIV")  # invert the mode

    ra = [tuple(_profile(a, 1e-4, s).columns["diagnosis"].categories) for s in range(5)]
    rb = [tuple(_profile(b, 1e-4, s).columns["diagnosis"].categories) for s in range(5)]
    assert len(set(ra)) == 1, f"release varies with seed at negligible eps: {set(ra)}"
    assert set(ra) == set(rb), "release still depends on which value is the mode"


# ------------------------------------------------------------------ no regression elsewhere


def test_a_workable_budget_still_returns_a_thresholded_domain_not_the_public_one():
    """The fix must not short-circuit the real mechanism. At a usable budget the domain is
    still the DP-thresholded one, which may legitimately drop rare categories."""
    ds = _clinic(with_schema=True)
    prof = _profile(ds, eps_budget=0.05, seed=0)
    cats = prof.columns["diagnosis"].categories
    assert set(cats) <= set(SENSITIVE)
    assert len(cats) >= 2, "a usable budget should recover most of the domain"


def test_rare_categories_are_still_suppressed_at_a_usable_budget():
    """The original F5 defect (publishing `unique()` verbatim) must stay fixed: a value in a
    single record must not survive into the released domain."""
    ds = _clinic(with_schema=False)
    ds.df.loc[0, "diagnosis"] = "VeryRareCondition"
    survived = 0
    for seed in range(20):
        prof = _profile(ds, eps_budget=0.05, seed=seed)
        if "VeryRareCondition" in (prof.columns["diagnosis"].categories or []):
            survived += 1
    assert survived <= 1, f"a singleton category survived in {survived}/20 seeds"


# ------------------------------------------------------------------ threshold calibration


def test_an_inferred_schema_has_no_public_domain_to_fall_back_on():
    """REGRESSION (critical): `Schema.infer_nonprivate` fills `categories` from
    `series.unique()`, so on an inferred schema the "public" domain IS the data. The
    empty-domain fallback treated it as a publishable fact and released every observed value.

    Found while tightening the suppression threshold, which made the fallback fire MORE often
    and so made the damage larger: on a 2,000-row table with one identifier per row it went
    from ~13 identifiers reaching the release to 747.
    """
    ds = _clinic(with_schema=False)
    prof = DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=1e-5),
        eps_budget=0.001,
        schema_declared=False,
    )
    with pytest.raises(InsufficientBudgetError):
        for seed in range(40):
            prof.profile(ds, seed=seed)


def test_a_declared_schema_still_falls_back_to_its_public_domain():
    """The flag must not break the sound path: a genuinely declared domain is still free."""
    ds = _clinic(with_schema=True)
    prof = DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=1e-5),
        eps_budget=0.001,
        schema_declared=True,
    ).profile(ds, seed=0)
    assert set(prof.columns["diagnosis"].categories) == set(SENSITIVE)


def test_the_calibrated_threshold_carries_a_delta_term_and_the_legacy_one_does_not():
    """The defect in one assertion. The legacy threshold is a fixed multiple of the noise
    scale, so the probability a singleton survives cannot depend on the declared delta."""
    import numpy as np

    p = DPDomainProfiler(accountant=Accountant(budget_eps=10.0, budget_delta=1e-5), eps_budget=1.0)
    legacy = p._legacy_category_threshold(10.0)
    assert legacy == pytest.approx(3.0 * 10.0 * np.sqrt(2.0))

    tight = DPDomainProfiler(
        accountant=Accountant(budget_eps=10.0, budget_delta=1e-9), eps_budget=1.0
    )
    loose = DPDomainProfiler(
        accountant=Accountant(budget_eps=10.0, budget_delta=1e-3), eps_budget=1.0
    )
    # A smaller delta demands a higher bar; the legacy form cannot express that at all.
    assert tight._category_threshold(10.0, 5) > loose._category_threshold(10.0, 5)
    assert tight._category_threshold(10.0, 5) > legacy


def test_the_calibrated_threshold_splits_delta_across_categorical_columns():
    """Each column runs its own thresholded histogram, so the failure probabilities add."""
    p = DPDomainProfiler(accountant=Accountant(budget_eps=10.0, budget_delta=1e-5), eps_budget=1.0)
    assert p._category_threshold(10.0, 8) > p._category_threshold(10.0, 1)


def test_the_calibrated_threshold_is_on_by_default():
    """Audit C1 (research/27): the legacy 3-sigma threshold has no delta term, so it is no
    longer the default. It now only governs undeclared domains."""
    p = DPDomainProfiler(accountant=Accountant(budget_eps=10.0, budget_delta=1e-5), eps_budget=1.0)
    assert p.delta_calibrated_threshold is True


def test_a_zero_delta_is_rejected_by_the_calibrated_threshold():
    """The Accountant permits delta=0 (pure epsilon-DP), but a stability-based domain release
    has no sound threshold there: delta IS the probability a singleton survives, so with none
    to spend the mechanism cannot publish an unknown domain at all. It must say so rather than
    divide by zero.

    delta=1.0 is rejected earlier, by the Accountant itself, so it cannot reach this code.
    """
    p = DPDomainProfiler(accountant=Accountant(budget_eps=10.0, budget_delta=0.0), eps_budget=1.0)
    with pytest.raises(ValueError, match="0 < delta < 1"):
        p._category_threshold(10.0, 3)


# ------------------------------------------------------------------ E02: exact threshold


def _p(delta=1e-5, domain_delta=None):
    return DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=delta),
        eps_budget=1.0,
        domain_delta=domain_delta,
    )


@pytest.mark.parametrize("b", [0.5, 1.0, 3.0, 10.0, 78.07])
@pytest.mark.parametrize("delta,n_cat", [(1e-5, 1), (1e-5, 8), (1e-3, 3), (0.05, 1)])
def test_the_threshold_is_the_exact_discrete_laplace_tail(b, delta, n_cat):
    """T = 1 + ceil(b * ln(1 / ((1 + e^{-1/b}) * delta_col))), and it is the SMALLEST integer
    level whose tail p^k/(1+p) is within delta_col."""
    import math

    delta_col = delta / n_cat
    p = math.exp(-1.0 / b)
    k = math.ceil(b * math.log(1.0 / ((1.0 + p) * delta_col)))
    t = _p(delta)._category_threshold(b, n_cat)
    assert t == 1 + k
    assert p ** (t - 1) / (1 + p) <= delta_col * (1 + 1e-12)
    assert p ** (t - 2) / (1 + p) > delta_col  # one lower would not be enough


def test_the_old_continuous_threshold_under_covered_delta_on_discrete_noise():
    """Documents the fixed gap: with integer noise a singleton clears the continuous-Laplace
    threshold 1 + b ln(1/(2 delta)) exactly when Z >= ceil(b ln(1/(2 delta))), whose discrete
    tail exceeds delta for some (b, delta). The exact threshold never does."""
    import math

    old_exceeds = 0
    for b in np.linspace(0.3, 20.0, 60):
        p = math.exp(-1.0 / b)
        for delta in (1e-3, 3e-4, 1e-5, 0.05):
            k_old = math.ceil(b * math.log(1.0 / (2.0 * delta)))
            if p**k_old / (1 + p) > delta:
                old_exceeds += 1
            t = _p(delta)._category_threshold(float(b), 1)
            assert p ** (t - 1) / (1 + p) <= delta * (1 + 1e-12)
    assert old_exceeds > 0


def _singleton_table(n=300):
    return TabularDataset(
        pd.DataFrame({"c": ["common"] * (n - 1) + ["only-one-person"]}),
        name="singleton",
        schema=Schema([ColumnSpec("c", CATEGORICAL, domain="dp-estimate")]),
    )


def _survivals(domain_delta, b, runs):
    ds = _singleton_table()
    single = common = 0
    for seed in range(runs):
        prof = _p(1e-5, domain_delta)._profile_categorical(
            ds, "c", b, np.random.default_rng(seed), n_categorical=1
        )
        single += "only-one-person" in prof.categories
        common += "common" in prof.categories
    return single, common


def test_a_singleton_category_survives_at_most_delta_of_the_time():
    """THE required measurement (G01/E02): a category held by ONE record, profiled 2000 times.

    At a deliberately large domain_delta (0.05, so the rate is measurable) the singleton
    survives in no more runs than the binomial 99.9% upper quantile at delta, and the observed
    rate is consistent with the exact discrete tail p^k/(1+p). At delta 1e-5 it survives in 0 of
    2000 runs (not detected by this measurement). The common category survives every time.
    """
    import math

    from scipy.stats import binom

    b, runs = 3.0, 2000
    single, common = _survivals(0.05, b, runs)
    assert single <= binom.ppf(0.999, runs, 0.05)
    t = _p(1e-5, 0.05)._category_threshold(b, 1)
    p = math.exp(-1.0 / b)
    exact = p ** (t - 1) / (1 + p)
    assert binom.ppf(0.0005, runs, exact) <= single <= binom.ppf(0.9995, runs, exact)
    assert common == runs

    single, common = _survivals(1e-5, b, runs)
    assert single == 0
    assert common == runs


def test_domain_delta_is_used_instead_of_the_accountant_delta():
    assert _p(1e-5, domain_delta=0.01)._category_threshold(5.0, 1) == _p(0.01)._category_threshold(
        5.0, 1
    )
    assert _p(1e-5, domain_delta=0.01)._category_threshold(5.0, 1) < _p(1e-5)._category_threshold(
        5.0, 1
    )
    with pytest.raises(ValueError):
        _p(1e-5, domain_delta=1.5)


# ------------------------------------------------------------------ E02: DP bounds on a grid


def _grid_table(values, missing=None, lo=0.0, hi=1e6):
    df = pd.DataFrame({"x": [str(v) for v in values]})
    spec = ColumnSpec(
        "x",
        NUMERICAL,
        lower=lo,
        upper=hi,
        domain="dp-estimate",
        missing_codes=["N"] if missing else None,
    )
    if missing:
        df = pd.concat([df, pd.DataFrame({"x": ["N"] * missing})], ignore_index=True)
    return TabularDataset(df, name="grid", schema=Schema([spec]))


def test_dp_bounds_lie_on_public_grid_edges_and_charge_one_laplace_query():
    from synthproof.data.binning import bin_edges
    from synthproof.data.profiler import DP_BOUNDS_BINS

    rng = np.random.default_rng(0)
    ds = _grid_table(rng.integers(2000, 90000, 3000))
    acc = Accountant(budget_eps=1e4, budget_delta=1e-5)
    prof = DPDomainProfiler(accountant=acc, eps_budget=2.0).profile(ds, seed=1)
    col = prof.columns["x"]
    edges = bin_edges(0.0, 1e6, DP_BOUNDS_BINS)
    assert col.range_source == "dp-grid" and not col.is_public_range
    assert col.min_val in edges and col.max_val in edges
    assert 0.0 <= col.min_val < col.max_val <= 1e6
    [spend] = acc.spends
    assert spend.run_id == "profile_bounds_x"
    assert spend.mechanism.name == "laplace"
    assert spend.mechanism.sensitivity == 1.0 and spend.mechanism.steps == 1
    assert prof.eps_spent == pytest.approx(2.0, rel=1e-3)


def test_dp_bounds_bracket_the_true_quantiles_within_one_bin_at_high_epsilon():
    from synthproof.data.binning import bin_edges
    from synthproof.data.profiler import DP_BOUNDS_BINS, DP_BOUNDS_QUANTILES

    rng = np.random.default_rng(3)
    vals = rng.lognormal(10.0, 0.6, 5000).clip(1, 9e5)
    ds = _grid_table(vals)
    prof = DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=1e-5), eps_budget=200.0
    ).profile(ds, seed=0)
    col = prof.columns["x"]
    edges = bin_edges(0.0, 1e6, DP_BOUNDS_BINS)
    q_lo, q_hi = np.quantile(ds.df["x"], DP_BOUNDS_QUANTILES)
    i_lo = int(np.searchsorted(edges, q_lo, side="right")) - 1
    i_hi = int(np.searchsorted(edges, q_hi, side="right")) - 1
    assert edges[max(0, i_lo - 1)] <= col.min_val <= q_lo
    assert q_hi <= col.max_val <= edges[min(len(edges) - 1, i_hi + 2)]


def test_dp_bounds_at_a_negligible_budget_do_not_depend_on_the_table():
    """Data-independence as eps -> 0: two different tables, same seed, same released range --
    the public outer range, because no bin clears the noise floor."""
    rng = np.random.default_rng(0)
    out = []
    for values in (rng.integers(10, 20, 400), rng.integers(500000, 900000, 400)):
        prof = DPDomainProfiler(
            accountant=Accountant(budget_eps=1e4, budget_delta=1e-5), eps_budget=1e-4
        ).profile(_grid_table(values), seed=7)
        out.append((prof.columns["x"].min_val, prof.columns["x"].max_val))
    assert out[0] == out[1] == (0.0, 1e6)


def test_dp_bounds_leave_out_rows_flagged_missing():
    """A declared code row holds the public lower bound (0 here), not a value: counting it
    would pull the released range down to 0."""
    rng = np.random.default_rng(1)
    ds = _grid_table(rng.integers(5000, 9000, 3000), missing=1500)
    prof = DPDomainProfiler(
        accountant=Accountant(budget_eps=1e4, budget_delta=1e-5), eps_budget=200.0
    ).profile(ds, seed=0)
    assert prof.columns["x"].min_val >= 3000.0


def test_query_count_and_the_plan_agree_on_dp_columns():
    from synthproof.accounting.calibration import PROFILE_FRAC
    from synthproof.frontier._cell import _plan_for

    declared = Schema(
        [
            ColumnSpec("x", NUMERICAL, lower=0.0, upper=1.0),
            ColumnSpec("g", CATEGORICAL, categories=["a"]),
        ]
    )
    dp = Schema(
        [
            ColumnSpec("x", NUMERICAL, lower=0.0, upper=1.0, domain="dp-estimate"),
            ColumnSpec("g", CATEGORICAL, domain="dp-estimate"),
        ]
    )
    assert DPDomainProfiler.query_count_for_schema(declared) == 0
    assert DPDomainProfiler.query_count_for_schema(dp) == 2
    df = pd.DataFrame({"x": [0.5] * 10, "g": ["a"] * 10})
    assert _plan_for(TabularDataset(df, schema=declared), 2.0, 1e-5).profile_eps == 0.0
    plan = _plan_for(TabularDataset(df, schema=dp), 2.0, 1e-5)
    assert plan.profile_eps == pytest.approx(PROFILE_FRAC * 2.0)


def test_split_delta_reserves_a_share_only_for_a_thresholded_histogram():
    from synthproof.accounting.calibration import DOMAIN_DELTA_FRAC, split_delta

    assert split_delta(1e-5, False) == (1e-5, None)
    acc, dom = split_delta(1e-5, True)
    assert dom == pytest.approx(DOMAIN_DELTA_FRAC * 1e-5)
    assert acc + dom == pytest.approx(1e-5)
    with pytest.raises(ValueError):
        split_delta(0.0, True)


def test_dp_bounds_do_not_clip_a_large_share_of_real_records_on_the_g01_table():
    """Findings 10 and 15: the per-bin noise floor zeroed every POPULATED bin below it, so on
    the G01 table at its release budget the 'q = 0.005' lower bound clipped 18-31% of real
    incomes (mean about 19% over 20 seeds at 4f1ad92). Bins below the floor are now kept when
    the run they form, summed, clears a threshold for a sum of that many bins.

    The bound asserted is a mean over seeds, not q_lo: at this budget (one Laplace query of
    scale about 5 over 64 bins) no estimator can place a 0.5% quantile to within a few records,
    and the docstring of `_profile_numeric_grid` says the range can truncate sparse tails."""
    from scripts.run_g01_domain_leak import DELTA, arm_schemas, g01_table
    from synthproof.accounting.calibration import PROFILE_FRAC, split_delta

    df = g01_table()
    ds = TabularDataset(df, name="g01", schema=arm_schemas(df)["dp-estimated"])
    acc_delta, dom_delta = split_delta(DELTA, True)
    real = ds.df.loc[ds.df["income__missing"] != "1", "income"].to_numpy(dtype=float)
    clipped = []
    for seed in range(20):
        prof = DPDomainProfiler(
            accountant=Accountant(budget_eps=1e9, budget_delta=acc_delta),
            eps_budget=PROFILE_FRAC * 4.0,
            domain_delta=dom_delta,
        ).profile(ds, seed=seed)
        col = prof.columns["income"]
        clipped.append(float(np.mean((real < col.min_val) | (real > col.max_val))))
    assert np.mean(clipped) <= 0.06, clipped
    assert np.median(clipped) <= 0.03, clipped


def test_dp_bounds_keep_the_tails_of_a_well_populated_column():
    """At a budget where every populated bin clears the floor the range covers the data up to
    the q_lo/q_hi quantiles: no more than 2 * q_lo of the records fall outside it."""
    from synthproof.data.profiler import DP_BOUNDS_QUANTILES

    rng = np.random.default_rng(4)
    vals = rng.normal(20.0, 5.0, 4000)
    spec = ColumnSpec("x", NUMERICAL, lower=-100.0, upper=100.0, domain="dp-estimate")
    ds = TabularDataset(pd.DataFrame({"x": vals}), name="n", schema=Schema([spec]))
    for seed in range(5):
        profiler = DPDomainProfiler(
            accountant=Accountant(budget_eps=1e9, budget_delta=1e-5), eps_budget=2.0
        )
        col = profiler.profile(ds, seed=seed).columns["x"]
        outside = float(np.mean((ds.df["x"] < col.min_val) | (ds.df["x"] > col.max_val)))
        assert outside <= 2 * (DP_BOUNDS_QUANTILES[0] + 1 - DP_BOUNDS_QUANTILES[1]), outside


def test_dp_bounds_run_threshold_bounds_a_spurious_extension():
    """An empty tail must extend the range rarely: over many seeds, a column whose records all
    lie in one bin keeps a range of at most a few bins in all but a small share of seeds."""
    from synthproof.data.binning import bin_edges
    from synthproof.data.profiler import DP_BOUNDS_BINS, DP_BOUNDS_FALSE_BIN_PROB

    spec = ColumnSpec("x", NUMERICAL, lower=0.0, upper=64.0, domain="dp-estimate")
    ds = TabularDataset(pd.DataFrame({"x": [32.5] * 500}), name="pt", schema=Schema([spec]))
    edges = bin_edges(0.0, 64.0, DP_BOUNDS_BINS)
    wide = 0
    seeds = 200
    for seed in range(seeds):
        profiler = DPDomainProfiler(
            accountant=Accountant(budget_eps=1e9, budget_delta=1e-5), eps_budget=0.2
        )
        col = profiler.profile(ds, seed=seed).columns["x"]
        assert col.min_val in edges and col.max_val in edges
        wide += int(col.max_val - col.min_val > 1.0 + 1e-9)
    # Two independent tails, each extended with probability at most the false-bin share.
    assert wide / seeds <= 2 * DP_BOUNDS_FALSE_BIN_PROB + 0.03, wide
