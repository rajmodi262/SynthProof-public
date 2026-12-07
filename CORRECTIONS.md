# Corrections

Every retracted or corrected result in this project, with its cause and the commit that fixed it.
Newest first. A number that was wrong is listed here even when the conclusion it supported held.

Since 2026-10-16 two CI gates stop the most common cause from recurring:
`scripts/check_number_provenance.py` fails the build when a number in a results document, the
thesis, the defence pack, the explainer, the simple guide, the README or the demo script matches
no committed result (or a reasoned allowlist entry), and `scripts/build_results_docs.py --check`
fails it when a generated results table no longer matches its JSON.

Line-level thesis and defence corrections from September 2026 are in
[`docs/thesis/CORRECTIONS_2026-09.md`](docs/thesis/CORRECTIONS_2026-09.md).

---

## 2026-11-12 — the fix below doubled the charge, so a sheet proved more than was requested

| What | Was | Now | Effect on published results |
|---|---|---|---|
| What a console release's `target_eps` means (`synthproof/api/jobs.py`, `synthproof/api/routes/run.py`) | the 2026-11-10 fix kept each of the release's two fits at the full requested epsilon and delta and charged their sum: twice the request in the ledger, and a signed `total_proved_eps` above the request. That broke the invariant `tests/test_meaning.py::test_proved_epsilon_never_exceeds_the_request`, and 14 tests of the full suite failed; the fix had been committed after its own tests passed and before the full suite had finished | the request covers the whole release: each fit runs at `target_eps / RELEASE_FITS` and `delta / RELEASE_FITS`, the ledger is charged `release_budget_cap(target_eps)` and `delta` once, the sheet signs the composition of both fits (never larger than the charge, and the release is refused if it ever were), and `measurements.proved_eps` is that release epsilon, with the audited fit's own value in `measurements.audited_fit_proved_eps` | none on committed results. The doubled charge existed only in local commits between 2026-11-10 and 2026-11-12 and was never pushed or released. At the same requested epsilon a console release is now noisier than before 2026-11-10, because the budget that one fit used to take alone is shared by two: that is the honest cost of publishing an audit beside the data |

## 2026-11-10 — a console release charged and signed one fit while publishing two; capped callers got un-noised diagnostics

| What | Was | Now | Effect on published results |
|---|---|---|---|
| Epsilon charged to the ledger and signed as `total_proved_eps` for a console release (`synthproof/api/jobs.py`, `synthproof/api/routes/run.py::_done_frame`) | `run_cell` fits the mechanism twice on the same rows by default since `4f4d69d` (2026-08-14): the audited fit and the canary-free utility fit. The console published outputs of both, but the ledger was charged `release_budget_cap(target_eps)` once and the sheet signed the audited fit's epsilon alone, so the stated epsilon covered about half of what the release spent. The first API commit that published both fits' outputs was not traced | the charge at submission is `RELEASE_FITS x release_budget_cap(target_eps)` in epsilon and twice delta; the sheet's `total_proved_eps` is every charge of both fits re-composed in one accountant (`_composed_spends`), with `delta` and `domain_delta` scaled by the number of fits; RB5 recomposes the same value from the signed `mechanism_events` | no committed result number changes: the research grids report each fit's own epsilon against that fit's own measurements and sign no console sheet. A sheet signed by a console or API deployment before this fix under-states its release's epsilon by up to a factor of two and should be read that way. Found by the privacy review of workflow 2 (F1); `tests/test_jobs_review.py::test_the_charge_covers_every_fit_the_release_published` fails without the fix |
| Run-stream diagnostics for a caller with an epsilon cap who does not hold the table (`synthproof/api/routes/run.py`) | the stream sent the real record cloud, real histograms and their edges, real correlations, attack row counts, the exact row count and the seed to any principal allowed to run, so a per-key epsilon cap did not limit what that key learned about the server's table | those fields go only to a caller that holds the table (`ReleasePlan.diagnostics`, `AppContext.holds_table`); anyone else gets the synthetic side only, no exact row count, no seed, no inferred bounds, and errors that never quote the exception | none on committed results. Found by the same review; `tests/test_jobs_review.py::test_a_capped_principal_gets_no_record_level_diagnostics_of_a_table_it_does_not_hold` fails without the fix |

## 2026-11-06 — the ledger recorded the secret run seed

