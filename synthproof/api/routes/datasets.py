"""What this service can synthesise from, and what it can synthesise with.

`/api/health` is deliberately unauthenticated: a readiness probe must not need a secret, and
this is where an operator finds out whether the service is open. It reports `auth: "disabled"`
loudly rather than staying quiet about it.

`/api/upload` is the only endpoint that accepts arbitrary user data, so the limits on it --
size, row count, and how many uploads are retained -- are enforced here rather than trusted to
the caller.
"""

import io
import json
import os
import uuid
from typing import List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request

from synthproof.api import schemas, state
from synthproof.api.context import (
    MAX_UPLOAD_BYTES,
    MAX_UPLOAD_ROWS,
    AppContext,
    get_context,
    get_owner,
    require_api_key,
)
from synthproof.api.descriptions import MECHANISM_INFO, NOT_IMPLEMENTED_ATTACKS
from synthproof.api.memory_form import (
    FILE_FIELD,
    MB,
    MemoryPart,
    openapi_body,
    read_form_in_memory,
)
from synthproof.api.security import limit_key
from synthproof.data.dataset import TabularDataset, complete_row_subset
from synthproof.data.schema import (
    CATEGORICAL,
    DOMAIN_DECLARED,
    NUMERICAL,
    Schema,
    release_domain_source,
)
from synthproof.data.text_codes import (
    detect_text_codes,
    non_numeric_token_count,
    numeric_fraction,
    suggested_kinds,
)
from synthproof.frontier._cell import domain_cost
from synthproof.frontier.experiment import MECHANISMS

router = APIRouter()

# --------------------------------------------------------------------------- datasets


@router.get("/api/health", response_model=schemas.Health)
def health(ctx: AppContext = Depends(get_context)):
    """Readiness, and an honest statement of whether this service is protected.

    Deliberately unauthenticated: a readiness probe must not need a secret, and this is where
    an operator finds out whether the service is open. Reporting `auth: "disabled"` loudly is
    the point — an open service that does not say so is worse than one that does.

    Returns `status`, `auth` (`required` | `disabled`), an `auth_note` spelling out the
    consequence, `demo_mode`, `ledger_verified` and the ledger head.
    """
    return {
        "status": "ok",
        "auth": "required" if ctx.auth_enabled else "disabled",
        # shared: one key, every caller the same principal; per-user: named keys, each spend
        # attributed in the ledger. The names themselves are not disclosed here.
        "auth_mode": ctx.auth_mode,
        "auth_note": (
            "Named API keys are required; every spend is attributed to its key's owner."
            if ctx.auth_mode == "per-user"
            else (
                "A shared API key is required on data and ledger endpoints. Every caller is "
                "the same principal; set SYNTHPROOF_API_KEYS for per-user attribution."
                if ctx.auth_enabled
                else "NO AUTHENTICATION. Anyone who can reach this port can upload data, spend "
                "budget and read the ledger. Set SYNTHPROOF_API_KEY before exposing it."
            )
        ),
        "demo_mode": ctx.demo_mode,
        "ledger_verified": ctx.ledger.verify(),
        "ledger_head": ctx.ledger.get_latest_hash(),
        "mechanisms_available": sorted(MECHANISMS),
    }


@router.get(
    "/api/mechanisms",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.Mechanisms,
)
def mechanisms():
    """Mechanisms this build can actually run, plus honest notes on the ones it cannot."""
    out = []
    for key, info in MECHANISM_INFO.items():
        out.append(
            {
                **info,
                "key": key,
                "available": key in MECHANISMS,
                "unavailable_reason": (
                    None
                    if key in MECHANISMS
                    else "private-pgm (package `mbi`) is not installed in this environment."
                ),
            }
        )
    return {"mechanisms": out, "attacks_not_implemented": NOT_IMPLEMENTED_ATTACKS}


