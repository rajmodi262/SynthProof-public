"""Audit a release someone else made (tracker E05, U03): `POST /api/audit/external`.

The caller hands in a third party's synthetic release (CSV, required), its data sheet (JSON,
optional) and, if they hold it, the private source table the release was made from (CSV,
optional). The response goes channel by channel: what the sheet says, read by the release-boundary
auditor; and, with the source, the W14e checks of synthproof/audit/external.py (exact row count,
source extremes reproduced, value sets copied, private singletons released).

THE SOURCE IS PRIVATE DATA, AND IS TREATED AS SUCH (threat model T26):

  * read in memory by `memory_form.read_form_in_memory` (no temporary file), parsed, analysed and
    dropped; never registered as an upload, never cached, never written, never logged;
  * nothing in the response is a value from it: counts, shares, booleans and the column names
    the public release also carries; columns only in the source are a count, because a source
    without a header row has its first record read as its names;
  * every error is a fixed string naming the field, never exception text or a cell;
  * at most `MAX_CONCURRENT` audits run at once, and a slot is released by the worker thread when
    it really returns, never when the request times out, so abandoned threads cannot pile up:
    at most `MAX_CONCURRENT` source tables are ever parsed and alive;
  * the global slot is taken only once the body has ARRIVED, and each principal has at most one
    audit in flight (body read and worker together), so one caller trickling uploads cannot hold
    every slot and lock everyone else out (F3 review). The body read itself is bounded by
    `memory_form` (a deadline, and caps on reads in flight in all and per caller).

It is honest about its limits: an arbitrary upload has no chance control and no public range, and
every report says so. A check that finds nothing has not detected that channel; it never says the
release is safe.
"""

import io
import json
import math
import threading
from typing import Any, Dict, Optional

import anyio
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request

from synthproof.api import schemas
from synthproof.api.context import AppContext, get_context, require_api_key
from synthproof.api.memory_form import (
    FILE_FIELD,
    MB,
    RETRY_AFTER,
    InFlight,
    MemoryPart,
    openapi_body,
    read_form_in_memory,
    require_multipart,
)
from synthproof.api.security import limit_key
from synthproof.audit.external import METHOD, audit_external

router = APIRouter()

MAX_TABLE_BYTES = 25 * MB
MAX_SHEET_BYTES = 1 * MB
LIMITS = {"release": MAX_TABLE_BYTES, "sheet": MAX_SHEET_BYTES, "source": MAX_TABLE_BYTES}
FILE_FIELDS = {"release", "sheet", "source"}
MAX_TOTAL_BYTES = 52 * MB
MAX_PARTS = 3
MAX_ROWS = 200_000
MAX_COLUMNS = 500
MAX_CONCURRENT = 2
TIMEOUT_S = 30.0

# One slot per audit being COMPUTED, this instance. Taken without blocking once the body has
# arrived (429 when none is free) and given back by the WORKER, in its own finally.
_SLOTS = threading.BoundedSemaphore(MAX_CONCURRENT)
# Audits in flight per principal (`security.limit_key`), from before the body is read until the
# worker returns: one each, so a principal cannot hold more than one of the global slots.
MAX_PER_CALLER = 1
_CALLERS = InFlight(total=None, per_key=MAX_PER_CALLER)

TOO_SLOW = "The audit took too long and was stopped from replying; try a smaller file."
BUSY = "Too many audits are running on this server; try again shortly."
ONE_AT_A_TIME = "You already have an audit running; wait for it to finish."
NOT_RECOGNISED = (
    "Not recognised as a SynthProof Privacy Data Sheet or a Croissant record carrying one, so "
    "its channels were not read. The release and the source checks below do not depend on it."
)
NOTES = [
    "Read in memory for this check and not kept on the server: nothing was stored or logged, "
    "and there is no id to look the result up by afterwards.",
    "Column names are reported only when the release has them too; columns only in the source "
    "are counted, not named. No value from the source table appears in this report.",
    "A check that finds nothing has not detected that channel with this method. It does not "
    "show that the release is free of it.",
]
NO_SOURCE_NOTE = (
    "No source table was given, so the release could not be compared with the data it was made "
    "from: only its shape and its data sheet were checked."
)

_BODY = openapi_body(
    "Body_audit_external_api_audit_external_post",
    {
        "properties": {
            "release": {**FILE_FIELD, "title": "Release", "description": "The release, CSV."},
            "sheet": {
                **FILE_FIELD,
                "title": "Sheet",
                "description": "Its data sheet, JSON (optional).",
            },
            "source": {
                **FILE_FIELD,
                "title": "Source",
                "description": "The source table, CSV (optional; read in memory, never kept).",
            },
        },
        "required": ["release"],
    },
)


