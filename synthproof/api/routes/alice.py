"""Catch Alice (Door 1): the visitor plays the membership adversary against live releases.

The engine is `synthproof/game/alice.py`; this module only stores challenges and shapes
responses. The secret world of a challenge lives in a bounded, expiring in-memory store on the
app instance and is never in a response until the visitor has guessed; a challenge is consumed
by its guess.

Abuse limits, like the release routes: every endpoint that builds a release is authenticated (an
open service answers only its trusted network), counted by the per-principal rate limiter, and
a simulation is capped in trials and runs one at a time per instance.
"""

import threading
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from synthproof.api import schemas
from synthproof.api.context import AppContext, get_context, require_api_key
from synthproof.api.security import limit_key
from synthproof.audit.channels import cached_evidence, channel_report
from synthproof.audit.crc_evidence import cached_crc_evidence
from synthproof.game import alice as game

router = APIRouter()

_simulation_slot = threading.Semaphore(1)
_store_lock = threading.Lock()


def _store(request: Request) -> game.ChallengeStore:
    with _store_lock:
        store = getattr(request.app.state, "alice_store", None)
        if store is None:
            store = game.ChallengeStore()
            request.app.state.alice_store = store
        return store


class ChallengeRequest(BaseModel):
    publish: List[schemas.AliceChannel] = Field(
        default_factory=list,
        description="What the release publishes besides its synthetic table.",
        max_length=3,
    )


class ChallengeRef(BaseModel):
    challenge_id: str = Field(..., min_length=1, max_length=64)


class GuessRequest(ChallengeRef):
    guess: schemas.AliceWorld


class SimulateRequest(BaseModel):
    publish: List[schemas.AliceChannel] = Field(default_factory=list, max_length=3)
    trials: int = Field(100, ge=1, le=game.MAX_TRIALS)


def _limited(request: Request, ctx: AppContext, actor: str) -> None:
    ctx.rate_limiter.check(limit_key(request, actor))


def _missing() -> HTTPException:
    return HTTPException(
        404, "No such challenge: it expired (30 minutes), was already guessed, or never existed."
    )


@router.post("/api/alice/challenge", response_model=schemas.AliceChallenge)
def alice_challenge(
    req: ChallengeRequest,
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
) -> Dict[str, Any]:
    _limited(request, ctx, actor)
    ch = game.new_challenge(req.publish)
    view = game.public_view(ch)
    game.forget_table(ch)
    return {"challenge_id": _store(request).put(ch), **view}


@router.post("/api/alice/replay", response_model=schemas.AliceReplay)
def alice_replay(
    req: ChallengeRef,
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
) -> Dict[str, Any]:
    ch = _store(request).get(req.challenge_id)
    if ch is None:
        raise _missing()
    _limited(request, ctx, actor)
    try:
        return {"challenge_id": req.challenge_id, **game.replay(ch)}
    except game.ReplayRefused as exc:
        raise HTTPException(409, str(exc)) from None


@router.post("/api/alice/guess", response_model=schemas.AliceVerdict)
def alice_guess(
    req: GuessRequest, request: Request, _actor: str = Depends(require_api_key)
) -> Dict[str, Any]:
    ch = _store(request).pop(req.challenge_id)
    if ch is None:
        raise _missing()
    verdict = game.judge(ch, req.guess)
    ev = cached_evidence()
    return {
        "challenge_id": req.challenge_id,
        **verdict,
        "channels": [r.to_dict() for r in channel_report(verdict["sheet"], ev)],
        "configurations": ev["configurations"],
    }


@router.post("/api/alice/simulate", response_model=schemas.AliceSimulation)
def alice_simulate(
    req: SimulateRequest,
    request: Request,
    ctx: AppContext = Depends(get_context),
    actor: str = Depends(require_api_key),
) -> Dict[str, Any]:
    _limited(request, ctx, actor)
    if not _simulation_slot.acquire(blocking=False):
        raise HTTPException(
            429, "A simulation is already running on this server. Try again in a few seconds."
        )
    try:
        return game.simulate(req.publish, req.trials)
    finally:
        _simulation_slot.release()


@router.get("/api/alice/evidence", response_model=schemas.AliceEvidence)
def alice_evidence() -> Dict[str, Any]:
    ev = cached_evidence()
    record = game.checker_record(ev)
    return {
        "configurations": ev["configurations"],
        "channels": ev["channels"],
        "sources": ev["sources"],
        "checker": record["studies"],
        "missed": record["missed"],
        "over_flags": record["over_flags"],
        "proved_eps_min": record["proved_eps_min"],
        "proved_eps_max": record["proved_eps_max"],
    }


@router.get("/api/alice/real-releases", response_model=schemas.CrcEvidence)
def alice_real_releases() -> Dict[str, Any]:
    """W14e, for the finale: the same channels measured in releases made by others."""
    ev = cached_crc_evidence()
    if ev is None:
        raise HTTPException(status_code=404, detail="results/crc/ is not present on this server")
    return ev
