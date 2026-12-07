"""Hash-chained, signed privacy budget ledger.

SHA-256 chaining plus an Ed25519 signature over each entry, and a signed head committing to
(entry_count, tip_hash).

Deliberately NOT called "append-only". Hash chaining detects modification, insertion and
reordering, but a TRUNCATED chain is internally consistent -- dropping the last k entries,
including the ones recording an overspend, leaves something that verifies. The signed head is
what closes that, and the distinction is why the phrase is retired across this repository.

KEY CUSTODY. If no key is passed, one is generated in memory for this instance -- fine for a
demo, useless for a durable record, because signatures become unverifiable after restart. For
any real use pass a persistent key: `ledger.signing.keygen()` writes an Ed25519 keypair and
`load_private_key()` reads it back, which is what the CLI and `synthproof verify` use. F10 in
brutal_project_audit.md is closed; this docstring described it as open until 2026-08-23.
"""

import contextlib
import dataclasses
import sqlite3
import threading
from typing import Iterator, List, Optional

from cryptography.hazmat.primitives.asymmetric import ed25519

from synthproof.ledger.public import redact_run_id
from synthproof.ledger.types import SEED_NOT_RECORDED, LedgerEntry


class LedgerVerificationError(Exception):
    """Raised when ledger tamper verification fails."""

    pass


class BudgetExceeded(Exception):
    """A capped `append` refused: the actor's recorded spend plus this entry passes its cap."""

    def __init__(self, actor: str, spent: float, cap: float, requested: float):
        self.actor, self.spent, self.cap, self.requested = actor, spent, cap, requested
        super().__init__(
            f"{actor!r} has spent eps={spent:.4f} of a cap of {cap:g}; "
            f"this entry would add eps={requested:g}."
        )


class LedgerUnverifiable(Exception):
    """A capped `append` refused: the signed head does not match the chain, so the recorded
    spend cannot be trusted and no budget can be charged against it (fail closed)."""


# How long a connection waits for another writer's transaction before giving up (seconds).
BUSY_TIMEOUT_S = 30.0


