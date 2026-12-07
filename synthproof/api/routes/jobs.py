"""The job API: create a release, read its status, replay its events, cancel it.

A job is a release charged to the ledger when it is submitted and run on a daemon worker
(`synthproof/api/jobs.py`). Every endpoint authenticates (`require_api_key`) and takes the
optional `X-SynthProof-Session` header, which scopes the owner on an unauthenticated or
shared-key service (`context.request_owner`). Status, events and cancel also need the job's
capability token in `X-Job-Token` -- never in the URL -- and every way of not being allowed to
see a job (missing, expired, another owner's, wrong or missing token, malformed id) is the same
404, so a probe learns nothing.
"""

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from synthproof.api import schemas
from synthproof.api.context import (
    AppContext,
    get_context,
    get_owner,
    is_bare_shared,
    quota_key,
    require_api_key,
)
from synthproof.api.jobs import (
    MAX_EVENT_INDEX,
    JobFinished,
    JobNotFound,
    ReleaseConfigError,
    arelay,
)
from synthproof.api.routes.run import SSE_HEADERS, RunRequest
from synthproof.api.security import limit_key

router = APIRouter()

NOT_FOUND = (
    "No such job here, or it is not yours. Status, events and cancel need the owner that "
    "created the job and its X-Job-Token header."
)
SHARED_NOTE = (
    "Jobs are not listed for a caller without a session on an unauthenticated or shared-key "
    "service: every such caller is the same principal. Send X-SynthProof-Session (the console "
    "does), or use the job id and token returned when the job was created."
)


def _job(ctx: AppContext, owner: str, job_id: str, token: Optional[str]):
    try:
        return ctx.jobs.get(owner, job_id, token)
    except JobNotFound:
        raise HTTPException(404, NOT_FOUND) from None


@router.post(
    "/api/jobs",
    status_code=202,
    response_model=schemas.JobCreated,
    responses={
        400: {
            "description": "A configuration error, a malformed header, a seed chosen by a "
            "caller that does not hold the table, or an Idempotency-Key without a session on "
            "an unauthenticated or shared-key service."
        },
        403: {"description": "The release would take the caller past its epsilon cap."},
        404: {"description": "Unknown dataset (or another owner's upload)."},
        422: {"description": "An Idempotency-Key reused with a different request."},
        429: {"description": "Rate limit or job capacity; nothing was charged."},
        503: {"description": "The ledger cannot be charged, or the instance is full."},
    },
)
def create_job(
    req: RunRequest,
    request: Request,
    response: Response,
    actor: str = Depends(require_api_key),
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
    idempotency_key: Optional[str] = Header(default=None),
):
    """Submits a release. It is charged to the ledger now, before any row is read.

    The charge is `release_budget_cap(target_eps)` in epsilon and `delta` in delta: the
    requested budget covers the whole release. It fits twice on the same rows (the audited
    fit and the clean utility fit), each at half the request, and publishes both, so the
    charge is their basic composition, an upper bound on the epsilon its sheet proves. It is
    never refunded -- not on cancel, disconnect or failure. `job_token` is returned only
    here; status, events and cancel need it in `X-Job-Token`. A retry with the same
    `Idempotency-Key` (per owner) and the same body returns the same job and charges once;
    the same key with a different body is a 422. A caller that does not hold the table gets the
    release without its operator diagnostics, and may not choose the seed (docs/API.md).
    """
    ctx.rate_limiter.check(limit_key(request, actor))
    try:
        job, token = ctx.jobs.submit(
            ctx,
            actor,
            owner,
            req,
            idempotency_key,
            quota=quota_key(actor, request.client.host if request.client else None),
        )
    except ReleaseConfigError as exc:
        if exc.status in (404, 422):
            raise HTTPException(exc.status, exc.message) from None
        raise HTTPException(exc.status, exc.detail()) from None
    response.headers["Location"] = f"/api/jobs/{job.job_id}"
    return {**ctx.jobs.status(job), "job_token": token}


@router.get("/api/jobs", response_model=schemas.JobList)
def list_jobs(
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """The caller's own jobs, newest first, at most 50. Lists nothing for a bare shared
    principal (no session on an unauthenticated or shared-key service)."""
    if is_bare_shared(owner):
        return {"jobs": [], "note": SHARED_NOTE}
    return {"jobs": [ctx.jobs.status(j) for j in ctx.jobs.list(owner)], "note": None}


@router.get("/api/jobs/{job_id}", response_model=schemas.JobStatus)
def job_status(
    job_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
    x_job_token: Optional[str] = Header(default=None),
):
    """A job's status, including what it was charged. 404 unless it is yours and the token
    matches."""
    return ctx.jobs.status(_job(ctx, owner, job_id, x_job_token))


@router.get("/api/jobs/{job_id}/events")
def job_events(
    job_id: str,
    request: Request,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
    from_: Optional[int] = Query(default=None, alias="from"),
    last_event_id: Optional[str] = Header(default=None),
    x_job_token: Optional[str] = Header(default=None),
):
    """Replays a job's events from index `from` (or after `Last-Event-ID`), then follows it live.

    `event: <name>`, `id: <index>`, `data: <json>` per frame; a `: keep-alive` comment every 15 s;
    the stream ends after the terminal event (`done`, `error` or `cancelled`). Replay reads the
    stored events only: nothing is re-run and nothing is charged again. Not compressed, so each
    frame arrives when it is produced.
    """
    if from_ is not None:
        start = from_
    elif last_event_id is not None and last_event_id.strip():
        try:
            start = int(last_event_id.strip()) + 1
        except ValueError:
            raise HTTPException(400, "Last-Event-ID must be an event index.") from None
    else:
        start = 0
    if start < 0 or start > MAX_EVENT_INDEX:
        raise HTTPException(400, f"The event index must be between 0 and {MAX_EVENT_INDEX}.")
    job = _job(ctx, owner, job_id, x_job_token)
    return StreamingResponse(
        arelay(ctx.jobs, job, start, legacy=False, is_disconnected=request.is_disconnected),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


@router.post("/api/jobs/{job_id}/cancel", status_code=202, response_model=schemas.JobStatus)
def cancel_job(
    job_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
    x_job_token: Optional[str] = Header(default=None),
):
    """Requests cancellation. A queued job stops at once, a running one at its next stage
    boundary. The epsilon charged at submission stays spent. 409 when it has already ended."""
    try:
        job = ctx.jobs.cancel(owner, job_id, x_job_token)
    except JobNotFound:
        raise HTTPException(404, NOT_FOUND) from None
    except JobFinished:
        raise HTTPException(409, "This job has already ended; its charge stays.") from None
    return ctx.jobs.status(job)
