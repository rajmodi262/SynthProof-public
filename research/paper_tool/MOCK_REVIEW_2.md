# Mock review 2 of the JISA draft (Claude, 21 Nov 2026)

Read: the whole `jisa.pdf` as built at commit a2cf58a (35 pages, 13,951 words), against JISA's scope
and a standard reviewer form, and against mock review 1. Written as a hostile reviewer would write
it. Owner: [T] team, [C] Claude, [G] guide.

**Status, 21 Nov:** A2, A3 and A4 are fixed (commit below); the checker is 19 pass, 0 fail and the
paper is 36 pages. **A1 is open and blocks submission: it is the team's to write.** The six minors
are open.

## Mock review 1: all five majors are closed

| # | Was | Now |
|---|---|---|
| M1 | ε = 6.50 led, and it is the instrument's ceiling | δ leads in the abstract, the contributions and the conclusion; ε is third and labelled "limited by the number of guesses" (§7, §13) |
| M2 | Ganev et al. 2025 missing | Cited as [2] in the second sentence of the Introduction, with "this paper does not claim to have found it", and given its own paragraph in Related work |
| M3 | No threat model or formal statement | §2 with parties, access levels, Definitions 1–2 and Propositions 1–3 with proofs, plus the ceiling corollary |
| M4 | The designed table invites "contrived" | §3 states it outright and points to three real tables and to published releases |
| M5 | Abstract 271 words, out of date | 236 words, new results, no citations |

Minors m2, m3, m4, m6, m9 and m10 are closed too (ethics reconciled, disclosure updated, the title
dropped from the author list, both new limitations added, floats placed, the δ figure in).

## Major

**A1. The CRediT statement still has three placeholders. [T] — submission blocker**
`main.tex:1269-1271` read "**Krishna Renuse:** [roles to be confirmed by the author]." and the same
for Aaditya Kumar Sinha and Levinesh G R. Elsevier shows this statement to the editor and prints it.
`check_jisa.py` passes it because it only tests that the section exists. Three lines of roles, from
the list already in `TEAM_TODO_JISA.md`, closes it.

**A2. α and α/2 do not agree between Proposition 3 and §9.1. [C writes it, T approves]**
Proposition 3 states δ ≥ α·m/S at confidence 1−α, and the paragraph under it says a release "can
never certify more than α" — 0.05. But §9.1 says the two bounds are reported "each at level α/2, so
a single release can certify at most 0.025", and Table 12's largest single-release value is exactly
0.025. The numbers are right; the proposition and the sentence under it do not mention the union
split that produces them. A referee who checks the arithmetic will read this as a factor-of-two
error in the headline mechanism of §9.1. Fix: state the split in Proposition 3, or change "more than
α" to "more than α/2 under the union bound of §9.1".

**A3. Table 9 prints a verdict for cells it also calls untested. [C]**
Rows read "yes (not tested)" (`sc_dpgan`, 72/72 completed, δ_LB 0.0645) and "no (not tested)"
(`sn_mwem`, 1/9). The caption does not say what the column means, so "yes (not tested)" looks like an
untested cell being counted as certifying — the exact thing §6 is careful never to do. The text's
"16 of 17 tested generators certify" is consistent once you work out that the three "(not tested)"
rows are excluded, but the reader should not have to. Print "—" in that column for untested rows, or
define it in the caption.

**A4. §8.4 says prediction E1 failed but never says which cells disagreed. [C supplies, T words]**
"The prediction that the static verdict decides the result (E1) did not hold: the two agree for 15 of
17 generators with a definite verdict." Only one disagreement is findable from Table 9
(`mostly_argn`: static verdict "no", yet it certifies 0.0941). A reviewer will ask for the second and
for what the disagreement means — a missed code path in the static signature, or a leak by another
route. Name both and say which explanation the evidence supports, or say plainly that it was not
investigated.

## Minor

- **m1 [G]** The corresponding author is the first author by default (`make_jisa.py:72`), and the
  address is printed. Ma'am should confirm it is the one she wants.
- **m2 [T]** One of the five printed addresses is a gmail account. Fine for Elsevier; the team should
  agree to print it.
- **m3 [T]** Say plainly what δ > 0 means for the two libraries that claim pure ε-DP. §6 notes that
  "DataSynthesizer's and synthcity's PrivBayes claim pure ε-DP" and §13 compares δ against "the
  libraries' own defaults", but the sharpest sentence in the paper is never written: for a pipeline
  that claims δ = 0, any certified δ > 0 is a violation with no budget to argue about. One sentence
  in §6 Results.
- **m4 [T]** "Two searches of the literature found no earlier statement of this bound" (§2) invites
  "which searches?". Either describe them in one clause or drop the count and keep the claim modest.
- **m5 [C]** In Table 2 the untested cells are distinguished only by a "no" in the last column, while
  their δ_LB values are printed beside the tested ones. A skimming reviewer will quote 0.753 for
  dpmm on adult, which the paper explicitly does not claim. Grey the row or dash the value.
- **m6 [T]** §5's detection limit is quoted as "a tenth of a percent in 3 of 40", and Table 1's
  bottom block gives the design probability P for each row. Worth one clause saying the limit is a
  property of the planted shape, not of the certified bounds, since a reviewer who meets it before
  §6 may carry it over.

## What a reviewer will like (keep it)

- Preregistration throughout, with failed predictions reported in the main text and never buried:
  G6, S2, E1, R1–R3, V5's vacuous hold, the first audit's failure on two libraries.
- Failed runs counted against the claim, and untested cells excluded by a rule fixed in advance.
- Controls that behave in three distinct ways (public list, declared domain, DP histogram) and
  certify zero in all 12 cells.
- The release-only bound: a certified number from data the authors never ran anything on.
- Disclosure that happened before submission, including the part that went badly (the pull request
  was closed without being merged).
- One-command reproduction and a Zenodo DOI.

## Verdict

Nothing here is a reason to reject. A1 must be fixed before submission; A2 is the only one that
touches a claim's correctness, and it is a wording fix, not a result. A3 and A4 are clarity defects
in one table and one paragraph of §8.4.
