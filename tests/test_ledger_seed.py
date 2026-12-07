"""F0 (fixes D-SEED): the ledger never records a run seed, and never serves one.

docs/design/PUBLIC_RELEASE_BOUNDARY.md D5: a published seed lets an adversary replay a release
on both neighbouring tables. Until this fix both ledger writers (the API's `_done_frame` and
`FrontierEngine.run_sweep`) stored the seed inside the hashed, signed entry and in a
`..._seed<n>` run id, and GET /api/ledger returned it to every principal.

Entries written before the fix cannot be rewritten without breaking the chain, so they are
redacted in output only (`synthproof/ledger/public.py`), including the entry_id and hash that
would otherwise let anyone brute-force a short seed offline. Every test builds its own app and
ledger, so nothing leaks into the module-level clients of other files.
"""

import ast
import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.data.dataset import TabularDataset
from synthproof.frontier.certificate import FrontierEngine
from synthproof.ledger.ledger import Ledger
from synthproof.ledger.public import public_entry, redact_run_id
from synthproof.ledger.types import SEED_NOT_RECORDED, LedgerEntry

ROOT = Path(__file__).resolve().parents[1]
HEX64 = re.compile(r"[0-9a-f]{64}")
COLS = (
    "entry_id, prev_hash, hash, timestamp, dataset_id, run_id, mechanism_name, sensitivity, "
    "noise_scale, eps_spent, delta, seed, actor, signature"
)


def _browser_rejects(name):
    raise ValueError(f"{name} in an SSE frame is not JSON")


def _sse(text):
    out = []
    for frame in text.split("\n\n"):
        event, data = None, []
        for line in frame.split("\n"):
            if line.startswith("event: "):
                event = line[7:].strip()
            elif line.startswith("data: "):
                data.append(line[6:])
        if event and data:
            out.append((event, json.loads("\n".join(data), parse_constant=_browser_rejects)))
    return out


def _env(db):
    # Rate limiting defaults on for a durable ledger; these tests run releases back to back.
    return {"SYNTHPROOF_LEDGER_DB": db, "SYNTHPROOF_RATE_LIMIT": "0"}


@pytest.fixture
def durable(tmp_path, monkeypatch):
    """A file-backed ledger with its key in a throwaway key directory."""
    monkeypatch.setenv("SYNTHPROOF_KEY_DIR", str(tmp_path / "keys"))
    return str(tmp_path / "ledger.db")


def _rows(db):
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    try:
        sql = f"SELECT {COLS} FROM ledger_entries ORDER BY id"  # nosec B608
        return [dict(r) for r in conn.execute(sql)]
    finally:
        conn.close()


def _run(client, **over):
    body = {
        "dataset": "toy",
        "mechanism": "independent",
        "target_eps": 1.0,
        "delta": 1e-5,
        "num_canaries": 10,
        "rows": 200,
    }
    body.update(over)
    r = client.post("/api/run", json=body)
    assert r.status_code == 200, r.text
    events = _sse(r.text)
    kinds = [k for k, _ in events]
    assert "done" in kinds, events[-1]
    return dict(events)


def _write_legacy(led: Ledger, seed: int, run_id: str, eps: float = 1.0) -> LedgerEntry:
    """Writes a row exactly as `Ledger.append` did before the fix: the seed in the signed bytes.

    `append` now scrubs every seed, so the pre-fix behaviour has to be reproduced by hand: sign,
    INSERT with the entry's hash, and re-sign the head.
    """
    entry = LedgerEntry(
        prev_hash=led.get_latest_hash(),
        dataset_id="toy",
        run_id=run_id,
        mechanism_name="pairwise",
        eps_spent=eps,
        delta=1e-5,
        seed=seed,
        actor="anonymous",
    )
    sig = led.sign_entry(entry)
    conn = sqlite3.connect(led.db_path)
    try:
        conn.execute(
            f"INSERT INTO ledger_entries ({COLS}) VALUES ({','.join('?' * 14)})",  # nosec B608
            (
                entry.entry_id,
                entry.prev_hash,
                entry.compute_hash(),
                entry.timestamp,
                entry.dataset_id,
                entry.run_id,
                entry.mechanism_name,
                entry.sensitivity,
                entry.noise_scale,
                entry.eps_spent,
                entry.delta,
                entry.seed,
                entry.actor,
                sig,
            ),
        )
        count = conn.execute("SELECT COUNT(*) FROM ledger_entries").fetchone()[0]
        led._write_head(conn, count, entry.compute_hash())
        conn.commit()
    finally:
        conn.close()
    return entry


