# Novelty push (18 Nov 2026): from ~5 to ~7-8, honestly

Starting point: the phenomenon (domain/metadata read from the data breaks DP) is known —
Annamalai et al. 2024, Ganev et al. 2025 (arXiv 2504.08254, numeric domains, MIA AUC, toy setups).
Our certified δ (W15) is new but narrow (novelty ~5). Five additions, each real, none invented:

| # | Contribution | Status | Lift |
|---|---|---|---|
| 1 | **Real published DP releases leak real people** (NIST CRC archive): every smartnoise-synth `aim`/`mst`/`patectgan` DP release with income copies the private income value set at ε = 1, 5, 10, outputting up to ~1,460 one-person incomes (results/CRC_CHANNEL_AUDIT.md, generated). Post hoc so far → W16 Part B makes it confirmatory on columns never examined | evidence exists; W16-B drafted | high |
| 2 | **Version history**: since when has each library shipped the leak? 51 PyPI versions (smartnoise-synth 4, synthcity 24, DataSynthesizer 14, dpmm 9). Method: static source check of the domain-fitting code per version, then `plantedbench witness` on oldest, newest and each version where that code changes | plan (W17); needs installs → after W15 | high |
| 3 | **Ecosystem scan**: run `witness` on every installable open-source DP tabular generator (list to compile from LIT_SWEEP + PyPI search), not only 5 | plan (W18); after W15 | medium-high |
| 4 | **Theory predicts measurement**: Prop. 5 (THEORY_W15.md) predicts p1 = 1 − E[(1 − q)^n] from each library's noise scale; compared with W15 per library and table | derivation done; σ per library to read from source | medium |
| 5 | **Who is exposed**: rarity curve, certified exposure for values held by k = 1, 2, 3, 5, 10 people (W16 Part A, group privacy) | W16-A drafted | medium |
| + | `plantedbench witness` + CI gate (done, 5c51a6a); upstream fix PR #648 (open) | done / waiting | medium |

**Framing for PoPETs:** a large-scale, preregistered measurement study of a deployed privacy
failure: real published releases, the libraries that produced them, how long they have shipped
it, who is exposed, a model that predicts it, and a check that stops it. Not "we found a bug".

**Order (memory-safe):** W15 (running) → W16 (A: ~3 fits configs × 5 k × 200; B: no fits, file
analysis only, can run any time after its prereg is committed) → W17/W18 (installs; one env at a
time). Honest projected novelty with all of it: 7-8, not 9.

## Result: W16 Part B (preregistered 474aef9, run 18 Nov) — CONFIRMATORY real-release evidence
results/crc/w16b_indp.json. 32 DP releases in the NIST CRC archive contain INDP (industry code).
B1 held (every smartnoise-synth aim/mst release emits ≥1 own one-person INDP value) and B2 held
(0 other-state-only values). Beyond the prediction: 30 of 32 DP releases, across smartnoise-synth
(aim, mst, mwem, patectgan), Genetic SD, MWEM+PGM and synthcity pategan, emit one-person INDP
codes; several emit all 34 of Massachusetts' one-person codes, at ε down to 1; no release emits a
code present only in another state's source (the signature of a domain read from own data).
Caveat for the text: INDP codes come from a public code list, so state "the released code set is
read from the private data", not "an individual's industry was disclosed".
This widens the real-world finding from 3 algorithms (income, post hoc) to 6 libraries/algorithms
(industry, confirmatory). Novelty item 1 is now backed by a preregistered result.

