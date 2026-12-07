# Mock review 1 of the JISA draft (Claude, 19 Nov 2026, 01:00 IST)

Read: the full `jisa.pdf` as built at commit f1885cb (20 pages), against JISA's scope page
("practice-driven applications", "anonymity and privacy"; incremental work and recent rejections
are not considered) and a standard reviewer form. The review was written as a hostile reviewer
would write it. Each item says **who fixes it**: [T] team writing, [C] Claude, [G] guide.
The W15 section is not in this build (W15 is still running), so it is not reviewed here.

## Major (each one could lead to rejection)

**M1. The headline is a number the paper itself says is the instrument's ceiling. [T]**
The abstract, the contributions and the conclusion all lead with "certified ε ≥ 6.50 at stated ε = 1",
but §5 and §9 say this value is the ceiling of one-run auditing at r guesses. A reviewer will write:
"the bound measures the number of guesses, not the leak". The uncapped results are the
**δ bound (W15)** and the **release-only bound on published releases (W16-B, Prop. 6)**. Lead with
those in the abstract, Introduction paragraph 1 and the Conclusion, and keep ε = 6.50 as the
secondary, instrument-limited result.

**M2. The closest prior work is missing. [T]**
Ganev, Annamalai, Mahiou and De Cristofaro 2025 (arXiv 2504.08254) show that extracting the domain from the input breaks
end-to-end DP. The Introduction currently says "We found no output-only one-run audit ..." without
it. A reviewer from that group would reject on this alone. Cite it in the Introduction, next to
Annamalai 2024, and in Related work. State what it does not do: no certified ε or δ, no
categorical lists, no real-library survey, no published releases. The bib key `ganev2025domain` is ready.

**M3. No threat model or formal statement. [T, C supplies the maths]**
A journal reviewer expects a section that states who audits, with what access, what is
certified and what is not, plus the δ inequality as a proposition with a short proof (it is
one line from the definition, and must be presented as a known consequence: Gate 1). THEORY_W15.md
has Props 1–6 drafted. Add §2.x "Threat model" and §5.x "From a structural zero to a bound on δ".

**M4. The designed table invites "contrived". [T]**
§2 says the numeric column holds a non-numeric code "deliberately ... to make copying visible".
Without the real tables this reads as engineered. W15 runs on adult, diabetes and texas, and W16-B
and W19 are real published releases. Say so in §2 and lead §6 with the real-data results.

**M5. The abstract is over the limit and out of date. [T]**
It has 271 words (the limit is 250) and contains none of the new results. Rewrite it after M1.

## Minor

- **m1 [T]** The contributions list (lines 27–40) must match the final sections (δ witness,
  release-only bound, real releases, version history, ecosystem scan if it lands, guidance).
- **m2 [T]** Ethics, line 335: "no individual is exposed" now conflicts with §"Published releases
  certify their own violation", which reports one-person codes in real releases. Reconcile:
  the source excerpts are public, the codes come from a public list, and the finding is that the
  released code *set* is read from the private data.
- **m3 [T]** Ethics, lines 337–345: update the disclosure status on Saturday. Check the replies and
  the OpenDP PR status. Keep "The archive's curators also replied" unless NIST has given
  written permission to say more.
- **m4 [G]** Author list: Elsevier gives names without titles. Ma'am decides whether to keep "Dr.".
  (The repository adds it in `make_jisa.py`, where it is a one-line change.)
- **m5 [T]** Emails: all five are printed; one is a gmail address. Fine for JISA, but the team should
  agree on it. Only the corresponding author's email is required.
- **m6 [T]** §9 Limitations: add a limitation for the release-only bound (one release caps it at α/2;
  the premise is traced in source for some libraries and only conditional for others) and for W15
  (2,000-row subsamples, one version per library).
- **m7 [C, done]** A table's numbers now come from macros in tables/*.tex. Never type a figure in
  the new paragraphs.
- **m8 [T]** "Practice-driven applications": add the guidance section (PRACTITIONER_FACTS.md). It is
  the main scope argument for JISA.
- **m9 [C]** Floats: the new tables currently drift into Related work. Claude will place them
  (`[!t]` or `\clearpage`) once the text exists, because placement depends on paragraph length.
- **m10 [C]** Add a δ figure (δ_LB(ε) per library from W15, log scale) once W15 completes. The data
  file `w15_delta_curves.dat` is generated automatically.

## What a reviewer will like (keep it)
- Preregistration with failed predictions reported (V5 held vacuously and was fixed; "did not hold" rows).
- Built-in negative control (decoys), and correct mechanisms certified near zero.
- Black-box access only, a one-command reproduction, and an artifact with a DOI.
- A responsible disclosure that has already happened.

## Second review
Friday 20 Nov, evening, on the version with the team's new text and the W15 section.
