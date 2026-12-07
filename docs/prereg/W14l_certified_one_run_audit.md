# W14l — a certified, output-only lower bound on epsilon from a few releases

**Preregistration. Written and committed before any fit of this experiment is run.**
Date: 2026-11-13. Runner (written after this file is committed): `scripts/run_certified_audit.py`.
Results: `results/planted_bench/certified_audit.json` (+ per-fit records in `.jsonl`).

## Why

The planted benchmark (W14g, W14i) answers a yes/no question: does a release copy values only its
input held? W14f turned the same channel into a number — at a stated epsilon of 1, smartnoise-synth
`mst` on its default path has an empirical epsilon of at least 4.78 — but needed 2,400 fits.

The channel has a property that makes a far cheaper certified bound possible. When the category
list is read from the data, a value whose only holder is absent can never appear (W14f: 0 of 500
OUT runs; W14g: 0 decoy hits in every default-path release). One-run auditing (Steinke, Nasr &
Jagielski 2023) turns randomised inclusion of many canaries into a frequentist lower bound on
epsilon; Amin et al. (arXiv 2606.16952) use natural rare values with an output-only one-run test on
DP-SGD fine-tuning. We test whether **planted** canaries, randomised per run, give a valid and large
certified bound for **DP tabular synthesizers** from about twenty releases, and whether the same
procedure correctly certifies nothing above the stated epsilon for correct mechanisms.

## Fixed design

**Base table.** The rows of the committed `data/planted/planted_A.csv` that carry no planted value
(the 32 planted rows removed), unchanged in every run. Same columns and the same non-numeric code in
`income` as the paper's pair.

**Canaries.** Each run r = 1..30 gets its own **fresh, disjoint** set of 80 canaries, never reused
in another run: 50 amount canaries (one row each, a unique integer income that occurs nowhere in the
base table or in any other run's canaries, never a multiple of 100) and 30 name canaries (one row
each, a unique city string `Canary_r<run>_<i>`). Every other column of a canary row is copied from a
base row drawn at random. Reuse would make a canary's protection 30 epsilon, not epsilon; disjoint
canaries keep the pooled bound valid by parallel composition.

**Randomised inclusion.** In each run every canary is included independently with probability 1/2
(seeded, and the inclusion vector is recorded). The input is the base table plus the included canary
rows. The release has a fixed size of 2,000 rows in every run, so the number of input rows is not
itself released.

**Guess.** For each canary: guess "included" if its value appears in the release (amounts compared
as numbers, names as exact strings), otherwise abstain. **The number of guesses is fixed in advance
at k = 10 per run (r = 300 over 30 runs).** If more than 10 canaries appear, the 10 with the lowest
canary index are guessed; if fewer appear, every missing guess is counted as **incorrect**. This
keeps the guess count independent of the output, as the theorem requires; shortfalls only lower the
bound.

*Why k = 10 and 30 runs, decided before any W14l fit.* About 40 canaries are included per run. W14g
saw smartnoise-synth `aim` release only 4-11 of 20 planted amounts and 2-8 of 10 names, so roughly 8
to 26 included canaries may appear per `aim` run. A larger k would let the shortfall penalty, not the
leak, decide that cell (k = 25 would certify about 0.4 for `aim` at those rates even with zero false
positives). k = 10 is met by every cell at W14g's rates, and 30 runs give a ceiling of 4.60, close to
W14f's 4.78.

**Bound.** Steinke et al.'s one-run bound: the largest epsilon at which `correct` successes in r
guesses would have probability at most alpha under Binomial(r, e^eps/(1+e^eps)), with the delta term
charged by a union bound (alpha_eff = alpha - r*delta). alpha = 0.05. delta = **each configuration's
own default**, read from the library at run time and recorded (smartnoise-synth 1e-9, dpmm 1e-5,
synthcity `privbayes` 0, the reference controls 0). Computed by `plantedbench` with an exact binomial
tail and cross-checked against `synthproof/audit/steinke.py::epsilon_lower_bound`. The instrument's
ceiling for r = 300 guesses (a perfect adversary) is reported beside every bound.

**Cells,** 30 runs each, stated epsilon 1:
- Default path, as run in W14g (same calls): smartnoise-synth 1.0.8 `mst`, smartnoise-synth 1.0.8
  `aim`, dpmm 0.1.9 `mst`, synthcity 0.2.12 `privbayes`, DataSynthesizer 0.1.13 `correlated`.
- **Negative controls (correct mechanisms):** `plantedbench.controls.dp_histogram_public` at
  epsilon 1, and smartnoise-synth `mst` with the public-category transformer of W14j. In both, the
  public domain contains **every** canary value of the run, included or not.
- **Positive control:** the input table itself, released verbatim (sampled to 2,000 rows).
- **Real data:** smartnoise-synth `mst`, default path, on the public NIST CRC excerpt `ma2019`
  (columns AGEP, SEX, PINCP, POVPIP, WGTP, as W14f), with 80 income canaries per run in `PINCP`.

Existing environments only; nothing is installed. One library at a time. A fit that has not
returned after 30 minutes is stopped and recorded as "did not run"; a failed fit's guesses are not
discarded but counted as k incorrect guesses for that run, and every failure is reported.

## Predictions

- **L1 (instrument).** The positive control certifies a bound within 0.10 of the ceiling for r = 300.
- **L2 (validity).** Both negative controls certify a bound of **at most 1.0** (the stated epsilon).
  If this fails for the repaired `mst`, the repaired pipeline still leaks through some channel.
- **L3 (main).** Every default-path cell that runs certifies a bound **greater than 1.0**, i.e. the
  stated guarantee is violated with 95% confidence.
- **L4 (main, quantitative).** smartnoise-synth `mst` on the default path certifies a bound of at
  least **3.0**.
- **L5 (channel).** On every default-path cell, excluded canaries appear **0** times in total.
- **L6 (real data).** smartnoise-synth `mst` on `ma2019` with income canaries certifies a bound
  greater than 1.0.
- **L7 (reported, no prediction).** Fits used per cell, and the `mst` bound beside W14f's 4.78 from
  2,400 fits.

A prediction that does not hold is reported as not held. A cell that cannot run makes its
predictions "not testable", with the error.

## Not claimed

A lower bound is not the true epsilon, and a bound at or near the ceiling says only that the true
value is at least that large. This tests one channel (a domain read from the data) on one base table
and one real excerpt. A negative control certifying at most 1.0 is consistent with the stated
guarantee; it does not prove it. Amin et al. and Steinke et al. supply the framework; what is tested
here is planted, randomised canaries on DP tabular synthesizers and their default paths.
