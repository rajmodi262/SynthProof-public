"""Long releases as jobs: charged before any row is read, run on a bounded worker pool.

WHY (F1, tracker E06, 2026-11). `POST /api/run` used to check the caller's cap, then stream, and
charge the ledger only in the very last frame. Every stage frame before it -- the split sizes,
the fit, the utility F1 -- came from the private table. Three defects followed:

* D-ABORT. A client that disconnected after the first frames stopped the stream's generator, so
  the charge never ran: data-derived frames had been delivered and nothing was recorded. With a
  per-principal cap that was a way round the cap.
* D-RACE. The cap check summed recorded spends without reserving anything, so concurrent
  requests from one principal could each pass it and together exceed it.
* The run lived in the request: a page refresh lost it.

THE INVARIANT. No frame derived from the private data reaches any client unless the release's
spend is already in the ledger, and check-and-charge is atomic. `JobRegistry.submit` is the ONLY
path that creates a running release (/api/jobs, /api/run and `_run_stream` all use it):

1. `plan_release` resolves the seed, mechanism, dataset (by owner) and target from the schema.
   It reads no data row, and its failures charge nothing.
2. Under the registry lock: TTL sweep, idempotency lookup, capacity and per-owner limits (429,
   nothing charged), then a Reservation -- never visible to `get` or `list`.
3. `ctx.charge_release` charges `release_budget_cap(target_eps)` in ONE ledger transaction with
   the cap check (`Ledger.append(..., cap=...)`). Refused: the reservation goes, 403/503.
4. The reservation becomes a Job holding its charge. No event exists before this point.
5. The job is queued; a daemon worker runs `run_job`, the only code that reads rows.

HOW THE SPEND IS RECORDED. The exact proved epsilon is known only at the end, so the ledger
records an upper bound at the start. A console release fits the mechanism TWICE on the same rows
-- the audited fit (with canaries) and the clean utility fit -- and its done frame publishes
outputs of both, so by sequential composition it spends both. The requested `target_eps` and
`delta` therefore cover the WHOLE release: each fit is budgeted at `target_eps / RELEASE_FITS`
and `delta / RELEASE_FITS`, and the charge is `release_budget_cap(target_eps)` and `delta`,
their basic composition. The signed sheet proves the RDP composition of every charge of both
fits (api/routes/run.py), which is never larger, and the done frame refuses to ship if it ever
were. So a release never proves, and is never charged, more than was asked for. Until the F1
review (2026-11) each fit got the full budget and the charge was one fit's: about half of what
a release spent; for a few days after it the charge was doubled instead, which made a sheet
exceed its request. Nothing is ever
refunded or settled: cancel, disconnect and failure after the charge -- including a
data-dependent failure such as InsufficientBudgetError -- keep it, because a refund path is
exactly the D-ABORT bypass (a free probe at tiny epsilon).

WHO MAY READ A JOB. Every status, events or cancel call needs BOTH the creating owner
(`context.request_owner`) and the job's capability token in `X-Job-Token`. What the events hold
depends on whether that owner HOLDS THE TABLE (`AppContext.holds_table`): the holder gets the
seed and the operator diagnostics computed from real records (the cloud projection of the fit
split, its histograms and correlations, attack internals, exact row counts, exception text);
anyone else gets the release without them, and may not choose the seed (`_public_stage`,
routes/run.py `_done_frame`). None of that is covered by epsilon, so sending it to a capped
non-holder made its cap bound only the DP part (F1 review).

WORKERS. Light jobs run on `workers` threads; heavy ones (AIM, MST, DP-VAE) on ONE dedicated
thread that takes the heavy semaphore before it takes a job. No worker ever blocks on that
semaphore holding a job, so a heavy fit can never stall a light release, and a cancelled queued
job leaves its queue at once (F1 review).
"""

import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
import weakref
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import (
    Any,
    AsyncIterator,
    Awaitable,
    Callable,
    Deque,
    Dict,
    Iterator,
    List,
    Mapping,
    Optional,
    Set,
    Tuple,
)

from fastapi import HTTPException

from synthproof.api.sse import dumps, sse_frame

JOB_ID_RE = re.compile(r"^job_[0-9a-f]{32}$")
IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
# Terminal event -> terminal status. Exactly one of these ends every job's event list.
TERMINAL_EVENTS = {"done": "done", "error": "failed", "cancelled": "cancelled"}
TERMINAL = frozenset(TERMINAL_EVENTS.values())
# Serialised by one semaphore: each holds a JAX/private-PGM model or a DP-SGD network in memory.
HEAVY_MECHANISMS = frozenset({"aim", "mst", "dpvae"})
MAX_EVENT_INDEX = 100_000
LIST_LIMIT = 50
IDEMPOTENCY_WAIT_S = 35.0
POLL_S = 0.2
KEEPALIVE_S = 15.0


