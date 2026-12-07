"""Ledger routes: read the chain, attack it, reset it.

`/api/ledger/tamper` and `/api/ledger/reset` exist to demonstrate that the chain is
tamper-EVIDENT, and they are destructive by design -- one rewrites a spend, the other deletes
the whole history. Against a file-backed ledger they would be unauthenticated remote
primitives for destroying audit records, which is why `_require_demo_ledger` refuses them
outside demo mode and on anything but an in-memory database -- and, since 2026-11 (D-RESET),
whenever per-principal budgets or per-user keys are configured: a reset would erase the spend a
cap is checked against, and a modify_eps tamper would lower it.
"""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

# Imported as a MODULE, not by name. `GLOBAL_LEDGER` is mutable process state, and
# `from state import GLOBAL_LEDGER` binds this module to whichever Ledger object existed at
# import time. tests/test_api_auth.py reloads the API to re-read the environment, which
# replaces that object -- and a by-name binding here would keep operating on the old ledger,
# so a tamper would be applied to one chain and verified against another. Nothing would fail
# loudly; the routes would just quietly describe a different ledger than the one under test.
from synthproof.api import schemas
from synthproof.api.context import AppContext, get_context, require_api_key
from synthproof.ledger.public import public_entry

router = APIRouter()

# --------------------------------------------------------------------------- ledger


@router.get(
    "/api/ledger",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.LedgerState,
)
def get_ledger(ctx: AppContext = Depends(get_context)):
    """Returns the budget ledger and the result of verifying its chain.

    `verified` is the live result of re-hashing every entry and checking the signed head, not
    a cached flag. The chain detects modification, insertion, reordering, replay and
    truncation; it does not defend against an adversary holding the signing key.

    An in-memory ledger signs with a per-process key; a file-backed one
    (SYNTHPROOF_LEDGER_DB) keeps its key in SYNTHPROOF_KEY_DIR, so its head verifies across
    restarts. Each entry carries its `actor` -- the principal whose API key made the spend -- and
    `eps_by_actor` sums the spend per principal (naive sum: an upper bound, not a composition).

    No entry ever shows a run seed: `seed` is always null and `run_id` has no `_seed<n>` part
    (docs/design/PUBLIC_RELEASE_BOUNDARY.md D5). An entry written before 2026-11 still stores
    its seed inside its hashed, signed bytes, so it is redacted in this response only: its
    `entry_id` reads `withheld-<position>` and its `hash` reads `withheld`, and `withheld` lists
    what is not shown as stored. Without its entry_id, a pre-fix entry's hash cannot be
    recomputed from this response, which is deliberate: the displayed fields plus that hash
    would let anyone brute-force a short seed. The stored chain is unchanged and `verified`
    still checks every entry; a holder of the database and key directory can verify it all.
    """
    entries = ctx.ledger.get_entries()
    by_actor: dict = {}
    for e in entries:
        by_actor[e.actor] = round(by_actor.get(e.actor, 0.0) + e.eps_spent, 4)
    return {
        "verified": ctx.ledger.verify(),
        "head": ctx.ledger.get_latest_hash(),
        "count": len(entries),
        "total_eps_spent": round(sum(e.eps_spent for e in entries), 4),
        "eps_by_actor": by_actor,
        # The ONLY serialiser of a ledger entry for any response (ledger/public.py): never a
        # seed, and for a pre-fix entry neither its entry_id nor its hash.
        "entries": [public_entry(e, i + 1) for i, e in enumerate(entries)],
    }


def _index_of(entries, entry_id) -> int:
    return next((i for i, e in enumerate(entries) if e.entry_id == entry_id), 0)


class TamperRequest(BaseModel):
    entry_id: Optional[str] = None
    eps_spent: float = 0.01
    attack_type: str = "modify_eps"  # modify_eps, truncate, corrupt_hash, corrupt_signature


@router.post(
    "/api/ledger/tamper",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.TamperResult,
)
def tamper(req: TamperRequest, ctx: AppContext = Depends(get_context)):
    """Runs an adversarial attack straight against the SQLite file, to show tamper-evidence."""
    ctx.require_demo_ledger()

    # Under the ledger lock (D-CHAIN): the direct SQL below must never interleave with a charge.
    with ctx.ledger.lock:
        entries = ctx.ledger.get_entries()
        if req.entry_id is not None and not any(
            str(e.entry_id) == str(req.entry_id) for e in entries
        ):
            raise HTTPException(404, f"Entry {req.entry_id!r} not found in ledger")

        if not entries:
            raise HTTPException(
                400, "Ledger is empty. Run a synthesis release first before executing attacks."
            )

        target_id = req.entry_id or entries[-1].entry_id

        with ctx.ledger_conn() as conn:
            if req.attack_type == "truncate":
                # Delete the most recent row while leaving the signed ledger_head intact
                conn.execute("DELETE FROM ledger_entries WHERE entry_id = ?", (target_id,))
                conn.commit()
                broken_from = len(entries) - 1
                attack_desc = (
                    "History Truncation: Deleted recent entry without updating the signed "
                    "ledger_head."
                )
            elif req.attack_type == "corrupt_hash":
                conn.execute(
                    "UPDATE ledger_entries SET hash = 'deadbeef00000000' WHERE entry_id = ?",
                    (target_id,),
                )
                conn.commit()
                broken_from = _index_of(entries, target_id)
                attack_desc = "Hash Corruption: Injected fraudulent row hash."
            elif req.attack_type == "corrupt_signature":
                conn.execute(
                    "UPDATE ledger_entries SET signature = '00' * 64 WHERE entry_id = ?",
                    (target_id,),
                )
                conn.commit()
                broken_from = _index_of(entries, target_id)
                attack_desc = "Signature Forgery: Corrupted cryptographic entry signature."
            else:
                # Default: modify_eps
                conn.execute(
                    "UPDATE ledger_entries SET eps_spent = ? WHERE entry_id = ?",
                    (req.eps_spent, target_id),
                )
                conn.commit()
                broken_from = _index_of(entries, target_id)
                attack_desc = (
                    f"Retroactive Spend Manipulation: Altered recorded epsilon to {req.eps_spent}."
                )

    valid, reason = ctx.ledger.verify_with_reason()
    return {
        "verified": valid,
        "reason": reason,
        "attack_type": req.attack_type,
        "attack_description": attack_desc,
        "tampered_entry": target_id,
        "broken_from_index": broken_from,
        "broken_count": len(entries) - broken_from if broken_from is not None else 1,
        # NOT "guarantee non-repudiation" -- that overstates what this construction does, and
        # contradicts ledger/signing.py, which records that anyone holding the private key can
        # rewrite the chain and re-sign it. Hash chaining plus a signed head makes tampering
        # DETECTABLE; it does not make it impossible, and it cannot bind a key to a person.
        "explanation": (
            "Hash chaining plus a signed head committing to (entry_count, tip_hash) makes "
            "this edit detectable. It is tamper-evident, not tamper-proof: a holder of the "
            "signing key could rewrite the chain and re-sign it."
        ),
    }


@router.post(
    "/api/ledger/reset",
    dependencies=[Depends(require_api_key)],
    response_model=schemas.LedgerReset,
)
def reset_ledger(ctx: AppContext = Depends(get_context)):
    """Clears the in-memory chain, so the tamper demo can be run again."""
    ctx.require_demo_ledger()
    with ctx.ledger.lock:
        ctx.ledger.clear()
    return {"verified": ctx.ledger.verify(), "head": ctx.ledger.get_latest_hash()}
