"""Differentially private domain profiler.

Discovers per-column ranges and category domains, charging the privacy budget for what
it learns. Noise is calibrated so the whole profiling pass costs the epsilon it was
given, rather than growing with the number of columns.

Audit finding F5 is closed here, in two parts:

  * The category domain is released through a noisy threshold rather than published verbatim.
  * Numeric ranges come from the schema's PUBLIC bounds and cost no budget, because a public
    fact reveals nothing. Only a column with no declared range falls back to a noisy min/max,
    and that path documents plainly that its sensitivity is an assumption.

A column declared ``domain: "dp-estimate"`` (`synthproof.data.schema`) has its domain ESTIMATED
here and charged to the budget:

  * categorical: the stability-based thresholded histogram (`_profile_categorical`), with the
    exact discrete-Laplace threshold (`_category_threshold`) at a delta of its own;
  * numerical: a pure-DP noisy histogram over a PUBLIC grid inside the declared outer range
    (`_profile_numeric_grid`). The noisy min/max is never used for such a column, because its
    sensitivity is assumed rather than derived.

Every charge here carries a run_id starting ``profile_``, which `mechanism_events_from_spends`
tags ``stage: "domain"`` in the signed sheet.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from synthproof.accounting.accountant import Accountant
from synthproof.accounting.calibration import calibrate_noise_scale
from synthproof.accounting.noise import grid_sensitivity, noisy_real_query, sample_discrete_laplace
from synthproof.accounting.types import MechanismSpec
from synthproof.data.binning import bin_edges
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import CATEGORICAL, DOMAIN_DP, NUMERICAL, Schema

# DP bounds estimate (`_profile_numeric_grid`): bins of the public grid over the declared outer
# range, and the noisy-CDF quantiles the released range is read at.
DP_BOUNDS_BINS = 64
DP_BOUNDS_QUANTILES = (0.005, 0.995)
# Probability that ANY empty bin of the grid survives the noise floor and widens the range, and
# (separately, per side) that a run of empty bins beyond the kept ones is taken for data.
DP_BOUNDS_FALSE_BIN_PROB = 0.05


def discrete_laplace_sum_tail(scale: float, steps: int, prob: float) -> float:
    """A level T with P[max over k <= steps of S_k >= T] <= prob, S_k a sum of k iid DLap(scale).

    Chernoff on the moment generating function M(t) = (1 - p)^2 / ((1 - p e^t)(1 - p e^-t)),
    p = exp(-1/scale), |t| < 1/scale, minimised over t on a fixed grid (any t gives a valid
    bound). exp(t S_k) is a submartingale, so Doob's maximal inequality extends the bound for
    S_steps to the running maximum, which is what lets one level cover every run up to `steps`
    bins long. A utility knob only: the counts it is compared with are already DP.
    """
    if scale <= 0 or steps < 1 or not (0.0 < prob < 1.0):
        raise ValueError(
            f"need scale > 0, steps >= 1 and prob in (0, 1); got {scale}, {steps}, {prob}"
        )
    p = float(np.exp(-1.0 / scale))
    t = np.linspace(0.0, 1.0 / scale, 2002)[1:-1]
    log_m = 2.0 * np.log1p(-p) - np.log1p(-p * np.exp(t)) - np.log1p(-p * np.exp(-t))
    return float(np.min((steps * log_m + np.log(1.0 / prob)) / t))


def discrete_laplace_tail_k(scale: float, delta_col: float) -> int:
    """Smallest integer k >= 0 with P[DLap(scale) >= k] = p^k / (1 + p) <= delta_col.

    p = exp(-1/scale). Closed form k = ceil(scale * ln(1 / ((1 + p) * delta_col))); the two
    loops after it only correct float rounding of the ceiling.
    """
    if scale <= 0:
        raise ValueError(f"scale must be positive, got {scale}")
    if not (0.0 < delta_col < 1.0):
        raise ValueError(f"delta_col must be in (0, 1), got {delta_col}")
    p = float(np.exp(-1.0 / scale))
    k = max(0, int(np.ceil(scale * np.log(1.0 / ((1.0 + p) * delta_col)))))
    while k > 0 and p ** (k - 1) / (1.0 + p) <= delta_col:
        k -= 1
    while p**k / (1.0 + p) > delta_col:
        k += 1
    return k


class InsufficientBudgetError(ValueError):
    """The budget is too small to release a column's domain privately.

    Raised instead of falling back to a non-private release. Subclasses ValueError so that
    callers written against the previous contract still catch it.
    """


@dataclass
class ColumnProfile:
    """Discovered DP profile for a single column."""

    name: str
    dtype: str  # "numerical" or "categorical"
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    categories: Optional[List[Any]] = None
    suppressed_categories: int = 0  # rare categories withheld by the DP threshold
    is_public_range: bool = False  # True when the range came from the schema, not the data
    is_public_domain: bool = False  # True when the categories came from the declared schema
    # Where a numeric range came from: "public" (declared), "dp-grid" (`_profile_numeric_grid`),
    # or "noisy-minmax" (`_profile_numeric`, assumed sensitivity). None for categoricals.
    range_source: Optional[str] = None


@dataclass
class DomainProfile:
    """Full DP domain profile for a tabular schema."""

    dataset_name: str
    num_rows: int
    columns: Dict[str, ColumnProfile] = field(default_factory=dict)
    eps_spent: float = 0.0


class DPDomainProfiler:
    """Discovers feature ranges and category domains under a calibrated DP budget.

    Column *names* and coarse types are treated as public schema metadata. Column
    *contents* — ranges, which categories occur, and how often — are sensitive and are
    released only through DP mechanisms.
    """

    def __init__(
        self,
        accountant: Accountant,
        eps_budget: float = 0.1,
        sensitivity: float = 1.0,
        schema_declared: bool = True,
        delta_calibrated_threshold: bool = True,
        domain_delta: Optional[float] = None,
    ):
        """
        Args:
            accountant: Accountant to charge.
            eps_budget: Total epsilon this profiling pass may spend. Noise is calibrated
                so the pass costs approximately this much regardless of column count.
                (Replaces the old `eps_per_col`, under which total cost grew with the
                schema and no caller could predict the release's epsilon.)
            sensitivity: Assumed per-query sensitivity.
            schema_declared: False when the schema came from `Schema.infer_nonprivate`.

                This flag exists because of a defect found while tightening the suppression
                threshold. `infer_nonprivate` fills `ColumnSpec.categories` from
                `series.unique()`, so on an inferred schema the "public" domain IS the data.
                The empty-domain fallback then treated it as a publishable fact and released
                every observed value — on a table with one identifier per row, all 2,000 of
                them, which is far worse than the leak the tighter threshold was meant to
                close. A stricter threshold made the fallback fire MORE often and so made the
                damage larger.

                With `schema_declared=False` there is no public domain to fall back on, so an
                unsatisfiable budget raises instead.
            delta_calibrated_threshold: Use the delta-calibrated suppression threshold for a
                column whose category domain is NOT publicly declared. On by default: the
                legacy 3-sigma threshold let a singleton category through with probability
                ~1/51 at eps=1, against a declared delta of 1e-5 (audit C1, research/27). It
                only applies to inferred schemas now -- a declared domain is used as-is, free.
            domain_delta: The delta reserved for the thresholded category histograms, split off
                the release delta by `accounting.calibration.split_delta`. None uses the
                accountant's delta, which then also pays for the RDP conversion -- the
                double-count `_category_threshold` documents. `run_cell` passes it whenever a
                thresholded histogram will run.
        """
        if eps_budget <= 0:
            raise ValueError(f"eps_budget must be positive, got {eps_budget}")
        self.accountant = accountant
        self.eps_budget = eps_budget
        self.sensitivity = sensitivity
        self.schema_declared = schema_declared
        self.delta_calibrated_threshold = delta_calibrated_threshold
        if domain_delta is not None and not (0.0 < domain_delta < 1.0):
            raise ValueError(f"domain_delta must be in (0, 1), got {domain_delta}")
        self.domain_delta = domain_delta

    @staticmethod
    def _public_bounds(dataset: TabularDataset, col: str):
        """Public [lower, upper] for a numeric column, or None if none is declared.

        A column declared ``dp-estimate`` has only a public OUTER range: its released range is
        estimated (`_profile_numeric_grid`), so this returns None for it.
        """
        if dataset.schema is None or col not in dataset.numerical_cols:
            return None
        if dataset.schema[col].domain == DOMAIN_DP:
            return None
        return dataset.bounds(col)

    @staticmethod
    def _is_dp_grid(dataset: TabularDataset, col: str) -> bool:
        return (
            dataset.schema is not None
            and col in dataset.numerical_cols
            and dataset.schema[col].domain == DOMAIN_DP
        )

    @staticmethod
    def query_count_for_schema(schema: Schema, schema_declared: bool = True) -> int:
        """DP queries a profiling pass over a table with this schema issues. Reads no data.

        One per categorical column with no public category list (the thresholded histogram), and
        one per numerical column declared ``dp-estimate`` (the public-grid histogram). A schema
        numeric column always has bounds, so the 2-query noisy min/max never arises here.
        `_plan_for` and `profile` both go through this, so the budget plan and the pass agree.
        """
        n = 0
        for spec in schema.columns:
            if spec.kind == CATEGORICAL:
                if not schema_declared or not spec.categories:
                    n += 1
            elif spec.kind == NUMERICAL and spec.domain == DOMAIN_DP:
                n += 1
        return n

    @staticmethod
    def thresholded_categoricals(schema: Optional[Schema], schema_declared: bool = True) -> int:
        """Categorical columns that run the thresholded histogram (and so need a domain delta)."""
        if schema is None:
            return 0
        return sum(
            1
            for spec in schema.columns
            if spec.kind == CATEGORICAL and (not schema_declared or not spec.categories)
        )

    def _category_threshold(self, noise_scale: float, n_categorical: int) -> float:
        """Suppression threshold for an unknown-domain histogram, calibrated to delta.

        THE DEFECT THIS REPLACES. The threshold was `3 * noise_scale * sqrt(2)` — three
        standard deviations of the noise, with no delta term anywhere. That made the
        probability of a singleton category surviving a CONSTANT of the mechanism rather than
        something the release controls: measured at roughly 1 in 51 at eps=1, against a
        declared delta of 1e-5, or about 1,950x the failure probability being claimed. On a
        table whose schema was inferred rather than declared, that let real identifiers
        through verbatim.

        THE CORRECT FORM. This is a stability-based histogram over an unknown domain, and its
        threshold is standard:

            T = D_inf + (D_inf / eps_query) * log(D_0 / 2delta)

        (Rogers 2023, arXiv:2309.09170, Algorithm 1 Laplace variant, crediting Korolova et al.
        2009 and Wilson et al. 2020.) Under add/remove-one both sensitivities are 1: a single
        record changes exactly one count, by one. Writing the Laplace scale as
        b = D_inf / eps_query gives

            T = 1 + b * log(1 / (2 * delta_col))

        and delta is exactly what it should be — the probability that a category present only
        because of one person clears the threshold and is published.

        WHY delta IS SPLIT. Each categorical column runs its own thresholded histogram, so the
        failure probabilities add. Dividing the release's delta evenly across them is a union
        bound: it is conservative and it is stated, rather than each column silently spending
        the whole budget.

        The consequence is deliberate and is not a regression: the threshold roughly triples,
        so a category needs about a dozen supporting records rather than four to survive. A
        value held by fewer people than that should not appear in a public release, and the
        earlier number said otherwise.

        ENABLED BY DEFAULT since the research/27 fixes (`delta_calibrated_threshold=True`). It
        applies only to a domain the schema does not declare; a declared domain is released whole,
        free. The cost recorded when it was still off -- it breaks the low-budget end of a table
        whose domain must be discovered:
        on UCI Adult at eps=0.5 it reduces `income` — the TSTR target — to a single level,
        which makes the utility number at that budget meaningless rather than merely worse.

            eps    Laplace b    current T    calibrated T    columns left with <=1 level
            0.5       152.53        647.1          1968.5    5 of 8 (incl. the target)
            1.0        78.07        331.2          1008.1    2 of 8
            2.0        39.51        167.6           510.7    1 of 8
            4.0        19.88         84.3           257.4    0 of 8
            8.0         9.97         42.3           129.6    0 of 8

        Every registry dataset now declares its domains, so the grids no longer take this path;
        it would arguably be more correct still to SPLIT delta between this threshold and the
        RDP-to-(eps, delta) conversion the accountant already spends it on — using the full
        delta for both, as the code below would, double-counts it and the threshold should be
        higher again.

        The coherent end state is that a budget which cannot support a domain is REFUSED
        (preflight R6) rather than silently producing a degenerate release. That is a change
        to what the project publishes, not just to how it computes, so it is left as a stated
        decision with the arithmetic attached.

        CORRECTED FOR DISCRETE NOISE (E02, 2026-11). The form above is the tail of CONTINUOUS
        Laplace noise, P[Lap(b) >= t] = exp(-t/b)/2. The noise drawn here is the DISCRETE
        Laplace (two-sided geometric, mass proportional to exp(-|z|/b)), whose tail is, with
        p = exp(-1/b) and integer k >= 0,

            P[Z >= k] = sum_{z>=k} (1-p)/(1+p) * p^z = p^k / (1 + p).

        A count of 1 plus integer noise clears a threshold T exactly when Z >= ceil(T) - 1, so
        under the continuous threshold a singleton survived with probability up to
        2*delta_col/(1+p): above delta_col by a factor 2/(1+p), between 1 and 2. The threshold
        is now T = 1 + k*, with k* the smallest integer satisfying p^k*/(1+p) <= delta_col,
        i.e. k* = ceil(b * ln(1/((1+p) * delta_col))) (`discrete_laplace_tail_k`, which also
        guards the float rounding of the ceiling). tests/test_profiler_soundness.py checks it
        analytically and by simulation.

        THE DELTA IT USES. `domain_delta` when given: `run_cell` splits the release delta into a
        share for this threshold and a share for the accountant's RDP conversion
        (`accounting.calibration.split_delta`), which removes the double-count noted above.
        Without it, the accountant's delta, as before.
        """
        delta = float(
            self.domain_delta if self.domain_delta is not None else self.accountant.budget.delta
        )
        if delta <= 0.0 or delta >= 1.0:
            raise ValueError(
                f"A stability-based domain release needs 0 < delta < 1, got {delta}. "
                "Delta is the probability a singleton category survives suppression; without "
                "one there is no sound threshold."
            )
        # Union bound across the columns that each run a thresholded histogram.
        delta_col = delta / max(1, n_categorical)
        return float(1 + discrete_laplace_tail_k(noise_scale, delta_col))

    def _legacy_category_threshold(self, noise_scale: float) -> float:
        """The pre-research/27 threshold: 3 noise standard deviations.

        No longer the default (`delta_calibrated_threshold=False` selects it), and documented as
        UNSOUND rather than quietly retained: it carries no delta term, so the probability a
        singleton category survives is a constant of the mechanism (~1 in 51 at eps=1) rather
        than the declared 1e-5. See `_category_threshold` for the correct form and for what
        adopting it costs.

        The exposure this leaves is bounded by two things that are now in place: a DECLARED
        schema means the candidate set was already public, so thresholding cannot release
        anything new; and an INFERRED schema no longer has a fallback domain to leak, plus
        pre-flight R2 refuses near-unique columns before the profiler ever runs.
        """
        return 3.0 * noise_scale * float(np.sqrt(2.0))

    def _public_categories(self, dataset: TabularDataset, col: str):
        """Publicly declared category domain, or None if there is no PUBLIC one.

        Like the public numeric bounds, a declared domain is a fact the schema already
        publishes, so using it reveals nothing and costs nothing. An INFERRED schema publishes
        nothing — its category lists were read out of the table — so there is no free answer
        and this returns None.
        """
        if dataset.schema is None or not self.schema_declared:
            return None
        for spec in dataset.schema.columns:
            if spec.name == col:
                return list(spec.categories) if spec.categories else None
        return None

    def _query_count(self, dataset: TabularDataset) -> int:
        """Number of DP queries this pass will issue.

        A numeric column whose range is PUBLIC costs nothing: the bounds are already known, so
        there is nothing to learn and nothing to hide. Only columns without a declared range
        need a (2-query) noisy min/max, a ``dp-estimate`` numeric column needs one grid
        histogram, and only categorical columns need a category histogram.
        """
        if dataset.schema is not None:
            return self.query_count_for_schema(dataset.schema, self.schema_declared)
        n = sum(1 for c in dataset.categorical_cols if self._public_categories(dataset, c) is None)
        for col in dataset.numerical_cols:
            if self._public_bounds(dataset, col) is None:
                n += 2
        return n

    def _sensitivity_for(self, dataset: TabularDataset, col: str) -> float:
        """Sensitivity of this column's queries.

        Categorical histograms have sensitivity 1 under add/remove-one. A noisy min/max on an
        unbounded column has *unbounded* sensitivity, so `self.sensitivity` there is an
        assumption, not a derivation — which is exactly why a release should declare bounds
        and take the zero-cost path instead. See audit finding F5.
        """
        return 1.0 if col not in dataset.numerical_cols else self.sensitivity

    def profile(self, dataset: TabularDataset, seed: Optional[int] = None) -> DomainProfile:
        """Profiles the dataset schema, spending at most `eps_budget` in total."""
        n_queries = self._query_count(dataset)
        if n_queries == 0:
            # Everything is publicly declared; profiling is free and touches no data.
            cols = {}
            for c in dataset.columns:
                if c in dataset.numerical_cols:
                    cols[c] = self._public_profile(dataset, c)
                else:
                    cols[c] = self._public_domain_profile(dataset, c)
            return DomainProfile(
                dataset_name=dataset.name,
                num_rows=dataset.num_rows,
                columns={c: cols[c] for c in dataset.columns if c in cols},
            )

        # Calibrate a noise MULTIPLIER — the scale expressed in units of sensitivity — rather
        # than an absolute scale. Columns have different sensitivities (a range query on an
        # income column bounded to [0, 500000] is far more sensitive than a count), but a
        # shared multiplier gives every query the same RDP curve, so the whole pass still
        # composes to exactly eps_budget.
        noise_multiplier = calibrate_noise_scale(
            target_eps=self.eps_budget,
            target_delta=self.accountant.budget.delta,
            name="laplace",
            sensitivity=1.0,
            steps=n_queries,
        )

        rng = np.random.default_rng(seed)
        eps_before = self.accountant.total()
        col_profiles: Dict[str, ColumnProfile] = {}

        for col in dataset.columns:
            sens = self._sensitivity_for(dataset, col)
            noise_scale = noise_multiplier * sens
            if self._is_dp_grid(dataset, col):
                # Declared dp-estimate: a pure-DP histogram over a public grid, sensitivity 1.
                col_profiles[col] = self._profile_numeric_grid(dataset, col, noise_multiplier, rng)
            elif col in dataset.numerical_cols:
                bounds = self._public_bounds(dataset, col)
                if bounds is not None:
                    # Declared publicly: use it, charge nothing. Spending budget to noisily
                    # re-estimate a range that is already public is pure waste — and with a
                    # correctly-sized sensitivity the estimate is garbage anyway. Before this
                    # branch existed, a column publicly bounded to [0, 100] was released with
                    # a noisy range like (1633, 1634): width 1, collapsing every record into a
                    # single bin and destroying all downstream structure.
                    col_profiles[col] = self._public_profile(dataset, col)
                else:
                    col_profiles[col] = self._profile_numeric(dataset, col, noise_scale, rng, sens)
            elif self._public_categories(dataset, col) is not None:
                # A declared domain is a public fact: use ALL of it, charge nothing. The previous
                # path thresholded noisy counts of the OBSERVED values only, so a public category
                # with count 0 could never appear while one held by a single person survived
                # ~1 time in 51 -- the declared schema did not make that private (audit C1).
                col_profiles[col] = self._public_domain_profile(dataset, col)
            else:
                col_profiles[col] = self._profile_categorical(
                    dataset,
                    col,
                    noise_scale,
                    rng,
                    sens,
                    n_categorical=sum(
                        1
                        for c in dataset.categorical_cols
                        if self._public_categories(dataset, c) is None
                    ),
                )

        return DomainProfile(
            dataset_name=dataset.name,
            num_rows=dataset.num_rows,
            columns=col_profiles,
            eps_spent=self.accountant.total() - eps_before,
        )

    def _public_domain_profile(self, dataset: TabularDataset, col: str) -> ColumnProfile:
        """Uses the publicly declared category domain. Costs no budget and reads no data."""
        return ColumnProfile(
            name=col,
            dtype="categorical",
            categories=list(self._public_categories(dataset, col)),
            suppressed_categories=0,
            is_public_domain=True,
        )

    def _public_profile(self, dataset: TabularDataset, col: str) -> ColumnProfile:
        """Uses the publicly declared range. Costs no budget, because it reveals nothing."""
        lo, hi = self._public_bounds(dataset, col)
        return ColumnProfile(
            name=col,
            dtype="numerical",
            min_val=float(lo),
            max_val=float(hi),
            is_public_range=True,
            range_source="public",
        )

    def _profile_numeric_grid(
        self,
        dataset: TabularDataset,
        col: str,
        noise_scale: float,
        rng: np.random.Generator,
    ) -> ColumnProfile:
        """DP range for a ``dp-estimate`` column: noisy histogram over a PUBLIC grid (1 query).

        The grid is `bin_edges(L, U, DP_BOUNDS_BINS)` over the declared OUTER range [L, U]; it
        reads only those public bounds. Noisy counts are released for EVERY bin, empty ones
        included, because the partition is public: one record lies in exactly one bin, so the L1
        sensitivity is 1 and the release is pure (1/b)-DP, with no delta and no threshold. Rows
        flagged missing by a declared `missing_codes` ('<col>__missing' == "1") hold a public
        constant, not a value, and are left out (a record-local filter).

        Post-processing (free), in three steps. (1) A bin is CONFIDENTLY populated when its noisy
        count clears the level an empty bin reaches with probability DP_BOUNDS_FALSE_BIN_PROB
        over the whole grid. No such bin releases the public outer range itself. (2) The kept
        span [first, last] is extended outward through bins below that level whenever the
        noisy counts of the run they form, summed, clear `discrete_laplace_sum_tail` for a run
        of that many bins: a run of empty bins does so with probability at most
        DP_BOUNDS_FALSE_BIN_PROB per side. (3) The range runs from the left edge of the first
        bin, within the extended span, whose CDF of noisy counts clamped at 0 reaches q_lo of
        their total to the right edge of the first reaching q_hi (`DP_BOUNDS_QUANTILES`). Both
        endpoints are grid edges, so the output is a function of public bins and noisy counts.

        Step (2) exists because step (1) alone zeroed every POPULATED bin below the floor
        before the CDF was formed: on a geometric grid the narrow low bins of an income column
        each hold fewer records than the floor, and the released lower bound clipped about a
        fifth of the G01 table's incomes up to it (findings 10 and 15, workflow 1). The range is
        still a noisy-histogram range, not a quantile estimate: at a small budget it can
        truncate a sparse tail, by up to the records a run must hold to clear the threshold
        (tests/test_profiler_soundness.py measures it on the G01 table).

        An exponential-mechanism quantile (Smith, STOC 2011) was not used: the project's
        `exponential_mechanism` samples in floating point, so it would not be exact inside
        `exact_noise()`. The discrete Laplace here is.
        """
        lo, hi = (float(v) for v in dataset.bounds(col))
        edges = bin_edges(lo, hi, DP_BOUNDS_BINS)
        self.accountant.charge(
            MechanismSpec(name="laplace", sensitivity=1.0, noise_scale=noise_scale, steps=1),
            run_id=f"profile_bounds_{col}",
        )
        values = dataset.df[col].to_numpy(dtype=float)
        ind = dataset.schema[col].missing_column if dataset.schema is not None else None
        if ind is not None and ind in dataset.df.columns:
            values = values[dataset.df[ind].astype(str).to_numpy() != "1"]
        counts, _ = np.histogram(np.clip(values, lo, hi), bins=edges)
        seed = int(rng.integers(0, 2**31 - 1))
        noise = sample_discrete_laplace(scale=noise_scale, size=len(counts), seed=seed)
        noisy = (counts + noise).astype(float)
        i_lo, i_hi = self._grid_range(noisy, noise_scale)
        if i_lo is None or i_hi is None:
            return ColumnProfile(
                name=col, dtype="numerical", min_val=lo, max_val=hi, range_source="dp-grid"
            )
        return ColumnProfile(
            name=col,
            dtype="numerical",
            min_val=float(edges[i_lo]),
            max_val=float(edges[i_hi + 1]),
            range_source="dp-grid",
        )

    @staticmethod
    def _grid_range(noisy: np.ndarray, noise_scale: float):
        """(first, last) bin index of the released range, or (None, None) for the outer range.

        Post-processing of the noisy counts only; see `_profile_numeric_grid` for the steps.
        Clamping every count at 0 and taking quantiles over the whole grid is NOT done: each
        empty bin then keeps a positive expected count (about b/2), and across 64 bins that mass
        dragged the range out to the outer bounds ([0, 1e7] for incomes in [1000, 190000]).
        """
        n_bins = len(noisy)
        floor = discrete_laplace_tail_k(noise_scale, DP_BOUNDS_FALSE_BIN_PROB / n_bins)
        kept = np.flatnonzero(noisy >= max(1, floor))
        if kept.size == 0:
            return None, None
        first, last = int(kept[0]), int(kept[-1])
        # One level per power-of-two run length (Doob covers every shorter run), and a union
        # over those levels and the two sides.
        levels = int(np.ceil(np.log2(n_bins))) + 1
        prob = DP_BOUNDS_FALSE_BIN_PROB / levels
        level = {2**j: discrete_laplace_sum_tail(noise_scale, 2**j, prob) for j in range(levels)}

        def threshold(run: int) -> float:
            return level[1 << (run - 1).bit_length()]

        k_lo, run_sum = first, 0.0
        for k in range(first - 1, -1, -1):
            run_sum += noisy[k]
            if run_sum >= threshold(first - k):
                k_lo = k
        k_hi, run_sum = last, 0.0
        for k in range(last + 1, n_bins):
            run_sum += noisy[k]
            if run_sum >= threshold(k - last):
                k_hi = k
        span = np.clip(noisy[k_lo : k_hi + 1], 0.0, None)
        total = float(span.sum())
        cdf = np.cumsum(span)
        q_lo, q_hi = DP_BOUNDS_QUANTILES
        top = len(span) - 1
        i_lo = min(int(np.searchsorted(cdf, q_lo * total, side="left")), top)
        i_hi = min(max(int(np.searchsorted(cdf, q_hi * total, side="left")), i_lo), top)
        return k_lo + i_lo, k_lo + i_hi

    def _profile_numeric(
        self,
        dataset: TabularDataset,
        col: str,
        noise_scale: float,
        rng: np.random.Generator,
        sensitivity: float,
    ) -> ColumnProfile:
        """Releases a noisy min/max for a column with no declared public range (2 queries).

        NOTE: min/max over an unbounded column has unbounded sensitivity, so the epsilon
        charged here rests on `self.sensitivity` being a correct assumption. Declare bounds in
        the schema instead — that path is both sound and free.
        """
        # Min and max are real numbers: they go through the integer grid (noisy_real_query),
        # because integer noise added straight to a real min keeps its fractional part
        # (corrected 2026-10-16). Same noise-to-sensitivity ratio, so the same epsilon.
        multiplier = noise_scale / sensitivity
        self.accountant.charge(
            MechanismSpec(
                name="laplace",
                sensitivity=float(grid_sensitivity()),
                noise_scale=multiplier * grid_sensitivity(),
                steps=2,
            ),
            run_id=f"profile_range_{col}",
        )

        s_min, s_max = (int(rng.integers(0, 2**31 - 1)) for _ in range(2))
        dp_min = noisy_real_query(
            float(dataset.df[col].min()), sensitivity, multiplier, "laplace", s_min
        )
        dp_max = max(
            dp_min + 1.0,
            noisy_real_query(
                float(dataset.df[col].max()), sensitivity, multiplier, "laplace", s_max
            ),
        )
        return ColumnProfile(
            name=col,
            dtype="numerical",
            min_val=dp_min,
            max_val=dp_max,
            range_source="noisy-minmax",
        )

    def _profile_categorical(
        self,
        dataset: TabularDataset,
        col: str,
        noise_scale: float,
        rng: np.random.Generator,
        sensitivity: float = 1.0,
        n_categorical: int = 1,
    ) -> ColumnProfile:
        """Releases a DP category domain for a categorical column (1 histogram query).

        A previous version charged epsilon here and then published
        ``dataset.df[col].unique()`` verbatim — the exact, un-noised category domain,
        including any value occurring exactly once. Paying budget and then not applying
        the mechanism is strictly worse than not paying: privacy is spent AND the rare
        values that most identify individuals leak deterministically.

        Categories are now kept only when their noisy count clears a threshold, so a
        value present in a single record is unlikely to survive into the domain.
        """
        self.accountant.charge(
            MechanismSpec(
                name="laplace", sensitivity=sensitivity, noise_scale=noise_scale, steps=1
            ),
            run_id=f"profile_domain_{col}",
        )

        observed = list(dataset.df[col].unique())
        counts = dataset.df[col].value_counts().to_dict()

        seed = int(rng.integers(0, 2**31 - 1))
        noise = sample_discrete_laplace(scale=noise_scale, size=len(observed), seed=seed)

        # The delta-calibrated threshold is the default; the legacy 3-sigma form remains
        # selectable for comparison with pre-research/27 results.
        threshold = (
            self._category_threshold(noise_scale, n_categorical)
            if self.delta_calibrated_threshold
            else self._legacy_category_threshold(noise_scale)
        )

        kept = [
            cat
            for i, cat in enumerate(observed)
            if counts.get(cat, 0) + float(noise[i]) >= threshold
        ]
        suppressed = len(observed) - len(kept)

        # An empty domain is a real possibility at small eps, and what we do about it is a
        # SOUNDNESS question, not a convenience one.
        #
        # A previous version fell back to `max(observed, key=counts.get)` — the exact,
        # un-noised mode of a sensitive column, released with no additional charge. That is
        # an argmax over the raw data; under DP it requires the exponential mechanism. It was
        # measurably not private: on a 4-level column at eps_budget=0.001 it returned the true
        # mode in 196 of 200 seeds (98%), where a correct mechanism must approach
        # data-independence as eps -> 0.
        #
        # The replacement uses the PUBLIC schema domain, which reveals nothing and therefore
        # costs nothing — the same argument the public numeric bounds rest on. If the schema
        # declares no domain there is no sound answer, so this raises rather than guessing.
        if not kept and observed:
            public = self._public_categories(dataset, col)
            if public is not None:
                kept = list(public)
                suppressed = len(observed)
            else:
                raise InsufficientBudgetError(
                    f"Column {col!r}: no category survived the DP threshold at "
                    f"eps_budget={self.eps_budget:g}, and the schema declares no public "
                    f"domain for it.\n"
                    "There is no private way to pick a category here — releasing the most "
                    "frequent one would be an un-noised argmax over the raw data.\n"
                    "Fix by either raising eps_budget, or declaring the public domain: "
                    f"ColumnSpec({col!r}, CATEGORICAL, categories=[...])."
                )

        return ColumnProfile(
            name=col,
            dtype="categorical",
            categories=kept,
            suppressed_categories=suppressed,
        )
