# W29: why DataSynthesizer leaks with a declared domain (index range read from the data)

**Status: PREREGISTERED 23 Nov 2026, before any W29 run.** Runner to be written before the run:
`scripts/run_w29.py`, a thin wrapper over `scripts/run_w20.py`. Prior-work check:
`research/novelty_check_2026-11-23.md`.

## Observation to explain

W20 gave DataSynthesizer (0.1.13, correlated mode) every column's domain through its documented
arguments, and the declared list contained every canary token. It still certified a leak:
`ds_correlated_public__planted` δ_LB(1) = 0.642 and `__texas` 0.740 (results/w20/w20_summary.json).
In 100 runs per cell, excluded canaries never appeared (0 of 52 in each cell). The paper says
this study does not establish what else causes it.

## Hypothesis (from reading the source, 23 Nov)

- `infer_distribution` keeps every declared value, then runs `sort_index`.
- `encode_values_into_bin_idx` codes each value by its position in that sorted list.
- `lib/PrivBayes.py:get_noisy_distribution_of_attributes` builds its cell space as
  `range(int(encoded_dataset[attr].max()) + 1)`, so the space ends at the **largest code present
  in the data**, not at the declared list's end.

So a declared value that sorts after every value present gets no cell and can never be generated.
The W15/W20 token `w15_<run>_<hex>` sorts last in both tables:

- planted `city`: values "Avon" … "Zeta09";
- texas `PAT_AGE`: codes after the A1 prefix, "v_00" … "v_21".

Neither column has missing values. A missing value would be coded `len(bins)` and would stretch
the range. When the canary is excluded, its code is one above the observed maximum.

## Design

- Two cells: `ds_correlated_public_first__planted` and `ds_correlated_public_first__texas`.
- Everything is identical to W20 (`run_w20.py`, amendment A1 included): tables, base seeds,
  canary rows and inclusion draws, fit seeds, declared domains, ε = 1, 100 runs per cell, scoring,
  clock rules.
- **One change:** the canary token is prefixed with `!` (code point 33, below every digit and
  letter), so it sorts **first** in the declared list. The prefix is applied to the token wherever
  it appears: the canary row, the declared domain, and the appearance check. The mapping is
  one-to-one.
- The comparison arm is W20's existing cells (same seeds, token sorting last). It is not re-run.
- **Run only after W28 has finished** (one heavy job at a time).

## Predictions (fixed now)

- **D1.** Both `_first` cells certify δ_LB(1) = 0, the same criterion W20 used for dpmm.
- **D2.** In each `_first` cell, at least one excluded canary appears in the release.
- **D3 (code-level, checked before the run by a unit test, `tests/test_w29_index_range.py`).** On
  one W20 planted input with the canary excluded:
  - the sorted-last token's code is not in the noisy-distribution cell space;
  - the sorted-first token's code is.

If D1 and D2 hold, the cause of DataSynthesizer's declared-domain leak is the data-derived index
range. If D1 fails while D3 holds, a further cause exists, and the paper will say so.

## Reported without a prediction

- Included-canary appearance rates in both arms.
- The certified advantage of the inclusion test, as in W22.

## Not claimed

- Nothing about other DataSynthesizer modes. Independent mode noises every declared bin and is
  not affected by this path.
- Nothing about other libraries. dpmm has `.max()`-bounded code that Cebere et al. (arXiv
  2602.17454) report for the case with no declared domain. It is not tested here.

## Amendment rule

If DataSynthesizer rejects or rewrites a token starting with `!`, use the prefix `0` instead (it
also sorts before every value in both columns). Record this in
`W29_ds_index_range.amendments.md` before any scored run.
