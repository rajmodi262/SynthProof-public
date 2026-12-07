# W23 — Why does mostlyai-engine release a one-record category? (exploratory diagnostic)

Written 21 Nov 2026 before any W23 run. Exploratory: it explains a failed W18 prediction (E1) and
is reported as exploratory, never as a confirmatory result.

## Background (from committed results and the installed source, read before writing)
- W18 cell `mostly_argn__planted` (mostlyai-engine 2.4.0, TabularARGN, DP mode, max_epsilon = 1,
  all else default): the categorical canary token appeared in 31 of 109 included runs and 0 of 91
  excluded runs; certified delta_LB(1) = 0.094.
- On the default call a string column is encoded `TABULAR_CATEGORICAL` (`splitting.py:48-54`).
  `analyze_reduce_categorical` (`_encoding_types/tabular/categorical.py:62-95`) keeps only the
  categories returned by `dp_non_rare(cnt_values, value_protection_epsilon, threshold=5)`, which
  adds Laplace(1/eps) noise to each count, truncates to an integer and keeps counts >= 5
  (`_common.py:812-847`). Values outside the kept list are encoded as the unknown token, whose
  generation probability is fixed at 0 (`_tabular/generation.py:446-470`).
- For a count of 1 at value_protection_epsilon = 1, the noisy count reaches 5 only when the noise is
  at least 4: probability 0.5 * e^-4, about 0.009. That cannot explain 31/109 (about 0.28).

## Question
Where does the token come from when it appears: from the category list (the selection let it in),
or from another path?

## Design
- Same table, canary function, seeds and release size as W18 (`run_w15.canary`, `input_table`,
  `base_table("planted")`, fit seed 20261900 + run, 2,000 rows), mostlyai-engine 2.4.0, CPU.
- Only runs whose canary is included: the first 30 run indices r >= 0 with `canary(r).included`.
- Four conditions, the same 30 runs each (120 fits):
  - C0 default: `DifferentialPrivacyConfig(max_epsilon=1.0)` (W18's configuration, A5 form).
  - C1 strict selection: as C0 with `value_protection_epsilon = 10` (noise scale 0.1; a count of 1
    can essentially never reach 5).
  - C2 loose selection: as C0 with `value_protection_epsilon = 0.25`.
  - C3 no protection: as C0 with `value_protection = False` on TabularARGN.
- Recorded per fit: whether the token is in the fitted model's categorical codes for `city`
  (read from the workspace statistics), whether it appears in the release, how many released rows
  carry it, and seconds. Failures are recorded, not retried.

## Expectations (exploratory, stated in advance; not scored as confirmatory predictions)
- D1. If the selection is the path: appearance in C1 falls to about 0, and in every run where the
  token appears it is also in the codes.
- D2. If the token appears in runs where it is NOT in the codes, the leak comes from a path other
  than the category list, and C1 will not remove it.
- D3. C3 shows the token in the codes in all 30 runs (no protection), as a positive check of the
  recording.

## Limits
- 30 included runs per condition give a rough rate only (a 95% interval of about +/- 0.17 at 0.3).
- No excluded runs, so no delta bound is computed here; W18 already certifies the bound.
- One version (2.4.0), one table, CPU.