## NEW (18 Nov): release-only certification — the strongest novelty candidate
Theorem-level idea (plantedbench/release_bound.py, tests/test_release_bound.py incl. a worst-case
coverage simulation): if a library reads a category list from the data, each one-person value v_j
satisfies P[v_j appears | D − j] = 0, so P[v_j appears | D] ≤ δ. With S one-person values and m
of them in ONE published release, Markov gives δ ≥ α·m/S (no independence assumption); R
independent releases add a Hoeffding bound. No generator access, no re-running, no canaries.
Applied to counts ALREADY measured (income W14e post hoc; INDP W16-B preregistered) — this adds
the bound, not new measurements: results/crc/release_bound.{json,md}. 72 of 90 NIST DP
configurations certify δ > 0 (64 with a traced premise); typical δ ≥ 0.02–0.025; e.g. Genetic SD
states δ = 1e-5 but certifies ≥ 0.023 on INDP (premise conditional: code not read).
Limits to state: a single release caps the bound at α/2 (Markov); stated δ is missing ("nan") for
smartnoise-synth/synthcity rows in the archive, so compare with each library's own default δ
(read from its code); the premise must be established from source per library.
Prior art (arXiv, 18 Nov, one pass): Zero-Run auditing 2605.14591 (models, member/non-member
sets) and Natural Identifiers 2606.24408 (LLMs) audit post hoc but not synthetic-data releases
via a structural zero. Novelty of this idea: medium-high, confidence medium.
Revised projection with this + W15 + W16 + plans: 7-8 (+ this is the headline candidate:
"we certify, from public information alone, that published DP releases violate their δ").

## 18 Nov, ~10:30 — Option 1 (automatic leak finder) prior-art check: KILLED as a method claim
Read in full text: Cebere et al., arXiv 2602.17454 (Feb 2026), "Privacy in Theory, Bugs in
Practice: Grey-Box Auditing of DP Libraries" (Re:cord-play, package github.com/ObliviousAI/dp-recorder).
It runs instrumented code on neighbouring datasets with identical randomness and flags
data-dependent control flow, including metadata/domain read from private data (dpmm AIM and
PrivBayes via `_domain = df.max()+1`; diffprivlib label-space). It is automatic, CI-oriented and
released. Building "an automatic structural-zero finder" would duplicate it (their own stated
future work is automatic invariant discovery). Do NOT build it.
What survives, stated against Re:cord-play (verified, not inferred):
- Theirs is grey-box (manual `ensure_equality` annotations, seed control, code instrumentation)
  and returns a binary falsification. Ours is black-box (and release-only, Prop. 6) and returns a
  certified δ magnitude. Complementary, not competing.
- Not in their Table 1/2: smartnoise-synth MST/AIM/PATE-CTGAN, DataSynthesizer, synthcity PATE-GAN,
  and dpmm's PIPELINE categorical imputation (table_binner: `categories = series.unique()` with
  only a "PrivacyLeakage" warning). That pipeline path is the one dpmm's README says
  "guarantee[s] that no privacy leakage is occurring"; it is still on dpmm main (checked
  18 Nov 2026) and is what W15 certifies at δ ≥ 0.69 (planted, interim).
- Their Table 1 reports no invariant violation for dpmm MST at commit e5cd92b (2025-11-21); upstream
  commit b784592 (2026-01-12, "Fix domain privacy leak") then removed the same data-derived
  domain from mst.py too. Possible false negative of theirs; do not claim it without reading
  their test configuration.
- Deployment gap (verified on PyPI/GitHub): dpmm's model-level fix is on GitHub since Jan 2026 but
  the latest PyPI release is still 0.1.9 (2025-08-28), so `pip install dpmm` ships the leak.
Other arXiv hits this pass (abs search): 2605.21378 (Apple DP framework audit), 2606.16952
(Phantoms and Disclosures, already cited), 2604.18352, 2605.14591 — none certifies δ from releases.

## Option 2 (published releases in the wild): candidates found
Hugging Face and Zenodo: no DP synthetic tabular release with a public source (searched names and
full-text; only event-log DP releases 5599454/4601139 and PALSYN 17570783, a different data type).
NIST CRC repo (usnistgov/privacy_collaborative_research_cycle) has three archives NOT yet used:
1. crc_privacy_metric_benchmark_data.zip (1.7 MB): smartnoise AIM and MST at several ε + ground
   truth + a WITHHELD same-schema set (built by NIST for benchmarking privacy metrics).
2. 2025_red-teaming: practice problem 25 (1.1 MB, ground truth + one release per method incl.
   smartnoise MST and AIM) and problems 1-24 (4.1 MB, MST at e1/e10; ground truth not public).
3. crc_sbo_data.zip (94.4 MB): Survey of Business Owners, a second schema.
Downloads need the user's yes (standing rule). Analysis would be file-only (no fits): one-person
values from the ground truth, their appearance in each DP release, Prop. 6 bound; and the withheld
set gives a clean control (values unique to the withheld set must never appear).
