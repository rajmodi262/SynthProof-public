# Preregistration — W14: a channel-by-channel empirical audit of a DP release artefact

> **Committed 2026-11-04, before any run it governs.** Every result file records this file's
> SHA-256. Amendments go in a separate `W14_channel_audit.amendments.md`, never in place.

## 1. Question

A differentially private release publishes more than its synthetic table: a row count, utility
scores, column bounds, sometimes a seed. Epsilon covers the table. **How much does each published
channel leak about one record, measured, and does the static release-boundary checker
(`synthproof.audit.boundary`) flag exactly the channels that leak beyond the proved epsilon?**

## 2. Instance

- UCI Adult (`load_adult`, declared public schema), columns `age, sex, race, income`.
- `D_out`: 300 rows sampled with `random_state=7` after removing any row identical to the target.
- **Target:** the first row, sorted by (race, sex, income), among Adult rows with `age == 90` whose
  (race, sex, income) combination is the rarest among `age == 90` rows. An outlier, as in
  worst-case auditing.
- `D_in` = `D_out` + target. Holdout: 1000 further Adult rows, disjoint from both, fixed.
- Mechanism: `pairwise`, target epsilon 1, delta 1e-2 (the GDP audits' delta), declared schema.
- 2000 runs per world; run `i` uses seed `i` in `D_in` and `i + 10^6` in `D_out`.

## 3. Channels (one audit each)

| Channel | What the adversary sees | Naive release | Mitigated release |
|---|---|---|---|
| C1 table | summary statistics of the synthetic table | published | published |
| C2 row count | number of rows | `len(D)` exact | declared 300 |
| C3 bounds | min and max of `age` | read from `D` | declared schema bounds |
| C4 seed | whether replaying the generator on `D_in` with the published seed reproduces the release | seed published | seed withheld (adversary replays with its own seed) |
| C5 TRTR | accuracy of a classifier trained on `D`, tested on the holdout | published | not published |
| C6 corr. error | mean absolute difference between the correlation matrices of `D` and the synthetic table | published | not published |
| C7 TSTR | accuracy of a classifier trained on the synthetic table, tested on the holdout | published | published |
| C8 TSTR, holdout member | C7 when the target sits in the **holdout** instead of `D` | published | published |

Utility channels are audited at full precision and rounded to 3 decimals (as commonly printed).
Classifier: scikit-learn `LogisticRegression(max_iter=1000)` on one-hot `sex, race` and `age`,
predicting `income`.

## 4. Estimator

As in W9: GDP lower bound with the held-out threshold (`mu_lower_bound_heldout`), scikit-learn
`GradientBoostingClassifier(random_state=0, n_estimators=60, max_depth=2)` trained on the first
half of each world's runs, alpha 0.05, audited epsilon = `eps_for_mu(mu_emp, 1e-2)`, ceiling
reported. A channel whose value is identical in every run of both worlds is reported as
`mu_emp = 0`; a channel that separates the worlds perfectly reaches the ceiling.

## 5. Predictions (stated now)

- P1: C1 audited epsilon is at or below the proved epsilon.
- P2: in the naive release, C2, C3, C4, C5 and C6 exceed the proved epsilon.
- P3: C7 is at or below the proved epsilon (post-processing of the DP table for a training member).
- P4: C8 exceeds the proved epsilon (the holdout is sensitive data that epsilon does not cover).
- P5: in the mitigated release, every published channel except C8 is at or below the proved
  epsilon.

## 6. Checker agreement (the validation)

For each channel and configuration, the checker's verdict comes from `audit_sheet` on the sheet the
configuration would publish: **outside epsilon** if the corresponding check (C2 RB2, C3 RB6, C4 RB1,
C5–C8 RB4, C1 RB5) reports a leak, is unverifiable, or notes the value as published outside
epsilon; **inside** otherwise. A 2×2 table (checker outside/inside × measured above/at-or-below
the proved epsilon) is reported in full. "The checker is validated" is claimed only if every cell
agrees; every disagreement is reported with its cause.

## 7. Reporting

Every channel and configuration, null or not, in `results/channel_audit/` and a generated table.
A prediction that fails is reported as failed.
