"""Release history routes: list, reopen and download your own completed releases (F2, E04/U02).

Every endpoint authenticates and is owner-only. The owner is `context.request_owner`: the
principal with per-user keys, the principal plus a hash of `X-SynthProof-Session` on an
unauthenticated or shared-key service. A bare shared principal (no session) has no history.

The id is validated (`^rel_[0-9a-f]{32}$`) before any lookup, and a malformed id, a missing one
and another owner's all answer the same 404. No path comes from the request: download
filenames are built from the validated id alone. Downloads serve the exact bytes stored when
the release completed, as attachments, with `Cache-Control: no-store` (plus the global nosniff
and frame headers); the capsule is also sandboxed by its own Content-Security-Policy. A
download charges nothing and reveals nothing the release did not already publish.
"""

from typing import Any, Dict, Union

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response

from synthproof.api import schemas
from synthproof.api.context import AppContext, get_context, get_owner, is_bare_shared
from synthproof.api.releases import MB, NOTE_BARE, StoredRelease, valid_release_id

router = APIRouter()

NOT_FOUND = "No such release here, or it is not yours."
NO_STORE = {"Cache-Control": "no-store"}
NOT_FOUND_RESPONSE: Dict[Union[int, str], Dict[str, Any]] = {404: {"description": NOT_FOUND}}


def _release(ctx: AppContext, owner: str, release_id: str) -> StoredRelease:
    if not valid_release_id(release_id) or is_bare_shared(owner):
        raise HTTPException(404, NOT_FOUND, headers=NO_STORE)
    rec = ctx.releases.get(owner, release_id)
    if rec is None:
        raise HTTPException(404, NOT_FOUND, headers=NO_STORE)
    return rec


def _attachment(body: bytes, media_type: str, filename: str, extra=None) -> Response:
    headers = {
        **NO_STORE,
        "Content-Disposition": f'attachment; filename="{filename}"',
        **(extra or {}),
    }
    return Response(content=body, media_type=media_type, headers=headers)


@router.get("/api/releases", response_model=schemas.ReleaseList)
def list_releases(
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """Your own completed releases, newest first, with the store's policy.

    Each release is kept for its owner only. Without SYNTHPROOF_RELEASE_DB they live in memory
    and are lost on restart; with it, a release is written to disk unless its domain was read
    from the table or a channel reads as a leak, which stay in memory only.
    """
    store = ctx.releases
    note = store.policy_note()
    if is_bare_shared(owner):
        releases: list = []
        note = f"{NOTE_BARE} {note}"
    else:
        releases = store.list(owner)
    payload = {
        "releases": releases,
        "durable": store.durable,
        "keep_per_principal": store.keep,
        "max_mb_per_principal": store.max_bytes // MB,
        "note": note,
    }
    return Response(
        content=schemas.ReleaseList.model_validate(payload).model_dump_json(),
        media_type="application/json",
        headers=NO_STORE,
    )


@router.get(
    "/api/releases/{release_id}",
    response_model=schemas.ReleaseRecord,
    responses=NOT_FOUND_RESPONSE,
)
def get_release(
    release_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """One of your releases: its summary, signed sheet, channel report and first 100 rows."""
    rec = _release(ctx, owner, release_id)
    payload = {
        "summary": rec.summary,
        "sheet": rec.sheet,
        "channels": rec.channels,
        "preview": rec.preview(),
    }
    return Response(
        content=schemas.ReleaseRecord.model_validate(payload).model_dump_json(),
        media_type="application/json",
        headers=NO_STORE,
    )


@router.get(
    "/api/releases/{release_id}/synthetic.csv",
    response_class=Response,
    responses={200: {"content": {"text/csv": {}}}, **NOT_FOUND_RESPONSE},
)
def download_csv(
    release_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """The synthetic table, as stored. Values are not altered: a cell that begins with '=' is
    served as written, so open it in a spreadsheet with care (docs/API.md)."""
    rec = _release(ctx, owner, release_id)
    return _attachment(
        rec.synthetic_csv, "text/csv; charset=utf-8", f"{rec.release_id}_synthetic.csv"
    )


@router.get(
    "/api/releases/{release_id}/sheet.json",
    response_class=Response,
    responses={200: {"content": {"application/json": {}}}, **NOT_FOUND_RESPONSE},
)
def download_sheet(
    release_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """The signed Privacy Data Sheet, the exact bytes stored. Verify it with its public key."""
    rec = _release(ctx, owner, release_id)
    return _attachment(rec.sheet_json, "application/json", f"{rec.release_id}_sheet.json")


@router.get(
    "/api/releases/{release_id}/capsule.html",
    response_class=Response,
    responses={200: {"content": {"text/html": {}}}, **NOT_FOUND_RESPONSE},
)
def download_capsule(
    release_id: str,
    owner: str = Depends(get_owner),
    ctx: AppContext = Depends(get_context),
):
    """The self-verifying capsule, generated once when the release was stored, from the same
    table as the CSV. Served as an attachment under `Content-Security-Policy: sandbox`."""
    rec = _release(ctx, owner, release_id)
    return _attachment(
        rec.capsule_html,
        "text/html; charset=utf-8",
        f"{rec.release_id}_capsule.html",
        {"Content-Security-Policy": "sandbox"},
    )