@router.get(
    "/api/datasets",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.Datasets,
)
def datasets(ctx: AppContext = Depends(get_context), owner: str = Depends(get_owner)):
    """Lists the datasets this service can synthesise from.

    `rows` is null for anything not yet loaded rather than a literal. A hardcoded 30162 would
    keep being reported after the pinned artefact or the drop-missing convention changed, and
    the console has no way to notice — which is the same class of defect as a fabricated
    metric, just in metadata.

    Each entry carries `id`, `label`, `rows`, `kind` and a `note` naming what the table is
    good for; the toy table's note says outright that its columns are independent, so utility
    numbers measured on it mean little. Uploads are listed only to their owner
    (`context.request_owner`).
    """
    built_in = [
        {
            "id": "toy",
            "label": "Toy table (3 columns)",
            "rows": None,
            "kind": "built-in",
            "domain_source": "declared",
            "note": "Columns are drawn INDEPENDENTLY — there is no structure to preserve. "
            "Useful for a fast demo, meaningless for utility claims.",
        },
        {
            "id": "adult",
            "label": "UCI Adult",
            "rows": None,
            "kind": "built-in",
            "domain_source": "declared",
            "note": "SHA-256 verified on load. Hand-declared public schema. Numeric "
            "correlations are weak, so mechanism families may not separate on it.",
        },
    ]
    ctx.init_demo_datasets()
    demos = [
        {
            "id": k,
            "label": f"Demo: {k.replace('_', ' ').title()}",
            "rows": v.num_rows,
            "kind": "demo",
            "domain_source": "inferred-nonprivate",
            "note": (
                f"Pre-packaged capstone demo dataset ({v.num_rows} rows, {v.num_cols} features)."
            ),
        }
        for k, v in ctx.demo_datasets.items()
    ]
    uploads = [
        {
            "id": k,
            "label": v.name,
            "rows": v.num_rows,
            "kind": "upload",
            "note": None,
            "domain_source": ctx.domain_source_for(k, owner),
        }
        for k, v in ctx.uploads.items()
        if ctx.owns_upload(k, owner)
    ]
    return {"datasets": built_in + demos + uploads}


# The upload routes' multipart fields and their caps (synthproof/api/memory_form.py). Read into
# memory: Starlette's own parser spooled any file over 1 MB to a temporary file (D-SPOOL, T27).
UPLOAD_LIMITS = {"file": MAX_UPLOAD_BYTES, "schema_json": 1 * MB}
PREVIEW_LIMITS = {"file": MAX_UPLOAD_BYTES}
_UPLOAD_BODY = openapi_body(
    "Body_upload_api_upload_post",
    {
        "properties": {
            "file": {**FILE_FIELD, "title": "File"},
            "schema_json": {
                "anyOf": [{"type": "string"}, {"type": "null"}],
                "title": "Schema Json",
            },
        },
        "required": ["file"],
    },
)
_PREVIEW_BODY = openapi_body(
    "Body_upload_preview_api_upload_preview_post",
    {"properties": {"file": {**FILE_FIELD, "title": "File"}}, "required": ["file"]},
)


def _read_csv(part: MemoryPart) -> pd.DataFrame:
    """Parses an uploaded CSV that `read_form_in_memory` already holds under its size cap.

    Nothing is written to disk. The error names the exception type only: its text can quote a
    cell of the table.
    """
    if not (part.filename or "").lower().endswith((".csv", ".txt")):
        raise HTTPException(400, "Upload a .csv file.")
    try:
        return pd.read_csv(io.BytesIO(part.data), skipinitialspace=True, na_values=["?", ""])
    except Exception as exc:
        raise HTTPException(400, f"Could not parse CSV ({type(exc).__name__}).") from None


# A declared categorical column with more than this share of its rows outside its categories is
# refused: the release would carry the __OTHER__ sentinel where the uploader declared a domain.
MAX_OUT_OF_DOMAIN_SHARE = 0.5


def _no_constants(token: str):
    raise ValueError(f"{token} is not a number a schema can declare")


def _parse_schema(schema_json: str) -> Schema:
    """A caller-supplied schema is untrusted input: every failure is a 400, never a 500.

    `json.loads` accepts the non-JSON tokens NaN, Infinity and -Infinity; they are refused here
    as well as by `ColumnSpec`, so the message names the token.
    """
    try:
        return Schema.from_dict(json.loads(schema_json, parse_constant=_no_constants))
    except Exception as exc:
        raise HTTPException(
            400, f"Could not parse schema_json: {type(exc).__name__}: {exc}"
        ) from exc


def _undeclared_tokens(series: pd.Series, codes: List[str]) -> List[str]:
    """Non-numeric tokens in a declared numerical column that are not declared missing codes."""
    if pd.api.types.is_numeric_dtype(series):
        return []
    values = series.dropna().astype(str).str.strip()
    values = values[values != ""]
    bad = values[pd.to_numeric(values, errors="coerce").isna()]
    allowed = {c.strip() for c in codes}
    return sorted(set(bad) - allowed)


