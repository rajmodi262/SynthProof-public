"""Release history: each completed release, kept for its owner to list, reopen and download.

WHY (F2, tracker E04/U02, 2026-11). A finished release lived only in the console tab that ran
it: a refresh lost the synthetic table, the signed sheet and the capsule, and there was no way
to put two releases side by side. This store keeps the RELEASE, and only the release.

WHAT IS STORED, by construction. `ReleaseArtifacts.build(owner, sheet, synthetic_df, charge)`
is the only constructor and takes no done frame, so nothing computed from real records can
reach it: no cloud projection of the fit split, no real histograms or correlations, no audit or
attack internals, no spends, no `sample_records`, no measurement the sheet does not publish. It
stores the signed sheet (deep-copied), the channel report recomputed from that sheet, the
synthetic CSV (`to_csv(index=False)`), the capsule generated ONCE from the same DataFrame, and
a summary read off the sheet plus the ledger charge. It refuses a sheet with a seed set (D5)
and a sheet whose signature does not verify. It never sees the uploaded table.

WHERE IT IS STORED. Two backends side by side: an in-memory OrderedDict, always present, and
SQLite when SYNTHPROOF_RELEASE_DB is set (SYNTHPROOF_LEDGER_DB never implies it). A release goes
to SQLite only when durable storage is configured AND its sheet's `domain_source` is not
'inferred-nonprivate' AND no recomputed channel has verdict 'leak'. Otherwise it is kept in
memory only and is lost on restart: with an inferred domain the synthetic CSV can hold verbatim
private categories or codes (G01/RB6), and writing those to disk would store the private data
in substance.

BOUNDS. Per owner, across both backends: at most `keep` releases and `max_bytes` of artefacts.
A new release evicts the owner's OWN oldest releases, in the same transaction. Per backend, a
total ceiling: past it the new release is REFUSED (stored false, with a note), and no other
owner's release is ever evicted. A single release larger than the per-owner quota is not stored.

ACCESS. `get(owner, id)` and `list(owner)` are the only reads; another owner's id answers the
same as a missing one. Ids are `rel_` + 32 hex characters from `secrets.token_hex`, validated
before any lookup. No filesystem path ever comes from a request. Records are immutable: a
download re-serves stored bytes, charges nothing and reveals nothing new.

Nothing here logs, and every error text is fixed.
"""

import copy
import csv
import hmac
import io
import itertools
import json
import re
import secrets
import sqlite3
import threading
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional

RELEASE_ID = re.compile(r"^rel_[0-9a-f]{32}$")
MB = 1024 * 1024

KEEP_DEFAULT = 20  # SYNTHPROOF_RELEASE_KEEP: releases per owner
MAX_MB_DEFAULT = 64  # SYNTHPROOF_RELEASE_MAX_MB: artefact megabytes per owner
TOTAL_MB_MEMORY_DEFAULT = 256  # SYNTHPROOF_RELEASE_TOTAL_MB: the in-memory backend's ceiling
TOTAL_MB_DURABLE_DEFAULT = 4096  # SYNTHPROOF_RELEASE_DB_TOTAL_MB: the SQLite backend's ceiling
PREVIEW_ROWS = 100

VERDICTS = ("leak", "unverifiable", "outside", "inside", "withheld")

NOTE_DURABLE = "Saved to release history."
NOTE_MEMORY_ONLY_STORE = (
    "Saved to release history in memory: this service keeps no release on disk, so it is lost "
    "when the service restarts."
)
NOTE_INFERRED = (
    "Kept in memory only: its category lists or codes were read from your table, so it is not "
    "written to disk."
)
NOTE_LEAK = (
    "Kept in memory only: a boundary check found a channel published outside epsilon, so it is "
    "not written to disk."
)
NOTE_BARE = "Not saved: release history needs a console session or a per-user key."
NOTE_FULL = "The release store is full; download your release from this page now."
NOTE_TOO_LARGE = (
    "Not saved: this release is larger than the history keeps for one owner; download it from "
    "this page now."
)
NOTE_REFUSED = "Not saved: this release could not be stored; download it from this page now."

SCHEMA_SQL = (
    """CREATE TABLE IF NOT EXISTS releases (
  release_id TEXT PRIMARY KEY, owner TEXT NOT NULL, created_at TEXT NOT NULL,
  summary_json TEXT NOT NULL, sheet_json TEXT NOT NULL, channels_json TEXT NOT NULL,
  synthetic_csv BLOB NOT NULL, capsule_html BLOB NOT NULL, bytes INTEGER NOT NULL
)""",
    "CREATE INDEX IF NOT EXISTS releases_owner ON releases(owner, created_at)",
)


