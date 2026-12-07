# How our paper must be written: lessons from the ten closest papers

Claude, 21 Nov 2026. Every statement about a paper below was read at source this session: five
through arXiv HTML, five by downloading the arXiv PDF and extracting its text. Where a fact could
not be read, it says so. Venues marked "(refs.bib)" were verified in an earlier session and are
taken from our bibliography, not re-read today.

---

## 1. The ten papers

Chosen from our 48 verified references for being closest to what we do: auditing DP
implementations, privacy of synthetic data, or a tool for either.

| # | Paper | Venue | Why it is a model for us | Top-level sections | Figs / tables |
|---|---|---|---|---|---|
| 1 | Annamalai, Ganev, De Cristofaro, *"What do you want from theory alone?"* (arXiv 2405.10994) | USENIX Security 2024 (stated on the paper) | Closest published work: audits DP synthetic data, same libraries, finds the metadata violation | 7 | 10 / 2 |
| 2 | Ganev, Annamalai, Mahiou, De Cristofaro, *Data Domain Extraction* (2504.08254) | not stated on the page | The same phenomenon as ours, studied with an attack | 4 | 4 / 0 |
| 3 | Cebere et al., *Privacy in Theory, Bugs in Practice* (2602.17454) | PoPETs 2026 (refs.bib, DOI) | Audits 12 DP libraries including ours; a disclosure section | 7 | 8 / ≥1 |
| 4 | Ganev, Annamalai, Kulynych, *Tight Auditing of DP in MST and AIM* (2604.18352) | TPDP 2026 (refs.bib); the page shows arXiv only | Audits the mechanisms we audit | 5 | 4 / 0 |
| 5 | Du, Li, *Systematic Assessment of Tabular Data Synthesis* (2402.06806) | ACM CCS 2025 (stated on the paper) | A multi-library evaluation organised by research questions | 7 | 9 / 8 |
| 6 | Stadler, Oprisanu, Troncoso, *Synthetic Data – Anonymisation Groundhog Day* (2011.07018) | USENIX Security 2022 (refs.bib) | Synthetic-data privacy, and implementation flaws found in others' code | 7 (+ appendix) | 15 / 2 |
| 7 | Steinke, Nasr, Jagielski, *Privacy Auditing with One (1) Training Run* (2305.08846) | refs.bib: arXiv | Our ε method | 7 (+ appendix) | 12 / 0 |
| 8 | Nasr et al., *Tight Auditing of Differentially Private Machine Learning* (2302.07956) | refs.bib: arXiv | Auditing method that also surfaced implementation bugs | 7 | 18 / 2 |
| 9 | Tramèr et al., *Debugging Differential Privacy: A Case Study for Privacy Auditing* (2202.12219) | arXiv | A flaw in someone else's code, found by auditing; how to write about it | 5 | 1 / 0 |
| 10 | Houssiau et al., *TAPAS: a Toolbox for Adversarial Privacy Auditing of Synthetic Data* (2211.06550) | arXiv | A tool paper for synthetic-data privacy attacks | 4 | 1 / 0 |

**Our draft, for comparison:** 14 top-level sections and 6 subsections, 3 figures and 13 tables,
48 references, 13,951 words, a 236-word abstract, and 19 internal experiment codes (W15, W16, …)
in the prose and captions.

---

## 2. What the ten have in common

### 2.1 About seven sections, in one order
Six of the ten have exactly seven top-level sections. The order is nearly always:

> Introduction → Background (with or without related work) → Method / framework → Experimental setup →
> Results → Related work → Discussion (limitations, ethics) → Conclusion

- Annamalai: Introduction, Preliminaries, Auditing DP-SDG Algorithms, Evaluation Framework,
  Experimental Results, Related Work, Discussion & Conclusion.
- Cebere: Introduction, Background & Related Work, Framework, Evaluation, Discussion, Conclusion,
  Ethics and Responsible Disclosure.
- Du & Li: Introduction, Framework, Metrics, Systematic Framework, Experiments, Related Work,
  Discussion and Key Takeaways.

**No paper is organised experiment by experiment.** Results are organised by the question they
answer.

### 2.2 The abstract: five or six sentences, one or two numbers
Every abstract follows *context → gap → method → result → implication*. The numbers are few:
- Annamalai: "four of six implementations" and one new violation.
- Cebere: "12 libraries", "13 privacy violations".
- Ganev 2026: one pair, μ_emp ≈ 0.43 against μ = 0.45.
- Tramèr: one bound against the claimed ε.
- Stadler, Steinke, Nasr, Du & Li, Ganev 2025, TAPAS: **no numbers at all**.

**Ours has eight numbers in 236 words.** That is more than any of the ten.

### 2.3 The introduction ends with contributions, and often a separate list of findings
- Annamalai: six paragraphs, then **"Main Findings" (4 bullets)**, then **"Contributions" (3 numbered)**.
- Cebere: seven paragraphs, then "Contribution" with **3 numbered items**, each led by a bold label
  ("Deterministic Verification (Re:cord-play):", "Component-Wise Audit…", "Practical Evaluation:").
