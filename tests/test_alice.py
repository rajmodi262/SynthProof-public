"""Catch Alice (Door 1): the game engine and its API.

What could make the game argue the wrong thing: a challenge response that leaks the secret world
(the visitor would "win" through the API, not the release); a replay that works without the
seed; a robot on the table alone that beats the DP bound (the lesson would be false); a game
release that is not the audited pipeline (the lesson would be about some other code).
"""

import json
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.audit.channels import cached_evidence
from synthproof.game import alice as game

# Sampling tolerance for a win rate over n fair trials: three standard deviations of a
# proportion at p = 1/2. The bound on any attacker is exact; the robot's rate is an estimate.
TABLE_TRIALS = 120
TOLERANCE = 3 * np.sqrt(0.25 / TABLE_TRIALS)


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(build_context({}), env={}))


# --------------------------------------------------------------------------- the worlds


def test_alice_is_the_only_person_of_her_age_and_the_worlds_differ_by_her_alone():
    w = game.worlds()
    assert len(w.out) == game.N_OUT and len(w.inn) == game.N_OUT + 1
    assert (w.out["age"] < w.alice["age"]).all()
    assert w.inn.iloc[:-1].equals(w.out)
    assert w.inn.iloc[-1].to_dict() == w.alice
    assert game.worlds() is w  # deterministic and cached: both worlds are public


def test_the_game_release_is_the_audited_pipeline():
    from scripts.run_channel_audit_ext import release as audited_release

    df = game.worlds().inn
    mine = game.release(df, 11)
    theirs, proved, _ = audited_release(SimpleNamespace(schema=game.SCHEMA), "pairwise", df, 11)
    assert mine.table.equals(theirs)
    assert mine.proved_eps == proved


def test_the_proved_epsilon_does_not_depend_on_the_world():
    w = game.worlds()
    assert game.release(w.inn, 3).proved_eps == game.release(w.out, 3).proved_eps


def test_the_dp_bound_is_the_fair_prior_formula():
    assert game.dp_bound(0.0, 0.0) == 0.5
    assert game.dp_bound(1.0, 1e-2) == pytest.approx((np.e + 1e-2) / (1 + np.e))


# --------------------------------------------------------------------------- the attacks


@pytest.mark.parametrize("world", ["in", "out"])
def test_the_row_count_attack_is_always_correct(world):
    assert game.attack("row_count", world, 0) == world


@pytest.mark.parametrize("world", ["in", "out"])
def test_the_bounds_attack_is_always_correct_for_alice(world):
    assert game.attack("bounds", world, 0) == world


@pytest.mark.parametrize("world", ["in", "out"])
def test_seed_replay_identifies_the_true_world(world):
    ch = game.new_challenge(["seed"], world=world, seed=12345)
    r = game.replay(ch)
    assert r["match"] == world
    assert r[f"{world}_sha256"] == r["published_sha256"]
    other = "out" if world == "in" else "in"
    assert r[f"{other}_sha256"] != r["published_sha256"]


def test_replay_is_refused_without_a_published_seed():
    ch = game.new_challenge(["row_count", "bounds"], world="in", seed=1)
    with pytest.raises(game.ReplayRefused):
        game.replay(ch)


def test_the_table_only_robot_stays_within_the_dp_bound():
    s = game.simulate([], TABLE_TRIALS, rng=np.random.default_rng(2026))
    assert s["trials"] == TABLE_TRIALS
    assert s["decided_by"] == "table"
    assert s["win_rate"] <= s["dp_bound"] + TOLERANCE
    assert s["dp_bound"] == pytest.approx(game.dp_bound(s["proved_eps"], game.DELTA))


@pytest.mark.skipif(
    sys.gettrace() is not None,
    reason="a tracer (coverage, a debugger) slows the simulation several-fold; the interactivity "
    "budget is only meaningful untraced",
)
def test_a_table_only_simulation_stays_interactive():
    # Generous: the trial cap is sized for ~6 s on a laptop. Timed separately from the bound
    # check so a slow, traced CI run cannot fail a correctness test (it did under full-suite
    # coverage on 2026-11-05 while passing alone).
    t0 = time.perf_counter()
    game.simulate([], TABLE_TRIALS, rng=np.random.default_rng(2026))
    assert time.perf_counter() - t0 < 30


