"""POST /api/audit/external: auditing a release someone else made (tracker E05, U03; T26).

What could go wrong, and is pinned here:

  * a SynthProof sheet is read differently from the library (findings, channels, epsilon), or a
    published seed is not shown as the C4 leak it is;
  * other JSON is treated as a sheet, or bad JSON answers with its own text;
  * the source checks miss an exact row count, a reproduced rare extreme or a copied value set,
    or report the private VALUE of an extreme;
  * a private value reaches a response body, a header, an error or a log line;
  * the source touches the disk, or is still referenced after the call;
  * the caps, the auth, the rate limit or the concurrency bound do not hold, or a timed-out audit
    gives its slot back while its thread still holds a source table.
"""

import gc
import io
import json
import logging
import os
import tempfile
import threading
import time
import weakref

import pytest
from cryptography.hazmat.primitives.asymmetric import ed25519
from fastapi.testclient import TestClient

from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.api.routes import audit as audit_route
from synthproof.audit.boundary import audit_sheet
from synthproof.audit.channels import cached_evidence, channel_report
from synthproof.audit.external import RARE
from synthproof.ledger.signing import canonical_sheet_payload, public_key_hex

SENTINEL = "ZZ_PRIVATE_ZZ"
UNIQUE_MAX = "987654.321"


@pytest.fixture
def client():
    return TestClient(create_app(build_context({}), env={}))


def _csv(rows, header):
    return (",".join(header) + "\n" + "".join(",".join(map(str, r)) + "\n" for r in rows)).encode()


def _source(n=60):
    # income has one person at a unique maximum; pid is a unique id per person.
    rows = [(20 + i % 50, 1000 + 10 * i, f"p{i:03d}", "a" if i % 2 else "b") for i in range(n - 1)]
    rows.append((33, UNIQUE_MAX, f"p{n - 1:03d}", "a"))
    return _csv(rows, ["age", "income", "pid", "grp"])


def _release(n=60, copy_max=True, copy_ids=True):
    rows = [
        (25 + i % 40, 1500 + 7 * i, f"p{i:03d}" if copy_ids else f"s{i:03d}", "a")
        for i in range(n - 1)
    ]
    rows.append((30, UNIQUE_MAX if copy_max else "5000", f"p{n - 1:03d}" if copy_ids else "s", "b"))
    return _csv(rows, ["age", "income", "pid", "grp"])


def _sheet(seed=None, num_rows=60, sign=True, extra=None):
    sheet = {
        "dataset_name": "theirs",
        "num_rows": num_rows,
        "release_rows_source": "declared",
        "release_rows_eps": 0.0,
        "mechanism": "aim",
        "mechanism_available": True,
        "delta": 1e-5,
        "seed": seed,
        "target_column": "grp",
        "total_proved_eps": 1.0,
        "total_audited_eps": 0.0,
        "domain_source": "declared",
        "contribution_bound": 1,
        "unit_of_privacy": "add/remove-one-record",
        "input_fingerprint": None,
        "frontier_curve": [],
        "ledger_hash": "0" * 64,
        "evaluation": {},
        "attacks_run": [],
        "attacks_not_implemented": [],
        **(extra or {}),
    }
    if sign:
        key = ed25519.Ed25519PrivateKey.generate()
        sheet["signature"] = key.sign(canonical_sheet_payload(sheet)).hex()
        sheet["public_key"] = public_key_hex(key.public_key())
    return sheet


def _post(client, release=None, sheet=None, source=None, headers=None, extra=None):
    files = []
    if release is not None:
        files.append(("release", ("release.csv", io.BytesIO(release), "text/csv")))
    if sheet is not None:
        body = sheet if isinstance(sheet, bytes) else json.dumps(sheet).encode()
        files.append(("sheet", ("sheet.json", io.BytesIO(body), "application/json")))
    if source is not None:
        files.append(("source", ("source.csv", io.BytesIO(source), "text/csv")))
    files += extra or []
    return client.post("/api/audit/external", files=files, headers=headers or {})


# --------------------------------------------------------------------------- what it reports


def test_release_only_reports_its_shape_and_no_source(client):
    res = _post(client, release=_release())
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["release"] == {"rows": 60, "columns": ["age", "income", "pid", "grp"]}
    assert body["sheet"] is None and body["source"] is None
    assert body["source_retained"] is False
    assert any("No source table" in n for n in body["notes"])


