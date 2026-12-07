# W14k — is "a smaller epsilon releases more" general, and does it approach a predictable limit?

**Preregistration. Written and committed before any fit of this experiment is run.**
Date: 2026-11-12. Runner (written after this file is committed): `scripts/run_library_sweep.py`.
Results: `results/planted_bench/library_sweep.json`.

## Why

W14j found, for smartnoise-synth `mst` on its default path, that the share of released rows
carrying a name held by one person falls as the stated epsilon rises (S3 held), from far above
the input's share at epsilon 0.1. The explanation offered was general: when a category list is
read from the data, less budget means noisier counts, the samples spread more evenly over the
list, and one-person values are amplified. If that is right, (1) other libraries that read their
domain from the data should show the same direction, and (2) as epsilon goes to zero the share
should approach the uniform limit: planted names divided by all names in the table's list.

## Fixed design

- Tables, seeds, release size and scoring exactly as in W14j: the committed pair
  `data/planted/planted_{A,B}.csv`, seeds 20261111, 20261112, 20261113, 6 releases per cell and
  epsilon, 2,000 rows, `plantedbench.score.measure`. Each table has 18 distinct city names, 10 of
  them planted (held by one row), so the input share of rows with a planted name is 10 of 2,000
  and the uniform limit is 10 of 18.
- Existing environments only (`envs/dpmmvenv`, `envs/scvenv`, `envs/snvenv`); nothing is installed.
- **Cells, all on the default path as run in W14g** (same calls, only epsilon changes):
  - dpmm 0.1.9 `mst` (`n_jobs=1`, the Windows integer shim of W14g amendment A4);
  - synthcity 0.2.12 `privbayes`;
  - each at epsilon in {0.1, 0.3, 1, 3, 10, 30}.
- **Limit cell:** smartnoise-synth 1.0.8 `mst`, default path as in W14j, at epsilon 0.01 only.
- A fit that has not returned after 30 minutes is stopped and recorded as "did not run". Every
  failure is reported. One library at a time.

## Predictions

- **K1.** In both library cells, at every epsilon, every release contains at least one own
  planted value and no decoy value.
- **K2.** In both library cells, the Spearman rank correlation between epsilon and the mean share
  of rows carrying a planted city name is negative, and at epsilon 0.1 that mean share is at
  least five times the input's share.
- **K3.** For smartnoise-synth `mst` at epsilon 0.01, the mean share is larger than the W14j
  value at epsilon 0.1 (0.3637 in `results/planted_bench/repair_and_sweep.json`) and within 0.10
  of the uniform limit 10/18.
- **K4 (reported, no direction predicted).** The epsilon at which the mean number of distinct own
  planted values per release is largest, per cell. W14j's S2 predicted the smallest epsilon and
  did not hold.

A prediction that does not hold is reported as not held. A cell in which a library fails at an
epsilon is reported with its error and makes the predictions about that cell "not testable".

## Not claimed

Two more cells and one extra point; one pair of tables. This does not test whether any of these
libraries satisfies differential privacy; it tests one explanation of one observed direction.
