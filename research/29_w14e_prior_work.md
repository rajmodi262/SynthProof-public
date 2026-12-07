# W14e prior-work check (2026-11-05)

Question: before the paper or thesis describes W14e (`results/CRC_CHANNEL_AUDIT.md`), has anyone
already (a) measured channels outside epsilon in the NIST CRC archive's DP releases, or (b)
reported that smartnoise-synth reads a categorical domain from the private data without budget?

Standing rules apply: every source below was fetched in this session; nothing is from memory.
Verdict wording follows them: "we found no prior report", never "first".

## Searches run

| # | Where | Query / URL | Result |
|---|---|---|---|
| 1 | web (extended) | NIST CRC archive synthetic data smartnoise metadata leak categorical domain | no domain/metadata leak report; found Howarth & Task (row 5), Golob et al. (row 6) |
| 2 | web (extended) | DP synthetic data libraries domain inferred from data, smartnoise synthcity | no SmartNoise/synthcity domain report; Annamalai et al., Ganev et al. 2604.18352, TAPAS |
| 3 | web | smartnoise-synth LabelTransformer categories privacy leak | no report; arXiv 2406.13985 (PATE-GAN audit) |
| 4 | GitHub issues, `opendp/smartnoise-sdk` | "LabelTransformer"; "infer column types privacy"; "categorical domain leak"; "preprocessor_eps categorical"; "metadata privacy" | no issue about categories read from data (closest: #591 "MST/AIM output can include None values") |
| 5 | GitHub issues, `vanderschaarlab/synthcity` | "privacy leak categorical encoder" | none |
| 6 | docs.smartnoise.org/synth/transforms | fetched | privacy language only for inferred continuous **bounds** ("Inferring the min and max requires some privacy budget"); nothing on inferred categories |

## What overlaps, and how far

- **Howarth & Task, "Empirically Measuring Privacy Over the NIST CRC Deidentified Data Archive",
  FCSM 2024** (https://statspolicy.gov/assets/fcsm/files/docs/2024-conference-docs/H/H2.2_Howarth.pdf).
  NIST's own talk runs record-level privacy metrics over SmartNoise MST and AIM (eps 1, 10) in this
  archive: Unique Exact Match ("your unique outlier record survived deidentification"),
  Synthcity identifiability, Anonymeter singling out and linkability. **Overlap: partial.** It is
  record-level and does not measure per-column value sets, the row-count channel, the stated
  epsilon against a channel, or a library cause. The paper must cite it as the closest prior
  measurement on this archive.
- **Cebere et al., "Privacy in Theory, Bugs in Practice: Grey-Box Auditing of Differential
  Privacy Libraries", arXiv 2602.17454.** Reports the same bug *class* in other libraries: dpmm
  ("when no domain is specified, the domain is derived from private data without budget
  accounting"), diffprivlib (labels from `np.unique(y)`), MOSTLY AI (unique counts). For SmartNoise
  it reports a covariance sensitivity bug and an odometer accounting issue; **no SmartNoise synth
  categorical-domain finding and nothing on synthcity PATEGAN** in the text we read.
- **Annamalai, Ganev, De Cristofaro, USENIX Sec 2024, arXiv 2405.10994.** Names the class
  ("metadata"), notes a PrivBayes (Hazy) library now warns when it learns metadata from data.
  Already cited in W14e.
- **Golob, Pentyala, De Cock, "SoK: Reconstruction Attacks on Synthetic Tabular Data", arXiv
  2606.08372.** Uses the CRC threat model; the abstract does not discuss domain leakage or
  SmartNoise. Only the abstract was read.
- **NIST CRC Red Team page.** Reconstruction challenge; scores rare values higher; no domain or
  configuration discussion.

## Verdict

`CONFIDENCE: med`. We found no prior report that (a) measures, across the CRC archive's DP
releases, channels outside the stated epsilon (row count, per-column value sets), or (b) traces
smartnoise-synth's inferred categorical domain (`LabelTransformer`, `needs_epsilon` False) as a
privacy gap. The bug class is known (Annamalai et al.; Cebere et al. for other libraries), and
record-level privacy over this archive was measured by NIST (Howarth & Task). Why only `med`:
one pass, web index plus two issue trackers; the full text of Golob et al. and the appendices of
Cebere et al. were not read; OpenDP may know internally.

**How to state it:** "The class is known [Annamalai; Cebere]. NIST measured record-level privacy
over this archive [Howarth & Task]. We found no prior measurement of channels outside epsilon in
its DP releases, nor a report of this smartnoise-synth default." Never "first", never "novel
vulnerability".

To do before submission: read the full text of Golob et al. 2606.08372 and Cebere et al.'s
appendices; enter Howarth & Task and Cebere et al. in the bibliography with these URLs.
