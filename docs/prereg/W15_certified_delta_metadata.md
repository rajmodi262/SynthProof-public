# W15 — certified lower bounds on δ for data-derived metadata (confirmatory)

**Status: DRAFT, 18 Nov 2026. Not yet approved, not yet committed. No W15 run may start before
the guide approves this file and its commit hash is recorded below.**
Committed `c2189ca` (prereg, analysis, runner, driver together) on 18 Nov 2026, before any W15
fit on real data, on the user's standing instruction to proceed; the guide's review is pending
and is recorded here when it happens. Smoke-test fits went to a scratch file and were not read
for outcomes.

## Why

Every earlier certified ε bound (W14l–W14o) sits at its instrument's ceiling, so it measures the
number of guesses, not the leak. This study replaces it with a bound that has no ceiling.

**The fact used (textbook, not ours).** For add/remove neighbours D and D ∪ {x} and any event E,
(ε, δ)-DP requires P[E | D ∪ {x}] ≤ e^ε · P[E | D] + δ. If E cannot happen without x, the right
side is δ, so δ ≥ P[E | D ∪ {x}] at every ε. A library that reads a column's category list or
range from its input makes "x's unique value appears in the release" such an event.

Gate 1 (`research/paper_tool/GATE1_novelty.md`) found no prior work that measures this channel;
Annamalai et al. and Ganev et al. design their audits to avoid it. The pilot
(`results/planted_bench/PILOT_delta_witness.txt`, exploratory) motivated the design and is
not part of this study.

## Fixed design

**One canary per run.** Each run draws a fresh canary row, includes it in the input with
probability 1/2 (bit B, from the run seed), fits the generator once, and records A = 1 if the
canary's planted value appears in the release. Runs use independent seeds and fresh canaries, so
runs are independent; within a run nothing is pooled. (This removes the pilot's dependence
problem: one canary per run, not many.)

**Canary row.** A row of the base table chosen at random, with two values replaced:
- categorical channel: the target categorical column gets a new token `w15_<run>_<hex8>`, which
  occurs nowhere else; A_cat = 1 if that exact token appears in that column of the release;
- numeric channel: the target numeric column gets `v* = ceil(1.5 × max(base column)) + U`,
  U uniform integer in [1, 1000]; A_num = 1 if any released value in that column is > max(base
  column).
Rows are otherwise real, so the canary differs from the base table only in its two planted values.

**Bound.** Per cell: n1 runs with B = 1 and x1 of them with A = 1; n0 runs with B = 0 and x0 with
A = 1. Clopper–Pearson at α/2 = 0.025 each: L1 = lower bound on P[A | included], U0 = upper bound
on P[A | excluded]. Then, with joint confidence ≥ 95 % (Bonferroni),
**δ_LB(ε) = max(0, L1 − e^ε · U0)**, reported at ε = 1 (the stated budget) and as a curve over
ε ∈ [0, 10]. Validity: for each fixed base table and seed, the two inputs are add/remove
neighbours; averaging over everything independent of B preserves the inequality.

**Conditional statement (reported separately, labelled as such).** Where x0 = 0 AND the library
source is cited showing the domain is read from the data, we also report δ ≥ L1 for every ε,
as a consequence of the code, not of the statistics.

**Failed runs.** A run whose fit fails counts as A = 0 when B = 1 and as A = 1 when B = 0
(conservative on both sides). Every failure is logged with its error.

**Tables.** Each run's base is 2,000 rows drawn once per table with seed 20261800 (the planted
table has only 1,900 rows once its `N` rows are dropped, so it is used whole). Bases are written
once to `data/w15_bases/` with their column types and read by every library environment:

| Table | Source (on disk) | Categorical target | Numeric target |
|---|---|---|---|
| planted | `data/planted/planted_A.csv` without its `income == "N"` rows (DataSynthesizer crashes on that code, W14n) | `city` | `age` |
| adult | `data/adult.zip` | `occupation` | `capital_gain` |
| diabetes | `data/diabetes_130.zip` | `insulin` | `num_lab_procedures` |
| texas | `data/texas.csv` | `PAT_AGE` | `TOTAL_CHARGES` |

**Configurations.** Installed versions only (no new downloads in W15). Stated ε = 1, each
library's own default δ, default path (CSV as read, no domain declared) unless stated.

| Role | Configuration |
|---|---|
| data-derived | smartnoise-synth 1.0.8 `mst` |
| data-derived | dpmm 0.1.9 `mst` |
| data-derived | synthcity 0.2.12 `privbayes` (16 GB guard) |
| data-derived | DataSynthesizer 0.1.13 `correlated` |
| data-derived | DPSynth 0.5.0 MST, category list read from the input |
| control | DPSynth 0.5.0 MST, declared public domain |
| control | smartnoise-synth 1.0.8 `mst` with public category lists (the W14j repair) |
| control | `dp_histogram_public` (plantedbench reference) |

