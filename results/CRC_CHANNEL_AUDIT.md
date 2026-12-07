# Channel leaks in real DP releases: the NIST CRC archive (W14e)

<!-- provenance: results/crc/crc_channel_audit.json -->

> Preregistered in [`docs/prereg/W14e_crc_real_releases.md`](../docs/prereg/W14e_crc_real_releases.md)
> before any release in the archive was opened (the result records its SHA-256); one post-hoc
> measure is recorded in [the amendments](../docs/prereg/W14e_crc_real_releases.amendments.md).
> Input: every differentially private entry of the NIST Collaborative Research Cycle Data and
> Metrics Archive, v1.3 (`usnistgov/privacy_collaborative_research_cycle`), read from the pinned zip
> with every digest checked. Runner: `python -m scripts.run_crc_channel_audit`. The archive is not
> committed; the runner refuses a zip whose SHA-256 differs.

W14-W14d measured the channels epsilon does not cover on releases this project made. W14e asks the
same question of releases **other people made with standard libraries**, where the private source
table is available to check against (the CRC sources are public excerpts of the American Community
Survey, so nobody is harmed by what is found: a finding means *this release, made this way from a
private table, would disclose this*).

## Predictions

<!-- BEGIN GENERATED: crc-predictions -->
| prediction | result | verdict |
|---|---|---|
| P1 at least 90% of DP releases have the exact row count | 223 of 260 | **did not hold** |
| P2 a library discloses rare extremes above chance, every eps for one algorithm | Genetic SD: Genetic SD; smartnoise-synth: aim, mst, patectgan; synthcity: pategan | **held** |
| P3 smartnoise aim and mst disclose at most chance + 5 points | aim: 0.17 against chance 0.00; mst: 0.18 against chance 0.00 | **did not hold** |
| P4 at least 50% of the positive control discloses a rare extreme | 5 of 15 | **did not hold** |
| P5 no DP release states a seed value | 0 of 260 | **held** |
<!-- END GENERATED: crc-predictions -->

## Row count, extremes and seeds, per algorithm

<!-- BEGIN GENERATED: crc-algorithms -->
| library / algorithm | DP releases | exact row count | reproduces a rare private extreme | chance control | at every epsilon, on some target |
|---|---:|---:|---:|---:|---|
| Genetic SD / Genetic SD | 19 | 19 of 19 | 4 of 19 | 0 of 19 | ma2019, tx2019 |
| LostInTheNoise / MWEM+PGM | 1 | 0 of 1 | 0 of 1 | 0 of 1 | - |
| Sarus SDG / Sarus SDG | 1 | 0 of 1 | 0 of 1 | 0 of 1 | - |
| rsynthpop / catall | 6 | 6 of 6 | 0 of 6 | 0 of 6 | - |
| rsynthpop / ipf | 12 | 12 of 12 | 0 of 12 | 0 of 12 | - |
| smartnoise-synth / aim | 48 | 48 of 48 | 8 of 48 | 0 of 48 | national2019 |
| smartnoise-synth / mst | 50 | 50 of 50 | 9 of 50 | 0 of 50 | ma2019, national2019, tx2019 |
| smartnoise-synth / mwem | 5 | 5 of 5 | 0 of 5 | 0 of 5 | - |
| smartnoise-synth / pacsynth | 28 | 0 of 28 | 0 of 28 | 0 of 28 | - |
| smartnoise-synth / patectgan | 41 | 41 of 41 | 9 of 41 | 0 of 41 | ma2019, national2019, tx2019 |
| synthcity / dpgan | 1 | 0 of 1 | 0 of 1 | 0 of 1 | - |
| synthcity / pategan | 25 | 24 of 25 | 6 of 25 | 0 of 25 | ma2019, national2019, tx2019 |
| synthcity / privbayes | 18 | 18 of 18 | 0 of 18 | 0 of 18 | - |
| tumult analytics / DPHist | 5 | 0 of 5 | 0 of 5 | 0 of 5 | - |

