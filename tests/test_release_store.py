"""Release history (F2, tracker E04/U02): each completed release, kept for its owner only.

What each test pins (docs/threat_model.md T24, docs/API.md 'Release history'):

* Owners. A release is listable, reopenable and downloadable by its owner only -- with per-user
  keys, and with auth off per browser session. A sessionless caller stores nothing.
* Contents. The store holds the signed sheet, the recomputed channels, the synthetic CSV and the
  capsule. Never the seed, the uploaded table or a real-record diagnostic.
* Disk. In memory unless SYNTHPROOF_RELEASE_DB is set, and even then an inferred-domain or
  'leak' release is never written to disk.
* Bounds. Eviction touches only the inserting owner's releases; the ceiling refuses.
* Artefacts. The sheet and capsule verify, and the capsule's records equal the CSV's cells.
"""

import csv
import dataclasses
import io
import json
import sqlite3
import time

import numpy as np
import pandas as pd
import pytest
from cryptography.hazmat.primitives.asymmetric import ed25519
from fastapi.testclient import TestClient

from synthproof.api import releases as rel
from synthproof.api.context import build_context
from synthproof.api.jobs import JobRegistry
from synthproof.api.main import create_app
from synthproof.api.releases import ReleaseArtifacts, ReleaseRefused, ReleaseStore
from synthproof.audit import channels as channels_mod
from synthproof.audit.channels import cached_evidence, channel_report
from synthproof.capsule.generator import extract_capsule_payload, verify_capsule
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import Schema
from synthproof.frontier import experiment
from synthproof.frontier.certificate import EVALUATION_PRIVACY
from synthproof.ledger import signing
from synthproof.ledger.types import LedgerEntry

SA, SB = "a" * 43, "b" * 43
HA, HB = {"X-SynthProof-Session": SA}, {"X-SynthProof-Session": SB}
KEYS = {"SYNTHPROOF_API_KEYS": "alice=k-alice,bob=k-bob"}
ALICE, BOB = {"X-API-Key": "k-alice"}, {"X-API-Key": "k-bob"}
RUN = {
    "dataset": "toy",
    "mechanism": "independent",
    "target_eps": 1.0,
    "rows": 200,
    "num_canaries": 4,
}
SEED = 27182818
KINDS = ("synthetic.csv", "sheet.json", "capsule.html")
# Keys of the done frame that carry real-record diagnostics or audit internals.
FORBIDDEN_KEYS = {
    "cloud",
    "histograms",
    "correlations",
    "spends",
    "sample_records",
    "attack",
    "measurements",
    "real",
    "synthetic",
    "canaries",
    "ledger",
}


@pytest.fixture(autouse=True)
def _stop_jobs():
    yield
    for registry in list(JobRegistry._INSTANCES):
        registry.shutdown(join_s=2.0)


def _done(text):
    for frame in text.split("\n\n"):
        if frame.startswith("event: done"):
            return json.loads(frame.split("data: ", 1)[1])
    raise AssertionError(f"no done frame in {text[-400:]!r}")


def _events(text):
    return [f.split("\n", 1)[0][7:] for f in text.split("\n\n") if f.startswith("event: ")]


def _run(client, headers, body=None):
    """One release through /api/run; its done frame."""
    res = client.post("/api/run", json={**RUN, **(body or {})}, headers=headers)
    assert res.status_code == 200, res.text
    return _done(res.text)


def _all_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _all_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _all_keys(v)


def _signed_sheet(**fields):
    """A minimal sheet signed with a fresh key (unit tests of `build`)."""
    key = ed25519.Ed25519PrivateKey.generate()
    sheet = {
        "dataset_name": "unit",
        "mechanism": "independent",
        "num_rows": 3,
        "delta": 1e-5,
        "domain_source": "declared",
        "release_rows_source": "declared",
        "seed": None,
        "total_proved_eps": 1.0,
        "total_audited_eps": 0.0,
        "audit_ceiling": 0.0,
        "evaluation": {"tstr_f1": 0.5, "trtr_f1": 0.6, "mia_auc": 0.5, "correlation_error": 0.1},
        # Declared outside epsilon, as the console's own sheets do; without it RB4 reads a leak.
        "evaluation_privacy": EVALUATION_PRIVACY,
        **fields,
    }
    sheet["signature"] = key.sign(signing.canonical_sheet_payload(sheet)).hex()
    sheet["public_key"] = signing.public_key_hex(key.public_key())
    return sheet


