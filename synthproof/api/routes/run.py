"""The release pipeline, streamed to the console over SSE.

This endpoint drives `frontier.experiment.run_cell` through its `on_stage` callback rather
than reimplementing the pipeline. That is deliberate and load-bearing: three parallel
pipelines have already drifted apart in this repository, and a fourth living in the web layer
would be the worst of them, because it is the one a demonstration runs on.

The `descriptions` block below travels with the pipeline because it is the pipeline's
vocabulary -- what each mechanism is, and what the auditor can and cannot see. The audit
ceiling in particular is not decoration: an `eps_audited` of 0 reported without the maximum
the instrument could have certified reads as "no leakage" when it means "below resolution".

JOBS (F1, 2026-11). The release runs as a job (`synthproof/api/jobs.py`): it is charged to the
ledger when it is submitted, before any row is read, and runs on a daemon worker, not in this
request. This route keeps its contract for existing clients -- one SSE stream of start, stage,
then done or error -- by relaying the job's events. A client that disconnects no longer stops
anything or skips the charge; the start frame names the job and its token so it can reconnect
through `/api/jobs/{id}/events`.

TWO FITS, ONE CHARGE OF BOTH (F1 review, 2026-11). `run_cell` fits the mechanism twice on the
same rows -- the audited fit and the clean utility fit -- and this frame publishes outputs of
both, so the release spends both. The ledger is charged for both at submission (api/jobs.py)
and the signed sheet's `total_proved_eps` is the composition of every charge of both fits
(`_composed_spends`), recomputable by RB5 from its `mechanism_events`.
`measurements.proved_eps` is that same release epsilon; `measurements.audited_fit_proved_eps` is
the AUDITED fit's own epsilon: the one the audit's ceiling and
audited epsilon are read against.

WHO GETS THE DIAGNOSTICS (F1 review). The real cloud, the real histograms and their edges, the
real correlations, the attack row counts and the seed go only to a caller that holds the table
(`ReleasePlan.diagnostics`, `AppContext.holds_table`). Anyone else gets the synthetic side
projected in a frame fitted on the synthetic table alone.
"""

from typing import Iterator, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from synthproof.accounting.accountant import Accountant
from synthproof.accounting.differential import cross_check_spends
from synthproof.accounting.differential import enforce as enforce_accountant_agreement
from synthproof.api import projection, schemas, state
from synthproof.api.context import (
    ANONYMOUS,
    AppContext,
    get_context,
    get_owner,
    quota_key,
    require_api_key,
)
from synthproof.api.descriptions import (  # noqa: F401  (audit_ceiling re-exported for tests)
    MECHANISM_INFO,
    NOT_IMPLEMENTED_ATTACKS,
    _audit_payload,
    audit_ceiling,
)
from synthproof.api.jobs import (
    DIAGNOSTICS_WITHHELD,
    ReleaseConfigError,
    ReleasePlan,
    arelay,
    relay,
)
from synthproof.api.security import limit_key
from synthproof.api.sse import _finite, _json_default, _sse  # noqa: F401  (re-exported)
from synthproof.audit.channels import cached_evidence, channel_report
from synthproof.audit.mechanism_audit import mechanism_audit_for
from synthproof.frontier.certificate import EVALUATION_PRIVACY
from synthproof.frontier.sheet import mechanism_events_from_spends

router = APIRouter()

# --------------------------------------------------------------------------- models


class RunRequest(BaseModel):
    dataset: str = Field("toy", description="'toy', 'adult', or an upload id.")
    mechanism: str = Field("pairwise")
    target_eps: float = Field(1.0, gt=0, le=64)
    delta: float = Field(1e-5, gt=0, lt=1)
    seed: Optional[int] = Field(
        None,
        description="Noise seed. Leave it out and a secret one is drawn: anyone who can guess "
        "the seed can replay the release and test whether a record was in the input.",
    )
    num_canaries: int = Field(60, ge=1, le=500)
    rows: int = Field(
        2000,
        ge=100,
        le=50_000,
        description="Rows to release, declared in advance, and the subsample size.",
    )
    target: Optional[str] = Field(
        None,
        description="Categorical column the utility evaluation predicts. Omitted: `income` if "
        "present, else the table's last categorical column.",
    )


# --------------------------------------------------------------------------- run (SSE)


SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
    "Connection": "keep-alive",
}


