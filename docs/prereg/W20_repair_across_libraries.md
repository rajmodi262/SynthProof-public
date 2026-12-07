# W20: does declaring a public domain remove the leak? (confirmatory)

**Status: written and committed 19 Nov 2026 before any W20 fit was recorded. Smoke test: two fits
per arm on the planted table went to a scratch file outside the repository to check that the
code runs (timing 123 s/fit for dpmm, 29 s/fit for DataSynthesizer). Their outcomes were printed
while checking the code (4 runs, all with the canary excluded), so they are disclosed here and
are not part of W20.**

## Why
W15 certified the leak in libraries that read a column's category list from the data (dpmm MST
δ_LB(1) on the planted table, DataSynthesizer correlated mode on the planted table). Both libraries
document an argument to declare the domain instead. Whether that argument actually closes the
channel had been measured for smartnoise (W14j, W15 `sn_mst_public`) and DPSynth (W14o, W15
`dpsynth_declared`) only. W20 measures it for the other two, with the identical protocol, so the
paper can give a measured fix for every library where a fix exists.

## Design (W15's, unchanged except where stated)
- **Protocol:** `scripts/run_w20.py` calls `run_w15.run_cell` unchanged: same base tables
  (`data/w15_bases/`), canaries, seeds (run i uses W15's seed for run i), inclusion bit,
  appearance rule, 30-minute fit limit, failed-run scoring and Clopper–Pearson analysis.
- **Arms (new, both "control"):**
  - `dpmm_mst_public`: dpmm 0.1.9 MST, ε = 1, `fit(df, domain=...)` with every column's domain
    from `run_w15.public_domain` (categories for categorical columns, lower/upper for numeric).
  - `ds_correlated_public`: DataSynthesizer 0.1.13 correlated mode, ε = 1,
    `attribute_to_is_categorical`, `categorical_attribute_domain_file` and
    `numerical_attribute_ranges` from the same public domain.
  The public domain contains every canary value whether or not the canary is included, exactly as
  W15's controls.
- **Comparators (not re-run):** W15's `dpmm_mst__planted` and `ds_correlated__planted`
  (data-derived, both tested in W15).
- **Cells (4):** dpmm_mst_public × {planted, diabetes}; ds_correlated_public × {planted, texas}.
  Tables are those where the matching library ran within W15's limits (dpmm failed its first 20
  runs on texas; DataSynthesizer takes 6–15 min per fit on adult and diabetes).
- **Runs: 100 per cell (W15: 200).** Changed because the public dpmm arm takes 123 s per fit,
  so 200 runs would exceed the 4-hour cap and leave the cell untested. A cell counts as
  **tested with ≥ 90 completed runs**. The 4-hour cap (summed fit time) and the
  first-20-failures stop rule are W15's.
- **Order:** run before the remaining W17/W18 cells, one cell at a time, never alongside
  synthcity; no cell starts after Sat 21 Nov 2026 06:00 IST (the W17/W18 deadline).

## Predictions (fixed now)
- **R1.** In every tested W20 cell, the categorical channel gives **δ_LB(1) = 0** (W15's Q2 rule).
- **R2.** In every tested W20 cell, the categorical attack's advantage has a 95 % upper bound
  **U1 − L0 ≤ 0.35** (U1: 97.5 % upper bound on P[A | included]; L0: 97.5 % lower bound on
  P[A | excluded]). 0.35 is set from the width of a Clopper–Pearson interval at about 50 runs
  per arm; it is a ceiling on what the runs can show, not an expected value. For R2 a failed run
  is scored the other way round (A = 1 if included, A = 0 if excluded), which is the
  conservative direction for an upper bound; W15's scoring is used for R1 and for L1 − U0.
- **R3.** On the planted table, for both libraries, the W15 data-derived arm's certified
  advantage lower bound (L1 − U0) is **greater than** the W20 public arm's upper bound (U1 − L0):
  the declared domain removes a certified part of the attack advantage.

Each prediction is reported as held / did not hold / not testable (cell untested).

## Not claimed
- That declaring a domain makes a library differentially private: other data-derived
  parameters (row count, rare combinations) are not tested here.
- Anything about dpmm on texas/adult or DataSynthesizer on adult/diabetes (not run).

## Files
`scripts/run_w20.py`, `scripts/analyse_w20.py` (written before any W20 outcome is read),
records `results/w20/w20.jsonl`, summary `results/w20/w20_summary.json`.

## Amendment A1 (2026-11-19 11:40 IST, before any rerun fit; only failure messages were read)
**What happened.** `ds_correlated_public__texas` stopped under the first-20-failures rule: all
24 recorded runs failed with `ValueError: invalid literal for int() with base 10: 'w15_<run>_<hex>'`.
No run completed, so no outcome of this cell was seen.
**Cause (harness defect, not a library finding).** texas's categorical target `PAT_AGE` holds
digit codes ("14", "12"). DataSynthesizer infers its type from the CSV, so it typed the column
`Integer` and then cast every value of the declared category list, including the canary token,
to int. The W15 data-derived arm never passes a domain file, so it was not affected.
**Fix.** In `ds_public`, every categorical column whose declared values include a digit code
gets a one-to-one `v_` prefix in the CSV and in the domain file, removed again from the release.
A relabelling of category names changes nothing DataSynthesizer computes from counts, and the
canary check still compares the original token. planted has no digit-coded categorical column
(`sex`, `city`), so the completed planted cell is unchanged. A first attempt (declaring the
columns `String` via `attribute_to_datatype`) failed in a smoke fit with `KeyError: 1`
(DataSynthesizer reads the CSV back as ints); it was dropped.
**Smoke fits (disclosed).** Fits on run 0's input, outside the records, checked only that a
release is produced; whether the canary appeared was not computed.
**Rerun.** The cell is rerun from run 0 with the same seeds into `results/w20/w20_a1.jsonl`, after
`dpmm_mst_public__diabetes` finishes and before the W17/W18 queue resumes (one cell at a time).
All other rules (100 runs, tested at ≥ 90, 4-hour cap, stop rule, 06:00 Sat deadline) unchanged.
The analysis uses only the A1 records for this cell; the 24 failed runs are reported as superseded.
R1–R3 are unchanged.
