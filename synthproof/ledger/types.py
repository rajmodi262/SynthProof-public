"""Data structures and serialization for the append-only cryptographic ledger."""

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

# What every new ledger entry stores in its `seed` column (docs/design/PUBLIC_RELEASE_BOUNDARY.md
# D5: an operator's run seed is never recorded). The column and `canonical_bytes` keep the field,
# so entries written before 2026-11 -- which hold a real seed inside their hash and signature --
# still verify byte for byte. -1 is never a real seed: `Ledger.append` overwrites whatever a
# caller passes, and NumPy refuses negative seeds.
SEED_NOT_RECORDED: int = -1


@dataclass(frozen=True)
class LedgerEntry:
    """Represents a single immutable, hash-chained spend record in the privacy ledger."""

    entry_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    prev_hash: str = "0" * 64
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    dataset_id: str = "default_dataset"
    run_id: str = "default_run"
    mechanism_name: str = "gaussian"
    sensitivity: float = 1.0
    noise_scale: float = 1.0
    eps_spent: float = 0.0
    delta: float = 1e-5
    seed: int = SEED_NOT_RECORDED  # never a run seed on a new entry; see SEED_NOT_RECORDED
    actor: str = "synthproof_system"
    signature: str = ""

    def canonical_bytes(self) -> bytes:
        """Produces deterministic, canonical JSON representation for hashing and signing."""
        data = {
            "entry_id": self.entry_id,
            "prev_hash": self.prev_hash,
            "timestamp": self.timestamp,
            "dataset_id": self.dataset_id,
            "run_id": self.run_id,
            "mechanism_name": self.mechanism_name,
            "sensitivity": f"{self.sensitivity:.8f}",
            "noise_scale": f"{self.noise_scale:.8f}",
            "eps_spent": f"{self.eps_spent:.8f}",
            "delta": f"{self.delta:.8e}",
            "seed": self.seed,
            "actor": self.actor,
        }
        return json.dumps(data, sort_keys=True).encode("utf-8")

    def compute_hash(self) -> str:
        """Computes SHA-256 digest of canonical bytes."""
        return hashlib.sha256(self.canonical_bytes()).hexdigest()