class ReleaseRefused(ValueError):
    """`ReleaseArtifacts.build` will not store this sheet. The message is a fixed string."""


def valid_release_id(release_id: Any) -> bool:
    return isinstance(release_id, str) and bool(RELEASE_ID.match(release_id))


def persistence_class(sheet_domain_source: Optional[str], channels: List[Mapping[str, Any]]) -> str:
    """'durable' when a release MAY be written to disk, else 'memory' (see the module docstring).

    A missing domain_source counts as inferred: fail closed.
    """
    if (sheet_domain_source or "inferred-nonprivate") == "inferred-nonprivate":
        return "memory"
    if any(c.get("verdict") == "leak" for c in channels):
        return "memory"
    return "durable"


def _verdict_counts(channels: List[Mapping[str, Any]]) -> Dict[str, int]:
    counts = {v: 0 for v in VERDICTS}
    for c in channels:
        v = c.get("verdict")
        if v in counts:
            counts[v] += 1
    return counts


def _float_or_none(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def summary_from_sheet(
    sheet: Mapping[str, Any],
    channels: List[Mapping[str, Any]],
    *,
    columns: List[str],
    charge_entry: Any,
    target_eps: Optional[float],
) -> Dict[str, Any]:
    """The list row of a release: fields the signed sheet publishes, the verdict counts of its
    recomputed channels, and the ledger charge. `release_id`, `created_at`, `bytes` and
    `persisted` are filled in when it is stored. Nothing else goes in."""
    raw_ev = sheet.get("evaluation")
    ev: Mapping[str, Any] = raw_ev if isinstance(raw_ev, Mapping) else {}
    return {
        "release_id": None,
        "created_at": None,
        "dataset_name": str(sheet.get("dataset_name") or ""),
        "mechanism": str(sheet.get("mechanism") or ""),
        "num_rows": int(sheet.get("num_rows") or 0),
        "columns": [str(c) for c in columns],
        "delta": _float_or_none(sheet.get("delta")),
        "target_eps": _float_or_none(target_eps),
        "total_proved_eps": _float_or_none(sheet.get("total_proved_eps")),
        "total_audited_eps": _float_or_none(sheet.get("total_audited_eps")),
        "audit_ceiling": _float_or_none(sheet.get("audit_ceiling")),
        "domain_source": str(sheet.get("domain_source") or "inferred-nonprivate"),
        # From the sheet only: its evaluation block is part of the signed release (channel C6).
        "evaluation": {
            k: _float_or_none(ev.get(k))
            for k in ("tstr_f1", "trtr_f1", "mia_auc", "correlation_error")
        },
        "verdicts": _verdict_counts(channels),
        "eps_charged": _float_or_none(getattr(charge_entry, "eps_spent", None)),
        "ledger_entry_id": str(getattr(charge_entry, "entry_id", "") or ""),
        "bytes": 0,
        "persisted": None,
    }


@dataclass(frozen=True)
class ReleaseArtifacts:
    """One release's artefacts, ready to store. Build it with `ReleaseArtifacts.build` only."""

    owner: str
    summary: Dict[str, Any]
    sheet_json: bytes
    channels_json: bytes
    synthetic_csv: bytes
    capsule_html: bytes
    persistence: str  # 'durable' | 'memory': where it MAY go (persistence_class)

    @property
    def nbytes(self) -> int:
        return (
            len(self.sheet_json)
            + len(self.channels_json)
            + len(self.synthetic_csv)
            + len(self.capsule_html)
        )

    @classmethod
    def build(
        cls,
        owner: str,
        sheet: Mapping[str, Any],
        synthetic_df,
        charge_entry,
        *,
        target_eps: Optional[float] = None,
    ) -> "ReleaseArtifacts":
        """The single constructor. Takes no done frame (see the module docstring).

        `target_eps` is the epsilon the requester asked for: their own input, not derived from
        the data, and the one release parameter the sheet does not carry.
        Raises ReleaseRefused for a sheet with a seed set, unsigned, or whose signature does
        not verify against its own key.
        """
        from synthproof.api.sse import dumps
        from synthproof.audit.channels import cached_evidence, channel_report
        from synthproof.capsule.generator import generate_capsule_html
        from synthproof.ledger import signing

        # Deep copy, then the same JSON normalisation the done frame is sent with (numpy
        # scalars as numbers, non-finite as null), so the stored sheet is the one the
        # requester received.
        sheet_copy = json.loads(dumps(copy.deepcopy(dict(sheet))))
        if sheet_copy.get("seed") is not None:
            raise ReleaseRefused("A sheet that publishes its seed is never stored.")
        if not sheet_copy.get("signature") or not sheet_copy.get("public_key"):
            raise ReleaseRefused("An unsigned sheet is never stored.")
        try:
            signing.verify_datasheet(
                sheet_copy, public_key=signing.public_key_from_hex(str(sheet_copy["public_key"]))
            )
        except Exception:
            raise ReleaseRefused(
                "A sheet whose signature does not verify is never stored."
            ) from None

        channels = [r.to_dict() for r in channel_report(sheet_copy, cached_evidence())]
        channels = json.loads(dumps({"c": channels}))["c"]
        columns = [str(c) for c in synthetic_df.columns]
        # One DataFrame for both: the CSV and the capsule are never re-parsed, so their records
        # agree cell for cell ('01' stays '01', 'NA' stays 'NA').
        synthetic_csv = synthetic_df.to_csv(index=False).encode("utf-8")
        capsule_html = generate_capsule_html(sheet_copy, synthetic_df).encode("utf-8")
        summary = summary_from_sheet(
            sheet_copy,
            channels,
            columns=columns,
            charge_entry=charge_entry,
            target_eps=target_eps,
        )
        return cls(
            owner=owner,
            summary=summary,
            sheet_json=json.dumps(sheet_copy, indent=2, allow_nan=False).encode("utf-8"),
            channels_json=json.dumps(channels, allow_nan=False).encode("utf-8"),
            synthetic_csv=synthetic_csv,
            capsule_html=capsule_html,
            persistence=persistence_class(sheet_copy.get("domain_source"), channels),
        )


@dataclass(frozen=True)
class StoredRelease:
    """A stored release as the routes read it. Immutable."""

    release_id: str
    owner: str
    created_at: str
    summary: Dict[str, Any]
    sheet_json: bytes
    channels_json: bytes
    synthetic_csv: bytes
    capsule_html: bytes
    nbytes: int

    @property
    def sheet(self) -> Dict[str, Any]:
        return json.loads(self.sheet_json)

    @property
    def channels(self) -> List[Dict[str, Any]]:
        return json.loads(self.channels_json)

    def preview(self, rows: int = PREVIEW_ROWS) -> Dict[str, Any]:
        """The CSV's header and first rows, as the strings the file holds (csv module: no type
        coercion, so '01' and 'NA' read as written)."""
        reader = csv.reader(io.StringIO(self.synthetic_csv.decode("utf-8")))
        head = next(reader, [])
        return {"columns": head, "rows": [list(r) for r in itertools.islice(reader, rows)]}


def _row_to_release(row) -> StoredRelease:
    summary = json.loads(row["summary_json"])
    return StoredRelease(
        release_id=row["release_id"],
        owner=row["owner"],
        created_at=row["created_at"],
        summary=summary,
        sheet_json=row["sheet_json"].encode("utf-8"),
        channels_json=row["channels_json"].encode("utf-8"),
        synthetic_csv=bytes(row["synthetic_csv"]),
        capsule_html=bytes(row["capsule_html"]),
        nbytes=int(row["bytes"]),
    )


def _same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _not_stored(note: str) -> Dict[str, Any]:
    return {"stored": False, "release_id": None, "persisted": None, "note": note}


def _note(art: "ReleaseArtifacts", target: str) -> str:
    """Why a stored release is where it is."""
    if target == "durable":
        return NOTE_DURABLE
    if art.persistence == "memory":
        if art.summary.get("domain_source") == "inferred-nonprivate":
            return NOTE_INFERRED
        return NOTE_LEAK
    return NOTE_MEMORY_ONLY_STORE


class ReleaseStore:
    """The release history of one AppContext (see the module docstring)."""

    def __init__(
        self,
        path: Optional[str] = None,
        *,
        keep: int = KEEP_DEFAULT,
        max_bytes: int = MAX_MB_DEFAULT * MB,
        total_bytes: Optional[int] = None,
        durable_total_bytes: Optional[int] = None,
    ):
        if path in ("", ":memory:"):
            path = None
        self.path = path
        self.keep = int(keep)
        self.max_bytes = int(max_bytes)
        self.total_bytes = int(
            total_bytes if total_bytes is not None else TOTAL_MB_MEMORY_DEFAULT * MB
        )
        self.durable_total_bytes = int(
            durable_total_bytes
            if durable_total_bytes is not None
            else TOTAL_MB_DURABLE_DEFAULT * MB
        )
        for name, value in (
            ("keep", self.keep),
            ("max_bytes", self.max_bytes),
            ("total_bytes", self.total_bytes),
            ("durable_total_bytes", self.durable_total_bytes),
        ):
            if value <= 0:
                raise ValueError(f"ReleaseStore {name} must be positive.")
        self._lock = threading.RLock()
        self._memory: "OrderedDict[str, StoredRelease]" = OrderedDict()
        self._last_created: Optional[datetime] = None
        if self.path is not None:
            with self._connect() as conn:
                for stmt in SCHEMA_SQL:
                    conn.execute(stmt)

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "ReleaseStore":
        """SYNTHPROOF_RELEASE_DB, _KEEP, _MAX_MB, _TOTAL_MB and _DB_TOTAL_MB. A malformed value
        stops the service rather than half-working."""

        def positive(name: str, default: int) -> int:
            raw = (env.get(name) or "").strip()
            if not raw:
                return default
            try:
                value = int(raw)
            except ValueError:
                value = 0
            if value <= 0:
                raise ValueError(f"{name} must be a positive whole number, got {raw!r}.")
            return value

        return cls(
            (env.get("SYNTHPROOF_RELEASE_DB") or "").strip() or None,
            keep=positive("SYNTHPROOF_RELEASE_KEEP", KEEP_DEFAULT),
            max_bytes=positive("SYNTHPROOF_RELEASE_MAX_MB", MAX_MB_DEFAULT) * MB,
            total_bytes=positive("SYNTHPROOF_RELEASE_TOTAL_MB", TOTAL_MB_MEMORY_DEFAULT) * MB,
            durable_total_bytes=positive("SYNTHPROOF_RELEASE_DB_TOTAL_MB", TOTAL_MB_DURABLE_DEFAULT)
            * MB,
        )

    # ------------------------------------------------------------------ configuration

    @property
    def durable(self) -> bool:
        return self.path is not None

    def _connect(self):
        assert self.path is not None
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return _Closing(conn)

    def _now(self) -> str:
        """Strictly increasing creation times, so 'oldest' is never a tie."""
        now = datetime.now(timezone.utc)
        if self._last_created is not None and now <= self._last_created:
            now = self._last_created + timedelta(microseconds=1)
        self._last_created = now
        return now.isoformat(timespec="microseconds")

    # ------------------------------------------------------------------ write

    def put(self, art: ReleaseArtifacts) -> Dict[str, Any]:
        """Stores `art` for its owner and returns the ReleaseRef the done frame carries."""
        nbytes = art.nbytes
        if nbytes > self.max_bytes:
            return _not_stored(NOTE_TOO_LARGE)
        target = "durable" if (self.durable and art.persistence == "durable") else "memory"
        with self._lock:
            release_id = "rel_" + secrets.token_hex(16)
            created_at = self._now()
            summary = {
                **art.summary,
                "release_id": release_id,
                "created_at": created_at,
                "bytes": nbytes,
                "persisted": target,
            }
            record = StoredRelease(
                release_id=release_id,
                owner=art.owner,
                created_at=created_at,
                summary=summary,
                sheet_json=art.sheet_json,
                channels_json=art.channels_json,
                synthetic_csv=art.synthetic_csv,
                capsule_html=art.capsule_html,
                nbytes=nbytes,
            )
            if self.durable:
                with self._connect() as conn:
                    evict = self._write_durable(conn, record, target)
            else:
                evict = self._plan(record, target, None)
            if evict is None:
                return _not_stored(NOTE_FULL)
            for item in evict:
                if item[3] == "memory":
                    self._memory.pop(item[1], None)
            if target == "memory":
                self._memory[release_id] = record
        note = _note(art, target)
        return {"stored": True, "release_id": release_id, "persisted": target, "note": note}

    def _plan(self, record: StoredRelease, target: str, conn) -> Optional[List[tuple]]:
        """The owner's own releases to evict for `record`, oldest first; None when the target
        backend's ceiling would still be passed (refuse, evict nothing)."""
        owner, nbytes = record.owner, record.nbytes
        mine = [
            (r.created_at, r.release_id, r.nbytes, "memory")
            for r in self._memory.values()
            if _same(r.owner, owner)
        ]
        if conn is not None:
            mine += [
                (row["created_at"], row["release_id"], int(row["bytes"]), "durable")
                for row in conn.execute(
                    "SELECT release_id, created_at, bytes FROM releases WHERE owner=?", (owner,)
                )
            ]
        mine.sort()
        count, held = len(mine), sum(m[2] for m in mine)
        evict: List[tuple] = []
        for item in mine:
            if count + 1 <= self.keep and held + nbytes <= self.max_bytes:
                break
            evict.append(item)
            count, held = count - 1, held - item[2]
        # The target backend's ceiling, after the owner's own evictions. Past it: refuse.
        freed = sum(e[2] for e in evict if e[3] == target)
        if target == "durable":
            row = conn.execute("SELECT COALESCE(SUM(bytes), 0) FROM releases").fetchone()
            total, limit = int(row[0]), self.durable_total_bytes
        else:
            total, limit = sum(r.nbytes for r in self._memory.values()), self.total_bytes
        return None if total - freed + nbytes > limit else evict

    def _write_durable(self, conn, record: StoredRelease, target: str) -> Optional[List[tuple]]:
        """Plans, evicts and inserts in ONE `BEGIN IMMEDIATE` transaction (serialised across
        connections and processes sharing the file). Memory evictions are the caller's."""
        conn.execute("BEGIN IMMEDIATE")
        try:
            evict = self._plan(record, target, conn)
            if evict is None:
                conn.execute("ROLLBACK")
                return None
            for item in evict:
                if item[3] == "durable":
                    conn.execute(
                        "DELETE FROM releases WHERE release_id=? AND owner=?",
                        (item[1], record.owner),
                    )
            if target == "durable":
                conn.execute(
                    "INSERT INTO releases (release_id, owner, created_at, summary_json, "
                    "sheet_json, channels_json, synthetic_csv, capsule_html, bytes) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.release_id,
                        record.owner,
                        record.created_at,
                        json.dumps(record.summary, allow_nan=False),
                        record.sheet_json.decode("utf-8"),
                        record.channels_json.decode("utf-8"),
                        sqlite3.Binary(record.synthetic_csv),
                        sqlite3.Binary(record.capsule_html),
                        record.nbytes,
                    ),
                )
            conn.execute("COMMIT")
            return evict
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise

    # ------------------------------------------------------------------ reads (the only two)

    def get(self, owner: str, release_id: str) -> Optional[StoredRelease]:
        """The release, only for its owner. None for a malformed, missing or foreign id."""
        if not valid_release_id(release_id) or not isinstance(owner, str):
            return None
        with self._lock:
            rec = self._memory.get(release_id)
            if rec is not None:
                return rec if _same(rec.owner, owner) else None
            if not self.durable:
                return None
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT * FROM releases WHERE release_id=? AND owner=?", (release_id, owner)
                ).fetchone()
        return _row_to_release(row) if row is not None else None

    def list(self, owner: str) -> List[Dict[str, Any]]:
        """The owner's release summaries, newest first."""
        with self._lock:
            out = [dict(r.summary) for r in self._memory.values() if _same(r.owner, owner)]
            if self.durable:
                with self._connect() as conn:
                    out += [
                        json.loads(row["summary_json"])
                        for row in conn.execute(
                            "SELECT summary_json FROM releases WHERE owner=?", (owner,)
                        )
                    ]
        out.sort(key=lambda s: s["created_at"], reverse=True)
        return out

    # Convenience reads, each through `get`.
    def csv(self, owner: str, release_id: str) -> Optional[bytes]:
        rec = self.get(owner, release_id)
        return rec.synthetic_csv if rec is not None else None

    def capsule(self, owner: str, release_id: str) -> Optional[bytes]:
        rec = self.get(owner, release_id)
        return rec.capsule_html if rec is not None else None

    def sheet_bytes(self, owner: str, release_id: str) -> Optional[bytes]:
        rec = self.get(owner, release_id)
        return rec.sheet_json if rec is not None else None

    def policy_note(self) -> str:
        where = (
            "on disk (SYNTHPROOF_RELEASE_DB), except as below"
            if self.durable
            else "in memory only, so they are lost when this service restarts"
        )
        return (
            f"Releases are kept {where}. Each owner keeps at most {self.keep} releases and "
            f"{self.max_bytes // MB} MB; a new release evicts that owner's own oldest ones, never "
            "anyone else's, and when the store is full a new release is not saved. A release whose "
            "category lists or codes were read from the table, or with a channel the boundary "
            "check reads as a leak, is kept in memory only and never written to disk."
        )


class _Closing:
    """A sqlite3 connection as a context manager that CLOSES it (sqlite3's own only commits)."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def __enter__(self) -> sqlite3.Connection:
        return self.conn

    def __exit__(self, *exc) -> None:
        self.conn.close()