def _new_entry() -> LedgerEntry:
    return LedgerEntry(
        dataset_id="toy",
        run_id="independent_eps0.5",
        mechanism_name="independent",
        eps_spent=0.5,
        delta=1e-5,
        actor="anonymous",
    )


# ------------------------------------------------------------------ the write side


def test_an_api_release_records_no_seed(durable):
    client = TestClient(create_app(build_context(_env(durable)), env={}))
    _run(client, seed=987654321)

    (row,) = _rows(durable)
    assert row["seed"] == SEED_NOT_RECORDED
    assert "987654321" not in row["run_id"] and "_seed" not in row["run_id"]
    assert "987654321" not in json.dumps(row)
    assert "987654321" not in client.get("/api/ledger").text


def test_a_drawn_seed_is_never_recorded(durable):
    """With no seed in the request the API draws one; only the operator's StartFrame shows it."""
    client = TestClient(create_app(build_context(_env(durable)), env={}))
    frames = _run(client)
    seed = str(frames["start"]["seed"])
    assert len(seed) >= 6  # a 63-bit draw; a short one would make the substring checks weak

    assert seed not in json.dumps(_rows(durable))
    assert seed not in client.get("/api/ledger").text
    assert seed not in json.dumps(frames["done"]["ledger"])
    assert seed not in json.dumps(frames["done"]["sheet"])
    assert frames["done"]["sheet"].get("seed") is None


def test_the_cli_engine_records_no_seed():
    led = Ledger()
    FrontierEngine(seed=123456789).run_sweep(
        TabularDataset.create_synthetic_toy(num_rows=1200, seed=0),
        eps_grid=[1.0],
        mechanism="independent",
        ledger=led,
        release_rows=800,
        num_canaries=4,
    )
    entries = led.get_entries()
    assert entries
    for e in entries:
        assert e.seed == SEED_NOT_RECORDED
        assert "123456789" not in e.run_id and "_seed" not in e.run_id
    assert led.verify()


def test_append_scrubs_a_seed_any_caller_passes():
    led = Ledger()
    stored = led.append(
        LedgerEntry(dataset_id="d", run_id="x_eps1_seed5_dpdomain", eps_spent=1.0, seed=5)
    )
    assert stored.seed == SEED_NOT_RECORDED
    assert stored.run_id == "x_eps1_dpdomain"
    (back,) = led.get_entries()
    assert back.seed == SEED_NOT_RECORDED and back.run_id == "x_eps1_dpdomain"
    assert led.verify()


def test_redact_run_id_strips_only_the_seed_part():
    assert redact_run_id("pairwise_eps1.0_seed424242") == "pairwise_eps1.0"
    assert redact_run_id("aim_eps2_seed-3_dpdomain") == "aim_eps2_dpdomain"
    assert redact_run_id("illustrative-charge-1_aim_eps1.0") == "illustrative-charge-1_aim_eps1.0"


def test_demo_entries_carry_no_seed():
    ctx = build_context({})
    entries = ctx.ledger.get_entries()
    assert len(entries) == 3
    for e in entries:
        assert e.seed == SEED_NOT_RECORDED and "_seed" not in e.run_id
    assert ctx.ledger.verify()


# ------------------------------------------------------------------ legacy entries


def test_legacy_seeded_entries_still_verify_and_are_redacted_in_output(durable):
    ctx = build_context(_env(durable))
    legacy = _write_legacy(ctx.ledger, 424242, "pairwise_eps1.0_seed424242")
    assert ctx.ledger.verify()
    ctx.ledger.append(_new_entry())

    r = TestClient(create_app(ctx, env={})).get("/api/ledger")
    assert r.status_code == 200
    body = r.json()
    assert body["verified"] is True
    old, new = body["entries"]
    assert old["seed"] is None and new["seed"] is None
    assert old["run_id"] == "pairwise_eps1.0"
    assert old["entry_id"] == "withheld-1"
    assert old["hash"] == "withheld"
    assert old["withheld"] == ["seed", "run_id", "entry_id", "hash"]
    assert new["withheld"] == ["seed"]
    # Later links are shown as stored; without the legacy entry_id they are not an oracle.
    assert new["prev_hash"] == legacy.compute_hash() == _rows(durable)[0]["hash"]
    assert new["hash"] == _rows(durable)[1]["hash"]
    assert "424242" not in r.text
    assert legacy.entry_id not in r.text