def _df():
    return pd.DataFrame({"a": [1.5, 2.5, 3.5], "b": ["x", "y", "x"]})


def _charge():
    return LedgerEntry(dataset_id="unit", run_id="independent_eps1.0", eps_spent=1.000001)


def _art(owner="alice", **fields):
    return ReleaseArtifacts.build(owner, _signed_sheet(**fields), _df(), _charge(), target_eps=1.0)


# ---------------------------------------------------------------------------- owners


def test_a_completed_job_is_stored_for_its_owner_only():
    app = create_app(env=KEYS)
    c = TestClient(app)
    res = c.post("/api/jobs", json=RUN, headers=ALICE)
    assert res.status_code == 202, res.text
    job_id, token = res.json()["job_id"], res.json()["job_token"]
    events = c.get(f"/api/jobs/{job_id}/events", headers={**ALICE, "X-Job-Token": token})
    done = _done(events.text)
    ref = done["release"]
    assert ref["stored"] is True and rel.valid_release_id(ref["release_id"])
    rid = ref["release_id"]
    status = c.get(f"/api/jobs/{job_id}", headers={**ALICE, "X-Job-Token": token}).json()
    assert status["release_id"] == rid

    mine = c.get("/api/releases", headers=ALICE).json()["releases"]
    assert [r["release_id"] for r in mine] == [rid]
    assert mine[0]["ledger_entry_id"] == status["charge"]["entry_id"]
    assert c.get(f"/api/releases/{rid}", headers=ALICE).status_code == 200
    for kind in KINDS:
        assert c.get(f"/api/releases/{rid}/{kind}", headers=ALICE).status_code == 200

    # Bob: nothing listed, and every one of alice's URLs is the same 404 as a missing id.
    assert c.get("/api/releases", headers=BOB).json()["releases"] == []
    missing = "rel_" + "0" * 32
    for path in ["", *[f"/{k}" for k in KINDS]]:
        theirs = c.get(f"/api/releases/{rid}{path}", headers=BOB)
        absent = c.get(f"/api/releases/{missing}{path}", headers=BOB)
        assert theirs.status_code == absent.status_code == 404
        assert theirs.json() == absent.json()
    # And nobody without a key.
    assert c.get("/api/releases").status_code == 401
    assert c.get(f"/api/releases/{rid}").status_code == 401


def test_with_auth_off_each_browser_session_has_its_own_history():
    app = create_app(env={})
    c = TestClient(app)
    a1 = _run(c, HA)["release"]
    a2 = _run(c, HA, {"target_eps": 2.0})["release"]
    b1 = _run(c, HB)["release"]
    listed_a = [r["release_id"] for r in c.get("/api/releases", headers=HA).json()["releases"]]
    listed_b = [r["release_id"] for r in c.get("/api/releases", headers=HB).json()["releases"]]
    assert listed_a == [a2["release_id"], a1["release_id"]]  # newest first
    assert listed_b == [b1["release_id"]]
    for path in ["", *[f"/{k}" for k in KINDS]]:
        assert c.get(f"/api/releases/{a1['release_id']}{path}", headers=HB).status_code == 404

    # A sessionless caller is the one principal every such caller shares: nothing is stored.
    bare = _run(c, {})["release"]
    assert bare == {"stored": False, "release_id": None, "persisted": None, "note": rel.NOTE_BARE}
    listing = c.get("/api/releases").json()
    assert listing["releases"] == [] and rel.NOTE_BARE in listing["note"]
    assert c.get(f"/api/releases/{a1['release_id']}").status_code == 404
    assert c.get("/api/releases", headers={"X-SynthProof-Session": "short"}).status_code == 400


# ---------------------------------------------------------------------------- contents


