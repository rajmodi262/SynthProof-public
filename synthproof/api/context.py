"""Everything one running API instance owns, in one object, built explicitly.

WHY (W6, 2026-10-16). The ledger, the auth configuration, the upload cache and the demo datasets
used to be module globals in `api/state.py`, created as a side effect of IMPORTING it: importing
the package opened the ledger database, could write a signing key to SYNTHPROOF_KEY_DIR, and
seeded the demo ledger. Two consequences: nothing could run two isolated instances in one
process, and the tests had to `importlib.reload` modules in a particular order to change the
configuration -- a trap the auth tests document at length.

Now an `AppContext` is built by `build_context(env)` and handed to `create_app(ctx)`; routes
receive it through FastAPI dependency injection (`get_context`). Importing this module, or the
app module, does no work. `api/state.py` remains as a thin compatibility layer over a lazily
built default context, so existing imports keep working.
"""

import contextlib
import hashlib
import hmac
import os
import re
import sqlite3
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, Mapping, Optional

import pandas as pd
from fastapi import Header, HTTPException, Request

from synthproof.api.jobs import JobLimits, JobRegistry
from synthproof.api.releases import ReleaseStore
from synthproof.api.security import (
    TRUSTED_NETWORKS,
    RateLimiter,
    budget_for,
    enforce_trusted_network,
    parse_budgets,
)
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import Schema
from synthproof.ledger import signing
from synthproof.ledger.ledger import BudgetExceeded, Ledger, LedgerUnverifiable
from synthproof.ledger.types import LedgerEntry

SHARED_PRINCIPAL = "shared-key"
ANONYMOUS = "anonymous"

# The console's per-browser namespace (`request_owner`). Only its sha256 is ever kept.
SESSION_HEADER = "X-SynthProof-Session"
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
# Relative slack on a cap, matching `release_budget_cap`: with charge_i = t_i * (1 + s), the
# comparison `spent + charge > cap * (1 + s) + 1e-12` refuses exactly when sum(t_i) > cap.
CAP_SLACK_REL = 1e-6


def request_owner(actor: str, session: Optional[str]) -> str:
    """Who owns the uploads, jobs and releases a request creates or reads: THE owner rule.

    * Per-user keys: the principal. The session header is ignored.
    * Auth off (`anonymous`) or the one shared key (`shared-key`) WITH a valid session header:
      `<principal>~<first 32 hex of sha256(session)>`. Every such caller is the same principal,
      so without this any of them could list another operator's job events -- which carry the
      seed and the real records' cloud projection. The console sends a random per-browser value.
    * The same WITHOUT the header: the bare principal, today's trusted-network behaviour, so
      sessionless tests and curl keep working. Jobs still need their token.

    Raises ValueError for a malformed session value (the routes answer 400).
    """
    if actor not in (ANONYMOUS, SHARED_PRINCIPAL):
        return actor
    if session is None or session == "":
        return actor
    if not SESSION_RE.match(session):
        raise ValueError(
            f"{SESSION_HEADER} must match ^[A-Za-z0-9_-]{{32,128}}$ (a random per-browser value)."
        )
    return f"{actor}~{hashlib.sha256(session.encode('ascii')).hexdigest()[:32]}"


def is_bare_shared(owner: str) -> bool:
    """True for an owner every unauthenticated or shared-key caller without a session shares."""
    return owner in (ANONYMOUS, SHARED_PRINCIPAL)


def quota_key(actor: str, client_host: Optional[str]) -> str:
    """The bucket a caller's job limits are counted in, whatever session header it sends.

    The session-scoped owner (`request_owner`) is chosen by the client: on an unauthenticated
    or shared-key service any `X-SynthProof-Session` value is a new owner, so per-owner limits
    alone let one client take every worker, or fill the registry, by rotating the header (F1
    review, 2026-11). A per-user principal is its own bucket; every other caller is bucketed by
    its client address, like the rate limiter (`security.limit_key`).
    """
    if actor not in (ANONYMOUS, SHARED_PRINCIPAL):
        return f"principal:{actor}"
    return f"client:{client_host or 'unknown'}"


