# W18 amendments (all before any W18 witness fit has run)

## A1 (18 Nov 2026) — population details found while writing the runner
- **dp-cgans excluded.** It has no target-ε argument: DP is opt-in (`private=False` by default)
  and ε is only reported after training from the RDP accountant. It cannot be run at the
  prereg's stated ε = 1. Its static verdict stays recorded (results/w18/static_verdicts.json).
- **smartnoise-synth dpgan and pategan added.** `Synthesizer.list_synthesizers()` in 1.0.8 lists
  them besides the six named; same default path (TableTransformer → LabelTransformer), static
  verdict "yes" for the same reason as the other smartnoise GANs. Added before any run.
- **synthcity adsgan and decaf not included.** They are in synthcity's "privacy" category but are
  not documented as differentially private.
- **dpart: three engines** (Independent, PrivBayes, DPsynthpop), each `Engine(epsilon=1.0)`.
- **mostlyai-engine:** `TabularARGN(differential_privacy={"max_epsilon": 1.0})`, other arguments
  at their defaults (value_protection True, max_epochs 100); default δ from its config.
- **dpmm aim and priv-bayes:** `PIPELINE_DICT[algo](epsilon=1.0)`, as the W15 dpmm runner.
Nothing about outcomes was known when this was written (no W18 fit had run).

## A2 (19 Nov 2026, 00:30 IST) — run order and a submission deadline
No witness fit has run; no outcome is known. Fixed order, by expected run time only: dpmm aim,
dpmm privbayes, dpart independent / privbayes / synthpop, smartnoise aim, mwem, pacsynth,
mostlyai TabularARGN, then the smartnoise GANs (dpctgan, patectgan, dpgan, pategan), then synthcity
(aim, pategan, dpgan) last. **No cell starts after Sat 21 Nov 2026, 06:00 IST**; a running cell keeps
its own limits. Cells never started are reported "not run by the submission deadline" and count
toward neither E1 nor E2.

## A3 (20 Nov 2026, 02:10 IST) — every cell runs; the A2 deadline no longer skips cells
Made while smartnoise mwem (cell 7 of 16) is running; no cell after it has started, and nothing
about any later cell's outcome is known. The team asked for every cell to be run. The A2 no-start
deadline (Sat 21 Nov 2026, 06:00 IST) stays as a **reporting cut**, not a skip: the queue still
analyses and commits whatever has finished then, and afterwards `scripts/run_w17_w18_catchup.sh`
runs every cell the queue logged "not started, deadline passed", in the same order, with the same
limits (30-minute fit, 4-hour cell, 5-crash stop), then re-runs the analysis and commits again.
Cells finished after the cut are labelled "finished after the submission cut" wherever results
appear; the E1/E2 rules are unchanged and apply to every cell that ran. Order, ε, δ, seeds and
scoring are unchanged.

## A4 (20 Nov 2026, 07:00 IST) — GAN cells may train on the laptop GPU
Made while smartnoise mwem (cell 7 of 16) is running; no GAN cell has started and nothing about
any later cell's outcome is known. Asked for by the team to shorten wall time. The CPU-only PyTorch
in two environments is replaced by the CUDA build of the **same version** (snvenv: torch 2.15.0+cpu
-> 2.15.0+cu132; scvenv: torch 2.2.2+cpu -> 2.2.2+cu121), installed with `--no-deps`, so no other
package changes. Device: NVIDIA GeForce RTX 3050 Laptop GPU (4 GB). No runner code changes: the
libraries choose the device themselves (snsynth GANs and synthcity use CUDA when it is available).
CPU-only cells (mwem, pacsynth, aim) are unaffected in effect. mostlyai (w18_mostly) and the W17
synthcity environment stay on CPU. Each W18 record already stores its fit time; the summary notes
which cells ran on the GPU. GPU training is not bit-for-bit reproducible; the scored outcome
(whether the planted value appears in the release) and every rule (ε, δ, seeds, order, 30-minute
fit, 4-hour cell, 5-crash stop, scoring) are unchanged. If a CUDA fit crashes for a device reason
(e.g. out of GPU memory), that environment is put back to the CPU build and the crash is counted
under the existing 5-crash rule; this is recorded in queue.log.

