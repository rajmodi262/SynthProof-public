# Novelty check, 23 Nov 2026: new directions after the JISA draft

Search: research index (arXiv/PubMed) and web, about 14 queries. Every paper below was returned by a
search on 23 Nov. The ones marked "read" were read at passage level; the others are title and
abstract only. "Not found" means not found in this pass, which is a weak negative.

## Idea 1: the leak survives into models trained on the release (encoder/vocabulary/API error). KILLED as a concept

- Debenedetti et al., *Privacy Side Channels in Machine Learning Systems*, arXiv 2309.05610
  (USENIX Sec 2024), read. "When these preprocessors are built using training statistics (e.g.,
  tokenizers) ... it creates side channels that allows adversaries to extract private information
  such as rare training words". Also shows that data-dependent filters (deduplication) break DP-SGD
  guarantees, and gives near-perfect membership through memorization filters.
- Tong et al., *Membership Inference Attacks on Tokenizers of LLMs*, arXiv 2510.05699, read.
  Membership from distinctive vocabulary tokens; their defence is a **min-count threshold** plus a
  DP-motivated merge.
  **Useful for W28:** a min-count threshold is exactly the deterministic boundary that W28 /
  Proposition prop:boundary shows only moves the structural zero. Cite it there.
- Also: arXiv 2610.39919 (Tokenizer Tokens Tell Training Tales), 2407.16607 (BPE data-mixture
  inference), 2403.13041 (Hu, Sanyal, Schölkopf: privacy cost of non-private preprocessing).
- **What is left:** a tabular one-hot encoder trained on a DP synthetic release is one instance of
  the known class. At most one paragraph; not a contribution.

## Idea 2: users verify their own erasure from later releases. MOSTLY KILLED

- Sommer et al., *Towards Probabilistic Verification of Machine Unlearning*, arXiv 2003.04247,
  read. User-side hypothesis-testing verification of deletion with backdoors that the user plants.
- A large verification literature: 2210.09126 (cryptographic, SNARK), 2110.11891 (absence cannot be
  proved from a training trajectory), 2602.03567, 2408.06063, 2406.10953, 2607.05898, and the
  survey 2506.15115.
- **What is left:** the same test with a natural one-person value and no planted data, applied to
  synthetic data releases. Not found. It is weak, though: a data holder can drop the value from the
  domain while keeping the rest of the record, so the test verifies the value is gone, not the
  record (cf. 2110.11891).

## Idea 3: data subjects audit how their data is used. KILLED as a concept

- A data-use auditing field exists: 2407.15100 (general framework), 2503.22413, 2409.06280 and
  2611.26264.
- Zhang, Das, Kamath, Tramèr, arXiv 2409.19798, read. Membership inference cannot give sound
  training-data proofs except with canaries, watermarks or extraction.
- **One usable line for the paper:** under the structural-zero premise, the false-positive rate is
  exactly zero by construction, so a one-person value appearing is a sound training-data proof in
  their sense, with natural data. This is a framing remark, not a study.

## Other directions scanned

- **LLM-written DP code:** DPCheatSheet arXiv 2509.12590 and DPrivBench 2604.15851 are close. Not
  checked further, and it would need API access.
- **Continual and federated DP synthesis:** populated (2306.07884, 2510.24807, 2310.03447 FLAIM,
  2406.19008). A timing attack via the structural zero was not found, but it is a direct extension.
- **In-the-wild audit of published DP synthetic datasets (HuggingFace, Kaggle):** not found.
  Closest work: Amin et al. 2606.16952 (method, already cited) and the NIST CRC archive audit
  (ours).

## Lead found in our own code: why DataSynthesizer leaks with a declared domain (open question in the paper)

`DataSynthesizer/lib/PrivBayes.py:get_noisy_distribution_of_attributes` (dsvenv and
w17_ds_oldest) builds the cell space as `range(int(encoded_dataset[attr].max()) + 1)`. The range
comes from the largest **observed** encoded index, not from the declared domain. Every cell inside
it gets Laplace noise; cells outside it never exist. The W15/W20 canary tokens are `w15_<run>_<hex>`,
which sort after the real codes. An absent canary would therefore have an index above the observed
maximum and could never be generated, even though it is on the declared list. That matches W20
("excluded canaries never appeared").

**HYPOTHESIS, not yet tested.** A preregistered test would rename the canaries so that they sort
first. The prediction is that the leak then disappears with a declared domain.

If it holds, this is a second-order channel: **the domain is declared, but the encoder's index
range is still read from the data.** dpmm also has `.max()`-bounded code (`models/aim.py`,
`base/matrix.py`, `processing/binners.py`); not yet inspected.

### Prior-work check on this lead (23 Nov, second pass)

**Code path confirmed** (DataSynthesizer 0.1.13, `datatypes/StringAttribute.py`,
`AbstractAttribute.py`):

- `infer_domain(categorical_domain=...)` keeps the declared list.
- `infer_distribution` adds the absent declared values with count 0, then runs `sort_index`.
- `encode_values_into_bin_idx` gives each value its position in that sorted list.
- `get_noisy_distribution_of_attributes` builds its cell space from the observed maximum position.

So a declared value that sorts after every present value has no cell. Nuance: missing values
are encoded as `len(bins)`, so a column with any missing value spans the full range and does not
leak this way. Only correlated mode is affected; independent mode noises every declared bin.

| Source | What it covers | Same as ours? |
|---|---|---|
| Annamalai et al. 2405.10994 (read) | DataSynthesizer "metadata" violation (domain read from the data) and a white-box "pre-processing" violation: "includes a number of pre-processing steps, other than inferring the metadata, that may not satisfy DP. Thus, we believe this is the most likely cause". | **Cause not identified.** Their audit repo `spalabucr/synth-audit` vendors the same line unchanged (checked via GitHub API). Our finding may explain their unattributed violation; not verified. |
| Cebere et al. 2602.17454 (read) | dpmm AIM/PrivBayes: `_domain = (df.astype(int).max(axis=0) + 1)` **when no domain is pre-specified**. | **Closest prior, and it must be cited.** Same code pattern, but in dpmm and only without a declared domain. DataSynthesizer is not in their audit table. |
| Ganev et al. 2504.08254 (read) | Domain extraction vs a provided domain. | Does not cover a provided domain that the encoder's range overrides. |
| DataSynthesizer GitHub issues #1–49 and PRs (all read by title; #20, #26, #49 read in full) | #26: `full_space.append` dropped rows (memory). #49: noise scale with missing values. | No issue on the max-bounded range. |
| Two web/developer searches | Nothing. | — |

**Verdict:** not found anywhere. It is a narrow but real finding: a declared domain that the code
silently overrides. It is the same class as Cebere's dpmm finding, newly shown to survive a
declared domain. It is a **hypothesis until the preregistered test** (canaries that sort first →
the leak should disappear).
