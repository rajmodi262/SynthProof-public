# References ready to cite (added to refs.bib on 19 Nov 2026, each verified at source)

All 14 were already used in the team's humanised 45-reference copy
(`D:/05_Downloads/mine pdfs/acm_latex_source/main_humanised_acm_45refs.tex`), at the places
below. They are now in `refs.bib`, but they appear in the PDF only once they are cited.
**Team: add each `\cite{}` where your own text discusses it.** The humanised copy shows where you
put them before.

| Key | What it is | Where the humanised copy cited it |
|---|---|---|
| dwork2014algorithmic | Dwork and Roth, the DP textbook | first sentence of the Introduction, with dwork2006calibrating |
| abadi2016deep | DP-SGD | Introduction, describing Amin et al.'s setting |
| bun2016concentrated | zCDP (MST and AIM account under it) | Library defaults, next to MST and AIM |
| hayes2019logan | LOGAN: membership inference (MIA) on generative models | Related work, MIA on generators |
| chen2020ganleaks | GAN-Leaks | Related work, MIA on generators |
| vanbreugel2023domias | DOMIAS (AISTATS 2023) | Related work, MIA on generators |
| houssiau2022tapas | TAPAS auditing toolbox | Related work |
| annamalai2024linear | linear reconstruction attack on synthetic data | Related work |
| stadler2022groundhog | Synthetic Data: Anonymisation Groundhog Day (USENIX Security 22) | Related work |
| tao2021benchmarking | benchmark of DP synthesis algorithms | Related work |
| mironov2012significance | floating-point attack on DP | Related work, implementation bugs |
| ding2018detecting | detecting DP violations by testing | Related work, implementation bugs |
| tramer2022debugging | debugging DP by auditing | Related work, implementation bugs |
| gebru2021datasheets | Datasheets for Datasets | Related work, reporting standards (with Dibia et al.) |

With these, the paper has 45 references.

**Must also be cited (closest prior work):** Ganev, Annamalai, Mahiou and De Cristofaro, "Understanding the Impact of Data
Domain Extraction on Synthetic Data Privacy", arXiv 2504.08254 (2025). Claude verified it at source on 18 Nov
(LIT_SWEEP.md). It belongs in the Introduction and in Related work. Claude adds its bib entry as
`ganev2025domain`.

**Open question for the team:** the repository's `main.tex` and your humanised copy use different
wording, and JISA gets only one text. Decide which one is the base by Thursday evening. If it is the
humanised copy, Claude ports the generated tables, the macros and the Data availability change into it.

## Added 20 Nov 2026 (verified at source: arXiv metadata and full text read via the research index)

| Key | What it is | Where it goes, and what to say |
|---|---|---|
| dorseuil2026selection | Dorseuil, Annamalai et al., arXiv 2610.27021 (Oct 2026): choosing the number of guesses or the threshold **after** seeing the scores (the "max" method) makes audit lower bounds invalid; their Table 2 lists Steinke et al.'s one-run audit as affected | **Method section, where k is fixed.** Facts to state: plantedbench fixes k before any release is seen, guesses the k lowest-index canaries that appear (never the best-scoring ones), and counts missing guesses as incorrect (`plantedbench/audit.py` lines 17-18, 210-230); W15/W22 use one fixed binary event with no threshold. So our bounds are not subject to that bias. A reviewer from this group will check this; say it explicitly. |
| ganev2026endtoend | Ganev, Doroshenko, Ganesh, Gomez, McKenna, Kulynych, arXiv 2610.17249 (Oct 2026): tight end-to-end accounting for DP synthetic-data pipelines that include preprocessing (PLD, f-DP, GDP; AIM-GDP) | **Related work, next to ganev2025domain.** It accounts for preprocessing that is *done privately*; our finding is about preprocessing (reading the domain) that libraries do *without* any DP. Complementary, not overlapping. |

The 20 Nov scan of arXiv (Oct to Nov 2026) found no paper that audits DP synthetic-data libraries
for domain leakage or certifies δ from releases. Also seen and not needed: D'Silva et al. 2610.31294
(certified audit of DP *graph* releases; optional one-line mention in Related work, auditing other release types).
