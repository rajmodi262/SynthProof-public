# W16 — who is exposed (rarity curve) and does the real-release leak replicate (NIST, confirmatory)

**Status: DRAFT, 18 Nov 2026. Not committed, not run.** Part A runs only after W15 (memory).
CORRECTION: W14e's code computed value sets for PINCP, POVPIP, WGTP and PWGTP (stored in
results/crc/crc_channel_audit.json; only PINCP was reported). Those four are NOT unexamined.
Part B therefore uses only columns W14e never loaded.

## Why
Novelty push (NOVELTY_PUSH.md). Ganev et al. 2025 (arXiv 2504.08254) show domain extraction
breaks DP with one worst-case record on toy setups. W16 asks two questions they do not:
(A) how the certified exposure falls as a value is shared by more people, and
(B) whether the copying of private values in REAL published DP releases (NIST CRC archive)
replicates on columns never examined.

## Part A — rarity curve (certified δ by number of holders)
As W15 (one canary per run, inclusion 1/2, Clopper–Pearson, Bonferroni, conservative failures),
except the canary's new category token is held by **k** rows instead of one: the canary is k
real rows (drawn as in W15), all with the same new token, included or excluded together. This is
group privacy: (ε, δ)-DP for one record implies (kε, k·e^{(k−1)ε}·δ)-DP for groups of k, so the
certified quantity per k is reported as δ_LB at the group budget kε (stated ε = 1).
- k ∈ {1, 2, 3, 5, 10}; 200 runs per (configuration, k).
- Configurations: smartnoise-synth 1.0.8 `mst` (data-derived), DPSynth MST (data-derived),
  `dp_histogram_public` (control). Table: `planted` (W15 base). Categorical channel only.
- **R1.** For both data-derived configurations, the share of included groups whose token
  appears (x1/n1) does not decrease from k = 1 to k = 10 (monotone non-decreasing point
  estimates). **R2.** The control certifies δ_LB = 0 at every k.
- Reported (no prediction): δ_LB(kε) per k; the k at which appearance first exceeds 0.99.

## Part B — NIST CRC real releases, confirmatory replication
Archive `data/crc/crc_data_and_metric_bundle_1.3.zip` (sha c32803ac…, as W14e). Rule fixed here:
- **Columns (rule on SOURCES only, computed 18 Nov before any release was opened):** columns W14e
  never loaded (not in AGEP, NOC, NPF, PINCP, POVPIP, WGTP, PWGTP) with at least 10 one-person
  values in each of the three sources. Result: **INDP only** (one-person values: ma 34, tx 17,
  national 14; every other unloaded column has 0 or 1).
- **Measures per DP release containing INDP:** (i) own one-person INDP values released (values
  held by one person in that release's own source); (ii) other-state-only INDP values released
  (values in another state's source and not in its own: a generator reading its domain from its
  own data cannot emit them).
- **B1.** Every smartnoise-synth `aim` and `mst` DP release that contains INDP releases at least
  one own one-person INDP value. **B2.** Those releases emit 0 other-state-only INDP values.
- Reported (no prediction): the same two measures for every other DP algorithm in the archive.

## Not claimed
Group privacy bounds are standard (cited). Part B is observational: it shows releases contain
private value sets, not a certified δ (the archive's generators cannot be re-run with canaries).

## Before approval
- [ ] runner `scripts/run_w16.py` (reuses run_w15.py's canary/certify logic with k rows)
- [ ] Part B script reuses `scripts/run_crc_channel_audit.py` value-set code; column list logged first
- [ ] tests on fake data; commit before any run