def _declared_upload_csv(sentinel):
    rng = np.random.default_rng(11)
    n = 240
    return (
        pd.DataFrame(
            {
                "age": rng.integers(18, 80, n),
                "hours": rng.integers(1, 60, n),
                "label": rng.choice(["yes", "no"], n),
                # Left out of the schema, so never released.
                "note": [sentinel] * n,
            }
        )
        .to_csv(index=False)
        .encode()
    )


DECLARED_SCHEMA = {
    "columns": [
        {"name": "age", "kind": "numerical", "lower": 18, "upper": 80},
        {"name": "hours", "kind": "numerical", "lower": 1, "upper": 60},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}


def test_the_stored_record_holds_no_seed_and_no_real_record_diagnostics(tmp_path):
    sentinel = "QXZSENTINELVALUE"
    db = tmp_path / "releases.db"
    app = create_app(env={"SYNTHPROOF_RELEASE_DB": str(db)})
    c = TestClient(app)
    up = c.post(
        "/api/upload",
        files={"file": ("t.csv", io.BytesIO(_declared_upload_csv(sentinel)), "text/csv")},
        data={"schema_json": json.dumps(DECLARED_SCHEMA)},
        headers=HA,
    )
    assert up.status_code == 200, up.text
    upload_id = up.json()["id"]
    res = c.post(
        "/api/run",
        json={**RUN, "dataset": upload_id, "target": "label", "seed": SEED},
        headers=HA,
    )
    text = res.text
    assert str(SEED) in text  # the requester's own start frame carries it (D5): a live control
    done = _done(text)
    ref = done["release"]
    assert ref["stored"] and ref["persisted"] == "durable", ref

    # The raw in-memory object (a durable release is not cached in memory) and the SQLite row.
    store = app.state.ctx.releases
    assert store._memory == {}
    rec = store.get(store_owner(app, SA), ref["release_id"])
    with sqlite3.connect(db) as conn:
        rows = conn.execute("SELECT * FROM releases").fetchall()
    assert len(rows) == 1
    row_blob = b"".join(_as_bytes(v) for v in rows[0])
    blobs = {
        "record": repr(rec).encode(),
        "sheet": rec.sheet_json,
        "channels": rec.channels_json,
        "csv": rec.synthetic_csv,
        "capsule": rec.capsule_html,
        "summary": json.dumps(rec.summary).encode(),
        "sqlite-row": row_blob,
        "sqlite-file": db.read_bytes(),
    }
    for name, blob in blobs.items():
        assert str(SEED).encode() not in blob, name
        assert sentinel.encode() not in blob, name
    assert rec.sheet["seed"] is None
    for doc in (rec.summary, rec.channels, {"record": rec.preview()}):
        assert not FORBIDDEN_KEYS & set(_all_keys(doc)), doc
    assert not FORBIDDEN_KEYS & set(rec.sheet), sorted(rec.sheet)

    # The CSV is the synthetic table: its header is the released columns, nothing else.
    header = next(csv.reader(io.StringIO(rec.synthetic_csv.decode())))
    assert header == rec.summary["columns"]
    assert set(header) == {"age", "hours", "label"}
    assert len(rec.synthetic_csv.decode().strip().splitlines()) == RUN["rows"] + 1


def _as_bytes(v) -> bytes:
    if isinstance(v, (bytes, memoryview)):
        return bytes(v)
    return str(v).encode()


def store_owner(app, session):
    """The owner an auth-off request with this session gets (`request_owner`)."""
    from synthproof.api.context import ANONYMOUS, request_owner

    return request_owner(ANONYMOUS, session)


def _inferred_csv(marker):
    rng = np.random.default_rng(3)
    n = 240
    return (
        pd.DataFrame(
            {
                "age": rng.integers(18, 80, n),
                "hours": rng.integers(1, 60, n),
                "region": rng.choice([marker, "north", "south"], n),
                "label": rng.choice(["yes", "no"], n),
            }
        )
        .to_csv(index=False)
        .encode()
    )


def test_an_inferred_domain_release_is_never_written_to_disk(tmp_path):
    marker = "Zorblaxville"
    db = tmp_path / "releases.db"
    env = {"SYNTHPROOF_RELEASE_DB": str(db)}
    app = create_app(env=env)
    c = TestClient(app)
    up = c.post(
        "/api/upload",
        files={"file": ("t.csv", io.BytesIO(_inferred_csv(marker)), "text/csv")},
        headers=HA,
    )
    assert up.status_code == 200 and up.json()["domain_source"] == "inferred-nonprivate"
    inferred = _run(c, HA, {"dataset": up.json()["id"], "target": "label"})["release"]
    assert inferred["stored"] and inferred["persisted"] == "memory"
    assert inferred["note"] == rel.NOTE_INFERRED
    listed = c.get("/api/releases", headers=HA).json()["releases"]
    assert [r["persisted"] for r in listed] == ["memory"]
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM releases").fetchone()[0] == 0
    # Positive control: the in-memory CSV DOES hold the private category, verbatim.
    assert (
        marker.encode()
        in c.get(f"/api/releases/{inferred['release_id']}/synthetic.csv", headers=HA).content
    )
    assert marker.encode() not in db.read_bytes()

    declared = _run(c, HA)["release"]  # the toy table ships a declared schema
    assert declared["stored"] and declared["persisted"] == "durable"
    assert declared["note"] == rel.NOTE_DURABLE
    assert marker.encode() not in db.read_bytes()

    # A restart: the durable release survives, the inferred one is gone.
    app2 = create_app(env=env)
    c2 = TestClient(app2)
    after = [r["release_id"] for r in c2.get("/api/releases", headers=HA).json()["releases"]]
    assert after == [declared["release_id"]]
    assert c2.get(f"/api/releases/{inferred['release_id']}", headers=HA).status_code == 404


def test_a_release_with_a_leak_verdict_is_kept_in_memory_only(tmp_path, monkeypatch):
    real = channels_mod.channel_report

    def with_a_leak(sheet, evidence=None):
        rows = real(sheet, evidence)
        rows[0] = dataclasses.replace(rows[0], verdict="leak", checker_outside=True)
        return rows

    monkeypatch.setattr(channels_mod, "channel_report", with_a_leak)
    db = tmp_path / "releases.db"
    app = create_app(env={"SYNTHPROOF_RELEASE_DB": str(db)})
    c = TestClient(app)
    ref = _run(c, HA)["release"]
    assert ref["stored"] and ref["persisted"] == "memory" and ref["note"] == rel.NOTE_LEAK
    summary = c.get("/api/releases", headers=HA).json()["releases"][0]
    assert summary["verdicts"]["leak"] == 1 and summary["domain_source"] == "declared"
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM releases").fetchone()[0] == 0


def test_persistence_class_fails_closed():
    assert rel.persistence_class("declared", [{"verdict": "inside"}]) == "durable"
    assert rel.persistence_class("dp-estimated", []) == "durable"
    assert rel.persistence_class("inferred-nonprivate", []) == "memory"
    assert rel.persistence_class(None, []) == "memory"
    assert rel.persistence_class("declared", [{"verdict": "leak"}]) == "memory"


def test_build_refuses_a_sheet_with_a_seed_or_no_signature():
    df, charge = _df(), _charge()
    # Correctly signed, but it publishes its seed (D5).
    with pytest.raises(ReleaseRefused):
        ReleaseArtifacts.build("alice", _signed_sheet(seed=7), df, charge)
    unsigned = _signed_sheet()
    unsigned.pop("signature")
    with pytest.raises(ReleaseRefused):
        ReleaseArtifacts.build("alice", unsigned, df, charge)
    no_key = _signed_sheet()
    no_key.pop("public_key")
    with pytest.raises(ReleaseRefused):
        ReleaseArtifacts.build("alice", no_key, df, charge)
    altered = _signed_sheet()
    altered["total_proved_eps"] = 0.01
    with pytest.raises(ReleaseRefused):
        ReleaseArtifacts.build("alice", altered, df, charge)
    # The control: the same sheet, signed and seedless, is accepted.
    assert ReleaseArtifacts.build("alice", _signed_sheet(), df, charge).summary["num_rows"] == 3


def test_build_deep_copies_the_sheet():
    sheet = _signed_sheet()
    art = ReleaseArtifacts.build("alice", sheet, _df(), _charge())
    sheet["evaluation"]["tstr_f1"] = 0.99
    assert json.loads(art.sheet_json)["evaluation"]["tstr_f1"] == 0.5
    assert art.summary["evaluation"]["tstr_f1"] == 0.5


def test_channels_are_recomputed_from_the_sheet(monkeypatch):
    # Unit: the stored channels are channel_report(sheet), whatever anyone else computed.
    sheet = _signed_sheet(domain_source="inferred-nonprivate")
    art = ReleaseArtifacts.build("alice", sheet, _df(), _charge())
    expected = [r.to_dict() for r in channel_report(sheet, cached_evidence())]
    assert json.loads(art.channels_json) == json.loads(json.dumps(expected))
    assert any(c["verdict"] == "leak" for c in expected)  # C3 on an inferred domain
    assert art.persistence == "memory"

    # Through a job: the done frame's own channels are replaced, the stored ones are not.
    from synthproof.api.routes import run as run_mod

    monkeypatch.setattr(run_mod, "channel_report", lambda sheet, evidence=None: [])
    app = create_app(env={})
    c = TestClient(app)
    done = _run(c, HA)
    assert done["channels"] == []
    record = c.get(f"/api/releases/{done['release']['release_id']}", headers=HA).json()
    assert record["channels"] == json.loads(
        json.dumps([r.to_dict() for r in channel_report(done["sheet"], cached_evidence())])
    )
    assert len(record["channels"]) > 0


# ---------------------------------------------------------------------------- routes


def test_downloads_have_safe_headers():
    app = create_app(env={})
    c = TestClient(app)
    rid = _run(c, HA)["release"]["release_id"]
    expected = {
        "synthetic.csv": "text/csv; charset=utf-8",
        "sheet.json": "application/json",
        "capsule.html": "text/html; charset=utf-8",
    }
    for kind, ctype in expected.items():
        res = c.get(f"/api/releases/{rid}/{kind}", headers=HA)
        assert res.status_code == 200
        h = res.headers
        assert h["content-type"] == ctype
        stem = kind.split(".")[0]
        ext = kind.split(".")[1]
        assert h["content-disposition"] == f'attachment; filename="{rid}_{stem}.{ext}"'
        assert h["cache-control"] == "no-store"
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        if kind == "capsule.html":
            assert h["content-security-policy"] == "sandbox"
    for path in ("/api/releases", f"/api/releases/{rid}"):
        assert c.get(path, headers=HA).headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "bad",
    [
        "rel_" + "g" * 32,
        "rel_" + "A" * 32,
        "rel_" + "0" * 31,
        "rel_" + "0" * 33,
        "REL_" + "0" * 32,
        "job_" + "0" * 32,
        "rel_..%2F..%2Fetc%2Fpasswd",
        "..%2F..%2Fsynthproof%2Fapi%2Fmain.py",
        "rel_" + "0" * 32 + "%00",
        "%2e%2e",
    ],
)
def test_bad_ids_are_404(bad):
    app = create_app(env={})
    c = TestClient(app)
    for path in ["", *[f"/{k}" for k in KINDS]]:
        res = c.get(f"/api/releases/{bad}{path}", headers=HA)
        assert res.status_code == 404, (bad, path, res.status_code)
    assert not rel.valid_release_id(bad)
    assert app.state.ctx.releases.get("anyone", bad) is None


