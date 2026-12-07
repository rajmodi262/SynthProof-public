"""Regression tests for the F1 review findings (commit 7cda4bf), one block per finding.

Each test reproduced its finding at 7cda4bf before the fix and is kept as the regression test:

* R1   a capped principal that does not hold the table got record-level diagnostics of it
* R2   the ledger charged one fit while the release published the outputs of two
* R3   rewriting a non-tip ledger row lowered a capped actor's spend and the cap trusted it
* R4   finished jobs of a few owners locked every other owner out for the TTL (also R7, R14)
* R5   a sessionless caller could take another sessionless caller's job token by its key
* R6   a cancelled heavy job held a worker on the heavy semaphore (also R13)
* R9   an idempotent retry with a different body silently returned the earlier job
"""

import sqlite3
import time

import pytest

from synthproof.accounting.accountant import Accountant
from synthproof.api import jobs as jobs_mod
from synthproof.api.jobs import JobLimits, JobRegistry
from synthproof.api.main import create_app
from synthproof.frontier import experiment
from synthproof.ledger.ledger import BudgetExceeded, Ledger, LedgerUnverifiable
from synthproof.ledger.types import LedgerEntry
from tests import test_jobs as _test_jobs
from tests.test_jobs import (
    ALICE,
    KEYS,
    RUN,
    SA,
    SB,
    _client,
    _count,
    _create,
    _ctx,
    _events,
    _job,
    _upload,
    _wait,
)

SC = "c" * 43
UNSEEDED = {k: v for k, v in RUN.items() if k != "seed"}
gate = _test_jobs.gate  # the fixture that holds a release after its first stage


@pytest.fixture(autouse=True)
def _stop_jobs():
    yield
    for registry in list(JobRegistry._INSTANCES):
        registry.shutdown(join_s=2.0)


def _app(env=None):
    return create_app(env=env or {})


def _stage(events, name):
    return [p for e, _, p in events if e == "stage" and p.get("stage") == name]


def _done(events):
    [done] = [p for e, _, p in events if e == "done"]
    return done


# ------------------------------------------------------------------ R1: diagnostics


def _assert_no_record_level_diagnostics(events):
    start = [p for e, _, p in events if e == "start"][0]
    assert start["dataset"]["rows"] is None
    for split in _stage(events, "split"):
        assert "fit_rows" not in split and "holdout_rows" not in split
    for canaries in _stage(events, "canaries"):
        assert "fraction_of_fit" not in canaries
    done = _done(events)
    assert done["cloud"]["real"] == []
    assert done["histograms"], "the synthetic histograms are still sent"
    for hist in done["histograms"].values():
        assert hist["real"] == [] and hist["real_out_of_range"] is None
        assert hist["synthetic"]
    if done["correlations"] is not None:
        assert done["correlations"]["real"] is None and done["correlations"]["synth"]
    assert done["attack"]["num_train"] is None and done["attack"]["num_test"] is None
    assert done["diagnostics_withheld"]


