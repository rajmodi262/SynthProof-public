# Gate 1 — is the δ support-witness result already published?  (18 Nov 2026)

**Verdict: PASS, with one correction to how we may state it.  CONFIDENCE: med** (one search
pass, four closest papers queried at source; not saturated).

## The correction (important)
The inequality itself is **not ours and not new**. If an event has probability 0 on the
neighbouring dataset, (ε, δ)-DP forces δ ≥ its probability on the other one; this is the
textbook reading of δ as the probability of a "catastrophic failure" / infinite privacy loss
(e.g. Kifer et al., arXiv 2209.03310, uses the term "catastrophic failure"; read only as a
search excerpt, so cite it only after reading). The paper must present it as a known
consequence of the definition and claim only what follows.

## What we did NOT find anywhere (the claim that survives)
A **measured, certified lower bound on δ** for **data-derived metadata** (category domain,
bounds) in **real DP synthetic-data libraries**, from **output-only** audits. The closest
works stop short of it:

| Work | What it does with data-derived metadata | Source checked |
|---|---|---|
| Annamalai et al., USENIX Sec 2024 (arXiv 2405.10994) | Finds the "metadata violation" by **reading the code**, then crafts neighbouring datasets "such that the domain of D is the same as D′" **to avoid it**; no ε or δ for it | full text searched (δ, metadata, ∞) |
| Ganev et al., TPDP 2026 (arXiv 2604.18352) | "we disable domain compression to avoid additional sources of bias" | queried at source |
| Cebere et al. (arXiv 2602.17454) | Reports such bugs (dpmm, Diffprivlib); reports **no** ε, infinite ε or δ for them | queried at source |
| Amin et al. (arXiv 2606.16952) | Output-only ε lower bound from natural rare values; δ only as a small relaxation of their ε bound ("for practical δ ≤ 1e-4, the shift 2δ is negligible"), never bounded from below | queried at source |
| Zero-Run auditing (arXiv 2605.14591) | Post-hoc ε audits of trained models; unrelated to metadata | queried at source |

## Consequences for the plan
1. Novelty claim, worded safely: *"Using the standard fact that an event impossible without a
   record bounds δ from below, we certify, from output alone, lower bounds on δ for the
   data-derived metadata channel of N DP synthetic-data libraries, orders of magnitude above
   their configured δ. We found no prior work that measures this channel; Annamalai et al.
   and Ganev et al. explicitly design their audits to avoid it."*
2. Statistics must be valid: canaries in one run are **not independent**, so a pooled
   per-canary binomial interval is not rigorous. W15 must use one designated canary per run
   (chosen at random before the run) or a run-level estimator, fixed in the prereg.
3. When excluded canaries can appear (correct mechanisms), the bound is
   δ ≥ p_in − e^ε · p_ex and depends on ε; report it as a curve over ε.
4. Read Kifer et al. 2209.03310 in full before citing it.

## Still open (weak points of this verdict)
- No systematic DBLP sweep yet (planned in WS7). A 2026 workshop paper could exist.
- The "catastrophic failure" literature (e.g. probabilistic DP) may already discuss
  metadata; check in WS7.

## Pilot on existing data (exploratory, NOT preregistered, NOT for the paper)
`results/planted_bench/PILOT_delta_witness.txt`, from W14n/W14o runs that record per-run
included/appeared counts (W14m lacks `targets`; 100 W14n runs lack appearance fields: skipped).
Canaries pooled as if independent, which they are not, so intervals are indicative only.
- Data-derived domains: excluded canaries never appear (p_ex = 0 in every such cell), while
  included ones appear at 47-97% (5 data-derived cells); e.g. smartnoise-synth MST default: p_in lower bound ~0.78
  against a configured δ of 1e-9.
- Correct mechanisms (public-domain DP histogram; MST with public domain): excluded canaries
  appear about as often as included ones, so no δ violation is implied: the control behaves.
- DPSynth with a declared domain: nothing appears (p_in = 0): no violation.
Conclusion: the effect is large and the controls separate cleanly, so W15 is worth
preregistering. Design W15 so each run contributes ONE pre-chosen canary per channel.

## CORRECTION after the systematic sweep (18 Nov, LIT_SWEEP.md, 239 papers)
Gate 1 MISSED the closest work: **Ganev, Annamalai, Mahiou, De Cristofaro, "Understanding the
Impact of Data Domain Extraction on Synthetic Data Privacy", arXiv 2504.08254 (Apr 2025)**.
Read at source (arXiv HTML, full text searched): it compares three domain strategies (provided,
extracted from the input, extracted with DP) for PrivBayes and MST, and shows with a worst-case
target record and membership-inference AUC that extracting from the input "breaks end-to-end DP
guarantees and leaves models vulnerable". It studies NUMERIC domains (min/max, discretisation);
the word "categorical" does not occur; it gives no δ or ε lower bound, no certification, no
canaries, no real-library survey. Companion: Ganev et al., "The Importance of Being Discrete",
arXiv 2504.06923 (discretisation).
**Revised claim (narrower, still open):** we certify, with confidence bounds, a δ lower bound for
data-derived metadata — categorical lists, numeric ranges and release size — across real
libraries and real tables from output alone, and ship it as a CI check. The PHENOMENON
(domain extraction breaks DP) is Ganev et al. 2025's and Annamalai et al. 2024's; cite both first.
Revised novelty estimate: 5 (not 6); confidence that no one certifies δ for this channel: medium.

## Prop. 6 (release-only δ bound): second prior-art pass, 19 Nov 2026 (00:45 IST)
Two targeted searches (research category + general web). Two papers were read at source with a question:
- **Gen-LRA, arXiv 2508.21146 v2** ("Privacy Auditing Synthetic Data Release through Local Likelihood
  Attacks"): a membership-inference attack that uses the release AND an independent reference sample
  from the same population. It certifies no ε or δ bound and does not use data-derived domains or
  structural zeros. It is not prior art for Prop. 6; cite it as a release-only MIA (it needs reference data).
- **Ponomareva et al., arXiv 2512.03238 v2** ("How to DP-fy Your Data", practical guide, 15 Google
  authors): says the methods "assume ... a categorical domain with a fixed, known set of possible values"
  and recommends data-independent discretisation. It proposes no detection or certification from a
  release. Cite it as practitioner guidance that assumes a public domain.
Also seen, already known: Zero-Run auditing (2605.14591), Cebere et al. (2602.17454), Golob et al. SoK (2606.08372).
**Verdict unchanged:** we found no prior work that certifies a δ lower bound from a published synthetic-data
release alone via a structural zero. CONFIDENCE: med (two passes, not saturated; no DBLP sweep for 2026 workshops).