## A5 (20 Nov 2026, 08:15 IST) — mostlyai cell re-run after a library API defect
The mostly_argn cell (07:22–07:25) produced no release: all 24 recorded fits crashed in under a
second with `AttributeError: 'dict' object has no attribute 'value_protection_epsilon'`.
mostlyai-engine 2.4.0 types `differential_privacy` as `DifferentialPrivacyConfig | dict`, but
`analysis.py` line 177 reads the attribute directly, so the dict form documented in its signature
(and fixed in A1) always fails. No fit trained, so nothing about the cell's outcome is known. The
runner now passes `DifferentialPrivacyConfig(max_epsilon=1.0)`, which carries the same values the
dict meant (δ 1e-5 and the other fields at the library defaults). The 24 crashed records move to
`results/w18/a5_superseded/` and are kept. The cell is re-run from run 0 by
`scripts/run_w18_mostly_rerun.sh` after the queue and the catch-up finish, with the same limits
(30-minute fit, 4-hour cell, 5-crash stop), seeds and scoring, and is labelled "re-run after a
library API defect (A5)". The dict crash itself is reported as a usability defect of the library.

## A6 (20 Nov 2026, 11:45 IST) — one 30-minute attempt per fit, not two
Made while W17 sc_privbayes (synthcity 0.1.1) is running; its first three fits each ran past 30
minutes. No later cell has started. Until now the driver, after a batch of up to 8 fits timed out,
ran the next fit again on its own for another 30 minutes before recording it failed. When the timed
-out batch wrote **no** record, its first fit had already run 30 minutes without a release, which is
the whole preregistered rule; the second attempt only repeated the wait. From now on, in
run_w17_w18_queue.sh, run_w17_w18_catchup.sh and run_w18_mostly_rerun.sh: if a batch times out
having written no record, that fit is recorded failed at once (`--mark-timeout`); if the batch
wrote at least one record, the old single-fit retry is kept (the stuck fit had less than 30
minutes). The 30-minute limit, the 4-hour cell cap (each timeout still counts 1,800 s), the
20-failure stop, the 5-crash stop, seeds, order and scoring are unchanged. sc_privbayes run 3,
whose batch ran 11:04-11:34 with no record and whose retry was still running, is recorded failed
under this rule at the restart (queue.log says so). Runs 0-2 had the second attempt; later runs
do not. Purpose: wall time only (the team asked for every cell to finish sooner).
Because the queue restarts from the top (finished cells exit at once), mostly_argn, whose crashed
records A5 moved aside, now runs in its own place in the queue order with the fixed runner;
run_w18_mostly_rerun.sh then finds the cell complete and only re-analyses and commits.

## A7 (20 Nov 2026, 13:05 IST) — the two synthcity GAN cells run in parallel on the GPU
Made while W17 sc_privbayes runs (CPU, one core); no synthcity W18 cell has started and nothing
about their outcomes is known. The team asked for the fastest finish with the laptop left alone.
`scripts/run_w18_gpu_parallel.sh` runs sc_pategan, then sc_dpgan, on the GPU (scvenv, A4) beside
the main queue, with the same driver logic and limits (30-minute fit, single attempt per A6,
4-hour cell, 20-failure and 5-crash stops), seeds and scoring, writing the same records files.
Guards: a batch starts only when free RAM is at least 3 GB; if the main queue logs the start of
the same cell, the worker stops and the queue resumes from the records (runs are never fitted
twice). This relaxes the earlier laptop rule "one heavy job at a time" for these two cells only;
fit times in them may be longer than they would be alone, which is noted with their results.

## Recorded deviation (21 Nov 2026, found after all W18 runs) — mostlyai-engine version
The design says each package at its newest PyPI version. `scripts/setup_w17_w18_envs.sh` (efa33a7,
18 Nov) pinned `mostlyai-engine==2.4.0` (PyPI 2026-01-07) although 2.7.4 (PyPI 2026-10-29) was the
newest; no reason is recorded. The cell was not rerun. Reading the 2.7.4 source on GitHub (tag 2.7.4)
shows the same value-protection code: the budget split over columns plus one (analysis.py:363,
384, 498), the same `dp_non_rare` with threshold 5 over observed categories only (_common.py:826-855),
and the same attribute read of `differential_privacy.value_protection_epsilon` (analysis.py:178).
The paper states the version tested, this deviation, and that 2.7.4 was read, not run.
