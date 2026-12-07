# W25 amendments

## A1 (22 Nov 2026, before the full run; only pilot fits exist, and their outcomes were not read)

The pilot measured fit time only (`results/w25/w25_pilot.jsonl`, one fit per probed cell):

| Cell | Seconds per fit |
|---|---|
| `sn_mst` diabetes_diag | 74.9 |
| `sn_mst` crc_ma | 25.5 |
| `sn_aim` crc_ma | 86.9 |
| `dpsynth_derived` diabetes_diag | 22.6 |
| `dpsynth_declared` crc_ma | 8.8 |
| `mostly_argn` crc_ma | 108.9 |
| `sn_mst_public` diabetes_diag | 30.0 |
| `ref_dphist` | 0.0 |

The `sn_aim` diabetes pilot was stopped before it finished.

The changes:

1. **`sn_aim` is dropped,** as the preregistration provides. At about 87 s per fit, 200 runs
   exceed the 4-hour cap, and the three cells would take about 12 hours.
2. **`mostly_argn` runs on `diabetes_diag` only, with an 8-hour cell cap** instead of 4. At
   about 109 s per fit, 200 runs need about 6 hours, so a 4-hour cap would leave about 130 runs,
   below the 150-run threshold. The diabetes table is the paper's case: a diagnosis held by one
   patient. The two NIST cells for mostlyai are not run.
3. **Two lanes run at the same time, each one fit at a time.**
   - Lane A, records `results/w25/w25.jsonl`: `ref_dphist`, `sn_mst_public`, `sn_mst`.
   - Lane B, records `results/w25/w25_b.jsonl`: `dpsynth_declared`, `dpsynth_derived`, then
     `mostly_argn` diabetes.

   No synthcity job runs; each lane needs under 3 GB. Cell locks prevent any cell from being fitted
   twice. The analysis reads both record files.

Nothing else changes: predictions, seeds, targets, time rules other than item 2, and scoring.

## A2 (22 Nov 2026, 13:30 IST; before any mostly_argn fit of the full run)
`mostly_argn__diabetes_diag` is fitted on the GPU (RTX 3050 Laptop, 4 GB): the CUDA build of the
same torch version (2.9.1, cu128) replaces the CPU build in `envs/w18_mostly`; mostlyai-engine
2.4.0 is unchanged and picks the device itself (`_tabular/training.py`: cuda if available). This
is a speed change only, as the W15/W18 GAN cells were moved to the GPU. Its one pilot fit (CPU,
crc_ma) is unaffected and unread. The 8-hour cap of A1 stays. Approved by the user 22 Nov.

## Note (22 Nov 2026, 18:35 IST) — crash and restart, not an amendment
The laptop rebooted uncleanly at 17:33 (Windows Kernel-Power 41), six minutes after the GPU
mostlyai cell started alongside the CPU lane. Every recorded run is intact; a fit in flight at the
crash left no record and is rerun with its own seed, as W15 A3 allows. The remaining cells
(`sn_mst__crc_tx`, `mostly_argn__diabetes_diag`, then W26 `mostly_dpdom`) are run one at a time
instead of in two lanes. The drivers now skip a cell whose lock already reads "done". Nothing about
what is measured changes.
Cause found at 18:50: each mostlyai batch started a joblib/loky pool of 16 workers that outlived
its process on Windows; orphans accumulated (about 15 GB) and exhausted memory. From now on
mostlyai batches run with `LOKY_MAX_CPU_COUNT=4` and orphaned workers are removed after every
batch (`cleanup_loky` in both drivers). This sets parallelism only, not the model, its seeds or its
budget. Two guarded memory-test fits (`results/w25/w25_memtest.jsonl`) are never read or analysed.
The 24 `mostly_argn` runs already recorded are kept. Order from here: `sn_mst__crc_tx`, then
`mostly_argn__diabetes_diag`, then W26 `mostly_dpdom__diabetes_diag`, one at a time.