**All DP releases: exact row count 223 of 260; a rare private extreme reproduced in 36 of 260; chance control 0 of 260. Positive control (40% subsample): 5 of 15. Stated seeds: 0 of 260. Errors reading a release: 0.**

*'Rare': held by at most 5 records of the private source. Generated from `results/crc/crc_channel_audit.json`; preregistration SHA-256 d86fb47adddc...*
<!-- END GENERATED: crc-algorithms -->

## The released income values (post hoc)

<!-- BEGIN GENERATED: crc-value-sets -->
| release kind / library / algorithm | releases with income | copy the private income values | share only in other states (max) | private singleton incomes output (max) | epsilons that copy |
|---|---:|---:|---:|---:|---|
| dp: Genetic SD / Genetic SD | 19 | 0 | 0.000 | 0 | - |
| dp: LostInTheNoise / MWEM+PGM | 1 | 0 | 0.000 | 0 | - |
| dp: smartnoise-synth / aim | 18 | 18 | 0.000 | 444 | 1, 5, 10 |
| dp: smartnoise-synth / mst | 9 | 9 | 0.000 | 1461 | 1, 5, 10 |
| dp: smartnoise-synth / patectgan | 9 | 9 | 0.000 | 1465 | 1, 5, 10 |
| dp: synthcity / dpgan | 1 | 0 | 0.000 | 0 | - |
| dp: synthcity / pategan | 7 | 6 | 0.000 | 1465 | 1, 10 |
| non_dp: Anonos Data Embassy SDK / Anonos Data Embassy SDK | 3 | 3 | 0.000 | 573 | - |
| non_dp: MostlyAI SD / MostlyAI SD | 6 | 0 | 0.227 | 434 | - |
| non_dp: UTDallas-AIFairness / smote | 9 | 9 | 0.000 | 804 | - |
| non_dp: aindo-synth / aindo-synth | 3 | 0 | 0.193 | 382 | - |
| non_dp: rsynthpop / cart | 3 | 3 | 0.000 | 915 | - |
| non_dp: sdv / copula-gan | 1 | 0 | 0.013 | 74 | - |
| non_dp: sdv / ctgan | 12 | 12 | 0.000 | 76 | - |
| non_dp: sdv / fastml | 3 | 0 | 0.008 | 83 | - |
| non_dp: sdv / tvae | 3 | 3 | 0.000 | 708 | - |
| non_dp: synthcity / adsgan | 4 | 3 | 0.000 | 1128 | - |
| non_dp: synthcity / bayesian_network | 3 | 3 | 0.000 | 1464 | - |
| non_dp: synthcity / tvae | 3 | 3 | 0.000 | 1255 | - |
| non_dp: ydata-sdk / YData Fabric Synthesizers | 11 | 11 | 0.000 | 830 | - |
| positive_control: subsample / subsample_40pcnt | 6 | 6 | 0.000 | 588 | - |

*POST HOC (amendment A1): defined after the first run, reported as exploratory. 'Copy': at least 99.9% of the release's distinct incomes occur in its own private source and none occurs only in another state's. Generated from `results/crc/crc_channel_audit.json`.*
<!-- END GENERATED: crc-value-sets -->

## What this shows

Read every figure from the generated tables above.

- **The exact row count is published by most DP releases.** Under add/remove-one DP the exact
  count is private. P1 predicted at least 90% and did not hold; the share is still a large
  majority, and every SmartNoise `aim`, `mst` and `patectgan` release has exactly the source's row
  count.
- **Rare private extremes are reproduced by several DP algorithms, at every epsilon they were run
  at, and never by chance.** The chance control (the other two states' private extremes, which a
  release cannot learn from its own input) matched no DP release. P2 held.
- **P3 did not hold, and that is the main finding.** It predicted that SmartNoise `aim` and `mst`
  would be clean because they spend budget on a DP preprocessor. They are not: every one of their
  releases that contains income reproduces income values from the private table, including the
  national maximum, which one person holds.