def test_every_side_channel_robot_wins_every_time():
    rng = np.random.default_rng(5)
    for publish in (["row_count"], ["bounds"], ["seed"]):
        s = game.simulate(publish, 20, rng=rng)
        assert s["wins"] == s["trials"] == 20, publish


def test_a_simulation_is_capped_by_its_release_budget():
    s = game.simulate(["seed"], game.MAX_TRIALS, rng=np.random.default_rng(0))
    assert s["trials"] == game.MAX_RELEASES_PER_SIMULATION // 2
    assert s["cap_note"]
    with pytest.raises(ValueError):
        game.simulate([], game.MAX_TRIALS + 1)


def test_the_strongest_published_channel_decides():
    assert game.decisive_channel([]) == "table"
    assert game.decisive_channel(["bounds", "row_count"]) == "row_count"
    assert game.decisive_channel(["bounds", "seed"]) == "seed"


# --------------------------------------------------------------------------- what is shown


@pytest.mark.parametrize("publish", [[], ["row_count"], ["bounds"], ["seed"]])
def test_the_challenge_view_never_contains_the_world(publish):
    for world in ("in", "out"):
        view = game.public_view(game.new_challenge(publish, world=world, seed=99))
        assert "world" not in view and "truth" not in view
        assert "sheet" not in view  # the sheet would carry num_rows even unpublished rounds
        pub = view["published"]
        assert (pub["row_count"] is not None) == ("row_count" in publish)
        assert (pub["age_max"] is not None) == ("bounds" in publish)
        assert (pub["seed"] is not None) == ("seed" in publish)
        assert len(view["sample_rows"]) <= game.SAMPLE_ROWS


def test_a_table_only_view_is_identical_in_shape_across_worlds():
    a = game.public_view(game.new_challenge([], world="in", seed=4))
    b = game.public_view(game.new_challenge([], world="out", seed=4))
    assert a.keys() == b.keys()
    for k in ("published", "synthetic_rows", "proved_eps", "real_look_alikes_without_alice"):
        assert a[k] == b[k]


def test_the_sheet_carries_only_what_was_published():
    ch = game.new_challenge([], world="in", seed=2)
    assert "num_rows" not in ch.sheet and ch.sheet["seed"] is None
    assert ch.sheet["domain_source"] == "declared"
    ch = game.new_challenge(["row_count", "bounds", "seed"], world="in", seed=2)
    assert ch.sheet["num_rows"] == game.N_OUT + 1 and ch.sheet["seed"] == 2
    assert ch.sheet["domain_source"] == "inferred-nonprivate"


# --------------------------------------------------------------------------- the store


def test_the_store_is_bounded_in_number():
    store = game.ChallengeStore(cap=3)
    ch = game.new_challenge([], world="out", seed=1)
    keys = [store.put(ch) for _ in range(5)]
    assert len(store) == 3
    assert store.get(keys[0]) is None and store.get(keys[-1]) is ch


def test_the_store_forgets_after_its_ttl():
    now = [0.0]
    store = game.ChallengeStore(cap=10, ttl_seconds=60, clock=lambda: now[0])
    key = store.put(game.new_challenge([], world="out", seed=1))
    now[0] = 59.0
    assert store.get(key) is not None
    now[0] = 61.0
    assert store.get(key) is None and len(store) == 0


def test_the_default_store_matches_the_stated_limits():
    store = game.ChallengeStore()
    assert store.cap == 1000 and store.ttl == 30 * 60


# --------------------------------------------------------------------------- evidence


def test_the_checker_record_matches_the_results_generator():
    from scripts.build_results_docs import _checker_tally

    ev = cached_evidence()
    record = game.checker_record(ev)
    missed = over = 0
    for src in ev["sources"]:
        _agree, fn, fp = _checker_tally(json.loads((game.ROOT / src).read_text(encoding="utf-8")))
        missed += fn
        over += fp
    assert (record["missed"], record["over_flags"]) == (missed, over)
    assert record["configurations"] == ev["configurations"]
    assert record["studies"]["W14b"]["configurations"] == len(
        [s for s in ev["sources"] if "/ext/" in s]
    )