| What | Was | Now | Effect on published results |
|---|---|---|---|
| `LedgerEntry.seed` and `run_id`, written by `synthproof/api/routes/run.py::_done_frame` and `synthproof/frontier/certificate.py::run_sweep`, and served by GET /api/ledger | the CLI engine (`FrontierEngine.run_sweep`) wrote `seed=self.seed` into the hashed, signed entry of its ledger from `8a8e21d` (2026-08-07), and into run_id `..._seed<n>` from `4f4d69d`; that ledger defaults to `Ledger(":memory:")`, the CLI never passed a durable one, it was never served, and only its `ledger_hash` left the run, so only the API path's entries were exposed. The API path (`_done_frame`) wrote the seed into the hashed, signed entry and into run_id `..._seed<n>` from `5f6277b` (2026-08-14), and GET /api/ledger returned it to any authenticated principal (anyone on the trusted network with auth off). Until `81bd0a9` (2026-09-14) the API's default seed was the public value 0 and also appeared in the sheet; `81bd0a9` removed it from the sheet but not from the ledger, which contradicts `docs/design/PUBLIC_RELEASE_BOUNDARY.md` D5 | `Ledger.append` stores the sentinel -1 and strips `_seed<n>` for every writer. Every response serialises entries through `ledger/public.py::public_entry`, which withholds a legacy entry's seed, entry_id and hash, so its hash cannot be used to brute-force a short seed. Stored legacy entries are unchanged and still verify | none: no committed result, sheet, Croissant record or capsule contains a ledger entry. A deployment's durable ledger still holds old seeds on disk, and releases made through a shared service in that window should be treated as having published their seed. A sheet from that window carries a `ledger_hash` that, combined with the entry fields its reader saw in GET /api/ledger before the fix, is an offline oracle for a short seed. Found by the privacy review of workflow 2; `tests/test_ledger_seed.py::test_get_ledger_never_returns_a_seed_for_new_or_legacy_entries` and `::test_a_legacy_short_seed_cannot_be_brute_forced_from_the_response` fail without the fix |

## 2026-11-05 — W14 prediction P2 reported as held; as preregistered it did not hold

| What | Was | Now | Effect on published results |
|---|---|---|---|
| W14 prediction P2 in `results/CHANNEL_AUDIT.md` (since `aaa74fe`) | "P2 held for four of five channels", in hand-written prose | scored mechanically by `w14_prediction_outcomes` in `scripts/build_results_docs.py` against `docs/prereg/W14_channel_audit.md` section 5, which asks for all five naive channels (C2-C6) above the proved epsilon: 4 of 5, C6 not detected, so **did not hold**. The generated table now leads that section, the thesis (ch07-tables 7.10.1) and the paper (`tab:channel-audit-p`) | no number changed, and C6 was always reported as not detected; the verdict word was wrong. Found when the W14 predictions were made generated tables like W14b-W14e |

## 2026-11-05 — negative audit ceiling at tiny canary counts

| What | Was | Now | Effect on published results |
|---|---|---|---|
| `max_provable_epsilon` in `synthproof/audit/steinke.py` | the root of `p^r = alpha` returned unclamped; below r = 5 (alpha 0.05) no epsilon is certifiable even by a perfect adversary, and the root is negative (about -0.11 at r = 4), which the console showed as a negative audit ceiling for a run with 4 canary pairs (the ceiling is the maximum auditable epsilon of Steinke et al. / Annamalai et al., arXiv:2405.10994, reported as a limit of detection per MIQE 2.0; see `docs/MEASUREMENT_CONVENTIONS.md`) | clamped at 0, the honest value: nothing can be certified | none: no committed result uses fewer than 5 guesses, and no committed file holds a negative ceiling. Found by the demo-pack cloud session; `tests/test_audit_power.py::test_ceiling_is_never_negative_for_tiny_guess_counts` fails without the fix |

## 2026-11-04 — console run stream sent NaN