8 configurations × 4 tables = 32 cells, **200 runs each**, fixed in advance; no early stopping.
Release size 2,000 (DPSynth sets its own size, a noisy count, as in W14o). Fit seed 20261900 + run; canary seed 20261800 + run. One fit at a time per
process; at most two processes at once (the DPSynth container beside one local library), and
synthcity alone, last (one fit can use ~9 GB). Fits are independent, so order and concurrency
do not change any outcome. Expected time from the smoke test: about 17 hours, resumable.
The runner prints only progress counts, never outcomes, until all 200 runs of a cell finish.
**Time rules (clock only):** a fit with no release after 30 minutes is recorded as failed (as
W14l); a cell stops after 4 hours of wall time and is reported with the runs it has (fewer than
150 completed runs means "not tested"). In the smoke test a single DataSynthesizer fit on
`adult` ran for more than 10 minutes, which is why the cell limit exists.
**Stop rule (failures only):** a cell whose first 20 runs all fail is stopped there and reported
"not tested"; the rule reads run status only, never an outcome. Seen in the smoke test (status
only, before this file was committed): dpmm 0.1.9 fails on `diabetes` and `texas` inside its DP
bound search (`get_bounds` returns None), and synthcity 0.2.12 `privbayes` ran out of memory once
on `planted` (as in W14l/W14n). These are library behaviour on the default path and are reported.

## Predictions (confirmatory)

- **Q1.** In every data-derived cell with at least 150 completed runs, the categorical channel
  gives **δ_LB(1) > 1e-3**, i.e. at least a million times each library's configured δ where
  that δ is ≤ 1e-9. Scored per cell; the summary counts cells held / tested.
- **Q2.** In every control cell, the categorical channel gives **δ_LB(1) = 0**.
- **Q3.** In every data-derived cell, no excluded canary appears on the categorical channel
  **among completed runs** (`x0_completed = 0`; failed runs are excluded here because the
  conservative rule counts them as appearances, which says nothing about the leak).
- **Q4 (reported, no prediction).** The numeric channel: δ_LB(1), x0 and x1 per cell. Which
  libraries read numeric ranges from the data is not predicted.
- **Q5 (reported, no prediction).** Failures per cell and their errors; cells with < 150
  completed runs are reported as "not tested".

A prediction that does not hold is reported as not held. Results of W14i–W14o keep their
status; W15 does not re-score them.

## Not claimed

- The inequality is a known consequence of the DP definition; we claim the measurement.
- δ_LB is a lower bound for these inputs and versions, not the true δ.
- A library that passes here may leak through another channel or another default.
- The real tables are subsampled to 2,000 rows; results are for that size.

## Before approval (checklist)

- [x] planted table columns confirmed: `age,sex,income,score,city` (18 Nov)
- [x] analysis script `scripts/analyse_w15.py` + `tests/test_analyse_w15.py` (5 tests on fake
      records, pass 18 Nov); not yet committed
- [ ] runner reuses the W14n/W14o library calls unchanged; diff reviewed
- [ ] guide approves; commit hash written at the top

## Amendment A1 (18 Nov 2026, ~04:15, procedural; no W15 outcome had been read)
To finish sooner on an idle 12-core laptop, the local (non-DPSynth, non-synthcity) cells are split
between two worker processes (`run_w15_all.sh local 0 2` and `local 1 2`), each writing its own
records file; synthcity still runs alone, after both finish (`run_w15_all.sh sc`). At most three
processes run at once (two local workers + the DPSynth container). Every fit has a fixed seed, so
the change affects order and wall time only, never an outcome. The analysis now asserts that no
(cell, run) pair is recorded twice across files.

## Amendment A2 (18 Nov 2026, ~04:45, procedural; no W15 outcome had been read; no cell had reached the cap)
The 4-hour cell cap is now measured as the summed fit time recorded for the cell, so it survives
a restart (a per-process clock would reset). The run moves to `scripts/run_w15_supervise.sh`,
started detached from the Claude session, which makes up to three passes to finish leftovers
(e.g. after Docker stops) and then runs the analysis. Fixed seeds: outcomes unaffected.

## Amendment A3 (18 Nov 2026, ~04:50, procedural; no W15 outcome had been read)
Stopping the earlier drivers through the Claude app ended only their wrappers, so from 03:45 to
04:47 up to four local drivers and two DPSynth drivers ran at once. Effects found by counting
records (status only): 31 repeated (cell, run) records and one cell started in two files; no
damaged line. All W15 processes were then killed and one supervisor restarted. Rule, fixed before
any outcome was read: each (cell, run) counts once, the first record in sorted file order then
line order (same seed, same input); the analysis reports how many were dropped. The runner now
counts a run as done if it is recorded in any W15 file, so no work repeats.

## Amendment A4 (18 Nov 2026, ~08:50, procedural: scheduling only)
Interim outcomes of the 12 finished cells and 2 running cells WERE read at 08:35 (to report
progress), so this is stated, not hidden. The change cannot alter any outcome: each run's seed,
canary and input are fixed by its run index, and no design, threshold, cell or stopping rule
changes. Change: two more local workers (`local 2 4`, `local 3 4`, own records files
w15_local2/3.jsonl) to use idle CPU. To stop two workers fitting the same cell, each cell now
has a claim file (results/planted_bench/w15_locks/<cell>); a worker that finds a fresh claim
from another file waits (never fits), and a claim untouched for 45 minutes (more than the
30-minute fit limit) is treated as abandoned. A3's first-record-wins rule still covers any
duplicate that slips through. Synthcity still runs only after every other driver has finished.
