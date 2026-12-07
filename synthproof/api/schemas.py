"""The API's response contract, as Pydantic models.

WHY (W6, 2026-10-16). The console's TypeScript types were written by hand "so a change on the
server surfaces as a type error" -- but nothing connected them to the server, and they had
drifted: no `demo` dataset kind, no ledger `actor` or `eps_by_actor`, no `attacks_run`, ten
measurement fields missing, and a stage list that stopped before the last four attacks. These
models are the contract instead. JSON endpoints declare them as `response_model`; the run
stream's start and done frames are validated against them before they are sent, and injected
into the OpenAPI document. `scripts/export_openapi.py` writes that document and the console's
types are generated from it (`web/src/api/schema.d.ts`); CI fails when either is stale.

Every model forbids extra fields, so a value added on the server cannot reach the console
without being added here first.
"""

from typing import Any, Dict, List, Literal, Optional, Tuple, Type

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------- service and datasets


class Health(_Strict):
    status: Literal["ok"]
    auth: Literal["required", "disabled"]
    auth_mode: Literal["per-user", "shared", "disabled"]
    auth_note: str
    demo_mode: bool
    ledger_verified: bool
    ledger_head: str
    mechanisms_available: List[str]


class MechanismInfo(_Strict):
    key: str
    label: str
    family: Literal["baseline", "structured", "control", "deep"]
    blurb: str
    implemented: bool
    available: bool
    unavailable_reason: Optional[str]


class NotImplementedAttack(_Strict):
    name: str
    reason: str


class Mechanisms(_Strict):
    mechanisms: List[MechanismInfo]
    attacks_not_implemented: List[NotImplementedAttack]


class DatasetOption(_Strict):
    id: str
    label: str
    rows: Optional[int]
    kind: Literal["built-in", "demo", "upload"]
    note: Optional[str]
    # How the table's domain was obtained, as the release sheet will sign it (RB6). Set for
    # uploads; None for entries that have not been loaded.
    domain_source: Optional[str] = None


class Datasets(_Strict):
    datasets: List[DatasetOption]


class DatasetInfo(_Strict):
    name: str
    # None in a release's start event for a caller that does not hold the table: the exact
    # row count is private whenever the table is smaller than the declared `rows` (D2).
    rows: Optional[int]
    cols: int
    numerical: List[str]
    categorical: List[str]
    has_schema: bool
    bounds: Dict[str, Optional[Tuple[float, float]]]


class TextCodeFinding(_Strict):
    """A mostly-numeric column that also holds a few text codes ("N"). Operator-only."""

    column: str
    codes: List[str]
    numeric_fraction: float
    code_rows: int


class UploadResult(_Strict):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    id: str
    dataset: DatasetInfo
    # `schema` would shadow BaseModel.schema, so the attribute is renamed and the wire name kept.
    schema_: Dict[str, Any] = Field(alias="schema")
    schema_inferred: bool
    warning: Optional[str]
    # declared | dp-estimated | inferred-nonprivate: what a release from this upload signs.
    domain_source: str
    # Numeric-looking columns that carry text codes (operator-only; never signed).
    text_codes: List[TextCodeFinding] = []


class ColumnPreview(_Strict):
    name: str
    suggested_kind: Literal["numerical", "categorical"]
    numeric_fraction: float
    text_codes: List[str]
    # Distinct values that do not parse as numbers (a count; the tokens are listed in
    # `text_codes` only when there are few of them).
    non_numeric_tokens: int
    # The first few raw cells of the uploader's own file, as text. No min/max, no level list.
    sample: List[str]


class UploadPreview(_Strict):
    rows: int
    columns: List[ColumnPreview]


class DomainCostRequest(_Strict):
    # The schema wire shape of synthproof.data.schema (`{"columns": [...]}`), not data.
    schema_: Dict[str, Any] = Field(alias="schema")
    target_eps: float = Field(1.0, gt=0, le=64)
    delta: float = Field(1e-5, gt=0, lt=1)
    # The row count the release will be asked for (RunRequest.rows), when known.
    rows: Optional[int] = Field(None, ge=1, le=1_000_000)

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class DomainCostResult(_Strict):
    domain_source: str
    dp_columns: List[str]
    n_queries: int
    profile_eps: float
    synthesis_eps: float
    accountant_delta: float
    domain_delta: Optional[float]
    laplace_scale: Optional[float]
    # Noisy count a category needs to survive; None when no category histogram runs.
    category_threshold: Optional[float]
    bounds_bins: Optional[int]
    # With `rows`: the rows the profiler sees after the holdout split, and how many categories
    # of one column can each hold `category_threshold` of them. None without `rows`.
    fit_rows: Optional[int] = None
    max_passing_categories: Optional[int] = None