def _start_payload(plan: ReleasePlan, ds, corr_cols, job_id: str) -> dict:
    """The start event: the table as the release sees it, and the job it runs as.

    It carries the seed and the table's exact size only for a caller that holds the table
    (PUBLIC_RELEASE_BOUNDARY D2, D5): job events are readable only by their owner holding the
    job token, and that owner is not always the holder. Emitted after the charge.
    """
    req = plan.req
    dataset = state._describe(ds)
    seed: Optional[int] = req.seed
    if not plan.diagnostics:
        # The exact row count is private whenever the table is smaller than `rows` (D2), and an
        # inferred schema's bounds are the real column extremes.
        dataset = {**dataset, "rows": None}
        if plan.domain_source != "declared":
            dataset["bounds"] = {}
        seed = None
    start = schemas.StartFrame.model_validate(
        {
            "dataset": dataset,
            "mechanism": req.mechanism,
            "mechanism_label": MECHANISM_INFO.get(req.mechanism, {}).get("label", req.mechanism),
            "target_eps": req.target_eps,
            "delta": req.delta,
            "seed": seed,
            "target_col": plan.target_col,
            "correlation_cols": corr_cols,
            "job_id": job_id,
        }
    )
    out = start.model_dump()
    # The token is never stored: /api/run adds it to its creator's stream (api/jobs.py).
    out.pop("job_token", None)
    return out


def _composed_spends(spends, delta: float) -> list:
    """Every charge in `spends`, re-charged in order to ONE accountant at `delta`.

    The console's two fits each have their own accountant, whose cumulative `computed_eps` is
    that fit's alone. Re-charging every mechanism to one accountant gives the release's joint
    RDP composition, charge by charge, which is what the sheet signs and what the second
    accountant (`cross_check_spends`, which reads the last cumulative value) is compared with.
    RB5 recomposes the same mechanisms from the signed event list and gets the same epsilon.
    For one fit this reproduces that fit's own spends exactly.
    """
    acct = Accountant(budget_eps=float("inf"), budget_delta=delta)
    for sp in spends:
        acct.charge(sp.mechanism, run_id=getattr(sp, "run_id", None))
    return acct.spends