def test_the_signed_sheet_download_verifies():
    app = create_app(env={})
    c = TestClient(app)
    done = _run(c, HA)
    rid = done["release"]["release_id"]
    first = c.get(f"/api/releases/{rid}/sheet.json", headers=HA).content
    assert first == c.get(f"/api/releases/{rid}/sheet.json", headers=HA).content
    sheet = json.loads(first)
    assert sheet == done["sheet"]  # the stored sheet is the one the requester received
    pk = signing.public_key_from_hex(sheet["public_key"])
    assert signing.verify_datasheet(sheet, public_key=pk)
    sheet["total_proved_eps"] = 0.001
    with pytest.raises(signing.SignatureError):
        signing.verify_datasheet(sheet, public_key=pk)
    assert c.get(f"/api/releases/{rid}", headers=HA).json()["sheet"] == json.loads(first)


def test_the_capsule_download_verifies():
    app = create_app(env={})
    c = TestClient(app)
    rid = _run(c, HA)["release"]["release_id"]
    html = c.get(f"/api/releases/{rid}/capsule.html", headers=HA).text
    report = verify_capsule(html)
    assert report["verified"] is True
    payload = extract_capsule_payload(html)
    assert payload["sheet"]["seed"] is None
    assert payload["total_records"] == RUN["rows"]