# ---------------------------------------------------------------- the ledger


class LedgerEntry(_Strict):
    """One entry as GET /api/ledger shows it, built only by `ledger/public.py::public_entry`."""

    # 'withheld-<chain position>' for an entry written before 2026-11, which still stores a seed.
    entry_id: str
    prev_hash: str
    # 'withheld' for such a pre-fix entry: with its fields it would be an oracle for the seed.
    hash: str
    timestamp: str
    dataset_id: str
    run_id: str  # never carries a `_seed<n>` part
    mechanism_name: str
    eps_spent: float
    delta: float
    seed: Optional[int]  # always null: a run seed is never shown (PUBLIC_RELEASE_BOUNDARY D5)
    actor: str
    signature: str
    # The fields not shown as stored: ['seed'], or for a pre-fix entry also 'run_id' (when it
    # held a seed), 'entry_id' and 'hash'.
    withheld: List[str] = Field(default_factory=list)


class LedgerState(_Strict):
    verified: bool
    head: str
    count: int
    total_eps_spent: float
    eps_by_actor: Dict[str, float]
    entries: List[LedgerEntry]


class LedgerReset(_Strict):
    verified: bool
    head: str


class TamperResult(_Strict):
    verified: bool
    reason: Optional[str]
    attack_type: str
    attack_description: str
    tampered_entry: Optional[str]
    broken_from_index: Optional[int]
    broken_count: int
    explanation: str


# ---------------------------------------------------------------- the run stream


class StartFrame(_Strict):
    dataset: DatasetInfo
    mechanism: str
    mechanism_label: str
    target_eps: float
    delta: float
    # The holder's only (api/jobs.py): null for any other caller, which may not choose it.
    seed: Optional[int]
    target_col: str
    correlation_cols: List[str]
    # The job this release runs as (synthproof/api/jobs.py), so a client can reconnect to it,
    # and -- on the creating client's own /api/run stream only -- the job's capability token.
    # Neither is ever sent to anyone else: replaying a job's events needs that token.
    job_id: Optional[str] = None
    job_token: Optional[str] = None


class Measurements(_Strict):
    # proved_eps is the RELEASE's epsilon (every fit composed, as signed in the sheet). The
    # audit's ceiling and audited epsilon are read against the audited fit alone, which is here.
    audited_fit_proved_eps: Optional[float] = None
    proved_eps: float
    audited_eps: float
    audit_p: float
    tstr_f1: float
    marginal_w1: float
    trtr_f1: float
    usefulness_multi: Optional[float]  # null when it does not apply: sent as null, never NaN
    mia_auc: Optional[float]  # null when it does not apply: sent as null, never NaN
    domias_auc: Optional[float]  # null when it does not apply: sent as null, never NaN
    domias_tpr_at_1pct: Optional[float]  # null when it does not apply: sent as null, never NaN
    singling_out_risk: float
    linkability_rate: Optional[float]  # null when it does not apply: sent as null, never NaN
    linkability_excess: Optional[float]  # null when it does not apply: sent as null, never NaN
    attr_inference_accuracy: float
    attr_leakage_vs_conditional: float
    correlation_error: float
    structure_error_all: float
    pair_tvd: float
    reference: str
    auditor: Literal["one_run", "paired"]
    audit_ceiling: Optional[float]  # null when it does not apply: sent as null, never NaN
    utility_source: Literal["clean_fit", "audit_fit"]
    canary_fraction: float


class EvaluationContext(_Strict):
    reference: str
    canary_fraction: Optional[float]
    caveat: str


