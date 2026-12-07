# Plan: two studies to raise novelty and depth (W25 natural targets, W26 a provable fix)

Claude, 22 Nov 2026. **Status: PLAN, nothing run.** The preregistrations below are drafts. Each
must be committed before its first run, as every earlier study was. No numbers in this file are
results; the counts of rare values were computed on 22 Nov from the source tables only, which is
allowed before preregistration because they say nothing about any library.

## Why these two

A reviewer's strongest attacks on the paper are:

1. "Circular": we plant a fresh token, so of course it leaks.
2. "Known and only measured": Annamalai et al. found it, and we only count it.

- **W25 answers (1).** It certifies δ using values that real people already hold alone, chosen by
  nobody.
- **W26 answers (2).** It adds a fix with a proof and a measured cost, which changes the paper from
  "we found it" to "we found it, explain it, and close it."

Honest ceiling after both: novelty about 7 and depth about 7. A 9 in novelty would need a new
phenomenon, and neither study is one.

---

## W25: certified δ on natural one-person values (draft preregistration)

### Data (counted 22 Nov on 2,000-row samples, seed 20261800, sources only)

| Table | Column | Distinct values | Held by one person | Rows holding one |
|---|---|---|---|---|
| UCI diabetes 130 hospitals, raw | `diag_1` (primary ICD-9 diagnosis) | 717 in full data | 102 | 5.1 % |
| NIST CRC Massachusetts excerpt | `INDP` (industry code) | 177 | 48 | 2.4 % |
| NIST CRC Texas excerpt | `INDP` | 190 | 49 | 2.4 % |

`diag_1` is the case in the paper's hospital example, with a real diagnosis held by one patient.
`INDP` is the column that published NIST releases already leak (Section 5.1), so a black-box
certificate on the same column ties the two halves of the paper together.

### Design

The design follows W15 (Prop. 2: Clopper–Pearson at α/2 each, failures scored against the claim),
with these changes:

- **Base tables.** Each base is the 2,000-row sample with the W15 columns of that table plus the
  target column. Any other free-text columns are dropped.
- **Target.** In each run, one row is drawn uniformly from the rows whose target-column value is
  held by no other row of the base. Nothing is planted or edited.
- **Inclusion.** B ~ Bernoulli(1/2). If B = 1 the input is the base. If B = 0 it is the base
  without the target row (add/remove neighbours).
- **Event.** A = the target's value appears in the release's target column.
- **Public domain for the controls.** The domain is the set of values of the column in the full
  source: 717 codes for `diag_1`, and the union of all three NIST excerpts for `INDP`. This stands
  in for the published code list. It contains every target whether included or not.
- **Configurations.**
  - Data-derived: smartnoise-synth 1.0.8 `mst`, smartnoise-synth `aim`, DPSynth MST given a list
    read from the data, and mostlyai-engine 2.4.0 DP default (the "protected" one).
  - Controls: DPSynth MST with the public domain declared, smartnoise-synth `mst` with public
    lists, and the DP histogram over the public domain.
  - Excluded:
    - DataSynthesizer treats a text column with more than 20 values as non-categorical (W14n), so
      the test does not apply to it.
    - synthcity, because of laptop memory (fits of about 9 GB).
    - dpmm, which hit a type error on real tables in W15.

    The paper will list all three exclusions and the reasons.
- **Cells.** 7 configurations × 3 tables = 21 cells, 200 runs each. Stated ε = 1, each library's
  own default δ.
- **Time rules.** As W15, including the single-attempt rule: a 30-minute fit limit, a 4-hour cell
  cap, a cell stops after 20 failures, and a cell with fewer than 150 completed runs is "not tested".

### Predictions (fixed before any run)

- **N1.** Every tested data-derived cell certifies δ_LB(1) > 10⁻³.
- **N2.** Every tested control certifies δ_LB(1) = 0.
- **N3.** No excluded target's value appears in any data-derived cell.

**Reported without a prediction:**

- the inclusion appearance rate;
- the share of rows in each table that hold a one-person value (the population at risk);
- for `diag_1`, how often the released code is one of the 102 one-patient diagnoses, on any target.

### What it adds to the paper

A new Section 5.2 opening: "On values that real patients and workers already hold alone, chosen
by no one, every data-derived default certifies δ ≥ X." This removes attack (1).

---

## W26: a domain step that is differentially private by proof (draft preregistration)

### The fix

The W23 diagnosis found that mostlyai's protection is a Laplace-noised threshold over observed
categories, with a threshold too low for its noise. That is the right mechanism with the wrong
parameter. The fix keeps the mechanism and sets the threshold from the proof.

**Mechanism.** For each column, add Laplace(1/ε_d) noise to every observed category's count. Keep
the category only if its noisy count reaches τ = 1 + ln(1/(2δ_d))/ε_d. Map every dropped value to
a public "other" token.