@dataclass(frozen=True)
class JobLimits:
    """Bounds on one instance's jobs. Parsed in build_context; a malformed value stops it."""

    workers: int = 2  # SYNTHPROOF_JOB_WORKERS
    queue: int = 4  # SYNTHPROOF_JOB_QUEUE: non-terminal jobs beyond the running ones
    active_per_owner: int = 2  # SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL
    retain_per_owner: int = 16  # SYNTHPROOF_JOB_RETAIN_PER_PRINCIPAL
    retain_total: int = 64
    ttl_s: float = 1800.0  # SYNTHPROOF_JOB_TTL: how long a FINISHED job stays readable
    max_event_bytes: int = 16 * 1024 * 1024

    @property
    def capacity(self) -> int:
        """Non-terminal jobs this instance holds at once."""
        return self.workers + self.queue

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "JobLimits":
        def positive(name: str, default, kind):
            raw = (env.get(name) or "").strip()
            if not raw:
                return default
            try:
                value = kind(raw)
            except ValueError:
                value = 0
            if not value > 0:
                raise ValueError(f"{name} must be a positive number, got {raw!r}.")
            return value

        return cls(
            workers=positive("SYNTHPROOF_JOB_WORKERS", cls.workers, int),
            queue=positive("SYNTHPROOF_JOB_QUEUE", cls.queue, int),
            active_per_owner=positive(
                "SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL", cls.active_per_owner, int
            ),
            retain_per_owner=positive(
                "SYNTHPROOF_JOB_RETAIN_PER_PRINCIPAL", cls.retain_per_owner, int
            ),
            ttl_s=positive("SYNTHPROOF_JOB_TTL", cls.ttl_s, float),
        )


# What a stage event may carry to a caller that does not hold the table (`_public_stage`): the
# plan, the accounting, the audit (canaries and the DP output only) and the aggregate scores the
# signed sheet publishes under `evaluation_privacy`. Never a row count of the private table, a
# fraction of it, a raw count of matched real records, or an exception text. A stage not listed
# here keeps only its name: new emit sites fail closed.
PUBLIC_STAGE_FIELDS: Dict[str, Tuple[str, ...]] = {
    "split": (),
    "budget": ("total_eps", "profile_eps", "synthesis_eps", "delta"),
    "canaries": ("auditor", "planted", "total_canaries"),
    "profile": (
        "eps_spent",
        "eps_remaining",
        "suppressed_categories",
        "public_ranges",
        "domain_delta",
        "dp_columns",
    ),
    "fit": ("eps_spent", "eps_remaining", "charges"),
    "generate": ("rows",),
    "audit": (
        "audited_eps",
        "ceiling",
        "accuracy",
        "guesses",
        "saturated",
        "p_value",
        "tpr",
        "fpr",
    ),
    "utility_fit": ("source", "eps_spent"),
    "utility": ("tstr_f1", "trtr_f1"),
    "attack": ("auc", "advantage", "tpr_at_1pct_fpr", "not_applicable"),
    "attack_domias": ("auc", "tpr_at_1pct_fpr", "not_applicable"),
    "attack_singling_out": ("risk",),
    "attack_linkability": ("rate", "excess_over_baseline", "not_applicable"),
    "attack_attribute_inference": ("accuracy", "leakage_vs_conditional"),
}
WITHHELD_REASON = "the reason is withheld: it can describe the table"
DIAGNOSTICS_WITHHELD = (
    "Operator diagnostics withheld: this caller does not hold the table, so nothing computed "
    "from its real records outside epsilon is sent -- no real cloud, real histograms or their "
    "edges, real correlations, attack row counts, exact row counts or exception text, and no "
    "seed. The synthetic side, the audit and the aggregate scores the signed sheet publishes "
    "(not covered by epsilon, as its evaluation_privacy field says) are sent."
)


def _public_stage(name: str, payload: dict) -> dict:
    """A stage payload as a caller that does not hold the table may see it."""
    allowed = PUBLIC_STAGE_FIELDS.get(name, ())
    out = {k: v for k, v in payload.items() if k in allowed}
    if out.get("not_applicable"):
        out["not_applicable"] = WITHHELD_REASON
    return out


def _error_payload(exc: BaseException, diagnostics: bool, prefix: str = "") -> dict:
    """An error event. Its text can quote a cell, so only the table's holder gets it."""
    if diagnostics:
        return {"message": f"{prefix}{exc}", "type": type(exc).__name__}
    return {
        "message": f"{prefix or 'The release failed. '}The error text is withheld: it can quote "
        "the table, and this caller does not hold it.",
        "type": type(exc).__name__,
    }


class ReleaseConfigError(Exception):
    """A request that cannot run as configured. Found before anything is charged."""

    def __init__(self, message: str, *, status: int = 400, available: Optional[list] = None):
        super().__init__(message)
        self.message, self.status, self.available = message, status, available

    def detail(self) -> dict:
        out: Dict[str, Any] = {"message": self.message}
        if self.available is not None:
            out["available"] = self.available
        return out


class JobCancelled(BaseException):
    """Raised by the stage callback when cancel was requested: cooperative, between stages.

    A BaseException so that no `except Exception` inside the pipeline swallows it."""


class EventsTooLarge(Exception):
    """A job's stored events would pass `max_event_bytes`."""


class JobNotFound(KeyError):
    """Missing, expired, malformed id, another owner's, or a wrong or missing token: one 404."""


class JobFinished(Exception):
    """Cancel on a job already in a terminal state (409)."""


