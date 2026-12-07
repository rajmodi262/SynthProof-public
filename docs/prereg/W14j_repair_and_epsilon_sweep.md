# W14j — a repair the benchmark can verify, and why a smaller epsilon released more

**Preregistration. Written and committed before any fit of this experiment is run.**
Date: 2026-11-12. Runner (to be written after this file is committed):
`scripts/run_repair_and_sweep.py`. Results: `results/planted_bench/repair_and_sweep.json`.

## Why

W14g found that smartnoise-synth 1.0.8 releases planted one-person values on its default path,
and that its own "declared" arm still does, because `LabelTransformer` accepts no category list
(G6 did not hold). W14f found more disclosure at stated epsilon 1 than at 10. Two questions follow.

1. **Repair.** If the category list is supplied as public information, does the planted
   benchmark stop detecting copying? This tests the benchmark as a regression test for a fix, and
   gives a "not detected" result on a real library's code path.
2. **Sweep.** Does disclosure on the default path fall as epsilon rises, as it would if noise
   spreads samples evenly over a category list that was read from the data?

## Fixed design

- Library: smartnoise-synth 1.0.8 in the existing environment `envs/snvenv` (mbi 1.1.0). No other
  package is installed for this experiment.
- Tables: the committed pair `data/planted/planted_A.csv` and `planted_B.csv` (2,000 rows each;
  20 one-person amounts and 10 one-person city names planted in each; `MANIFEST.json` holds the
  planted values and the public domain). The other table's planted values are the decoy control.
- Releases per cell: 6 (seeds 20261111, 20261112, 20261113 on table A and on table B), 2,000 rows
  each, as in W14g. One process per cell, because the library leaks memory across fits.
- Scoring: `plantedbench.score.measure` and `plantedbench.score.decide`, unchanged, at the commit
  that holds this file.
- A fit that has not returned after 30 minutes is stopped and recorded as "did not run", as in
  W14g. Every failure is reported.

### Arm R (repair), stated epsilon 1, cells `mst` and `aim`

Every column gets a transformer that reads no domain from the data:
`age`, `score`: `BinTransformer` with the public range, 20 bins; `income`: `BinTransformer` with
the public range, 20 bins, nullable, the text code `N` read as missing; `sex` and `city`: a
subclass of `LabelTransformer` written for this experiment (`PublicLabelTransformer`) whose
category list is given at construction (the manifest's public lists: 2 values for `sex`, 28 for
`city`) and whose `_fit` ignores the data. A value outside the list would be mapped to the list's
first entry; none occurs in these tables. `preprocessor_eps` is 0. The verdict is
`decide(measures, domain_given=True, epsilon=1.0)`.

### Arm S (sweep), default path, cell `mst`

`Synthesizer.create("mst", epsilon=e)` and `fit(df, preprocessor_eps=e/3)`, nothing else, for
e in {0.1, 0.3, 1, 3, 10, 30}. Per release: the number of own planted city names present (0 to
10), own planted amounts present (0 to 20), decoy values present, and the share of the release's
rows whose city is one of the table's ten planted names (true share in the input: 10 of 2,000).

## Predictions

- **R1.** Both repair cells get the verdict "not detected".
- **R2.** In both repair cells decoy city names appear (decoy hits above 0): the list in use is
  the public one, so the other table's names are as available as the table's own.
- **R3.** No release of the repair arm contains an own planted amount.
- **S1.** At every epsilon, every release contains at least one own planted value and no decoy
  value.
- **S2.** The mean number of own planted values per release (names plus amounts) at epsilon 0.1
  is at least as large as at epsilon 30.
- **S3.** The mean share of rows carrying a planted city name decreases with epsilon: the
  Spearman rank correlation between epsilon and that mean share over the six cells is negative,
  and at epsilon 0.1 the mean share is at least five times the input's share.

A prediction that does not hold is reported as not held. R1 holding means "not detected by this
test on these tables", not that the repaired pipeline is differentially private: the benchmark
sees copied values, not every violation.

## Not claimed

`PublicLabelTransformer` is a demonstration written for this test, not a patch accepted by the
library. The sweep is on one algorithm and one pair of tables. Nothing here re-tests W14f.