def _cell(v):
    """A capsule record value as `DataFrame.to_csv` writes it."""
    if v is None:
        return ""
    return str(v)


def _codes_dataset():
    rng = np.random.default_rng(0)
    n = 300
    df = pd.DataFrame(
        {
            "age": rng.integers(18, 80, n).astype(float),
            "code": rng.choice(["01", "02", "NA"], n),
            "flag": rng.choice(["True", "False"], n),
            "y": rng.choice(["a", "b"], n),
        }
    )
    schema = Schema.from_dict(
        {
            "columns": [
                {"name": "age", "kind": "numerical", "lower": 18, "upper": 80},
                {"name": "code", "kind": "categorical", "categories": ["01", "02", "NA"]},
                {"name": "flag", "kind": "categorical", "categories": ["True", "False"]},
                {"name": "y", "kind": "categorical", "categories": ["a", "b"]},
            ]
        }
    )
    return TabularDataset(df, name="codes", schema=schema)


def _capsule_matches_csv(html: str, csv_bytes: bytes):
    payload = extract_capsule_payload(html)
    rows = list(csv.reader(io.StringIO(csv_bytes.decode("utf-8"))))
    header, body = rows[0], rows[1:]
    assert payload["columns"] == header
    assert payload["total_records"] == len(body)
    capsule_rows = [[_cell(r[col]) for col in header] for r in payload["records"]]
    assert capsule_rows == body[: len(capsule_rows)]
    return header, body