def test_a_synthproof_sheet_gets_the_boundary_audit_and_channel_report(client):
    sheet = _sheet()
    res = _post(client, release=_release(), sheet=sheet)
    assert res.status_code == 200, res.text
    got = res.json()["sheet"]
    assert got["recognised"] is True and got["kind"] == "privacy-data-sheet"
    assert got["signature"] == "valid-embedded-key"
    assert got["proved_eps"] == 1.0
    assert got["findings"] == audit_sheet(sheet).to_dict()["findings"]
    assert got["channels"] == [r.to_dict() for r in channel_report(sheet, cached_evidence())]
    assert got["declared_rows"] == 60 and got["rows_match_release"] is True


def test_an_edited_or_unsigned_sheet_is_not_reported_as_validly_signed(client):
    edited = _sheet()
    edited["total_proved_eps"] = 0.1
    assert _post(client, release=_release(), sheet=edited).json()["sheet"]["signature"] == "invalid"
    unsigned = _sheet(sign=False)
    got = _post(client, release=_release(), sheet=unsigned).json()["sheet"]
    assert got["signature"] == "absent"


def test_a_croissant_record_with_altered_mirrors_is_not_reported_as_an_invalid_signature(client):
    """The embedded sheet's signature verifies; only the unsigned Croissant layer above it was
    edited. That is "record-altered", not "invalid": the signed sheet is intact (F3 review)."""
    from synthproof.frontier.croissant import to_croissant

    # A Croissant record needs the audit's operating range (the emitter refuses a bare 0.0).
    ceiling = {
        "audit_ceiling": 2.97,
        "audit_estimator": "steinke-2023",
        "audit_budget": 60,
        "audit_alpha": 0.05,
    }
    sheet = _sheet(extra=ceiling)
    intact = to_croissant(sheet)
    got = _post(client, release=_release(), sheet=intact).json()["sheet"]
    assert got["kind"] == "croissant" and got["signature"] == "valid-embedded-key"

    altered = to_croissant(sheet)
    altered["dp:epsilonProved"] = 0.01  # the human-visible epsilon, not the signed one
    got = _post(client, release=_release(), sheet=altered).json()["sheet"]
    assert got["signature"] == "record-altered"

    # An edited EMBEDDED sheet is still "invalid", whatever the mirrors say.
    broken = to_croissant(sheet)
    broken["dp:privacyDataSheet"]["total_proved_eps"] = 0.1
    broken["dp:epsilonProved"] = 0.1
    got = _post(client, release=_release(), sheet=broken).json()["sheet"]
    assert got["signature"] == "invalid"


def test_a_true_false_column_in_the_source_does_not_refuse_the_audit(client):
    """pandas reads True/False as bool; subtracting a bool Series raised TypeError and the whole
    audit answered 400 (F3 review). A bool column is compared as a value set, not as numbers."""
    rows = [(20 + i, "True" if i % 3 else "False", f"p{i:03d}") for i in range(30)]
    src = _csv(rows, ["age", "smoker", "pid"])
    rel = _csv(rows[:-1], ["age", "smoker", "pid"])
    res = _post(client, release=rel, source=src)
    assert res.status_code == 200, res.text
    body = res.json()["source"]
    assert body["row_count_exact"] is False
    assert not any(e["column"] == "smoker" for e in body["extremes_reproduced"])
    smoker = next(v for v in body["value_sets"] if v["column"] == "smoker")
    assert smoker["distinct_released"] == 2 and smoker["share_in_private_set"] == 1.0
    assert smoker["informative"] is False
    # age is still compared as numbers: min and max reproduced.
    assert {"column": "age", "side": "min", "rare": True} in body["extremes_reproduced"]

    # With gaps pandas reads the column as objects holding bools; still a value set, still 200.
    gappy = [(a, "" if i % 7 == 0 else f, p) for i, (a, f, p) in enumerate(rows)]
    res = _post(
        client,
        release=_csv(gappy, ["age", "smoker", "pid"]),
        source=_csv(gappy, ["age", "smoker", "pid"]),
    )
    assert res.status_code == 200, res.text
    body = res.json()["source"]
    assert body["row_count_exact"] is True
    assert not any(e["column"] == "smoker" for e in body["extremes_reproduced"])


def test_a_sheet_with_a_published_seed_shows_the_C4_leak(client):
    res = _post(client, release=_release(), sheet=_sheet(seed=1234))
    c4 = next(c for c in res.json()["sheet"]["channels"] if c["channel"] == "C4")
    assert c4["published"] is True and c4["verdict"] == "leak"
    rb1 = [f for f in res.json()["sheet"]["findings"] if f["code"] == "RB1"]
    assert rb1 and rb1[0]["severity"] == "leak"