# --------------------------------------------------------------------------- the API


def test_api_challenge_then_guess(client):
    r = client.post("/api/alice/challenge", json={"publish": ["row_count"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert "world" not in json.dumps(body).replace("rows_with", "")  # no 'world' key anywhere
    n = body["published"]["row_count"]
    assert n in (body["rows_with_alice"], body["rows_without_alice"])
    assert body["published"]["seed"] is None and body["published"]["age_max"] is None
    guess = "in" if n == body["rows_with_alice"] else "out"
    v = client.post("/api/alice/guess", json={"challenge_id": body["challenge_id"], "guess": guess})
    assert v.status_code == 200, v.text
    verdict = v.json()
    assert verdict["correct"] and verdict["truth"] == guess
    assert verdict["decided_by"] == "row_count"
    c2 = next(c for c in verdict["channels"] if c["channel"] == "C2")
    assert c2["verdict"] == "leak"
    # A challenge is consumed by its guess.
    again = client.post(
        "/api/alice/guess", json={"challenge_id": body["challenge_id"], "guess": "in"}
    )
    assert again.status_code == 404


def test_api_replay_needs_the_seed(client):
    no_seed = client.post("/api/alice/challenge", json={"publish": []}).json()
    r = client.post("/api/alice/replay", json={"challenge_id": no_seed["challenge_id"]})
    assert r.status_code == 409

    seeded = client.post("/api/alice/challenge", json={"publish": ["seed"]}).json()
    r = client.post("/api/alice/replay", json={"challenge_id": seeded["challenge_id"]})
    assert r.status_code == 200, r.text
    rep = r.json()
    v = client.post(
        "/api/alice/guess", json={"challenge_id": seeded["challenge_id"], "guess": rep["match"]}
    ).json()
    assert v["correct"] and v["decided_by"] == "seed"
    c4 = next(c for c in v["channels"] if c["channel"] == "C4")
    assert c4["verdict"] == "leak"


def test_api_bounds_round_reports_the_domain_leak(client):
    body = client.post("/api/alice/challenge", json={"publish": ["bounds"]}).json()
    guess = "in" if body["published"]["age_max"] == body["alice"]["age"] else "out"
    v = client.post(
        "/api/alice/guess", json={"challenge_id": body["challenge_id"], "guess": guess}
    ).json()
    assert v["correct"]
    c3 = next(c for c in v["channels"] if c["channel"] == "C3")
    assert c3["verdict"] == "leak"


def test_api_table_only_release_has_no_open_side_channel(client):
    body = client.post("/api/alice/challenge", json={"publish": []}).json()
    v = client.post(
        "/api/alice/guess", json={"challenge_id": body["challenge_id"], "guess": "in"}
    ).json()
    assert not any(c["verdict"] == "leak" for c in v["channels"])


def test_api_rejects_unknown_channels_and_too_many_trials(client):
    assert client.post("/api/alice/challenge", json={"publish": ["holdout"]}).status_code == 422
    r = client.post("/api/alice/simulate", json={"publish": [], "trials": game.MAX_TRIALS + 1})
    assert r.status_code == 422
    assert client.post("/api/alice/replay", json={"challenge_id": "nope"}).status_code == 404


def test_api_simulate(client):
    r = client.post("/api/alice/simulate", json={"publish": ["row_count"], "trials": 50})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["win_rate"] == 1.0 and s["trials"] == 50
    assert 0.5 < s["dp_bound"] < 1


def test_api_evidence_is_read_from_the_committed_audits(client):
    r = client.get("/api/alice/evidence")
    assert r.status_code == 200, r.text
    ev = r.json()
    assert ev["configurations"] == cached_evidence()["configurations"]
    assert "C8" in ev["channels"] and ev["sources"]
    assert ev["missed"] == game.checker_record(cached_evidence())["missed"]
