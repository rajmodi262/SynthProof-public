# Corpus comparison tables (generated)

138 papers with full text; a feature counts when its patterns match at least 2 times outside the reference list. OURS = paper_tool/main.tex.

OURS has 17 of 18 features: F01, F02, F03, F04, F05, F06, F07, F08, F09, F10, F11, F13, F14, F15, F16, F17, F18


## 1. How many corpus papers share each of our features

| Feature | Papers | Which (arXiv) |
|---|---|---|
| F01 domain/metadata read from the input | 4 | 2405.10994, 2504.06923, 2504.08254, 2506.00322 |
| F02 public/declared domain as remedy | 5 | 2306.13216, 2412.16825, 2504.06923, 2504.08254, 2611.06342 |
| F03 structural zero / value never appears | 1 | 2305.10994 |
| F04 certified lower bound on delta | 2 | 2610.27021, 2610.31294 |
| F05 Clopper-Pearson / exact binomial CI | 13 | 13 papers (see features.csv) |
| F06 black-box / release-only access | 60 | 60 papers (see features.csv) |
| F07 named DP synth libraries | 34 | 34 papers (see features.csv) |
| F08 preregistration | 0 |  |
| F09 rare values / outliers / unique records | 37 | 37 papers (see features.csv) |
| F10 DP partition selection / private set union / threshold | 4 | 2002.09745, 2502.08878, 2506.04681, 2610.17249 |
| F11 suppression / min-count threshold | 19 | 19 papers (see features.csv) |
| F12 similarity privacy metrics (DCR, anonymeter) | 33 | 33 papers (see features.csv) |
| F13 NIST CRC / deidentification archive | 14 | 14 papers (see features.csv) |
| F14 responsible disclosure to maintainers | 2 | 2207.10635, 2602.17454 |
| F15 epsilon auditing / one-run / canaries | 49 | 49 papers (see features.csv) |
| F16 membership inference attack | 92 | 92 papers (see features.csv) |
| F17 implementation bugs / violations in libraries | 17 | 17 papers (see features.csv) |
| F18 multi-version / release-history scan | 3 | 2606.08372, 2606.16488, 2607.07471 |

## 2. The 30 papers closest to ours by full-text similarity