def test_a_capped_principal_gets_no_record_level_diagnostics_of_a_table_it_does_not_hold():
    app = _app({**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"})
    c = _client(app)
    events = _events(c.post("/api/run", json=UNSEEDED, headers=ALICE).text)
    assert events[0][2]["seed"] is None  # drawn, and never sent to a non-holder
    _assert_no_record_level_diagnostics(events)
    # Replay serves the same stored events: nothing withheld comes back that way either.
    start = events[0][2]
    h = {**ALICE, "X-Job-Token": start["job_token"]}
    replay = _events(c.get(f"/api/jobs/{start['job_id']}/events", headers=h).text)
    _assert_no_record_level_diagnostics(replay)


def test_a_non_holder_error_never_quotes_the_exception(monkeypatch):
    def broken(*a, on_stage=None, **k):
        raise RuntimeError("cell value 4242-SECRET")

    monkeypatch.setattr(experiment, "run_cell", broken)
    app = _app({**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"})
    events = _events(_client(app).post("/api/run", json=UNSEEDED, headers=ALICE).text)
    error = events[-1][2]
    assert events[-1][0] == "error" and "4242" not in error["message"]
    assert error["type"] == "RuntimeError"


def test_a_non_holder_cannot_choose_the_seed():
    app = _app({**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"})
    c = _client(app)
    before = _count(app)
    res = c.post("/api/jobs", json=RUN, headers=ALICE)
    assert res.status_code == 400 and "seed" in res.json()["detail"]["message"]
    assert _count(app) == before


@pytest.mark.parametrize("how", ["own-upload", "operator"])
def test_the_data_holder_still_gets_the_diagnostics(how):
    env = {**KEYS, "SYNTHPROOF_BUDGETS": "alice=10"}
    body = RUN
    if how == "operator":
        env["SYNTHPROOF_OPERATORS"] = "alice"
    app = _app(env)
    c = _client(app)
    if how == "own-upload":
        body = {**RUN, "dataset": _upload(c, ALICE), "target": "label"}
    events = _events(c.post("/api/run", json=body, headers=ALICE).text)
    done = _done(events)
    assert done["cloud"]["real"] and done["diagnostics_withheld"] is None
    assert all(h["real"] for h in done["histograms"].values())
    assert isinstance(events[0][2]["dataset"]["rows"], int)


# ------------------------------------------------------------------ R2: two fits, one charge


def test_the_charge_covers_every_fit_the_release_published(monkeypatch):
    made = []

    class Recording(Accountant):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)

    monkeypatch.setattr(experiment, "Accountant", Recording)
    app = _app()
    events = _events(_client(app).post("/api/run", json=RUN).text)
    done = _done(events)
    entry = _ctx(app).ledger.get_entries()[-1]
    assert len(made) == 2, "the console release fits twice: audit fit and utility fit"
    totals = [a.total() for a in made]
    # Basic composition of every accountant run_cell used: the charge is at least that.
    assert entry.eps_spent >= sum(totals) * (1 - 1e-9)
    assert entry.delta >= sum(a.budget.delta for a in made) * (1 - 1e-9)
    # The signed sheet's epsilon is the release's, both fits composed, and never above the charge.
    sheet = done["sheet"]
    assert sheet["total_proved_eps"] >= max(totals) * (1 + 1e-3)
    assert sheet["total_proved_eps"] <= entry.eps_spent
    assert done["ledger"]["eps_charged"] == entry.eps_spent
    assert sheet["delta"] <= entry.delta


# ------------------------------------------------------------------ R3: ledger rewrite


def test_rewriting_an_older_spend_does_not_reopen_a_cap(tmp_path):
    db = str(tmp_path / "ledger.db")
    led = Ledger(db_path=db)
    led.append(LedgerEntry(eps_spent=1.0, actor="u"), cap=2.0)
    led.append(LedgerEntry(eps_spent=0.1, actor="v"), cap=2.0)
    with pytest.raises(BudgetExceeded):
        led.append(LedgerEntry(eps_spent=1.5, actor="u"), cap=2.0)
    with sqlite3.connect(db) as conn:  # another process with write access to the file
        conn.execute("UPDATE ledger_entries SET eps_spent = 0 WHERE actor = 'u'")
    assert not led.verify()
    count = len(led.get_entries())
    with pytest.raises(LedgerUnverifiable):
        led.append(LedgerEntry(eps_spent=1.5, actor="u"), cap=2.0)
    assert len(led.get_entries()) == count


# ------------------------------------------------------------------ R4 / R7 / R14: retention


def test_a_new_owner_can_submit_when_the_instance_is_full_of_other_owners_finished_jobs():
    app = _app({"SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL": "8", "SYNTHPROOF_JOB_QUEUE": "8"})
    _ctx(app).jobs.limits = JobLimits(
        retain_total=4, retain_per_owner=2, active_per_owner=8, queue=8
    )
    c = _client(app)
    for session in (SA, SB):
        for seed in (1, 2):
            job_id, _, _ = _create(c, {**RUN, "seed": seed}, {"X-SynthProof-Session": session})
            _wait(_job(app, job_id))
    res = c.post("/api/jobs", json=RUN, headers={"X-SynthProof-Session": SC})
    assert res.status_code == 202, res.text
    assert len(_ctx(app).jobs._jobs) <= 4


def test_rotating_the_session_header_does_not_create_new_quota(gate):
    app = _app()  # default: 2 active per owner
    c = _client(app)
    _create(c, headers={"X-SynthProof-Session": SA})
    _create(c, {**RUN, "seed": 7}, headers={"X-SynthProof-Session": SB})
    before = _count(app)
    res = c.post("/api/jobs", json={**RUN, "seed": 8}, headers={"X-SynthProof-Session": SC})
    assert res.status_code == 429
    assert _count(app) == before


# ------------------------------------------------------------------ R5 / R9: idempotency


def test_sessionless_callers_cannot_share_a_job_by_its_idempotency_key():
    app = _app()
    c = _client(app)
    before = _count(app)
    a = c.post("/api/jobs", json=RUN, headers={"Idempotency-Key": "nightly-1"})
    b = c.post("/api/jobs", json={**RUN, "seed": 99}, headers={"Idempotency-Key": "nightly-1"})
    tokens = [r.json().get("job_token") for r in (a, b) if r.status_code == 202]
    assert len(tokens) < 2 or tokens[0] != tokens[1]
    assert a.status_code == 400 and b.status_code == 400
    assert "session" in str(a.json()["detail"]).lower()
    assert _count(app) == before


def test_an_idempotent_retry_with_a_different_body_is_refused():
    app = _app()
    c = _client(app)
    h = {"X-SynthProof-Session": SA, "Idempotency-Key": "retry-2"}
    job_id, token, _ = _create(c, headers=h)
    before = _count(app)
    res = c.post("/api/jobs", json={**RUN, "target_eps": 0.5}, headers=h)
    assert res.status_code == 422, res.text
    assert _count(app) == before
    # The same body still returns the same job.
    again = _create(c, headers=h)
    assert again[0] == job_id and again[1] == token
    # A body without a seed matches itself: the seed drawn for it is not part of the request.
    unseeded = {k: v for k, v in RUN.items() if k != "seed"}
    h2 = {**h, "Idempotency-Key": "retry-3"}
    one, two = _create(c, unseeded, h2), _create(c, unseeded, h2)
    assert one[0] == two[0]


# ------------------------------------------------------------------ R6 / R13: heavy jobs


@pytest.fixture
def held_heavy(monkeypatch):
    """`moments` is treated as heavy, and a heavy fit is 'running': the semaphore is held."""
    monkeypatch.setattr(jobs_mod, "HEAVY_MECHANISMS", frozenset({"moments"}))
    holders = []

    def hold(app):
        sem = _ctx(app).jobs._heavy
        assert sem.acquire(timeout=5)
        holders.append(sem)

    yield hold
    for sem in holders:
        sem.release()


@pytest.mark.parametrize("cancel", [True, False], ids=["cancelled-heavy", "queued-heavy"])
def test_light_jobs_never_wait_behind_a_heavy_one(held_heavy, cancel):
    app = _app({"SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL": "8", "SYNTHPROOF_JOB_QUEUE": "8"})
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    held_heavy(app)
    heavy = [_create(c, {**RUN, "mechanism": "moments", "seed": s}, a) for s in (1, 2)]
    time.sleep(0.5)  # give any worker the chance to pick the heavy jobs up
    if cancel:
        for job_id, token, _ in heavy:
            res = c.post(f"/api/jobs/{job_id}/cancel", headers={**a, "X-Job-Token": token})
            assert res.status_code == 202
    light_id, _, _ = _create(c, {**RUN, "seed": 3}, a)
    assert _wait(_job(app, light_id), timeout=60).status == "done"


def test_cancelled_queued_jobs_do_not_grow_the_queue(held_heavy):
    app = _app({"SYNTHPROOF_JOB_ACTIVE_PER_PRINCIPAL": "8"})
    c = _client(app)
    a = {"X-SynthProof-Session": SA}
    held_heavy(app)
    registry = _ctx(app).jobs
    for seed in range(3 * registry.limits.capacity):
        job_id, token, _ = _create(c, {**RUN, "mechanism": "moments", "seed": seed}, a)
        res = c.post(f"/api/jobs/{job_id}/cancel", headers={**a, "X-Job-Token": token})
        assert res.status_code == 202
    pending = getattr(registry, "pending", None)
    queued = pending() if pending is not None else registry._queue.qsize()
    assert queued <= registry.limits.capacity
