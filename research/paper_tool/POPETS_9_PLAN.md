# Plan: "Planted Values" to 9/10 in every angle, for PoPETs 2027 (deadline 28 Feb 2027)

Written 18 Nov 2026. Supersedes `JISA_10_PLAN.md` as the main plan; JISA stays the fallback.
**Owners:** [C] Claude (code, runs, preregistrations, tables, figures, verification, mock review) ·
[T] team (all prose: Claude never ghostwrites the paper) · [G] guide (decisions, approval).
**Standing rules that bind every step:** preregister before any run; no hand-typed numbers (every
number is a macro from a committed result file); no citation without a fetched DOI/arXiv id; ask
before downloads; one heavy job at a time; never push/merge/tag without the user's word; failed
predictions are reported, never hidden.

---

## 1. What "9" means for each angle (the acceptance test)

| Angle | Now | 9 means, concretely | Main workstream |
|---|---|---|---|
| Novelty | 3 | A result nobody published: a **support-witness auditor** that certifies a lower bound on δ (at every ε) for any data-derived public parameter, with a proof, measured across libraries and channels | WS1, WS2 |
| Headline result | 3 | An uncapped headline: "library X at stated (ε, δ) = (1, 1e-9) has true δ ≥ p̂ for every ε", p̂ a Clopper–Pearson bound, plus the ε bound shown as instrument-limited | WS1 |
| Theory | 2 | Threat model, definitions, 3 propositions with proofs (support witness; one-run validity with failures counted wrong; ceiling), checked line by line against the code | WS2 |
| Realism | 3 | Main results on ≥ 5 real, privacy-relevant tables; synthetic pair kept as the controlled benchmark; the CFP's "why this extrapolates" paragraph | WS3 |
| Rigor (incl. post-hoc) | 4–8 | ONE new confirmatory study (W15) with frozen rules on fresh canaries and new data; every earlier result relabelled as pilot; one prereg table | WS4 |
| Size of evaluation | 5 | ≥ 6 libraries, current + tested versions, ≥ 3 channels (categories, numeric bounds, row count), ε grid, cost per cell | WS3 |
| Comparison | 4 | Same releases scored by ≥ 3 baselines (nearest-record MIA, Synth-MIA attacks, Annamalai-style black-box game) + compute cost vs a tight audit | WS5 |
| Structure & writing | 4 | PoPETs-format paper with the outline in §4; 3 mock-review rounds averaging ≥ "weak accept" | WS6 |
| Related work | 5 | 60+ verified references from a documented search; a positioning table vs the 6 closest works | WS7 |
| Artifact | 9 | PoPETs artifact review ready: anonymous repo, Docker, one command, licence, CI green | WS8 |
| Ethics & disclosure | 9 | Ethics section per PoPETs, disclosure log, maintainer replies, upstream fix status; fully anonymised | WS8 |

**Honest limit.** Novelty and headline reach 9 only if Gate 1 passes. If the support-witness δ
argument is already published, those two cap near 6–7, and the plan switches to JISA (§6).

---

## 2. Workstreams

### WS1 — The new headline: support-witness δ bound  [C]
- **Claim (to verify, then preregister as W15a):** if a pipeline's public parameter (category
  list, min/max, row count) is read from the data, there is an output event S with
  P[S | record absent] = 0. (ε, δ)-DP then forces δ ≥ P[S | record present] at *every* ε.
  A Clopper–Pearson lower bound on the appearance rate of included canaries certifies δ.
- **Data already on disk:** every run in `results/planted_bench/certified_audit_w14*.jsonl`
  records `included`, `appeared_included`, `appeared_excluded` (3,102 runs). Use it ONLY as a
  pilot; the paper's numbers come from W15 (WS4), so no number is read before its prereg.
- Deliverables: `plantedbench/witness.py` (+ tests, incl. a reintroduction test: a correct
  mechanism must certify δ ≈ 0); table "certified δ vs library δ"; figure on log scale.

