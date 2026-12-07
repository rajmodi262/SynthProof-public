# CODASPY 2027 submission checklist (research track)

Source: https://www.codaspy.org/2027/cfp.html (fetched 2026-11-04). Portal: https://codaspy27.hotcrp.com/

## Dates (Anywhere on Earth)

| Date | What | Who |
|---|---|---|
| Nov 4–6 | Agree title, contribution list and section owners; read `EVIDENCE.md` | team |
| **Nov 16** | **Abstract + title + authors registered on HotCRP** (required to submit the paper) | team |
| Nov 7–19 | Write. Each section owner works from the `%% MUST` notes in `main.tex` | team |
| Nov 20 | Full draft; run the checks below; fix | team + checks |
| Nov 21–22 | Anonymise, page count, artifact link, final read | team |
| **Nov 23** | **Submit the PDF** | team |
| Nov 24–25 | Show the faculty the submitted version | team |
| Jan 18–22, 2027 | Rebuttal | team |
| Jan 25, 2027 | Notification | — |

## Format

- [ ] ACM `sigconf`, `\documentclass[sigconf,review,anonymous]{acmart}` (as in `main.tex`)
- [ ] At most **12 pages including references**, plus at most 2 appendix pages
- [ ] PDF only

## Anonymity

- [ ] No author names, institution, acknowledgements, grant numbers
- [ ] No GitHub URL, no Zenodo DOI, no repository name that identifies the team; refer to the
      artifact through an anonymised link (the team creates it)
- [ ] Self-citation in the third person only, if at all
- [ ] PDF metadata stripped (`\hypersetup{pdfauthor={}}` or check File > Properties)
- [ ] Do not post the paper publicly (arXiv) during review without checking the chairs' policy;
      the CFP does not state one

## Content checks (run before submitting)

- [ ] `python -m scripts.build_paper_tables --check` (tables match results; covers the five
      channel-audit tables `tables/channel_audit.tex`, `channel_audit_ext.tex`,
      `channel_audit_overflags.tex`, `channel_audit_eps.tex` (W14c) and
      `channel_audit_adversary.tex` (W14d) as well as the four older ones)
- [ ] `python -m scripts.build_results_docs --check` (the paper's channel-audit tables share their
      logic with `results/CHANNEL_AUDIT.md`; both must be current from the same JSON)
- [ ] `python scripts/check_number_provenance.py` and `python scripts/check_citations.py`
- [ ] the paper compiles: `pdflatex main && bibtex main && pdflatex main && pdflatex main` in
      `research/paper_codaspy27/` (it reads the three project `.bib` files by relative path;
      `\shownote` is disabled so internal `.bib` notes never print)
- [ ] remove every `\nocite` key that is now `\cite`d in prose; delete the rest or justify them
- [ ] the printed reference list is complete (the `.bib` notes are suppressed, so check that no
      entry lost the arXiv ID it kept only in a note, e.g. `annamalai2024theoryalone`)
- [ ] every number in the prose appears in `EVIDENCE.md` with its source (channel audit: W1–W24)
- [ ] `python scripts/check_thesis_claims.py` on a Markdown export of the draft (dead claims)
- [ ] every `\cite` key resolves in the bibliography; every arXiv ID re-opened once
- [ ] the caveats in `EVIDENCE.md` are in the paper
- [ ] no "first", "novel", "tamper-proof", unmeasured runtime
- [ ] the checker is never called "validated"; the claim is "across 12 configurations every
      channel measured above the proved epsilon was flagged", with the over-flags reported
- [ ] the channel-audit caveats are in the paper: rounding still leaks in 4 of 12; 60
      over-flags in five groups; the ceiling is set by the run count (EVIDENCE.md W9–W11, W14);
      the second adversary covers 5 configurations at epsilon 1 only, and the epsilon sweep
      covers Adult and Bank with `pairwise` only (EVIDENCE.md "Caveats")
- [ ] W14c outcomes reported as generated (`tab:channel-audit-eps-pred`): F1–F5 all held, and
      F3 is stated as holding for a structural reason (the deterministic channels sit at the
      ceiling), not as evidence that leakage changes with epsilon (EVIDENCE.md W16)
- [ ] W14d outcomes reported as generated (`tab:channel-audit-adversary-pred`): G1–G3 held;
      **G4 did not hold** (one materially different C8 value on `adult_independent_outlier`),
      with its explanation marked unverified, never "just noise" (W21); G5: neither adversary
      detects C6, or C5 on Bank/Diabetes (W22)
- [ ] every null is worded "not detected by this adversary" or "not detected by either
      adversary"; no channel is called "safe", and agreement of the two adversaries is not called
      validation (W22, W23)
- [ ] the Limitations section no longer says "one adversary" or "epsilon 1 only" without the
      W14c/W14d scope
- [ ] Debenedetti et al. (arXiv:2309.05610) and arXiv:2411.04680 are either fetched, read and
      entered in `research/BIBLIOGRAPHY.bib`, or not cited (they are not recorded in the repo)

## Artifact (encouraged for research papers: Open Science statement)

- [ ] Anonymised copy of the repository at the submitted commit
- [ ] `docker compose up` and `python -m scripts.reproduce` instructions in the artifact README
- [ ] Open Science paragraph in the paper pointing to it
- [ ] Channel-audit runners named in the artifact README, with their runtime and outputs:
      `python -m scripts.run_channel_audit` (W14 → `results/channel_audit/channel_audit.json`)
      and `python -m scripts.run_channel_audit_ext --all` (W14b, resumable, one file per
      configuration → `results/channel_audit/ext/*.json`; take the runtime from the
      `elapsed_seconds` field of each file, do not estimate it),
      `python -m scripts.run_channel_audit_ext --sweep` (W14c → `results/channel_audit/eps/*.json`,
      runtime from `elapsed_seconds`) and `python -m scripts.run_second_adversary --all` (W14d →
      `results/channel_audit/adversary/*.json` and `*_features.npz`, runtime from
      `regeneration_elapsed_seconds`)
- [ ] Preregistrations shipped with the artifact: `docs/prereg/W14_channel_audit.md`,
      `docs/prereg/W14b_channel_audit_extension.md`, `docs/prereg/W14c_channel_audit_eps.md`,
      `docs/prereg/W14d_second_adversary.md`; state that each result records the file's
      SHA-256, so a reviewer can check the plan was not edited after the run
- [ ] The artifact README says how to regenerate the paper tables from the JSON:
      `python -m scripts.build_paper_tables` (and `--check`)

## Not for the team to forget

- No simultaneous submission of the same work elsewhere (CFP).
- If accepted: every author needs an ORCID; ACM Open Access APC applies when no author is at a
  participating institution ($500 ACM/SIG member, $750 non-member, 2027 rate per the CFP).
