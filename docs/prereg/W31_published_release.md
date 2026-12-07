# W31: the release-only bound on a real published synthetic dataset outside the NIST CRC archive

**Status: PREREGISTERED 24 Nov 2026, before any candidate file was downloaded or opened.**
Analysis `scripts/analyse_w31.py` (uses `plantedbench/release_bound.py` unchanged), committed
after this file and before any download. Exploratory in its choice of dataset, confirmatory in its
rule: what counts as a one-person value, what counts as an appearance and how the bound is
computed are all fixed here.

## Why

The paper's real-release evidence is the NIST CRC archive. A reviewer can ask for a dataset that a
government, statistics office, health body or UN agency published for public use.

## What the bound needs (from `release_bound.py`)

1. **The structural premise:** the release's generator read the target column's category list
   from its private input. This must be shown from the publisher's documentation or the
   generator's code (default path, no declared domain), **before** the release is opened.
2. **One-person values S:** the values of the target column held by exactly one record of the
   release's input.
3. **Appearances m:** how many of the S values occur at least once in the release.

Then delta >= alpha * m / S for one release (Markov), and with R independent releases of one
configuration on one input, delta >= mean(m_r / S) - sqrt(ln(1/alpha) / (2R)) (Hoeffding);
`certify` reports the larger, each side at alpha/2, alpha = 0.05.

## Where S comes from (fixed now)

Most publishers do not release the record-level input. So S may come from either:

- **(a)** a record-level public source file that is the release's input, or
- **(b)** an official frequency table published by the same body for **the same records** (same
  population, same reference date or period, same coding of the target column). A value with a
  published count of exactly 1 is a one-person value. Counts that are rounded, perturbed or
  suppressed (for example "< 5", rounding to base 5, or a DP-noised table) **cannot** be used: no
  value from such a table enters S.

If the source and the release code the column differently, the mapping between codes must be the
publisher's own (codebook) and is written down before the release is opened.

## Candidates (searched 24 Nov 2026; none downloaded)

1. UNHCR Microdata Library, differentially private synthetic registration data (SmartNoise MST,
   per the publisher). Available on request by e-mail only. Possible S source: UNHCR's public
   population statistics, route (b), only if a table matches the release's country and date.
2. LEMURS survey, DP synthetic version by AIM at epsilon = 5 (Dryad, doi:10.5061/dryad.zgmsbcct8;
   a university health study, not a government body). The original data are not public, so only
   the codebook exists; route (a) and (b) are both unavailable unless a matching table is found.
3. Israel Ministry of Health, DP release of the 2014 national registry of live births (PrivBayes,
   per Hod and Canetti, arXiv 2405.00267). Not yet checked whether its category domains were
   fixed publicly; if they were, the premise fails and R2 applies. The record-level input is not
   public; route (b) only.
4. Outputs of the NIST 2018 DP synthetic data challenge (inputs were public ACS PUMS files,
   route (a)). Whether the outputs are published was not confirmed.

The user chooses the dataset. An amendment (`W31_published_release.amendments.md`, A1) names it,
the target column(s), the route for S, the premise evidence and the file hashes **before** the
release is opened for analysis. At most three target columns per dataset, chosen from the
codebook as the categorical columns with the most categories (ties: codebook order).

## Predictions (fixed now)

- **R1.** If the premise holds (shown as above) and S >= 1, at least one one-person value appears
  (m >= 1), so the bound certifies delta_LB > 0 at alpha = 0.05.
- **R2.** For a dataset whose documentation declares the target's domain publicly, no bound is
  computed: the premise fails, and the paper says so instead of reporting a number.

## Reported without a prediction

- S, m, the bound and the publisher's stated (epsilon, delta), per column.
- If the stated delta is below the certified bound, that the release does not meet its own
  stated guarantee for that column. If the stated delta is above it, that the bound is consistent
  with the statement (no claim of a violation).

## Not claimed

- No re-identification of anyone. Values are counted, never linked to a person or printed. The
  results file stores S, m and hashes only, never the values themselves.
- Nothing about the publisher's other releases or columns.

## Amendment rule

Any change after this commit goes into `W31_published_release.amendments.md` with a date, before
the analysis it affects. A1 (dataset choice) is expected.