def test_get_ledger_never_returns_a_seed_for_new_or_legacy_entries(durable):
    """One response holding a pre-fix entry and a release made after the fix."""
    ctx = build_context(_env(durable))
    _write_legacy(ctx.ledger, 555111, "pairwise_eps1.0_seed555111")
    client = TestClient(create_app(ctx, env={}))
    _run(client, seed=987123654)

    r = client.get("/api/ledger")
    body = r.json()
    assert body["verified"] is True and body["count"] == 2
    assert all(e["seed"] is None for e in body["entries"])
    assert "555111" not in r.text and "987123654" not in r.text
    assert "_seed" not in r.text
    assert [e["withheld"] for e in body["entries"]] == [
        ["seed", "run_id", "entry_id", "hash"],
        ["seed"],
    ]


def test_a_legacy_entry_with_no_seed_in_its_run_id_still_withholds_its_id_and_hash():
    led = Ledger()
    e = LedgerEntry(dataset_id="d", run_id="illustrative-charge-1_aim_eps1.0", seed=42)
    shown = public_entry(e, 3)
    assert shown["withheld"] == ["seed", "entry_id", "hash"]
    assert shown["entry_id"] == "withheld-3" and shown["hash"] == "withheld"
    assert shown["run_id"] == e.run_id and shown["seed"] is None
    # A new entry shows its id and hash as stored.
    stored = led.append(LedgerEntry(dataset_id="d", run_id="r"))
    fresh = public_entry(stored, 1)
    assert fresh["entry_id"] == stored.entry_id and fresh["hash"] == stored.compute_hash()
    assert fresh["signature"] == stored.signature[:32]


def _candidates(shown: dict, entry_id: str, seeds):
    for s in seeds:
        yield (
            s,
            LedgerEntry(
                entry_id=entry_id,
                prev_hash=shown["prev_hash"],
                timestamp=shown["timestamp"],
                dataset_id=shown["dataset_id"],
                # Redacted again so the loop also works against a pre-fix response.
                run_id=f"{redact_run_id(shown['run_id'])}_seed{s}",
                mechanism_name=shown["mechanism_name"],
                sensitivity=1.0,
                noise_scale=1.0,
                eps_spent=shown["eps_spent"],
                delta=shown["delta"],
                seed=s,
                actor=shown["actor"],
            ).compute_hash(),
        )


def test_a_legacy_short_seed_cannot_be_brute_forced_from_the_response(durable):
    ctx = build_context(_env(durable))
    _write_legacy(ctx.ledger, 7, "pairwise_eps1.0_seed7")
    ctx.ledger.append(_new_entry())  # its prev_hash is the legacy hash, shown as stored

    r = TestClient(create_app(ctx, env={})).get("/api/ledger")
    hashes = set(HEX64.findall(r.text))
    shown = r.json()["entries"][0]

    found = [s for s, h in _candidates(shown, shown["entry_id"], range(10000)) if h in hashes]
    assert found == []

    # Control: the same loop with the TRUE entry_id recovers the seed, so the test would see a
    # leak if the response carried that id.
    true_id = _rows(durable)[0]["entry_id"]
    recovered = [s for s, h in _candidates(shown, true_id, range(10000)) if h in hashes]
    assert recovered == [7]


def test_durable_ledger_round_trip_after_the_fix(durable):
    ctx = build_context(_env(durable))
    _write_legacy(ctx.ledger, 424242, "pairwise_eps1.0_seed424242")
    before = _rows(durable)[0]

    # A restart: the same file and key directory, then a new append.
    again = build_context(_env(durable))
    assert again.ledger.verify(), again.ledger.verify_with_reason()
    again.ledger.append(_new_entry())
    assert again.ledger.verify(), again.ledger.verify_with_reason()

    legacy_after, new = _rows(durable)
    assert legacy_after == before  # never rewritten
    assert new["seed"] == SEED_NOT_RECORDED and "_seed" not in new["run_id"]

    third = build_context(_env(durable))
    assert third.ledger.verify(), third.ledger.verify_with_reason()


def test_the_sqlite_schema_is_unchanged(durable):
    """No migration: the seed column keeps its NOT NULL constraint and new rows fill it."""
    build_context(_env(durable))
    conn = sqlite3.connect(durable)
    try:
        cols = {r[1]: r for r in conn.execute("PRAGMA table_info(ledger_entries)")}
    finally:
        conn.close()
    assert cols["seed"][2] == "INTEGER" and cols["seed"][3] == 1


# ------------------------------------------------------------------ artefacts and tripwire


def test_capsule_and_croissant_carry_no_seed():
    # 918273645, not 31415926: a capsule's embedded scripts could legitimately contain digits of
    # pi, which would make the absence check meaningless.
    client = TestClient(create_app(build_context({}), env={}))
    done = _run(client, seed=918273645)["done"]
    capsule = client.post(
        "/api/capsule/export", json={"sheet": done["sheet"], "records": done["sample_records"]}
    )
    croissant = client.post("/api/croissant/export", json={"sheet": done["sheet"]})
    assert capsule.status_code == 200 and croissant.status_code == 200
    assert "918273645" not in capsule.text
    assert "918273645" not in croissant.text
    assert "918273645" not in client.get("/api/ledger").text