### WS2 — Theory  [C drafts maths for checking; T writes the section]
- Threat model: auditor with black-box run access; what is and is not certified.
- Definitions: add/remove and replace-one neighbours; data-derived public parameter; witness event.
- Prop. 1 (support witness ⇒ δ ≥ p), for both neighbour relations, with proof.
- Prop. 2 (one-run bound stays valid when failed runs count as wrong; δ by union bound).
- Prop. 3 (ceiling as a function of r and α; why 6.50 is the instrument, not the leak).
- Each equation checked against `plantedbench/audit.py` and `witness.py` by a test.

### WS3 — Real data, more libraries, more channels  [C]
- Real tables on disk: Adult, Diabetes-130, Texas hospital, ACS, German credit, Bank marketing
  (`data/`). Canaries go into a naturally sparse column of each; also count *natural* singleton
  values that leak with no planting (extends W14n's natural-target ablation).
- Libraries: smartnoise-synth (mst, aim), dpmm, synthcity (privbayes + GAN), DataSynthesizer,
  DPSynth, plus 1–2 more if they install cleanly. **Current versions need installs: ask first.**
- Channels: categorical domain (have), numeric bounds (min/max), row count, published seed
  (the W14 channel audit already measured some of these; reuse its code).
- Cost table: wall-clock and fits per certified cell.

### WS4 — One clean confirmatory study (W15)  [C, G approves the prereg]
- Freeze: decision rules, canary sizes per library, r, α, datasets, libraries, versions.
- Preregister W15 (commit hash before any run), run on fresh canaries and the real tables.
- Every W14i–W14o result becomes "pilot" in the paper, summarised in one table with its outcome.
- This answers "tuned until it worked": the final numbers come from a study that could fail.

### WS5 — Baselines  [C]
- Same releases scored by: nearest-record MIA (have), Synth-MIA testbed attacks
  (`ward2025synthmia`, needs install: ask), a black-box membership game in Annamalai et al.'s style.
- Compute comparison with tight auditing (Ganev et al.: ~10,000 fits) from their reported numbers.
- Expected story: record-level attacks certify ≈ 0; the witness certifies δ ≫ library δ.

### WS6 — The paper  [T writes; C supplies every number, table, figure, and checks]
Outline in §4. PoPETs template and length from the submission guidelines page (check it in
week 1: the CFP page does not state the limit). Mock reviews in §5.

### WS7 — Related work  [C searches and verifies; T writes]
- Documented search (DBLP + arXiv + PoPETs/USENIX/CCS/S&P 2022–2026) for: metadata/domain
  leakage, DP auditing (one-run, tight, black-box), synthetic-data attacks, DP library bugs,
  SDC practice. Every entry fetched at source; peer-reviewed version preferred.
- Positioning table: us vs Annamalai, Cebere, Amin, Ganev, Steinke, Synth-MIA on access needed,
  what is certified, cost, controls, libraries covered.

### WS8 — Artifact, ethics, anonymity  [C, user clicks where accounts are needed]
- Anonymous repository (e.g. anonymous.4open.science) + Docker image + `make reproduce`.
- Strip identifying details: OpenDP issue/PR numbers, GitHub links, disclosure dates that name us.
- Ethics section: synthetic and public data only, disclosure timeline (anonymised), replies.
- Help the upstream fix land (OpenDP PR) only as the maintainers ask; record its status.

---

## 3. Calendar (today Tue 18 Nov 2026 → submit Sun 28 Feb 2027, internal deadline 21 Feb)

| Week | Dates | Work | Exit check |
|---|---|---|---|
| 1 | 18–24 Nov | **Gate 1**: prior-art search on the δ witness [C]; pilot on existing jsonl, labelled pilot [C]; faculty showing 24–25 Nov [T] | Gate 1 decided |
| 2 | 25 Nov–1 Dec | Theory draft + proofs checked against code [C]; W15 prereg draft [C]; ask approval for installs [user] | Prereg ready for guide |
| 3 | 2–8 Dec | Guide approves W15 [G]; installs; `witness.py` + tests [C]; outline agreed [T] | W15 committed before any run |
| 4–6 | 9–29 Dec | Run W15: real tables × libraries × channels; baselines [C]. Team writes Background, Threat model, Theory [T] | All W15 results committed |
| 7 | 30 Dec–5 Jan | **Gate 2**: do the results hold? Tables + figures generated [C] | Gate 2 decided |
| 8–9 | 6–19 Jan | Team writes Results, Discussion, Related work [T]; references verified [C] | Full draft v1 |
| 10 | 20–26 Jan | Mock review round 1 (3 adversarial reviewers) [C]; fixes [T] | Fix list closed |
| 11 | 27 Jan–2 Feb | Guide reads v2 [G]; artifact anonymised + Docker [C] | Guide comments |
| 12 | 3–9 Feb | Mock review round 2 [C]; external reader (another faculty) [T/G] | **Gate 3** |
| 13 | 10–16 Feb | Final polish; every number re-generated; anonymity check [C/T] | Checker green |
| 14 | 17–21 Feb | Internal deadline 21 Feb; guide sign-off [G] | Ready |
| — | 28 Feb | Submit to PoPETs 2027 Issue 4 (firm deadline, AoE) [user] | Submitted |

---

## 4. Paper outline (PoPETs)

1. Introduction: the gap, the uncapped result in paragraph one, contributions
2. Background: DP, neighbours, tabular DP generators, where public parameters come from
3. Threat model and problem statement
4. Support witnesses: definitions, Props 1–3, proofs (long proofs to the appendix)
5. plantedbench: planted pair, certified mode, witness mode, CLI
6. Experimental setup: libraries + versions, real datasets, channels, hardware, preregistration
7. Results: 7.1 δ witness across libraries · 7.2 ε bound and its ceiling · 7.3 real datasets ·
   7.4 channels beyond categories · 7.5 baselines · 7.6 budget sweep · 7.7 repairs · 7.8 cost
8. Guidance for practitioners and library maintainers
9. Preregistration record (one table: every prediction, pilot and confirmatory)
10. Related work + positioning table
11. Limitations · 12. Ethics · 13. Conclusion · Appendix: proofs, full tables, artifact

---

## 5. Mock review protocol  [C runs it, T fixes]

Three independent adversarial reviewers per round, each given only the PDF and the PoPETs review
form: (a) a DP-auditing theorist, (b) a synthetic-data attack researcher, (c) a systems/artifact
reviewer. Each must score and list reject reasons. A round passes when the average is ≥ "weak
accept" and no reviewer lists a fatal flaw.

---

## 6. Gates (where the plan can change course)

| Gate | When | Pass | If it fails |
|---|---|---|---|
| **G1 novelty** | 24 Nov | The δ-witness statement is not already published as a measured result | Keep it as a cited tool; novelty rests on the multi-channel measurement; if that is also covered, **switch to JISA** (`JISA_10_PLAN.md`) with a Dec submission |
| **G2 results** | 5 Jan | W15 certifies δ well above library δ on ≥ 4 of 6 libraries and ≥ 3 real tables | Report honestly; reframe around where it holds; consider JISA |
| **G3 readiness** | 9 Feb | Mock round 2 ≥ weak accept, guide approves | Do not submit to PoPETs (a reject costs a full issue); go to JISA |

---

## 7. Risks

| Risk | Mitigation |
|---|---|
| δ witness already published | Gate 1 in week 1, before any build work |
| Library installs break or need downloads | Ask first; pin versions; Docker |
| synthcity privbayes memory failures | 16 GB guard, smaller canary sets, failures counted as wrong |
| Team writing time (capstone, exams) | Sections assigned in week 3; Claude supplies tables and figures early |
| Anonymity leak | Automated scan for names, emails, repo URLs, issue numbers before submission |
| Results do not hold on real data | Gate 2; publish what holds, with failed predictions |

---

## 8. What NOT to do

- Do not submit on 30 Nov 2026.
- Do not submit to PoPETs and JISA at the same time.
- Do not read any W15 number before its prereg is committed.
- Do not claim "first"; say "we found no prior work that ...".
- Do not let Claude write paper prose; Claude supplies facts, numbers, tables, figures, checks.