def _check_declared(schema: Schema, df: pd.DataFrame) -> None:
    """Upload-route rules on a declared schema, checked before any row is dropped."""
    missing = [c for c in schema.names if c not in df.columns]
    if missing:
        raise HTTPException(
            400, f"Schema does not match the CSV: columns declared but absent: {missing}"
        )
    for spec in schema.columns:
        if spec.kind == CATEGORICAL and spec.domain == DOMAIN_DECLARED and not spec.categories:
            raise HTTPException(
                400,
                f"Column {spec.name!r} is declared categorical with no categories: declare "
                "categories or set domain: dp-estimate. (Filling them from the file would read "
                "the domain out of the data.)",
            )
        if spec.kind == NUMERICAL:
            bad = _undeclared_tokens(df[spec.name], spec.missing_codes or [])
            if bad:
                shown = ", ".join(repr(t) for t in bad[:5])
                raise HTTPException(
                    400,
                    f"Column {spec.name!r} is declared numerical but holds non-numeric "
                    f"token(s) {shown}. Declare them as missing_codes (rows are kept and a "
                    f"public {spec.name}__missing column is added), or declare the column "
                    "categorical. They are never converted silently.",
                )


def _check_declared_levels(ds: TabularDataset, schema: Schema) -> None:
    """Refuses a declared categorical column most of whose values miss its declared categories.

    Out-of-domain values go to the "__OTHER__" sentinel (`TabularDataset._apply_schema`). That is
    right for a stray value, but when most of a column goes there the declaration does not
    describe the file (a typo, or codes spelled differently) and the release would carry only the
    sentinel while signing 'declared'. The uploader is told, by column, instead.
    """
    for spec in schema.columns:
        if spec.kind != CATEGORICAL or spec.domain != DOMAIN_DECLARED or not spec.categories:
            continue
        if "__OTHER__" in map(str, spec.categories) or spec.name not in ds.df.columns:
            continue
        share = float((ds.df[spec.name] == "__OTHER__").mean()) if ds.num_rows else 0.0
        if share > MAX_OUT_OF_DOMAIN_SHARE:
            raise HTTPException(
                400,
                f"Column {spec.name!r}: {share:.0%} of its values are not among its declared "
                f"categories, so the release would replace them with __OTHER__. Check the "
                "spelling of the categories against the file, or declare the column "
                "dp-estimate.",
            )


def _inferred_warning(findings) -> str:
    text = (
        "Bounds were READ FROM YOUR DATA, so they leak. This is fine for exploring a "
        "table you already own; for a real release, edit the bounds to publishable "
        "facts about the domain and re-upload with a declared schema."
    )
    for f in findings:
        codes = ", ".join(f'"{c}"' for c in f.codes)
        text += (
            f" Column {f.column} holds text code {codes}; the inferred schema turned every "
            "value into a category, so the checker flags RB6."
        )
    return text


@router.post(
    "/api/upload",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.UploadResult,
    openapi_extra=_UPLOAD_BODY,
)
async def upload(
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
    owner: str = Depends(get_owner),
):
    """Accepts a CSV, with an optional declared public schema, and registers it for this session.

    `schema_json` is a multipart FORM field (never a query parameter, so a schema does not
    travel in a URL), in the wire shape of `synthproof.data.schema`: `{"columns": [{"name",
    "kind", "lower", "upper", "categories", "domain", "missing_codes"}]}`. With it the release
    signs `declared`, or `dp-estimated` when any column says `domain: dp-estimate`. Without it
    the column kinds, bounds and category lists are inferred FROM THE DATA, which leaks: the
    release signs `inferred-nonprivate` and the response says so.

    `text_codes` reports numeric-looking columns that carry text codes such as "N". With a
    declared schema such a token must be listed in that column's `missing_codes` (rows are kept,
    a public `<col>__missing` indicator is added) or the upload is refused; it is never
    converted silently.
    """
    caller = limit_key(request, actor)
    ctx.rate_limiter.check(caller)
    # A deadline and a per-caller cap on the body read (memory_form): a stalled upload is cut
    # off at READ_TIMEOUT_S instead of holding its bytes in RAM for as long as it stays open.
    form = await read_form_in_memory(
        request, caller=caller, limits=UPLOAD_LIMITS, required={"file"}
    )
    file = form["file"]
    try:
        schema_json_: Optional[str] = form["schema_json"].text() if "schema_json" in form else None
    except UnicodeDecodeError:
        raise HTTPException(400, "Could not parse schema_json: it is not UTF-8 text.") from None
    df = _read_csv(file)

    inferred = not (schema_json_ or "").strip()
    schema = None if inferred else _parse_schema(schema_json_ or "")
    text_codes = detect_text_codes(df)

    if schema is not None:
        _check_declared(schema, df)
    # A row is incomplete when a DECLARED column without missing codes is empty. A coded
    # column's empty cell is flagged missing instead, and a column the schema leaves out is not
    # released, so neither decides which rows are kept (`complete_row_subset`).
    df = df.dropna(axis=0, how="any", subset=complete_row_subset(df, schema)).reset_index(drop=True)
    if df.empty:
        raise HTTPException(400, "No complete rows after dropping missing values.")
    if len(df) > MAX_UPLOAD_ROWS:
        df = df.sample(n=MAX_UPLOAD_ROWS, random_state=0).reset_index(drop=True)
    if schema is None:
        schema = Schema.infer_nonprivate(df)

    # The filename is attacker-controlled and ends up in responses and ledger entries.
    # Keep only the stem, and only characters that cannot be mistaken for a path.
    raw_name = os.path.basename(file.filename or "upload").rsplit(".", 1)[0]
    name = "".join(c for c in raw_name if c.isalnum() or c in "-_")[:64] or "upload"

    try:
        ds = TabularDataset(df, name=name, schema=schema)
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, f"Schema does not match the CSV: {exc}") from exc
    if not inferred:
        _check_declared_levels(ds, schema)

    domain_source = release_domain_source(schema, inferred)
    upload_id = f"upload:{uuid.uuid4().hex[:8]}"
    # Owned by the uploader (`request_owner`): another owner cannot list it, run on it or
    # read its domain (D-UPLOAD-OWNER).
    ctx.register_upload(upload_id, ds, domain_source=domain_source, owner=owner)

    return {
        "id": upload_id,
        "dataset": state._describe(ds),
        # The schema the release uses, including any derived '<col>__missing' indicator.
        "schema": (ds.schema or schema).to_dict(),
        "schema_inferred": inferred,
        "warning": _inferred_warning(text_codes) if inferred else None,
        "domain_source": domain_source,
        "text_codes": [f.to_dict() for f in text_codes],
    }