class Ledger:
    """Hash-chained, signed store: SHA-256 chaining, Ed25519 per entry, plus a signed head."""

    def __init__(
        self, db_path: str = ":memory:", private_key: Optional[ed25519.Ed25519PrivateKey] = None
    ):
        self.db_path = db_path
        # Serialises every read and write that shares this instance's connection(s). An
        # in-memory ledger has ONE connection used from many threads (the API's request threads
        # and its job workers), and SQLite's own locking does not order Python-level
        # read-then-write sequences on a shared connection. Across connections and processes
        # (a durable file) `BEGIN IMMEDIATE` in `append` is what serialises check-and-insert.
        self._lock = threading.RLock()
        self._private_key = private_key or ed25519.Ed25519PrivateKey.generate()
        self._public_key = self._private_key.public_key()
        # Optional by design: an in-memory ledger holds ONE connection open for its whole
        # life (closing it would discard the database), while a file-backed one opens a
        # fresh connection per call. `_get_conn` is what resolves the two.
        self._conn: Optional[sqlite3.Connection]
        if self.db_path == ":memory:":
            self._conn = sqlite3.connect(
                ":memory:",
                check_same_thread=False,
                timeout=BUSY_TIMEOUT_S,
                isolation_level=None,
            )
            self._conn.row_factory = sqlite3.Row
        else:
            self._conn = None
        self._init_db()

    @property
    def lock(self) -> "threading.RLock":
        """The instance lock. Code that edits the tables directly (the API's tamper and reset
        demonstrations) takes it, so it never interleaves with a charge."""
        return self._lock

    def _get_conn(self) -> sqlite3.Connection:
        """The shared in-memory connection, or a NEW autocommit connection to the file.

        `isolation_level=None` leaves transactions to explicit BEGIN/COMMIT, so `append` can
        take the write lock (`BEGIN IMMEDIATE`) BEFORE it reads the actor's spend and the tip;
        Python's implicit transactions would only begin at the INSERT. `timeout` is how long a
        connection waits for another process's transaction.
        """
        if self._conn:
            return self._conn
        conn = sqlite3.connect(self.db_path, timeout=BUSY_TIMEOUT_S, isolation_level=None)
        conn.row_factory = sqlite3.Row
        return conn

    @contextlib.contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """A connection under the instance lock, closed afterwards unless it is the shared one."""
        with self._lock:
            conn = self._get_conn()
            try:
                yield conn
            finally:
                if conn is not self._conn:
                    conn.close()

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        """One `BEGIN IMMEDIATE` ... COMMIT under the instance lock; rolled back on any error."""
        with self._connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")

    def _init_db(self) -> None:
        with self._connection() as conn:
            self._create_tables(conn)

    @staticmethod
    def _create_tables(conn: sqlite3.Connection) -> None:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ledger_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id TEXT UNIQUE NOT NULL,
                prev_hash TEXT NOT NULL,
                hash TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                dataset_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                mechanism_name TEXT NOT NULL,
                sensitivity REAL NOT NULL,
                noise_scale REAL NOT NULL,
                eps_spent REAL NOT NULL,
                delta REAL NOT NULL,
                seed INTEGER NOT NULL,
                actor TEXT NOT NULL,
                signature TEXT NOT NULL
            )
        """)
        # SIGNED HEAD — what makes this ledger actually append-only.
        #
        # Hash chaining alone detects modification, insertion and reordering, but NOT
        # truncation: deleting the last k entries leaves a shorter, perfectly valid chain, so
        # an operator who overspends can simply delete the entries that record it. Verified:
        # before this table existed, dropping the final two entries left verify() == True.
        #
        # The head commits to (entry_count, tip_hash) and is signed, so shortening the chain
        # requires forging a signature over the new length.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ledger_head (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                entry_count INTEGER NOT NULL,
                tip_hash TEXT NOT NULL,
                signature TEXT NOT NULL
            )
        """)

    # ------------------------------------------------------------------ signed head

    @staticmethod
    def _head_bytes(entry_count: int, tip_hash: str) -> bytes:
        """Canonical bytes committing to the chain's length and tip."""
        return f"synthproof-ledger-head\x1f{entry_count}\x1f{tip_hash}".encode("utf-8")

    def _write_head(
        self,
        conn: sqlite3.Connection,
        entry_count: int,
        tip_hash: str,
        key: Optional[ed25519.Ed25519PrivateKey] = None,
    ) -> None:
        sig = (key or self._private_key).sign(self._head_bytes(entry_count, tip_hash)).hex()
        conn.execute(
            "INSERT INTO ledger_head (id, entry_count, tip_hash, signature) VALUES (1, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET entry_count=excluded.entry_count, "
            "tip_hash=excluded.tip_hash, signature=excluded.signature",
            (entry_count, tip_hash, sig),
        )

    def _verify_head(self, conn: sqlite3.Connection, entry_count: int, tip_hash: str) -> str:
        """Returns '' when the head is valid, else a human-readable reason."""
        row = conn.execute("SELECT * FROM ledger_head WHERE id = 1").fetchone()
        if row is None:
            if entry_count == 0:
                return ""  # an empty ledger has nothing to commit to
            return "no signed head (ledger predates head signing, or the head was deleted)"
        if row["entry_count"] != entry_count:
            return (
                f"entry count mismatch: head commits to {row['entry_count']}, "
                f"found {entry_count} — entries were added or removed"
            )
        if row["tip_hash"] != tip_hash:
            return "tip hash mismatch: the last entry is not the one the head commits to"
        try:
            self._public_key.verify(
                bytes.fromhex(row["signature"]), self._head_bytes(entry_count, tip_hash)
            )
        except Exception:
            return "head signature invalid"
        return ""

    def get_latest_hash(self) -> str:
        """Returns hash of the most recent ledger entry, or genesis '0'*64 if empty."""
        with self._connection() as conn:
            return self._tip(conn)

    @staticmethod
    def _tip(conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT hash FROM ledger_entries ORDER BY id DESC LIMIT 1").fetchone()
        return row["hash"] if row else "0" * 64

    def sign_entry(self, entry: LedgerEntry) -> str:
        """Signs the canonical bytes of entry using Ed25519 private key."""
        sig_bytes = self._private_key.sign(entry.canonical_bytes())
        return sig_bytes.hex()

    def verify_entry_signature(self, entry: LedgerEntry, signature_hex: str) -> bool:
        """Verifies Ed25519 signature against entry canonical bytes."""
        try:
            sig_bytes = bytes.fromhex(signature_hex)
            self._public_key.verify(sig_bytes, entry.canonical_bytes())
            return True
        except Exception:
            return False

    @staticmethod
    def _scrub(entry: LedgerEntry) -> LedgerEntry:
        """The entry as it may be recorded: no run seed, in its own field or in `run_id`.

        docs/design/PUBLIC_RELEASE_BOUNDARY.md D5: a run seed is never recorded, because a
        published seed lets anyone replay the release on both neighbouring tables. Until
        2026-11 both writers (the API's `_done_frame` and `FrontierEngine.run_sweep`) stored it
        here, inside the hashed, signed entry, and in a `..._seed<n>` run id. Scrubbing at this
        one choke point covers every writer, present and future, whatever it passes.
        """
        return dataclasses.replace(
            entry, seed=SEED_NOT_RECORDED, run_id=redact_run_id(entry.run_id)
        )

    def append(
        self,
        entry: LedgerEntry,
        *,
        cap: Optional[float] = None,
        slack_rel: float = 0.0,
    ) -> LedgerEntry:
        """Appends a new entry to the ledger after setting prev_hash and signing.

        The entry is scrubbed first (`_scrub`): whatever seed or `_seed<n>` run id the caller
        passes, the stored and signed entry records SEED_NOT_RECORDED and no seed (D5).

        ONE TRANSACTION (D-CHAIN, D-RACE). The tip is read, the entry chained to it, inserted
        and the head re-signed inside one `BEGIN IMMEDIATE` transaction under the instance lock.
        The tip used to be read on one connection and the row inserted on another, so two
        writers on one durable file could both chain to the same tip and fork the chain.

        With `cap`, the same transaction first verifies the WHOLE chain -- every link, every
        entry hash and signature, and the signed head -- refusing with LedgerUnverifiable when
        any of it fails: a truncated or rewritten chain must not reopen a cap. It then sums the
        actor's recorded spend and refuses with BudgetExceeded iff
        `spent + entry.eps_spent > cap * (1 + slack_rel) + 1e-12`. Check and charge are atomic:
        concurrent callers, in threads or in processes sharing the file, serialise here.

        WHY THE WHOLE CHAIN (F1 review, 2026-11). This used to check the head only. The head
        commits to (entry_count, tip_hash), so lowering `eps_spent` on any row other than the
        tip left both unchanged: the head verified, the lowered sum was trusted, and anyone with
        write access to the SQLite file reopened a cap. No verified-prefix cache keyed by
        (count, tip) is kept, for the same reason: such a rewrite does not change that key.
        """
        entry = self._scrub(entry)
        with self._transaction() as conn:
            count = conn.execute("SELECT COUNT(*) AS c FROM ledger_entries").fetchone()["c"]
            latest_hash = self._tip(conn)
            if cap is not None:
                ok, reason = self._verify_rows(conn)
                if not ok:
                    raise LedgerUnverifiable(reason)
                spent = conn.execute(
                    "SELECT COALESCE(SUM(eps_spent), 0.0) AS s FROM ledger_entries WHERE actor = ?",
                    (entry.actor,),
                ).fetchone()["s"]
                if spent + entry.eps_spent > cap * (1.0 + slack_rel) + 1e-12:
                    raise BudgetExceeded(entry.actor, float(spent), cap, entry.eps_spent)
            chained_entry = dataclasses.replace(entry, prev_hash=latest_hash, signature="")
            signed_entry = dataclasses.replace(
                chained_entry, signature=self.sign_entry(chained_entry)
            )
            entry_hash = signed_entry.compute_hash()
            conn.execute(
                """
                INSERT INTO ledger_entries (
                    entry_id, prev_hash, hash, timestamp, dataset_id, run_id, mechanism_name,
                    sensitivity, noise_scale, eps_spent, delta, seed, actor, signature
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    signed_entry.entry_id,
                    signed_entry.prev_hash,
                    entry_hash,
                    signed_entry.timestamp,
                    signed_entry.dataset_id,
                    signed_entry.run_id,
                    signed_entry.mechanism_name,
                    signed_entry.sensitivity,
                    signed_entry.noise_scale,
                    signed_entry.eps_spent,
                    signed_entry.delta,
                    signed_entry.seed,
                    signed_entry.actor,
                    signed_entry.signature,
                ),
            )
            self._write_head(conn, count + 1, entry_hash)
        return signed_entry

    def verify(self) -> bool:
        """Verifies the chain, the per-entry signatures, and the signed head."""
        return self.verify_with_reason()[0]

    def verify_with_reason(self) -> "tuple[bool, str]":
        """Same as `verify()` but returns why it failed.

        The reason matters operationally: 'entry count mismatch' (truncation) and 'hash
        mismatch' (modification) call for very different responses.

        Read in one transaction, so a writer in another process cannot land between the walk
        and the head check and make a consistent ledger look truncated.
        """
        with self._connection() as conn:
            conn.execute("BEGIN")
            try:
                return self._verify_rows(conn)
            finally:
                conn.execute("COMMIT")

    def _verify_rows(self, conn: sqlite3.Connection) -> "tuple[bool, str]":
        rows = conn.execute("SELECT * FROM ledger_entries ORDER BY id ASC").fetchall()
        expected_prev = "0" * 64
        valid = True
        reason = ""
        for row in rows:
            if row["prev_hash"] != expected_prev:
                valid, reason = False, f"broken chain link at entry {row['entry_id']!r}"
                break
            entry = LedgerEntry(
                entry_id=row["entry_id"],
                prev_hash=row["prev_hash"],
                timestamp=row["timestamp"],
                dataset_id=row["dataset_id"],
                run_id=row["run_id"],
                mechanism_name=row["mechanism_name"],
                sensitivity=row["sensitivity"],
                noise_scale=row["noise_scale"],
                eps_spent=row["eps_spent"],
                delta=row["delta"],
                seed=row["seed"],
                actor=row["actor"],
                signature=row["signature"],
            )
            if entry.compute_hash() != row["hash"]:
                valid, reason = False, f"content modified at entry {row['entry_id']!r}"
                break
            if not self.verify_entry_signature(entry, row["signature"]):
                valid, reason = False, f"bad signature at entry {row['entry_id']!r}"
                break
            expected_prev = row["hash"]

        # The head check is what catches TRUNCATION, which the chain walk above cannot see:
        # a shortened chain is still internally consistent.
        if valid:
            head_reason = self._verify_head(conn, len(rows), expected_prev)
            if head_reason:
                valid, reason = False, head_reason
        return valid, reason

    def rotate_key(self, new_private_key: ed25519.Ed25519PrivateKey) -> None:
        """Re-signs every entry and the head under `new_private_key`, then switches to it.

        Refuses unless the chain verifies under the CURRENT key first: rotation must not launder
        a tampered ledger into a validly signed one. The entry hash does not cover the signature
        (`LedgerEntry.canonical_bytes`), so re-signing leaves every hash and chain link intact.
        Done in one transaction, with the check: an interruption leaves the old, still-valid
        signatures, and no charge can land between the check and the re-signing.
        """
        with self._transaction() as conn:
            ok, reason = self._verify_rows(conn)
            if not ok:
                raise ValueError(
                    f"Refusing to rotate the key of a ledger that does not verify: {reason}"
                )
            rows = conn.execute("SELECT * FROM ledger_entries ORDER BY id ASC").fetchall()
            tip = "0" * 64
            for row in rows:
                entry = LedgerEntry(
                    entry_id=row["entry_id"],
                    prev_hash=row["prev_hash"],
                    timestamp=row["timestamp"],
                    dataset_id=row["dataset_id"],
                    run_id=row["run_id"],
                    mechanism_name=row["mechanism_name"],
                    sensitivity=row["sensitivity"],
                    noise_scale=row["noise_scale"],
                    eps_spent=row["eps_spent"],
                    delta=row["delta"],
                    seed=row["seed"],
                    actor=row["actor"],
                    signature="",
                )
                sig = new_private_key.sign(entry.canonical_bytes()).hex()
                conn.execute(
                    "UPDATE ledger_entries SET signature = ? WHERE entry_id = ?",
                    (sig, row["entry_id"]),
                )
                tip = row["hash"]
            self._write_head(conn, len(rows), tip, key=new_private_key)
        # Switched only once the transaction has committed.
        self._private_key = new_private_key
        self._public_key = new_private_key.public_key()

    def clear(self) -> None:
        """Empties the ledger, head included.

        The head and the entries are one invariant, so they must be cleared together. Deleting
        only `ledger_entries` leaves a head committing to a chain that no longer exists, which
        verification then correctly reports as truncation — the caller's cleanup would look
        exactly like an attack. This exists so no caller has to know that.
        """
        with self._transaction() as conn:
            conn.execute("DELETE FROM ledger_entries")
            conn.execute("DELETE FROM ledger_head")

    def get_entries(self, dataset_id: Optional[str] = None) -> List[LedgerEntry]:
        """Retrieves list of ledger entries, optionally filtered by dataset_id."""
        with self._connection() as conn:
            return self._entries(conn, dataset_id)

    @staticmethod
    def _entries(conn: sqlite3.Connection, dataset_id: Optional[str]) -> List[LedgerEntry]:
        if dataset_id:
            rows = conn.execute(
                "SELECT * FROM ledger_entries WHERE dataset_id = ? ORDER BY id ASC",
                (dataset_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM ledger_entries ORDER BY id ASC").fetchall()
        entries = []
        for row in rows:
            entries.append(
                LedgerEntry(
                    entry_id=row["entry_id"],
                    prev_hash=row["prev_hash"],
                    timestamp=row["timestamp"],
                    dataset_id=row["dataset_id"],
                    run_id=row["run_id"],
                    mechanism_name=row["mechanism_name"],
                    sensitivity=row["sensitivity"],
                    noise_scale=row["noise_scale"],
                    eps_spent=row["eps_spent"],
                    delta=row["delta"],
                    seed=row["seed"],
                    actor=row["actor"],
                    signature=row["signature"],
                )
            )
        return entries