def test_the_capsule_records_equal_the_csv_cells():
    app = create_app(env={})
    ctx = app.state.ctx
    owner = store_owner(app, SA)
    ctx.register_upload("upload:codes", _codes_dataset(), domain_source="declared", owner=owner)
    c = TestClient(app)
    done = _run(c, HA, {"dataset": "upload:codes", "target": "y"})
    rid = done["release"]["release_id"]
    csv_bytes = c.get(f"/api/releases/{rid}/synthetic.csv", headers=HA).content
    html1 = c.get(f"/api/releases/{rid}/capsule.html", headers=HA).content
    html2 = c.get(f"/api/releases/{rid}/capsule.html", headers=HA).content
    assert html1 == html2  # stored once, served as stored
    assert csv_bytes == c.get(f"/api/releases/{rid}/synthetic.csv", headers=HA).content
    header, body = _capsule_matches_csv(html1.decode("utf-8"), csv_bytes)
    codes = {r[header.index("code")] for r in body}
    flags = {r[header.index("flag")] for r in body}
    assert codes <= {"01", "02", "NA"} and {"01", "NA"} <= codes  # never 1 or an empty cell
    assert flags <= {"True", "False"}
    # Re-reading the CSV with pandas would NOT agree: the reason the capsule is never rebuilt.
    reparsed = pd.read_csv(io.BytesIO(csv_bytes))
    assert reparsed["code"].isna().any() or reparsed["code"].dtype != object


def test_a_real_bool_column_agrees_too():
    df = pd.DataFrame(
        {"code": ["01", "NA", "02"], "ok": [True, False, True], "x": [1.25, 2.0, -0.5]}
    )
    art = ReleaseArtifacts.build("alice", _signed_sheet(), df, _charge())
    _capsule_matches_csv(art.capsule_html.decode("utf-8"), art.synthetic_csv)


# ---------------------------------------------------------------------------- bounds


