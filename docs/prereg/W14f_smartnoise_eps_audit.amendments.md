# W14f amendments

Decided after the preregistration was committed (`17255c3`); dated, and written before the runs
they affect. Nothing here changes a target, a seed, a run count, the statistic or the analysis.

## A1 (2026-11-11, after 184 fits, none of them read) — the run is split over worker processes

The single runner process grew to about 6.6 GB after roughly a hundred fits (memory is not
released between fits) and was killed once by the operating system; it resumed from its checkpoint
and was then stopped at 184 fits. The remaining cells are now run by four worker processes, each
restarted every 8 fits (30 was tried first for about 30 fits and used too much memory), each writing its own `smartnoise_eps_audit.shard<K>of4.jsonl`. A cell's
seed is fixed by (arm, target, world, run index), so which process runs a cell changes nothing.
The timing pilot's "one job at a time" projection no longer applies; `R` stays at 100.

A process killed by the operating system in the middle of a fit leaves no record, so that cell is
simply run again by the next process: a fit can be lost only before its outcome exists. A fit that
raises inside Python is recorded as failed, as preregistered. The analysis still runs once, with
`--analyse`, after every cell is on disk.

## A2 (2026-11-11, during the run, no outcome read) — eight out-of-memory records removed

A health check of the run (counts of records and of error messages only) found eight records in
the first, single-process file whose only content was `MemoryError: bad allocation`: fits that
died while that process was exhausting the machine's memory, before A1. They carry no outcome.
Under A1 such a fit leaves no record and is run again, and the runner now re-raises a
`MemoryError` instead of recording it. The eight records were deleted so those cells are run
again with their preregistered seeds; a copy of the file as it was is kept outside the
repository. Fits that fail for any other reason stay recorded and are reported.

