# Preregistration — W14d: a second, differently built adversary for the channel audit

> **Committed 2026-11-05, before any W14d run.** Every channel audit so far (W14, W14b) used one
> adversary: a gradient-boosted classifier on each channel's per-run features
> (`scripts/run_channel_audit.py::audit`). Two channels were never detected by it: C6 (correlation
> error against the training data) anywhere, and C5 (accuracy of a model trained on the real data)
> on Bank. Either the channels carry no detectable signal at these sample sizes, or that adversary
> misses it. This study re-scores the same channels with a second adversary built differently.
> Each result file records this file's SHA-256. Amendments go in a separate file.

## The second adversary

A per-channel **likelihood-ratio test**. For a channel with per-run feature vector `x`:

- The runs of each world are split by position, as for the first adversary: the first half is
  used to fit, the second half is scored.
- On the fitting half, each feature's distribution is estimated separately in the IN and the OUT
  world with a one-dimensional Gaussian kernel density estimate (bandwidth by Silverman's rule on
  the pooled fitting values of that feature, with a floor so that a feature constant in both worlds
  gets a finite bandwidth).
- A run's score is the sum over the channel's features of `log f_in(x_j) - log f_out(x_j)` (the
  features are treated as independent; that is a modelling choice of this adversary, not a claim).
- The scored half goes to the same bound as the first adversary: `mu_lower_bound_heldout`
  (threshold chosen on the first part of the scores, bounded on the rest), alpha 0.05, converted to
  epsilon at delta 1e-2 with `eps_for_mu`.

It shares nothing with the first adversary but the features and the bound: it is generative
(densities per world) where the first is discriminative (a boosted classifier), and it has no
interactions between features.

## Data

Per-run channel features are not stored by the W14 or W14b runners, so they are regenerated with
the runners' own feature code, unchanged, and both adversaries score the **same** regenerated runs:

| configuration | why |
|---|---|
| W14: Adult, `pairwise`, outlier (W14's instance and features) | the original audit |
| W14b: Adult, `independent`, outlier | C5 detected by the first adversary |
| W14b: Bank, `pairwise`, outlier | C5 not detected on Bank |
| W14b: Bank, `pairwise`, typical | C5 not detected on Bank |
| W14b: Diabetes, `pairwise`, typical | C5 not detected |

- 1000 runs per world for all five (W14 itself ran 2000; its regenerated audit is at 1000).
- W14b configurations use W14b's seeds, so the first adversary's result on the regenerated
  features is expected to equal the committed W14b result.
- Channels: C1, C2, C3, C4 (naive and mitigated), C5–C8, and C5–C8 at three decimals, as in
  W14/W14b. The per-run features are stored in `results/channel_audit/adversary/`.

## Predictions

- G1: the likelihood-ratio adversary does not detect C1: in all 5 configurations its audited
  epsilon is at or below the proved epsilon.
- G2: on the deterministic channels — C2, C3 and C4, naive and mitigated — the two adversaries
  agree in every configuration on whether the channel is above the proved epsilon.
- G3: wherever the first adversary detects C8 (target in the holdout, full precision), the second
  does too.
- G4: on the four W14b configurations, the first adversary's results on the regenerated features
  equal the committed W14b results (the regeneration reproduces them).
- G5 (open question, no direction predicted): whether the second adversary detects C6 in any
  configuration, and C5 in any Bank or Diabetes configuration. Reported either way.

## Reporting

Every channel of all 5 configurations, scored by both adversaries, in a generated comparison table
in `results/CHANNEL_AUDIT.md` with a generated, mechanical check of G1–G4 and the G5 outcome. A
channel detected by neither adversary is reported as "not detected by either adversary", never as
safe or absent. A prediction that does not hold is reported as not holding.
