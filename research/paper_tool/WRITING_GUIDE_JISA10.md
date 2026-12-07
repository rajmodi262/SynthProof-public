# How a JISA paper is written: ten JISA papers closest to ours, and Elsevier's AI rules

Claude, 21 Nov 2026. This complements `WRITING_GUIDE_TOP10.md` (ten *conference* papers, USENIX /
PoPETs / CCS). That guide says what our paper must contain; this one says what a paper in **this
journal** looks like, and what Elsevier now allows. Every statement below was read at source today.
Nothing here is from memory.

**How the papers were read.** All ten through their ScienceDirect pages. Three gave the full text
(marked F). Seven gave the publisher's preview (marked P): highlights, abstract, keywords, the whole
introduction (with the contributions list), the section titles, CRediT, competing-interest and
funding statements, and the reference count. Figure, table and body-word counts exist only for F.

**How they were chosen.** Crossref, filtered to JISA's ISSN 2214-2126, queried for differential
privacy, synthetic data, privacy leakage, auditing and DP libraries (eight queries, plus four more
from 2022 on). From the hits, the ten closest to us: attacks on or evaluation of DP data, DP data
synthesis or release, privacy leakage measurement, a measurement study of third-party libraries,
and two dataset/benchmark papers. JISA has **no** paper that audits DP synthetic-data libraries:
the closest is #1. (A "consensus privacy metrics for synthetic data" paper turned up in search as
JISA; Crossref shows it is in *Patterns*, so it is excluded.)

---

## 1. The ten papers

| # | Paper (DOI 10.1016/j.jisa.…) | Year | Read | Sections | Figs / tables | Body words | Abstract words | Refs |
|---|---|---|---|---|---|---|---|---|
| 1 | Exploiting attribute correlation for reconstruction attacks on DP multi-attributed data (2025.104224) | 2025 | F | 5 + 2 appendices (proofs) | 5 / 1 | ~8,100 | 189 | n/r |
| 2 | Investigating privacy leakage in dimensionality reduction via reconstruction attack (2025.104102) | 2025 | P | 7 (intro + 6 section snippets) | — | — | 214 (3 paragraphs) | 42 |
| 3 | Mobile app license and terms-of-use dataset and privacy risk analysis (2026.104616) | 2026 | F | 6 | 11 / 8 | ~12,100 | 175 | n/r |
| 4 | Benchmarking the benchmark: synthetic vs real-world NIDS datasets (2023.103689) | 2024 | F | 9 | 16 / 4 | ~15,200 | 307 | 40 |
| 5 | A privacy-preserving trajectory data synthesis framework based on DP (2023.103550) | 2023 | P | 6 | — | — | 181 | 38 |
| 6 | DP performance evaluation under non-uniform noise distribution (2022.103366) | 2022 | P | 6 | — | — | 187 | 18 |
| 7 | A divide-and-conquer approach to privacy-preserving high-dimensional big data release (2024.103756) | 2024 | P | 6 | — | — | 199 | 48 |
| 8 | Public data-enhanced multi-stage DP graph neural networks (2025.103985) | 2025 | P | 6 | — | — | 265 | 33 |
| 9 | CS-MIA: membership inference based on prediction confidence series in FL (2022.103201) | 2022 | P | 7 | — | — | 155 | 40 |
| 10 | Dynamic privacy leakage analysis of Android third-party libraries (2019.03.014) | 2019 | P | 6 | — | — | 216 | 33 |

n/r: not read. Body words are the text from "1. Introduction" to the end matter, counted by script,
so approximate. Section counts for P papers come from the introduction's own roadmap paragraph.

**Our draft for comparison** (from `WRITING_GUIDE_TOP10.md`): 14 top-level sections, 3 figures and
13 tables, 48 references, 13,951 words, 236-word abstract.

---

## 2. What a JISA paper looks like

### 2.1 Front: highlights, one-paragraph abstract, 3–6 keywords
- **Highlights** are a JISA requirement (Guide for Authors, read 18 Nov: 3–5 bullets, each ≤ 85
  characters). #2 shows five, each one finding in plain words ("PCA and Isomap show the highest
  vulnerability to reconstruction attacks.").
