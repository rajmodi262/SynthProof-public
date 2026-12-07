"""Long releases as jobs (F1, tracker E06): charge before any frame, atomic caps, owned jobs.

Each test is the evidence for one row of docs/threat_model.md (T22-T25, T29) or one defect:

* D-ABORT  a client that disconnected after the first frames was never charged.
* D-RACE   concurrent requests from one principal could together pass its cap.
* D-CHAIN  two writers on one durable ledger could chain to the same tip.
* D-RESET  /api/ledger/reset and /tamper could erase or lower a capped principal's spend.
* D-UPLOAD-OWNER  any caller could run on, or list, any upload.
* D-GZIP   the event streams were buffered by the GZip middleware until the end.
"""

import contextlib
import gc
import io
import json
import socket
import sqlite3
import threading
import time
import weakref

import httpx
import pytest
from fastapi.testclient import TestClient

from synthproof.api import jobs as jobs_mod
from synthproof.api.context import build_context
from synthproof.api.jobs import JOB_ID_RE, JobRegistry
from synthproof.api.main import create_app
from synthproof.frontier import experiment
from synthproof.frontier.experiment import release_budget_cap
from synthproof.ledger.ledger import Ledger
from synthproof.ledger.types import LedgerEntry

RUN = {
    "dataset": "toy",
    "mechanism": "independent",
    "target_eps": 1.0,
    "rows": 200,
    "num_canaries": 4,
    "seed": 5,
}
# A per-user principal does not hold the built-in tables, so it may not choose the seed.
UNSEEDED = {k: v for k, v in RUN.items() if k != "seed"}
# What a release at target 1.0 is charged: both of its fits (api/jobs.py).
CHARGE = release_budget_cap(1.0)  # the request covers both fits (target / RELEASE_FITS each)
SA, SB = "a" * 43, "b" * 43  # two browsers' session values
KEYS = {"SYNTHPROOF_API_KEYS": "alice=k-alice,bob=k-bob"}
ALICE, BOB = {"X-API-Key": "k-alice"}, {"X-API-Key": "k-bob"}


# ---------------------------------------------------------------------------- fixtures


@pytest.fixture(autouse=True)
def _stop_jobs():
    """Every job's cancel flag is set on teardown and the workers are joined (up to 2 s)."""
    yield
    for registry in list(JobRegistry._INSTANCES):
        registry.shutdown(join_s=2.0)


@pytest.fixture
def gate(monkeypatch):
    """Holds every release after its first pipeline stage until `gate.open.set()`.

    Wraps the REAL run_cell: the stage is delivered, then the worker blocks. Opened on
    teardown, before the workers are stopped.
    """

    class Gate:
        open = threading.Event()
        reached = threading.Event()

    g = Gate()
    real = experiment.run_cell

    def gated(*a, on_stage=None, **k):
        def stage(name, payload):
            on_stage(name, payload)
            g.reached.set()
            g.open.wait(timeout=60)

        return real(*a, on_stage=stage, **k)

    monkeypatch.setattr(experiment, "run_cell", gated)
    yield g
    g.open.set()


def _app(env=None):
    return create_app(env=env or {})


def _client(app):
    return TestClient(app)


def _ctx(app):
    return app.state.ctx


def _count(app):
    return len(_ctx(app).ledger.get_entries())


def _wait(job, timeout=60.0):
    deadline = time.monotonic() + timeout
    while not job.terminal:
        assert time.monotonic() < deadline, f"job still {job.status}"
        time.sleep(0.05)
    return job


def _job(app, job_id):
    return _ctx(app).jobs._jobs[job_id]


def _events(text):
    out = []
    for frame in text.split("\n\n"):
        ev, eid, data = None, None, []
        for line in frame.split("\n"):
            if line.startswith("event: "):
                ev = line[7:]
            elif line.startswith("id: "):
                eid = int(line[4:])
            elif line.startswith("data: "):
                data.append(line[6:])
        if ev and data:
            out.append((ev, eid, json.loads("\n".join(data))))
    return out


def _create(client, body=None, headers=None):
    res = client.post("/api/jobs", json=body or RUN, headers=headers or {})
    assert res.status_code == 202, res.text
    data = res.json()
    return data["job_id"], data["job_token"], data


@contextlib.contextmanager
def _serve(app):
    """The app on a real uvicorn server: TestClient buffers a whole response, so a real
    disconnect and live delivery can only be seen over a socket."""
    import uvicorn

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", lifespan="off")
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started:
        assert time.monotonic() < deadline, "uvicorn did not start"
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def _read_until_start(response) -> bool:
    for line in response.iter_lines():
        if line.startswith("event: start"):
            return True
    return False


# ---------------------------------------------------------- T22 / D-ABORT: charge first


def test_disconnect_after_the_first_frame_is_charged(gate):
    app = _app({**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"})
    before = _count(app)
    with _serve(app) as url, httpx.Client(base_url=url, timeout=30) as hc:
        with hc.stream("POST", "/api/run", json=UNSEEDED, headers=ALICE) as r:
            assert r.status_code == 200
            assert _read_until_start(r)
        # The client has gone, after one data-derived frame. The charge is already there.
        entries = _ctx(app).ledger.get_entries()
        assert len(entries) == before + 1
        assert entries[-1].eps_spent == CHARGE
        assert entries[-1].actor == "alice"
        gate.open.set()
        [job] = list(_ctx(app).jobs._jobs.values())
        _wait(job)
    assert job.status == "done"  # the job kept running in its worker
    assert _count(app) == before + 1  # and nothing was charged again, or refunded


def test_a_job_charges_before_its_first_event(monkeypatch):
    app = _app()
    ledger = _ctx(app).ledger
    seen = []
    real = jobs_mod._append_event

    def checking(job, name, payload):
        if not seen:
            seen.append((name, ledger.get_entries()[-1].entry_id == job.charge.entry_id))
        return real(job, name, payload)

    monkeypatch.setattr(jobs_mod, "_append_event", checking)
    events = _events(_client(app).post("/api/run", json=RUN).text)
    assert seen == [("start", True)]
    assert [e for e, _, _ in events][-1] == "done"


def test_streams_are_not_gzipped_and_arrive_live(gate):
    app = _app()
    gz = {"Accept-Encoding": "gzip"}
    with _serve(app) as url, httpx.Client(base_url=url, timeout=30) as hc:
        res = hc.post("/api/jobs", json=RUN, headers=gz)
        job_id, token = res.json()["job_id"], res.json()["job_token"]
        with hc.stream(
            "GET", f"/api/jobs/{job_id}/events", headers={**gz, "X-Job-Token": token}
        ) as r:
            assert "content-encoding" not in r.headers
            assert r.headers["content-type"].startswith("text/event-stream")
            assert _read_until_start(r)
            assert not gate.open.is_set()  # read while the release is still held
        with hc.stream("POST", "/api/run", json={**RUN, "seed": 6}, headers=gz) as r:
            assert "content-encoding" not in r.headers
            assert _read_until_start(r)
            assert not gate.open.is_set()
        gate.open.set()
        # Everything else is still compressed.
        doc = hc.get("/openapi.json", headers=gz)
        assert doc.headers.get("content-encoding") == "gzip"


def test_the_stream_bypass_is_by_path_not_by_content_type():
    """On Starlette 0.41.3 GZip compressed text/event-stream too, so the bypass must not rely
    on the content type: a large non-SSE body on a stream path is passed through untouched."""
    from starlette.applications import Starlette
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route

    from synthproof.api.security import StreamSafeGZip

    big = PlainTextResponse("x" * 5000)
    inner = Starlette(
        routes=[
            Route("/api/run", lambda r: big, methods=["GET"]),
            Route("/api/jobs/job_1/events", lambda r: big),
            Route("/other", lambda r: big),
        ]
    )
    c = TestClient(StreamSafeGZip(inner))
    gz = {"Accept-Encoding": "gzip"}
    assert "content-encoding" not in c.get("/api/run", headers=gz).headers
    assert "content-encoding" not in c.get("/api/jobs/job_1/events", headers=gz).headers
    assert c.get("/other", headers=gz).headers["content-encoding"] == "gzip"


# ---------------------------------------------------------- T23 / D-RACE, D-CHAIN: caps


def test_concurrent_requests_cannot_exceed_a_cap():
    app = _app(
        {
            **KEYS,
            # One release charges its requested epsilon (1.000001), so a 1.5 cap admits one.
            "SYNTHPROOF_BUDGETS": "alice=1.5",
            "SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL": "8",
            "SYNTHPROOF_JOB_QUEUE": "8",
        }
    )
    barrier = threading.Barrier(6)
    codes = []

    def post(i):
        c = TestClient(app)
        barrier.wait(timeout=20)
        codes.append(c.post("/api/jobs", json=UNSEEDED, headers=ALICE).status_code)

    threads = [threading.Thread(target=post, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert sorted(codes) == [202, 403, 403, 403, 403, 403]
    spent = sum(e.eps_spent for e in _ctx(app).ledger.get_entries() if e.actor == "alice")
    assert spent <= 1.5 * (1 + 1e-6)


def _linear(ledger):
    entries = ledger.get_entries()
    prev = "0" * 64
    for e in entries:
        assert e.prev_hash == prev, "the chain forked"
        prev = e.compute_hash()
    return entries


def test_concurrent_charges_on_a_durable_ledger_cannot_exceed_a_cap(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNTHPROOF_KEY_DIR", str(tmp_path / "keys"))
    env = {"SYNTHPROOF_LEDGER_DB": str(tmp_path / "ledger.db"), "SYNTHPROOF_BUDGETS": "alice=3"}
    a, b = build_context(env), build_context(env)  # two workers sharing one file
    barrier = threading.Barrier(8)
    ok, refused = [], []

    def charge(i):
        ctx = a if i % 2 else b
        barrier.wait(timeout=20)
        try:
            ctx.charge_release(
                "alice",
                dataset_id="d",
                mechanism="independent",
                eps=release_budget_cap(1.0),
                delta=1e-5,
                run_id="independent_eps1.0",
            )
            ok.append(i)
        except Exception as exc:  # HTTPException 403
            refused.append(getattr(exc, "status_code", exc))

    threads = [threading.Thread(target=charge, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert len(ok) == 3 and refused == [403] * 5
    assert a.ledger.verify() and b.ledger.verify()
    assert len(_linear(a.ledger)) == 3


def _legacy_append(ledger: Ledger, entry: LedgerEntry, barrier: threading.Barrier) -> None:
    """The pre-2026-11 append: tip read on one connection, row inserted on another later."""
    tip = ledger.get_latest_hash()
    barrier.wait(timeout=20)
    chained = LedgerEntry(**{**entry.__dict__, "prev_hash": tip, "signature": ""})
    signed = LedgerEntry(**{**chained.__dict__, "signature": ledger.sign_entry(chained)})
    with sqlite3.connect(ledger.db_path, timeout=30) as conn:
        conn.execute(
            "INSERT INTO ledger_entries (entry_id, prev_hash, hash, timestamp, dataset_id, run_id,"
            " mechanism_name, sensitivity, noise_scale, eps_spent, delta, seed, actor, signature)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                signed.entry_id,
                signed.prev_hash,
                signed.compute_hash(),
                signed.timestamp,
                signed.dataset_id,
                signed.run_id,
                signed.mechanism_name,
                signed.sensitivity,
                signed.noise_scale,
                signed.eps_spent,
                signed.delta,
                signed.seed,
                signed.actor,
                signed.signature,
            ),
        )


def test_unlocked_append_would_fork_the_chain(tmp_path):
    """Reintroduction check for D-CHAIN: the old read-tip-then-insert append, run by two
    writers on one file, chains both entries to the same tip. The real append does not."""
    db = str(tmp_path / "l.db")
    key = Ledger(db_path=db)._private_key
    one, two = Ledger(db_path=db, private_key=key), Ledger(db_path=db, private_key=key)
    barrier = threading.Barrier(2)
    threads = [
        threading.Thread(target=_legacy_append, args=(led, LedgerEntry(eps_spent=0.1), barrier))
        for led in (one, two)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    ok, reason = one.verify_with_reason()
    assert not ok and "broken chain link" in reason

    db2 = str(tmp_path / "l2.db")
    three, four = Ledger(db_path=db2, private_key=key), Ledger(db_path=db2, private_key=key)
    start = threading.Barrier(8)

    def append(led):
        start.wait(timeout=20)
        led.append(LedgerEntry(eps_spent=0.1))

    threads = [threading.Thread(target=append, args=(three if i % 2 else four,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert three.verify() and len(_linear(three)) == 8


def test_an_unverifiable_ledger_refuses_every_charge_under_a_cap():
    app = _app({**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"})
    c = _client(app)
    _create(c, UNSEEDED, headers=ALICE)
    led = _ctx(app).ledger
    with led.lock:  # truncate behind the head's back: the spend it records is gone
        led._conn.execute(
            "DELETE FROM ledger_entries WHERE id = (SELECT MAX(id) FROM ledger_entries)"
        )
    before = _count(app)
    res = c.post("/api/jobs", json=UNSEEDED, headers=ALICE)
    assert res.status_code == 503 and "does not verify" in res.json()["detail"]
    assert _count(app) == before


# ---------------------------------------------------------- T29 / D-RESET


@pytest.mark.parametrize(
    "env,headers",
    [({"SYNTHPROOF_BUDGETS": "*=1.5"}, {}), (KEYS, ALICE)],
    ids=["budgets", "per-user-keys"],
)
def test_reset_and_tamper_are_refused_while_a_cap_applies(env, headers):
    app = _app(env)
    c = _client(app)
    assert _ctx(app).demo_mode and not _ctx(app).ledger_durable
    _events(c.post("/api/run", json=UNSEEDED, headers=headers).text)
    count = _count(app)
    reset = c.post("/api/ledger/reset", headers=headers)
    tamper = c.post(
        "/api/ledger/tamper", json={"attack_type": "modify_eps", "eps_spent": 0.0}, headers=headers
    )
    assert reset.status_code == 403 and tamper.status_code == 403
    assert "budgets or per-user keys" in reset.json()["detail"]
    assert _count(app) == count
    assert _ctx(app).ledger.get_entries()[-1].eps_spent == CHARGE
    if "SYNTHPROOF_BUDGETS" in env:
        # The recorded spend still counts: a second eps=1 release passes the 1.5 cap.
        assert c.post("/api/run", json=UNSEEDED, headers=headers).status_code == 403


# ---------------------------------------------------------- T24: who may read a job


def test_another_principal_cannot_read_a_job(gate):
    app = _app(KEYS)
    c = _client(app)
    job_id, token, _ = _create(c, UNSEEDED, headers=ALICE)
    stolen = {**BOB, "X-Job-Token": token}
    assert c.get(f"/api/jobs/{job_id}", headers=stolen).status_code == 404
    assert c.get(f"/api/jobs/{job_id}/events", headers=stolen).status_code == 404
    assert c.post(f"/api/jobs/{job_id}/cancel", headers=stolen).status_code == 404
    assert c.get("/api/jobs", headers=BOB).json()["jobs"] == []
    mine = c.get("/api/jobs", headers=ALICE).json()["jobs"]
    assert [j["job_id"] for j in mine] == [job_id]
    assert c.get(f"/api/jobs/{job_id}", headers={**ALICE, "X-Job-Token": token}).status_code == 200


def test_with_auth_off_a_second_client_cannot_read_a_job(gate):
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    job_id, token, _ = _create(c, headers=a)
    for other in ({"X-SynthProof-Session": SB}, {}):
        for tok in ({"X-Job-Token": token}, {}):
            h = {**other, **tok}
            assert c.get(f"/api/jobs/{job_id}", headers=h).status_code == 404
            assert c.get(f"/api/jobs/{job_id}/events", headers=h).status_code == 404
            assert c.post(f"/api/jobs/{job_id}/cancel", headers=h).status_code == 404
        listed = c.get("/api/jobs", headers=other).json()
        assert listed["jobs"] == []
    # A bare shared principal is told why nothing is listed.
    assert c.get("/api/jobs").json()["note"]
    # The owner with the wrong token is refused too, with the same 404.
    wrong = {**a, "X-Job-Token": "x" * 43}
    assert c.get(f"/api/jobs/{job_id}", headers=wrong).status_code == 404
    assert c.get(f"/api/jobs/{job_id}", headers={**a, "X-Job-Token": token}).status_code == 200
    assert [j["job_id"] for j in c.get("/api/jobs", headers=a).json()["jobs"]] == [job_id]


def test_a_malformed_session_header_is_a_400():
    c = _client(_app())
    res = c.post("/api/jobs", json=RUN, headers={"X-SynthProof-Session": "short"})
    assert res.status_code == 400


def test_the_job_token_is_never_accepted_in_the_url(gate):
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    job_id, token, _ = _create(c, headers=a)
    for params in ({"token": token}, {"job_token": token}, {"x_job_token": token}):
        assert c.get(f"/api/jobs/{job_id}", params=params, headers=a).status_code == 404
        assert c.get(f"/api/jobs/{job_id}/events", params=params, headers=a).status_code == 404


def _csv(n=240):
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(4)
    df = pd.DataFrame(
        {
            "age": rng.integers(18, 80, n),
            "hours": rng.integers(1, 60, n),
            "label": rng.choice(["yes", "no"], n),
        }
    )
    return df.to_csv(index=False).encode()


def _upload(c, headers):
    res = c.post(
        "/api/upload", files={"file": ("t.csv", io.BytesIO(_csv()), "text/csv")}, headers=headers
    )
    assert res.status_code == 200, res.text
    return res.json()["id"]


@pytest.mark.parametrize(
    "env,mine,theirs",
    [
        (KEYS, ALICE, BOB),
        ({}, {"X-SynthProof-Session": SA}, {"X-SynthProof-Session": SB}),
    ],
    ids=["per-user-keys", "auth-off-sessions"],
)
def test_another_principal_cannot_run_on_my_upload(env, mine, theirs):
    app = _app(env)
    c = _client(app)
    upload = _upload(c, mine)
    before = _count(app)
    body = {**RUN, "dataset": upload, "target": "label"}
    res = c.post("/api/jobs", json=body, headers=theirs)
    assert res.status_code == 404 and "Unknown dataset" in res.json()["detail"]
    [(ev, _, payload)] = _events(c.post("/api/run", json=body, headers=theirs).text)
    assert ev == "error" and "Unknown dataset" in payload["message"]
    ids = [d["id"] for d in c.get("/api/datasets", headers=theirs).json()["datasets"]]
    assert upload not in ids
    assert _count(app) == before  # a refused config charges nothing
    assert upload in [d["id"] for d in c.get("/api/datasets", headers=mine).json()["datasets"]]
    job_id, _, _ = _create(c, body, headers=mine)
    assert _wait(_job(app, job_id)).status == "done"


# ---------------------------------------------------------- cancel and failure keep the charge


def test_cancel_keeps_the_charge(gate):
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    before = _count(app)
    job_id, token, created = _create(c, headers=a)
    assert created["charge"]["eps_charged"] == CHARGE
    assert gate.reached.wait(timeout=60)
    h = {**a, "X-Job-Token": token}
    res = c.post(f"/api/jobs/{job_id}/cancel", headers=h)
    assert res.status_code == 202 and res.json()["cancel_requested"] is True
    gate.open.set()
    job = _wait(_job(app, job_id))
    assert job.status == "cancelled"
    events = _events(c.get(f"/api/jobs/{job_id}/events", headers=h).text)
    last, _, payload = events[-1]
    assert last == "cancelled" and "done" not in [e for e, _, _ in events]
    assert payload["eps_charged"] == CHARGE
    assert payload["entry_id"] == created["charge"]["entry_id"]
    assert "stays spent" in c.get(f"/api/jobs/{job_id}", headers=h).json()["note"]
    assert _count(app) == before + 1
    assert c.post(f"/api/jobs/{job_id}/cancel", headers=h).status_code == 409


def test_cancel_before_start_keeps_the_charge(gate):
    app = _app({"SYNTHPROOF_JOB_WORKERS": "1"})
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    before = _count(app)
    _create(c, headers=a)  # holds the only worker
    assert gate.reached.wait(timeout=60)
    job_id, token, _ = _create(c, {**RUN, "seed": 8}, headers=a)
    h = {**a, "X-Job-Token": token}
    assert c.get(f"/api/jobs/{job_id}", headers=h).json()["status"] == "queued"
    res = c.post(f"/api/jobs/{job_id}/cancel", headers=h)
    assert res.status_code == 202 and res.json()["status"] == "cancelled"
    assert [e for e, _, _ in _events(c.get(f"/api/jobs/{job_id}/events", headers=h).text)] == [
        "cancelled"
    ]
    assert _count(app) == before + 2  # both were charged; the cancelled one is not refunded


def test_failure_keeps_the_charge_and_sends_no_trace(monkeypatch):
    def broken(*a, on_stage=None, **k):
        on_stage("split", {"fit_rows": 1, "holdout_rows": 1})
        raise RuntimeError("the fit failed")

    monkeypatch.setattr(experiment, "run_cell", broken)
    app = _app()
    before = _count(app)
    events = _events(_client(app).post("/api/run", json=RUN).text)
    kinds = [e for e, _, _ in events]
    assert kinds == ["start", "stage", "error"]
    error = events[-1][2]
    assert error == {"message": "the fit failed", "type": "RuntimeError"}
    assert _count(app) == before + 1


def test_config_errors_charge_nothing():
    app = _app()
    c = _client(app)
    before = _count(app)
    bad_mech = c.post("/api/jobs", json={**RUN, "mechanism": "nope"})
    assert bad_mech.status_code == 400 and "available" in bad_mech.json()["detail"]
    assert c.post("/api/jobs", json={**RUN, "dataset": "missing"}).status_code == 404
    bad_target = c.post("/api/jobs", json={**RUN, "target": "age"})
    assert bad_target.status_code == 400 and "categorical" in bad_target.json()["detail"]["message"]
    [(ev, _, _)] = _events(c.post("/api/run", json={**RUN, "mechanism": "nope"}).text)
    assert ev == "error"
    assert _count(app) == before


def test_capacity_is_refused_before_charging(gate):
    app = _app(
        {
            "SYNTHPROOF_JOB_WORKERS": "1",
            "SYNTHPROOF_JOB_QUEUE": "1",
            "SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL": "5",
        }
    )
    c = _client(app)
    _create(c)
    assert gate.reached.wait(timeout=60)
    _create(c, {**RUN, "seed": 7})
    before = _count(app)
    res = c.post("/api/jobs", json={**RUN, "seed": 8})
    assert res.status_code == 429 and int(res.headers["Retry-After"]) > 0
    assert "Nothing was charged" in res.json()["detail"]
    assert c.post("/api/run", json={**RUN, "seed": 9}).status_code == 429
    assert _count(app) == before


def test_the_per_owner_active_limit_is_refused_before_charging(gate):
    app = _app()  # default: 2 per owner
    c = _client(app)
    _create(c)
    _create(c, {**RUN, "seed": 7})
    before = _count(app)
    assert c.post("/api/jobs", json={**RUN, "seed": 8}).status_code == 429
    assert _count(app) == before


def test_retention_is_per_owner():
    app = _app({**KEYS, "SYNTHPROOF_JOB_RETAIN_PER_PRINCIPAL": "2"})
    c = _client(app)
    bob_id, bob_token, _ = _create(c, UNSEEDED, headers=BOB)
    _wait(_job(app, bob_id))
    for _ in range(5):
        job_id, _, _ = _create(c, UNSEEDED, headers=ALICE)
        _wait(_job(app, job_id))
    assert (
        c.get(f"/api/jobs/{bob_id}", headers={**BOB, "X-Job-Token": bob_token}).status_code == 200
    )
    assert len(c.get("/api/jobs", headers=ALICE).json()["jobs"]) == 2


# ---------------------------------------------------------- T25: replay and idempotency


def test_events_replay_from_an_index_and_from_last_event_id():
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    job_id, token, _ = _create(c, headers=a)
    _wait(_job(app, job_id))
    h = {**a, "X-Job-Token": token}
    url = f"/api/jobs/{job_id}/events"
    full = _events(c.get(url, headers=h).text)
    assert [i for _, i, _ in full] == list(range(len(full)))
    assert full[0][0] == "start" and full[-1][0] == "done"
    assert "job_token" not in full[0][2] and full[0][2]["job_id"] == job_id
    assert _events(c.get(url, params={"from": 2}, headers=h).text) == full[2:]
    assert _events(c.get(url, headers={**h, "Last-Event-ID": "2"}).text) == full[3:]
    # `from` wins over Last-Event-ID.
    assert _events(c.get(url, params={"from": 1}, headers={**h, "Last-Event-ID": "5"}).text) == (
        full[1:]
    )
    before = _count(app)
    for bad in (-1, 100_001):
        assert c.get(url, params={"from": bad}, headers=h).status_code == 400
    assert c.get(url, headers={**h, "Last-Event-ID": "x"}).status_code == 400
    assert _count(app) == before  # replays never charge


def test_idempotency_key_returns_the_same_job_and_charges_once():
    app = _app()
    c = _client(app)
    h = {"X-SynthProof-Session": SA, "Idempotency-Key": "retry-1"}
    before = _count(app)
    one = _create(c, headers=h)
    two = _create(c, headers=h)
    assert one[0] == two[0] and one[1] == two[1]
    assert _count(app) == before + 1
    assert c.post(
        "/api/jobs", json=RUN, headers={**h, "Idempotency-Key": "bad key!"}
    ).status_code == (400)


def _slow_charges(monkeypatch, ctx):
    entered, release = threading.Event(), threading.Event()
    real = ctx.charge_release

    def slow(*a, **k):
        entered.set()
        assert release.wait(timeout=30)
        return real(*a, **k)

    monkeypatch.setattr(ctx, "charge_release", slow)
    return entered, release


def test_a_concurrent_retry_with_the_same_key_charges_once(monkeypatch):
    app = _app()
    entered, release = _slow_charges(monkeypatch, _ctx(app))
    before = _count(app)
    h = {"X-SynthProof-Session": SA, "Idempotency-Key": "same"}
    barrier = threading.Barrier(2)
    out = []

    def post():
        c = TestClient(app)
        barrier.wait(timeout=20)
        out.append(c.post("/api/jobs", json=RUN, headers=h))

    threads = [threading.Thread(target=post) for _ in range(2)]
    for t in threads:
        t.start()
    assert entered.wait(timeout=20)
    time.sleep(0.3)  # the second request is now waiting on the first one's reservation
    release.set()
    for t in threads:
        t.join(timeout=60)
    assert [r.status_code for r in out] == [202, 202]
    assert out[0].json()["job_id"] == out[1].json()["job_id"]
    assert _count(app) == before + 1


def test_a_job_being_charged_is_not_listed(monkeypatch):
    app = _app()
    entered, release = _slow_charges(monkeypatch, _ctx(app))
    a = {"X-SynthProof-Session": SA}
    t = threading.Thread(target=lambda: TestClient(app).post("/api/jobs", json=RUN, headers=a))
    t.start()
    try:
        assert entered.wait(timeout=20)
        res = _client(app).get("/api/jobs", headers=a)
        assert res.status_code == 200 and res.json()["jobs"] == []
    finally:
        release.set()
        t.join(timeout=60)
    assert len(_client(app).get("/api/jobs", headers=a).json()["jobs"]) == 1


# ---------------------------------------------------------- bounds and lifetime


def test_finished_jobs_expire_after_the_ttl():
    app = _app({"SYNTHPROOF_JOB_TTL": "5"})
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    job_id, token, _ = _create(c, headers=a)
    job = _wait(_job(app, job_id))
    h = {**a, "X-Job-Token": token}
    assert c.get(f"/api/jobs/{job_id}", headers=h).status_code == 200
    job.finished_at = time.time() - 6
    assert c.get(f"/api/jobs/{job_id}", headers=h).status_code == 404
    assert c.get("/api/jobs", headers=a).json()["jobs"] == []


def test_a_finished_job_drops_its_table_references(monkeypatch):
    app = _app()
    ctx = _ctx(app)
    tables = []
    real = ctx.subsample

    def tracking(ds, rows, seed):
        out = real(ds, rows, seed)
        tables.append(weakref.ref(out))
        return out

    monkeypatch.setattr(ctx, "subsample", tracking)
    job_id, _, _ = _create(_client(app))
    job = _wait(_job(app, job_id))
    assert job.status == "done" and job.plan is None
    deadline = time.monotonic() + 10
    while tables[0]() is not None and time.monotonic() < deadline:
        gc.collect()
        time.sleep(0.05)
    assert tables and tables[0]() is None, "the finished job still holds its table"


def test_job_ids_are_unguessable_and_validated():
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    one, token, _ = _create(c, headers=a)
    two, _, _ = _create(c, {**RUN, "seed": 2}, headers=a)
    assert JOB_ID_RE.match(one) and JOB_ID_RE.match(two) and one != two
    h = {**a, "X-Job-Token": token}
    for bad in ("job_123", one.upper().replace("JOB_", "job_"), one + "0", "..", "job_" + "g" * 32):
        assert c.get(f"/api/jobs/{bad}", headers=h).status_code == 404


def test_workers_are_daemon_threads():
    app = _app()
    _create(_client(app))
    workers = _ctx(app).jobs.workers
    assert workers and all(w.daemon for w in workers)


def test_a_malformed_job_limit_stops_the_service():
    for name in ("SYNTHPROOF_JOB_WORKERS", "SYNTHPROOF_JOB_TTL", "SYNTHPROOF_JOB_QUEUE"):
        with pytest.raises(ValueError, match=name):
            build_context({name: "zero"})
        with pytest.raises(ValueError, match=name):
            build_context({name: "0"})


def test_the_run_stream_hands_its_creator_the_job_and_token():
    app = _app()
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    events = _events(c.post("/api/run", json=RUN, headers=a).text)
    start = events[0][2]
    assert all(i is None for _, i, _ in events)  # the legacy stream has no id: lines
    job_id, token = start["job_id"], start["job_token"]
    status = c.get(f"/api/jobs/{job_id}", headers={**a, "X-Job-Token": token}).json()
    assert status["status"] == "done"
    assert status["charge"]["entry_id"] == events[-1][2]["ledger"]["entry_id"]
    assert events[-1][2]["sheet"]["ledger_hash"] == status["charge"]["hash"]
