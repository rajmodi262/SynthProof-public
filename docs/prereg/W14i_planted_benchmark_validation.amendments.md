# W14i amendments

Decided after the preregistration was committed (`ddb1a84`) and **after its result was seen**
(`308eb81`). Everything run under this file is exploratory and is labelled so wherever it is quoted.

## A1 (2026-11-11, post hoc) — a mis-specified control and a rule that ignored its own control

**What the preregistered run showed.** V1 to V7 were all scored "held" (`results/planted_bench/
validation.json`). V5 held vacuously: every `copy_f` control was positive in 40 of 40 releases at
every fraction, down to 0.1% of rows, with about 400 decoy hits each. Two defects caused it, both
mine:

1. **The control.** `copy_f` filled its non-copied rows with `public_uniform`, whose city list is
   the public domain and therefore contains every planted name of both tables. The control was
   declared "domain not given" while part of it used the domain.
2. **The rule.** For a generator that was not given the domain, the preregistered rule called a
   configuration "copies" when every release held an own-table value, and only *reported* the
   decoy count. A configuration with as many decoy hits as own hits was called "copies".

Neither defect touches V1 to V4 or V7 (their decoy counts are zero or their rule is the asymmetry
test), and neither changes a W14g verdict: every W14g default-path cell had a decoy count of zero.

**What changes.**

- `copy_f` now fills with rows that cannot hold a planted value of either table (common cities,
  incomes that are multiples of 100, scores inside the bulk range).
- The domain-not-given rule now also computes the exact one-sided binomial p-value of "own and
  decoy are equally likely". "Every release positive" gives "copies" only when p < 0.01, and
  "inconclusive" otherwise. "Not detected" and "mixed" are unchanged.

**What is rerun, as exploratory.** The same reference generators, seeds and pairs, written to
`results/planted_bench/validation_a1.json`. Checked, without the status of predictions: V1 to V4
and V7 again; the number of positive releases per copy fraction beside the design probability
`1 − (1 − 32/2000)^k`; and the decoy count of every control.

**What this means for the claim.** The first run is evidence that the benchmark needs its decoy
count inside the verdict, not beside it. It is reported as a defect found by the validation, with
the corrected rule, and the detection limit is quoted only from the exploratory rerun.

## A2 (2026-11-11, post hoc) — a correct DP generator favours the names it saw, within e^ε

In the A1 rerun the reference DP histogram (ε = 1, public bins) gave 195 own-table hits against
162 decoy hits on the W14g pair: not flagged at the 1% level against "equally likely", but the
difference is real and legitimate. A histogram over a public name list adds noise to a count of
1 for an own name and of 0 for a decoy, so own names are sampled somewhat more often; ε-DP allows
the probability of releasing a value to change by a factor of up to e^ε when its one row is
added. Against the null "equally likely" a correct DP generator would therefore be flagged once
enough releases are pooled.

The domain-given rule now accepts the generator's stated ε and tests the own-hit share against
e^ε / (1 + e^ε) (0.731 at ε = 1) instead of one half; with no stated ε it still uses one half and
says so. On the counts already on disk this leaves the reference DP histogram unflagged, still
flags a 50-to-0 split, and does not flag a 39-to-35 split. It is a screening test: hits inside
one release are not independent, and δ is ignored. No experiment was rerun for A2; applying it to
the W14g declared arms is a re-scoring of committed counts and is exploratory.

