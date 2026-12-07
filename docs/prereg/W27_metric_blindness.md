# W27: are the privacy metrics practitioners use blind to the leak?

**Status: PREREGISTERED 22 Nov 2026, before any W27 release or metric run.** Runner:
`scripts/run_w27.py`.

## Why

W25 certified that smartnoise-synth `mst` on its default path leaks real one-person values,
with δ_LB(1) = 0.726–0.789. The same mechanism with public category lists certifies 0.
Practitioners judge synthetic data with release-level privacy metrics:

- distance to closest record;
- SDMetrics' privacy scores;
- anonymeter's singling-out and inference risks.

Vendors present such checks as verification, for example SDV's "trust-but-verify" (DataCebo
blog, read 22 Nov). W27 asks whether those metrics can tell a release that leaks from one that
cannot.

## Design

- **Tables.** The W25 bases. Each has a 2,000-row holdout from the same source, disjoint from the
  base (seed 20263400; checked to reproduce the base exactly). The holdout serves as unseen real
  data where a metric needs it.
- **Releases.** For each table and i = 0..19:
  - one natural one-person target is drawn from the W25 pool (seed 20263600 + i) and always
    included;
  - one release of 2,000 rows is made from each configuration, with seed 20263500 + i.
  - `sn_mst` is the data-derived list, a certified leak in W25. `sn_mst_public` uses public lists
    and certifies 0 in W25.
  - That gives 120 releases, saved under `results/w27/releases/` with a manifest recording whether
    the target's value is in the release.
- **Metrics** (`envs/w27_metrics`; sdmetrics and anonymeter from PyPI, newest on 22 Nov), each
  computed between the base and the release:
  1. SDMetrics `DCRBaselineProtection`; higher means more private.
  2. SDMetrics `DCROverfittingProtection`, with the holdout; higher means more private.
  3. SDMetrics `NewRowSynthesis`; higher means more private.
  4. anonymeter `SinglingOutEvaluator`, univariate mode, 300 attacks, holdout as control; risk,
     where higher means less private.
  5. anonymeter `InferenceEvaluator`, secret = the target column, every other column auxiliary,
     300 attacks, holdout as control; risk, where higher means less private.

  Numeric columns of a release are rounded to integers, as the base's are.

## Prediction (fixed now)

**M1.** No metric separates the leaking releases from the certified-private ones. For each of
the 5 metrics × 3 tables, a one-sided Mann–Whitney U test checks whether the 20 `sn_mst`
releases score as less private than the 20 `sn_mst_public` releases, at α = 0.05/15
(Bonferroni). M1 holds if none of the 15 tests rejects.

## Reported without a prediction

- The share of `sn_mst` releases that contain the included target's one-person value.
- Every metric's mean and range per configuration and table.

## Why M1 is expected

A metric sees one release. The leak is a property of how the release depends on one person's
membership (W25: the value appears when the person is in and never when they are out). A public
list can put the same value in a release without any leak. If M1 fails for some metric, that
metric does see a difference, and the paper reports which.

## Not claimed

- Nothing about how these metrics behave on other leak types.
- Nothing about SDV's `measure_differential_privacy` itself. It trains its own synthesizers and
  cannot score an external release, so it is not run.
