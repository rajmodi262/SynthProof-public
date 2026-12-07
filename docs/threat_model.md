# SynthProof — Threat Model & Scope Specification

---

## 1. Adversary Model

- **Adversary Goal:** Determine whether a specific target individual $x^*$ was present in the sensitive training dataset $D_{\text{train}}$ (Membership Inference Attack) or reconstruct sensitive attributes of $x^*$ given partial background knowledge (Attribute Reconstruction Attack).
- **Adversary Capabilities:**
  - **Black-Box Access:** The adversary receives the released synthetic dataset $D_{\text{synth}}$ and the signed Privacy Data Sheet certificate.
  - **Auxiliary Knowledge:** The adversary possesses background knowledge of the population distribution and partial attribute values for target records.
  - **Held-out Reference Set:** The adversary has access to an independent held-out reference dataset $D_{\text{holdout}}$ from the same population distribution.

---

## 2. Unit of Privacy

- **Record-Level Differential Privacy:** SynthProof guarantees $(\epsilon, \delta)$-Differential Privacy at the single-record level. Addition or removal of any individual record $x$ alters the probability of output synthetic datasets by at most $e^\epsilon$.

---

## 2a. Disclosure risks measured

The EDPB's anonymisation criteria — operationalised by Anonymeter (Giomi et al., PoPETs 2023)
— treat three risks as distinct. All three are now measured on every release:

| Risk | Question | Implementation |
|---|---|---|
| **Singling out** | Can one record be isolated? | `attacks/exact_match_risk.py` |
| **Linkability** | Can two pieces of information be shown to concern the same person? | `attacks/linkability.py` |
| **Inference** | Can an attribute value be deduced? | `attacks/attribute_inference.py` |

**These are our own approximations, not Anonymeter.** Integrating the reference toolkit was
attempted on 2026-08-23 and is not possible here: `anonymeter` pins `numpy < 2` while
`jax`/`jaxlib` — and therefore `mbi`, private-PGM and real AIM — require `numpy >= 2`.
Installing it downgraded numpy and broke AIM outright. The trade is not worth making, and
naming our approximations after Anonymeter's concepts without saying so would breach standing
rule 4.

Each carries its own control, because a raw rate is uninterpretable: linkability reports
agreement in excess of a **row-shuffled release** (marginals preserved, row correspondence
destroyed), and attribute inference scores against a **conditional** baseline rather than a
marginal one. Linkability is reported **not applicable** on tables with fewer than four
columns, which cannot be split into two disjoint halves.

---

## 2b. Threats to the service, the keys and the record — and the evidence for each mitigation

The adversary above attacks the **release**. These attack the **system that makes it**: the API,
the signing key, the ledger, the build. Each row names the test that fails if the mitigation is
removed; "argument" marks the one row that rests on code inspection alone. Added 2026-10-16 (W7).

