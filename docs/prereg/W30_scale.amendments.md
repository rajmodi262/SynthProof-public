# W30 amendments

## A1 (2026-11-26): run counts from the pilot, before any scored run

Written by `scripts/w30_a1.py` from `results/w30/pilot/w30_pilot_timing.json` (fit seconds only;
the pilot's outcomes were never read). Rule as preregistered:
R = min(1000, max(200, 100 * floor(7200 / (100 * t)))), not run if 200 * t > 3 hours.

| cell | pilot fits | median seconds | R |
|---|---|---|---|
| `sn_mst__texas_20k` | 5 | 8.4 | 800 |
| `sn_mst__texas_full` | 5 | 13.0 | 500 |
| `sn_mst__diabetes_20k` | 5 | 13.6 | 500 |
| `sn_mst__diabetes_full` | 5 | 14.0 | 500 |
| `dpsynth_derived__texas_20k` | 5 | 8.8 | 800 |
| `dpsynth_derived__texas_full` | 5 | 9.8 | 700 |
| `dpsynth_derived__diabetes_20k` | 5 | 6.9 | 1000 |
| `dpsynth_derived__diabetes_full` | 5 | 6.0 | 1000 |
| `sn_mst_public__texas_full` | 5 | 9.3 | 700 |
| `ref_dphist__texas_full` | 5 | 1.2 | 1000 |

Operational change, no effect on outcomes: `scripts/run_w30.sh` waits before each batch until at
least 3 GB of memory is available and, for dpsynth cells, until Docker is up (the laptop had about
0.5 GB free and Docker was off when the pilot started on 26 Nov). The pilot and the scored runs
were started by `scripts/run_w30_chain.sh` so they run with no supervising session.

## A2 (2026-11-26 ~03:10): second lane for the Docker cells, operational only

On the user's request to finish faster, the four dpsynth cells run in a second driver
(`scripts/run_w30_lane.sh`) beside the main driver, records in `results/w30/w15_w30_lane.jsonl`.
Same cells, seeds, run counts, fit limit, cell cap and stopping rules; the per-cell locks in
`run_w15.run_cell` stop any run being fitted twice (the main driver counts the lane's runs as done
and waits on its lock). The lane's memory gate is 1.5 GB (Docker's VM already holds its memory).
`analyse_w30.py` reads both records files. No run had been scored in these cells before A2.

## A3 (2026-11-26 ~03:40): completion check, operational only

Git Bash's `timeout` returned 0 for batches whose Python process exited 3 ("stopped after
--max-fits"), so both drivers ended each smartnoise and dpsynth cell after one batch of 8 fits. No
record was lost or changed. Fix: `run_w30.py` writes the cell's "done" lock when `run_cell`
returns 0, and the drivers end a cell only on that lock. The drivers were restarted; every cell
resumes from its recorded runs (same seeds). Duplicate records of a run, if any, are handled as
in W15 (first record kept, never chosen by outcome).

## A4 (2026-11-26 ~05:30): duplicate workers, operational only

The drivers' after-batch orphan sweep (copied from W25, for mostlyai's loky workers) killed the
other lane's `timeout.exe` (Git Bash processes report parents that look dead), so a batch looked
finished while its Python fit kept running and a second batch started on the same cell. This also
explains A3's exit code 0. Effect: some runs were fitted twice (same seed). The analysis keeps the
first record of each (cell, run), as W15 A3, never chosen by outcome. Fix: the sweep is removed (no
loky in these cells) and the two lanes use different container names. Drivers restarted.
