# Preregistration — W14c: the channel audit at other target epsilons

> **Committed 2026-11-05, before any W14c run.** W14 (`W14_channel_audit.md`) and W14b
> (`W14b_channel_audit_extension.md`) audited every channel at target epsilon 1 only. This sweep
> asks whether their findings hold at smaller and larger budgets. Each result file records this
> file's SHA-256. Amendments go in a separate file.

## Design

Same channels (C1–C8), same estimator (GDP lower bound, held-out threshold, alpha 0.05,
delta 1e-2), same adversary (`scripts/run_channel_audit.py::audit`, gradient-boosted classifier on
the per-run channel features), same naive and mitigated releases, same checker mapping
(`checker_verdicts`), same instance construction (`scripts/run_channel_audit_ext.py::instance`) as
W14b. Changes:

| | W14b | W14c |
|---|---|---|
| Datasets | Adult; Bank Marketing; Diabetes 130 | Adult; Bank Marketing |
| Mechanisms | pairwise, independent | pairwise |
| Target | outlier; typical | outlier; typical |
| Target epsilon | 1 | **0.5, 2, 4, 8** |
| Runs per world | 1000 | 1000 |

- 16 configurations: 2 datasets x 1 mechanism x 2 targets x 4 epsilons.
- Everything that W14b ties to the budget scales with the target epsilon `e`, by the same rule:
  the accountant's cap is `1.05 e`, the domain profiler's share is `0.02 e`, and the generator is
  fitted to `target_eps = e`. Seeds are W14b's, per run index.
- Runner: `python -m scripts.run_channel_audit_ext --eps <e>` (default 1.0 leaves W14b's code path
  and output unchanged). Output: `results/channel_audit/eps/{dataset}_{mechanism}_{target}_eps{e}.json`.
- The epsilon-1 point of each of the 4 (dataset, target) series is the existing W14b result, read
  from `results/channel_audit/ext/` and labelled as W14b; it is not re-run.
- "Above the proved epsilon" means the audited lower bound exceeds the proved epsilon of the same
  configuration (`eps_emp > proved_eps`), exactly as in W14 and W14b.
- The instrument ceiling depends on the run count only, so it is the same at every epsilon. A
  deterministic channel reads that ceiling, which is a floor set by the instrument.

## Predictions

- F1: in all 16 configurations, C1 (synthetic table) is at or below the proved epsilon.
- F2: in all 16 configurations, the naive exact row count (C2) and the published seed (C4) are
  above the proved epsilon.
- F3: for the deterministic channels — naive C2 in every series, and naive C3 in the outlier
  series — the gap between the audited epsilon and the proved epsilon shrinks as the target
  epsilon grows: for each (dataset, target) series it is strictly decreasing over 0.5, 2, 4, 8.
- F4: C8 (target in the holdout, full precision) is above the proved epsilon in at least half of
  the 16 configurations.
- F5: across all 16 configurations and both release forms, the checker misses no channel measured
  above the proved epsilon.

Reported but not predicted: C3 for typical targets, C5, C6, C7, C8 at three decimals, and the
checker's over-flags.

## Reporting

All 16 configurations, every channel, in `results/channel_audit/eps/`, a generated table and a
generated, mechanical check of F1–F5 in `results/CHANNEL_AUDIT.md`. A prediction that does not hold
is reported as not holding. A partial set of configurations is labelled partial, not a verdict.