@dataclass
class ReleasePlan:
    """Everything a release needs, resolved without reading a data row."""

    req: Any  # routes.run.RunRequest, with its seed resolved
    seed32: int
    source: Any  # the registered TabularDataset, or None for the toy table (made from the seed)
    dataset_id: str
    target_col: str
    domain_source: str
    run_id: str
    eps_charge: float
    # Basic composition of the release's fits, each at `req.delta` (module docstring).
    delta_charge: float = 0.0
    # Whether the owner holds the table (`AppContext.holds_table`): the seed and the operator
    # diagnostics go to it only then.
    diagnostics: bool = True
    # sha256 of the request as the caller sent it (seed included only when supplied), so an
    # idempotent retry with a different body is refused rather than answered with this job.
    request_digest: str = ""


def request_digest(req) -> str:
    """The digest an Idempotency-Key is bound to: the canonical request, before any seed is
    drawn for it."""
    canonical = json.dumps(req.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def plan_release(ctx, owner: str, req, actor: Optional[str] = None) -> ReleasePlan:
    """Step 1 of submit. Raises ReleaseConfigError; charges nothing; reads no row.

    The checks and their order are those of the old `_prepare`: the mechanism, the dataset (by
    owner: another owner's upload is unknown), the target column (from the schema). `actor` is
    the principal (the owner when omitted, as in-process).
    """
    from synthproof.data.dataset import TabularDataset
    from synthproof.frontier.experiment import (
        MECHANISMS,
        default_target,
        release_budget_cap,
    )

    actor = owner if actor is None else actor
    digest = request_digest(req)
    if req.mechanism not in MECHANISMS:
        raise ReleaseConfigError(
            f"Mechanism {req.mechanism!r} is not available in this environment.",
            available=sorted(MECHANISMS),
        )
    # Resolved before anything runs and carried to the sheet: upload ids are never reused, so
    # this is that upload's value even if it is evicted while the release runs (finding 8).
    domain_source = ctx.domain_source_for(req.dataset, owner)
    try:
        source = ctx.resolve_dataset(req.dataset, owner)
    except HTTPException as exc:
        raise ReleaseConfigError(str(exc.detail), status=exc.status_code) from None
    # The toy table's schema is fixed; a 10-row instance says which columns are categorical.
    schema_ds = source if source is not None else TabularDataset.create_synthetic_toy(10, seed=0)
    try:
        target_col = default_target(schema_ds, req.target)
    except ValueError as exc:
        raise ReleaseConfigError(str(exc)) from None
    if target_col is None:
        raise ReleaseConfigError(
            "This table has no categorical column to predict, "
            "so downstream utility cannot be evaluated."
        )
    diagnostics = ctx.holds_table(actor, owner, req.dataset)
    if req.seed is not None and not diagnostics:
        # The seed replays every noise draw: with it, an adversary who knows all but one record
        # -- the adversary differential privacy is defined against -- replays both neighbouring
        # tables and reads off which one was used. Only the table's holder may choose it.
        raise ReleaseConfigError(
            "Only the holder of this table may choose the seed: it replays every noise draw. "
            "Leave `seed` out and a secret one is drawn."
        )
    if req.seed is None:
        # Drawn here and never written to the sheet or the ledger (PUBLIC_RELEASE_BOUNDARY D5).
        # It reaches the start event only for the table's holder (`diagnostics`).
        req = req.model_copy(update={"seed": secrets.randbits(63)})
    # pandas and the projection need a 32-bit seed. Neither draws DP noise.
    seed32 = req.seed % (2**32)
    return ReleasePlan(
        req=req,
        seed32=seed32,
        source=source,
        dataset_id=schema_ds.name,
        target_col=target_col,
        domain_source=domain_source,
        # No seed and no job id (D5; the job links to its entry by JobStatus.charge.entry_id).
        # '_dpdomain' marks a release whose domain is estimated, and charged, inside it.
        run_id=f"{req.mechanism}_eps{req.target_eps}"
        + ("_dpdomain" if domain_source == "dp-estimated" else ""),
        # The request covers the WHOLE release: each of its RELEASE_FITS fits is budgeted at
        # target_eps / RELEASE_FITS (see `_run_release`), so their basic composition is this.
        eps_charge=release_budget_cap(req.target_eps),
        delta_charge=req.delta,
        diagnostics=diagnostics,
        request_digest=digest,
    )


@dataclass(eq=False)
class Reservation:
    """A slot taken while the charge runs. Never visible to get or list."""

    job_id: str
    owner: str
    quota: str = ""
    request_digest: str = ""
    event: threading.Event = field(default_factory=threading.Event)


@dataclass(eq=False)
class Job:
    job_id: str
    owner: str
    actor: str
    token_digest: bytes  # sha256 of the capability token; the token itself is never stored
    plan: Optional[ReleasePlan]  # dropped at the terminal state, with its table references
    charge: Any  # the LedgerEntry charged at submission
    mechanism: str
    dataset: str
    target_eps: float
    max_event_bytes: int
    # The caller's quota bucket (`context.quota_key`), which a rotated session cannot change.
    quota: str = ""
    request_digest: str = ""
    heavy: bool = False
    status: str = "queued"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None
    events: List[Tuple[str, str]] = field(default_factory=list)  # (name, serialised JSON)
    nbytes: int = 0
    last_stage: Optional[str] = None
    cancel: threading.Event = field(default_factory=threading.Event)
    cond: threading.Condition = field(default_factory=threading.Condition)
    release_id: Optional[str] = None

    @property
    def terminal(self) -> bool:
        return self.status in TERMINAL


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat()


def _digest(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


def _append_event(job: Job, name: str, payload: dict) -> bool:
    """Stores one event, serialised once. The only writer of `job.events`.

    Nothing is appended after the terminal event. A terminal event also moves the status and
    drops the plan (its table references).
    """
    body = dumps(payload)
    with job.cond:
        if job.terminal:
            return False
        if name not in ("error", "cancelled") and job.nbytes + len(body) > job.max_event_bytes:
            raise EventsTooLarge(
                f"This release's events passed {job.max_event_bytes // (1024 * 1024)} MB."
            )
        job.events.append((name, body))
        job.nbytes += len(body)
        job.updated_at = time.time()
        if name == "stage":
            job.last_stage = payload.get("stage")
        if name in TERMINAL_EVENTS:
            job.status = TERMINAL_EVENTS[name]
            job.finished_at = job.updated_at
            job.plan = None
        job.cond.notify_all()
    return True


def _cancelled_payload(job: Job) -> dict:
    eps = float(job.charge.eps_spent)
    return {
        "message": f"Cancelled. The ε {eps:.6g} charged when this release was submitted stays "
        "spent: its data had been committed to the run.",
        "eps_charged": eps,
        "entry_id": job.charge.entry_id,
    }


# Room left in a job's event budget for the ReleaseRef added to its done frame.
_RELEASE_REF_MARGIN = 1024


def _store_release(ctx, job: Job, sheet: dict, synthetic_df) -> dict:
    """Stores a completed release in the owner's history (api/releases.py): the ReleaseRef.

    Only the signed sheet, the synthetic table and the charge go in, never the done frame.
    A bare shared principal (no session on an unauthenticated or shared-key service) stores
    nothing: every such caller is the same owner, so a history would be shared between them.
    A refusal or a store failure is a fixed note, never an error: the release itself is done.
    """
    from synthproof.api import schemas
    from synthproof.api.context import is_bare_shared
    from synthproof.api.releases import NOTE_BARE, NOTE_REFUSED, ReleaseArtifacts

    if is_bare_shared(job.owner):
        ref = {"stored": False, "release_id": None, "persisted": None, "note": NOTE_BARE}
    else:
        try:
            art = ReleaseArtifacts.build(
                job.owner, sheet, synthetic_df, job.charge, target_eps=job.target_eps
            )
            ref = ctx.releases.put(art)
        except Exception:  # never logged: the message could quote a cell
            ref = {"stored": False, "release_id": None, "persisted": None, "note": NOTE_REFUSED}
    schemas.ReleaseRef.model_validate(ref)
    if ref["stored"]:
        with job.cond:
            rid = ref["release_id"]
            job.release_id = rid if isinstance(rid, str) else None
    return ref


def run_job(ctx, job: Job) -> None:
    """Runs one charged job on the calling (worker) thread. The only code that reads rows.

    Every exception becomes an `error` event holding only its message and type: no traceback
    (it can quote cell values) and no log line -- and the message only for the table's holder
    (`_error_payload`). The charge is never touched. The heavy semaphore is the worker's
    business (`JobRegistry._heavy_loop`), never taken here.
    """
    from synthproof.accounting.noise import exact_noise
    from synthproof.api import schemas
    from synthproof.api.routes.run import _done_frame, _start_payload
    from synthproof.frontier.experiment import (
        RELEASE_FITS,
        informative_numeric_columns,
        run_cell,
    )

    plan = job.plan
    diagnostics = bool(plan.diagnostics) if plan is not None else False
    _synth = None
    ds = res = None
    try:
        with job.cond:
            if job.terminal or plan is None:
                return  # cancelled while queued: its event is already stored
            if job.cancel.is_set():
                raise JobCancelled()
            job.status = "running"
            job.updated_at = time.time()
        req = plan.req
        ds = ctx.subsample(plan.source, req.rows, plan.seed32)
        if job.cancel.is_set():
            raise JobCancelled()
        corr_cols = informative_numeric_columns(ds.df, ds.numerical_cols)
        _append_event(job, "start", _start_payload(plan, ds, corr_cols, job.job_id))

        def on_stage(name: str, payload: dict) -> None:
            if job.cancel.is_set():
                raise JobCancelled()
            # `**payload` is merged after the stage name, so a payload key called "stage"
            # would silently rename the stage. Nest it instead of trusting emit sites.
            payload = {k: v for k, v in payload.items() if k != "stage"}
            if not diagnostics:
                payload = _public_stage(name, payload)
            _append_event(job, "stage", {"stage": name, **payload})

        # A console release is a release: exact-arithmetic noise, on this thread only.
        with exact_noise():
            res = run_cell(
                ds,
                req.mechanism,
                # Half the requested budget per fit: the release, not each fit, gets target_eps.
                req.target_eps / RELEASE_FITS,
                seed=req.seed,
                delta=req.delta / RELEASE_FITS,
                num_canaries=req.num_canaries,
                target_col=plan.target_col,
                corr_cols=corr_cols or None,
                on_stage=on_stage,
                return_artifacts=True,
                # Two fits, both inside the charge made at submission: the audited fit and the
                # clean utility fit whose table is the one released.
                separate_utility_fit=True,
                # `rows` is declared in the request, so the release size is public whatever
                # the table's real length is (PUBLIC_RELEASE_BOUNDARY.md, D2).
                release_rows=req.rows,
            )
        if job.cancel.is_set():
            raise JobCancelled()
        try:
            frame, _synth = _done_frame(ctx, plan, ds, res, job.charge)
            # The contract (api/schemas.py): a frame that does not match it is an error
            # here, not an `undefined` in the console.
            schemas.DoneFrame.model_validate(frame)
        except Exception as exc:  # e.g. signing failed: say so, never ship it unsigned
            _append_event(
                job,
                "error",
                _error_payload(exc, diagnostics, "The release could not be completed: "),
            )
            return
        # Only a job that reaches done is stored: the size check that could still fail the
        # done event runs first, then the release is stored, then done is emitted.
        if job.nbytes + len(dumps(frame)) + _RELEASE_REF_MARGIN > job.max_event_bytes:
            raise EventsTooLarge(
                f"This release's events passed {job.max_event_bytes // (1024 * 1024)} MB."
            )
        frame["release"] = _store_release(ctx, job, frame["sheet"], _synth)
        _synth = None
        _append_event(job, "done", frame)
    except JobCancelled:
        _append_event(job, "cancelled", _cancelled_payload(job))
    except EventsTooLarge as exc:  # our own sentence, never data
        _append_event(job, "error", {"message": str(exc), "type": type(exc).__name__})
    except Exception as exc:  # surfaced as an event, never logged, never with a traceback
        _append_event(job, "error", _error_payload(exc, diagnostics))
    finally:
        job.plan = None
        plan = ds = res = _synth = None


class JobRegistry:
    """The jobs of one AppContext, in memory. Per process (docs/API.md 'Jobs')."""

    _INSTANCES: "weakref.WeakSet[JobRegistry]" = weakref.WeakSet()

    def __init__(self, limits: Optional[JobLimits] = None):
        self.limits = limits or JobLimits()
        self._jobs: "OrderedDict[str, Job]" = OrderedDict()
        self._reservations: Dict[str, Reservation] = {}
        self._idem: Dict[Tuple[str, str], str] = {}
        self._lock = threading.Lock()
        # Two queues, under `_lock`. Light jobs go to `workers` threads; heavy jobs to ONE
        # thread that holds `_heavy` before it takes one (`_heavy_loop`), so no worker ever
        # waits on the semaphore while holding a job, and a light release never queues behind
        # a heavy fit. A cancelled queued job is removed at once (`cancel`).
        self._light: Deque[Tuple[Any, Job]] = deque()
        self._heavy_queue: Deque[Tuple[Any, Job]] = deque()
        self._work = threading.Condition(self._lock)
        # Jobs a queue or a worker still holds: what capacity counts, so neither a cancelled job
        # nor a submit-cancel loop can grow the queues past `capacity`.
        self._busy: Set[str] = set()
        self._workers: List[threading.Thread] = []
        self._heavy_worker: Optional[threading.Thread] = None
        self._generation = 0
        self._heavy = threading.Semaphore(1)
        # Tokens are HMACs of the job id under this per-instance secret, so an idempotent retry
        # can be handed its job's token again while only the token's sha256 is stored.
        self._secret = secrets.token_bytes(32)
        JobRegistry._INSTANCES.add(self)

    # ------------------------------------------------------------------ tokens

    def _token_for(self, job_id: str) -> str:
        mac = hmac.new(self._secret, job_id.encode("ascii"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(mac).rstrip(b"=").decode("ascii")

    # ------------------------------------------------------------------ submit (the one path)

    def submit(
        self,
        ctx,
        actor: str,
        owner: str,
        req,
        idempotency_key: Optional[str] = None,
        quota: Optional[str] = None,
    ) -> Tuple[Job, str]:
        """Plans, admits, charges and queues one release. Returns (job, token).

        `quota` is the caller's limit bucket (`context.quota_key`); in-process callers get
        their principal's. Raises ReleaseConfigError (nothing charged: 400, or 422 for an
        Idempotency-Key reused with a different request), HTTPException 429 or 503 (capacity;
        nothing charged), and whatever `charge_release` raises (403 over the cap, 503
        unverifiable).
        """
        from synthproof.api.context import is_bare_shared, quota_key

        if idempotency_key is not None and not IDEMPOTENCY_KEY_RE.match(idempotency_key):
            raise ReleaseConfigError("Idempotency-Key must match ^[A-Za-z0-9_-]{1,64}$.")
        if idempotency_key is not None and is_bare_shared(owner):
            # Every sessionless caller of an unauthenticated or shared-key service is this one
            # owner, so a key would hand one caller's job token to any other caller that sends
            # the same key -- and keys are not secrets (F1 review).
            raise ReleaseConfigError(
                "Idempotency-Key needs X-SynthProof-Session on this service: without a session "
                "every caller is the same owner, and a retry key would hand one caller's job to "
                "another."
            )
        quota = quota if quota is not None else quota_key(actor, "in-process")
        plan = plan_release(ctx, owner, req, actor=actor)
        deadline = time.monotonic() + IDEMPOTENCY_WAIT_S
        while True:
            wait_for: Optional[threading.Event] = None
            with self._lock:
                self._sweep()
                key = (owner, idempotency_key) if idempotency_key else None
                if key is not None and key in self._idem:
                    existing = self._idem[key]
                    if existing in self._jobs:
                        job = self._jobs[existing]
                        self._same_request(job.request_digest, plan.request_digest)
                        return job, self._token_for(existing)
                    if existing in self._reservations:
                        reservation = self._reservations[existing]
                        self._same_request(reservation.request_digest, plan.request_digest)
                        wait_for = reservation.event
                if wait_for is None:
                    self._admit(owner, quota)
                    job_id = "job_" + secrets.token_hex(16)
                    reservation = Reservation(
                        job_id=job_id,
                        owner=owner,
                        quota=quota,
                        request_digest=plan.request_digest,
                    )
                    self._reservations[job_id] = reservation
                    if key is not None:
                        self._idem[key] = job_id
                    break
            # Another request with this key is being charged: wait for it, then look again.
            if not wait_for.wait(timeout=max(0.0, deadline - time.monotonic())):
                raise HTTPException(
                    429,
                    "A request with this Idempotency-Key is still being charged; retry shortly.",
                    headers={"Retry-After": "5"},
                )

        try:
            entry = ctx.charge_release(
                actor,
                dataset_id=plan.dataset_id,
                mechanism=plan.req.mechanism,
                eps=plan.eps_charge,
                delta=plan.delta_charge,
                run_id=plan.run_id,
            )
        except BaseException:
            with self._lock:
                self._reservations.pop(job_id, None)
                if key is not None and self._idem.get(key) == job_id:
                    del self._idem[key]
            reservation.event.set()
            raise

        token = self._token_for(job_id)
        job = Job(
            job_id=job_id,
            owner=owner,
            actor=actor,
            token_digest=_digest(token),
            plan=plan,
            charge=entry,
            mechanism=plan.req.mechanism,
            dataset=plan.req.dataset,
            target_eps=plan.req.target_eps,
            max_event_bytes=self.limits.max_event_bytes,
            quota=quota,
            request_digest=plan.request_digest,
            heavy=plan.req.mechanism in HEAVY_MECHANISMS,
        )
        with self._work:
            self._jobs[job_id] = job
            self._reservations.pop(job_id, None)
            self._busy.add(job_id)
            (self._heavy_queue if job.heavy else self._light).append((ctx, job))
            self._start_workers()
            self._work.notify_all()
        reservation.event.set()
        return job, token

    @staticmethod
    def _same_request(stored: str, incoming: str) -> None:
        if not hmac.compare_digest(stored, incoming):
            raise ReleaseConfigError(
                "This Idempotency-Key was used for a different request. A retry must send the "
                "same body; use a new key for a new release. Nothing was charged.",
                status=422,
            )

    def _capacity_error(self, message: str, retry_after: int = 10) -> HTTPException:
        return HTTPException(
            429, f"{message} Nothing was charged.", headers={"Retry-After": str(retry_after)}
        )

    def _admit(self, owner: str, quota: str) -> None:
        """Capacity and limits, under the lock.

        Active and retention limits apply per owner AND per quota bucket, so rotating
        `X-SynthProof-Session` buys no new quota. When the instance itself is full of jobs it
        evicts the globally oldest FINISHED one, whoever owns it: its charge is in the ledger
        and its events are only a replay cache, so a few owners' history can never lock every
        other owner out for the TTL (F1 review). Refused only when every held job is still live.
        """
        reserved = list(self._reservations.values())
        if len(self._busy) + len(reserved) >= self.limits.capacity:
            raise self._capacity_error("This service is running as many releases as it holds.")
        busy = [self._jobs[i] for i in self._busy if i in self._jobs]
        for attr, value in (("owner", owner), ("quota", quota)):
            active = sum(1 for j in busy if getattr(j, attr) == value) + sum(
                1 for r in reserved if getattr(r, attr) == value
            )
            if active >= self.limits.active_per_owner:
                raise self._capacity_error(
                    f"You already have {active} release(s) queued or running. A cancelled one "
                    "counts until it reaches its next stage boundary.",
                    retry_after=5,
                )
        for attr, value in (("owner", owner), ("quota", quota)):
            held_reserved = sum(1 for r in reserved if getattr(r, attr) == value)
            while (
                sum(1 for j in self._jobs.values() if getattr(j, attr) == value) + held_reserved
                >= self.limits.retain_per_owner
            ):
                if not self._evict_oldest_finished(**{attr: value}):
                    raise self._capacity_error("You hold as many unfinished releases as allowed.")
        while len(self._jobs) + len(self._reservations) >= self.limits.retain_total:
            if not self._evict_oldest_finished():
                raise HTTPException(
                    503,
                    "This service holds as many running releases as it can. Nothing was charged.",
                    headers={"Retry-After": "10"},
                )

    def _evict_oldest_finished(
        self, owner: Optional[str] = None, quota: Optional[str] = None
    ) -> bool:
        """Drops the oldest finished job, of `owner` or `quota` when given, else of anyone."""
        for job_id, job in self._jobs.items():  # insertion order: oldest first
            if not job.terminal or job_id in self._busy:
                continue
            if owner is not None and job.owner != owner:
                continue
            if quota is not None and job.quota != quota:
                continue
            self._drop(job_id)
            return True
        return False

    def _drop(self, job_id: str) -> None:
        self._jobs.pop(job_id, None)
        for k in [k for k, v in self._idem.items() if v == job_id]:
            del self._idem[k]

    def _sweep(self, now: Optional[float] = None) -> None:
        """Drops finished jobs older than the TTL. Called under the lock."""
        now = time.time() if now is None else now
        expired = [
            j.job_id
            for j in self._jobs.values()
            if j.terminal and j.finished_at is not None and now - j.finished_at > self.limits.ttl_s
        ]
        for job_id in expired:
            self._drop(job_id)

    # ------------------------------------------------------------------ reads

    def get(self, owner: str, job_id: str, token: Optional[str]) -> Job:
        """The job, only for its owner holding its token. Every failure is JobNotFound."""
        if not isinstance(job_id, str) or not JOB_ID_RE.match(job_id) or not token:
            raise JobNotFound(job_id)
        with self._lock:
            self._sweep()
            job = self._jobs.get(job_id)
        ok = job is not None
        # Both compared in constant time, and both always compared.
        owner_ok = hmac.compare_digest(
            (job.owner if job is not None else "").encode("utf-8"), owner.encode("utf-8")
        )
        token_ok = hmac.compare_digest(
            job.token_digest if job is not None else b"\0" * 32, _digest(token)
        )
        if not (ok and owner_ok and token_ok):
            raise JobNotFound(job_id)
        assert job is not None
        return job

    def list(self, owner: str) -> List[Job]:
        with self._lock:
            self._sweep()
            mine = [j for j in self._jobs.values() if j.owner == owner]
        return list(reversed(mine))[:LIST_LIMIT]

    def pending(self) -> int:
        """Jobs waiting in a queue, not yet taken by a worker."""
        with self._lock:
            return len(self._light) + len(self._heavy_queue)

    def cancel(self, owner: str, job_id: str, token: Optional[str]) -> Job:
        """Requests cancellation. A queued job is cancelled at once and leaves its queue; a
        running one stops at its next stage boundary. The charge stays either way."""
        job = self.get(owner, job_id, token)
        with self._lock:
            with job.cond:
                if job.terminal:
                    raise JobFinished(job_id)
                job.cancel.set()
                job.updated_at = time.time()
                if job.status == "queued":
                    _append_event(job, "cancelled", _cancelled_payload(job))
                    for q in (self._light, self._heavy_queue):
                        for item in list(q):
                            if item[1] is job:
                                q.remove(item)
                                self._busy.discard(job_id)
                                job.plan = None
        return job

    def status(self, job: Job) -> dict:
        with job.cond:
            eps = float(job.charge.eps_spent)
            if job.status == "done":
                note = (
                    f"Finished. ε {eps:.6g} was charged when it was submitted; the proved ε in "
                    "its signed sheet is never larger."
                )
            elif job.status == "failed":
                note = f"Failed after its ε {eps:.6g} was charged; the charge stays."
            elif job.status == "cancelled":
                note = f"Cancelled; the ε {eps:.6g} charged when it was submitted stays spent."
            elif job.cancel.is_set():
                note = (
                    "Cancel requested: it takes effect at the next stage boundary, and a release "
                    "past its last one still finishes. "
                    f"The ε {eps:.6g} charged when it was submitted stays spent."
                )
            else:
                note = f"Charged ε {eps:.6g} to the ledger when it was submitted; {job.status}."
            return {
                "job_id": job.job_id,
                "status": job.status,
                "created_at": _iso(job.created_at),
                "updated_at": _iso(job.updated_at),
                "mechanism": job.mechanism,
                "dataset": job.dataset,
                "target_eps": job.target_eps,
                "events": len(job.events),
                "last_stage": job.last_stage,
                "cancel_requested": job.cancel.is_set(),
                "charge": {
                    "entry_id": job.charge.entry_id,
                    "eps_charged": eps,
                    "hash": job.charge.compute_hash(),
                },
                "release_id": job.release_id,
                "note": note,
            }

    @staticmethod
    def events_since(job: Job, start: int) -> Tuple[List[Tuple[str, str]], bool]:
        """Stored events from index `start`, and whether the job had finished when read."""
        with job.cond:
            return list(job.events[start:]), job.terminal

    # ------------------------------------------------------------------ workers

    def _start_workers(self) -> None:
        """Starts the light workers up to the limit and the one heavy worker. Under the lock."""
        self._workers = [w for w in self._workers if w.is_alive()]
        while len(self._workers) < self.limits.workers:
            worker = threading.Thread(
                target=self._light_loop,
                args=(self._generation,),
                name=f"synthproof-job-{len(self._workers)}",
                daemon=True,  # never blocks process exit (Ctrl+C mid-fit, a pytest session)
            )
            self._workers.append(worker)
            worker.start()
        if self._heavy_worker is None or not self._heavy_worker.is_alive():
            self._heavy_worker = threading.Thread(
                target=self._heavy_loop,
                args=(self._generation,),
                name="synthproof-job-heavy",
                daemon=True,
            )
            self._heavy_worker.start()

    def _take(self, q: Deque[Tuple[Any, Job]], generation: int) -> Optional[Tuple[Any, Job]]:
        with self._work:
            self._work.wait_for(lambda: bool(q) or generation != self._generation, timeout=0.5)
            if generation != self._generation or not q:
                return None
            return q.popleft()

    def _run(self, item: Tuple[Any, Job]) -> None:
        ctx, job = item
        try:
            run_job(ctx, job)
        except BaseException:  # noqa: S110 -- never logged: a message can quote a cell
            pass
        finally:
            with self._lock:
                self._busy.discard(job.job_id)

    def _light_loop(self, generation: int) -> None:
        while generation == self._generation:
            item = self._take(self._light, generation)
            if item is not None:
                self._run(item)

    def _heavy_loop(self, generation: int) -> None:
        """Takes the heavy semaphore FIRST, then a job: while another heavy fit holds it, the
        queued heavy jobs stay in their queue, where a cancel can still remove them."""
        while generation == self._generation:
            if not self._heavy.acquire(timeout=0.5):
                continue
            try:
                item = self._take(self._heavy_queue, generation)
                if item is not None:
                    self._run(item)
            finally:
                self._heavy.release()

    @property
    def workers(self) -> List[threading.Thread]:
        heavy = [self._heavy_worker] if self._heavy_worker is not None else []
        return list(self._workers) + heavy

    def shutdown(self, join_s: float = 0.0) -> None:
        """Cancels every job and stops the workers (lifespan shutdown, test teardown).

        Cooperative: a worker inside one long fit finishes that stage first. Workers are
        daemon threads, so none of this blocks process exit. A later submit starts new ones.
        """
        with self._work:
            for job in self._jobs.values():
                job.cancel.set()
            workers = self.workers
            self._workers, self._heavy_worker = [], None
            self._generation += 1
            self._work.notify_all()
        deadline = time.monotonic() + join_s
        for w in workers:
            w.join(timeout=max(0.0, deadline - time.monotonic()))


# ---------------------------------------------------------------------- relays


def _with_token(body: str, token: Optional[str]) -> str:
    """The creator's start frame, with the job token added (it is never stored)."""
    if token is None:
        return body
    data = json.loads(body)
    data["job_token"] = token
    return json.dumps(data, allow_nan=False)


def _frames(
    events: List[Tuple[str, str]], first: int, *, legacy: bool, token: Optional[str]
) -> Iterator[str]:
    for offset, (name, body) in enumerate(events):
        index = first + offset
        if legacy:
            # /api/run keeps its contract: no `id:` lines, and a cancellation is an error frame.
            if name == "cancelled":
                message = json.loads(body).get("message", "Cancelled.")
                yield sse_frame("error", dumps({"message": message, "type": "JobCancelled"}))
                continue
            if name == "start":
                body = _with_token(body, token)
            yield sse_frame(name, body)
        else:
            yield sse_frame(name, body, index)


def _wait_for_event(job: Job, index: int, timeout: float = 1.0) -> None:
    with job.cond:
        job.cond.wait_for(lambda: len(job.events) > index or job.terminal, timeout=timeout)


def relay(
    registry: JobRegistry, job: Job, start: int = 0, *, legacy: bool, token: Optional[str] = None
) -> Iterator[str]:
    """A blocking relay of a job's events (the sync `_run_stream`). Ends after the terminal
    event. Reads stored strings only: nothing is re-run or re-charged."""
    index = start
    while True:
        events, terminal = registry.events_since(job, index)
        yield from _frames(events, index, legacy=legacy, token=token)
        index += len(events)
        if terminal and not registry.events_since(job, index)[0]:
            return
        _wait_for_event(job, index)


async def arelay(
    registry: JobRegistry,
    job: Job,
    start: int = 0,
    *,
    legacy: bool,
    token: Optional[str] = None,
    is_disconnected: Optional[Callable[[], Awaitable[bool]]] = None,
) -> AsyncIterator[str]:
    """The async relay for a StreamingResponse: polls every 200 ms, sends a keep-alive comment
    every 15 s, returns after the terminal event or when the client has gone. The job itself
    keeps running in its worker either way, and its charge is already recorded."""
    import asyncio

    index = start
    last_sent = time.monotonic()
    while True:
        events, terminal = registry.events_since(job, index)
        for frame in _frames(events, index, legacy=legacy, token=token):
            yield frame
            last_sent = time.monotonic()
        index += len(events)
        if terminal and not registry.events_since(job, index)[0]:
            return
        if is_disconnected is not None and await is_disconnected():
            return
        if time.monotonic() - last_sent >= KEEPALIVE_S:
            yield ": keep-alive\n\n"
            last_sent = time.monotonic()
        await asyncio.sleep(POLL_S)
