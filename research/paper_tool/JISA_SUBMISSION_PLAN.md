# JISA submission plan: "Planted Values"

## REVISED 20 Nov 2026, 03:00 IST: submit by Tue 24 Nov (the user: "before 25th, anytime")
Sections 1-5 below are the 18 Nov plan; this block replaces their dates.

**State at 03:00 Fri 20 Nov.** Claude's side is complete: W15, W22, W16-B, W19, W17 Part 1 and now
**W20** (Table "w20", commit 578fbe8) are generated from committed results; `check_jisa.py` = 12 pass,
1 fail (abstract 271 words), 6 author items. **No team text has been added since 16 Nov**: all 6
`%% TEAM WRITES` blocks are still empty. The team's writing is now the only thing between us and submission.

| When | Who | What |
|---|---|---|
| **Fri 20, by 12:00** | T/G | **Decision 0: which text is the base** (repo `main.tex` or the humanised copy). Nothing else can start before it. |
| Fri 20 | T | Front matter (checker TODOs): abstract <= 250 words, highlights, title page, CRediT, funding, AI declaration, vitae |
| Fri 20 | T | **Fix the W20 conflict**: "a declared domain clears dpmm and DataSynthesizer" -> dpmm only (see the `!!! TEAM` note in main.tex) |
| Sat 21 | T | The 6 `TEAM WRITES` blocks (W15, W22, W20, real releases, W17 Part 1, guidance), the threat model (M3), Introduction and Conclusion (M1, M2) |
| Sat 21, 06:00 | queue | W17/W18 reporting cut: analysis + commit of the cells finished (amendment W18 A3) |
| **Sun 22, 12:00** | C | **W17/W18 gate**: if `W17_W18_DONE` exists, Claude builds the W18 table (cells not finished by then are reported "not run by the cut"); otherwise W18 stays out |
| Sun 22, evening | C | Mock review 2 on the full text; fix list to the team |
| Mon 23 | T | Close the fix list. **Freeze Mon 23, 20:00**; Claude rebuilds, 0 FAIL, numbers regenerated |
| Tue 24, morning | G | Ma'am reads the PDF and approves; Turnitin if she wants |
| **Tue 24** | U | Corresponding author submits at submit.elsevier.com/JISAS (Claude packs `dist/`, checks the built PDF first) |
| Wed 25 | — | spare day only |

**New since 18 Nov (Claude, 20 Nov):** two references verified and added (`REFS_TO_PLACE.md`, bottom):
Dorseuil, Annamalai et al. 2610.27021 (selection bias in audits; our k is fixed in advance, so our
bounds are not affected, and the paper should say so) and Ganev et al. 2610.17249 (end-to-end accounting).
An arXiv scan of Oct-Nov 2026 found no paper that anticipates ours.

---

## (18 Nov plan follows)