def parse_operators(raw: str, api_keys: Mapping[str, str]) -> "frozenset[str]":
    """Parses SYNTHPROOF_OPERATORS ("name,name"): principals that hold every table here.

    With per-user keys each name must be a configured principal, so a typo cannot silently
    leave the operator without diagnostics -- or name a principal nobody holds.
    """
    names = [n.strip() for n in raw.split(",") if n.strip()]
    for name in names:
        if api_keys and name not in api_keys:
            raise ValueError(
                f"SYNTHPROOF_OPERATORS names {name!r}, which is not a configured principal."
            )
    return frozenset(names)


# Uploaded tables live in memory for the session. Nothing is written to disk: this service
# receives sensitive data by definition, and persisting it silently would be exactly the habit
# the project exists to argue against. Bounded and FIFO-evicting, so a long-running process does
# not keep every table ever uploaded resident.
MAX_UPLOADS = 8
# Built-in tables that ship a hand-declared public schema (`domain_source_for`).
DECLARED_BUILTINS = ("toy", "adult")
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_UPLOAD_ROWS = 20_000
UPLOAD_CHUNK = 1 * 1024 * 1024


def ledger_key(db_path: str):
    """The key that signs the ledger head: ephemeral in memory, persistent on disk.

    A file-backed ledger used to get a fresh in-memory key on every start, so after a restart
    its stored head signature no longer verified and /api/health reported a broken ledger --
    the persistent mode was unusable by construction. On disk the key now lives in
    SYNTHPROOF_KEY_DIR, created once on first start and reused after that.
    """
    if db_path == ":memory:":
        return None
    key_path = signing.resolve_key_dir() / signing.PRIVATE_KEY_NAME
    if not key_path.exists():
        try:
            signing.generate_keypair()
        except FileExistsError:  # another worker created it first
            pass
    return signing.load_private_key(key_path)


def parse_named_keys(raw: str) -> Dict[str, str]:
    """Parses "name=key,name=key". A malformed value stops the service rather than half-working."""
    keys: Dict[str, str] = {}
    for part in (p.strip() for p in raw.split(",")):
        if not part:
            continue
        name, sep, key = part.partition("=")
        name, key = name.strip(), key.strip()
        if not sep or not name or not key:
            raise ValueError(
                f"SYNTHPROOF_API_KEYS entry {part.split('=')[0]!r} is not of the form name=key."
            )
        if name in keys or name == SHARED_PRINCIPAL:
            raise ValueError(f"SYNTHPROOF_API_KEYS names {name!r} twice or uses a reserved name.")
        if key in keys.values():
            raise ValueError("Two SYNTHPROOF_API_KEYS entries share a key; keys must be unique.")
        keys[name] = key
    return keys


def demo_dataset_dirs() -> "list[Path]":
    """Where the demo CSVs are looked for, in order.

    The repository's own `demo_datasets/` comes first. It used to be absent from this list, which
    only searched a `04_Demo_CSV_Datasets/` folder OUTSIDE the repository -- so in a fresh clone,
    in CI and in the Docker image every console demo preset silently fell back to the toy table.
    """
    here = Path(__file__).resolve()
    return [
        here.parents[2] / "demo_datasets",
        here.parents[3] / "04_Demo_CSV_Datasets",
        here.parents[2] / "04_Demo_CSV_Datasets",
        Path("demo_datasets"),
        Path("04_Demo_CSV_Datasets"),
        Path("../04_Demo_CSV_Datasets"),
    ]