- **Abstract:** 155–307 words across the ten; the guide's limit is 250 (recorded 18 Nov). Eight of ten
  are one paragraph (#2 is three). Numbers are few: #1, #3, #4 have 1–2 numeric tokens; #8 gives one
  headline number ("approximately 5%"); #10 gives two counts ("150 popular Apps", "1909 … call chains").
- **Keywords:** 3–6 (#1: 4; #3: 4 shown; #4: 6).

### 2.2 Six sections, numbered, in a fixed order
Six of ten have **6** top-level sections (#3, #5, #6, #7, #8, #10); two have 7 (#2, #9); #1 has 5
and #4 has 9. The order is nearly always:

> 1. Introduction → 2. Related work (or Background and related work, or Preliminaries) →
> 3. Method / framework / proposed approach → 4. Experiments (setup + results) →
> 5. Discussion (sometimes) → 6. Conclusion(s) [and future work]

Proofs go to **appendices** (#1: "Appendix A. Proof of Theorem 1", "Appendix B. Proof of Theorem 2").

### 2.3 The introduction: problem, gap, approach, then a bulleted contribution list and a roadmap
- **Nine of ten** end the introduction with a list of contributions: 3 bullets in five papers (#2,
  #5, #8, #9, #10), 4 in three (#3, #6, #7), "(1)–(3)" in #1. #4 states its contribution in prose
  ("To the best of our knowledge, this paper provides the first analysis of …"). Each bullet starts with a verb in the first person ("We propose…",
  "We conduct…", "We evaluate…"). #3 leads each bullet with an italic label ("*Bilingual corpus
  generation:* …"), as Cebere does in the conference guide.
- **A roadmap paragraph follows** ("The rest of this paper is organized as follows. Section 2 …").
  Present in #1, #3, #4, #5, #6, #7, #8, #9, #10; #2 ends instead with one sentence on what the
  study reveals. This is the clearest difference from the conference papers, which often omit it.
- Findings and contributions are **not** separated in JISA papers: results appear as the last bullet
  ("We evaluate CS-MIA … achieved … more than 90% …", #9; "We evaluate 150 popular Apps …", #10).
  Our conference guide (R4) asks for separate lists; for JISA, three contribution bullets with the
  measurement as the last bullet, then the roadmap, is the house form.

### 2.4 The threat model sits inside the method
- #9: "We first define the threat model, then illustrate our method's overview" (opening of §3).
- #2: "Employing an informed adversary threat model" (abstract), defined in the framework section.
- #1: §3.2 "Proposed attack model".
None has a standalone threat-model section.

### 2.5 Results: by experiment question, figure-led
- Full-text papers are figure-led: 16 figures to 4 tables (#4), 11 to 8 (#3), 5 to 1 (#1).
- Subsections name what is varied ("4.1 Proposed attack with different ML models", "4.2 … against
  various DP methods" with 4.2.1–4.2.3 by DP type, #1).
- #2 closes its experiments with a **Discussion** that is a bulleted list of key findings, then a
  **Defense** section — the same "takeaways" pattern as the conference papers.

### 2.6 Limitations: inside the discussion or the conclusion, specific
- #3: "6.1. Discussion of the limitations" inside "6. Conclusions and future work" — names the static
  corpora and their drift, and what the framework can and cannot determine.
- #4: §8 Discussion opens "it is crucial to recognise certain inherent limitations associated with
  this study".
- #10: §5 Discussion "a few important issues not addressed in this paper", starting with the 0.5
  threshold it chose and when it fails.

### 2.7 Conclusion: one section, 200–950 words, often "and future work"
#1: 204 words; #4: 377; #3: 965. Three titles say "Conclusion(s) and future work" (#3, #7, #9).

### 2.8 End matter (all Elsevier), in this order
CRediT authorship contribution statement (eight of ten; not #4 or the 2019 paper #10) → Declaration
of competing interest (the standard sentence, "The authors declare that they have no known competing
financial interests or personal relationships that could have appeared to influence the work reported
in this paper.", in nine of ten; not the 2019 paper) → Declaration of
generative AI (when used; #3) → Acknowledgements / Funding statement → Data availability → References.
- **Data availability** is one line: "Data is publicly available." (#4); "No data was used …" (#1);
  "The data is available at https://doi.org/…" (#3). Ours: one line with the Zenodo DOI.
- **Author vitae with photos** appear in #6 (2022). The 18 Nov guide reading lists vitae (100 words +
  photo) as required; keep that item.
- **Acknowledgements name grants** in eight of ten; #2 thanks a university for funding; #1 has none.

### 2.9 Tone
First person plural throughout. JISA papers say "novel" freely (#1: 4 times, #4: 4), #9 says "We
are the first" and #4 "To the best of our knowledge, this paper provides the first analysis". **We should not copy that**: our closest prior work (Annamalai 2024, Ganev 2025,
Cebere 2026) is published and must be credited first; keep the conference guide's rule R3
("never write first; hedge novelty").

---

## 3. Elsevier's generative-AI policy (read today, "Policy updated June 2026")

Source: elsevier.com/about/policies-and-standards/generative-ai-policies-for-journals. The points
that bear on us, in Elsevier's words where quoted:

1. **Inappropriate use** includes "Generating sections of a manuscript without genuine intellectual
   contribution from the author." Appropriate use includes "Summarizing research literature",
   "Assisting in organizing or structuring the content", "Improving language, clarity, and
   readability of text written by the authors", and checking against guidelines.
2. AI output must be edited so "the manuscript represents the author's authentic and original
   contribution and reflects their own analysis, interpretation, insights and ideas." AI "must never
   be used as a substitute for human critical thinking, expertise and evaluation."
3. **Disclosure** in a separate section titled "Declaration of generative AI and AI-assisted
   technologies in the manuscript preparation process", immediately before the references, naming the
   tool, the purpose and "the extent of their oversight". Suggested form: "During the preparation of
   this work the author(s) used [NAME OF TOOL/SERVICE] in order to [REASON]. After using this
   tool/service, the author(s) reviewed and edited the content as needed and take(s) full
   responsibility for the content of the publication."
4. **AI used in the research itself** (code, analysis) "should be described in detail in the Methods
   section", with model name, version and developer — not only in the end-matter declaration.
5. **Graphical abstracts:** "General-purpose generative AI tools must not be used to create graphical
   abstracts." Use dedicated scientific illustration tools.
6. **Explanatory figures** made with AI: disclose in **each caption** (tool, version, how used) and
   in the declaration. **Data plots** made with AI: allowed only if directly derived from data by a
   reproducible method, disclosed in Methods.
7. Authors should **keep records**: logs, prompts, outputs, and evidence of how the text was reviewed
   and edited (e.g. tracked changes). Editors may ask for them.

**What this means for our submission (for the team to decide, not Claude):**
- The 20 Nov plan ("Claude writes 100% of the text") collides with point 1 unless the authors make a
  genuine intellectual contribution to every section and edit it. An honest declaration that the
  text was AI-drafted is required either way; it may also invite a desk rejection. The team should
  rewrite or substantively edit the text themselves, keep tracked changes, and the declaration should
  say exactly what Claude did and what the authors did.
- Our current statement (main.tex line 1297) covers research and writing in one end-matter
  paragraph. Point 4 requires the **research use** (implementing the package, runners, analysis and
  table scripts; running the preregistered experiments) to be described in the **Methods section**
  with model name and version.
- **`figures/graphical_abstract.*` was produced by Claude** (an HTML page rendered to PDF/PNG). Under
  point 5 it must not be submitted. The graphical abstract is optional ("encouraged"); drop it, or the
  team draws one in a dedicated illustration tool.
- Figure 1 (the pipeline diagram, TikZ written by Claude) is an explanatory image: its caption must
  say so (point 6). The data figures are generated by scripts from committed results: say so in
  Methods.

---

## 4. The JISA blueprint (merging both guides)

1. **Highlights** (separate file): 3–5 findings, ≤ 85 characters each.
2. **Abstract**, one paragraph, ≤ 250 words (aim ~200), at most three numbers.
3. **1. Introduction**: problem → lineage credited in date order (Stadler 2022 → Annamalai 2024 and
   its disclosure → Ganev 2025 → Cebere 2026) → gap → our approach → **three or four contribution
   bullets** ("We …"), the last being the measurement with one headline number → **roadmap paragraph**.
4. **2. Background and related work**: DP, data-derived domains, one-run auditing; related work by
   theme.
5. **3. Method**: threat model (§3.1) → certifying from structural zeros, Propositions (§3.2; proofs to
   Appendix A) → the δ and ε audits and the release-only bound → the tool `plantedbench` (§3.x) →
   **how AI tools were used in the research** (model, version, what it did, how outputs were checked:
   preregistration before each run, macros from committed results).
6. **4. Experimental setup**: libraries and versions, tables, preregistration and its amendments,
   run counts, timeouts and how failures are scored.
7. **5. Results**, one subsection per question, each opening with a bold claim and ending with what it
   does not show; figures first; the last subsection is the bulleted key findings.
8. **6. Discussion**: guidance for practitioners; limitations (specific cases); ethics and
   responsible disclosure (dated, factual, with outcomes, and "not an attack on maintainers").
9. **7. Conclusion and future work**: ~200–400 words.
10. **End matter**, in Elsevier's order: CRediT → competing interest → AI declaration (before the
    references) → Acknowledgements/Funding → Data availability (Zenodo DOI) → References.
11. **Appendices**: proofs; the planted pair and its validation; full per-cell tables.

Writing rules R1–R9 in `WRITING_GUIDE_TOP10.md` still apply, with two JISA changes: R4 becomes
"3–4 contribution bullets, the measurement last, then a roadmap" (findings go in §5's last
subsection), and R2's limit is the journal's 250 words.

---

## 5. What this reading did not cover

- Seven papers were read as publisher previews: their figure/table counts, body length and later
  sections were not seen.
- Reference counts for #1 and #3 were not read.
- JISA's Guide for Authors was not re-read today; its requirements are taken from the 18 Nov reading
  recorded in `JISA_SUBMISSION_PLAN.md` §3.
- No JISA paper on auditing DP *libraries* exists in Crossref's index for this journal under the
  queries used, so no paper here models our disclosure section; the conference guide's Annamalai
  §7.6 and Cebere §7 remain the models for it.
