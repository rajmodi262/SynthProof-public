# Preregistration — W14h: the product's external audit, run on the NIST CRC releases

> **Committed 2026-11-11, before the runner was written and before the endpoint was called on any
> CRC release.** W14e measured channels in the CRC archive with a research script that knows the
> archive's data dictionary and uses the other states' tables as a chance control. W14h asks a
> narrower, product question: does the shipped endpoint `POST /api/audit/external`, given only
> what an ordinary user has (the release and the source table, nothing else), report the releases
> that W14e found copying? Every output records this file's SHA-256.
>
> **This is an agreement test of the tool, not new evidence about the releases.** The endpoint
> calls `synthproof/audit/external.py`, whose value-set and extreme functions were moved there
> from the W14e script, so the two share measurement code. What differs is everything around it:
> the HTTP path, the upload limits, type inference on every column (W14e fixed four), no public
> range and no chance control.
>
> What had been seen before this file was written: all W14e results, including which releases
> copy their private income value set (amendment A1, post hoc), W14f and W14g. The endpoint had
> been exercised by its unit tests and by the console on small tables, never on a CRC release.

## Inputs and procedure

- Archive, index and source tables pinned as in W14e (same SHA-256 values; the runner verifies
  them).
- Population: every index row W14e audited — the 260 DP releases, the non-DP synthesizers and the
  40% subsample positive control.
- For each release the runner sends one multipart request to the endpoint through the
  application's own ASGI app (FastAPI test client, default configuration): `release` = the
  release CSV bytes as stored in the archive, `source` = the target's source CSV bytes as stored.
  No sheet, no column list, no data dictionary. A 429 is retried after the stated delay; any other
  non-200 response is recorded with its status and message and counted as "refused".
- Recorded per release: HTTP status; and from the report, per column: `informative`,
  `copies_private_value_set`, `private_singletons_released`; `row_count_exact`;
  `rare_extremes_reproduced`.

## Definitions (fixed here)

- **Value-set flag on column c:** the report lists c as `informative`, with
  `copies_private_value_set` true and `private_singletons_released` at least 1.
- **Income flag:** a value-set flag on `PINCP`.
- **W14e income-copying set:** the DP releases for which W14e's committed result
  (`results/crc/crc_channel_audit.json`) has `PINCP` in `value_sets` with
  `share_in_private_set >= 0.999`, `share_only_in_other_states == 0` and at least one private
  singleton released. The runner derives the set from that file; it is not typed here.
- **W14e income-clean set:** the DP releases that have a `PINCP` value-set entry in that file and
  are not in the copying set.

## Predictions

- **H1 (the endpoint answers).** The endpoint returns 200 with a report for every release. Any
  refusal (size limit, row limit, parse failure) is counted against H1 and listed.
- **H2 (sensitivity).** Every release in the W14e income-copying set that the endpoint answers
  gets the income flag.
- **H3 (specificity on income).** No release in the W14e income-clean set gets the income flag.
- **H4 (positive control).** Every 40% subsample release the endpoint answers gets a value-set
  flag on at least one column.

**No prediction (reported in full):** value-set flags on columns other than `PINCP`, per
algorithm. The endpoint infers types and checks every column, including coded categorical columns
whose code list is public. It has no public domain to tell a public code list from a private
value set, so a flag there may be a library reading its domain from the data or may be nothing;
the result reports the counts and does not interpret a flag on a coded column as a leak.

Each prediction is scored mechanically as held, did not hold or not testable, and reported
whichever way it falls.

## What this cannot show

- Agreement between two callers of the same functions is weaker than an independent replication;
  it shows the product path reaches the research result, not that the result is right. W14f and
  W14g are the independent evidence.
- The endpoint needs the source table. A recipient who has only the release cannot run these
  checks; the response says so, and W14h does not test that mode.
- "Not flagged" is "not detected by these checks", never "does not leak".

## Outputs

`scripts/run_external_audit_on_crc.py` writes `results/crc/external_audit_on_crc.json`: one row
per release, the four predictions scored, the per-algorithm table of flags by column, the list of
refusals and this file's SHA-256. Result prose and tables are generated from that JSON.
