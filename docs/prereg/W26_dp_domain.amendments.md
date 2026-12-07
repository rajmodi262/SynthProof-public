# W26 amendments

## A1 (22 Nov 2026, 13:30 IST; before any W26 fit)
1. **W26 runs now, alongside W25, instead of after it** (user asked for speed). The pairing with W25
   (same targets, inclusion and fit seeds per run r) does not depend on order, so nothing changes in
   what is measured. Lanes: c = `sn_mst_dpdom` on the three tables, then the F3 utility releases;
   d = `dpsynth_dpdom` on the three tables, then `mostly_dpdom`. Records: `results/w26/w26.jsonl`
   (lane c) and `results/w26/w26_d.jsonl` (lane d); the analysis reads both.
2. **`mostly_dpdom` runs on `diabetes_diag` only, with an 8-hour cap, on the GPU**, as W25 A1/A2,
   and only after W25's `mostly_argn` cell has finished (one GPU job at a time).
Predictions, seeds, the DP list parameters and scoring are unchanged.
3. One smoke fit each of `sn_mst_dpdom__crc_ma` and `dpsynth_dpdom__crc_ma` checked that the code
   runs (`results/w26/w26_smoke.jsonl`); its outcomes are not read and the analysis never loads it.

## Interim read (22 Nov 2026, 16:45 IST) — disclosed, not an amendment
At the user's request, lane c's finished results (the three `sn_mst_dpdom` cells and the F3
utility file) were read before lane d finished. Lane d's code, seeds and cells were already fixed
and committed (d980ce2) and run unattended; no change to W26 is made after this read. Any later
change would be reported as made after seeing data.
