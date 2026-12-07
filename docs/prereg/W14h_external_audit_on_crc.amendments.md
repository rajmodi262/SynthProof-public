# W14h amendments

Decided after the preregistration was committed (`23f9864`) and **after its result was seen**
(`0d60345`). Everything run under this file is exploratory and is labelled so wherever it is quoted.

## A1 (2026-11-12, post hoc) — a copied-record check, and a rerun

**Why.** H4 did not hold: the endpoint flagged 9 of the 15 verbatim 40% subsamples. The six it
passed have at most one column with twenty or more distinct values, so its value-set check has
nothing to compare. A subsample copies records, and the endpoint had no check of records.

**What was added to the endpoint.** `source.records` in the report: exact row matches between the
release and the source on their common columns, as counts and shares (never a row). The check
gives a verdict only when it is **informative**, meaning at least half of the source rows are
unique on the compared columns; it then reports `copies_records` when the release repeats at
least 10% of the source's unique rows. Both thresholds were chosen before this rerun and without
looking at any archive release through the new check; they are constants in
`synthproof/audit/external.py` and are returned in every report.

**What is rerun.** The same 417 releases through the same endpoint, written to
`results/crc/external_audit_on_crc_a1.json`. The preregistered result file is not touched.

**What I expect, written before the rerun (not predictions in the preregistered sense):**

- **X1.** Every subsample control whose record check is informative is reported as copying
  records.
- **X2.** Every subsample control is either flagged by one of the two checks or has rows that are
  not distinctive (record check not informative). If so, the honest reading of H4 becomes: the
  endpoint flags every control it can assess, and says it cannot assess the rest.
- **X3 (no expectation).** How many DP releases are reported as copying records, per algorithm. A
  sound DP generator can reproduce a unique real row by coincidence, and there is no chance
  control, so a count here is reported and not interpreted as a leak.
- **X4.** H2 and H3 are unchanged (the value-set code was not touched).

**What this cannot fix.** A release that shares only one or two low-cardinality columns with its
source cannot be told from a subsample by any comparison of the two tables. Those cases stay
"cannot be assessed".

**What the rerun showed (2026-11-12).** X1, X2 and X4 came out as expected: all 15 subsample
controls have an informative record check and are reported as copying records (each repeats
about 40% of the source's unique rows), and H2 and H3 are unchanged. My reason for the original
misses was wrong: those releases are not narrow (9 to 24 columns); they have few columns with
twenty or more distinct values. X3: the check also reports 67 of the 253 DP releases whose record
check is informative, all of them 9- or 10-column feature sets, and several non-DP generators.
With no chance control the 10% threshold cannot separate copying from coincidence on tables that
narrow, so these counts are reported and not read as leaks, and the record verdict is not part of
any headline number.

