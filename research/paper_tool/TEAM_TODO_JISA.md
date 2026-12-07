# Team to-do for the JISA submission (deadline Sun 22 Nov 2026)

Claude has done the code, tables, references and checks (see "Done by Claude" at the end).
Everything below is **writing**, which only the team does. Claude does not write the paper's text.
Every place in `main.tex` that needs your words is marked `%% TEAM WRITES`, and each one lists the
facts and macros to use. **Never type a number:** use the macro (`\WsixWithCode{}` and so on).

## 0. First decision (Thu morning, before anything else)
The repository's `main.tex` and your humanised copy
(`D:/05_Downloads/mine pdfs/acm_latex_source/main_humanised_named.tex`) have different wording.
JISA gets one text. **Pick the base.** If it is the humanised copy, tell Claude, and Claude moves
the new tables, macros, references and Data availability link into it.

## 1. Thursday 19 Nov: front matter (about 2 hours in total, can be split)

| # | Item | Rule (JISA) | Where |
|---|---|---|---|
| 1 | Shorten the abstract | ≤ 250 words (now 271); no citations; define abbreviations | `main.tex` abstract |
| 2 | Highlights | separate file named `jisa_highlights.docx` (the name must contain "highlights"); 3–5 bullets; **each ≤ 85 characters including spaces** | new file; Claude checks the length |
| 3 | Title page | postal address of MIT-WPU with PIN code and "India"; corresponding author's email (it is printed) | `make_jisa.py` affiliation line: send Claude the address and email |
| 4 | Corresponding author | ma'am decides | — |
| 5 | CRediT statement | one line per author, using roles from: Conceptualization, Data curation, Formal analysis, Funding acquisition, Investigation, Methodology, Project administration, Resources, Software, Supervision, Validation, Visualization, Writing – original draft, Writing – review and editing | end matter |
| 6 | Funding | if none, Elsevier's exact sentence: *"This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors."* | end matter |
| 7 | AI declaration | Elsevier's template form: *"During the preparation of this work the author(s) used [NAME TOOL / SERVICE] in order to [REASON]. After using this tool/service, the author(s) reviewed and edited the content as needed and take(s) full responsibility for the content of the published article."* Keep everything the current statement discloses (what Claude did) | end matter |
| 8 | Acknowledgements | optional (e.g., the maintainers and NIST curators who replied; no quotes unless they allowed it) | before the references |
| 9 | Vitae | each author: ≤ 100 words + passport-size photo, in one editable Word file | separate file |

## 2. Friday 20 Nov: new paragraphs (the main writing day)

| # | Section | What to write | Facts (already in the stub) |
|---|---|---|---|
| 10 | §"Published releases certify their own violation" | W16-B, release-only bound, W19 | `%% TEAM WRITES` block, Tables 6–8 |
| 11 | §"A certified lower bound on δ" | W15: appears automatically once W15 finishes (expected Thu) | `%% TEAM WRITES` block, Table "W15" |
| 12 | §"How long the libraries have shipped it" | W17 Part 1 | `%% TEAM WRITES` block, W17 table |
| 13 | Introduction | update the contributions list to include 10–12; cite Ganev et al. 2025 (`ganev2025domain`) and Annamalai et al. 2024 **first**, because the phenomenon is theirs; never write "first" | — |
| 14 | Related work | add the 14 verified references (`REFS_TO_PLACE.md` says where each one goes) plus `ganev2025domain` | `REFS_TO_PLACE.md` |
| 15 | Guidance for practitioners | a short section: how to declare a domain in each library, what the warning means, what `plantedbench witness` checks in CI (JISA wants applications) | Claude supplies the per-library facts on request |
| 16 | Conclusion | match the new results | — |
| 17 | Threat model + theory (mock review M3) | a short threat-model subsection, then the propositions | `theory_snippets.tex`: definitions and Props 1–4, 6 in LaTeX, checked against the code; Prop. 1 and 4 are **cited, not claimed** |

## 3. Saturday 21 Nov: freeze at 12:00
- Fix everything from Claude's mock review (sent Friday night).
- Ma'am reads and approves, and re-runs Turnitin if she wants.
- Fill in Elsevier's declarations tool: "I have nothing to declare" → a Word file.
- Optional one-page cover letter: what is new, and why it fits JISA (applied security, privacy).

## 4. Sunday 22 Nov: submit
The corresponding author logs in at submit.elsevier.com/JISAS and uploads the files Claude packs
(`dist/jisa_submission.zip`, plus the highlights, graphical abstract, declarations, vitae and cover
letter). Choose the subscription route (free). Give the Zenodo DOI as the data link.

---

## Done by Claude (19 Nov, overnight)
- The Data availability statement now points to Zenodo (JISA requires a repository link).
- References: 31 → 46 in `refs.bib`, each verified at source; DOIs and URLs added.
- Generated tables and macros: W16-B industry codes, the release-only δ bound, W19, W17 Part 1.
- A W15 table slot that fills itself once W15 is complete.
- Graphical abstract: `figures/graphical_abstract.pdf` and `.png` (1600 px; JISA needs ≥ 1328 px).
- W17/W18 runs reordered fast-first, with a no-start deadline of Sat 06:00 (preregistered amendment).
- `check_jisa.py`: 12 pass, 1 fail (the abstract), 6 for the authors (the items above).