def _ledger_writer_violations(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else getattr(fn, "attr", None)
            if name == "LedgerEntry" and any(k.arg == "seed" for k in node.keywords):
                yield f"{path}:{node.lineno}: LedgerEntry(..., seed=...)"
        if isinstance(node, ast.JoinedStr):
            parts = node.values
            for a, b in zip(parts, parts[1:], strict=False):
                if (
                    isinstance(a, ast.Constant)
                    and isinstance(a.value, str)
                    and a.value.endswith("_seed")
                    and isinstance(b, ast.FormattedValue)
                ):
                    yield f"{path}:{node.lineno}: f-string with '_seed{{'"


def test_no_ledger_writer_passes_a_seed():
    """Tripwire. `synthproof/ledger/` is excluded: it rebuilds stored rows, legacy seeds
    included, to re-hash and verify them, and `append` scrubs whatever a caller passes."""
    pkg = ROOT / "synthproof"
    ledger_dir = pkg / "ledger"
    files = [p for p in pkg.rglob("*.py") if ledger_dir not in p.parents]
    assert len(files) > 50
    violations = [v for p in files for v in _ledger_writer_violations(p)]
    assert violations == []


def test_the_tripwire_sees_the_pre_fix_code(tmp_path):
    """Negative control: the two pre-fix call sites, verbatim in shape, are both caught."""
    src = tmp_path / "old.py"
    src.write_text(
        "LedgerEntry(run_id=f'{m}_eps{e}_seed{s}', seed=s)\n"
        "x.LedgerEntry(dataset_id='d', seed=1)\n",
        encoding="utf-8",
    )
    assert len(list(_ledger_writer_violations(src))) == 3


# ------------------------------------------------------------------ prose that described the seed


def _deck_text() -> str:
    html = (ROOT / "docs" / "deck" / "pitch-slides.html").read_text(encoding="utf-8")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_the_pitch_deck_does_not_say_the_sheet_signs_the_seed():
    # The sheet has carried seed: None since 81bd0a9; the deck still listed the seed among the
    # signed fields and showed a sheet row 'seed 42' (review of 83cfe39).
    text = _deck_text()
    assert "the mechanism, the seed," not in text
    assert not re.search(r"\bseed 42\b", text)


@pytest.mark.xfail(
    strict=True,
    reason="Thesis prose is the author's to rewrite (house rule: Claude does not ghostwrite it). "
    "ch05 section 5.5 and THESIS.md still say each ledger entry records the seed, which D5 and "
    "CORRECTIONS 2026-11-06 make false. When the author fixes it this XPASSes: drop the marker.",
)
def test_the_thesis_does_not_say_each_ledger_entry_records_the_seed():
    for rel in ("docs/thesis/ch05-implementation.md", "docs/thesis/THESIS.md"):
        text = re.sub(r"\s+", " ", (ROOT / rel).read_text(encoding="utf-8"))
        assert "proved budget, seed, and input dataset hash" not in text, rel


def _corrections_seed_row():
    text = (ROOT / "CORRECTIONS.md").read_text(encoding="utf-8")
    section = text.split("## 2026-11-06 — the ledger recorded the secret run seed", 1)[1]
    section = section.split("\n## ", 1)[0]
    rows = [ln for ln in section.splitlines() if ln.startswith("| `LedgerEntry.seed`")]
    assert len(rows) == 1, "expected exactly one data row in the 2026-11-06 seed correction"
    return [cell.strip() for cell in rows[0].strip("|").split("|")]


def test_the_corrections_row_dates_each_writer_from_its_own_commit():
    # Review of 83cfe39: the row said both writers recorded the seed 'since 5f6277b
    # (2026-08-14)'. FrontierEngine.run_sweep already appended seed=self.seed in 8a8e21d
    # (2026-08-07), and its run_id gained '_seed<n>' in 4f4d69d; 5f6277b is the API path only.
    was = _corrections_seed_row()[1]
    assert "both paths wrote the seed" not in was
    assert "`8a8e21d` (2026-08-07)" in was
    assert "`4f4d69d`" in was
    assert "`5f6277b` (2026-08-14)" in was
    cli = was.index("`8a8e21d`")
    api = was.index("`5f6277b`")
    assert "run_sweep" in was[:api] and "_done_frame" in was[cli:]