@router.post(
    "/api/upload/preview",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.UploadPreview,
    openapi_extra=_PREVIEW_BODY,
)
async def upload_preview(
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
):
    """Previews a CSV for the upload wizard. Registers nothing and writes nothing.

    Per column: a suggested kind, the share of values that parse as numbers, any text codes, how
    many distinct values do not parse as numbers (a count, so a column with more tokens than the
    text-code list shows is not mistaken for a clean numeric one), and the first five raw cells
    of the uploader's own file. No minimum, maximum or category list is
    returned, so nothing here can be accepted wholesale into a "declared" schema.
    """
    # A bucket of its own: a preview registers nothing and spends no budget, so a wizard
    # re-reading a file must not use up the quota the real upload and release draw on.
    caller = limit_key(request, actor)
    ctx.rate_limiter.check(caller + ":preview")
    form = await read_form_in_memory(
        request, caller=caller, limits=PREVIEW_LIMITS, required={"file"}
    )
    df = _read_csv(form["file"])
    kinds = suggested_kinds(df)
    codes = {f.column: f.codes for f in detect_text_codes(df)}
    columns = [
        {
            "name": str(col),
            "suggested_kind": kinds[str(col)],
            "numeric_fraction": round(numeric_fraction(df[col]), 6),
            "text_codes": codes.get(str(col), []),
            "non_numeric_tokens": non_numeric_token_count(df[col]),
            "sample": ["" if pd.isna(v) else str(v) for v in df[col].head(5).tolist()],
        }
        for col in df.columns
    ]
    return {"rows": int(len(df)), "columns": columns}


@router.post(
    "/api/domain/cost",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.DomainCostResult,
)
def domain_cost_route(
    body: schemas.DomainCostRequest,
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
):
    """What estimating a schema's DP domains would cost a release. Reads no data.

    Every number is computed by the code a release runs (`frontier._cell.domain_cost`): the
    profile/synthesis epsilon split, the delta split, the Laplace scale and the noisy count a
    category needs to survive the stability threshold. With `rows` (the row count the release
    will be asked for) it also gives the rows the profiler sees after the holdout split and how
    many categories of one column can each hold the threshold's worth of them.
    """
    # A bucket of its own: the wizard re-prices a draft on every edit, and those calls must not
    # use up the quota the real upload and release draw on (finding 5, workflow 1).
    ctx.rate_limiter.check(limit_key(request, actor) + ":cost")
    try:
        schema = Schema.from_dict(body.schema_)
    except Exception as exc:
        raise HTTPException(400, f"Could not parse schema: {type(exc).__name__}: {exc}") from exc
    try:
        return domain_cost(schema, body.target_eps, body.delta, rows=body.rows)
    except ValueError as exc:
        # e.g. calibration cannot reach the epsilon at a tiny delta. The message holds only
        # the public parameters of the request.
        raise HTTPException(400, f"Cannot price this schema: {exc}") from exc
