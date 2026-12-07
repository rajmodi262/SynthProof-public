# W26: a category list that is DP by proof, on the W25 natural targets

**Status: PREREGISTERED 22 Nov 2026, before any W26 fit.** W26 runs after W25 finishes. Its
runner, `scripts/run_w26.py`, is written and committed before its first fit, and any change from
this file is recorded as an amendment first. Mechanism: `plantedbench/dp_domain.py` (tests:
`tests/test_dp_domain.py`).

## Why

W23 found that mostlyai-engine's protection is a Laplace-noised threshold over observed
categories whose threshold (5) is far below what its noise (scale 6/ε per column) needs. The
textbook mechanism, the thresholded Laplace histogram, is
(ε_d, δ_d)-DP when τ = 1 + ln(1/(2δ_d))/ε_d. Sources:

- Korolova et al., WWW 2009, doi:10.1145/1526709.1526733;
- Gopi et al., ICML 2020, arXiv:2002.09745, fetched 22 Nov.

W26 measures whether that step, placed before a library's declared-domain path, closes the leak
on natural targets, and what it costs in utility.

## Pipeline

1. **DP domain step.** Apply `dp_domain(df, target, ε_d = 0.1, δ_d = 10⁻⁶)` to the target column
   only, so τ ≈ 132.2. Values of dropped categories are recoded to the public token `__other__`,
   and the declared list is the kept categories plus `__other__`.
2. **Declared lists for the other columns.** Every other column is declared as in the W25 controls
   (base value sets and ranges).
3. **Library fit at ε_m = 0.9** through its declared-domain path:
   - `sn_mst_dpdom`: smartnoise-synth `mst` with the W15 public-list transformer, target list from
     step 1.
   - `dpsynth_dpdom`: DPSynth MST with `CategoricalAttribute(possible_values = list from step 1)`.
   - The stated guarantee is ε = 1, with δ = the library's δ + 10⁻⁶.
4. **Reported only, not covered by the proof:**
   - `mostly_dpdom`: mostlyai-engine 2.4.0 on the recoded table at ε_m = 0.9 (it has no
     declared-list path).

The DP domain step draws its noise from seed 20262900 + r. Targets, inclusion and seeds otherwise
match W25 (the same runs r), so each W26 cell is paired with its W25 cell.

**Cells.** 3 configurations × 3 tables = 9 cells, 200 runs each. Records go to
`results/w26/w26.jsonl`. Time rules and certification as W25.

## Predictions (fixed now)

- **F1.** Every tested `sn_mst_dpdom` and `dpsynth_dpdom` cell certifies δ_LB(1) = 0.
- **F2.** In those cells, no target value appears in any run, included or excluded. A one-person
  value is kept with probability 10⁻⁶.
- **F3.** Utility. On 10 canary-free releases per pipeline and table (seeds 20263000 + i), the mean
  1-way total-variation distance between release and base, over the columns other than the target,
  differs between `sn_mst_dpdom` and `sn_mst_public` by at most 0.05.

## Reported without a prediction

- The share of base rows recoded to `__other__`, and the number of categories kept.
- Target-column TVD, and mean 2-way TVD.
- Utility at ε_d ∈ {0.1, 0.3, 0.5}.
- All `mostly_dpdom` results.

## Expected cost, stated before running

At τ ≈ 132 on a 2,000-row base, only categories with roughly 130 or more holders are likely to be
kept. A provable domain step therefore recodes most rare categories. If the target column loses
most of its detail, that is the finding, not a defect.