**Claim to prove (Proposition 5).** The domain step is (ε_d, δ_d)-DP per column under add/remove
neighbours. A category held by one record passes with probability ½·exp(−(τ − 1)·ε_d) = δ_d. The
rest is the standard stability-based histogram argument. The proof goes in Appendix A, and the
whole pipeline is (ε_d·k + ε_m, δ_d·k + δ_m) by basic composition over k columns. The theorem is
not new: the paper will cite the stability-based histogram and DP set union literature, after
fetching each source under rule 1. The new part is setting the parameter from a measured defect,
and measuring the result in the libraries.

**Implementation.** One function, `plantedbench.dp_domain(df, columns, eps_d, delta_d, rng)`. It
returns the declared domain plus the recoded table, and is passed through each library's
existing declare-domain path:

- dpmm `domain=`;
- DataSynthesizer domain file;
- DPSynth declared domain;
- smartnoise-synth through the fixed-list transformer of Section 5.4.

It needs an assert-based test: a value of count 1 passes with frequency ≈ δ_d over 10⁵ draws.

### Design

- **Same harness as W25**, on the same three natural tables and the planted table.
- **Budget split.** ε_d = 0.1 of the stated total ε = 1, δ_d = 10⁻⁶, ε_m = 0.9.
  - The DP domain step runs only on the column with no public list (the target column). Every
    other column is declared from public information, as in W20.
  - Reason: τ grows as 1/ε_d, and splitting ε_d over ten columns would make τ larger than most
    category counts in a 2,000-row table.
- **Threshold arithmetic (computed 22 Nov, no data).** At ε_d = 0.1 and δ_d = 10⁻⁶, τ ≈ 132, so
  only categories with roughly 130 or more holders survive. For mostlyai's own split (per-column
  ε = 1/6), the threshold needed for δ = 10⁻⁶ is about 80, against the 5 it uses; at threshold 5 a
  one-record category passes with probability 0.257.
  - **This is the honest cost of the fix:** on small tables a provable domain step keeps only
    common categories.
  - We also report ε_d ∈ {0.1, 0.3, 0.5} for the utility measure, without a prediction.
- **Configurations.** The W25 data-derived configurations, each with the DP domain step in front.
  - dpmm `mst` is also included on the planted table, where it ran in W15 and W20.
  - DataSynthesizer is included on the planted table only.
- **Utility.** For each configuration compare default, DP domain and public-domain-declared, on
  10 releases each without canaries:
  - mean total variation distance of the 1-way and 2-way marginals against the base;
  - the share of rows whose value became "other".

### Predictions (fixed before any run)

- **F1.** Every tested cell with the DP domain step certifies δ_LB(1) = 0.
- **F2.** In each fixed cell, excluded and included targets appear at rates whose 95 % intervals
  overlap. With the fix, a one-person value almost never survives either way, so both rates should
  be near zero.
- **F3.** The mean 1-way marginal TVD of the fixed pipeline is within 0.05 of the
  public-domain-declared pipeline on the columns other than the target. On the target column
  itself, utility loss is expected and is reported, not predicted. F3 may still fail. If it does,
  it is a finding (a provable fix costs utility on small tables), not a defect.

**Reported without a prediction:** the share of rows recoded to "other", and the 2-way TVD.

### Known risk to F1

DataSynthesizer still leaked with a declared domain in W20, so F1 may fail there. If it does, the
paper reports it as before: the fix closes the domain channel, and DataSynthesizer has a second
channel.

### What it adds to the paper

- a new Section 5.5, "A provably private domain step closes the channel";
- Proposition 5;
- a practitioner rule with a formula ("set τ ≥ 1 + ln(1/(2δ))/ε"), checked against mostlyai's
  parameters: its threshold of 5 at noise scale 6/ε is below this bound for any useful δ, which
  explains W23.

---

## Schedule (one heavy job at a time; heavy runs only while the user is away)

| When | Work |
|---|---|
| Day 1 (23 Nov) | Fetch and verify the W26 citations. Write and commit both preregistrations. Write `run_w25.py` (reuses `run_w15.py`; only the target and inclusion change) and `dp_domain` with its tests. Pilot 5 runs per cell. Start W25 overnight. |
| Day 2 (24 Nov) | Analyse W25. Run W26: domain cells and then utility, overnight. |
| Day 3 (25 Nov) | Analyse W26. Generate the macros and tables. Write Sections 5.2 and 5.5, Proposition 5, abstract and highlights. Rebuild and pass `check_jisa`. Do an honest re-rating. |
| 26–27 Nov | The team's own rewrite, then submission. |

The JISA submission moves from 24 Nov to about 27 Nov. JISA has no fixed deadline, so nothing is
lost.

## Compute risks

- Fit time grows with the size of the category list (717 values for `diag_1`, under 200 for
  `INDP`). The pilot measures this. If an smartnoise-synth cell would exceed the 4-hour cap, the
  amendment is recorded before the full run: drop `aim` first, then use a 1,000-row base.
- mostlyai fits are the slowest. If a cell is not tested, it is reported as not tested, never
  as passing.

## Not claimed

- W25 does not show how often users meet one-person values in their own data. It shows that when
  they do, the default releases them.
- W26 does not make any library private. It closes one channel under its stated parameters, and
  the certified bound is a lower bound only.
