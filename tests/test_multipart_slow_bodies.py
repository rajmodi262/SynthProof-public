"""Slow and stalled multipart bodies cannot lock other callers out or pin memory (F3 review).

Each test sends a body that trickles or stalls, through httpx's ASGITransport, which hands the app
the request body chunk by chunk as the generator yields it, so an upload in progress really is in
progress on the server. Every wait has its own deadline, so a regression fails the test instead of
hanging it.

  * One principal trickling two audits must not get a second principal a 429: at most one audit
    per principal is in flight, and the global audit slots are taken only once the body has
    arrived (finding: one principal could hold both global slots indefinitely).
  * A stalled body loses its read after the read deadline (408), on /api/audit/external,
    /api/upload and /api/upload/preview (finding: upload routes held stalled bodies in RAM with no
    deadline and no limit on how many were in flight).
  * Multipart reads in flight are capped per caller, so one caller cannot open hundreds.
"""

import asyncio
import json

import httpx
import pytest

from synthproof.api import memory_form
from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.api.routes import audit as audit_route

BOUNDARY = "slowbodyboundary"
RELEASE = b"a,b\n1,2\n3,4\n5,6\n"
DEADLINE = 10.0  # no single wait in these tests may take longer than this


def _head(field: str, filename: str) -> bytes:
    return (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
        "Content-Type: text/csv\r\n\r\n"
    ).encode() + b"a,b\n1,2\n"


def _tail() -> bytes:
    return f"\r\n--{BOUNDARY}--\r\n".encode()


def _whole(field: str, filename: str, content: bytes) -> bytes:
    return (
        (
            f"--{BOUNDARY}\r\n"
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            "Content-Type: text/csv\r\n\r\n"
        ).encode()
        + content
        + _tail()
    )


async def _trickle(field: str, filename: str, stop: asyncio.Event, step: float = 0.05):
    """A body that sends a row every `step` seconds until `stop`, then closes the form."""
    yield _head(field, filename)
    while not stop.is_set():
        await asyncio.sleep(step)
        yield b"7,8\n"
    yield _tail()


async def _stall(field: str, filename: str, stop: asyncio.Event):
    """A body that sends its first chunk and then nothing until `stop`."""
    yield _head(field, filename)
    await stop.wait()
    yield _tail()


HEADERS = {"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"}


def _client(app, key=None, host="127.0.0.1"):
    headers = dict(HEADERS)
    if key:
        headers["X-API-Key"] = key
    transport = httpx.ASGITransport(app=app, client=(host, 40000))
    return httpx.AsyncClient(transport=transport, base_url="http://test", headers=headers)


def _run(coro):
    return asyncio.run(asyncio.wait_for(coro, DEADLINE * 3))


def test_one_principal_trickling_two_audits_cannot_lock_out_another():
    env = {"SYNTHPROOF_API_KEYS": "alice=k-alice-slow,bob=k-bob-slow"}
    app = create_app(build_context(env), env=env)

    async def scenario():
        stop = asyncio.Event()
        async with _client(app, "k-alice-slow") as alice, _client(app, "k-bob-slow") as bob:
            slow = [
                asyncio.create_task(
                    alice.post("/api/audit/external", content=_trickle("release", "r.csv", stop))
                )
                for _ in range(audit_route.MAX_CONCURRENT)
            ]
            await asyncio.sleep(0.4)  # both of Alice's bodies are arriving now
            try:
                res = await asyncio.wait_for(
                    bob.post("/api/audit/external", content=_whole("release", "r.csv", RELEASE)),
                    DEADLINE,
                )
            finally:
                stop.set()
            alice_codes = sorted(
                r.status_code for r in await asyncio.wait_for(asyncio.gather(*slow), DEADLINE)
            )
            return res, alice_codes

    res, alice_codes = _run(scenario())
    assert res.status_code == 200, res.text
    # Alice's second audit was refused while her first was still arriving; the first finished.
    assert alice_codes == [200, 429], alice_codes