@dataclass
class AppContext:
    """The state of one API instance. Build with `build_context`; pass to `create_app`."""

    ledger: Ledger
    ledger_db: str
    demo_mode: bool
    # principal name -> key. A single shared key is NOT user authentication: every caller is
    # the same principal. Named keys attribute each spend to its key's owner in the ledger.
    api_keys: Dict[str, str]
    uploads: "OrderedDict[str, TabularDataset]" = field(default_factory=OrderedDict)
    # upload id -> the domain_source a release from it signs (declared | dp-estimated |
    # inferred-nonprivate). Evicted together with the upload.
    upload_domain: Dict[str, str] = field(default_factory=dict)
    # upload id -> its owner (`request_owner`). Another owner's upload is unknown to them.
    upload_owner: Dict[str, str] = field(default_factory=dict)
    demo_datasets: Dict[str, TabularDataset] = field(default_factory=dict)
    # Hardening (api/security.py): epsilon caps per principal ("*" = everyone else), which
    # clients an unauthenticated service answers, and releases/uploads per principal per minute.
    budgets: Dict[str, float] = field(default_factory=dict)
    trusted_network: str = "loopback"
    rate_limiter: RateLimiter = field(default_factory=lambda: RateLimiter(0))
    # Long releases as jobs (api/jobs.py): charged before any row is read, run on a bounded
    # pool of daemon workers, readable only by their owner holding their token.
    jobs: JobRegistry = field(default_factory=JobRegistry)
    # Principals that hold every table this service serves (SYNTHPROOF_OPERATORS): they get a
    # release's operator diagnostics on any table, not only on their own uploads.
    operators: "frozenset[str]" = frozenset()
    # Release history (api/releases.py): each completed release's artefacts for its owner. In
    # memory unless SYNTHPROOF_RELEASE_DB is set; SYNTHPROOF_LEDGER_DB never implies it.
    releases: ReleaseStore = field(default_factory=ReleaseStore)

    # ---------------------------------------------------------------- configuration

    @property
    def ledger_durable(self) -> bool:
        """True when the ledger and its key live on disk, so signatures verify after a restart."""
        return self.ledger_db != ":memory:"

    @property
    def releases_durable(self) -> bool:
        """True when release history may write releases to disk (SYNTHPROOF_RELEASE_DB)."""
        return self.releases.durable

    @property
    def auth_enabled(self) -> bool:
        return bool(self.api_keys)

    @property
    def auth_mode(self) -> str:
        if any(n != SHARED_PRINCIPAL for n in self.api_keys):
            return "per-user"
        return "shared" if self.auth_enabled else "disabled"

    # ---------------------------------------------------------------- the ledger

    @contextlib.contextmanager
    def ledger_conn(self) -> Iterator:
        """Yields a ledger connection and closes it if it was opened for this call.

        `Ledger._get_conn` returns the SHARED connection for an in-memory database and a NEW one
        per call for a file-backed database. Closing the shared connection would drop the whole
        in-memory database, so only per-call connections are closed -- the same rule
        `Ledger.append` and `Ledger.verify` follow internally.
        """
        conn = self.ledger._get_conn()
        try:
            yield conn
        finally:
            if conn is not self.ledger._conn:
                conn.close()

    def require_demo_ledger(self) -> None:
        """Refuses destructive ledger operations outside an in-memory demo.

        `/api/ledger/tamper` and `/api/ledger/reset` exist to demonstrate that the chain is
        tamper-EVIDENT. Against a file-backed ledger they would be remote primitives for
        destroying audit records, so they need demo mode AND an in-memory database.
        """
        if not self.demo_mode:
            raise HTTPException(
                403,
                "Destructive ledger endpoints are disabled. Set SYNTHPROOF_DEMO=1 to enable "
                "them, and only against a throwaway ledger.",
            )
        if self.ledger_durable:
            raise HTTPException(
                403,
                f"Refusing to modify a persistent ledger at {self.ledger_db!r}. These endpoints "
                "destroy audit records and are only ever appropriate against ':memory:'.",
            )
        # D-RESET. With a cap, `reset` would erase the spend the cap is checked against and
        # `tamper` (modify_eps) could lower it -- and both leave a ledger whose head still
        # verifies. Caps and destructive demo endpoints are incompatible, so the endpoints go.
        if self.budgets or self.auth_mode == "per-user":
            raise HTTPException(
                403,
                "Destructive ledger endpoints are disabled while per-principal budgets or "
                "per-user keys are configured.",
            )

    def seed_demo_ledger(self) -> None:
        """Gives the tamper studio a chain to attack on a fresh in-memory ledger.

        These are ILLUSTRATIVE budget charges, and the run ids say so where the console displays
        them (standing rule 5). No synthesis ran for them and they carry no audit result. Until
        2026-09-13 they were indistinguishable from real releases.
        """
        if not self.demo_mode or self.ledger.get_entries():
            return
        # No seeds: no ledger entry records one (PUBLIC_RELEASE_BOUNDARY D5).
        for ds_id, run_id, mech, eps, delta in (
            ("adult", "illustrative-charge-1_aim_eps1.0", "aim", 1.0, 1e-5),
            ("adult", "illustrative-charge-2_pairwise_eps2.0", "pairwise", 2.0, 1e-5),
            ("toy", "illustrative-charge-3_independent_eps0.5", "independent", 0.5, 1e-5),
        ):
            self.ledger.append(
                LedgerEntry(
                    dataset_id=ds_id,
                    run_id=run_id,
                    mechanism_name=mech,
                    eps_spent=eps,
                    delta=delta,
                )
            )

    # ---------------------------------------------------------------- datasets

    def register_upload(
        self,
        upload_id: str,
        ds: TabularDataset,
        domain_source: str = "inferred-nonprivate",
        owner: str = ANONYMOUS,
    ) -> None:
        """Stores an upload, how its domain was obtained and who owns it, evicting the oldest
        past the cap.

        The default is the leaky value on purpose: an upload registered without saying how its
        schema was obtained is treated as inferred, never silently as declared. The default
        owner is the sessionless auth-off owner (`request_owner`).
        """
        self.uploads[upload_id] = ds
        self.upload_domain[upload_id] = domain_source
        self.upload_owner[upload_id] = owner
        while len(self.uploads) > MAX_UPLOADS:
            old, _ = self.uploads.popitem(last=False)
            self.upload_domain.pop(old, None)
            self.upload_owner.pop(old, None)

    def owns_upload(self, upload_id: str, owner: Optional[str]) -> bool:
        """Whether `owner` may see this upload. None means an internal caller, unrestricted."""
        if upload_id not in self.uploads:
            return False
        return owner is None or self.upload_owner.get(upload_id, ANONYMOUS) == owner

    def init_demo_datasets(self) -> None:
        """Discovers and caches the pre-verified demo CSV datasets, once, on first use."""
        if self.demo_datasets:
            return
        for d in demo_dataset_dirs():
            if not d.is_dir():
                continue
            for p in sorted(d.glob("*.csv")):
                try:
                    df = (
                        pd.read_csv(p, skipinitialspace=True, na_values=["?", ""])
                        .dropna()
                        .reset_index(drop=True)
                    )
                except Exception:  # an unreadable demo file is skipped, not fatal
                    continue
                if not df.empty:
                    schema = Schema.infer_nonprivate(df)
                    self.demo_datasets[p.stem] = TabularDataset(df, name=p.stem, schema=schema)
            if self.demo_datasets:
                break

    def load_dataset(self, name: str, rows: int, seed: int = 0) -> TabularDataset:
        """Resolves a dataset name against uploads, demo datasets and the built-ins."""
        self.init_demo_datasets()
        if name in self.uploads:
            ds = self.uploads[name]
        elif name in self.demo_datasets:
            ds = self.demo_datasets[name]
        elif name == "toy":
            return TabularDataset.create_synthetic_toy(num_rows=min(rows, 5000), seed=seed)
        elif name == "adult":
            from synthproof.data.datasets import load_adult

            ds = load_adult()
        else:
            raise HTTPException(
                404,
                f"Unknown dataset {name!r}. "
                "Use 'toy', 'adult', a demo dataset, or an upload id from /api/upload.",
            )
        if ds.num_rows > rows:
            sub = ds.df.sample(n=rows, random_state=seed).reset_index(drop=True)
            ds = TabularDataset(sub, name=ds.name, schema=ds.schema)
        return ds

    @staticmethod
    def _unknown_dataset(name: str) -> HTTPException:
        return HTTPException(
            404,
            f"Unknown dataset {name!r}. "
            "Use 'toy', 'adult', a demo dataset, or an upload id from /api/upload.",
        )

    def resolve_dataset(self, name: str, owner: Optional[str]) -> Optional[TabularDataset]:
        """The registered table behind `name`, without subsampling or copying any row.

        None for 'toy', which a release generates from its own seed (`subsample`). Another
        owner's upload is unknown: 404, the same as a name never registered.
        """
        self.init_demo_datasets()
        if name in self.uploads:
            if not self.owns_upload(name, owner):
                raise self._unknown_dataset(name)
            return self.uploads[name]
        if name in self.demo_datasets:
            return self.demo_datasets[name]
        if name == "toy":
            return None
        if name == "adult":
            from synthproof.data.datasets import load_adult

            return load_adult()
        raise self._unknown_dataset(name)

    @staticmethod
    def subsample(ds: Optional[TabularDataset], rows: int, seed: int) -> TabularDataset:
        """The table a release runs on: at most `rows` rows of `ds`, or the toy table."""
        if ds is None:
            return TabularDataset.create_synthetic_toy(num_rows=min(rows, 5000), seed=seed)
        if ds.num_rows > rows:
            sub = ds.df.sample(n=rows, random_state=seed).reset_index(drop=True)
            return TabularDataset(sub, name=ds.name, schema=ds.schema)
        return ds

    def charge_release(
        self,
        actor: str,
        *,
        dataset_id: str,
        mechanism: str,
        eps: float,
        delta: float,
        run_id: str,
    ) -> LedgerEntry:
        """Records a release's spend, checked against `actor`'s cap in the same transaction.

        The only API caller of `Ledger.append` for a release (api/jobs.py, step 3). Without a
        cap it is a plain append. With one, `Ledger.append(cap=...)` verifies the signed head,
        sums the actor's recorded spend and inserts, in one BEGIN IMMEDIATE transaction, so
        concurrent requests -- threads, or processes sharing a durable file -- cannot together
        pass the cap (D-RACE). `actor` is the PRINCIPAL, never the session-scoped owner, so caps
        and `eps_by_actor` stay per principal.
        """
        entry = LedgerEntry(
            dataset_id=dataset_id,
            run_id=run_id,
            mechanism_name=mechanism,
            eps_spent=float(eps),
            delta=delta,
            # Who spent the budget: the principal whose key authenticated the request.
            actor=actor,
        )
        cap = budget_for(self.budgets, actor)
        try:
            if cap is None:
                return self.ledger.append(entry)
            return self.ledger.append(entry, cap=cap, slack_rel=CAP_SLACK_REL)
        except BudgetExceeded as exc:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Budget exceeded: {actor!r} has spent eps={exc.spent:.4f} of a cap of "
                    f"{cap:g}, and this release requests eps={eps:g}. Nothing was run."
                ),
            ) from None
        except LedgerUnverifiable:
            raise HTTPException(
                503, "The ledger does not verify; no budget can be charged."
            ) from None
        except sqlite3.OperationalError:
            # e.g. another process held the durable ledger's write lock for over 30 s.
            raise HTTPException(
                503, "The ledger is busy or unavailable; nothing was charged. Retry shortly."
            ) from None

    def spent_by(self, principal: str) -> float:
        """Naive sum of the epsilon this principal has spent here (an upper bound)."""
        return sum(e.eps_spent for e in self.ledger.get_entries() if e.actor == principal)

    def check_budget(self, principal: str, requested_eps: float) -> None:
        """DEPRECATED, read-only: says whether a release would pass `principal`'s cap NOW.

        It reserves nothing, so it cannot enforce a cap (D-RACE): two concurrent callers can
        both pass it. `charge_release` is the atomic check-and-charge every release uses.
        """
        cap = budget_for(self.budgets, principal)
        if cap is None:
            return
        spent = self.spent_by(principal)
        if spent + requested_eps > cap + 1e-12:
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Budget exceeded: {principal!r} has spent eps={spent:.4f} of a cap of "
                    f"{cap:g}, and this release requests eps={requested_eps:g}. Nothing was run."
                ),
            )

    def holds_table(self, actor: str, owner: str, name: str) -> bool:
        """Whether this caller holds the table behind `name`, so a release's operator
        diagnostics -- computed from its real records, and NOT covered by epsilon -- may go to it.

        WHY (F1 review, 2026-11). Job events carried the real fit split's cloud projection, its
        exact histograms and their min/max edges, its correlation matrix, attack internals,
        exact row counts and raw exception text, to whoever created the job. That is right for
        the data holder and wrong for anyone else: a principal capped at epsilon 0.5 could run a
        release at 0.01 on a built-in table and receive a non-DP description of it, so its cap
        bounded only the DP part. The holder is:

        * the owner of the upload the release runs on;
        * a principal named in SYNTHPROOF_OPERATORS, for any table;
        * on a service with no per-user keys, a principal with no cap: every caller is then the
          one operator (the trusted network, or whoever holds the one shared key), and there is
          no cap for the diagnostics to get round.

        Everyone else -- every per-user principal on a built-in, demo or toy table, and a capped
        anonymous or shared-key caller -- gets the release without them (api/jobs.py).
        """
        if actor in self.operators:
            return True
        if name in self.uploads:
            return self.owns_upload(name, owner)
        return self.auth_mode != "per-user" and budget_for(self.budgets, actor) is None

    def domain_source_for(self, name: str, owner: Optional[str] = None) -> str:
        """How this dataset's column bounds / category domains were obtained (read by RB6).

        An upload records it when it is registered: `declared` or `dp-estimated` when it came
        with a schema (`release_domain_source`), `inferred-nonprivate` when the schema was read
        from the data. Demo datasets are built with `Schema.infer_nonprivate` -- their bounds
        come straight from the sensitive data, an open channel the boundary auditor must flag
        (Ganev et al., arXiv:2504.08254). `toy` and `adult` ship declared schemas.

        Fails closed: only `toy` and `adult` are 'declared' by name. Any other name -- an upload
        evicted after MAX_UPLOADS later ones, or one never registered -- is 'inferred-nonprivate'.
        It used to fall through to 'declared', so a run whose upload was evicted while it ran
        signed 'declared' for a table whose category lists were read from the data. The run
        route also resolves this once, when it loads the table, rather than at the end.

        With `owner`, another owner's upload is treated as unknown (D-UPLOAD-OWNER).
        """
        self.init_demo_datasets()
        if name in self.uploads:
            if not self.owns_upload(name, owner):
                return "inferred-nonprivate"
            return self.upload_domain.get(name, "inferred-nonprivate")
        if name in DECLARED_BUILTINS:
            return "declared"
        return "inferred-nonprivate"