- **Why, post hoc (amendment A1).** In those releases the set of distinct incomes is the private
  table's own set: all of their values occur in the private source, none occurs only in another
  state's, and they output a large share of the private table's singleton incomes (each held by
  one person). That is what a categorical domain read from the private data looks like, and it
  holds at the smallest epsilon run. This is the "metadata violation" Annamalai et al.
  (arXiv:2405.10994) found by reading library code; here it is measured in published benchmark
  releases. The cause is traced in the next section.
- **synthcity `pategan` shows the same signature.** Six of its seven DP releases that contain
  income copy the private income value set (read the value-set table). Cause read in the source
  (2026-11-05, `vanderschaarlab/synthcity`, `src/synthcity/plugins/core/dataloader.py` at its
  latest commit `b96c8df`, and `plugins/core/plugin.py`): before any generator runs,
  `Plugin.fit` calls `DataLoader.encode()`, which fits a scikit-learn `LabelEncoder` on every
  column whose dtype is text (or that has fewer than 15 distinct values), on the private data,
  with no noise and no budget; `Plugin.generate` maps the output back with
  `LabelEncoder.inverse_transform`, so every released value of such a column is one of the
  private table's values. The income code `N` makes PINCP a text column, as in SmartNoise.
  `CONFIDENCE: med-high` on the mechanism (read, not run): we have **not reproduced** it, we did
  not check which synthcity version the CRC used, and the one PATEGAN release that does not copy
  is unexplained.

## The cause, traced in the library source

Read from `opendp/smartnoise-sdk` at commit `677d0bb` (`synth/snsynth/transform/`; `type_map.py`
last changed 2022-12-24 and `label.py` 2022-10-09, so both predate the CRC runs of 2023).

1. **A numeric column with a text code is typed categorical.** When no column types are given,
   `TableTransformer.create` calls `TypeMap.infer_column_types`, which types a column
   `categorical` if any of its first cached values is a string (`type_map.py`, the
   `isinstance(v, str)` branch). In the CRC sources, PINCP and POVPIP carry the code `N` (not
   applicable, e.g. for children), so they load as text columns; WGTP and PWGTP are pure integers
   and are typed `continuous`.
2. **A categorical column's categories are read from the data, for free.** The `cube` style used
   by `aim` and `mst` encodes a categorical column with `LabelTransformer`, whose `_fit` adds every
   value it sees as a category; it does not override `needs_epsilon` (the base class returns
   `False`), so no budget is charged and no noise is added. A continuous column instead goes to
   `BinTransformer`, which asks for budget when its bounds are unknown: that is what the
   `preprocessor-epsilon` in the CRC variant labels pays for.
3. **The only warning stays silent.** `infer_column_types` warns ("may risk privacy leaks") only
   when more than 80% of the cached values of a text column are distinct; the income column of
   each CRC source is far below that.

This matches the measurement column for column: the two columns with a text code copy the private
value set, the two pure-integer columns do not. `CONFIDENCE: high` that this is the mechanism in
the library. Not verified: whether the CRC team relied on inference or listed the columns as
categorical themselves; `LabelTransformer` reads the categories from the data either way, so the
outcome is the same.

## Reproduced on the library's default path

SmartNoise MST run on the public Massachusetts source, read with a plain `pandas.read_csv` and
**no column types given**, so the library infers them; then a second arm with income passed as a
continuous column with its public range from the data dictionary (the fix).

<!-- BEGIN GENERATED: crc-repro -->
| arm | epsilon | income typed as | income categories = private value set | released incomes from the private set | private singleton incomes released | private maximum released |
|---|---:|---|---|---:|---:|---|
| default (types inferred) | 1 | LabelTransformer | yes (1414) | 1.000 | 690 of 751 | yes |
| default (types inferred) | 10 | LabelTransformer | yes (1414) | 1.000 | 545 of 751 | yes |
| fix: income continuous, public range | 1 | BinTransformer | - | 0.000 | 0 of 751 | no |
| fix: income continuous, public range | 10 | BinTransformer | - | 0.000 | 0 of 751 | no |