def _signed_sheet(
    ctx: AppContext,
    req: RunRequest,
    ds,
    target_col,
    payload,
    audit,
    mia,
    measurements,
    spends,
    *,
    domain_source: str,
    ledger_hash: str,
    domain_delta: Optional[float] = None,
    fits: int = 1,
) -> dict:
    """The Privacy Data Sheet for this release, signed with the ledger key.

    Signing used to sit in `try: ... except Exception: pass`, so a signing failure returned an
    unsigned sheet with nothing said (found 2026-10-16). A failure now propagates and the console
    gets an error frame instead of a sheet that silently lacks the signature it is meant to carry.
    """
    from synthproof.ledger.signing import canonical_sheet_payload, public_key_hex

    # The same two fields the CLI engine signs (frontier/certificate.py). Without them a console
    # release failed its own boundary check RB5: nobody could recompose its epsilon, and no second
    # accountant had looked at it. An under-report refuses the release here, as it does there.
    #
    # When a thresholded category histogram ran, `domain_delta` of the release delta paid for its
    # failure probability and the accountant composed at the rest (calibration.split_delta). The
    # second accountant must compose at that same delta: at the full delta it reported a
    # misleading 'conservative' for every DP-estimated release, and an under-report smaller than
    # that gap would not have reached the margin. Both deltas are signed so RB5 can do the same.
    #
    # `spends` holds the charges of EVERY fit the release ran (`fits` of them, each composed at
    # `accountant_delta`). Each fit's thresholded histogram fails with its own `domain_delta`,
    # so the release's delta is accountant_delta + fits x domain_delta, and that is what is
    # signed as `delta` and `domain_delta`. With one fit both are what they always were.
    #
    # THE REQUEST COVERS THE RELEASE (2026-11-12). Each fit is budgeted at target_eps / fits and
    # delta / fits (api/jobs.py), so the release's delta is the requested delta: the composition
    # is converted at what is left of it after every fit's threshold share.
    release_domain_delta = fits * domain_delta if domain_delta is not None else None
    accountant_delta = req.delta - (release_domain_delta or 0.0)
    release_delta = req.delta
    spends = _composed_spends(spends, accountant_delta)
    agreement = enforce_accountant_agreement(cross_check_spends(spends, accountant_delta))

    sheet_dict = {
        # RB6: how the column bounds / category domains were obtained. Demo datasets and
        # uploads infer them from the data (a leak the boundary auditor must flag); the
        # built-in declared-schema datasets do not. Never a marketing string.
        # Resolved when the table was loaded (`_run_stream`), never looked up again here: an
        # upload evicted while the run was in progress would otherwise read as something else.
        "domain_source": domain_source,
        "contribution_bound": 1,
        # The trust assumption every epsilon here rests on: this service reads the table.
        "deployment_model": "central",
        "unit_of_privacy": "add/remove-one-record",
        # No fingerprint: this console holds no curator key, and a table name is not one.
        "input_fingerprint": None,
        "dataset_name": ds.name,
        "num_rows": req.rows,
        "release_rows_source": "declared",
        "release_rows_eps": 0.0,
        "mechanism": req.mechanism,
        "mechanism_available": True,
        "delta": release_delta,
        # The delta the epsilon was composed at, and the share the category threshold used
        # (None when no thresholded histogram ran, so accountant_delta == delta).
        "accountant_delta": accountant_delta,
        "domain_delta": release_domain_delta,
        "seed": None,  # withheld: it replays every noise draw (D5)
        "target_column": target_col,
        # Every fit composed: the release's epsilon, not one fit's (module docstring).
        "total_proved_eps": float(spends[-1].computed_eps) if spends else 0.0,
        "total_audited_eps": float(audit.audited_eps),
        "audit_ceiling": _audit_payload(audit, req.num_canaries).get("ceiling", 0.0),
        "audit_estimator": "one_run",
        "audit_budget": req.num_canaries,
        "audit_alpha": 0.05,
        # The entry this release was charged to, at submission (api/jobs.py).
        "ledger_hash": ledger_hash,
        "frontier_curve": [],
        "evaluation": {
            "tstr_f1": measurements.get("tstr_f1", 0.0),
            "trtr_f1": measurements.get("trtr_f1", 0.0),
            "mia_auc": mia.auc,
            "correlation_error": measurements.get("correlation_error", 0.0),
        },
        "evaluation_privacy": EVALUATION_PRIVACY,
        "attacks_run": ["canary_audit", "distance_mia"],
        "attacks_not_implemented": NOT_IMPLEMENTED_ATTACKS,
        "mechanism_audit": mechanism_audit_for(req.mechanism),
        "accountant_agreement": agreement.to_dict(),
        "mechanism_events": mechanism_events_from_spends(spends),
    }
    # Signed as it is sent: a measurement that does not apply (e.g. correlation_error with one
    # numeric column) was NaN here, signed as NaN, and sent as null (api/sse.py), so the sheet
    # the requester received never verified (found 2026-11-06 building release history).
    sheet_dict = _finite(sheet_dict)
    sheet_dict["signature"] = ctx.ledger._private_key.sign(
        canonical_sheet_payload(sheet_dict)
    ).hex()
    sheet_dict["public_key"] = public_key_hex(ctx.ledger._public_key)
    return sheet_dict


def _ledger_frame(ctx: AppContext, entry) -> dict:
    durable = ctx.ledger_durable
    return {
        "entry_id": entry.entry_id,
        "prev_hash": entry.prev_hash,
        "hash": entry.compute_hash(),
        "signature": entry.signature,
        "head": ctx.ledger.get_latest_hash(),
        "verified": ctx.ledger.verify(),
        # Whether the signature can be verified after this process ends.
        "signed": durable,
        # What the entry records: release_budget_cap(target_eps) for the whole release, charged at
        # submission (api/jobs.py).
        "eps_charged": getattr(entry, "eps_spent", None),
        "charged_at": "start",
        "signature_note": (
            "Entries are Ed25519-signed with the key in SYNTHPROOF_KEY_DIR, which persists with "
            "the ledger, so the chain and its head verify across restarts."
            if durable
            else "Entries are Ed25519-signed, but this service is running with an IN-MEMORY "
            "ledger whose key exists only for this process, so the signatures are unverifiable "
            "after a restart: a demo surface, not a durable record. Set SYNTHPROOF_LEDGER_DB and "
            "SYNTHPROOF_KEY_DIR for a durable one; the CLI path (`synthproof keygen`, "
            "`run --sign`, `verify`) also persists its key."
        ),
    }


