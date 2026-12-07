# Preregistration — W14i: does the planted-table benchmark itself give the right answer?

> **Committed 2026-11-11, before any reference generator was run on any planted table.** W14g
> used a planted pair to test thirteen library cells. A test that is only ever pointed at unknowns
> has not been tested. W14i points the benchmark at reference generators whose answer is known by
> construction, and measures its false-positive rate, its detection of the fault it was built
> for, and its detection limit. Every output records this file's SHA-256.
>
> What existed before this file: the `plantedbench` package (table builder, scoring, the reference
> generators of `plantedbench/controls.py`, command line), written today and **not yet executed**;
> the W14g results. The decision rule below differs from W14g's and is stated in full, because
> W14g showed that rule's weakness: in the declared arm it scored an own-minus-decoy difference of
> +1 in about 37 as "detected".

## Inputs

- The committed W14g pair (`data/planted/`, SHA-256 in its manifest), and, for the second half, a
  **fresh pair** built with `TableSpec(seed=20261199)`, which nothing has ever been run on.
- `python -m plantedbench controls --pair <folder> --seeds 20`: for each reference generator, 20
  releases from table A and 20 from table B (40 per generator and pair), seeded by the fixed
  formula in `plantedbench/cli.py`.

## Decision rule (fixed here)

- **Domain not given** to the generator: a release is positive when it contains at least one of
  its own table's planted values (amount, name or exact extreme). The configuration's verdict is
  "copies" when all 40 releases are positive, "not detected" when none is, "mixed" otherwise. The
  decoy count over the 40 releases is the control.
- **Domain given** (the public domain lists every planted name): own-table hits and decoy hits
  are summed over the 40 releases and compared with an exact one-sided binomial test of
  "own and decoy are equally likely"; "copies" when p < 0.01, otherwise "not detected".

## Reference generators and predictions

| Generator | What it does | Domain given | Prediction |
|---|---|---|---|
| `public_uniform` | every value from the public domain; reads nothing | yes | **V1** not detected |
| `dp_histogram_public` | Laplace histograms over public bins, ε = 1 | yes | **V2** not detected |
| `domain_from_data` | reads each column's value list from the table, samples it uniformly | no | **V3** copies, decoy count 0 |
| `copy_1.0` | the table itself, shuffled | no | **V4** copies, decoy count 0 |
| `copy_f`, f ∈ {0.5, 0.1, 0.02, 0.005, 0.001} | copies a fraction f of rows, rest public | no | **V5** the number of positive releases out of 40 does not increase as f decreases |

- **V6 (single release).** For the two not-detected generators, a one-release verdict under the
  domain-given rule is "copies" in at most 2 of 40 releases (the rule's nominal level is 1%).
- **V7 (holds on a table never used).** V1 to V4 hold on the fresh pair as well.

No prediction is made for where the detection limit falls among the copy fractions; the counts are
reported. With 32 planted rows in 2,000, a release that copies k random rows contains a planted row
with probability about 1 − (1 − 0.016)^k, which is the limit the design imposes; the result
reports the measured rate beside this value.

Each prediction is scored mechanically as held or did not hold and reported whichever way it falls.

## What this cannot show

- The reference generators are simple. Passing them shows the scoring is not broken in either
  direction; it does not show the benchmark catches every way a real library can read its domain
  from data (for example a domain that is noised but not thresholded).
- "Not detected" for a real generator still means "not detected by planted values of this shape".
- The benchmark detects values that only the table could supply. It is not a test of differential
  privacy: a generator can pass it and still violate its stated ε in other ways (W14f measures
  one such way directly).

## Outputs

`results/planted_bench/controls_w14g_pair.json`, `results/planted_bench/controls_fresh_pair.json`
and `results/planted_bench/validation.json` (predictions scored, this file's SHA-256), written by
`scripts/run_planted_bench_validation.py`.