def test_other_json_is_reported_as_not_recognised(client):
    for doc in ({"hello": "world"}, [1, 2, 3], "text", {"mechanism": "aim"}):
        res = _post(client, release=_release(), sheet=doc)
        assert res.status_code == 200, res.text
        sheet = res.json()["sheet"]
        assert sheet["recognised"] is False and sheet["kind"] is None
        assert sheet["note"] == audit_route.NOT_RECOGNISED
        assert sheet["channels"] == [] and sheet["findings"] == []


def test_bad_json_is_a_fixed_400(client):
    for bad in (b'{"x": "' + SENTINEL.encode() + b'"', b"NaN", b'{"a": Infinity}', b"\xff\xfe"):
        res = _post(client, release=_release(), sheet=bad)
        assert res.status_code == 400
        assert res.json()["detail"] == "The data sheet is not valid JSON."
        assert SENTINEL not in res.text


def test_exact_row_count_is_detected_and_a_different_count_is_not(client):
    same = _post(client, release=_release(60), source=_source(60)).json()["source"]
    assert same["row_count_exact"] is True
    assert same["source_rows"] == same["release_rows"] == 60
    other = _post(client, release=_release(59), source=_source(60)).json()["source"]
    assert other["row_count_exact"] is False


def test_a_reproduced_rare_extreme_is_flagged_without_its_value(client):
    res = _post(client, release=_release(copy_max=True), source=_source())
    src = res.json()["source"]
    assert {"column": "income", "side": "max", "rare": True} in src["extremes_reproduced"]
    assert src["rare_extremes_reproduced"] >= 1
    assert src["rare_threshold"] == RARE
    assert src["extremes_checked"] == 4  # age and income, min and max
    assert "987654" not in res.text
    clean = _post(client, release=_release(copy_max=False), source=_source()).json()["source"]
    assert not any(
        e["column"] == "income" and e["side"] == "max" for e in clean["extremes_reproduced"]
    )


def test_value_set_copying_and_singletons(client):
    copied = _post(client, release=_release(copy_ids=True), source=_source()).json()["source"]
    pid = next(v for v in copied["value_sets"] if v["column"] == "pid")
    assert pid["informative"] is True
    assert pid["share_in_private_set"] == 1.0
    assert pid["copies_private_value_set"] is True
    assert pid["private_singletons"] == 60 and pid["private_singletons_released"] == 60
    grp = next(v for v in copied["value_sets"] if v["column"] == "grp")
    assert grp["informative"] is False and grp["copies_private_value_set"] is False

    fresh = _post(client, release=_release(copy_ids=False), source=_source()).json()["source"]
    pid = next(v for v in fresh["value_sets"] if v["column"] == "pid")
    assert pid["share_in_private_set"] == 0.0 and pid["copies_private_value_set"] is False
    assert pid["private_singletons_released"] == 0


def test_columns_are_matched_by_name(client):
    src = _csv([(1, 2, 3)] * 5, ["a", "b", "only_src"])
    rel = _csv([(1, 2, 3)] * 5, ["b", "a", "only_rel"])
    body = _post(client, release=rel, source=src).json()["source"]
    assert body["common_columns"] == ["a", "b"]
    assert body["release_only_columns"] == ["only_rel"]
    # The source's own column names are never sent back: only how many there are.
    assert body["source_only_columns_count"] == 1
    assert "source_only_columns" not in body
    assert "only_src" not in json.dumps(body)


def test_a_headerless_source_never_echoes_its_first_record(client):
    # A source exported without a header row: pandas reads the first private record as the
    # column names. Those "names" must not come back in the response.
    first = [f"{SENTINEL}_Alice Smith", f"{SENTINEL}_1957-03-02", f"{SENTINEL}_123-45-6789"]
    rows = [(f"person{i}", f"19{50 + i % 40}-01-01", f"000-00-{i:04d}") for i in range(20)]
    src = (",".join(first) + "\n" + "".join(",".join(r) + "\n" for r in rows)).encode()
    rel = _csv([("x", "y", "z")] * 5, ["name", "dob", "ssn"])
    res = _post(client, release=rel, source=src)
    assert res.status_code == 200, res.text
    assert SENTINEL not in res.text
    body = res.json()["source"]
    assert body["common_columns"] == []
    assert body["source_only_columns_count"] == 3