def _attacks_run(payload: dict) -> list:
    """What actually RAN, derived from the artefacts this run produced -- the rule the certificate
    follows. Under-reporting a capability is the same defect as over-reporting one."""
    return ["canary_audit"] + [
        label
        for key, label in (
            ("_mia", "distance_mia"),
            ("_domias", "domias"),
            ("_singling_out", "exact_match_risk"),
            ("_linkability", "linkability"),
            ("_attr_inference", "attribute_inference"),
        )
        if payload.get(key) is not None
    ]


def _done_frame(ctx: AppContext, plan: ReleasePlan, ds, payload: dict, entry) -> tuple:
    """Final frame: measurements, projected clouds, the ledger entry, and the signed sheet.

    Returns (frame, synthetic table). It appends NOTHING to the ledger: the release was charged
    when it was submitted (`entry`), and the sheet names that entry's hash. It raises rather
    than return a frame whose signed (epsilon, delta) is larger than that charge.

    For a caller that does not hold the table (`plan.diagnostics` False) nothing in the frame is
    computed from the real records outside epsilon: the cloud, histograms and correlations are
    the synthetic table's alone, in a frame fitted on it, and the attack row counts are null.
    """
    req = plan.req
    target_col = plan.target_col
    attacks_run = _attacks_run(payload)
    synth = payload.pop("_synth")
    fit_df = payload.pop("_fit_df")
    payload.pop("_holdout_df", None)
    canaries = payload.pop("_canaries")
    spends = payload.pop("_spends")
    util_spends = payload.pop("_util_spends", None) or []
    fits = int(payload.pop("_fits", 1))
    audit = payload.pop("_audit")
    mia = payload.pop("_mia")
    payload.pop("_profile", None)
    domain_delta = payload.pop("_domain_delta", None)

    diagnostics = plan.diagnostics
    hist_cols, corr_cols = ds.numerical_cols[:4], ds.numerical_cols[:5]
    if diagnostics:
        cloud = projection.project(
            fit_df, synth, ds.numerical_cols, canary_df=canaries.members, seed=plan.seed32
        )
        histograms = projection.marginal_histograms(fit_df, synth, hist_cols)
        correlations = projection.correlation_matrices(fit_df, synth, corr_cols)
    else:
        # Canaries sit at the edges of the schema's bounds: public only for a declared schema.
        canary_df = canaries.members if plan.domain_source == "declared" else None
        cloud = projection.project(
            synth, synth, ds.numerical_cols, canary_df=canary_df, seed=plan.seed32
        )
        cloud.real = []
        histograms = {
            col: {**h, "real": [], "real_out_of_range": None}
            for col, h in projection.marginal_histograms(synth, synth, hist_cols).items()
        }
        correlations = projection.correlation_matrices(synth, synth, corr_cols)
        if correlations is not None:
            correlations["real"] = None
    measurements = {k: v for k, v in payload.items() if not k.startswith("_")}
    sheet = _signed_sheet(
        ctx,
        req,
        ds,
        target_col,
        payload,
        audit,
        mia,
        measurements,
        list(spends) + list(util_spends),
        domain_source=plan.domain_source,
        ledger_hash=entry.compute_hash(),
        domain_delta=domain_delta,
        fits=fits,
    )
    # One number for "proved epsilon" everywhere a reader looks: the release's, as signed. The
    # audited fit's own epsilon, which the audit is read against, keeps its own name.
    measurements["audited_fit_proved_eps"] = measurements.get("proved_eps")
    measurements["proved_eps"] = sheet["total_proved_eps"]
    # The per-charge breakdown the console shows must reconcile with that headline: every
    # charge of every fit, composed as the sheet composes them (its last cumulative value is
    # the release epsilon). The audited fit's own list stopped at half of it.
    spends = _composed_spends(list(spends) + list(util_spends), sheet["accountant_delta"])
    charged_eps = float(getattr(entry, "eps_spent", 0.0))
    charged_delta = float(getattr(entry, "delta", 0.0))
    if sheet["total_proved_eps"] > charged_eps * (1 + 1e-9) or sheet["delta"] > charged_delta * (
        1 + 1e-9
    ):
        raise RuntimeError(
            "The release proves more than was charged to the ledger at submission; it is not sent."
        )
    frame = {
        "measurements": measurements,
        "sheet": sheet,
        "sample_records": synth.head(100).to_dict(orient="records"),
        # Utility and structure are scored against the fit split, not the full table. Stated in
        # the payload so the console cannot present `correlation_error` as a clean fidelity
        # measurement without also showing how contaminated the fit was.
        "evaluation": {
            "reference": measurements.get("reference", "unknown"),
            "canary_fraction": measurements.get("canary_fraction"),
            "caveat": (
                "Scored against the fit split. The generator was fitted on that split "
                "plus planted canaries, so a high canary fraction biases these numbers."
            ),
        },
        "audit": _audit_payload(audit, req.num_canaries),
        "attack": {
            "name": "Distance MIA baseline",
            "auc": mia.auc,
            "advantage": mia.advantage,
            "attack_accuracy": mia.attack_accuracy,
            "tpr_at_1pct_fpr": mia.tpr_at_1pct_fpr,
            # Counts of real rows: the holder's only.
            "num_train": mia.num_train if diagnostics else None,
            "num_test": mia.num_test if diagnostics else None,
            "note": "Nearest-neighbour baseline. This is NOT LiRA.",
        },
        "attacks_run": attacks_run,
        "attacks_not_implemented": NOT_IMPLEMENTED_ATTACKS,
        "cloud": {
            "axes": cloud.axes,
            "method": cloud.method,
            "explained_variance": cloud.explained_variance,
            "real": cloud.real,
            "synthetic": cloud.synthetic,
            "canaries": cloud.canaries,
        },
        "histograms": histograms,
        "correlations": correlations,
        "spends": [
            {
                "run_id": s.run_id,
                "mechanism": s.mechanism.name,
                "noise_scale": s.mechanism.noise_scale,
                "sensitivity": s.mechanism.sensitivity,
                "steps": s.mechanism.steps,
                "marginal_eps": s.marginal_eps,
                "computed_eps": s.computed_eps,
            }
            for s in spends
        ],
        # Every channel the sheet publishes, the boundary check's verdict on it, and the audited
        # epsilon the channel audits measured for that kind of channel (results/CHANNEL_AUDIT.md).
        "channels": [r.to_dict() for r in channel_report(sheet, cached_evidence())],
        "ledger": _ledger_frame(ctx, entry),
        "diagnostics_withheld": None if diagnostics else DIAGNOSTICS_WITHHELD,
    }
    return frame, synth


