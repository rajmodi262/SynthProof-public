# W30: the certified-delta study at 20,000 rows and on the full tables

**Status: PREREGISTERED 24 Nov 2026, before any W30 run (pilot included).** Runner
`scripts/run_w30.py` (a thin wrapper over `scripts/run_w15.py`, as W24 and W25 are), driver
`scripts/run_w30.sh`, analysis `scripts/analyse_w30.py`. All three are committed after this file
and before any fit.

## Why

A reviewer can say that W15's 2,000-row tables are toy inputs, and that its 200 runs per cell stop
the certified curves near epsilon = 3.5. W24 showed for one cell that more runs extend the curve.
W30 asks whether the leak itself survives when the private table is 10 to 50 times larger, and
extends the curves with more runs where fits are cheap.

## Design

Everything is W15's protocol (`run_w15.py`, unchanged code path), with these differences only:

- **Tables and sizes.** The two W15 tables that have close to 100,000 source rows: `texas` and
  `diabetes` (same loaders, same categorical and numeric targets as W15). Two sizes each:
  - `<table>_20k`: a 20,000-row sample (base seed 20263200);
  - `<table>_full`: every row the W15 loader returns (exact count written to the base's dtypes
    file and to every record as `input_rows`).
- **Release size = input size** (the base table's row count). W15 used 2,000 = its input size; a
  fixed 2,000-row release from a 100,000-row input would make appearance rarer for a reason that
  has nothing to do with the domain. `run_w15.ROWS` and the W14g runners' `ROWS` are set to it.
- **Fresh seeds:** canary seed 20263000 + run, fit seed 20263100 + run. No W15 run is repeated.
- **Cells (10).**
  - Derived (default path): `sn_mst` (smartnoise-synth 1.0.8 MST) and `dpsynth_derived`, each on
    `texas_20k`, `texas_full`, `diabetes_20k`, `diabetes_full`.
  - Controls: `sn_mst_public__texas_full`, `ref_dphist__texas_full`.
- **Not run, and why (fixed now):** `sc_privbayes` (one synthcity fit took about 9 GB at 2,000 rows
  and froze the laptop on 18 Nov); `dpmm_mst` and `ds_correlated` (at 2,000 rows their fits on
  these tables already failed or ran out the W15 cell cap, so they cannot finish at 10 to 50 times
  the rows on this laptop). The paper lists them as not tested at scale.
- **epsilon = 1**, library default delta, as W15.

## Pilot (timing only) and runs per cell

- Before any scored run, `run_w30.py --pilot` fits **5 runs of every cell** with separate seeds
  (canary 20263900 + run, fit 20263950 + run) into `results/w30/w30_pilot.jsonl`. The pilot prints
  seconds only. No analysis reads the pilot file; its outcomes are never looked at or reported.
- From the pilot median fit time `t` of each cell, the run count is fixed by this rule:
  `R = min(1000, max(200, 100 * floor(7200 / (100 * t))))` (about 2 hours of fits per cell, never
  fewer than W15's 200 runs, never more than 1,000).
- A cell with `200 * t > 3 hours` is **not run** and is reported as "not tested: too slow".
- The R values are written into `run_w30.py` and committed in `W30_scale.amendments.md` (A1)
  before the first scored run. The rule above leaves no choice, so A1 only records numbers.

## Time and stopping rules

- 30-minute limit per fit, one attempt (W18 A6 rule); 5-crash stop; W15's 20-failure stop.
- Cell cap: **3 hours** of summed fit time (`CELL_SECONDS`).
- A cell is **tested** if at least 150 runs complete (W15's rule).
- One heavy job at a time on the laptop; nothing else runs alongside. dpsynth cells run in the
  `dpsynth-audit` container, as in W15 and W25.

## Predictions (fixed now)

Statistics as W15: Clopper-Pearson at alpha/2 = 0.025 per side; failed runs count against the
prediction (A = 0 if included, A = 1 if excluded). All on the categorical channel.

- **S1.** Every tested derived cell has delta_LB(1) > 1e-3 (W15's Q1 threshold).
- **S2.** In every tested derived cell, no excluded canary appears (`x0_completed = 0`).
- **S3.** Every tested control has delta_LB(1) = 0.
- **S4.** Every tested derived cell with at least 600 completed runs has delta_LB(3) > 0.
- **S5 (scale).** For each derived configuration and table tested at the full size, the included
  appearance rate x1/n1 is at least W15's rate for the same configuration and table at 2,000 rows
  (from `results/planted_bench/w15_summary.json`) minus 0.10.

If S1, S2 and S5 hold, the leak does not shrink with table size up to the full tables. If S5 fails,
the paper reports that the leak weakens with size, with the measured rates.

## Reported without a prediction

- The largest epsilon with delta_LB > 0 per cell (`ln(L1 / U0)`), the curves, the numeric channel.
- Median fit time per cell and size.
- x1/n1 at 20k and full next to W15's 2,000-row value.

## Not claimed

- Nothing about the libraries that were not run at scale (listed above).
- Nothing about tables larger than the full source tables (about 100,000 rows).

## Amendment rule

Any change after this commit goes into `W30_scale.amendments.md` with a date, before the runs it
affects. A1 (the R values) is expected; nothing else is.