def test_no_chance_control_is_stated(client):
    src = _post(client, release=_release(), source=_source()).json()["source"]
    assert src["chance_control_available"] is False
    assert "No chance control" in src["chance_control_note"]
    assert src["public_range_available"] is False
    assert "No public range" in src["public_range_note"]


# --------------------------------------------------------------------------- privacy of the source


def _wide(n_cols):
    header = [f"c{i}" for i in range(n_cols)]
    return _csv([[SENTINEL] * n_cols], header)


MALFORMED_SOURCES = {
    "ragged rows": f"a,b\n1,2\n{SENTINEL},3,4,5\n".encode(),
    "not utf-8": b"a,b\n\xff\xfe" + SENTINEL.encode() + b",1\n",
    "unterminated quote": f'a,b\n1,2\n"{SENTINEL},1\n'.encode(),
    "too many rows": b"a,b\n" + f"{SENTINEL},1\n".encode() * 200_001,
    "too many columns": _wide(501),
    "empty": b"",
    "well formed, private values": _csv(
        [(SENTINEL + str(i), i) for i in range(30)] + [(SENTINEL, 987654.321)], ["name", "income"]
    ),
}


@pytest.mark.parametrize("case", sorted(MALFORMED_SOURCES))
def test_private_values_never_appear_in_any_response_or_error(client, caplog, case):
    caplog.set_level(logging.DEBUG)
    release = _csv([(f"x{i}", i) for i in range(30)], ["name", "income"])
    res = _post(client, release=release, source=MALFORMED_SOURCES[case])
    assert res.status_code in (200, 400), res.text
    assert SENTINEL not in res.text
    assert "987654" not in res.text
    assert all(SENTINEL not in f"{k}: {v}" for k, v in res.headers.items())
    assert SENTINEL not in caplog.text
    if res.status_code == 400:
        assert res.json()["detail"].startswith(("Could not read the source", "The source"))


def test_a_source_with_a_wrong_extension_is_refused_without_echo(client):
    files = [
        ("release", ("r.csv", io.BytesIO(_release()), "text/csv")),
        ("source", (f"{SENTINEL}.bin", io.BytesIO(SENTINEL.encode()), "application/octet-stream")),
    ]
    res = client.post("/api/audit/external", files=files)
    assert res.status_code == 400
    assert SENTINEL not in res.text


def test_the_source_never_touches_disk(client, monkeypatch):
    writes = []

    def refuse(name):
        def _f(*a, **k):
            writes.append(name)
            raise AssertionError(f"{name} called during an external audit")

        return _f

    for name in ("SpooledTemporaryFile", "TemporaryFile", "NamedTemporaryFile", "mkstemp"):
        monkeypatch.setattr(tempfile, name, refuse(name))
    real_os_open = os.open

    def tracking_os_open(path, flags, *a, **k):
        if flags & (os.O_CREAT | os.O_WRONLY | os.O_RDWR):
            writes.append(f"os.open {path}")
        return real_os_open(path, flags, *a, **k)

    monkeypatch.setattr(os, "open", tracking_os_open)
    real_open = io.open

    def tracking_open(file, mode="r", *a, **k):
        if any(m in str(mode) for m in ("w", "a", "x", "+")):
            writes.append(f"open {file}")
        return real_open(file, mode, *a, **k)

    monkeypatch.setattr(io, "open", tracking_open)
    monkeypatch.setattr("builtins.open", tracking_open)

    body = b"".join(f"{i},{i * 3}\n".encode() for i in range(260_000))
    source = b"a,b\n" + body[: int(2.5 * 2**20)]
    source = source[: source.rfind(b"\n") + 1]
    release = b"a,b\n" + b"".join(f"{i},{i * 5}\n".encode() for i in range(200_000))[: 2 * 2**20]
    release = release[: release.rfind(b"\n") + 1]
    assert len(source) > 2 * 2**20 and len(release) > 1.5 * 2**20
    res = _post(client, release=release, source=source)
    assert res.status_code == 200, res.text
    assert writes == []