*smartnoise-synth 1.0.8, mbi 1.1.0, pandas 2.3.3, Python 3.11.4; columns AGEP, SEX, PINCP, POVPIP, WGTP; income read as dtype `object`; seed 20261105. Generated from `results/crc/smartnoise_repro.json` (runner `scripts/repro_smartnoise_category_leak.py`, run outside the project environment).*
<!-- END GENERATED: crc-repro -->

- **The default path leaks.** Income is typed categorical, its category list is exactly the
  private table's set of incomes, every released income comes from that set, and most incomes held
  by a single person in the private table appear in the release, including the maximum.
- **The fix closes it.** With income as a continuous column bounded by the public range, no
  released income comes from the private set and no singleton income is released.
- **More noise discloses more of the list.** The default path releases more singleton incomes at
  the smaller epsilon (read the two default rows). Noise spreads the sampled values over the whole
  category list, and every entry of that list is a value from the private table. `INFERENCE:` this
  is the expected behaviour of a noisy marginal over a data-derived domain, not a quirk of one
  seed; one seed per arm was run. `CONFIDENCE: med`.
- **Repeated over five seeds** (below; outside the preregistration). The default path copies in
  every run at both epsilons and the fix closes it in every run; the private maximum is released in
  most default runs, not all.

<!-- BEGIN GENERATED: crc-repro-seeds -->
| arm | epsilon | runs | private singleton incomes released (min-max) | private maximum released | released incomes from the private set (min share) | income categories = private value set |
|---|---:|---:|---:|---:|---:|---:|
| default (types inferred) | 1 | 5 | 679-696 of 751 | 4 of 5 | 1.000 | 5 of 5 |
| default (types inferred) | 10 | 5 | 534-550 of 751 | 4 of 5 | 1.000 | 5 of 5 |
| fix: income continuous, public range | 1 | 5 | 0-0 of 751 | 0 of 5 | 0.000 | - |
| fix: income continuous, public range | 10 | 5 | 0-0 of 751 | 0 of 5 | 0.000 | - |

*Seeds 20261105, 20261106, 20261107, 20261108, 20261109; smartnoise-synth 1.0.8, mbi 1.1.0. Generated from `results/crc/smartnoise_repro_seeds.json` (runner `scripts/repro_smartnoise_category_leak.py --seeds 5`, run outside the project environment and outside the preregistration).*
<!-- END GENERATED: crc-repro-seeds -->

- **The seed does not fully determine a run.** Re-running seed 20261105 gave a different count from
  the single-seed table above (read the two tables): `numpy.random.seed` evidently does not fix
  every source of randomness in smartnoise-synth/mbi MST in this environment. `INFERENCE:` an
  unseeded generator inside the library; not traced. The single-seed table is therefore one draw,
  not a reproducible value; the five-seed ranges are the figures to quote.
- **P4 did not hold: the positive control flags fewer releases than predicted.** A 40% subsample
  only contains a singleton extreme with probability 0.4 per extreme, so the extreme test is
  conservative; the value-set measure flags every subsample release that contains income.
- **No DP release states a seed** (P5 held). The seed channel is closed in this archive.

## Limits

- 229 of the 260 DP releases were generated by NIST's own CRC team, mostly with library defaults.
  The result describes those configurations as run in the benchmark, not every way a producer
  could use the libraries.
- The value-set measure is post hoc and is reported as exploratory, not as a tested prediction.
- An absent flag is not a closed channel: a release can use a data-derived domain without
  outputting its extremes, and a column outside the four high-cardinality ones was not tested.
- The CRC sources are public. Nothing here harms a real person; it measures what the releases
  would disclose about a private source.