class AuditResult(_Strict):
    audited_eps: float
    p_value: float
    auditor: Literal["one_run", "paired"]
    ceiling: float
    detects_leak_above: Optional[float]
    range_note: str
    tpr: float
    fpr: float
    tpr_lower: float
    fpr_upper: float
    num_members: int
    num_holdout: int
    # one-run only
    saturated: Optional[bool] = None
    correct: Optional[int] = None
    guesses: Optional[int] = None
    accuracy: Optional[float] = None
    num_canaries: Optional[int] = None
    num_included: Optional[int] = None
    # paired only
    confidence: Optional[float] = None


class AttackResult(_Strict):
    name: str
    auc: float
    advantage: float
    attack_accuracy: float
    tpr_at_1pct_fpr: float
    # Counts of real rows: null for a caller that does not hold the table.
    num_train: Optional[int]
    num_test: Optional[int]
    note: str


Point3 = Tuple[float, float, float]


class Cloud(_Strict):
    # Always three coordinates: with fewer than three numeric columns the projection zero-pads
    # (api/projection.py), so a point is a fixed triple, not a list of unknown length.
    axes: List[str]
    method: Literal["pca", "columns", "unavailable"]
    explained_variance: List[float]
    real: List[Point3]
    synthetic: List[Point3]
    canaries: List[Point3]


class Histogram(_Strict):
    edges: List[float]
    real: List[float]
    synthetic: List[float]
    synthetic_out_of_range: Optional[float] = None
    real_out_of_range: Optional[float] = None


class Correlations(_Strict):
    columns: List[str]
    # Null for a caller that does not hold the table (api/routes/run.py `_done_frame`).
    real: Optional[List[List[float]]]
    synth: List[List[float]]


class Spend(_Strict):
    run_id: Optional[str]
    mechanism: str
    noise_scale: float
    sensitivity: float
    steps: int
    marginal_eps: float
    computed_eps: float


class LedgerRef(_Strict):
    entry_id: str
    prev_hash: str
    hash: str
    signature: str
    head: str
    verified: bool
    signed: bool
    signature_note: str
    # What the ledger entry records: `release_budget_cap(target_eps)`, which covers both fits
    # of the release (each runs at half the request), charged when it was submitted ('start'),
    # before any row was read. The sheet's proved epsilon is never larger.
    eps_charged: Optional[float] = None
    charged_at: Optional[Literal["start"]] = None


class ChannelMeasure(_Strict):
    audited_eps_min: float
    audited_eps_max: float
    above_proved: int
    configurations: int
    max_ceiling: float


class Channel(_Strict):
    """One channel the sheet publishes (synthproof/audit/channels.py)."""

    channel: str
    name: str
    published: bool
    how: str
    check: str
    checker_outside: bool
    verdict: Literal["leak", "unverifiable", "outside", "inside", "withheld"]
    findings: List[str]
    # Audited epsilon for this kind of channel over the committed channel audits, keyed by
    # "naive" / "mitigated". None means no audit covered it: "not audited", never "safe".
    measured: Optional[Dict[str, ChannelMeasure]]


class DoneFrame(_Strict):
    measurements: Measurements
    sheet: Dict[str, Any]
    sample_records: List[Dict[str, Any]]
    evaluation: EvaluationContext
    audit: AuditResult
    attack: AttackResult
    attacks_run: List[str]
    attacks_not_implemented: List[NotImplementedAttack]
    cloud: Cloud
    histograms: Dict[str, Histogram]
    correlations: Optional[Correlations]
    spends: List[Spend]
    channels: List[Channel]
    ledger: LedgerRef
    # Whether release history kept this release (synthproof/api/releases.py). Set by the job
    # runner after the frame is validated; absent on a frame built outside a job.
    release: Optional["ReleaseRef"] = None
    # Why the real-record diagnostics are absent: set when the caller does not hold the table
    # (api/jobs.py, `AppContext.holds_table`), null when it does.
    diagnostics_withheld: Optional[str] = None


# ---------------------------------------------------------------- release history (F2)

Persisted = Literal["durable", "memory"]


class ReleaseRef(_Strict):
    """What release history did with a completed release. `note` says why when not stored,
    and when it is kept in memory only."""

    stored: bool
    release_id: Optional[str]
    persisted: Optional[Persisted]
    note: str


