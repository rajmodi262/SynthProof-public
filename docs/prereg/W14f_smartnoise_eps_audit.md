# Preregistration — W14f: a membership test against the smartnoise-synth default path

> **Committed 2026-11-11, before the runner was written and before any run of it.** W14e found,
> post hoc, that SmartNoise releases in the NIST CRC archive output only their private table's
> income values, and `scripts/repro_smartnoise_category_leak.py` reproduced it from the library's
> default path on five seeds. W14f turns that observation into a tested claim about the stated
> guarantee: with one record added or removed, how well can an adversary who sees only the release
> tell the two tables apart, and what does that imply for (ε, δ)? Every output records this file's
> SHA-256. Amendments go in a separate file and are labelled exploratory.
>
> What had been seen before this file was written: the W14e results and amendment A1; the five-seed
> reproduction (`results/crc/smartnoise_repro_seeds.json`: share of one-person incomes released
> under the default path and under the public-range arm, at ε = 1 and ε = 10); the smartnoise-sdk
> source at `677d0bb` (`LabelTransformer` fits its categories from the data and needs no epsilon).
> No two-world run of any kind had been made.

## Inputs (pinned)

- Archive and source table as in W14e: `crc_data_and_metric_bundle_1.3.zip`
  (SHA-256 `c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45`),
  `massachusetts/ma2019.csv`, read with `pandas.read_csv` and no dtype, columns
  `AGEP, SEX, PINCP, POVPIP, WGTP` (the reproduction's columns).
- Library: `smartnoise-synth` 1.0.8 in an isolated environment; the runner records the versions of
  smartnoise-synth, mbi, pandas, numpy and Python and refuses to run on another smartnoise-synth
  version.
- Mechanism: `Synthesizer.create("mst", epsilon=e)`, `fit(df, preprocessor_eps=p)` with **no
  column types given**, `sample(len(df))`. Arms `(e, p)` = `(1.0, 0.3)` and `(10.0, 3.0)`, the
  values in the CRC variant labels.

## Neighbouring tables and targets

A **one-person income** is a numeric `PINCP` value held by exactly one row of the source table.

Targets (five, fixed by this rule, chosen before any run):

1. the row holding the largest numeric `PINCP` if that value is a one-person income, otherwise the
   row holding the largest one-person income;
2. four more rows: sort the remaining one-person income values ascending and take
   `numpy.random.default_rng(20261111).choice(values, size=4, replace=False)`.

For target `k` with income `v_k`: the **IN** table is the source table; the **OUT** table is the
source table with that one row removed. The two differ in one record (add/remove-one).

## Adversary and statistic

The adversary sees one release and knows `v_k`. The statistic is fixed here and is not tuned:

    T = 1 if any released PINCP value equals v_k (numeric equality, tolerance 1e-9), else 0.

The adversary guesses IN when `T = 1`.

Also recorded per run, for the structural claim below and not used by the adversary: whether `v_k`
is in the fitted income transformer's category list, and which transformer class each column got.

## Runs

- Main arms: for each of the 2 `(e, p)` arms, each of the 5 targets and each world, `R = 100`
  independent fits (2,000 fits). Run `i` of a cell calls `numpy.random.seed(base + i)` with
  `base` derived from (arm, target, world) by a fixed formula in the runner; the IN and OUT cells
  of a pair use disjoint seeds. The seed does not fully determine MST (W14e), which does not
  matter here: only independence between runs is needed.
- Fix arm: income passed as a continuous column with its **public** range from the data
  dictionary (the reproduction's `run_fixed` transformer, `preprocessor_eps = 0`), `e = 1.0`, the
  same 5 targets, both worlds, `R = 40` (400 fits).
- A timing pilot of two fits, recording wall-clock seconds only and discarding the releases, may
  be run first. If the projected time for the main arms exceeds 12 hours, `R` is halved for the
  main arms; the change is written to the amendments file before the first counted run.
- The runner checkpoints every fit to a JSON-lines file and resumes from it; a fit that raises is
  recorded as failed with its message, counted in neither world's total, and reported.
- No run is dropped for its outcome. The analysis runs once, after all cells are complete.

## Analysis

Per arm, pooled over the five targets: `x_in / n_in` and `x_out / n_out` are the counts of `T = 1`.

- `p_in_lo`: one-sided 97.5% Clopper–Pearson lower bound on `P(T = 1 | IN)`.
- `p_out_hi`: one-sided 97.5% Clopper–Pearson upper bound on `P(T = 1 | OUT)`.
- **δ bound.** For any ε', (ε', δ)-DP requires `P_in ≤ e^{ε'} P_out + δ` for each pair, hence for
  their average over targets. The statistical statement is `δ ≥ p_in_lo − e^{ε'} p_out_hi`,
  evaluated at ε' equal to the arm's stated ε.
- **ε lower bound** at δ = 1e-5: `eps_lb = ln((p_in_lo − δ) / p_out_hi)` when positive, else 0;
  joint confidence 95% (union bound). Its **ceiling** for this design is
  `ln((1 − δ) / p_out_hi)` evaluated at `x_out = 0`, which depends only on `n_out`; it is reported
  beside every `eps_lb`. An `eps_lb` at the ceiling means "at least this, and the instrument could
  not have shown more", never "equal to this".
- The project's GDP estimator is **not** used: the statistic is binary with a point mass, so the
  Gaussian trade-off assumption does not hold. This is stated in the result.
- **Structural claim (not statistical).** If in every OUT run `v_k` is absent from the fitted
  category list, and the sampler can only emit fitted categories (source, `677d0bb`), then
  `P(T = 1 | OUT) = 0` exactly, and the pipeline is not (ε', δ)-DP for any finite ε' unless
  `δ ≥ P(T = 1 | IN)`. The result reports this as an argument from the source plus the recorded
  category lists, separately from the statistical bounds, and reports `p_in_lo` as the bound on δ.

Per-target counts are reported in full; the pooled analysis is the confirmatory one.

## Predictions

- **P1.** In the main arms, `x_out = 0` at both ε, and `v_k` is absent from the fitted category
  list in every OUT run.
- **P2.** At stated ε = 1: `x_in / n_in ≥ 0.80`.
- **P3.** At stated ε = 10: `x_in / n_in ≥ 0.60`.
- **P4.** `x_in / n_in` is higher at stated ε = 1 than at stated ε = 10 (the five-seed
  reproduction showed more one-person incomes released at the smaller ε).
- **P5.** At stated ε = 1, `eps_lb > 1` (the audited lower bound exceeds the stated ε). At stated
  ε = 10 the design's ceiling is below 10, so no such prediction is made there; that arm's claim is
  the δ bound.
- **P6.** At both stated ε, `p_in_lo − e^{ε} p_out_hi > 1e-5` with ε the stated value, **if P1
  holds**; if `x_out = 0` but the product `e^{ε} p_out_hi` exceeds `p_in_lo` (possible at ε = 10
  with this `n_out`), P6 is scored "not testable at this run count" for that arm, not "held".
- **P7 (fix arm).** With the public range, `eps_lb = 0`: not detected by this adversary. This is
  not a claim that the fixed pipeline is private.

Every prediction is scored mechanically by the analysis script as held, did not hold, or not
testable, and reported whichever way it falls.

## What this cannot show

- One table, one mechanism (MST), one library version, five targets chosen among one-person
  incomes: the result is about this default path on this table, not about every use of the library.
- Whether the NIST CRC team used type inference or passed explicit category lists is unknown; this
  experiment tests the library default, not their scripts.
- The adversary is the simplest one. A null in the fix arm is "not detected by this adversary".
- The bug class (a domain read from private data without budget) is known: Annamalai et al.
  (arXiv 2405.10994), Cebere et al. (arXiv 2602.17454). The contribution tested here is the
  measurement on this library's default path, not the class.

## Outputs

`scripts/run_smartnoise_eps_audit.py` (run from the isolated environment) writes
`results/crc/smartnoise_eps_audit.jsonl` (one line per fit) and
`results/crc/smartnoise_eps_audit.json` (analysis, predictions scored, versions, this file's
SHA-256). Result prose and tables are generated from that JSON.
