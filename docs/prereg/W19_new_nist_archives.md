# W19 — Release-only certification on three NIST archives not used before

Preregistered 18 Nov 2026, before any value in these archives was compared with anything.
Read so far: file names, sizes, SHA-256, CSV headers, release metadata JSON, SBO data dictionary
keys and config. No release has been compared with its source. Analysis is file-only (no fits).

## Inputs (downloaded 18 Nov 2026 from github.com/usnistgov/privacy_collaborative_research_cycle,
branch research-acceleration-bundle; pinned SHA-256)
- benchmark: `crc_privacy_metric_benchmark_data.zip` ee3071ab…d007559 (matches NIST LFS oid).
  Source `ground_truth_input_data_2019/national2019_demographic_focused.csv`;
  withheld `withheld_data_2018/national2018_demographic_focused.csv`.
- redteam: `2025_red-teaming/NIST_Red-Team_PracticeProblem.zip` 4b0c88ed…ed09b.
  Source `25_Demo_25f_OriginalData.csv`; no withheld set.
- sbo: `crc_sbo_data.zip` 3e5bcee5…bd8de13 (matches NIST LFS oid).
  Source `SBODataExcerpts/sbo_target.csv`; withheld `SBODataExcerpts/sbo_withheld.csv`.

## Releases tested (DP; 11)
benchmark: smartnoise-synth AIM ε=1, AIM ε=10, MST ε=1. (MST ε=10 and CART are byte-identical to
files in CRC bundle 1.3, already analysed in W14e/W16-B: excluded as not new.)
redteam: AIM ε=1 (25f), MST ε=10 (25f).
sbo: smartnoise-synth MST ε=1, 5, 10; PATE-CTGAN ε=1, 5, 10.
Non-DP releases in the same archives are reported descriptively only, never in a prediction.

## Stated δ
The archives record δ as empty. Defaults read from smartnoise-synth 1.0.8 source: MST and AIM
`delta=1e-9`; PATE-CTGAN `delta = 1/(n·sqrt(n))`, n = source rows. NIST's library version is not
recorded; the comparison is stated as "against the library default".

## Measures (per DP release r and column c present in both r and the source T)
Values read as strings (`dtype=str, keep_default_na=False`), as in W16-B.
- One-person values S_c: values with count 1 in T_c, minus any value the SBO data dictionary lists
  for c (public code list). benchmark/redteam have no dictionary: nothing removed, stated as a
  caveat (some ACS codes come from public lists).
- m_rc = number of values of S_c present in r_c.
- Control O_c (benchmark, sbo): values present in the withheld set but absent from T_c (and from
  the dictionary). o_rc = number present in r_c.
- Domain closure (decided per column BEFORE m is computed, from r and T only): c is "closed" if
  every value of r_c is a value of T_c or of the dictionary. Closed columns are where the
  structural premise of Prop. 6 is observable (output domain = input values); the smartnoise-synth
  categorical path that produces it was traced in source in W14e.
- Release-only bound (plantedbench/release_bound.py, Prop. 6, Markov): for closed columns with
  S_c > 0, δ ≥ α'·m_rc/S_c with α' = 0.05 / (number of closed columns with S_c > 0 in r).
  Report the max over columns.

## Predictions (confirmatory)
- R1 (leak): every tested smartnoise-synth MST and AIM release (8) has Σ_c m_rc ≥ 1.
- R2 (signature): for every DP release with a withheld set and Σ_c m_rc > 0, the pooled rate
  Σm/ΣS exceeds Σo/ΣO, one-sided Fisher exact p < 0.05/9 (Bonferroni over the 9 releases with a
  withheld set). Releases with Σm = 0 are "not testable".
- R3 (certification): in each of the three archives, at least one DP release certifies
  δ > its library default by the bound above.
A prediction with no testable release is reported "not testable", never "held".

## Not claimed
Not that a specific person's record was disclosed (S_c may include values from public code lists
in benchmark/redteam). Not a claim about NIST: the archives are published for exactly this study.

## Output
`scripts/run_w19.py` → `results/crc/w19_new_archives.json`; tests in `tests/test_run_w19.py`
on toy tables.

## Result note (18 Nov 2026, after the run; generated numbers in results/crc/w19_new_archives.json)
Two code corrections were made AFTER the first run and are stated here, not hidden:
(1) scoring now applies the prereg's own "not testable" rule to releases with no one-person value
(it had scored them "did not hold"); (2) the SBO dictionary declares numeric columns as ranges
{min, max, step_size}; the first run read those as three literal values, which wrongly counted
public in-range values (e.g. PCT1, owner percentage 0-100) as one-person values and produced a
spurious SBO "certification". Values on a declared grid are now public. Both fixes have tests.
Outcome after the fixes: R1 held (2 testable: redteam AIM ε=1, MST ε=10); R2 not testable (no
release with a withheld set has a one-person value outside the declared domain); R3 held for the
only testable archive (redteam). benchmark (coarsened demographic feature set) and SBO (every
column's domain declared publicly) contain no structural zero to certify: the channel does not
exist there, which is what declaring the domain is supposed to achieve.