| # | Threat | Mitigation | Evidence |
|---|---|---|---|
| T1 | A remote caller reaches an unauthenticated service and uploads data, spends budget or reads the ledger | With no API key, data and budget endpoints answer only the trusted network (loopback; `private` in the image); Compose publishes on 127.0.0.1 | `tests/test_security.py::test_an_open_service_refuses_a_remote_caller`, `::test_the_container_setting_admits_the_docker_bridge_but_not_the_internet` |
| T2 | One principal exhausts the privacy budget | `SYNTHPROOF_BUDGETS` caps each principal; an over-cap release is refused before it runs and charges nothing | `tests/test_security.py::test_a_release_past_the_principals_cap_is_refused_before_it_runs` |
| T3 | Flooding releases or uploads | Per-principal rate limit (429 + Retry-After), on by default for a durable ledger | `tests/test_security.py::test_releases_beyond_the_rate_limit_get_429`, `::test_the_rate_limiter_windows_per_key` |
| T4 | Script injection or clickjacking in the console | CSP without inline script, `frame-ancestors 'none'`, `nosniff`, `X-Frame-Options: DENY` | `tests/test_security.py::test_the_console_gets_a_content_security_policy_without_inline_scripts`; the Playwright suite runs the console under the CSP (`web/e2e/console.spec.ts`) |
| T5 | Theft of the signing key from disk | Encrypted at rest with `SYNTHPROOF_KEY_PASSPHRASE` (or `_FILE`); owner-only permissions | `tests/test_key_custody.py::test_with_a_passphrase_the_key_on_disk_is_encrypted`, `::test_an_encrypted_key_will_not_load_without_its_passphrase` |
| T6 | A compromised or ageing key | `synthproof keygen --rotate`: old public key retained, old private key destroyed, rotation logged | `tests/test_key_custody.py::test_rotation_keeps_old_signatures_verifiable_and_destroys_the_old_private_key` |
| T7 | Rotation used to launder a tampered ledger | The chain must verify under the current key before it is re-signed | `tests/test_key_custody.py::test_rotation_refuses_to_launder_a_tampered_ledger` |
| T8 | Editing, replaying or forging ledger entries | Hash chain, per-entry Ed25519 signatures | `tests/test_ledger_adversarial.py::test_editing_a_field_and_recomputing_the_stored_hash_is_still_detected`, `::test_replaying_a_signed_entry_under_a_new_id_is_detected`, `::test_appending_a_forged_entry_and_rewriting_the_head_is_detected` |
| T9 | Truncating the ledger | A signed head commits to the entry count | `tests/test_ledger_adversarial.py::test_truncating_the_tail_is_detected`, `::test_deleting_the_head_row_does_not_launder_a_truncation` |
| T10 | Editing a released Privacy Data Sheet | Ed25519 signature over the canonical sheet | `tests/test_meaning.py::test_changing_any_reported_number_breaks_the_signature` |
| T11 | Recovering an API key by timing | Every configured key compared with `hmac.compare_digest`, with no early exit | argument (`synthproof/api/context.py::require_api_key`) |
| T12 | Malformed or hostile requests and sheets | Strict validation (422, never 500); the boundary auditor never crashes | `tests/test_fuzz.py` |
| T13 | Replaying a release from its seed | The seed is secret and never written to any artefact or ledger entry: `Ledger.append` stores no seed, every response serialises entries through `ledger/public.py::public_entry`, and a pre-fix entry that still stores one is shown without its seed, entry_id or hash, so it cannot be brute-forced from a response | `tests/test_release_boundary.py::test_no_artefact_carries_the_seed`, `::test_a_published_seed_would_decide_membership`; `tests/test_ledger_seed.py::test_an_api_release_records_no_seed`, `::test_the_cli_engine_records_no_seed`, `::test_get_ledger_never_returns_a_seed_for_new_or_legacy_entries`, `::test_a_legacy_short_seed_cannot_be_brute_forced_from_the_response`, `::test_no_ledger_writer_passes_a_seed` |
| T14 | Exhausting memory with uploads | Size and row caps, a streaming in-memory form reader (T27), a bounded FIFO store, nothing written to disk; a body must arrive within 60 s (408), and at most 8 bodies, 2 per caller, are read at once (429), so a stalled upload cannot hold its bytes in RAM indefinitely or be opened hundreds of times | `tests/test_api.py::test_upload_store_is_bounded`, `::test_uploads_never_touch_the_filesystem`, `::test_uploads_over_one_megabyte_never_touch_the_filesystem`; `tests/test_multipart_slow_bodies.py::test_a_stalled_body_loses_its_read_at_the_read_deadline`, `::test_stalled_reads_are_capped_per_caller_and_do_not_block_another_caller` |
| T15 | A browser page abusing an open CORS policy | CORS narrows once any key is configured | `tests/test_api_auth.py::test_cors_stops_being_a_wildcard_once_a_key_is_set`, `tests/test_app_factory.py::test_named_keys_also_narrow_cors` |
| T16 | A vulnerable dependency or a committed secret | `pip-audit`, `npm audit --omit=dev`, `bandit`, `gitleaks` in CI; Dependabot | CI `security` and `console` jobs |
| T17 | A compromised process writing to the image | Non-root user, read-only root filesystem, `no-new-privileges` | CI `docker` job: "Runs with a read-only root filesystem" |
| T18 | An anonymous caller holding a worker with a crafted event list (`POST /api/channels/report`; RB5 recomposes every charge, so cost grows with the square of the list) | RB5 recomposes at most `MAX_RECOMPOSED_EVENTS` events (`MAX_SUBSAMPLED_EVENTS` subsampled) and reports a longer list as unverifiable | `tests/test_security_review.py::test_an_event_list_over_the_cap_is_not_recomposed_and_is_cheap`, `::test_the_report_endpoint_answers_a_huge_event_list_quickly` |
| T19 | Exhausting memory with large JSON bodies on the public channel and Catch Alice routes | `BodySizeLimitMiddleware`: 413 above `SMALL_BODY_MAX_BYTES`, on the declared length or on the bytes received (chunked) | `tests/test_security_review.py::test_an_oversized_body_is_refused_before_it_is_read`, `::test_a_chunked_body_with_no_length_is_counted_too` |
| T20 | Growing the rate limiter's state with many client addresses | Keys idle for a whole window are swept once the table reaches `RateLimiter.SWEEP_AT` | `tests/test_security_review.py::test_the_rate_limiter_forgets_idle_clients` |
| T21 | Learning Catch Alice's hidden world or seed before guessing | Neither is in any pre-guess response (the seed only when published); ids are 16 random bytes and single use; replay needs the published seed and is computed once; the store keeps the table's hash, not the table | `tests/test_security_review.py::test_no_pre_guess_response_carries_the_seed_or_the_world`, `::test_a_challenge_id_is_unguessable_and_single_use`, `::test_replay_is_computed_once_per_challenge`; `tests/test_alice.py::test_the_challenge_view_never_contains_the_world` |
| T26 | Leaking or keeping the private source table a caller hands `POST /api/audit/external` (a value echoed in a response, error or log line, a temporary file, a cached or registered copy, or abandoned parse threads piling up source tables) | Read in memory by `memory_form.read_form_in_memory` and dropped after the call: never registered, cached, written or logged; the report carries counts, shares, booleans and only those column names the public release header also carries (columns only in the source are a count, since a headerless source has its first record read as names), never a value (an extreme is column, side and whether it is rare); every error is a fixed string; size, row, column and part caps; at most two audits computed per instance, each slot taken only once the body has arrived and released by its worker thread when it returns, never at the 30 s timeout, so at most two source tables are ever parsed; at most one audit in flight per caller, so one caller trickling uploads cannot hold both slots and lock everyone else out | `tests/test_external_audit.py::test_private_values_never_appear_in_any_response_or_error`, `::test_a_headerless_source_never_echoes_its_first_record`, `::test_the_source_never_touches_disk`, `::test_the_source_is_not_retained`, `::test_caps`, `::test_concurrency_is_bounded`, `::test_a_timed_out_audit_keeps_its_slot_until_the_thread_returns`; `tests/test_multipart_slow_bodies.py::test_one_principal_trickling_two_audits_cannot_lock_out_another` |
| T27 | An uploaded table over 1 MB written to disk (Starlette's form parser spools larger parts to a temporary file), or a malformed form field echoed by FastAPI's 422 handler | `/api/upload`, `/api/upload/preview` and `/api/audit/external` declare no `File()` or `Form()` parameter and read the body with one streaming parser into bounded bytearrays, with fixed error strings; a CSV parse error names only the exception type | `tests/test_api.py::test_uploads_over_one_megabyte_never_touch_the_filesystem`; `tests/test_external_audit.py::test_the_source_never_touches_disk` |
| T22 | Disconnecting after the first data-derived frames to evade the charge (D-ABORT: the charge used to be the stream's last step, so a client that left early got stage frames from the private table and was never charged, a way round a cap) | Every release is a job (`synthproof/api/jobs.py`). `JobRegistry.submit` charges `release_budget_cap(target_eps)` in the ledger before the job, and so any event, exists; the job runs on a daemon worker, not in the request, so a disconnect stops nothing and nothing is ever refunded | `tests/test_jobs.py::test_disconnect_after_the_first_frame_is_charged`, `::test_a_job_charges_before_its_first_event`, `::test_cancel_keeps_the_charge`, `::test_cancel_before_start_keeps_the_charge`, `::test_failure_keeps_the_charge_and_sends_no_trace`; `tests/test_upload_domain.py::test_a_dp_run_the_budget_cannot_support_errors_and_keeps_its_charge` |
| T23 | Concurrent requests overspending a cap (D-RACE: the check summed spends without reserving, so parallel requests could each pass), or two writers forking a durable chain (D-CHAIN) | Check and charge in ONE `BEGIN IMMEDIATE` transaction under the ledger's lock (`Ledger.append(entry, cap=...)`): head check, the actor's SUM, compare, tip read, sign, insert, head write. It serialises threads and processes sharing the file; under a cap an unverifiable head refuses every charge (503) | `tests/test_jobs.py::test_concurrent_requests_cannot_exceed_a_cap`, `::test_concurrent_charges_on_a_durable_ledger_cannot_exceed_a_cap`, `::test_unlocked_append_would_fork_the_chain`, `::test_an_unverifiable_ledger_refuses_every_charge_under_a_cap`; `tests/test_security.py::test_a_refused_run_is_an_http_403_before_any_frame` |
| T24 | Reading, listing or cancelling another operator's job (its events carry the seed, the real records' cloud projection, histograms and attack internals), running on another owner's upload (D-UPLOAD-OWNER), or reading, listing or downloading another owner's stored release; a stored release carrying the seed, the upload or a real-record diagnostic, or writing private categories to disk (release history, F2) | One owner rule, `context.request_owner`: the principal for per-user keys, else the principal plus the hash of the console's random `X-SynthProof-Session`. Status, events and cancel also need the job's capability token in `X-Job-Token` (never in a URL), compared in constant time; every failure is the same 404. Uploads record their owner; another owner's upload is unknown to resolve, run and list. Release history (`api/releases.py`) uses the same owner: `store.get(owner, id)` and `store.list(owner)` are its only reads, a malformed, missing or foreign `rel_` id is one 404, and a sessionless shared caller stores nothing. `ReleaseArtifacts.build(owner, sheet, synthetic_df, charge)` takes no done frame and refuses a sheet with a seed or a signature that does not verify; an inferred-domain or `leak` release stays in memory even with `SYNTHPROOF_RELEASE_DB`; eviction is per owner and a full store refuses rather than evicting; downloads are attachments with `no-store`, `nosniff` and, for the capsule, `CSP: sandbox` | `tests/test_jobs.py::test_another_principal_cannot_read_a_job`, `::test_with_auth_off_a_second_client_cannot_read_a_job`, `::test_the_job_token_is_never_accepted_in_the_url`, `::test_another_principal_cannot_run_on_my_upload`, `::test_job_ids_are_unguessable_and_validated`; `web/e2e/jobs.spec.ts` "a second browser context cannot see the first one's job"; `tests/test_release_store.py::test_a_completed_job_is_stored_for_its_owner_only`, `::test_with_auth_off_each_browser_session_has_its_own_history`, `::test_bad_ids_are_404`, `::test_the_stored_record_holds_no_seed_and_no_real_record_diagnostics`, `::test_an_inferred_domain_release_is_never_written_to_disk`, `::test_a_release_with_a_leak_verdict_is_kept_in_memory_only`, `::test_eviction_keeps_the_newest_per_owner_and_never_another_owners`, `::test_the_global_ceiling_refuses_rather_than_evicts`, `::test_downloads_have_safe_headers`; `web/e2e/releases.spec.ts` "a second browser context sees an empty list" |
| T25 | Replaying requests or events to be charged twice, run twice or evict another's job | An `Idempotency-Key` is looked up and reserved in the same lock section as the capacity check, so a retried POST, sequential or concurrent, charges once; event replay reads stored strings only and its index is bounded (0 to 100000); retention and eviction are per owner, and a full instance answers 429 rather than evicting someone else | `tests/test_jobs.py::test_idempotency_key_returns_the_same_job_and_charges_once`, `::test_a_concurrent_retry_with_the_same_key_charges_once`, `::test_events_replay_from_an_index_and_from_last_event_id`, `::test_retention_is_per_owner`, `::test_capacity_is_refused_before_charging` |
| T28 | One release's noise mode or global RNG seed changing another's (D-EXACT, D-RNG: exact-noise mode was one process flag, so a job's exact mode switched a Catch Alice release on another thread; a global `np.random.seed` could land inside another thread's seeded sampling) | Exact mode is thread-local (`accounting/noise.py`); every global NumPy reseed holds one re-entrant lock (`data/rng.py`), as `numpy_global_seed` does for its whole block | `tests/test_exact_noise.py::test_exact_mode_is_per_thread`, `::test_a_job_in_exact_mode_does_not_change_an_alice_release`; `tests/test_rng_lock.py` |
| T29 | Resetting or tampering with the ledger to erase or lower a capped spend (D-RESET: `reset` left an empty chain that verifies, and a `modify_eps` tamper leaves the head valid) | `require_demo_ledger` refuses `/api/ledger/reset` and `/api/ledger/tamper` whenever `SYNTHPROOF_BUDGETS` is set or per-user keys are configured | `tests/test_jobs.py::test_reset_and_tamper_are_refused_while_a_cap_applies` |
| T12b | A caller-supplied sheet crashing the channel report (a non-object `evaluation` answered 500) | Reported as a published channel row | `tests/test_security_review.py::test_a_non_object_evaluation_is_reported_not_a_server_error` |

**Known open advisories (2026-10-16): none.** `npm audit` over every dependency, dev included,
reports 0, and CI fails the build if that changes. Until the same day it reported 7 in tailwind 3's
build-time chain (braces, micromatch, chokidar, fast-glob, postcss-nested, postcss-selector-parser:
ReDoS and CPU exhaustion in the CSS build, reachable only on a developer machine); the tailwind 4
migration removed that chain. The critical ones before it (vitest UI file read, tinypool) were
removed by upgrading vitest to 4.

**What none of this covers**, stated so it is not assumed: there is no TLS termination (put a
reverse proxy in front), no per-key expiry or SSO, and a holder of the signing key can still
rewrite and re-sign the ledger — the chain is tamper-evident, not tamper-proof.

---

## 3. Out-of-Scope Attacks

- **Hardware Side-Channels:** Physical power, electromagnetic, or CPU cache timing side-channels during execution.
- **Upstream Data Corruption:** Adversarial poisoning of raw database extracts before ingestion by SynthProof.