| What | Was | Now | Effect on published results |
|---|---|---|---|
| `_sse` in `synthproof/api/routes/run.py` | `json.dumps` default, which writes a measurement that does not apply (linkability on a table with fewer than 4 shared columns, so on the console's default `toy` dataset) as bare `NaN` — not JSON. The console's `JSON.parse` failed, the reader skipped the done frame without a word, and the run sat on "Abort" forever | non-finite floats sent as `null`, `allow_nan=False` as a backstop; the seven measurements that can be absent are `Optional[float]` in `schemas.Measurements` | none on results: no number changed. The console's default run hung since linkability was added (`dd2b38a`). The API tests missed it because Python's `json.loads` accepts `NaN`; their SSE parsers now reject it as a browser does, and fail without the fix |

## 2026-10-16 — GDP audit estimator and comparator (W9)

| What | Was | Now | Effect on published results |
|---|---|---|---|
| GDP lower bound (`mu_lower_bound`) | threshold chosen on the scores it bounds (max over every threshold); positive in 6.0–6.7% of 300 simulated nulls against a nominal 5% | `mu_lower_bound_heldout`: threshold chosen on half the scored runs, bound on the other half | the August single-mechanism figures in `results/GDP_AUDIT.md` are superseded by the 12 preregistered cells in `results/gdp/` |
| Violation comparator in `scripts/run_gdp_audit.py` | `sqrt(3)/sigma` (composed mu of `independent`) applied to every mechanism exposing a noise scale | `independent` only, as preregistered; others use the mu implied by proved epsilon | `fixed_workload` eps 4 was falsely flagged (not claimed); `dpvae`'s comparator was wrong; both corrected from stored values, `docs/prereg/W9_gdp_audit.amendments.md` A1 |

## 2026-10-16 — DP correctness sweep (W5)

Tests that check the statistic each charge actually perturbs (`tests/test_sensitivity.py`), an
empirical distinguishing test per mechanism (`tests/test_empirical_dp.py`) and API fuzzing
(`tests/test_fuzz.py`) found four privacy defects and one server bug. Arguments per charge site:
[`docs/SENSITIVITY.md`](docs/SENSITIVITY.md).

| What | Was | Now | Effect on published results |
|---|---|---|---|
| Integer noise on real values (`moments` mean/std, profiler min/max for undeclared ranges, imputation sums) | `true + Z`, Z an integer, so the output kept the true value's fractional part: not DP at any epsilon | real queries rounded onto a Delta/1000 grid first (`noisy_real_query`); same epsilon | `moments` is not in any committed results table; the profiler path only applies to tables without declared bounds (no research grid); imputation A3/A4 re-run, below |
| `moments` sensitivity (audit F5) | clipped mean charged at sensitivity 1.0; true sensitivity (b − a)/n | noisy shifted sum, sum of squares and count, each with a true sensitivity | none committed |
| A4_CHARGED neighbour sum | raw sum perturbed (sensitivity max(\|lo\|, \|hi\|)) while charging width | shifted sum. A4_CHARGED remains a labelled heuristic, not a proven DP mechanism | re-run, below |
| DP-VAE sampling | accounted as Poisson subsampling, trained on fixed-size batches | Poisson in the loop | every DP-VAE imputation cell re-run, below |
| API, `Infinity`/`NaN` in a request | answered 500 (the validation error could not be serialised) | 422 | none |

**Imputation audit re-run (42 cells: every DP-VAE cell, every A3 and A4_CHARGED cell).** The null
holds: all 19 A2/A3 pairs still overlap, the largest |A2 − A3| is 0.00381 (was 0.00358), and no
cell moved by more than 0.008 AUC. The tables in `research/imputation_audit/RESULTS.md` and
`PAPER_SECTION.md` are now generated from the JSON; the DP-VAE rows changed.

**Reproducibility, stated precisely.** With the seed fixed, AIM-family *fitted models* are
bit-identical across processes; private-PGM's float32 *sampler* is not (different tables across
processes and after JAX's compilation caches change). Pinned by `tests/test_reproducible_fits.py`.

## 2026-10-16 — provenance sweep (W1)

A full sweep of 21 results-bearing documents against committed results found **127 numbers in 20
documents that matched no committed result**. Every one was regenerated, corrected, traced to a
named source, or allowlisted with a reason (`scripts/number_provenance_allowlist.json`).

| What | Was | Now | Cause |
|---|---|---|---|
| Selection ablation, Adult `corr(\|true corr\|, effect)` | −0.898 in seven documents; committed JSON said −0.882 | **−0.997** (ACS −0.996) | Tables typed by hand and not updated when `a8a31b1` changed the JSON; then re-run on current code, whose `AIMGenerator` (subclassed by the fixed-workload arm) changed in `c0966fd`/`b2d2a29` |
| "Measuring a near-independent pair makes it worse" (Adult `capital_gain x capital_loss`) | +240.9%, interval clear of zero | −7.9%, interval **spans zero**; no degradation established on either dataset | Did not reproduce on the current estimator. The "crossover calibration" claim built on it is withdrawn |
| Selection ablation confidence intervals | Quoted with no committed source | Bootstrap intervals saved by the runner, tables generated | Intervals were computed outside the committed script |
| Auditor comparison table | Cited a `make audit-compare` target that never existed | Re-run by `scripts/run_auditor_comparison.py`; reproduced except one cell (m = 400, 25% leak, paired: 0.018 → **0.004**) | No committed script behind the published table |
| Adversary comparison prose | Distance range 0.498–0.538; AIM Δ +0.038 → +0.092 | 0.505–0.538; AIM Δ **+0.066 → +0.080** (table now generated) | Prose not updated after the D1 AIM re-run |
| README H1 row | "all three families separate at ε=8 (aim > pairwise > independent)" and the 11.9x/2.3x confound ratios | AIM and pairwise **overlap**; confound reading marked retracted | Not updated after the D1 re-run (`66d145d`) or the confound retraction (`5b2eaf8`) |
| Defence pack §7.2 | Taught the retracted confound as "Finding 2 … the most publishable thing" | Replaced by the retraction and what survived | Missed by the September sweep |
| Thesis ch06 / ch07 / defence: ACS TSTR | 0.704 → 0.581, "CIs do not overlap" | 0.6493 → 0.5668 (D1 re-run), **endpoint CIs overlap** | Pre-D1 values; the ACS domain behaviour that explained them was removed by audit C1 (2026-09-24) |
| Thesis ch05 calibration | "terminates after r = 20 iterations or when \|ε − target\| < 1e-5"; "24 CI configurations … ratio ≤ 0.92"; 7.999605 | Bracket-width rule (1e-4, ≤ 200 iterations); the 24 CI configurations lie in [0.999917, 0.999994]; **7.999622** (`results/calibration_check.json`) | Description did not match `calibration.py`; the single-stage value came from a stale code comment |
| README tamper example | signed sheet says 0.9615567837005196 | 0.9999580768688316 (matches DEMO.md) | Output from an older demo release |
| Several unsourced figures (AUC 0.86/0.67, 0.530/0.552, per-seed p = 0.016) | Quoted as measurements | Removed or reworded | No committed result contains them |
| Provenance checker | Skipped every negative number written with a hyphen (e.g. `-0.0829`) | Checked | Pattern bug found during the sweep |

## Earlier corrections

| Date | What | Correction | Commit |
|---|---|---|---|
| 2026-10-14 | Console correlation matrix | Was SIMULATED from a `sin()` formula; two hard-coded figures and an unfitted curve labelled "empirical". Now shows measured values only | `78e3b8d`, `d10d2c5` |
| 2026-10-11 | H1 headline (Adult, ε = 8, AIM correlation error) | 0.0078 → **0.0105 [0.0059, 0.0153]**. AIM had read the exact row count (D1). AIM and pairwise no longer separate | `a8a31b1`, `66d145d`, `cd31b80` |
| 2026-10-11 | Imputation audit A3 / A4_CHARGED | Under-charged ε; 42 cells re-run. The null holds | `774d93d` |
| 2026-10-11 | Thesis ch07 | Numbers matching no results file, introduced in `eac2e54` (2026-09-12), replaced with committed values | `66d145d` |
| 2026-09-13 | Offline verifier demo capsules | Were fabricated; the audit-range tick was backwards | `5382a14` |
| 2026-09-12 | Offline verifier | Never ran, and its fallback passed forged capsules | `d66bad1` |
| 2026-09-08 | Canary contamination "89%" | Does not replicate (≈4.5% at 40 seeds). Report the fraction axis, never a percentage | `ce7c29f`, `8ac52e5` |
| 2026-09-08 | Quote attributed to Ganev et al. CCS 2025 | Fabricated; retracted | `2da35ea` |
| 2026-09-04 | Clique-selection confound (published three times in-repo) | RETRACTED: the project's own fixed-workload ablation (run 2026-08-25) shows measuring helps in proportion to true dependence | `5b2eaf8` |
| 2026-08-13 | Frontend | Fabricated display values removed | `b7d6638` |
