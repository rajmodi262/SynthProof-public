# W17 amendments (all before any Part 2 fit counted; outcomes unknown)

## A1 (18 Nov 2026) — making old versions run the unchanged protocol
Found by a one-fit smoke test per old environment (records written to a scratch folder,
deleted, never analysed; only the error text was read):
- **Dependencies.** pip resolves today's pandas 3.x / numpy 2.x for old releases, which their
  code cannot run on (DataSynthesizer 0.1.0 fails in `reset_index(inplace=...)`). The two
  releases from before 2024 (DataSynthesizer 0.1.0, 2020; synthcity 0.1.1, 2023) are built on
  Python 3.10 with `pandas<2` and `numpy<2`; dpmm 0.1.1 (2025) and smartnoise-synth (own pins)
  keep pip's resolution. `setuptools<70` is used for building old sdists everywhere.
- **dpmm 0.1.1 API.** Its pipeline has no `epsilon=` argument; it takes `synth_epsilon` and
  `proc_epsilon` (default 0.1). The W15 call `PIPELINE_DICT[algo](epsilon=1.0, n_jobs=1)` is
  mapped to `PIPELINE_DICT[algo](synth_epsilon=0.9, proc_epsilon=0.1, n_jobs=1)` (total ε = 1).
  This adapter lives in `scripts/run_w17.py`; the W15 runner file is not touched (W15 is running).
- **smartnoise-synth.** 0.3.0 failed to build (crlibm needs `distutils.command.upload`); retried
  with `setuptools<70`, then 0.3.0.1, 0.3.0.2, … in order; the first that imports is the
  "oldest that installs" (logged in results/w17/w17_installs.log).
Any version whose API still differs after this is reported "not runnable without code changes",
not scored.

## A2 (18 Nov 2026) — "oldest that installs" becomes "oldest that installs and runs one fit"
Smoke tests (scratch records, error text only; no outcome read) showed versions that install but
can never produce a release on the planted table, so they could only ever be stopped by the
failure rule: dpmm 0.1.1 crashes in its own `binners.py:455` inverse_transform while sampling;
DataSynthesizer 0.1.0 sets `warnings.filterwarnings("error")` (lib/PrivBayes.py:93), so any
pandas FutureWarning aborts the fit; smartnoise-synth 1.0.1/1.0.2 install but do not import, and
0.3.x–1.0.0 need a C compiler this laptop lacks (crlibm). Rule: per library, versions are tried
oldest first (from the first version with the signature, results/w17/w17_static.json); the first
that installs and completes one smoke fit is the Part 2 version (`scripts/find_oldest_runnable.sh`,
every attempt logged in results/w17/w17_installs.log). Older versions are reported with the reason
they were skipped. For DataSynthesizer the first attempt uses pandas 1.3.5 / numpy 1.21.6
(contemporary wheels for Python 3.10) before moving to newer library versions. smartnoise-synth
1.0.3 additionally needs `mbi==1.1.0` (its own ImportError names it; same as the W15 env).
smartnoise-synth 1.0.x imports `FactoredInference` from `mbi`, which neither PyPI mbi release
(1.0.0, 1.1.0) has; 1.0.1/1.0.2/1.0.3 therefore fail at import. They are tried (oldest first) with
private-pgm pinned to the last commit before their release dates, 5b9126295c11 (2023-05-09),
installed from GitHub's archive of that commit (the source the library's own ImportError names).

## A3 (18 Nov 2026) — contemporary environments
Hand-picked pins (A1/A2) still failed through dependency drift (numpy ABI mismatches for
DataSynthesizer 0.1.0-0.1.9 with numpy 1.21; newer opendp for smartnoise-synth 1.0.3-1.0.5).
Replacement rule: each candidate version is installed with every dependency resolved as of its
own PyPI upload date + 1 day (`uv pip install --exclude-newer`), on Python 3.10, else 3.9, else
3.8; private-pgm for smartnoise stays pinned to 5b9126295c11 (A2). Still oldest-first; the first
that completes one smoke fit is the Part 2 version. All attempts so far stay in the log.
Still no outcome (appearance of any canary) has been read.

## A4 (18 Nov 2026) — dpmm needs Python 3.11
Every dpmm version fails at import on Python 3.10 (`typing.Self`, Python 3.11+) although its
metadata allows 3.10. dpmm (first release 2025) is searched on Python 3.11 (`PYVERS=3.11`).
Found so far under A3: DataSynthesizer 0.1.0 (Python 3.8, deps as of 2020-06-13) and
smartnoise-synth 1.0.2 (Python 3.10, deps as of 2023-11-06; 1.0.1 fails importing
`make_bounded_resize` from the opendp of its date). Status/error text only; no outcome read.

## A5 (19 Nov 2026, 00:30 IST) — run order and a submission deadline
No Part 2 fit has run; no outcome is known. The paper is to be submitted on 22 Nov 2026, so the
queue order is fixed now and a deadline is added: W17 cells run first in the order DataSynthesizer
0.1.0, dpmm 0.1.6, smartnoise-synth 1.0.2, and synthcity 0.1.1 last (after the W18 non-synthcity
cells, memory rule). **No cell starts after Sat 21 Nov 2026, 06:00 IST**; a cell already running
keeps its own limits (30-minute fit, 4-hour cell). A cell never started is reported "not run by the
submission deadline", never scored. The order depends only on expected run time, not on any outcome.

## A6 (20 Nov 2026, 02:10 IST) — every cell runs; the A5 deadline no longer skips cells
Same change as W18 A3, made at the same time: the three earlier Part 2 cells are finished and
synthcity 0.1.1 (sc_privbayes) has not started, so nothing about its outcome is known. The A5
no-start deadline becomes a reporting cut; if sc_privbayes is not started by then,
`scripts/run_w17_w18_catchup.sh` runs it afterwards with the same limits and the analysis is re-run
and committed. A cell finished after the cut is labelled so; nothing else changes.

## A7 (20 Nov 2026, 11:45 IST) — one 30-minute attempt per fit, not two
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