# --------------------------------------------------------------------------- parsing


def _read_table(part: MemoryPart, field: str) -> pd.DataFrame:
    """A CSV part as a table, under the row and column caps. Refused, never subsampled."""
    if not (part.filename or "").lower().endswith((".csv", ".txt")):
        raise HTTPException(400, f"The {field} must be a .csv file.")
    try:
        df = pd.read_csv(io.BytesIO(part.data), low_memory=False, nrows=MAX_ROWS + 1)
    except Exception:
        raise HTTPException(400, f"Could not read the {field} as a CSV table.") from None
    if len(df) > MAX_ROWS:
        raise HTTPException(
            400,
            f"The {field} has more than {MAX_ROWS} rows; this check refuses it rather than "
            "subsampling it.",
        )
    if len(df.columns) > MAX_COLUMNS:
        raise HTTPException(400, f"The {field} has more than {MAX_COLUMNS} columns.")
    return df


def _no_constants(_token: str):
    raise ValueError("not JSON")


def _signature(sheet: Dict[str, Any], record: Optional[Dict[str, Any]]) -> str:
    """Does the signature verify against the key the sheet itself carries?

    That shows the sheet was not edited after it was signed, not who signed it: anyone can sign a
    sheet with a key of their own. A caller who has the maker's public key can check that too,
    with POST /api/certificate/verify.

    For a Croissant record the two checks of `croissant.verify_croissant` are reported apart
    (F3 review): the signature over the EMBEDDED sheet first ("invalid" when it fails), then the
    human-visible fields mirrored above it. A record whose signed sheet verifies but whose mirrors
    were edited is "record-altered": the signed sheet is intact and is the one to trust; the
    unsigned layer a reader sees first is not. Calling that "invalid" told the reader the signed
    sheet had been changed, the opposite of what happened.
    """
    from synthproof.frontier.croissant_vocab import MIRRORED_FIELDS
    from synthproof.ledger import signing

    if not sheet.get("signature"):
        return "absent"
    embedded = sheet.get("public_key")
    if not isinstance(embedded, str) or not embedded:
        return "no-embedded-key"
    try:
        key = signing.public_key_from_hex(embedded)
        signing.verify_datasheet(sheet, public_key=key)
    except Exception:
        return "invalid"
    if record is not None and any(
        shown in record and record[shown] != sheet.get(signed)
        for shown, signed in MIRRORED_FIELDS.items()
    ):
        return "record-altered"
    return "valid-embedded-key"


def _sheet_report(part: MemoryPart, release_rows: int) -> Dict[str, Any]:
    from synthproof.audit.boundary import audit_croissant, audit_sheet
    from synthproof.audit.boundary._types import _number
    from synthproof.audit.channels import cached_evidence, channel_report

    try:
        doc = json.loads(part.data.decode("utf-8"), parse_constant=_no_constants)
    except Exception:
        raise HTTPException(400, "The data sheet is not valid JSON.") from None

    empty: Dict[str, Any] = {
        "recognised": False,
        "kind": None,
        "note": NOT_RECOGNISED,
        "signature": "absent",
        "proved_eps": None,
        "findings": [],
        "channels": [],
        "declared_rows": None,
        "rows_match_release": None,
    }
    if not isinstance(doc, dict):
        return empty
    record: Optional[Dict[str, Any]] = None
    if isinstance(doc.get("dp:privacyDataSheet"), dict):
        record, sheet, kind = doc, doc["dp:privacyDataSheet"], "croissant"
    else:
        sheet, kind = doc, "privacy-data-sheet"
    if not ("total_proved_eps" in sheet and "mechanism" in sheet):
        return empty

    try:
        report = audit_croissant(record) if record is not None else audit_sheet(sheet)
        channels = [r.to_dict() for r in channel_report(sheet, cached_evidence())]
        signature = _signature(sheet, record)
    except Exception:
        raise HTTPException(400, "Could not audit the data sheet.") from None
    proved = _number(sheet.get("total_proved_eps"))
    rows = sheet.get("num_rows")
    declared = rows if isinstance(rows, int) and not isinstance(rows, bool) else None
    return {
        "recognised": True,
        "kind": kind,
        "note": (
            "A SynthProof Privacy Data Sheet, read by the release-boundary auditor "
            "(RB1-RB15) and the channel report."
            if kind == "privacy-data-sheet"
            else "A Croissant record carrying a SynthProof Privacy Data Sheet, read by the "
            "release-boundary auditor (RB1-RB15) and the channel report."
        ),
        "signature": signature,
        "proved_eps": proved if proved is not None and math.isfinite(proved) else None,
        "findings": report.to_dict()["findings"],
        "channels": channels,
        "declared_rows": declared,
        "rows_match_release": None if declared is None else declared == release_rows,
    }