def _refusal(exc: HTTPException) -> dict:
    detail = exc.detail
    message = detail.get("message", str(detail)) if isinstance(detail, dict) else str(detail)
    return {"message": message, "type": f"HTTP{exc.status_code}"}


def _run_stream(
    req: RunRequest, actor: str = ANONYMOUS, ctx: Optional[AppContext] = None
) -> Iterator[str]:
    """Submits the release as a job and relays its events, blocking (for in-process callers).

    The job is charged inside `submit`, before its first event exists. A configuration error is
    the single error frame it always was; a refusal (cap, capacity, ledger) is an error frame
    here and an HTTP status on the route. The owner is the actor: no session in-process.
    """
    ctx = ctx if ctx is not None else state.default_context()
    try:
        job, token = ctx.jobs.submit(ctx, actor, actor, req)
    except ReleaseConfigError as exc:
        yield _sse("error", exc.detail())
        return
    except HTTPException as exc:
        yield _sse("error", _refusal(exc))
        return
    yield from relay(ctx.jobs, job, legacy=True, token=token)


@router.post("/api/run")
def run(
    req: RunRequest,
    request: Request,
    actor: str = Depends(require_api_key),
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """Runs one release and streams every stage as server-sent events.

    The release is submitted as a job (`/api/jobs`) and charged to the ledger BEFORE anything
    runs, so these refusals come back as plain HTTP statuses, not a stream: 429 over the rate
    limit or the instance's job capacity, 403 when the release would take the caller past its
    epsilon cap, 503 when the ledger cannot be charged. A configuration error is a single SSE
    `error` frame. The stream then relays the job's events (no `id:` lines; a cancellation is
    an `error` frame). On disconnect the job keeps running and its charge stays; the start
    frame's `job_id` and `job_token` let the client reconnect through /api/jobs.
    """
    ctx.rate_limiter.check(limit_key(request, actor))
    try:
        job, token = ctx.jobs.submit(
            ctx,
            actor,
            owner,
            req,
            quota=quota_key(actor, request.client.host if request.client else None),
        )
    except ReleaseConfigError as exc:
        return StreamingResponse(
            iter([_sse("error", exc.detail())]), media_type="text/event-stream", headers=SSE_HEADERS
        )
    return StreamingResponse(
        arelay(ctx.jobs, job, legacy=True, token=token, is_disconnected=request.is_disconnected),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )
