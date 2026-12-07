# WS7 related-work candidates (started 18 Nov 2026)

Rule: an entry moves to `refs.bib` only after its arXiv/DOI page is fetched and the claim we
cite is read there. Status: **seen** = id appeared on a fetched page (search result or another
paper's reference list); **read** = the cited claim was read at source.

## Closest work (positioning table)
| Key | Id | Status | Why it matters |
|---|---|---|---|
| Annamalai et al., USENIX Sec 2024 | arXiv 2405.10994 | read | metadata violation found by code reading; audits avoid it |
| Ganev et al., TPDP 2026 | arXiv 2604.18352 | read | tight MST/AIM audits, domain compression disabled |
| Cebere et al. | arXiv 2602.17454 | read | grey-box library audit; no δ for metadata bugs |
| Amin et al. ("Phantoms and Disclosures") | arXiv 2606.16952 | read | output-only one-run ε audit with natural values |
| Steinke et al., one-run auditing | arXiv 2305.08846 | in refs.bib | framework of our ε bound |
| Zero-Run auditing | arXiv 2605.14591 | read | post-hoc ε audits of trained models; contrast only |

## Synthetic-data attacks and audits (to read)
| Work | Id | Status |
|---|---|---|
| Stadler et al., "Synthetic data: anonymisation groundhog day", USENIX Sec 2022 | id to find | seen (cited by Golob SoK) |
| Houssiau et al., TAPAS toolbox | arXiv 2211.06550 | seen |
| Golob et al., "Privacy vulnerabilities in marginals-based synthetic data", SaTML 2025 | doi 10.1109/SaTML64287.2025.00059 | seen |
| Golob et al., SoK reconstruction attacks (NIST CRC) | arXiv 2606.08372 | in refs.bib |
| Meeus et al., "Lost in the averages" (record-specific risk) | arXiv 2405.15423 | seen |
| Meeus et al., "The canary's echo" (synthetic text) | arXiv 2502.14921 | seen (Amin's refs) |
| Empirical evaluation of structured synthetic-data privacy metrics | arXiv 2512.16284 | seen |
| MIA over diffusion-based synthetic tabular data | arXiv 2603.19185 | seen |
| Privacy in data-space tabular diffusion models | arXiv 2605.06835 | seen |

## DP auditing methods (to read)
| Work | Id | Status |
|---|---|---|
| Advancing the state of the art in empirical privacy auditing | arXiv 2606.10481 | seen |
| Subgroup membership-inference audits of DP | arXiv 2609.09848 | seen |
| Calibrating one-round MI with neighbours | arXiv 2609.36331 | seen |
| Boglioni et al., optimising canaries (metagradient) | arXiv 2507.15836 | seen (Amin's refs) |
| Kifer, Abowd, Ashmead, Cumings-Menon, Leclerc, Machanavajjhala, Sexton, Zhuravlev, "Bayesian and Frequentist Semantics for Common Variations of Differential Privacy: Applications to the 2020 Census" | arXiv 2209.03310 | metadata read 18 Nov; the "catastrophic failure" wording is NOT on the abstract page: read the PDF before citing it for Prop. 1, else cite only the DP definition (Dwork et al. 2006, in refs.bib) |

## Practice / guides
| Work | Id | Status |
|---|---|---|
| Ponomareva et al., "How to DP-fy your data" | arXiv 2512.03238 | seen |

Next: fetch each "seen" entry, read the claim, add verified BibTeX; target 45-60 for PoPETs.

## Verified at arXiv API, 18 Nov 2026 (title / first authors / date / venue as arXiv states)
Corrections to the "seen" table above: 2405.15423 is by **Krčo, Guépin, Meeus et al.** (not
Meeus first); 2609.09848 audits DP synthetic **text**, not tabular data.
| Id | Title | Authors | First version | Venue (journal_ref) |
|---|---|---|---|---|
| 2211.06550 | TAPAS: a Toolbox for Adversarial Privacy Auditing of Synthetic Data | Houssiau, Jordon, Cohen et al. | 2022-11-12 | — |
| 2405.15423 | Lost in the Averages: A New Specific Setup to Evaluate Membership Inference Attacks Against Machine Learning Models | Krčo, Guépin, Meeus et al. | 2024-05-24 | — |
| 2502.14921 | The Canary's Echo: Auditing Privacy Risks of LLM-Generated Synthetic Text | Meeus, Wutschitz, Zanella-Béguelin et al. | 2025-02-19 | PMLR 267 (2025) 43557-43580 |
| 2507.15836 | Optimizing Canaries for Privacy Auditing with Metagradient Descent | Boglioni, Liu, Ilyas et al. | 2025-07-21 | ICLR 2026, pp. 92994-93013 |
| 2512.03238 | How to DP-fy Your Data: A Practical Guide to Generating Synthetic Data With Differential Privacy | Ponomareva, Xu, McMahan et al. | 2025-12-02 | JAIR vol. 86 (2026), doi 10.1613/jair.1.21111 |
| 2512.16284 | Empirical Evaluation of Structured Synthetic Data Privacy Metrics: Novel experimental framework | Plasencia Palacios, Boudewijn, Saccani et al. | 2025-12-18 | — |
| 2603.19185 | MIDST Challenge at SaTML 2025: Membership Inference over Diffusion-models-based Synthetic Tabular data | Shafieinejad, He, Alinoori et al. | 2026-03-19 | — |
| 2605.06835 | On Privacy in Data-Space Tabular Diffusion Models: Influential Factors, Attacker Knowledge, and Metrics | Zamanlooy, Bassak, Tavakoli et al. | 2026-05-07 | — |
| 2606.10481 | Advancing the State-of-the-Art in Empirical Privacy Auditing | Mitchell, Andrew, Ganesh et al. | 2026-06-09 | — |
| 2609.09848 | Subgroup Membership Inference Audits of Differentially Private Synthetic Text | Sun, Schlegel, Nandakumar et al. | 2026-09-09 | — |
| 2609.36331 | Calibrating One-Round Membership Inference with Neighbors | Rita, Zhang, Tramèr | 2026-09-28 | — |
| 2209.03310 | Bayesian and Frequentist Semantics for Common Variations of Differential Privacy: Applications to the 2020 Census | Kifer, Abowd, Ashmead et al. | 2022-09-07 | — |
Metadata only: the specific claim each is cited for must still be read before the sentence is
written. Firecrawl credits ran out on 18 Nov; arXiv's API (export.arxiv.org) works without it.
| 2011.07018 | Synthetic Data -- Anonymisation Groundhog Day | Stadler, Oprisanu et al. | 2020-11-13 | (USENIX Security 2022 per later citations; confirm venue at usenix.org before citing) |
| 2410.05506 | Privacy Vulnerabilities in Marginals-based Synthetic Data | Golob, Pentyala et al. | 2024-10-07 | SaTML 2025, doi 10.1109/SaTML64287.2025.00059 (doi seen in Golob SoK refs) |
| 2602.17454 | Privacy in Theory, Bugs in Practice: Grey-Box Auditing of Differential Privacy Libraries | Cebere, Erb et al. | 2026-02-19 | in refs.bib as cebere2026greybox |
Verified so far: 15 entries (+ the 31 already in refs.bib). Target for PoPETs: 45-60.

### Added 18 Nov from arXiv API searches (metadata verified; claims still to read)
| Id | Title | Authors | First version | Use |
|---|---|---|---|---|
| 2112.09238 | Benchmarking Differentially Private Synthetic Data Generation Algorithms | Tao, McKenna et al. | 2021-12-16 | DP SDG evaluation |
| 2011.05537 | Differentially Private Synthetic Data: Applied Evaluations and Enhancements | Rosenblatt, Liu et al. | 2020-11-11 | DP SDG evaluation |
| 2508.21146 | Privacy Auditing Synthetic Data Release through Local Likelihood Attacks | Ward, Wang et al. | 2025-08-28 | baseline attack family |
| 2509.08704 | Tight Privacy Audit in One Run | Xiang, Wang et al. | 2025-09-10 | one-run auditing |
| 2410.22235 | Auditing f-Differential Privacy in One Run | Mahloujifar, Melis et al. | 2024-10-29 | one-run auditing |
| 2503.07199 | How Well Can Differential Privacy Be Audited in One Run? | Keinan, Shenfeld et al. | 2025-03-10 | one-run limits (relates to our ceiling, Prop. 4) |
| 2501.17750 | Privacy Audit as Bits Transmission: (Im)possibilities for Audit by One Run | Xiang, Wang et al. | 2025-01-29 | one-run limits |
| 2606.12733 | Let's Ask Gauss: Improved One-Run Privacy Auditing | Agrawal, Wei et al. | 2026-06-10 | one-run auditing |
| 2506.15349 | Enhancing One-run Privacy Auditing with Quantile Regression-Based Membership Inference | Liu, Boglioni et al. | 2025-06-18 | one-run auditing |
| 2605.14591 | Privacy Auditing with Zero (0) Training Run | Cebere, Even et al. | 2026-05-14 | (author corrected: Cebere first) |
Verified total now: 25 new + 31 in refs.bib. Read 2503.07199 and 2501.17750 before Prop. 4 is
written: they study what one-run audits can and cannot certify, which may already contain our
ceiling argument (then cite it, do not claim it).
Abstracts read 18 Nov: 2503.07199 characterises the maximum efficacy of one-run auditing
(interference between data elements); 2501.17750 models audits as bit transmission, derives
limits, and includes a case study detecting violations in flawed private-algorithm
implementations (direct related work for our library findings). Both: cite for Prop. 4 context.

### MUST CITE (found by the 18 Nov sweep; read at source)
| 2504.08254 | Understanding the Impact of Data Domain Extraction on Synthetic Data Privacy | Ganev, Annamalai, Mahiou, De Cristofaro | 2025-04 | closest work: domain extraction breaks DP (numeric, MIA AUC) |
| 2504.06923 | The Importance of Being Discrete: Measuring the Impact of Discretization in End-to-End DP Synthetic Data | Ganev, Annamalai, Mahiou, De Cristofaro | 2025-04 | discretisation channel |
| 2406.13985 | The Elusive Pursuit of Reproducing PATE-GAN: Benchmarking, Auditing, Debugging | Ganev, Annamalai, De Cristofaro | 2024 (TMLR 2025) | 19 privacy violations in 6 implementations |
| 2605.21378 | Auditing Apple's DifferentialPrivacy.framework: Implementation Bugs, Misconfigurations, and Practical Risks | Chourasia, Bao, Javaid, Xiao | 2026 (IEEE S&P) | DP implementation audit |
| 2202.12219 | Debugging Differential Privacy: A Case Study for Privacy Auditing | Tramèr et al. | 2022 | auditing finds implementation bugs |
| 2509.20283 | Monitoring Violations of Differential Privacy over Time | Askin, Kutta, Dette | 2025 | continuous auditing (relates to our CI gate) |
Full sweep: LIT_SWEEP.md (239 papers; 4 of 10 Semantic Scholar queries rate-limited, arXiv covered them).