class ReleaseEvaluation(_Strict):
    """The sheet's own evaluation block (signed, channel C6). Nothing measured beyond it."""

    tstr_f1: Optional[float]
    trtr_f1: Optional[float]
    mia_auc: Optional[float]
    correlation_error: Optional[float]


class ReleaseVerdicts(_Strict):
    """How many of the release's channels have each verdict, recomputed from its sheet."""

    leak: int
    unverifiable: int
    outside: int
    inside: int
    withheld: int


class ReleaseSummary(_Strict):
    release_id: str
    created_at: str
    dataset_name: str
    mechanism: str
    num_rows: int
    columns: List[str]
    delta: Optional[float]
    target_eps: Optional[float]
    total_proved_eps: Optional[float]
    total_audited_eps: Optional[float]
    audit_ceiling: Optional[float]
    domain_source: str
    evaluation: ReleaseEvaluation
    verdicts: ReleaseVerdicts
    eps_charged: Optional[float]
    ledger_entry_id: str
    bytes: int
    persisted: Persisted


class ReleaseList(_Strict):
    releases: List[ReleaseSummary]  # newest first, the caller's own only
    durable: bool
    keep_per_principal: int
    max_mb_per_principal: int
    note: str


class ReleasePreview(_Strict):
    """The synthetic CSV's header and first 100 rows, as the strings the file holds."""

    columns: List[str]
    rows: List[List[str]]


class ReleaseRecord(_Strict):
    summary: ReleaseSummary
    sheet: Dict[str, Any]
    channels: List[Channel]
    preview: ReleasePreview


DoneFrame.model_rebuild()


# ---------------------------------------------------------------- Catch Alice (Door 1)

AliceChannel = Literal["row_count", "bounds", "seed"]
AliceWorld = Literal["in", "out"]
AliceDecider = Literal["table", "row_count", "bounds", "seed"]


class AliceRecord(_Strict):
    age: float
    education_num: float
    hours_per_week: float
    workclass: str
    high_income: str


class AlicePublished(_Strict):
    """Only the channels the visitor asked for are set; every other field is null."""

    row_count: Optional[int]
    age_min: Optional[float]
    age_max: Optional[float]
    seed: Optional[int]


class AliceChallenge(_Strict):
    """A fresh release (synthproof/game/alice.py). The secret world is never in here."""

    challenge_id: str
    alice: AliceRecord
    publish: List[AliceChannel]
    published: AlicePublished
    synthetic_rows: int
    sample_rows: List[Dict[str, Any]]
    look_alikes: int
    look_alike_rule: str
    real_look_alikes_without_alice: int
    real_look_alikes_with_alice: int
    rows_with_alice: int
    rows_without_alice: int
    proved_eps: float
    delta: float
    dp_bound: float
    mechanism: str


class AliceReplay(_Strict):
    challenge_id: str
    seed: int
    published_sha256: str
    in_sha256: str
    out_sha256: str
    match: Literal["in", "out", "none"]


class AliceVerdict(_Strict):
    challenge_id: str
    guess: AliceWorld
    truth: AliceWorld
    correct: bool
    decided_by: AliceDecider
    reason: str
    proved_eps: float
    seed: int
    sheet: Dict[str, Any]
    channels: List[Channel]
    configurations: int


class AliceSimulation(_Strict):
    publish: List[AliceChannel]
    decided_by: AliceDecider
    attacker: str
    trials_requested: int
    trials: int
    wins: int
    win_rate: float
    ci95_low: float
    ci95_high: float
    proved_eps: float
    delta: float
    dp_bound: float
    elapsed_seconds: float
    cap_note: Optional[str]


class AliceStudy(_Strict):
    configurations: int
    missed: int
    over_flags: int


class AliceEvidence(_Strict):
    """The committed channel audits (results/CHANNEL_AUDIT.md), read, never typed in."""

    configurations: int
    channels: Dict[str, Dict[str, ChannelMeasure]]
    sources: List[str]
    checker: Dict[str, AliceStudy]
    missed: int
    over_flags: int
    proved_eps_min: Optional[float]
    proved_eps_max: Optional[float]


class KOfN(_Strict):
    k: int
    n: int


class CrcPrediction(_Strict):
    id: str
    text: str
    held: bool


class CrcCopying(_Strict):
    algorithm: str
    copying: int
    with_income: int
    epsilons: List[float]
    singletons_max: int