| # | Cosine | arXiv | Title | Date | Our features it has | Cited by us |
|---|---|---|---|---|---|---|
| 1 | 0.206 | 2611.06342 | CoRTeC: A Differentially Private Release for Synthetic Tabular Data, Decodable by Any Gene | 2026-11-04 | F02 F06 F07 F11 F13 F16 | **no** |
| 2 | 0.183 | 2606.08372 | SoK: Reconstruction Attacks on Synthetic Tabular Data (Insights from Winning the NIST CRC) | 2026-06-06 | F06 F09 F11 F12 F13 F16 F18 | yes |
| 3 | 0.180 | 2602.17454 | Privacy in Theory, Bugs in Practice: Grey-Box Auditing of Differential Privacy Libraries | 2026-02-19 | F06 F07 F09 F14 F16 F17 | yes |
| 4 | 0.162 | 2306.13216 | Diverse Community Data for Benchmarking Data Privacy Algorithms | 2023-06-20 | F02 F07 F09 F11 F12 F13 | yes |
| 5 | 0.158 | 2608.17147 | Picture the Epsilon: Pursuing Identity-Level Privacy Guarantees for Images | 2026-08-17 | F05 | **no** |
| 6 | 0.146 | 2611.05582 | Exploring the Privacy--Size Tradeoff for Differentially Private Self-Attentive Variational | 2026-11-03 | F07 F16 | **no** |
| 7 | 0.144 | 2610.31294 | Practical Auditing of Differentially Private Graph Release Mechanisms: Methodology, Toolki | 2026-10-22 | F04 F05 F06 F15 | **no** |
| 8 | 0.138 | 2610.27021 | Reliable Estimation of Differential Privacy under Selection Bias | 2026-10-19 | F04 F05 F06 F15 F16 | yes |
| 9 | 0.134 | 2605.21378 | Auditing Apple's DifferentialPrivacy.framework: Implementation Bugs, Misconfigurations, an | 2026-05-20 | F16 F17 | **no** |
| 10 | 0.132 | 2512.03238 | How to DP-fy Your Data: A Practical Guide to Generating Synthetic Data With Differential P | 2026-07-09 | F06 F07 F15 F16 F17 | **no** |
| 11 | 0.130 | 2609.09848 | Subgroup Membership Inference Audits of Differentially Private Synthetic Text | 2026-09-09 | F09 F11 F15 F16 | **no** |
| 12 | 0.124 | 2405.10994 | "What do you want from theory alone?" Experimenting with Tight Auditing of Differentially  | 2024-05-16 | F01 F05 F06 F07 F09 F12 F13 F15 F16 F17 | yes |
| 13 | 0.122 | 2606.16952 | Phantoms and Disclosures: A Statistical Framework for Auditing Privacy in Synthetic Data | 2026-06-15 | F06 F15 F16 F17 | yes |
| 14 | 0.117 | 2602.06518 | Sequential Auditing for f-Differential Privacy | 2026-06-16 | F15 F17 | **no** |
| 15 | 0.117 | 2602.06390 | Generating High-quality Privacy-preserving Synthetic Data | 2026-02-06 | F07 F09 F12 F15 F16 | **no** |
| 16 | 0.116 | 2503.04980 | A Consensus Privacy Metrics Framework for Synthetic Data | 2025-03-06 | F06 F07 F09 F11 F12 F13 F15 F16 | **no** |
| 17 | 0.112 | 2506.00322 | dpmm: Differentially Private Marginal Models, a Library for Synthetic Tabular Data Generat | 2025-05-31 | F01 F07 F17 | **no** |
| 18 | 0.110 | 2608.28934 | Revisiting the Provable-Auditable Privacy Gap of DP-SGD | 2026-08-28 | F05 F09 F15 F16 | **no** |
| 19 | 0.109 | 2207.10635 | Widespread Underestimation of Sensitivity in Differentially Private Libraries and How to F | 2022-07-21 | F07 F14 | **no** |
| 20 | 0.108 | 2602.07126 | Finding Connections: Membership Inference Attacks for the Multi-Table Synthetic Data Setti | 2026-02-06 | F06 F12 F15 F16 | **no** |
| 21 | 0.107 | 2512.06062 | When Privacy Isn't Synthetic: Hidden Data Leakage in Generative AI Models | 2025-12-05 | F06 F16 | **no** |
| 22 | 0.106 | 2404.15821 | SynthEval: A Framework for Detailed Utility and Privacy Evaluation of Tabular Synthetic Da | 2024-04-24 | F07 F09 F12 F16 | **no** |
| 23 | 0.106 | 2309.05610 | Privacy Side Channels in Machine Learning Systems | 2023-09-11 | F06 F15 F16 | **no** |
| 24 | 0.106 | 2508.21146 | Privacy Auditing Synthetic Data Release through Local Likelihood Attacks | 2025-08-28 | F06 F09 F12 F15 F16 | **no** |
| 25 | 0.106 | 2610.17249 | Tight End-to-End Accounting for Differentially Private Synthetic Data | 2026-10-12 | F06 F07 F10 F16 | yes |
| 26 | 0.105 | 2603.13709 | REAEDP: Entropy-Calibrated Differentially Private Data Release with Formal Guarantees and  | 2026-03-14 | F15 F16 | **no** |
| 27 | 0.103 | 2211.10459 | A Unified Framework for Quantifying Privacy Risk in Synthetic Data | 2022-11-18 | F06 F07 F09 F12 F16 | **no** |
| 28 | 0.103 | 1802.08232 |  |  | F06 F15 F16 | yes |
| 29 | 0.103 | 2508.06647 | Privacy-Preserving Tabular Synthetic Data Generation Using TabularARGN | 2025-08-08 | F07 F09 F12 F16 | **no** |
| 30 | 0.102 | 2312.05114 | The Inadequacy of Similarity-based Privacy Metrics: Privacy Attacks against "Truly Anonymo | 2023-12-08 | F06 F07 F09 F12 F16 | **no** |

## 3. Most-overlapping papers by feature count

| Features | arXiv | Title |
|---|---|---|
| 10 | 2405.10994 | "What do you want from theory alone?" Experimenting with Tight Auditing of Differentially  |
| 8 | 2503.04980 | A Consensus Privacy Metrics Framework for Synthetic Data |
| 7 | 2606.08372 | SoK: Reconstruction Attacks on Synthetic Tabular Data (Insights from Winning the NIST CRC) |
| 6 | 2611.06342 | CoRTeC: A Differentially Private Release for Synthetic Tabular Data, Decodable by Any Gene |
| 6 | 2602.17454 | Privacy in Theory, Bugs in Practice: Grey-Box Auditing of Differential Privacy Libraries |
| 6 | 2306.13216 | Diverse Community Data for Benchmarking Data Privacy Algorithms |
| 6 | 2501.03941 | Synthetic Data Privacy Metrics |
| 6 | 2311.17453 | Privacy Measurement in Tabular Synthetic Data: State of the Art and Future Research Direct |
| 5 | 2610.27021 | Reliable Estimation of Differential Privacy under Selection Bias |
| 5 | 2512.03238 | How to DP-fy Your Data: A Practical Guide to Generating Synthetic Data With Differential P |
| 5 | 2602.06390 | Generating High-quality Privacy-preserving Synthetic Data |
| 5 | 2508.21146 | Privacy Auditing Synthetic Data Release through Local Likelihood Attacks |
| 5 | 2211.10459 | A Unified Framework for Quantifying Privacy Risk in Synthetic Data |
| 5 | 2312.05114 | The Inadequacy of Similarity-based Privacy Metrics: Privacy Attacks against "Truly Anonymo |
| 5 | 2507.17066 | Risk In Context: Benchmarking Privacy Leakage of Foundation Models in Synthetic Tabular Da |

