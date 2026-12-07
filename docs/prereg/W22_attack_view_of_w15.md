# W22: the W15 runs read as a membership-inference attack (derived, no new data)

**Status: written 19 Nov 2026, after W15 finished (commit ebc42fe) and before any number below
was computed. W15's summary (δ_LB, L1, U0 per cell) has been seen; the quantities defined here
have not. Label everywhere: DERIVED from W15's committed counts, not a new experiment.**

## Why
A security reviewer reads "δ ≥ 0.75" as abstract. The same W15 runs are a membership-inference
attack with a fixed decision rule, and attack success at a stated false-positive rate is the
form the security literature uses (e.g., Carlini et al.'s TPR at low FPR).

## The attack (fixed in advance, no tuning)
Guess "the canary row was in the training data" if and only if the canary's planted
categorical token appears in the release (W15's A_cat = 1). Numeric channel: the same rule with
A_num. No threshold, no shadow models, no tuning: the rule has one operating point.

## Quantities, per W15 cell and channel (W15 counts n1, x1, n0, x0; failed runs as W15 scores them)
- TPR = x1 / n1, with a two-sided 95 % Clopper–Pearson interval.
- FPR = x0 / n0, with a one-sided 97.5 % Clopper–Pearson upper bound U0 (W15's U0).
- Certified advantage: TPR − FPR ≥ L1 − U0 with joint confidence ≥ 95 % (W15's bound at ε = 0).
- Balanced accuracy (TPR + 1 − FPR) / 2, point estimate.

## What may and may not be said
- May: "with ≥ 95 % confidence the attack's TPR is at least L1 while its FPR is at most U0".
- May not: any FPR below what n0 can support. With n0 ≈ 100 negatives the smallest certifiable
  FPR bound is about 3.6 %; **no claim at FPR = 0.1 % or 1 % is allowed** from these runs.
- Cells W15 marks "not tested" (< 150 completed runs) are listed but carry no claim.
- No prediction is made, so nothing here can "hold" or "fail"; it is a re-expression.

## Files
`scripts/analyse_w22.py` (reads `results/planted_bench/w15_summary.json`, writes
`results/w22/w22_attack.json`), test `tests/test_analyse_w22.py`.