class CrcArm(_Strict):
    epsilon: float
    singletons_released: int
    singletons: int
    max_released: bool


class CrcAlgorithm(_Strict):
    """One DP algorithm of the CRC archive (summary.algorithms of crc_channel_audit.json)."""

    library: str
    algorithm: str
    releases: int
    row_count_exact: KOfN
    rare_extreme: KOfN  # discloses_rare_extreme
    chance_rare: KOfN  # the chance control for rare_extreme


class CrcSeedArm(_Strict):
    """One arm and epsilon of the seeded reproduction: the range over its runs."""

    arm: Literal["default", "public_range_fix"]
    epsilon: float
    runs: int
    singletons_released_min: int
    singletons_released_max: int
    singletons: int
    max_released: KOfN  # runs that released the largest private income, of all runs


class CrcReproSeeds(_Strict):
    """The reproduction repeated over several seeds (results/crc/smartnoise_repro_seeds.json)."""

    library: str
    seeds: int
    arms: List[CrcSeedArm]
    source: str


class Outcome(_Strict):
    id: str
    outcome: str  # "held", "did not hold" or "not testable", as scored by the runner


class MembershipArm(_Strict):
    arm: Literal["default", "public_range_fix"]
    stated_epsilon: float
    appears_in: KOfN  # runs whose release contains the target's value, target row present
    appears_out: KOfN  # the same with that one row removed
    eps_lower_bound: float
    eps_ceiling: float  # the largest bound this run count can report
    delta_needed: Optional[float]  # None when the value was not structurally absent


class MembershipTest(_Strict):
    """W14f: a membership test against a library's default path (results/crc/)."""

    library: str
    rows: int
    targets: int
    arms: List[MembershipArm]
    predictions: List[Outcome]
    source: str


class CrossLibraryCell(_Strict):
    library: str
    algorithm: str
    classification: str
    releases_ran: int
    releases_with_planted_value: int
    decoy_hits: int


class CrossLibrary(_Strict):
    """W14g: default paths of several libraries on a planted table (results/cross_library/)."""

    cells_ran: int
    cells_copying: int
    cells_mixed: int
    cells_did_not_run: int
    decoy_hits: int
    cells: List[CrossLibraryCell]
    predictions: List[Outcome]
    source: str


class CrcEvidence(_Strict):
    """W14e: the DP releases of the NIST CRC archive (results/CRC_CHANNEL_AUDIT.md), read."""

    dp_releases: int
    libraries: int
    algorithms: int
    row_count_exact: KOfN
    seed_stated: KOfN
    chance_rare: KOfN
    predictions: List[CrcPrediction]
    # POST HOC (amendment A1 to the W14e plan): exploratory, not a tested prediction.
    income_copying_post_hoc: List[CrcCopying]
    repro_library: str
    repro_default: List[CrcArm]
    repro_fix: List[CrcArm]
    sources: List[str]
    # Added for the real-releases page; optional, so older clients are unaffected.
    per_algorithm: List[CrcAlgorithm] = Field(default_factory=list)
    repro_seeds: Optional[CrcReproSeeds] = None  # None when the seeds file is absent or unreadable
    # Set (naming the file, not its contents) when the seeds file is present but cannot be read.
    repro_seeds_error: Optional[str] = None
    # W14f and W14g (added 2026-11-12); optional, so older clients are unaffected.
    membership_test: Optional[MembershipTest] = None
    membership_test_error: Optional[str] = None
    cross_library: Optional[CrossLibrary] = None
    cross_library_error: Optional[str] = None


# ---------------------------------------------------------------- external audit (E05, U03)


class ExternalTable(_Strict):
    """The release's shape. Column names come from the caller's own file."""

    rows: int
    columns: List[str]


class ExternalFinding(_Strict):
    """One release-boundary finding (synthproof/audit/boundary BoundaryFinding.to_dict())."""

    code: str
    severity: Literal["leak", "unverifiable", "note"]
    field: str
    finding: str
    consequence: str
    remedy: str