## 4. Topic clusters (k-means on TF-IDF, k=8)

**Cluster 0** (10 papers). Top terms: mias, synthetic, synthetic data, target record, dcr, record, mia, records, vulnerable, attack.
Closest to ours in this cluster: 2312.05114 (The Inadequacy of Similarity-based Privacy Metrics: Privacy ); 2504.08254 (Understanding the Impact of Data Domain Extraction on Synthe); 2502.14921 (The Canary's Echo: Auditing Privacy Risks of LLM-Generated S); 2306.10308 (Achilles' Heels: Vulnerable Record Identification in Synthet)

**Cluster 1** (11 papers). Top terms: canaries, canary, steinke et, auditing, al 2023, al 2024, steinke, nasr et, nasr, mahloujifar et.
Closest to ours in this cluster: 2606.12733 (Let's Ask Gauss: Improved One-Run Privacy Auditing); 2410.22235 (Auditing f-Differential Privacy in One Run); 2511.14084 (Observational Auditing of Label Privacy); 2305.08846 (Privacy Auditing with One (1) Training Run)

**Cluster 2** (54 papers). Top terms: synthetic, synthetic data, marginal, generation, metrics, data generation, generative, attributes, marginals, records.
Closest to ours in this cluster: 2611.06342 (CoRTeC: A Differentially Private Release for Synthetic Tabul); 2512.03238 (How to DP-fy Your Data: A Practical Guide to Generating Synt); 2602.06390 (Generating High-quality Privacy-preserving Synthetic Data); 2503.04980 (A Consensus Privacy Metrics Framework for Synthetic Data)

**Cluster 3** (20 papers). Top terms: laplace, bound, mechanisms, gaussian, theorem, attack, lemma, eε, auditing, bounds.
Closest to ours in this cluster: 2602.17454 (Privacy in Theory, Bugs in Practice: Grey-Box Auditing of Di); 2608.17147 (Picture the Epsilon: Pursuing Identity-Level Privacy Guarant); 2605.21378 (Auditing Apple's DifferentialPrivacy.framework: Implementati); 2405.10994 ("What do you want from theory alone?" Experimenting with Tig)

**Cluster 4** (19 papers). Top terms: auditing, cifar, sgd, lower bound, bound, dp sgd, mnist, fθ, cifar 10, batch.
Closest to ours in this cluster: 2610.27021 (Reliable Estimation of Differential Privacy under Selection ); 2602.06518 (Sequential Auditing for f-Differential Privacy); 2608.28934 (Revisiting the Provable-Auditable Privacy Gap of DP-SGD); 2309.05610 (Privacy Side Channels in Machine Learning Systems)

**Cluster 5** (18 papers). Top terms: auc, synthetic, attack, mia, synthetic data, membership, signal, leakage, fpr, generators.
Closest to ours in this cluster: 2606.08372 (SoK: Reconstruction Attacks on Synthetic Tabular Data (Insig); 2611.05582 (Exploring the Privacy--Size Tradeoff for Differentially Priv); 2610.31294 (Practical Auditing of Differentially Private Graph Release M); 2609.09848 (Subgroup Membership Inference Audits of Differentially Priva)

**Cluster 6** (3 papers). Top terms: interviews, participants, dp tools, interview, communication, willingness share, willingness, communicating, usability studies, usability.
Closest to ours in this cluster: 2306.13216 (Diverse Community Data for Benchmarking Data Privacy Algorit); 2412.13030 (Are Data Experts Buying into Differentially Private Syntheti); 2412.16825 (SoK: Usability Studies in Differential Privacy)

**Cluster 7** (3 papers). Top terms: dsynth, snake, dtrain, daux, sdg, mama, mama mia, snake challenge, focal, dsynth daux.
Closest to ours in this cluster: 2410.05506 (Privacy Vulnerabilities in Marginals-based Synthetic Data); 2402.06699 (High Epsilon Synthetic Data Vulnerabilities in MST and PrivB); 2504.00758 (TAMIS: Tailored Membership Inference Attacks on Synthetic Da)


## 5. The 20 most similar pairs of corpus papers (paper vs paper)

| Cosine | Paper A | Paper B |
|---|---|---|
| 0.478 | 2402.06699 High Epsilon Synthetic Data Vulnerabilities in MST and  | 2410.05506 Privacy Vulnerabilities in Marginals-based Synthetic Da |
| 0.408 | 2504.06923 The Importance of Being Discrete: Measuring the Impact  | 2504.08254 Understanding the Impact of Data Domain Extraction on S |
| 0.387 | 2509.05350 Ensembling Membership Inference Attacks Against Tabular | 2509.18014 Synth-MIA: A Testbed for Auditing Privacy Leakage in Ta |
| 0.351 | 2312.05114 The Inadequacy of Similarity-based Privacy Metrics: Pri | 2601.22434 Rethinking Anonymity Claims in Synthetic Data Generatio |
| 0.335 | 2506.15349 Enhancing One-run Privacy Auditing with Quantile Regres | 2507.15836 Optimizing Canaries for Privacy Auditing with Metagradi |
| 0.325 | 2508.21146 Privacy Auditing Synthetic Data Release through Local L | 2509.18014 Synth-MIA: A Testbed for Auditing Privacy Leakage in Ta |
| 0.311 | 2507.06969 Unifying Re-Identification, Attribute Inference, and Da | 2610.17249 Tight End-to-End Accounting for Differentially Private  |
| 0.304 | 2510.05699 Membership Inference Attacks on Tokenizers of Large Lan | 2610.39919 Tokenizer Tokens Tell Training Tales |
| 0.297 | 2412.13030 Are Data Experts Buying into Differentially Private Syn | 2412.16825 SoK: Usability Studies in Differential Privacy |
| 0.294 | 2311.17453 Privacy Measurement in Tabular Synthetic Data: State of | 2502.13833 Contrastive Learning-Based privacy metrics in Tabular S |
| 0.292 | 2411.03351 Tabular Data Synthesis with Differential Privacy: A Sur | 2512.03238 How to DP-fy Your Data: A Practical Guide to Generating |
| 0.292 | 2508.21146 Privacy Auditing Synthetic Data Release through Local L | 2509.05350 Ensembling Membership Inference Attacks Against Tabular |
| 0.291 | 2509.07055 Sequentially Auditing Differential Privacy | 2602.06518 Sequential Auditing for f-Differential Privacy |
| 0.286 | 2405.10994 "What do you want from theory alone?" Experimenting wit | 2405.14106 Nearly Tight Black-Box Auditing of Differentially Priva |
| 0.280 | 2509.14594 SynBench: A Benchmark for Differentially Private Text G | 2609.09848 Subgroup Membership Inference Audits of Differentially  |
| 0.273 | 2507.17066 Risk In Context: Benchmarking Privacy Leakage of Founda | 2512.08875 When Tables Leak: Attacking String Memorization in LLM- |
| 0.264 | 2307.05608 DP-Auditorium: a Large Scale Library for Auditing Diffe | 2509.07055 Sequentially Auditing Differential Privacy |
| 0.261 | 2108.04978 Winning the NIST Contest: A scalable and general approa | 2201.12677 AIM: An Adaptive and Iterative Mechanism for Differenti |
| 0.259 | 2512.08875 When Tables Leak: Attacking String Memorization in LLM- | 2602.07126 Finding Connections: Membership Inference Attacks for t |
| 0.257 | 2012.15128 PrivSyn: Differentially Private Data Synthesis | 2310.06371 Partition-based differentially private synthetic data g |

## 6. Among the 60 closest papers, those our bibliography does not cite

| Cosine | arXiv | Title |
|---|---|---|
| 0.206 | 2611.06342 | CoRTeC: A Differentially Private Release for Synthetic Tabular Data, Decodable by Any Gene |
| 0.158 | 2608.17147 | Picture the Epsilon: Pursuing Identity-Level Privacy Guarantees for Images |
| 0.146 | 2611.05582 | Exploring the Privacy--Size Tradeoff for Differentially Private Self-Attentive Variational |
| 0.144 | 2610.31294 | Practical Auditing of Differentially Private Graph Release Mechanisms: Methodology, Toolki |
| 0.134 | 2605.21378 | Auditing Apple's DifferentialPrivacy.framework: Implementation Bugs, Misconfigurations, an |
| 0.132 | 2512.03238 | How to DP-fy Your Data: A Practical Guide to Generating Synthetic Data With Differential P |
| 0.130 | 2609.09848 | Subgroup Membership Inference Audits of Differentially Private Synthetic Text |
| 0.117 | 2602.06518 | Sequential Auditing for f-Differential Privacy |
| 0.117 | 2602.06390 | Generating High-quality Privacy-preserving Synthetic Data |
| 0.116 | 2503.04980 | A Consensus Privacy Metrics Framework for Synthetic Data |
| 0.112 | 2506.00322 | dpmm: Differentially Private Marginal Models, a Library for Synthetic Tabular Data Generat |
| 0.110 | 2608.28934 | Revisiting the Provable-Auditable Privacy Gap of DP-SGD |
| 0.109 | 2207.10635 | Widespread Underestimation of Sensitivity in Differentially Private Libraries and How to F |
| 0.108 | 2602.07126 | Finding Connections: Membership Inference Attacks for the Multi-Table Synthetic Data Setti |
| 0.107 | 2512.06062 | When Privacy Isn't Synthetic: Hidden Data Leakage in Generative AI Models |
| 0.106 | 2404.15821 | SynthEval: A Framework for Detailed Utility and Privacy Evaluation of Tabular Synthetic Da |
| 0.106 | 2309.05610 | Privacy Side Channels in Machine Learning Systems |
| 0.106 | 2508.21146 | Privacy Auditing Synthetic Data Release through Local Likelihood Attacks |
| 0.105 | 2603.13709 | REAEDP: Entropy-Calibrated Differentially Private Data Release with Formal Guarantees and  |
| 0.103 | 2211.10459 | A Unified Framework for Quantifying Privacy Risk in Synthetic Data |
| 0.103 | 2508.06647 | Privacy-Preserving Tabular Synthetic Data Generation Using TabularARGN |
| 0.102 | 2312.05114 | The Inadequacy of Similarity-based Privacy Metrics: Privacy Attacks against "Truly Anonymo |
| 0.101 | 2507.17066 | Risk In Context: Benchmarking Privacy Leakage of Foundation Models in Synthetic Tabular Da |
| 0.101 | 2602.10232 | Risk-Equalized Differentially Private Synthetic Data: Protecting Outliers by Controlling R |
| 0.100 | 2504.06923 | The Importance of Being Discrete: Measuring the Impact of Discretization in End-to-End Dif |
| 0.100 | 2507.06969 | Unifying Re-Identification, Attribute Inference, and Data Reconstruction Risks in Differen |
| 0.099 | 2609.13499 | Canaries in the Bank: Auditing User-Level Privacy in Private Evolution |
| 0.098 | 2603.12142 | Understanding Disclosure Risk in Differential Privacy with Applications to Noise Calibrati |
| 0.098 | 2606.16488 | An Energy-Driven Framework for Privacy-Aware Synthetic Data Generation |
| 0.097 | 2607.07471 | Where to Intervene? Benchmarking Fairness-Aware Learning on Differentially Private Synthet |
| 0.097 | 2606.12733 | Let's Ask Gauss: Improved One-Run Privacy Auditing |
| 0.096 | 2510.24233 | PRIVET: PRoximIty leakage detection Via Extreme value Theory |
| 0.096 | 2610.39919 | Tokenizer Tokens Tell Training Tales |
| 0.095 | 2112.05307 | Are We There Yet? Timing and Floating-Point Attacks on Differential Privacy Systems |
| 0.094 | 2603.12753 | Balancing the privacy-utility trade-off: How to draw reliable conclusions from private dat |
| 0.093 | 2410.22235 | Auditing f-Differential Privacy in One Run |
| 0.092 | 2512.08875 | When Tables Leak: Attacking String Memorization in LLM-Based Tabular Data Generation |
| 0.092 | 2507.02971 | Aim High, Stay Private: Differentially Private Synthetic Data Enables Public Release of Be |
| 0.092 | 2412.13030 | Are Data Experts Buying into Differentially Private Synthetic Data? Gathering Community Pe |
| 0.092 | 2411.03351 | Tabular Data Synthesis with Differential Privacy: A Survey |
| 0.091 | 2511.14084 | Observational Auditing of Label Privacy |
| 0.086 | 2302.03098 | One-shot Empirical Privacy Estimation for Federated Learning |
| 0.085 | 2605.27292 | Detectability without Interference: Efficient Canary Design for Privacy Auditing in One Ru |