- Ganev 2026: five paragraphs, then **3 bullets** ("We present…", "We provide the first systematic…",
  "We release our code…").
- Stadler: contributions numbered **(I)–(IV)** inside a paragraph.
- Steinke: a subsection, **1.1 Our Contributions**.
- Du & Li: a **"Main Findings"** list (4 items); their research questions RQ1–RQ3 open §5.

Three is the usual number of contributions. **Findings and contributions are kept apart**: a
contribution is what the paper makes (a method, a tool, a measurement); a finding is what it learned.
Our list mixes the two in five bullets.

### 2.4 Every audit paper states a threat model, usually inside the method section
- Annamalai §3.2 "Threat Models" (black-box, passive white-box, active white-box, worst-case dataset).
- Cebere: a run-in paragraph "Threat Model: Gray-Box Auditing." inside §3.2, with two numbered assumptions.
- Ganev 2026: a run-in "Threat Model." paragraph inside §3.
- TAPAS §3.1 "Threat Modeling" with three sub-subsections (knowledge of the dataset, of the
  generator, attacker goal).
- Nasr is the one paper with a standalone section, §3 "Motivation & Threat Model".

Our standalone §2 is acceptable (Nasr does it), but it is usual to fold it into the method.

### 2.5 Results: run-in bold labels, a takeaways block, figures first
- No paper uses "Finding:" boxes. All use **run-in bold paragraph labels** ("DP Violations.",
  "Loose Estimates.", "Tight Audit.", "Ablation Study.").
- Results end in a **takeaways block**: Annamalai §5.5 "Takeaways", Stadler §7 "Key takeaways",
  Du & Li §7 "Discussion and Key Takeaways".
- They are **figure-led**: Nasr 18 figures to 2 tables, Stadler 15 to 2, Steinke 12 to 0,
  Annamalai 10 to 2. Du & Li is the exception (9 to 8). **We have 3 figures to 13 tables.**

### 2.6 Limitations live inside the discussion, and are specific
- Annamalai §7.5 "Limitations & Future Work": the Clopper–Pearson ceiling caps the auditable ε; large
  ε needs millions of observations; μ-GDP auditing excludes pure-DP mechanisms such as PrivBayes.
- Cebere §5.1: cannot audit non-deterministic randomness; not a formal verifier ("sound … but not
  complete"); a clean audit is not a proof of correctness; rare failures may not be triggered; it
  locates the failing call, not the root cause.

Each limitation names a concrete case. None is a generic disclaimer.

### 2.7 Disclosure: dated, factual, with an embargo and the outcome
- **Annamalai §7.6** (read verbatim): reported "the five DP violations … to the respective library
  authors" in **February 2024**; offered help with fixes; withheld publication for **at least 90
  days**; "As of May 2024" only two had responded; states which libraries fixed what, and that
  "PrivBayes (DS), MST (Smartnoise), and DPWGAN (NIST) have not made any commits … since then".
- **Cebere §7**: "standard responsible disclosure protocols", a **60-day embargo**, and a promise to
  update the text with how the bugs were addressed.
- **Tramèr**, abstract and conclusion: "The authors graciously acknowledged the correctness of our
  analysis, and are fixing this issue". The conclusion credits them for releasing their code: without
  it "our analysis would have been significantly more complicated."
- **Cebere**, on purpose: "Our goal is to motivate the adoption of our automated gray-box testing
  framework, not to criticize library maintainers."

The pattern: who was told and when, what they said, what changed, an embargo, and a sentence that
says the paper is not an attack on the maintainers.

### 2.8 The conclusion is one paragraph
Cebere and Ganev 2026: one paragraph each. Annamalai folds it into "7 Discussion & Conclusion" with
a "7.1 Summary".

### 2.9 Tone
- First person plural throughout, in all ten.
- Causes are hedged: "may", "likely", "appears to be a regression" (Cebere), "we believe this is the
  most likely cause" (Annamalai).
- Novelty is hedged: "to the best of our knowledge, the first tight audit" (Ganev 2026).
- Self-criticism is stated plainly: Du & Li say their own metric "can be tricked … and should not be
  used as the only measure".

---

## 3. Where our draft departs from the pattern

| # | Departure | Evidence | Weight |
|---|---|---|---|
| D1 | **A known, disclosed bug is not cited as disclosed.** See section 4. | Our text never mentions Annamalai's February 2024 disclosure | **Must fix** |
| D2 | 14 sections, organised by experiment | Models use ~7, organised by question | High |
| D3 | 19 internal experiment codes in prose and captions ("every W15 cell", "(W20)", "W16, Part B") | No model paper exposes internal IDs | High |
| D4 | Abstract: 236 words, eight numbers | Models: 1–2 numbers, often none | High |
| D5 | Contributions and findings mixed in five bullets | Annamalai and Du & Li separate them; three contributions is usual | Medium |
| D6 | 3 figures, 13 tables | Models are figure-led | Medium |
| D7 | No takeaways block closing the results | Annamalai §5.5, Stadler §7, Du & Li §7 | Medium |
| D8 | Limitations and ethics are separate top-level sections | Models place them inside the discussion | Low |

---

## 4. A fact the paper must add, checked three ways

1. **Annamalai et al. disclosed this exact violation in February 2024.** Their Table 1 lists
   "MST (Smartnoise) | Black-box | Metadata", and their text explains that these implementations
   "directly extract the metadata from the input dataset". §7.6 (verbatim) says it was reported in
   February 2024 and that, as of May 2024, smartnoise had made no commits since. They also write that
   the same violation "was first identified in 2022 for numerical datasets in PrivBayes (DS) … it
   still remains unfixed in the DataSynthesizer library" (their reference [32]; we have not checked
   which paper that is).