def test_the_source_is_not_retained(client, monkeypatch):
    refs = []
    real = audit_route.audit_external

    def spy(release_df, source_df=None):
        refs.append(weakref.ref(source_df))
        return real(release_df, source_df)

    monkeypatch.setattr(audit_route, "audit_external", spy)
    ctx = client.app.state.ctx
    uploads_before = dict(ctx.uploads)
    state_before = dict(vars(client.app.state)["_state"])

    res = _post(client, release=_release(), source=_source())
    assert res.status_code == 200
    gc.collect()
    assert refs and refs[0]() is None, "the source table is still referenced after the call"
    assert dict(ctx.uploads) == uploads_before
    assert dict(vars(client.app.state)["_state"]) == state_before


# --------------------------------------------------------------------------- caps and access


def test_caps(client):
    big = b"a\n" + b"1\n" * (13 * 2**20)  # 26 MB
    res = _post(client, release=big)
    assert res.status_code == 413
    assert res.json()["detail"] == "release exceeds 25 MB"

    rows = b"a\n" + b"1\n" * 200_001
    res = _post(client, release=rows)
    assert res.status_code == 400 and "200000 rows" in res.json()["detail"]

    four = [("release", ("again.csv", io.BytesIO(b"a\n1\n"), "text/csv"))]
    res = _post(client, release=_release(), sheet={}, source=_source(), extra=four)
    assert res.status_code == 400 and res.json()["detail"] == "The form has too many parts."

    unknown = [("notes", ("n.txt", io.BytesIO(b"hi"), "text/plain"))]
    res = _post(client, release=_release(), extra=unknown)
    assert res.status_code == 400
    assert res.json()["detail"] == "The form has a field this endpoint does not accept."
    assert "notes" not in res.text

    res = client.post(
        "/api/audit/external",
        files=[("release", ("r.csv", io.BytesIO(_release()), "text/csv"))],
        data={"source": SENTINEL},
    )
    assert res.status_code == 400
    assert res.json()["detail"] == "A field that must be a file was sent as text."
    assert SENTINEL not in res.text

    res = client.post("/api/audit/external", json={"release": "a,b\n1,2\n"})
    assert res.status_code == 415 and res.json()["detail"] == "Send multipart/form-data."

    res = client.post("/api/audit/external", files=[("sheet", ("s.json", io.BytesIO(b"{}"), "x"))])
    assert res.status_code == 400 and "release" in res.json()["detail"]


def test_auth_and_rate_limit():
    env = {"SYNTHPROOF_API_KEY": "k-ext-audit", "SYNTHPROOF_RATE_LIMIT": "2"}
    c = TestClient(create_app(build_context(env), env=env))
    assert _post(c, release=_release()).status_code == 401
    ok = {"X-API-Key": "k-ext-audit"}
    assert _post(c, release=_release(), headers=ok).status_code == 200
    assert _post(c, release=_release(), headers=ok).status_code == 200
    res = _post(c, release=_release(), headers=ok)
    assert res.status_code == 429 and "Retry-After" in res.headers


def test_concurrency_is_bounded(client):
    assert audit_route._SLOTS.acquire(blocking=False)
    assert audit_route._SLOTS.acquire(blocking=False)
    try:
        res = _post(client, release=_release())
        assert res.status_code == 429 and res.headers.get("Retry-After")
    finally:
        audit_route._SLOTS.release()
        audit_route._SLOTS.release()
    assert _post(client, release=_release()).status_code == 200


def _wait_for_free_slots(n, timeout=10.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        taken = 0
        while taken < n and audit_route._SLOTS.acquire(blocking=False):
            taken += 1
        for _ in range(taken):
            audit_route._SLOTS.release()
        if taken == n:
            return True
        time.sleep(0.02)
    return False


def test_a_timed_out_audit_keeps_its_slot_until_the_thread_returns(client, monkeypatch):
    gate = threading.Event()
    entered = threading.Event()

    def slow(form):
        entered.set()
        gate.wait(30)
        return {}

    monkeypatch.setattr(audit_route, "_compute", slow)
    monkeypatch.setattr(audit_route, "TIMEOUT_S", 0.1)
    try:
        res = _post(client, release=_release(), source=_source())
        assert res.status_code == 503
        assert res.json()["detail"] == audit_route.TOO_SLOW
        assert entered.wait(5)
        # The abandoned thread still holds its slot: with the second one taken too, a third
        # request is refused rather than started.
        assert audit_route._SLOTS.acquire(blocking=False), "the second slot should be free"
        try:
            assert _post(client, release=_release()).status_code == 429
        finally:
            audit_route._SLOTS.release()
    finally:
        gate.set()
    assert _wait_for_free_slots(audit_route.MAX_CONCURRENT), "the slot was never given back"
