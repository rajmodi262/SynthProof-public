# W28: a suppression threshold moves the structural zero to its boundary

**Status: PREREGISTERED 22 Nov 2026, before any W28 fit.** Runner: `scripts/run_w28.py`
(test: `tests/test_run_w28.py`).

## Claim to test

Tools "protect" rare values by suppressing a category held by fewer than k rows. The suppression
does not remove the structural zero; it moves it.

- Take a value held by exactly k rows.
- With all k holders present, the value is eligible.
- With one holder removed, its count is k − 1 and it is suppressed, so it can never appear.

So the value's appearance certifies that the removed holder was present. Any deterministic
threshold leaves this boundary. A random threshold leaves it at the threshold's minimum.

## Real case, read in source on 22 Nov

In mostlyai-engine 2.4.0's default call without DP (value protection on), a category is kept iff
its count is at least a threshold drawn uniformly from {5, 6, 7}. See
`_encoding_types/tabular/categorical.py:79` and `_common.py:get_stochastic_rare_threshold`.

- A value held by exactly 5 rows is kept with probability 1/3.
- With one holder removed (count 4), it is never kept.

## Design

As W25 (`run_w15.run_cell`, Clopper–Pearson at α/2 each, failures scored against the claim), with
these changes:

- **Target.** A value held by exactly k rows of the W25 base, drawn uniformly per run (seed
  20263200 + r).
- **Inclusion.** B ~ Bernoulli(1/2) from the same generator. If B = 1, the base. If B = 0, the
  base without one holder, chosen uniformly from the same generator.
- **Event.** The value appears in the release's target column.
- **Configurations and k** (200 runs per cell, fit seed 20263300 + r):

| Configuration | What it is | k values | Boundary cell (predicted leak) |
|---|---|---|---|
| `mostly_vp` | mostlyai-engine 2.4.0, `TabularARGN()` default, no DP, value protection on | 1, 5, 8 | k = 5 |
| `ref_supp10` | Reference pipeline: categories held by fewer than 10 rows recoded to a public token, then smartnoise-synth `mst` at ε = 1 on its declared-list path | 1, 10 | k = 10 |

The k = 1 and k = 8 cells, and ref k = 1, are controls:

- **k = 1.** Suppressed on both sides, so it never appears.
- **k = 8.** Kept on both sides, so it appears whether or not the holder is in.

That gives 15 cells: 5 configuration × k pairs on each of 3 tables. Records go to
`results/w28/w28.jsonl`.

**Time rules** are as W25, including the single-attempt rule. mostlyai batches run with
`LOKY_MAX_CPU_COUNT=4` and orphaned workers are cleaned up (W25 crash note), on the GPU.

## Predictions (fixed now)

- **T1.** `mostly_vp` at k = 5 certifies δ_LB(1) > 10⁻³ on every tested table.
- **T2.** `ref_supp10` at k = 10 certifies δ_LB(1) > 10⁻³ on every tested table.
- **T3.** Every tested control cell certifies δ_LB(1) = 0.
- **T4.** In the boundary cells, no excluded target's value appears.

## Reading

- **mostlyai's non-DP mode claims no DP.** A positive bound shows its rare-value protection gives
  no (ε, δ) guarantee with δ below the bound for the k-th holder of a value. That person's
  membership is visible.
- **`ref_supp10` would be presented as ε = 1 DP synthesis**, and a positive bound contradicts that
  claim. The point is that "suppress rare categories, then run DP" is not DP, however high k is.

## Pilot

Up to 2 fits per configuration, for timing only, recorded to `results/w28/w28_pilot.jsonl` and
never analysed. If a cell cannot reach 150 runs within its cap, an amendment is committed before
the full run.