def build_context(env: Optional[Mapping[str, str]] = None) -> AppContext:
    """Builds an instance's state from an environment (defaults to os.environ).

    SYNTHPROOF_LEDGER_DB (':memory:' by default), SYNTHPROOF_KEY_DIR (read by the signing module),
    SYNTHPROOF_DEMO, SYNTHPROOF_API_KEY (one shared key) and SYNTHPROOF_API_KEYS
    ("name=key,..."), SYNTHPROOF_OPERATORS ("name,...": principals that hold every table, see
    `holds_table`). SYNTHPROOF_RELEASE_DB and SYNTHPROOF_RELEASE_KEEP / _MAX_MB / _TOTAL_MB /
    _DB_TOTAL_MB configure release history (api/releases.py). Auth is off when neither key
    variable is set, so the local demo needs no configuration; /api/health then says
    `auth: "disabled"` loudly.
    """
    env = os.environ if env is None else env
    db = env.get("SYNTHPROOF_LEDGER_DB", ":memory:")
    keys = parse_named_keys(env.get("SYNTHPROOF_API_KEYS", ""))
    shared = env.get("SYNTHPROOF_API_KEY", "").strip()
    if shared:
        keys[SHARED_PRINCIPAL] = shared
    network = env.get("SYNTHPROOF_TRUSTED_NETWORK", "loopback").strip() or "loopback"
    if network not in TRUSTED_NETWORKS:
        raise ValueError(f"SYNTHPROOF_TRUSTED_NETWORK must be one of {TRUSTED_NETWORKS}.")
    # Rate limiting defaults on for a durable ledger (a deployment) and off for the in-memory
    # demo, where tests and the live demo run releases back to back.
    rate = int(env.get("SYNTHPROOF_RATE_LIMIT", "30" if db != ":memory:" else "0"))
    # Job bounds (api/jobs.py). Parsed before the ledger is opened: a malformed value stops
    # the service rather than half-working.
    job_limits = JobLimits.from_env(env)
    # Release history bounds and its optional SQLite file (api/releases.py), parsed here too.
    releases = ReleaseStore.from_env(env)
    ctx = AppContext(
        ledger=Ledger(db_path=db, private_key=ledger_key(db)),
        ledger_db=db,
        demo_mode=env.get("SYNTHPROOF_DEMO", "1" if db == ":memory:" else "0") == "1",
        api_keys=keys,
        budgets=parse_budgets(env.get("SYNTHPROOF_BUDGETS", "")),
        trusted_network=network,
        rate_limiter=RateLimiter(rate),
        jobs=JobRegistry(job_limits),
        releases=releases,
        operators=parse_operators(env.get("SYNTHPROOF_OPERATORS", ""), keys),
    )
    ctx.seed_demo_ledger()
    return ctx


