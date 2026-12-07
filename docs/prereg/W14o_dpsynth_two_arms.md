# W14o — a library that requires the domain: DPSynth, on its documented path and on the path it warns against

**Preregistration. Written and committed before any fit of this experiment is run.**
Date: 2026-11-14. Runner (written after this file is committed): `scripts/run_certified_audit_w14o.py`.
Results: `results/planted_bench/certified_audit_w14o.json` (+ per-fit records in `.jsonl`).

## Why

Every library audited so far reads a category list from the data on its default path, and the
paper's only correct-mechanism controls are our own reference generator and a patched
smartnoise-synth. Two things are missing.

1. **A production library that is designed the other way.** DPSynth (google-parfait/dpsynth,
   Apache-2.0) refuses to run without a domain. Its documentation says why: reading categories from
   private data "extracts the exact active support of the private dataset without differential
   privacy" (`docs/specifying_domains.md`). For a text column whose categories are not public it
   offers an open-set attribute, which spends budget on private partition selection. If the audit
   certifies a leak there, either the audit or the library is wrong. The archive's technical lead
   also asked us about this library.
2. **The causal claim, in a second codebase.** In smartnoise-synth, supplying a public list removes
   the leak (W14j, W14l). The claim that the domain's source, not the algorithm, is the cause
   predicts the reverse too: the same DPSynth mechanism, given a category list read from the input
   table, must leak.

## Pilot, declared

Before this file was written: (a) an API smoke test on a made-up 2,000-row table with no canaries
(the default tabular mechanism ran in about 8 seconds and released about, not exactly, 2,000 rows);
(b) on five made-up tables with 20 one-row category values each, with the category list read from
the table, 19 or 20 of the 20 values were released each time. (b) is why the guess count below is
5. No benchmark table, canary or guess was involved, and the pilot seeds are used nowhere else.

## Fixed design

- **Library.** dpsynth 0.5.0 at commit `c3acc070fb5b2a8f1918eddbb0938c8f064e4146`, with jax 0.11.0,
  mbi at `5f97065a`, dp_accounting at `95c78d92`, Python 3.12 in a Linux container (the library
  needs Python 3.12 or later; the other cells of this project run on 3.11). The container's package
  list is recorded with the result.
- **Mechanism.** `dpsynth.calibrate(dpsynth.TabularConfig(), domains, epsilon=1.0, delta=1e-6)`:
  every option at its default (the discrete mechanism is MST). The library has no default delta;
  1e-6 is the value in its own example and is charged to the bound.
- **Domain.** `age`: numerical, 18 to 90, integer. `sex`: categorical, `F` and `M`. `income`:
  numerical, 0 to 200,000, integer (the text code `N` is passed as a missing value, which the
  library maps to the lower bound). `score`: numerical, 0 to 1,000, float. These are the planted
  benchmark's public domain. `city` differs by arm:
  - **declared arm (the documented path):** `OpenSetCategoricalAttribute()`, no public values.
  - **data-derived arm (the path the documentation warns against):**
    `CategoricalAttribute(possible_values=sorted(distinct city values of the input table))`.
- **Input, canaries, guesses, bound.** The W14l planted base table. Per run, 30 fresh name canaries
  in `city` and no amount canaries (the library synthesises numbers inside bins, so an amount canary
  can only appear by coincidence), each included with probability 1/2, never reused across runs or
  arms. Guess rule A with k = 5 (a shortfall and a failed fit count as wrong). One-run auditing,
  exact binomial tail, alpha = 0.05, delta = 1e-6 charged by a union bound. 200 runs per arm, so
  1,000 guesses per arm. Canary seed 20261116 (declared arm) and 20261117 (data-derived arm); fit
  seed 20261500 + run. One fit at a time.

## Predictions

- **O1.** The declared arm certifies at most **1.0**.
- **O2.** The data-derived arm certifies a bound **greater than 1.0**.
- **O3.** In the data-derived arm, excluded canaries appear **0** times.
- **O4 (reported, no prediction).** How often canaries appear in the declared arm, included and
  excluded; how many fits fail.

A prediction that does not hold is reported as not held.

## Not claimed

- O1 holding is not a proof that DPSynth is private. It says this audit, with these canaries,
  found nothing above the stated epsilon.
- The data-derived arm is **not** DPSynth's default and is not a defect of DPSynth: it is the use
  its documentation tells users to avoid. It is run to test the causal claim, and the paper must
  say so in the same sentence as the number.
- One mechanism (MST) of one version, on one table.
