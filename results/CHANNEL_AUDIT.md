# Epsilon covers the table, not the artefact: a channel-by-channel audit (W14, W14b)

Two preregistered runs: **W14**, one configuration in depth (below), and **W14b**, the same audit
over 12 configurations (three datasets, two mechanisms, two target kinds; see
[the extension section](#extension-three-datasets-two-mechanisms-two-targets-w14b)).

<!-- provenance: results/channel_audit/channel_audit.json -->

> **Run 2026-11-04**, preregistered in [`docs/prereg/W14_channel_audit.md`](../docs/prereg/W14_channel_audit.md)
> before the run (the output records its SHA-256). 2000 runs per world, UCI Adult (`age, sex, race,
> income`), 300 training rows, one outlier target record, `pairwise` at target epsilon 1,
> delta 1e-2, GDP lower bound with a held-out threshold. Runner: `python -m scripts.run_channel_audit`.

## What was measured

A DP release publishes more than its synthetic table. Each published channel was handed, on its
own, to the same membership adversary and audited for one record, once as a naive release would
publish it and once with SynthProof's mitigations (declared row count, declared schema bounds,
seed withheld, only held-out utility published). Each audited epsilon is then set beside what the
static checker (`synthproof.audit.boundary.audit_sheet`) says about the sheet that release would
carry.

<!-- BEGIN GENERATED: channel-audit-table -->
| Channel | release | audited eps | rounded to 3 d.p. | above proved eps? | checker says outside eps? | agree |
|---|---|---:|---:|---|---|---|
| C1 synthetic table | naive | 0.000 | | no | no (RB5 note) | yes |
| C1 synthetic table | mitigated | 0.000 | | no | no (RB5 note) | yes |
| C2 row count | naive | 22.442 | | yes | yes (RB2 leak) | yes |
| C2 row count | mitigated | 0.000 | | no | yes (RB2 unverifiable) | **no** |
| C3 column bounds | naive | 22.442 | | yes | yes (RB6 leak) | yes |
| C3 column bounds | mitigated | 0.000 | | no | no (no finding) | yes |
| C4 seed | naive | 10.704 | | yes | yes (RB1 leak) | yes |
| C4 seed | mitigated | 0.000 | | no | no (RB1 note) | yes |
| C5 TRTR accuracy | naive | 22.442 | 22.442 | yes | yes (RB4 leak) | yes |
| C5 TRTR accuracy | mitigated | not published | | | | |
| C6 correlation error vs training data | naive | 0.000 | 0.000 | no | yes (RB4 leak) | **no** |
| C6 correlation error vs training data | mitigated | not published | | | | |
| C7 TSTR on holdout (target in training) | naive | 0.000 | 0.000 | no | yes (RB4 leak) | **no** |
| C7 TSTR on holdout (target in training) | mitigated | 0.000 | 0.000 | no | yes (RB4 note) | **no** |
| C8 TSTR on holdout (target in holdout) | naive | 11.564 | 0.000 | yes | yes (RB4 leak) | yes |
| C8 TSTR on holdout (target in holdout) | mitigated | 11.564 | 0.000 | yes | yes (RB4 note) | yes |

**Proved epsilon 1.0000; ceiling 22.44 at 500 bounded runs per world. Checker against measurement: 10 agree, 0 missed leaks (checker inside, measured above), 4 over-flags (checker outside, measured at or below).**

*Generated from `results/channel_audit/channel_audit.json`; preregistration SHA-256 53bc7065f446...*
<!-- END GENERATED: channel-audit-table -->

## Predictions (fixed before the run)

<!-- BEGIN GENERATED: channel-audit-predictions -->
| prediction | result | verdict |
|---|---|---|
| P1 C1 at or below the proved eps | C1 0.00 vs proved 1.00 | **held** |
| P2 naive C2, C3, C4, C5 and C6 all above it | 4 of 5 above; not detected: C6 | **did not hold** |
| P3 C7 (target in training) at or below it | C7 0.00 | **held** |
| P4 C8 (target in holdout) above it | C8 11.56 at full precision | **held** |
| P5 mitigated: every published channel except C8 at or below it | 5 of 5 at or below | **held** |

*Scored mechanically from `results/channel_audit/channel_audit.json` by `w14_prediction_outcomes` in `scripts/build_results_docs.py`, against section 5 of the preregistration as written.*
<!-- END GENERATED: channel-audit-predictions -->

- **P1 held.** The synthetic table stays inside the proved epsilon.
- **P2 did not hold as preregistered.** It asked for all five naive channels and four were
  detected. Row count, bounds and TRTR reach the instrument's ceiling; the published seed reaches
  well above the proved epsilon. **Correlation error against the
  training data was not detected at this sample size**: one record among 301 moves it by less than
  the noise in the synthetic table. Not detected is not absent; it is a non-private statistic of the
  training data and the checker flags it.
- **P3 held.** Utility measured on a disjoint holdout is post-processing of the DP table for a
  training record and stays inside epsilon.
- **P4 held at full precision.** With the target in the **holdout**, the same utility score leaks
  far beyond epsilon: the holdout is real data that epsilon does not cover. Rounded to three
  decimals, this channel is no longer detected **in this configuration**. W14b shows this does
  not generalise: rounded, it still leaks in 4 of 12 configurations, so rounding is not a
  mitigation.
- **P5 held.** With the mitigations, every published channel except the holdout one is inside
  epsilon.

## The checker against the measurements

**No missed leaks**: every channel measured above the proved epsilon is flagged. The four
over-flags each have a cause. A declared row count cannot be verified from the artefact (RB2 says
so, correctly, and the measurement cannot see the declaration either). The held-out utility flag
(RB4) is wrong for a training record but right for a holdout record, which the C8 row shows
leaking. And correlation error is flagged because it is computed on private data, whether or not
this adversary detects it. The preregistered bar ("validated" only if every cell agrees) is **not**
met, and is not claimed.

## Extension: three datasets, two mechanisms, two targets (W14b)

<!-- provenance: results/channel_audit/ext/ -->

> **Run 2026-11-04**, preregistered in
> [`docs/prereg/W14b_channel_audit_extension.md`](../docs/prereg/W14b_channel_audit_extension.md)
> (committed in `ba90dea` before the first run; every output records the same SHA-256). UCI Adult,
> Bank Marketing and Diabetes 130-US, each reduced to one numeric column, two categorical columns
> and a binary label; `pairwise` and `independent`; an **outlier** target (maximum of the numeric
> column, rarest combination) and a **typical** one (median, most common combination). 1000 runs
> per world, so the ceiling here is 18.84, not 22.44. Runner:
> `python -m scripts.run_channel_audit_ext --all`.

<!-- BEGIN GENERATED: channel-audit-ext-table -->
| dataset | mechanism | target | proved eps | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | mitigated max (C1-C4, C7) | C8 at 3 d.p. | checker: missed / over-flags |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| adult | pairwise | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 9.14 | 18.84 | 0.00 | 0.00 | 10.36 | 0.00 | 0.00 | 0 / 4 |
| adult | pairwise | typical | 1.000 | 0.00 | 18.84 | 0.00 | 13.38 | 18.84 | 0.00 | 0.00 | 9.77 | 0.00 | 0.00 | 0 / 5 |
| adult | independent | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 16.50 | 18.84 | 0.00 | 0.00 | 10.57 | 0.00 | 0.00 | 0 / 4 |
| adult | independent | typical | 1.000 | 0.00 | 18.84 | 0.00 | 11.94 | 18.84 | 0.00 | 0.00 | 13.22 | 0.00 | 0.00 | 0 / 5 |
| bank | pairwise | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 12.05 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 14.54 | 0 / 5 |
| bank | pairwise | typical | 1.000 | 0.00 | 18.84 | 0.00 | 11.24 | 0.00 | 0.00 | 0.00 | 18.84 | 0.00 | 0.00 | 0 / 6 |
| bank | independent | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 13.72 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 16.05 | 0 / 5 |
| bank | independent | typical | 1.000 | 0.00 | 18.84 | 0.00 | 11.34 | 0.00 | 0.00 | 0.00 | 18.84 | 0.00 | 0.00 | 0 / 6 |
| diabetes | pairwise | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 10.73 | 18.84 | 0.00 | 0.00 | 8.43 | 0.00 | 6.06 | 0 / 4 |
| diabetes | pairwise | typical | 1.000 | 0.00 | 18.84 | 0.00 | 10.98 | 0.00 | 0.00 | 0.00 | 10.19 | 0.00 | 0.00 | 0 / 6 |
| diabetes | independent | outlier | 1.000 | 0.00 | 18.84 | 18.84 | 12.28 | 18.84 | 0.00 | 0.00 | 17.04 | 0.00 | 15.03 | 0 / 4 |
| diabetes | independent | typical | 1.000 | 0.00 | 18.84 | 0.00 | 9.14 | 0.00 | 0.00 | 0.00 | 15.99 | 0.00 | 0.00 | 0 / 6 |

**12 of 12 preregistered configurations. Naive form in the C1-C8 columns (audited epsilon). Checker against measurement over every channel and both forms: 0 missed leaks, 60 over-flags.**

*Generated from `results/channel_audit/ext/*.json`; preregistration SHA-256 b29abf2ecbe3...*
<!-- END GENERATED: channel-audit-ext-table -->

<!-- BEGIN GENERATED: channel-audit-ext-predictions -->
| prediction | result | verdict |
|---|---|---|
| E1 C1 at or below proved eps everywhere | 12 of 12 | **held** |
| E2 naive C2 and C4 above it everywhere | 12 of 12 | **held** |
| E3 naive C3 above it for outliers, not for typical targets | outliers 6 of 6; typical 6 of 6 | **held** |
| E4 C8 above it in at least half | 12 of 12 | **held** |
| E5 checker misses no channel measured above it | 0 missed | **held** |
<!-- END GENERATED: channel-audit-ext-predictions -->

**What the extension adds to W14.**

- **The main result replicates in every configuration.** The synthetic table never leaks above the
  proved epsilon. The exact row count and the published seed always do. With the mitigations,
  every channel except the holdout score is at 0.00 in all 12.
- **Data-derived bounds leak for an outlier, not for a typical record**, as predicted: a typical
  record does not move the minimum or maximum. The checker still flags them for a typical record,
  which is right for a checker that cannot know which record is being asked about.
- **The holdout score leaks in all 12 configurations**, whatever the mitigation, because the
  holdout is real data that epsilon does not cover.
- **W14's "rounding to three decimals removes it" does not generalise.** Rounded, the holdout score
  still leaks in 4 of 12 configurations: the outlier targets on Bank and on Diabetes (6.06 to
  16.05). Rounding helps some releases. It is not a mitigation.
- **The model trained on real data (C5) is detected in 6 of 12**: every Adult configuration and the
  Diabetes outliers. On Bank and on the Diabetes typical record, one record does not move this
  adversary's view of the accuracy.

**The checker across all 12.** 0 missed leaks. The 60 over-flags fall into five groups, each with
a stated cause: the declared row count, unverifiable from the artefact (12); correlation error
against the training data, never detected by this adversary (12, as in W14); held-out utility for
a training record, naive and mitigated (24); data bounds for a typical record (6); the real-data
model's accuracy where it was not detected (6). The checker is conservative by design: it reads
one artefact and cannot know which record an adversary targets. The preregistered bar for
"validated" (every cell agrees) is again **not** met, and is not claimed. What the extension
supports is the narrower claim: **across 12 configurations, every channel measured above the
proved epsilon was flagged.**

## Other target epsilons (W14c)

<!-- provenance: results/channel_audit/eps/, results/channel_audit/ext/ -->

> Preregistered in [`docs/prereg/W14c_channel_audit_eps.md`](../docs/prereg/W14c_channel_audit_eps.md)
> before any run (every output records its SHA-256). Adult and Bank Marketing, `pairwise`, the
> outlier and the typical target, target epsilon 0.5, 2, 4 and 8; everything else as in W14b,
> including 1000 runs per world. The epsilon-1 row of each series is the W14b result, not re-run.
> Runner: `python -m scripts.run_channel_audit_ext --sweep` (or `--eps <e>`), run on GitHub's
> runners by a one-off workflow (added in commit cebc55b, removed once the results were in).

<!-- BEGIN GENERATED: channel-audit-eps-table -->
| dataset | target | target eps | proved eps | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 | mitigated max (C1-C4, C7) | C8 at 3 d.p. | C2 minus proved | checker: missed / over-flags |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| adult | outlier | 0.5 | 0.500 | 0.00 | 18.84 | 18.84 | 8.85 | 18.84 | 0.00 | 0.00 | 10.12 | 0.00 | 0.00 | 18.34 | 0 / 4 |
| adult | outlier | 1 (W14b) | 1.000 | 0.00 | 18.84 | 18.84 | 9.14 | 18.84 | 0.00 | 0.00 | 10.36 | 0.00 | 0.00 | 17.84 | 0 / 4 |
| adult | outlier | 2 | 2.000 | 0.00 | 18.84 | 18.84 | 9.64 | 18.84 | 0.00 | 0.00 | 10.05 | 0.00 | 0.00 | 16.85 | 0 / 4 |
| adult | outlier | 4 | 4.000 | 0.00 | 18.84 | 18.84 | 9.77 | 18.84 | 0.00 | 0.00 | 9.00 | 0.00 | 0.00 | 14.85 | 0 / 4 |
| adult | outlier | 8 | 8.000 | 0.52 | 18.84 | 18.84 | 11.06 | 18.84 | 0.00 | 0.00 | 11.15 | 0.52 | 0.00 | 10.85 | 0 / 4 |
| adult | typical | 0.5 | 0.500 | 0.00 | 18.84 | 0.00 | 12.79 | 18.84 | 0.00 | 0.00 | 9.45 | 0.00 | 0.00 | 18.34 | 0 / 5 |
| adult | typical | 1 (W14b) | 1.000 | 0.00 | 18.84 | 0.00 | 13.38 | 18.84 | 0.00 | 0.00 | 9.77 | 0.00 | 0.00 | 17.84 | 0 / 5 |
| adult | typical | 2 | 2.000 | 0.00 | 18.84 | 0.00 | 12.93 | 18.84 | 0.00 | 0.00 | 9.56 | 0.00 | 0.00 | 16.85 | 0 / 5 |
| adult | typical | 4 | 4.000 | 0.00 | 18.84 | 0.00 | 12.65 | 18.84 | 0.00 | 0.00 | 9.56 | 0.00 | 0.00 | 14.85 | 0 / 5 |
| adult | typical | 8 | 8.000 | 0.00 | 18.84 | 0.00 | 12.52 | 18.84 | 0.00 | 0.00 | 9.51 | 0.00 | 0.00 | 10.85 | 0 / 5 |
| bank | outlier | 0.5 | 0.500 | 0.00 | 18.84 | 18.84 | 11.15 | 0.00 | 0.00 | 0.00 | 18.84 | 0.00 | 14.31 | 18.34 | 0 / 5 |
| bank | outlier | 1 (W14b) | 1.000 | 0.00 | 18.84 | 18.84 | 12.05 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 14.54 | 17.84 | 0 / 5 |
| bank | outlier | 2 | 2.000 | 0.00 | 18.84 | 18.84 | 12.40 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 12.77 | 16.85 | 0 / 5 |
| bank | outlier | 4 | 4.000 | 0.00 | 18.84 | 18.84 | 12.28 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 13.55 | 14.85 | 0 / 5 |
| bank | outlier | 8 | 8.000 | 0.00 | 18.84 | 18.84 | 14.10 | 0.00 | 0.00 | 0.00 | 17.75 | 0.00 | 13.07 | 10.85 | 0 / 5 |
| bank | typical | 0.5 | 0.500 | 0.00 | 18.84 | 0.00 | 10.89 | 0.00 | 0.00 | 0.00 | 14.31 | 0.00 | 0.00 | 18.34 | 0 / 6 |
| bank | typical | 1 (W14b) | 1.000 | 0.00 | 18.84 | 0.00 | 11.24 | 0.00 | 0.00 | 0.00 | 18.84 | 0.00 | 0.00 | 17.84 | 0 / 6 |
| bank | typical | 2 | 2.000 | 0.00 | 18.84 | 0.00 | 12.52 | 0.00 | 0.00 | 0.00 | 14.54 | 0.00 | 0.00 | 16.85 | 0 / 6 |
| bank | typical | 4 | 4.000 | 0.00 | 18.84 | 0.00 | 11.73 | 0.00 | 0.00 | 0.00 | 14.31 | 0.00 | 0.00 | 14.85 | 0 / 6 |
| bank | typical | 8 | 8.000 | 0.00 | 18.84 | 0.00 | 11.34 | 0.00 | 0.00 | 0.00 | 14.10 | 0.00 | 0.00 | 10.85 | 0 / 6 |

**16 of 16 preregistered configurations. Naive form in the C1-C8 columns (audited epsilon). Checker against measurement over the W14c configurations, every channel and both forms: 0 missed leaks, 80 over-flags.**

*Ceiling 18.84 at 250 bounded runs per world, the same at every epsilon. Generated from `results/channel_audit/eps/*.json` (epsilon-1 rows from `results/channel_audit/ext/`); preregistration SHA-256 a15e0effbbe5...*
<!-- END GENERATED: channel-audit-eps-table -->

<!-- BEGIN GENERATED: channel-audit-eps-predictions -->
| prediction | result | verdict |
|---|---|---|
| F1 C1 at or below proved eps in every configuration | 16 of 16 | **held** |
| F2 naive C2 and C4 above it in every configuration | 16 of 16 | **held** |
| F3 gap of the deterministic channels to proved eps strictly shrinks as eps grows | 6 of 6 complete series (of 6) | **held** |
| F4 C8 above it in at least half | 16 of 16 | **held** |
| F5 checker misses no channel measured above it | 0 missed | **held** |
<!-- END GENERATED: channel-audit-eps-predictions -->

**What the sweep adds to W14b.** Read every figure from the two generated tables above.

- **All five preregistered predictions held** in all 16 configurations.
- **F3 held for a structural reason, not an informative one.** The naive row count (C2), and the
  data-derived bounds (C3) for an outlier, read the instrument's ceiling at every epsilon, and that
  ceiling depends on the run count alone. As the proved epsilon grows, the gap to a fixed ceiling
  shrinks by construction. It says nothing about these channels' true privacy loss, which the
  ceiling only bounds from below.
- **The synthetic table is detected once:** Adult, outlier target, at the largest epsilon (the C1
  column of that row). It stays below the proved epsilon, so F1 holds; it is the only
  configuration in W14, W14b or W14c where this adversary detected C1 at all.
- **The holdout score (C8) is above the proved epsilon in every configuration, and at three decimals
  it still leaks for every Bank outlier configuration**, as in W14b. Rounding is not a mitigation
  at any epsilon tested.
- **C5 on Bank and C6 everywhere stay undetected by this adversary** at every epsilon.
- **The checker:** no missed leak in any configuration; its over-flags have the same causes as in
  W14b.

## A second adversary (W14d)

<!-- provenance: results/channel_audit/adversary/, results/channel_audit/ext/ -->

> Preregistered in [`docs/prereg/W14d_second_adversary.md`](../docs/prereg/W14d_second_adversary.md)
> before any run (every output records its SHA-256). Per-run channel features were regenerated with
> the W14 and W14b runners' own feature code for W14 and four W14b configurations, at 1000 runs per
> world, and scored by two adversaries on the same runs: the gradient-boosted classifier used so
> far (GB) and a per-channel likelihood-ratio test with a kernel density per feature and world (LR),
> both through the same held-out GDP bound. Runner: `python -m scripts.run_second_adversary --all`,
> run on GitHub's runners by a one-off workflow (added in commit e8394cd, removed after the run).
> The per-run features are stored beside each result.

<!-- BEGIN GENERATED: channel-audit-adversary-table -->
| channel | w14 | adult_independent_outlier | bank_pairwise_outlier | bank_pairwise_typical | diabetes_pairwise_typical | detected by both / GB only / LR only / neither |
|---|---:|---:|---:|---:|---:|---|
| proved eps | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | |
| C1 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C2_naive | 18.84 / 18.84 | 18.84 / 18.84 | 18.84 / 18.84 | 18.84 / 18.84 | 18.84 / 18.84 | 5 / 0 / 0 / 0 |
| C2_mit | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C3_naive | 18.84 / 18.84 | 18.84 / 18.84 | 18.84 / 18.84 | 0.00 / 0.00 | 0.00 / 0.00 | 3 / 0 / 0 / 2 |
| C3_mit | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C4_naive | 9.14 / 9.14 | 16.50 / 16.50 | 12.05 / 12.05 | 11.24 / 11.24 | 10.98 / 10.98 | 5 / 0 / 0 / 0 |
| C4_mit | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C5 | 18.84 / 18.84 | 18.84 / 18.84 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 2 / 0 / 0 / 3 |
| C6 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C7 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C8 | 10.27 / 7.03 | 10.89 / 14.79 | 17.75 / 15.05 | 18.84 / 18.84 | 10.19 / 2.96 | 5 / 0 / 0 / 0 |
| C5_3dp | 18.84 / 18.84 | 18.84 / 18.84 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 2 / 0 / 0 / 3 |
| C6_3dp | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C7_3dp | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0.00 / 0.00 | 0 / 0 / 0 / 5 |
| C8_3dp | 0.00 / 0.00 | 0.00 / 0.00 | 14.54 / 14.54 | 0.00 / 0.00 | 0.00 / 0.00 | 1 / 0 / 0 / 4 |

**5 of 5 preregistered configurations. Each cell: audited epsilon by the gradient-boosted adversary / by the likelihood-ratio adversary, on the same regenerated runs. 'Detected' means above the proved epsilon.**

*Ceiling 18.84 at 250 bounded runs per world. Generated from `results/channel_audit/adversary/*.json`; preregistration SHA-256 67271fb7de5c...*
<!-- END GENERATED: channel-audit-adversary-table -->

<!-- BEGIN GENERATED: channel-audit-adversary-predictions -->
| prediction | result | verdict |
|---|---|---|
| G1 LR adversary does not detect C1 | 5 of 5 | **held** |
| G2 the adversaries agree on C2-C4, naive and mitigated | 30 of 30 | **held** |
| G3 wherever GB detects C8, LR does too | 5 of 5 | **held** |
| G4 regenerated GB results equal the committed W14b results | 55 of 60 channel values bit-identical; 4 differ only below 1e-9 (floating-point rounding); 1 materially different: adult_independent_outlier C8: committed 10.57, regenerated 10.89 | **did not hold** |
| G5 open: does LR detect C6 anywhere, or C5 on Bank or Diabetes? | C6: LR 0 of 5, GB 0 of 5; C5 on Bank/Diabetes: LR 0 of 3, GB 0 of 3 | reported (no direction predicted) |
<!-- END GENERATED: channel-audit-adversary-predictions -->

**What the second adversary adds.** Read every figure from the two generated tables above.

- **G1–G3 held.** The likelihood-ratio adversary detects nothing in the synthetic table, agrees
  with the gradient-boosted one on every deterministic channel, and detects the holdout score
  (C8) wherever the first one does.
- **G4 did not hold.** The regenerated runs reproduce the committed W14b results bit for bit in
  almost every channel, but not all: some differ only in floating-point rounding, and one
  (Adult, `independent`, outlier, C8) differs by more than rounding. The prediction said "equal",
  so it is reported as failed. `INFERENCE:` C8 is the one channel that fits a fresh logistic
  regression on a fresh synthetic table in every run, so it is the most exposed to floating-point
  differences between the machine that produced the committed file and the CI runner; this is
  unverified. `CONFIDENCE: low`.
- **C6 (correlation error against the training data) is not detected by either adversary**, in
  any configuration, and **neither adversary detects C5 on Bank or Diabetes** (G5, reported, no
  direction predicted). This rules out one specific weakness of the first adversary (a
  boosted classifier missing a simple shift in a scalar), not every adversary. It does not show
  that these channels carry no signal: both are computed from the private training data, and the checker
  flags them for that reason.
- **Neither adversary is uniformly stronger.** On C8 the likelihood-ratio adversary reads higher
  in one configuration and lower in others (the C8 row). Different constructions see different
  amounts of the same signal, which is why "not detected" is always "not detected by this
  adversary".

## Limits

W14 alone covers one dataset, one mechanism, one target record and epsilon 1; W14b widens that to
three datasets, two mechanisms and two targets, at epsilon 1; W14c repeats Adult and Bank with
`pairwise` at epsilon 0.5, 2, 4 and 8. The adversary is a gradient-boosted classifier on
per-channel features; W14d adds a likelihood-ratio adversary on W14 and four W14b configurations
(at epsilon 1 only), and neither detects C6. A stronger adversary than both could.
Deterministic channels reach the ceiling of the run count, so their audited value is a floor
set by the instrument, not the channel's true privacy loss.
