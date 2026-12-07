"""Security review of the channel report and Catch Alice routes (2026-11-04).

Each test pins one finding: what an anonymous caller could make the service do before the fix,
and that it no longer can. Times are generous upper bounds, not benchmarks: the point is the
difference between a fraction of a second and the 30 s one ~40 KB request used to cost.
"""

import json
import time

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.api.security import SMALL_BODY_MAX_BYTES, RateLimiter
from synthproof.audit import boundary
from synthproof.audit.boundary.epsilon import MAX_RECOMPOSED_EVENTS, MAX_SUBSAMPLED_EVENTS
from synthproof.game import alice as game


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(build_context({}), env={}))


def _events(n, rate=None):
    # Distinct noise scales so identical-charge merging cannot shorten the list.
    return [
        {"name": "gaussian", "sensitivity": 1.0, "noise_scale": 5.0 + i * 1e-6, "steps": 1,
         "sampling_rate": rate}
        for i in range(n)
    ]  # fmt: skip


def _sheet(events):
    return {"delta": 1e-5, "total_proved_eps": 1.0, "mechanism_events": events}


def _rb5(sheet):
    return [f for f in boundary.audit_sheet(sheet).findings if f.code == "RB5"]


# --------------------------------------------------------------- F1: recomposition cost (DoS)


def test_an_event_list_over_the_cap_is_not_recomposed_and_is_cheap():
    t0 = time.perf_counter()
    found = _rb5(_sheet(_events(MAX_RECOMPOSED_EVENTS * 12)))
    assert time.perf_counter() - t0 < 2.0
    assert [f.severity for f in found] == [boundary.UNVERIFIABLE]
    assert "at most" in found[0].finding


def test_subsampled_events_have_their_own_tighter_cap():
    found = _rb5(_sheet(_events(MAX_SUBSAMPLED_EVENTS + 1, rate=0.01)))
    assert [f.severity for f in found] == [boundary.UNVERIFIABLE]


def test_a_list_at_the_cap_is_still_recomposed():
    found = _rb5(_sheet(_events(MAX_RECOMPOSED_EVENTS)))
    assert len(found) == 1 and "at most" not in found[0].finding
    assert found[0].severity in (boundary.NOTE, boundary.LEAK)  # it was actually recomposed


def test_the_report_endpoint_answers_a_huge_event_list_quickly(client):
    sheet = _sheet(_events(300))
    assert len(json.dumps({"sheet": sheet})) < SMALL_BODY_MAX_BYTES  # under the body cap
    t0 = time.perf_counter()
    r = client.post("/api/channels/report", json={"sheet": sheet})
    assert r.status_code == 200, r.text
    assert time.perf_counter() - t0 < 5.0
    c1 = next(c for c in r.json()["channels"] if c["channel"] == "C1")
    assert c1["verdict"] == "unverifiable"


# --------------------------------------------------------------- F2: input validation (500s)


@pytest.mark.parametrize("value", [True, 7, 1.5, "x", ["tstr"], [{"tstr": 1}]])
def test_a_non_object_evaluation_is_reported_not_a_server_error(client, value):
    r = client.post("/api/channels/report", json={"sheet": {"evaluation": value}})
    assert r.status_code == 200, r.text
    names = [c["name"] for c in r.json()["channels"]]
    assert "evaluation (not an object)" in names


# --------------------------------------------------------------- F3: request body size (memory)


@pytest.mark.parametrize(
    "path",
    ["/api/channels/report", "/api/alice/challenge", "/api/alice/guess", "/api/alice/simulate"],
)
def test_an_oversized_body_is_refused_before_it_is_read(client, path):
    pad = "x" * (SMALL_BODY_MAX_BYTES + 1)
    r = client.post(path, content=json.dumps({"sheet": {"pad": pad}}),
                    headers={"content-type": "application/json"})  # fmt: skip
    assert r.status_code == 413
    assert "too large" in r.json()["detail"]