2. **smartnoise-synth published four releases after that disclosure** (PyPI JSON API, read today):
   1.0.4 on 2024-07-30, 1.0.5 on 2025-01-18, 1.0.6 on 2026-02-19 and 1.0.8 on 2026-04-15.
3. **Our static scan finds the data-derived category code in every one of them** (W17 Part 1:
   present in every release from 0.3.0 to 1.0.8).

**DataSynthesizer has published no release since 0.1.13 on 2023-10-18**, so for it "still present"
only means "no new release". The paper must say that, and must not imply DataSynthesizer ignored a fix.

**What this changes.** Our story is not "we found a leak". It is: *a leak disclosed in 2024 is
still shipped in four later releases, and here is how to certify its size from the outputs alone,
across every installable library.* That is stronger, and it is honest about who found it.

---

## 5. The outline our paper should follow

Built on Annamalai (USENIX Security) and Cebere (PoPETs), the two closest published papers. Every
current result has a place; none is dropped.

1. **Introduction.** The problem; the lineage in date order (Stadler 2022 → Annamalai 2024 and its
   disclosure → Ganev 2025 → Cebere 2026); the gap: no certified number from releases alone, and no
   measure across what practitioners install. **Main findings** (four bullets) and
   **Contributions** (three: the certifying method, the tool, the measurement).
2. **Background and threat model.** DP; data-derived domains; one-run auditing. Threat model as
   §2.x, keeping our two access levels.
3. **Certifying a leak from structural zeros.** Propositions 1–3; the δ audit; the ε audit and its
   ceiling; the release-only bound. Then the tool, `plantedbench`, as §3.x with its five commands.
4. **Experimental setup.** Libraries and versions, the four tables, preregistration, the run
   threshold, how failures are scored.
5. **Results**, organised by question:
   - 5.1 Do default paths violate their guarantee? (δ on 4 tables, with the attack reading)
   - 5.2 How large is ε? (one-run audit, honest about the ceiling)
   - 5.3 How widespread, and for how long? (the 20 generators; every release since 2020; the four
     releases since the 2024 disclosure)
   - 5.4 Is it visible in releases already published? (the archive; the release-only bound)
   - 5.5 Does declaring the domain fix it? (dpmm yes, DataSynthesizer no)
   - 5.6 Takeaways
6. **Related work.**
7. **Discussion.** Guidance for practitioners; limitations (specific, as Cebere does); ethics and
   disclosure (dated and factual, as Annamalai does).
8. **Conclusion.** One paragraph.
**Appendix.** The planted pair and its validation, the budget sweep, the full per-cell tables.

---

## 6. Writing rules, each checkable

| # | Rule | How to check |
|---|---|---|
| R1 | No internal experiment code (W14–W22) in prose or captions | `grep -E '\bW1[4-9]\|\bW2[0-2]'` returns only comments |
| R2 | Abstract of five or six sentences, at most about 200 words and three numbers | word count; count the digits |
| R3 | Credit the lineage before our contribution; never write "first"; hedge novelty | read the first two paragraphs of §1 |
| R4 | Three contributions, plus a separate list of findings | the end of §1 |
| R5 | Each results subsection opens with a bold run-in claim and closes with what it does not show | read each §5.x |
| R6 | Every main result has a figure; tables go to the appendix unless they are the result | count floats per section |
| R7 | Every number comes from a generated macro (already enforced) | `check_jisa.py` / provenance check |
| R8 | Disclosure: who, when, what they said, what changed, an embargo; no quotation without permission; one sentence that the paper is not an attack on the maintainers | read §7 |
| R9 | Causes hedged ("we did not test why", "may"); limitations name concrete cases | read §5 and §7 |

---

## 7. What this reading did not cover

- Venues for papers 2, 4, 7, 8 and 6 come from our bibliography, not from today's reading.
- Pages longer than 100,000 characters were read to that point and then only for the sections
  named above (Annamalai §7.5–7.6, Cebere §5.1–7); their middle sections were taken from the outline.
- Reference counts were read for two papers only (Annamalai 75, Cebere about 96).
- Annamalai's reference [32], the 2022 source for the DataSynthesizer finding, was not identified.