def test_eviction_keeps_the_newest_per_owner_and_never_another_owners():
    base = _art("alice")
    store = ReleaseStore(keep=2, max_bytes=base.nbytes * 10)
    bob = store.put(dataclasses.replace(base, owner="bob"))
    ids = [store.put(base)["release_id"] for _ in range(3)]
    assert [s["release_id"] for s in store.list("alice")] == [ids[2], ids[1]]
    assert store.get("alice", ids[0]) is None
    assert [s["release_id"] for s in store.list("bob")] == [bob["release_id"]]

    # The byte quota evicts the owner's oldest too.
    store2 = ReleaseStore(keep=10, max_bytes=base.nbytes * 2)
    other = store2.put(dataclasses.replace(base, owner="bob"))
    ids2 = [store2.put(base)["release_id"] for _ in range(3)]
    assert [s["release_id"] for s in store2.list("alice")] == [ids2[2], ids2[1]]
    assert store2.get("bob", other["release_id"]) is not None

    # A single release over the per-owner quota is not stored at all.
    store3 = ReleaseStore(max_bytes=base.nbytes - 1)
    assert store3.put(base) == {
        "stored": False,
        "release_id": None,
        "persisted": None,
        "note": rel.NOTE_TOO_LARGE,
    }


def test_eviction_on_a_durable_store_spans_both_backends(tmp_path):
    base = _art("alice")
    inferred = _art("alice", domain_source="inferred-nonprivate")
    store = ReleaseStore(str(tmp_path / "r.db"), keep=2, max_bytes=base.nbytes * 10)
    mem = store.put(inferred)
    assert mem["persisted"] == "memory"
    d1 = store.put(base)
    d2 = store.put(base)
    assert d1["persisted"] == d2["persisted"] == "durable"
    assert [s["release_id"] for s in store.list("alice")] == [d2["release_id"], d1["release_id"]]
    assert store.get("alice", mem["release_id"]) is None


def test_the_global_ceiling_refuses_rather_than_evicts(tmp_path):
    base = _art("alice")
    store = ReleaseStore(keep=10, max_bytes=base.nbytes * 10, total_bytes=base.nbytes * 2)
    a = [store.put(base)["release_id"] for _ in range(2)]
    refused = store.put(dataclasses.replace(base, owner="bob"))
    assert refused == {
        "stored": False,
        "release_id": None,
        "persisted": None,
        "note": rel.NOTE_FULL,
    }
    assert [s["release_id"] for s in store.list("alice")] == list(reversed(a))
    assert store.list("bob") == []

    durable = ReleaseStore(
        str(tmp_path / "r.db"),
        keep=10,
        max_bytes=base.nbytes * 10,
        durable_total_bytes=base.nbytes * 2,
    )
    kept = [durable.put(base)["release_id"] for _ in range(2)]
    assert durable.put(dataclasses.replace(base, owner="bob"))["note"] == rel.NOTE_FULL
    assert [s["release_id"] for s in durable.list("alice")] == list(reversed(kept))