class ExternalSheet(_Strict):
    """What the uploaded data sheet says, audited from the artefact alone."""

    recognised: bool
    kind: Optional[Literal["privacy-data-sheet", "croissant"]]
    note: str
    # valid-embedded-key: the signature verifies against the public key the sheet carries, which
    # shows it was not edited after signing, NOT who signed it. no-embedded-key: signed, but no
    # key to check it against was included. record-altered (a Croissant record only): the
    # embedded sheet's signature verifies against its own key, but a human-visible field mirrored
    # above it was edited, so the signed sheet is intact and the record around it is not.
    signature: Literal[
        "valid-embedded-key", "record-altered", "invalid", "absent", "no-embedded-key"
    ]
    proved_eps: Optional[float]
    findings: List[ExternalFinding]
    channels: List[Channel]
    declared_rows: Optional[int]
    rows_match_release: Optional[bool]


class ExternalExtreme(_Strict):
    """A source extreme the release reproduces: which column and side, and whether few hold it.

    Never the value itself."""

    column: str
    side: Literal["min", "max"]
    rare: bool


class ExternalValueSet(_Strict):
    column: str
    # Both sides have enough distinct values for a value-set comparison to mean anything.
    informative: bool
    distinct_released: int
    share_in_private_set: float
    copies_private_value_set: bool
    private_singletons_released: int
    private_singletons: int


class ExternalRecordCopies(_Strict):
    """Exact row matches between the release and the source on their common columns. Counts and
    shares, never a row. `copies_records` is given only when the comparison is informative."""

    columns_compared: int
    # At least `unique_share_needed` of the source rows are unique on the compared columns.
    informative: bool
    unique_source_rows: int
    unique_source_share: float
    release_rows_matching_source: int
    release_match_share: float
    unique_source_rows_reproduced: int
    unique_reproduced_share: float
    copies_records: bool
    unique_share_needed: float
    copy_share_flagged: float
    note: str


class ExternalSourceChecks(_Strict):
    """CRC-style checks against the source table. Counts, shares and names, never a value."""

    source_rows: int
    release_rows: int
    row_count_exact: bool
    common_columns: List[str]
    release_only_columns: List[str]
    # How many source columns the release does not have. A count, never the names: a source
    # without a header row has its first record read as names (T26).
    source_only_columns_count: int
    extremes_checked: int
    extremes_reproduced: List[ExternalExtreme]
    rare_extremes_reproduced: int
    # The RARE constant: an extreme held by at most this many people counts as rare.
    rare_threshold: int
    value_sets: List[ExternalValueSet]
    records: ExternalRecordCopies
    chance_control_available: Literal[False]
    chance_control_note: str
    public_range_available: Literal[False]
    public_range_note: str


class ExternalAuditReport(_Strict):
    """POST /api/audit/external. Nothing in it is stored, and the source is not retained."""

    method: str
    release: ExternalTable
    sheet: Optional[ExternalSheet]
    source: Optional[ExternalSourceChecks]
    source_retained: Literal[False]
    notes: List[str]


# The frames the run stream sends, exported into the OpenAPI document (FastAPI cannot infer an
# SSE body) so the console's types are generated from the same source as everything else.
# ---------------------------------------------------------------- jobs (synthproof/api/jobs.py)

JobState = Literal["queued", "running", "done", "failed", "cancelled"]


class JobCharge(_Strict):
    """The ledger entry charged when the job was submitted. It is never refunded."""

    entry_id: str
    eps_charged: float
    hash: str


class JobStatus(_Strict):
    job_id: str
    status: JobState
    created_at: str
    updated_at: str
    mechanism: str
    dataset: str
    target_eps: float
    events: int  # events stored so far; replay with ?from=N
    last_stage: Optional[str]
    cancel_requested: bool
    charge: JobCharge
    release_id: Optional[str]
    note: str


class JobCreated(JobStatus):
    """A new job. `job_token` is returned here once: status, events and cancel require it."""

    job_token: str


class JobList(_Strict):
    jobs: List[JobStatus]
    note: Optional[str]


class JobCancelledFrame(_Strict):
    """The terminal `cancelled` event of a job stream. The charge stays."""

    message: str
    eps_charged: float
    entry_id: str


STREAM_FRAMES: Dict[str, Type[BaseModel]] = {
    "RunStartFrame": StartFrame,
    "RunDoneFrame": DoneFrame,
    "JobCancelledFrame": JobCancelledFrame,
}
