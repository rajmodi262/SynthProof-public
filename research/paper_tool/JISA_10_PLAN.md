# Plan: "Planted Values" from 5.5 to the highest honest score, for JISA

Written 18 Nov 2026 after a full read of `main.tex` / `jisa.tex`. Owner of each item in brackets:
**[C]** = Claude does it (code, runs, figures, checks, verification), **[T]** = the team writes it
(all prose: the standing rule is that Claude never ghostwrites the paper's text), **[G]** = guide decides.

## 0. The honest ceiling first

A 10/10 in *every* angle is not reachable, and a reviewer can tell when a paper pretends.
What is reachable:

| Angle | Now | Target | Why the target is the ceiling |
|---|---|---|---|
| Fit with JISA | 7 | 9 | Add practitioner guidance; JISA is an applications journal |
| Novelty | 4 | 7-8 | The leak is Annamalai 2024's; the statistics are Steinke's. Only a NEW result lifts this: see W14p |
| Headline result | 4 | 9 | Replace "6.50 = our ceiling" with an uncapped, provable statement (W14p) |
| Technical soundness | 8 | 10 | Already strong; consolidate the prereg record |
| Realism | 5 | 9 | Real datasets instead of one designed table |
| Size of evaluation | 5 | 8-9 | More datasets, latest library versions, cost table |
| Structure | 4 | 9-10 | Journal outline below |
| Depth of method | 4 | 9-10 | Formal threat model, definitions, the bound as equations |
| Writing | 6 | 9 | Team rewrite + two review passes |
| Related work | 6 | 9 | 45-60 verified references, peer-reviewed versions |
| Reproducibility | 9 | 10 | Zenodo DOI for the artifact, checker green |
| Ethics / disclosure | 9 | 10 | Record maintainer replies and the upstream PR's status |

**Realistic outcome after the plan: about 8/10, first decision "minor" or "major revision", not reject.**

## 1. The one change that matters most: W14p, an uncapped result  [C, needs a prereg first]

Today every headline cell sits at the instrument's ceiling, so the number measures the number of
guesses, not the leak. The fix is a statement that has no ceiling.

**The argument (to be checked, then preregistered).** For add/remove neighbours and the event
S = "canary value v appears in the release": if the domain is read from the data, then
P[S | v excluded] = 0. (epsilon, delta)-DP requires
P[S | v included] <= e^epsilon * P[S | v excluded] + delta = delta.
So **delta >= P[S | v included] for every epsilon**. A Clopper-Pearson lower bound on the appearance
rate of included canaries therefore certifies a lower bound on delta that holds at *any* epsilon,
to be set against the library's own delta (typically around 1e-9 or 1/n^2).
- CONFIDENCE med-high on the maths (it is one line from the definition); **novelty UNVERIFIED**:
  search Annamalai 2405.10994, Amin 2606.16952, Cebere 2602.17454 and the "metadata violation"
  literature for this exact statement before claiming it. If it is there, cite it and keep the
  measurement as ours.
- Data already exists: the included/excluded appearance counts are in
  `results/planted_bench/certified_audit_w14*.jsonl`. A new analysis + prereg (W14p) before any
  number is read for the paper.
- Output: one generated table "certified delta lower bound vs library default delta", one figure.

## 2. New experiments  [C]  (each preregistered in docs/prereg/ before it runs)

| ID | What | Why | Data on disk |
|---|---|---|---|
| W14p | delta lower bound from appearance rates (above) | uncapped headline | existing jsonl |
| W14q | certified audit on 4-6 real public tables, canaries in a real categorical/numeric column | kills "designed table" | `data/`: adult, bank_marketing, diabetes_130, german, texas, acs, nursery |
| W14r | bound vs number of guesses (r) curve, per library | shows the ceiling is the instrument's, not the leak's | reuse runs; cheap |
| W14s | latest released version of each library | "defaults change" objection | needs installs: **ask before downloads** |
| W14t | cost table: wall-clock and runs per certified cell vs Ganev et al.'s 10,000 fits | practical advantage, JISA cares | measured from existing logs + timing |
| W14u | repair across libraries where a domain can be declared (dpmm, DataSynthesizer, DPSynth) | turns "one demo fix" into guidance | same pair |

Compute budget: one AIM job at a time (standing rule); synthcity privbayes needs the 16 GB guard.

## 3. Journal structure  [T writes; C supplies every fact, table and figure]

1. Introduction: problem, gap, contribution list, the uncapped result in paragraph 1
2. Background: DP, add/remove neighbours, synthetic tabular generators, where the domain comes from
3. Threat model and problem statement: who audits, what access (black box, run the generator), what is certified, what is not
4. Theory: one-run bound (equation), the ceiling (equation), the delta argument (proposition + proof)
5. plantedbench: design, planted pair, decision rules, CLI
6. Experimental setup: libraries + versions, datasets, hardware, runs, alpha, prereg list
7. Results: 7.1 certified audits, 7.2 delta bound, 7.3 real datasets, 7.4 library defaults, 7.5 budget sweep, 7.6 repairs, 7.7 NIST archive
8. Guidance for practitioners: per library, how to declare a domain, what the warning means, what plantedbench checks
9. Preregistration record: ONE table of every prediction, held/failed, amendments (moves all the scattered asides here)
10. Discussion and limitations
11. Related work (or after Background)
12. Conclusion; declarations (data, AI, CRediT, funding, competing interest)

Target length: 25-30 pages single column with references.

## 4. Figures and tables  [C builds, all generated from result files]

- F1 pipeline: where the domain is read, where the guarantee starts (redraw, larger)
- F2 bound vs r per library, with ceiling line (W14r)
- F3 delta lower bound vs library delta, log scale (W14p)
- F4 real-dataset certified bounds (W14q)
- F5 existing budget sweep
- T-prereg: every prediction with outcome (generated from docs/prereg + results)
- T-setup: library, version, mechanism, defaults, delta
- T-cost: runs and time per certified cell (W14t)
- Graphical abstract (JISA encourages): 1328 px wide, from F1 + F3

## 5. References  [C finds and verifies, T decides]

45-60 entries, each fetched at source (rule: no citation without a fetched DOI/arXiv id).
Replace arXiv entries with the peer-reviewed version where one exists (e.g. Annamalai: USENIX
Security 2024). Add DOIs for annamalai2024theory and cebere2026greybox. Cover: DP synthetic data
surveys, metadata/domain leakage, auditing (one-run, tight, black-box), MIA on synthetic data, DP
library bugs, SDC practice.

## 6. Review and hardening

- [C] adversarial mock review against the JISA reviewer form after the rewrite; fix list
- [C] maths check: every equation against `plantedbench/audit.py`
- [C] `python build_jisa.py`: checker must show 0 FAIL
- [C] artifact to Zenodo with a DOI (needs the user's account: user clicks)
- [T] language pass; [G] guide reads the full draft and approves
- [T] highlights, CRediT, funding, competing-interest .docx, cover letter

## 7. Timeline (about 3 weeks)

| Days | Work |
|---|---|
| 1-2 | W14p prereg + prior-art check on the delta argument; W14q/W14r prereg |
| 3-7 | Run W14p, W14q, W14r, W14t, W14u; generate all tables and figures |
| 4-12 | Team rewrites to the new outline (can start on sections 2, 3, 6 at once) |
| 8-10 | References to 45-60, verified |
| 12-14 | Mock review, fixes, guide review |
| 15-18 | Declarations, highlights, cover letter, checker green, submit |

## 8. Decision for the guide  [G]

After this plan the paper may be strong enough for **PoPETs (28 Feb 2027, 22% acceptance)**,
which outranks JISA. Choose one: JISA around 10 Dec, or PoPETs on 28 Feb. Never both at once.