def get_context(request: Request) -> AppContext:
    """FastAPI dependency: the context of the app serving this request."""
    return request.app.state.ctx


def get_owner(
    request: Request,
    x_synthproof_session: Optional[str] = Header(default=None),
) -> str:
    """FastAPI dependency: the request's owner (`request_owner`). 400 for a malformed session.

    Authenticates first (`require_api_key`), so a request with no key still gets its 401.
    """
    actor = require_api_key(
        request,
        authorization=request.headers.get("authorization"),
        x_api_key=request.headers.get("x-api-key"),
    )
    try:
        return request_owner(actor, x_synthproof_session)
    except ValueError as exc:
        raise HTTPException(400, {"message": str(exc)}) from None


def require_api_key(
    request: Request,
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
) -> str:
    """Returns the caller's principal name, or rejects the request. "anonymous" when auth is off.

    Accepts either `Authorization: Bearer <key>` or `X-API-Key: <key>`. Every configured key is
    compared, in constant time, whichever one matches: stopping at the first match would leak
    through timing which position the caller's key holds.
    """
    ctx = get_context(request)
    if not ctx.auth_enabled:
        # An open service answers only its trusted network (api/security.py).
        enforce_trusted_network(request, ctx.trusted_network)
        return ANONYMOUS
    supplied = x_api_key or ""
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    matched: Optional[str] = None
    for name, key in ctx.api_keys.items():
        if hmac.compare_digest(supplied.encode("utf-8"), key.encode("utf-8")) and supplied:
            matched = name
    if matched is None:
        raise HTTPException(
            status_code=401,
            detail=(
                "This service requires an API key. Send it as `Authorization: Bearer <key>` "
                "or `X-API-Key: <key>`."
            ),
            headers={"WWW-Authenticate": "Bearer"},
        )
    return matched