def test_a_chunked_body_with_no_length_is_counted_too(client):
    chunk = b"x" * 8192

    def body():
        yield b'{"sheet": {"pad": "'
        for _ in range(SMALL_BODY_MAX_BYTES // len(chunk) + 2):
            yield chunk
        yield b'"}}'

    r = client.post("/api/channels/report", content=body(),
                    headers={"content-type": "application/json"})  # fmt: skip
    assert r.status_code == 413


def test_a_normal_sheet_passes_the_size_cap(client):
    r = client.post("/api/channels/report", json={"sheet": {"seed": None, "num_rows": 100}})
    assert r.status_code == 200


def test_routes_outside_the_cap_are_not_affected(client):
    pad = "x" * (SMALL_BODY_MAX_BYTES + 1)
    r = client.post("/api/certificate/verify", json={"sheet": {"pad": pad}})
    assert r.status_code != 413


# --------------------------------------------------------------- F4: rate limiter memory


def test_the_rate_limiter_forgets_idle_clients():
    rl = RateLimiter(per_minute=5)
    for i in range(RateLimiter.SWEEP_AT):
        rl.check(f"client:{i}", now=0.0)
    assert len(rl) == RateLimiter.SWEEP_AT
    rl.check("client:new", now=61.0)  # a minute later every earlier key is idle
    assert len(rl) == 1


def test_the_sweep_keeps_clients_still_inside_their_window():
    rl = RateLimiter(per_minute=2)
    rl.check("busy", now=50.0)
    rl.check("busy", now=50.0)
    for i in range(RateLimiter.SWEEP_AT):
        rl.check(f"idle:{i}", now=0.0)
    rl.check("new", now=61.0)
    with pytest.raises(HTTPException) as exc:  # "busy" kept its two hits
        rl.check("busy", now=61.0)
    assert exc.value.status_code == 429


# --------------------------------------------------------------- F5: replay cost, store memory


def test_replay_is_computed_once_per_challenge(monkeypatch):
    ch = game.new_challenge(["seed"])
    calls = []
    real = game.release
    monkeypatch.setattr(game, "release", lambda df, seed: calls.append(seed) or real(df, seed))
    first = game.replay(ch)
    assert game.replay(ch) == first and game.replay(ch) == first
    assert len(calls) == 2  # one release per candidate world, once


def test_a_stored_challenge_keeps_the_hash_not_the_table(client):
    r = client.post("/api/alice/challenge", json={"publish": ["seed"]})
    assert r.status_code == 200
    body = r.json()
    assert body["sample_rows"] and body["synthetic_rows"] == game.SYNTH_ROWS
    stored = client.app.state.alice_store.get(body["challenge_id"])
    assert len(stored.table) == 0 and stored.table_sha256
    replay = client.post("/api/alice/replay", json={"challenge_id": body["challenge_id"]})
    assert replay.status_code == 200 and replay.json()["match"] in ("in", "out")


# --------------------------------------------------------------- secrets: nothing before the guess


@pytest.mark.parametrize("publish", [[], ["row_count"], ["bounds"]])
def test_no_pre_guess_response_carries_the_seed_or_the_world(client, publish):
    r = client.post("/api/alice/challenge", json={"publish": publish})
    assert r.status_code == 200
    body = r.json()
    stored = client.app.state.alice_store.get(body["challenge_id"])
    text = r.text
    assert body["published"]["seed"] is None
    assert str(stored.seed) not in text  # the value, anywhere in the response
    assert not {"world", "truth", "seed", "sheet"} & set(body)
    refused = client.post("/api/alice/replay", json={"challenge_id": body["challenge_id"]})
    assert refused.status_code == 409 and str(stored.seed) not in refused.text


def test_the_synthetic_row_count_does_not_depend_on_the_world():
    assert len(game.release(game.world_table("in"), 5).table) == game.SYNTH_ROWS
    assert len(game.release(game.world_table("out"), 5).table) == game.SYNTH_ROWS


def test_a_challenge_id_is_unguessable_and_single_use(client):
    r = client.post("/api/alice/challenge", json={"publish": []})
    cid = r.json()["challenge_id"]
    assert len(cid) >= 22  # 16 random bytes, url-safe
    assert (
        client.post("/api/alice/guess", json={"challenge_id": cid, "guess": "in"}).status_code
        == 200
    )
    again = client.post("/api/alice/guess", json={"challenge_id": cid, "guess": "in"})
    assert again.status_code == 404