def test_a_second_audit_from_the_same_principal_is_refused_with_a_fixed_string():
    app = create_app(build_context({}), env={})

    async def scenario():
        stop = asyncio.Event()
        async with _client(app) as c:
            first = asyncio.create_task(
                c.post("/api/audit/external", content=_stall("release", "r.csv", stop))
            )
            await asyncio.sleep(0.3)
            try:
                second = await asyncio.wait_for(
                    c.post("/api/audit/external", content=_whole("release", "r.csv", RELEASE)),
                    DEADLINE,
                )
            finally:
                stop.set()
            await asyncio.wait_for(first, DEADLINE)
            return second

    second = _run(scenario())
    assert second.status_code == 429
    assert second.json()["detail"] == audit_route.ONE_AT_A_TIME
    assert second.headers.get("Retry-After")


@pytest.mark.parametrize(
    "path,field",
    [
        ("/api/audit/external", "release"),
        ("/api/upload", "file"),
        ("/api/upload/preview", "file"),
    ],
)
def test_a_stalled_body_loses_its_read_at_the_read_deadline(monkeypatch, path, field):
    monkeypatch.setattr(memory_form, "READ_TIMEOUT_S", 0.5)
    app = create_app(build_context({}), env={})

    async def scenario():
        stop = asyncio.Event()
        try:
            async with _client(app) as c:
                return await asyncio.wait_for(
                    c.post(path, content=_stall(field, "r.csv", stop)), DEADLINE
                )
        finally:
            stop.set()

    res = _run(scenario())
    assert res.status_code == 408, res.text
    assert res.json()["detail"] == memory_form.TOO_SLOW_BODY
    # The read was given back: the next request from the same caller is read normally.
    assert memory_form._READS.in_flight() == 0


def test_a_trickled_body_loses_its_read_at_the_read_deadline(monkeypatch):
    monkeypatch.setattr(memory_form, "READ_TIMEOUT_S", 0.5)
    app = create_app(build_context({}), env={})

    async def scenario():
        stop = asyncio.Event()
        try:
            async with _client(app) as c:
                return await asyncio.wait_for(
                    c.post("/api/upload", content=_trickle("file", "r.csv", stop)), DEADLINE
                )
        finally:
            stop.set()

    res = _run(scenario())
    assert res.status_code == 408 and res.json()["detail"] == memory_form.TOO_SLOW_BODY


def test_stalled_reads_are_capped_per_caller_and_do_not_block_another_caller():
    app = create_app(build_context({}), env={})
    cap = memory_form.MAX_READS_PER_CALLER

    async def scenario():
        stop = asyncio.Event()
        async with (
            _client(app, host="127.0.0.11") as mallory,
            _client(app, host="127.0.0.12") as bob,
        ):
            stalled = [
                asyncio.create_task(
                    mallory.post("/api/upload/preview", content=_stall("file", "r.csv", stop))
                )
                for _ in range(cap)
            ]
            await asyncio.sleep(0.3)
            try:
                over = await asyncio.wait_for(
                    mallory.post("/api/upload/preview", content=_whole("file", "r.csv", RELEASE)),
                    DEADLINE,
                )
                other = await asyncio.wait_for(
                    bob.post("/api/upload/preview", content=_whole("file", "r.csv", RELEASE)),
                    DEADLINE,
                )
            finally:
                stop.set()
            done = await asyncio.wait_for(asyncio.gather(*stalled), DEADLINE)
            return over, other, done

    over, other, done = _run(scenario())
    assert over.status_code == 429, over.text
    assert over.json()["detail"] == memory_form.TOO_MANY_READS
    assert over.headers.get("Retry-After")
    assert other.status_code == 200, other.text
    assert all(r.status_code == 200 for r in done)
    assert memory_form._READS.in_flight() == 0


def test_the_global_read_cap_is_a_fixed_429():
    gate = memory_form.InFlight(total=1, per_key=1)
    assert gate.try_enter("a") is None
    assert gate.try_enter("b") == "total"
    assert gate.try_enter("a") == "total"
    gate.leave("a")
    assert gate.try_enter("b") is None and gate.in_flight() == 1
    gate.leave("b")
    assert gate.in_flight() == 0


def test_a_normal_upload_still_works_through_the_guard():
    app = create_app(build_context({}), env={})

    async def scenario():
        async with _client(app) as c:
            body = _whole(
                "file", "r.csv", b"a,b\n" + b"".join(b"%d,%d\n" % (i, i) for i in range(40))
            )
            return await c.post("/api/upload", content=body)

    res = _run(scenario())
    assert res.status_code == 200, res.text
    assert json.loads(res.text)["id"].startswith("upload:")
    assert memory_form._READS.in_flight() == 0
