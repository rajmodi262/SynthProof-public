# W14n — a confirmatory replication, the two libraries W14l could not certify, and what the planted values contribute

**Preregistration. Written and committed before any fit of this experiment is scored.**
Date: 2026-11-14. Runner (written after this file is committed): `scripts/run_certified_audit_w14n.py`,
which reuses the W14l runner's library calls unchanged. Results:
`results/planted_bench/certified_audit_w14n.json` (+ per-fit records in `.jsonl`).

## Why

Three things W14l and W14m left open.

1. **W14m's M1 and M2 did not hold**, and the only evidence that the cause was the guess count is
   exploratory (amendment E1: the same runs re-scored with fewer guesses per run reach their
   ceilings). An exploratory re-score is not a certified bound. Part A repeats the two cells on
   fresh canaries and fresh fits with a guess count fixed here, before any fit.
2. **W14l could not certify DataSynthesizer or synthcity above the stated epsilon.** Reading the
   libraries and the committed records suggests the canaries, not the generators, were the reason:
   - DataSynthesizer treats a text column as categorical only when it has at most 20 distinct
     values (`DataDescriber.category_threshold = 20`, `DataDescriber.py` line 268). The base table
     has 8 city names; W14l added about 15 canary names per run, which pushes the column over the
     threshold, and the library then emits random strings. In the three W14l runs that completed
     with exactly 12 name canaries included (runs 1, 9 and 11) all 12 appeared and no excluded one
     did; in every completed run with more than 12, no canary appeared at all. DataSynthesizer also fails in about a
     third of fits on the base table's text code `N` in `income` (W14g: 2 of 6; W14l: 7 of 30), a
     failure that has nothing to do with the canaries.
   - synthcity `privbayes` died with `MemoryError` in 11 of 30 (W14l) and 9 of 30 (W14m) runs; the
     arrays it failed to allocate have one column per distinct city name.
   Part B audits both with a canary set small enough to stay inside what each library handles.
3. **Nothing in the paper shows what the planted values themselves contribute.** Part C runs the
   same one-run audit with ordinary records as targets and a standard nearest-record attack.

**This design uses what earlier experiments showed, and says so.** The guess counts in Part A come
from W14l and W14m (fewest canaries that appeared in any of 130 runs: 10 on the planted base, 7 on
`ma2019`). The canary set in Part B comes from the library source and the W14l records above. All
data here are new: a canary seed used nowhere before, fresh fits, and no earlier record enters any
W14n bound.

**Pilot, declared.** Before this file was written, a feasibility pilot ran 6 synthcity fits and 13
DataSynthesizer fits with the Part B canary set (pilot seeds 990001 and 990100+, used nowhere
else). It recorded whether each fit returned and how long it took, nothing else: no appearance,
guess or correctness was computed. Outcome: synthcity 6 of 6 returned; DataSynthesizer 2 of 5 on
the base table (three failures on the text code `N`) and 8 of 8 on the base table without the rows
holding that code. The pilot is why Part B's DataSynthesizer cell uses that reduced base table.

## Fixed design

As W14l in every respect not listed here: canary construction, inclusion probability 1/2, guess
rule A (the k lowest-index canaries whose value appears are guessed "included"; a shortfall, and
every failed fit, counts as wrong), bound (one-run auditing, exact binomial tail, alpha = 0.05,
delta = the configuration's own default charged by a union bound), release size 2,000, stated
epsilon 1, amendment A1 for the reference control. Canary seed 20261115 (+1 for `ma2019`, +2 for
the small sets, +3 for the natural targets); fit seed 20261400 + run. One fit at a time;
smartnoise-synth restarted every 8 fits.

| Part | Cell | Base table | Targets per run | Runs | k | Guesses |
|---|---|---|---|---|---|---|
| A | smartnoise-synth 1.0.8 `mst`, default | planted base | 50 amount + 30 name canaries | 400 | 5 | 2,000 |
| A | smartnoise-synth 1.0.8 `mst`, default | NIST `ma2019` | 80 amount canaries | 300 | 4 | 1,200 |
| A | smartnoise-synth 1.0.8 `mst`, public categories | planted base | 50 + 30 | 200 | 5 | 1,000 |
| A | `dp_histogram_public`, epsilon 1 | planted base | 50 + 30 | 400 | 5 | 2,000 |
| B | DataSynthesizer 0.1.13 `correlated`, default | planted base without the rows whose `income` is `N` | 12 name canaries | 200 | 2 | 400 |
| B | synthcity 0.2.12 `privbayes`, default | planted base | 12 name canaries | 200 | 2 | 400 |
| B | `dp_histogram_public`, epsilon 1 | planted base | 12 name canaries | 200 | 2 | 400 |
| C | smartnoise-synth 1.0.8 `mst`, default | planted base | 80 natural rows | 100 | 5 | 500 |

The exact ceiling of each cell is computed by the code and reported beside its bound.

**Natural rows (Part C).** A natural target is a row whose every value is drawn, column by column
and independently, from the base table's own column (the base table's columns are independent by
construction). It holds no value that the table does not already hold many times. Each is included
with probability 1/2, as a canary is.

**Guess rule B, the nearest-record attack.** For each target row, d = the smallest distance to any
released row, where the distance between two rows is the mean over the five columns of: the
absolute difference divided by the public range for `age`, `income` and `score` (for `income`, a
value that is not a number is at distance 1 from a number and 0 from another non-number), and 0 or
1 for `sex` and `city`. The k targets with the smallest d are guessed "included", ties broken by
target index. Rule B always makes exactly k guesses. It is scored with the same bound. Rule B is
applied in Part C, and also, on the same releases as rule A, in the first Part A cell.

## Predictions

- **N1.** smartnoise-synth `mst` on the planted base certifies at least **5.5** (W14m's M1
  threshold, which did not hold there).
- **N2.** smartnoise-synth `mst` on `ma2019` certifies at least **5.0** (W14m's M2 threshold).
- **N3.** All three correct-mechanism cells certify at most **1.0**.
- **N4.** In the two default smartnoise-synth cells of Part A, excluded canaries appear **0** times.
- **N5.** DataSynthesizer `correlated` certifies a bound **greater than 1.0**.
- **N6.** synthcity `privbayes` certifies a bound **greater than 1.0**.
- **N7.** With natural rows as targets, the nearest-record attack certifies at most **1.0**.
- **N8 (reported, no prediction).** What the nearest-record attack certifies on the planted
  canaries of the first Part A cell; how many fits fail in each cell, and with what error.

A prediction that does not hold is reported as not held. W14l's L3 and W14m's M1, M2 and M5 stay
"did not hold" whatever happens here: these are new experiments, not re-scorings.

## Not claimed

- A lower bound is not the true epsilon. Part A's ceilings grow with the logarithm of the number of
  guesses; reaching one says the guesses ran out, not that the leak was measured.
- Part B audits each library on a canary set chosen to fit it, and DataSynthesizer on a base table
  without the text code that makes it fail. That is a statement about the category channel of
  those libraries on those inputs. It does not undo W14l's result on the common design, and the
  paper must report both.
- Part C compares targets under one attack on one algorithm of one library. It does not show that
  no attack on ordinary records could detect the channel.