**Target: submit by Sun 22 Nov 2026** (the user's deadline). Freeze: Sat 21 Nov, 12:00.
The guide chose JISA (Journal of Information Security and Applications, Elsevier, Q1, impact factor 4.4).
`POPETS_9_PLAN.md` is dropped.

**Owners:** [C] Claude: code, tables, figures, checks, reference verification, mock review ·
[T] team: all prose (Claude never writes the paper's text) · [G] guide: decisions, approval ·
[U] user: account clicks, uploads, anything that sends or publishes.
**Rules still bind:** every number is a macro from a committed result file; no citation without a
fetched DOI or arXiv id; nothing is pushed, sent or submitted without the user's word.

---

## 1. What four days allow (the honest trade-off)

JISA's aims-and-scope page says it does **not** consider "resubmission of recent rejected
articles", so there is one attempt. With four days the paper stays the current 18-page tool paper,
**plus** the results that are already committed, **plus** W15 if it finishes by Fri 12:00.
No full journal restructure, no new experiments.

| Study | Status | In the 22 Nov paper? |
|---|---|---|
| W14i–W14o (current paper) | done | yes, as now |
| **W16-B** NIST: 30 of 32 DP releases emit one-person industry codes | done, preregistered | **yes**: new subsection in "The audit endpoint on real releases" |
| **W19** release-only certification, three unused NIST archives | done | **yes**: same subsection |
| **Prop. 6** release-only δ bound | done; deeper prior-art check open | yes, stated with Ganev et al. 2025 and Annamalai et al. 2024 cited first |
| **W15** certified δ (confirmatory) | running; 5,197 of 6,400 runs at 18 Nov evening | **only if `W15_DONE` exists by Fri 20 Nov, 12:00**; otherwise left out |
| W17 Part 2, W18 fits | queued after W15, more than a day of compute | **no** (W17 Part 1 static result may go in as one sentence and table, team decides) |
| W16-A | not run | no |

## 2. Day-by-day

### Wed 18 Nov (tonight)
- [U → G] Send ma'am the four decisions in §4 (one message). Answers needed by Thu noon.
- [C] W15 keeps running (no action).

### Thu 19 Nov — front matter and fixes
- [C] Data availability: replace the CODASPY wording with the Zenodo DOI (the checker's FAIL)
- [C] Add the two missing DOIs (annamalai2024theory → USENIX Security 2024 version; cebere2026greybox), each fetched at source
- [C] Generate the W16-B, W19 and release-bound tables and macros into `tables/`, so the team writes around real numbers
- [C] Switch to author-year citations (`elsarticle-harv`) only if the team wants it (JISA accepts any consistent style)
- [T] Abstract down to ≤ 250 words (now 271)
- [T] Highlights file (`jisa_highlights.docx`: 3–5 bullets, each ≤ 85 characters)
- [T] Title page: postal address of MIT-WPU with country, corresponding author's email
- [T] CRediT statement, funding sentence, acknowledgements
- [T] AI declaration rewritten in Elsevier's template form, keeping everything the current statement discloses
- [T, each author] 100-word bio + passport photo (vitae file)
- [U] Start the Elsevier account for the corresponding author at submit.elsevier.com/JISAS

### Fri 20 Nov — new results in
- **12:00 W15 gate.** If `results/planted_bench/W15_DONE` exists: [C] run the W15 analysis, generate its table and figure, and report every prediction held or failed. If not: W15 is out and the paper says nothing about it.
- [T] Write the new paragraphs: real-release subsection (W16-B, W19, Prop. 6), and the W15 section if it passed the gate
- [T] Update Introduction contributions and Conclusion to match
- [C] Verify every new reference at source; target 35–45 total (now 31), no padding
- [C] Graphical abstract (≥ 1328 px wide, PDF), drawn from Figure 1, for the team to approve
- [C, evening] Adversarial mock review against JISA's criteria (applied security fit, novelty vs. Annamalai/Ganev/Cebere, rigour, practicality); fix list to the team

### Sat 21 Nov — freeze and checks
- [T] Fix list closed by 11:00
- **12:00 freeze.** [C] rebuild, `check_jisa.py` must show 0 FAIL and 0 TODO, every number regenerated from result files
- [G] Ma'am reads the full PDF and approves (afternoon); re-runs Turnitin on the final PDF if she wants (was 7% on 16 Nov)
- [U] Competing-interest Word file from Elsevier's declarations tool ("I have nothing to declare", unless someone has something)
- [U, C prepares] New Zenodo version of the artifact for the submitted state, DOI into Data availability
- NIST permission to quote: if no explicit yes by Sat 12:00, the text stays "The archive curators also replied."

### Sun 22 Nov — submit
- [U] Corresponding author uploads: `jisa.tex`, `refs.bib`, `tables/*.tex`, `figures/Figure_*.pdf`, highlights, graphical abstract, declarations .docx, vitae, cover letter (optional, one page by the team)
- [U] Enter the data link (Zenodo DOI), choose the subscription route (free), confirm the AI declaration
- [C] Before the click: final check that the uploaded PDF the system builds matches our build (page count, tables, numbers)

## 3. JISA requirements checklist (from the Guide for Authors, read 18 Nov 2026)

| Requirement | Now | Owner | Day |
|---|---|---|---|
| Abstract ≤ 250 words | 271: FAIL | T | Thu |
| 1–7 keywords | 5: pass | — | — |
| Highlights file, 3–5 bullets ≤ 85 characters, "highlights" in the file name | missing | T | Thu |
| Graphical abstract (encouraged) ≥ 1328 px | missing | C/T | Fri |
| Title page: names, affiliation with postal address and country, corresponding email | address and email missing | T | Thu |
| Data availability with repository link (Option C, required) | FAIL | C | Thu |
| Generative-AI declaration (Elsevier template) | not in template form | T | Thu |
| CRediT, funding, acknowledgements | missing | T | Thu |
| Competing-interest .docx (declarations tool) | missing | U | Sat |
| Vitae: 100 words + photo per author | missing | T | Thu |
| LaTeX source uploaded, figures as separate vector files, tables as editable text | builds, 18 pages | C | Sat |
| Preprints marked; peer-reviewed versions where they exist; software cited with DOI and version | 2 DOIs missing | C | Thu |
| Not under consideration elsewhere | true (CODASPY #214 never submitted) | — | — |

## 4. Decisions for ma'am (needed by Thu 19 Nov, noon)

1. **Corresponding author:** who? Their email is printed in the paper and they answer queries after publication.
2. **arXiv preprint before submitting?** Allowed by JISA. Recommended: the subscription version is paywalled and the accepted manuscript has a 24-month embargo.
3. **Free subscription route** (plan assumes this) or paid open access (about USD 2,670–2,970)?
4. **Is a 22 Nov submission with the current structure acceptable,** or should we take 2–3 more weeks for the full journal version (planned date 11 Dec, with W15, W17, W18 and a restructure)? One attempt only, so this matters.

## 5. Risks

| Risk | What we do |
|---|---|
| W15 not done by Fri 12:00 | leave it out; the paper still stands on W14 + the NIST results |
| Team writing time over four days | Thursday is front matter only; Friday is new paragraphs only; Claude supplies tables Thursday |
| Desk rejection for being a conference-length tool paper | add a practitioner-guidance paragraph and a cover letter on applied security; ma'am's decision 4 |
| Novelty challenged | cite Annamalai 2024, Ganev 2025, Cebere 2026 first; claim only the certified measurement and the real releases; never "first" |
| Laptop reboot stops W15 | supervisor restarts it; the gate time does not move |
