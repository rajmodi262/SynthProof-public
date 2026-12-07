# W14m — is the certified bound limited by the leak or by the budget? and synthcity, run alone

**Preregistration. Written and committed before any fit of this experiment is run.**
Date: 2026-11-14. Runner (written after this file is committed): `scripts/run_certified_audit_w14m.py`,
which reuses the W14l runner's library calls unchanged. Results:
`results/planted_bench/certified_audit_w14m.json` (+ per-fit records in `.jsonl`).

## Why

W14l certified 4.60 for smartnoise-synth `mst` on its default path, on the planted base table and on
the NIST excerpt. 4.60 is exactly the ceiling of 300 guesses: every guess was correct, so the number
says how many guesses were made, not how large the leak is. If the channel is what we think it is (an
excluded canary cannot appear when the domain is read from the data), more guesses must certify more,
with no sign of levelling off. If the bound stops rising, that explanation is wrong.

W14l's prediction L3 did not hold for synthcity `privbayes`: 11 of 30 runs died with `MemoryError`
(a 4.19 GiB allocation) and each was counted as 10 wrong guesses. In the 19 runs that completed every
guess was correct, which W14l could only report as exploratory. Here the cell is run again as a new,
preregistered experiment with fresh canaries.

**This design uses what W14l showed, and says so.** In W14l the fewest canaries that appeared in any
run were 20 for smartnoise-synth `mst` on the planted base and 13 on the NIST excerpt. The guess
counts below were chosen from those numbers. All data here are new: fresh canaries (a different
canary seed from W14l), fresh fits, and no W14l record enters any W14m bound.

## Fixed design

As W14l in every respect not listed here: the same base tables, canary construction (80 fresh
canaries per run, disjoint across all runs of a cell, inclusion probability 1/2), guess rule (the k
lowest-index canaries that appear are guessed "included"; a shortfall, and every failed fit, counts
as wrong), bound (one-run auditing, exact binomial tail, alpha = 0.05, delta = the configuration's
own default charged by a union bound), release size 2,000, stated epsilon 1, and amendment A1 for
the reference control. Canary seed 20261114; fit seed 20261300 + run.

| Cell | Arm | Runs | k | Guesses r | Ceiling |
|---|---|---|---|---|---|
| smartnoise-synth 1.0.8 `mst`, planted base | default | 100 | 20 | 2,000 | about 6.50 |
| smartnoise-synth 1.0.8 `mst`, NIST `ma2019` | default, real | 100 | 10 | 1,000 | about 5.81 |
| smartnoise-synth 1.0.8 `mst`, public categories (W14j transformer) | correct | 100 | 20 | 2,000 | about 6.50 |
| `dp_histogram_public`, epsilon 1 | correct | 100 | 20 | 2,000 | about 6.50 |
| synthcity 0.2.12 `privbayes` | default | 30 | 10 | 300 | 4.60 |

The exact ceiling of each cell is computed by the code and reported beside its bound.

**Machine conditions.** One fit at a time; no test suite, container or other experiment running
beside it. smartnoise-synth processes are restarted every 8 fits (its memory grows across fits). The
synthcity cell is run last, alone. These are conditions, not guarantees: the machine has 16 GB.

## Predictions

- **M1.** smartnoise-synth `mst` on the planted base certifies a bound of at least **5.5**
  (above W14l's 4.60 and above W14f's 4.78 from 1,000 fits).
- **M2.** smartnoise-synth `mst` on `ma2019` certifies a bound of at least **5.0**.
- **M3.** Both correct mechanisms certify at most **1.0**, at these larger guess counts too.
- **M4.** In the two default smartnoise-synth cells, excluded canaries appear **0** times.
- **M5.** synthcity `privbayes` certifies a bound **greater than 1.0**.
- **M6 (reported, no prediction).** How many synthcity runs fail, and with what error.

A prediction that does not hold is reported as not held. W14l's L3 stays "did not hold" whatever
happens here: M5 is a new experiment, not a re-scoring.

## Not claimed

A larger lower bound is still a lower bound. Showing that the bound rises with the number of guesses
is consistent with the channel having no false positives; it does not measure the true epsilon. One
algorithm of one library for M1 to M4; one machine for M5.