def _compute(form: Dict[str, MemoryPart]) -> Dict[str, Any]:
    """The whole audit, on a worker thread. The source table lives only inside this call."""
    source_df = None
    try:
        release_df = _read_table(form["release"], "release")
        sheet = _sheet_report(form["sheet"], len(release_df)) if "sheet" in form else None
        if "source" in form:
            source_df = _read_table(form["source"], "source")
        try:
            result = audit_external(release_df, source_df)
        except Exception:
            raise HTTPException(400, "Could not compare the release with the source.") from None
        notes = list(NOTES) + ([] if source_df is not None else [NO_SOURCE_NOTE])
        return {
            "method": METHOD,
            "release": result["release"],
            "sheet": sheet,
            "source": result["source"],
            "source_retained": False,
            "notes": notes,
        }
    finally:
        del source_df


class _Slot:
    """A principal's audit in flight, and the global slot once it takes one, released exactly
    once: by the worker, or by the route if the worker never started."""

    def __init__(self, caller: str) -> None:
        self._lock = threading.Lock()
        self._caller = caller
        self._global = False
        self._state = "held"  # held -> running -> released, or held -> released

    def took_global(self) -> None:
        with self._lock:
            self._global = True

    def start(self) -> bool:
        with self._lock:
            if self._state != "held":
                return False
            self._state = "running"
            return True

    def release(self, *, only_if_not_started: bool = False) -> None:
        with self._lock:
            if self._state == "released" or (only_if_not_started and self._state == "running"):
                return
            self._state = "released"
            if self._global:
                _SLOTS.release()
            _CALLERS.leave(self._caller)


# --------------------------------------------------------------------------- the route


@router.post(
    "/api/audit/external",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.ExternalAuditReport,
    openapi_extra=_BODY,
)
async def audit_external_route(
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
):
    """Audits a release someone else made: its CSV, its data sheet, and the source if you hold it.

    Multipart fields: `release` (CSV, required, at most 25 MB), `sheet` (JSON, optional, at most
    1 MB) and `source` (CSV, optional, at most 25 MB); at most 52 MB and 3 parts in all, and at most
    200 000 rows and 500 columns per table (refused, never subsampled). A SynthProof Privacy Data
    Sheet (or a Croissant record carrying one) gets the release-boundary audit and the channel
    report; other JSON is reported as not recognised. With the source: exact row count, source
    extremes reproduced (column, side and whether at most `rare_threshold` people hold it, never
    the value), per-column value-set copying and private singletons released. No chance control
    and no public range exist for an arbitrary upload, and the response says so.

    The source is read in memory, analysed and dropped: never stored, logged or echoed.
    """
    caller = limit_key(request, actor)
    ctx.rate_limiter.check(caller + ":audit")
    require_multipart(request)  # a 415 costs no slot
    if _CALLERS.try_enter(caller) is not None:
        raise HTTPException(429, ONE_AT_A_TIME, headers=RETRY_AFTER)
    slot = _Slot(caller)
    try:
        # The body read has its own deadline and caps (memory_form); the global slot is taken
        # only once the body has arrived, so a slow upload never holds one.
        form = await read_form_in_memory(
            request,
            caller=caller,
            limits=LIMITS,
            required={"release"},
            file_fields=FILE_FIELDS,
            max_total=MAX_TOTAL_BYTES,
            max_parts=MAX_PARTS,
        )
        if not _SLOTS.acquire(blocking=False):
            raise HTTPException(429, BUSY, headers=RETRY_AFTER)
        slot.took_global()
        with anyio.fail_after(TIMEOUT_S):

            def work() -> Dict[str, Any]:
                if not slot.start():
                    raise HTTPException(503, TOO_SLOW)
                try:
                    return _compute(form)
                except HTTPException:
                    raise
                except Exception:
                    raise HTTPException(400, "Could not audit this release.") from None
                finally:
                    slot.release()

            return await anyio.to_thread.run_sync(work, abandon_on_cancel=True)
    except TimeoutError:
        raise HTTPException(503, TOO_SLOW) from None
    finally:
        # Only when the worker never started (the form failed, or the timeout fired first);
        # a running worker gives its own slot back when it returns.
        slot.release(only_if_not_started=True)
