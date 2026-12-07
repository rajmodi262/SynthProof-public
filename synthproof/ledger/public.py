"""The only way a ledger entry leaves the service: no seed, and no oracle for one.

docs/design/PUBLIC_RELEASE_BOUNDARY.md D5: a run seed is never recorded or published, because a
published seed lets an adversary replay the release on both neighbouring tables and see which
one matches. `Ledger.append` stops new entries from recording one. Entries written before that
fix (from 5f6277b, 2026-08-14) still hold the real seed inside their hashed, signed bytes, and
cannot be rewritten without breaking the chain, so they are redacted here, in OUTPUT only.

Redacting the seed field is not enough for such a LEGACY entry. Its hash is SHA-256 over
`canonical_bytes`, which covers entry_id, prev_hash, timestamp, dataset_id, run_id,
mechanism_name, sensitivity, noise_scale, eps_spent, delta, seed and actor. Every one of those
except the seed used to be displayed, sensitivity and noise_scale are always the 1.0 defaults,
and console seeds are often short (an operator types one, and the API default was the public
value 0 before 81bd0a9). Displayed fields plus the hash were therefore an offline oracle: try
seeds until the hash matches. A legacy entry's `entry_id` is a uuid4 (122 random bits) that no
other response carries, so withholding it removes the oracle for its own hash and for every hash
downstream of it, which all depend on that one. The hash itself is withheld too, as defence in
depth. Later entries' `prev_hash` and the ledger head are shown as stored: without the entry_id
they cannot be recomputed from candidate seeds.

The 32 hex characters of signature that are shown are the first 16 bytes of the Ed25519 `R`
value; a partial signature cannot be checked against a candidate message.
"""

import re
from typing import Any, Dict, List

from synthproof.ledger.types import SEED_NOT_RECORDED, LedgerEntry

# `_seed<n>` as the pre-fix writers appended it to a run id (n may be negative in principle).
SEED_IN_RUN_ID = re.compile(r"_seed-?\d+")

WITHHELD_HASH = "withheld"


def redact_run_id(run_id: str) -> str:
    """`run_id` without any `_seed<n>` part.

    'pairwise_eps1.0_seed7_dpdomain' becomes 'pairwise_eps1.0_dpdomain'.
    """
    return SEED_IN_RUN_ID.sub("", run_id)


def is_legacy(entry: LedgerEntry) -> bool:
    """True for an entry written before the fix, which still stores a real seed."""
    return entry.seed != SEED_NOT_RECORDED


def public_entry(entry: LedgerEntry, position: int) -> Dict[str, Any]:
    """`entry` as any response may show it; `position` is its 1-based place in the chain.

    Returns the key set of `synthproof.api.schemas.LedgerEntry`. `seed` is always None and
    `withheld` names every field that is not shown as stored. A legacy entry also withholds its
    entry_id (shown as 'withheld-<position>', unique within one listing) and its hash.
    """
    run_id = redact_run_id(entry.run_id)
    withheld: List[str] = ["seed"]
    entry_id = entry.entry_id
    entry_hash = entry.compute_hash()
    if is_legacy(entry):
        if run_id != entry.run_id:
            withheld.append("run_id")
        withheld += ["entry_id", "hash"]
        entry_id = f"withheld-{position}"
        entry_hash = WITHHELD_HASH
    return {
        "entry_id": entry_id,
        "prev_hash": entry.prev_hash,
        "hash": entry_hash,
        "timestamp": entry.timestamp,
        "dataset_id": entry.dataset_id,
        "run_id": run_id,
        "mechanism_name": entry.mechanism_name,
        "eps_spent": entry.eps_spent,
        "delta": entry.delta,
        "seed": None,
        "actor": entry.actor,
        "signature": entry.signature[:32],
        "withheld": withheld,
    }
