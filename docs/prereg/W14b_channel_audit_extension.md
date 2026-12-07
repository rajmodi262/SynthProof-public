# Preregistration — W14b: the channel audit across datasets, mechanisms and target records

> **Committed 2026-11-04, after W14 and before any W14b run.** W14 (`W14_channel_audit.md`) ran one
> dataset, one mechanism and one target. This extension asks whether its findings hold beyond that
> single case. Each result file records this file's SHA-256. Amendments go in a separate file.

## Design

Same channels (C1–C8), same estimator (GDP lower bound, held-out threshold, alpha 0.05,
delta 1e-2), same naive and mitigated releases, same checker mapping as W14. Changes:

| | W14 | W14b |
|---|---|---|
| Datasets | Adult | Adult; Bank Marketing (`age`, `marital`, `housing` → `y`); Diabetes 130 (`num_medications`, `gender`, `race` → `readmitted`) |
| Mechanisms | pairwise | pairwise, independent |
| Target | outlier | outlier; **typical** |
| Runs per world | 2000 | 1000 (runtime) |

- Columns per dataset: one numeric column, two categorical columns and a binary label, from the
  dataset's declared schema.
- **Outlier target:** among rows whose numeric value equals the column maximum, the rarest
  (categorical, categorical, label) combination; the first such row by sort order.
- **Typical target:** among rows whose numeric value equals the column median, the most common
  combination; the first such row.
- 300 training rows (`random_state=7`), 1000 holdout rows (`random_state=8`), synthetic size 300,
  target epsilon 1.
- C1 table statistics: share of synthetic rows within 5% of the schema range of the target's
  numeric value and matching its categories; share above the training data's 95th percentile;
  category marginals.

## Predictions

- E1: in every configuration, C1 (synthetic table) is at or below the proved epsilon.
- E2: in every configuration, the naive exact row count (C2) and published seed (C4) exceed it.
- E3: naive data-derived bounds (C3) exceed it for **outlier** targets and do **not** for typical
  targets (a typical record does not move the minimum or maximum).
- E4: C8 (target in the holdout, full precision) exceeds it in at least half of the configurations.
- E5: across all configurations, the checker misses no channel measured above the proved epsilon.

## Reporting

All 12 configurations, every channel, in `results/channel_audit/` and one generated table with the
per-configuration checker agreement. Failed predictions are reported as failed.