def test_in_memory_by_default(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert not ReleaseStore.from_env({"SYNTHPROOF_LEDGER_DB": str(tmp_path / "l.db")}).durable
    app = create_app(env={})
    assert not app.state.ctx.releases_durable
    c = TestClient(app)
    ref = _run(c, HA)["release"]
    assert ref["persisted"] == "memory" and ref["note"] == rel.NOTE_MEMORY_ONLY_STORE
    listing = c.get("/api/releases", headers=HA).json()
    assert listing["durable"] is False
    assert listing["keep_per_principal"] == rel.KEEP_DEFAULT
    assert listing["max_mb_per_principal"] == rel.MAX_MB_DEFAULT
    assert "in memory only" in listing["note"]
    assert list(tmp_path.iterdir()) == []


def test_durable_store_survives_a_restart(tmp_path):
    env = {"SYNTHPROOF_RELEASE_DB": str(tmp_path / "releases.db"), **KEYS}
    c = TestClient(create_app(env=env))
    rid = _run(c, ALICE)["release"]["release_id"]
    before = {k: c.get(f"/api/releases/{rid}/{k}", headers=ALICE).content for k in KINDS}
    record = c.get(f"/api/releases/{rid}", headers=ALICE).json()

    c2 = TestClient(create_app(env=env))
    listing = c2.get("/api/releases", headers=ALICE).json()
    assert listing["durable"] is True
    assert [r["release_id"] for r in listing["releases"]] == [rid]
    assert listing["releases"][0]["persisted"] == "durable"
    assert c2.get(f"/api/releases/{rid}", headers=ALICE).json() == record
    for k in KINDS:
        assert c2.get(f"/api/releases/{rid}/{k}", headers=ALICE).content == before[k]
    assert c2.get(f"/api/releases/{rid}", headers=BOB).status_code == 404


@pytest.mark.parametrize(
    "name",
    [
        "SYNTHPROOF_RELEASE_KEEP",
        "SYNTHPROOF_RELEASE_MAX_MB",
        "SYNTHPROOF_RELEASE_TOTAL_MB",
        "SYNTHPROOF_RELEASE_DB_TOTAL_MB",
    ],
)
@pytest.mark.parametrize("value", ["0", "-3", "lots", "1.5"])
def test_a_malformed_release_bound_stops_the_service(name, value):
    with pytest.raises(ValueError, match=name):
        build_context({name: value})


# ---------------------------------------------------------------------------- jobs that end badly


def test_cancelled_and_failed_jobs_store_nothing(monkeypatch):
    import threading

    gate_open, reached = threading.Event(), threading.Event()
    real = experiment.run_cell

    def gated(*a, on_stage=None, **k):
        def stage(name, payload):
            on_stage(name, payload)
            reached.set()
            gate_open.wait(timeout=60)

        return real(*a, on_stage=stage, **k)

    monkeypatch.setattr(experiment, "run_cell", gated)
    app = create_app(env={})
    c = TestClient(app)
    res = c.post("/api/jobs", json=RUN, headers=HA)
    job_id, token = res.json()["job_id"], res.json()["job_token"]
    assert reached.wait(timeout=60)
    assert (
        c.post(f"/api/jobs/{job_id}/cancel", headers={**HA, "X-Job-Token": token}).status_code
        == 202
    )
    gate_open.set()
    job = app.state.ctx.jobs._jobs[job_id]
    deadline = time.monotonic() + 60
    while not job.terminal:
        assert time.monotonic() < deadline
        time.sleep(0.05)
    assert job.status == "cancelled" and job.release_id is None

    def boom(*a, **k):
        raise RuntimeError("fit failed")

    monkeypatch.setattr(experiment, "run_cell", boom)
    text = c.post("/api/run", json=RUN, headers=HA).text
    assert _events(text)[-1] == "error"
    assert c.get("/api/releases", headers=HA).json()["releases"] == []
    assert app.state.ctx.releases._memory == {}


def test_the_done_frame_carries_a_valid_release_ref():
    from synthproof.api import schemas

    c = TestClient(create_app(env={}))
    done = _run(c, HA)
    schemas.DoneFrame.model_validate(done)
    schemas.ReleaseRef.model_validate(done["release"])
    summary = c.get("/api/releases", headers=HA).json()["releases"][0]
    sheet = done["sheet"]
    assert summary["total_proved_eps"] == sheet["total_proved_eps"]
    assert summary["evaluation"] == sheet["evaluation"]
    assert summary["target_eps"] == RUN["target_eps"]
    assert summary["eps_charged"] == done["ledger"]["eps_charged"]
    assert summary["ledger_entry_id"] == done["ledger"]["entry_id"]
    assert sum(summary["verdicts"].values()) == len(done["channels"])


def test_a_sheet_whose_measurement_does_not_apply_verifies_as_sent():
    """With one numeric column correlation_error is NaN. It used to be signed as NaN and sent
    as null, so the sheet the requester received never verified, and could not be stored."""
    app = create_app(env={})
    owner = store_owner(app, SA)
    app.state.ctx.register_upload(
        "upload:codes", _codes_dataset(), domain_source="declared", owner=owner
    )
    c = TestClient(app)
    done = _run(c, HA, {"dataset": "upload:codes", "target": "y"})
    sheet = done["sheet"]
    assert sheet["evaluation"]["correlation_error"] is None
    assert signing.verify_datasheet(
        sheet, public_key=signing.public_key_from_hex(sheet["public_key"])
    )
    assert done["release"]["stored"] is True
