"""Tests for the console's API surface.

The rule these enforce is the one the console depends on: **the API reports only what the
pipeline measured, and names what it cannot do.** A previous console rendered four hardcoded
"PASSED" attack verdicts, one of them for an attack that was never written, so the absence of
fabrication is asserted here rather than assumed.
"""

import io
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient

from synthproof.api.main import app

client = TestClient(app)


def _browser_rejects(name):
    """A browser's JSON.parse rejects NaN/Infinity; so must this parser (found 2026-11-04)."""
    raise ValueError(f"{name} in an SSE frame is not JSON; the console would drop the frame")


@pytest.fixture(autouse=True)
def _isolated_ledger():
    """Resets the process-wide ledger around every test.

    `GLOBAL_LEDGER` is module state shared by the whole suite. Without this, a test's
    assertions about entry counts or chain validity depend on which tests ran before it,
    and a tamper test leaves the chain broken for everything after it. Order-dependent
    tests fail in confusing ways under `-p xdist` or `--lf`.
    """
    client.post("/api/ledger/reset")
    yield
    client.post("/api/ledger/reset")


def _sse_events(text: str):
    """Parses an SSE response body into (event, payload) pairs."""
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


def _run(**overrides):
    body = {
        "dataset": "toy",
        "mechanism": "independent",
        "target_eps": 1.0,
        "rows": 400,
        "num_canaries": 15,
        "seed": 0,
    }
    body.update(overrides)
    res = client.post("/api/run", json=body)
    assert res.status_code == 200
    return _sse_events(res.text)


# ------------------------------------------------------------------ discovery


def test_health_reports_real_ledger_state():
    data = client.get("/api/health").json()
    assert data["status"] == "ok"
    assert data["ledger_verified"] is True
    assert len(data["ledger_head"]) == 64
    assert "independent" in data["mechanisms_available"]


def test_mechanisms_marks_availability_rather_than_hiding_it():
    data = client.get("/api/mechanisms").json()
    keys = {m["key"] for m in data["mechanisms"]}
    assert {"independent", "moments", "pairwise", "aim"} <= keys

    # Every mechanism carries an availability flag, and an unavailable one must explain why
    # instead of silently disappearing from the list.
    for m in data["mechanisms"]:
        assert isinstance(m["available"], bool)
        if not m["available"]:
            assert m["unavailable_reason"]

    # Attacks the project does not implement are advertised as absent -- and ONLY those.
    # This previously asserted DOMIAS and attribute inference were absent while both were
    # implemented and DOMIAS ran on every cell (fixed 2026-08-23). Under-reporting a
    # capability is the same defect class as over-reporting one.
    names = {a["name"] for a in data["attacks_not_implemented"]}
    assert names == {"LiRA"}, names
    for entry in data["attacks_not_implemented"]:
        assert entry["reason"], entry


def test_datasets_flags_the_toy_table_as_structureless():
    data = client.get("/api/datasets").json()
    toy = next(d for d in data["datasets"] if d["id"] == "toy")
    assert "INDEPENDENT" in (toy["note"] or "")


# ------------------------------------------------------------------ run stream


def test_run_streams_every_stage_in_order():
    events = _run()
    stages = [p["stage"] for e, p in events if e == "stage"]
    assert stages == [
        "split",
        "budget",
        "canaries",
        "profile",
        "fit",
        "generate",
        "audit",
        "utility_fit",
        "utility",
        "attack",
        "attack_domias",
        # Wired 2026-08-23. Both were implemented and tested but never called by the
        # pipeline; the console showed a shorter run than the project could actually do.
        "attack_singling_out",
        # Linkability is emitted even when NOT APPLICABLE -- the console's 3-column toy table
        # cannot be split into two disjoint halves, and the stage reports that rather than
        # disappearing. A stage that vanishes on some inputs makes the pipeline's shape depend
        # on the data.
        "attack_linkability",
        "attack_attribute_inference",
    ]
    # The audit stage must say which estimator produced the number.
    canaries = next(p for e, p in events if e == "stage" and p["stage"] == "canaries")
    assert canaries["auditor"] == "one_run"


def test_run_never_charges_more_than_the_requested_budget():
    """The headline claim: a requested epsilon is the epsilon you are charged."""
    events = _run(target_eps=2.0)
    done = next(p for e, p in events if e == "done")
    proved = done["measurements"]["proved_eps"]
    assert 0.0 < proved <= 2.0 * 1.02
    assert proved > 2.0 * 0.7, "calibration is leaving most of the budget unspent"


def test_run_returns_measured_clouds_not_placeholders():
    events = _run()
    done = next(p for e, p in events if e == "done")
    cloud = done["cloud"]

    assert cloud["method"] in ("pca", "columns")
    assert len(cloud["real"]) > 0 and len(cloud["synthetic"]) > 0
    # Under the one-run construction each canary is planted with probability 1/2, so the
    # cloud shows the INCLUDED subset rather than all 15 — those are the ones that were
    # actually in the training data.
    assert 0 < len(cloud["canaries"]) <= 15
    assert len(cloud["canaries"]) == done["audit"]["num_included"]
    assert all(len(p) == 3 for p in cloud["real"])
    # Real and synthetic must be distinct clouds; identical ones would mean the projection
    # is echoing its input rather than projecting the generator's output.
    assert cloud["real"] != cloud["synthetic"]


def test_run_reports_every_accountant_charge():
    events = _run()
    done = next(p for e, p in events if e == "done")
    assert len(done["spends"]) >= 2
    for s in done["spends"]:
        assert s["marginal_eps"] >= 0.0
        assert s["mechanism"] in ("gaussian", "laplace")


def test_run_result_carries_no_fabricated_attack_verdicts():
    events = _run()
    done = next(p for e, p in events if e == "done")
    assert done["attack"]["name"] == "Distance MIA baseline"
    assert "NOT LiRA" in done["attack"]["note"]
    assert done["attacks_not_implemented"]
    # The sheet must not claim a signature it does not have.
    assert done["ledger"]["signed"] is False


def test_run_appends_to_the_ledger_and_keeps_it_verifiable():
    before = client.get("/api/ledger").json()["count"]
    events = _run()
    done = next(p for e, p in events if e == "done")
    after = client.get("/api/ledger").json()

    assert after["count"] == before + 1
    assert after["verified"] is True
    assert done["ledger"]["hash"] == after["head"]


def test_run_rejects_an_unavailable_mechanism_over_the_stream():
    events = _run(mechanism="does_not_exist")
    kinds = [e for e, _ in events]
    assert "error" in kinds
    assert "done" not in kinds


def test_run_rejects_an_unknown_dataset():
    events = _run(dataset="nope")
    err = next(p for e, p in events if e == "error")
    assert "Unknown dataset" in err["message"]


# ------------------------------------------------------------------ upload


def test_upload_accepts_a_csv_and_warns_that_inferred_bounds_leak():
    csv = "age,income,grp\n" + "".join(
        f"{20 + i % 40},{30000 + i * 7},{'a' if i % 2 else 'b'}\n" for i in range(200)
    )
    res = client.post(
        "/api/upload",
        files={"file": ("people.csv", io.BytesIO(csv.encode()), "text/csv")},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["id"].startswith("upload:")
    assert data["dataset"]["rows"] == 200
    assert data["schema_inferred"] is True
    # The leak has to be stated, not buried: bounds read from the data are not safe.
    assert "leak" in (data["warning"] or "").lower()

    # It must then be selectable as a dataset and actually runnable.
    ids = {d["id"] for d in client.get("/api/datasets").json()["datasets"]}
    assert data["id"] in ids

    events = _run(dataset=data["id"], rows=200, num_canaries=10)
    assert any(e == "done" for e, _ in events)


def test_upload_rejects_non_csv():
    res = client.post(
        "/api/upload",
        files={"file": ("model.bin", io.BytesIO(b"\x00\x01"), "application/octet-stream")},
    )
    assert res.status_code == 400


def test_upload_rejects_a_table_with_no_complete_rows():
    res = client.post(
        "/api/upload",
        files={"file": ("empty.csv", io.BytesIO(b"a,b\n,\n"), "text/csv")},
    )
    assert res.status_code == 400


# ------------------------------------------------------------------ ledger demo


def test_tampering_breaks_the_chain_from_that_entry_onward():
    """The demo's central claim: the chain is tamper-EVIDENT."""
    client.post("/api/ledger/reset")
    _run(seed=1)
    _run(seed=2)
    _run(seed=3)

    state = client.get("/api/ledger").json()
    assert state["verified"] is True
    assert state["count"] == 3

    target = state["entries"][1]["entry_id"]
    res = client.post("/api/ledger/tamper", json={"entry_id": target, "eps_spent": 0.01}).json()

    assert res["verified"] is False
    assert res["broken_from_index"] == 1
    assert res["broken_count"] == 2, "the altered entry and every later one must be invalid"
    assert client.get("/api/ledger").json()["verified"] is False

    client.post("/api/ledger/reset")
    assert client.get("/api/ledger").json()["verified"] is True


def test_tampering_an_unknown_entry_is_a_404():
    assert (
        client.post("/api/ledger/tamper", json={"entry_id": "nope", "eps_spent": 0.1}).status_code
        == 404
    )


def test_ledger_accumulates_spend_across_releases():
    """Budget erosion across releases is the threat the ledger exists to make visible."""
    client.post("/api/ledger/reset")
    _run(target_eps=1.0, seed=1)
    _run(target_eps=1.0, seed=2)

    state = client.get("/api/ledger").json()
    assert state["count"] == 2
    # Two releases at eps=1 each cost roughly 2 in total, not 1.
    assert state["total_eps_spent"] > 1.5
    client.post("/api/ledger/reset")


@pytest.mark.parametrize(
    "bad",
    [
        {"target_eps": -1.0},
        {"target_eps": 0},
        {"num_canaries": 0},
        {"rows": 10},
    ],
)
def test_run_request_validation_rejects_nonsense(bad):
    body = {
        "dataset": "toy",
        "mechanism": "independent",
        "target_eps": 1.0,
        "rows": 400,
        "num_canaries": 15,
        "seed": 0,
    }
    body.update(bad)
    assert client.post("/api/run", json=body).status_code == 422


def test_index_serves_a_pointer_when_the_console_is_not_built():
    res = client.get("/")
    assert res.status_code == 200
    assert "SynthProof" in res.text


# ------------------------------------------------------------------ hardening


def test_run_reports_the_reference_it_scored_against():
    """Utility and structure must declare which table they were compared to.

    Scoring against the full original table mixed in holdout rows the generator never saw.
    The reference is now the fit split, and it is reported so no consumer can present
    `correlation_error` as a clean fidelity measurement.
    """
    events = _run(num_canaries=15)
    done = next(p for e, p in events if e == "done")

    assert done["measurements"]["reference"] == "fit_split"
    assert done["evaluation"]["reference"] == "fit_split"
    # Utility comes from a SECOND fit on the clean split, so the measurement itself is
    # canary-free. A non-zero fraction here would mean the decoupling had regressed.
    assert done["measurements"]["utility_source"] == "clean_fit"
    assert done["evaluation"]["canary_fraction"] == 0.0
    assert "canary" in done["evaluation"]["caveat"].lower()


def test_spends_agree_with_the_reported_total_epsilon():
    """The per-charge breakdown must reconcile with the headline number.

    Composition is sublinear, so the total is NOT the sum of the marginals — but the last
    charge's cumulative figure is by definition the total.
    """
    events = _run()
    done = next(p for e, p in events if e == "done")
    spends = done["spends"]

    assert spends, "a release that charged nothing is not a release"
    assert spends[-1]["computed_eps"] == pytest.approx(done["measurements"]["proved_eps"], rel=1e-9)
    # Cumulative epsilon is monotone across charges.
    totals = [s["computed_eps"] for s in spends]
    assert totals == sorted(totals)


def test_uploads_never_touch_the_filesystem(tmp_path, monkeypatch):
    """The property the upload endpoint is built around, asserted rather than commented.

    This service receives sensitive tables by definition. Persisting one silently is the
    exact habit the project argues against, so any write during an upload is a failure.
    """
    opened: list = []
    real_open = io.open

    def tracking_open(file, mode="r", *args, **kwargs):
        if any(m in str(mode) for m in ("w", "a", "x", "+")):
            opened.append(str(file))
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(io, "open", tracking_open)
    monkeypatch.setattr("builtins.open", tracking_open)

    csv = "a,b\n" + "".join(f"{i},{i * 2}\n" for i in range(50))
    res = client.post(
        "/api/upload",
        files={"file": ("secret.csv", io.BytesIO(csv.encode()), "text/csv")},
    )
    assert res.status_code == 200
    assert opened == [], f"upload wrote to disk: {opened}"


def test_uploads_over_one_megabyte_never_touch_the_filesystem(monkeypatch):
    """D-SPOOL (T14, T27): Starlette's form parser spooled any file part over 1 MB to a temporary
    file, so the 50-row test above passed while a real table went to disk. Both upload routes now
    read the body in memory (synthproof/api/memory_form.py)."""
    import os
    import tempfile

    writes: list = []

    def refuse(name):
        def _f(*a, **k):
            writes.append(name)
            raise AssertionError(f"{name} called during an upload")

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

    def tracking_open(file, mode="r", *args, **kwargs):
        if any(m in str(mode) for m in ("w", "a", "x", "+")):
            writes.append(f"open {file}")
        return real_open(file, mode, *args, **kwargs)

    monkeypatch.setattr(io, "open", tracking_open)
    monkeypatch.setattr("builtins.open", tracking_open)

    csv = ("a,b\n" + "".join(f"{i},{i * 2}\n" for i in range(200_000))).encode()
    assert len(csv) > 2 * 1024 * 1024
    for path in ("/api/upload/preview", "/api/upload"):
        res = client.post(path, files={"file": ("big.csv", io.BytesIO(csv), "text/csv")})
        assert res.status_code == 200, (path, res.text[:300])
    assert writes == [], f"an upload over 1 MB wrote to disk: {writes}"


def test_upload_rejects_a_malformed_schema_without_a_500():
    """A caller-supplied schema is untrusted input, not a trusted structure."""
    csv = "a,b\n1,2\n3,4\n"
    for bad in ("{not json", '{"columns": [{"name": "a"}]}', "[]"):
        res = client.post(
            "/api/upload",
            files={"file": ("x.csv", io.BytesIO(csv.encode()), "text/csv")},
            # A multipart FORM field: a schema never travels in the URL.
            data={"schema_json": bad},
        )
        assert res.status_code == 400, f"{bad!r} produced {res.status_code}"


def test_upload_store_is_bounded():
    """Uploaded tables must not accumulate for the lifetime of the process."""
    from synthproof.api.context import MAX_UPLOADS as _MAX_UPLOADS

    # The upload store of the app this client serves (another test may have rebuilt the default).
    _UPLOADS = client.app.state.ctx.uploads

    csv = "a,b\n" + "".join(f"{i},{i}\n" for i in range(20))
    ids = []
    for i in range(_MAX_UPLOADS + 3):
        res = client.post(
            "/api/upload",
            files={"file": (f"f{i}.csv", io.BytesIO(csv.encode()), "text/csv")},
        )
        ids.append(res.json()["id"])

    assert len(_UPLOADS) <= _MAX_UPLOADS
    # Oldest evicted first, newest retained.
    assert ids[-1] in _UPLOADS
    assert ids[0] not in _UPLOADS


def test_sse_serialiser_refuses_to_stringify_an_unknown_type():
    """Regression: `default=str` turned a numpy float into a quoted string silently.

    The console would then render "0.093" where it expected a number, with no error
    anywhere. In a project about trustworthy numbers, a silent coercion in the transport
    is the wrong failure mode.
    """
    import numpy as np

    # The SSE serialiser moved with the pipeline it serialises.
    from synthproof.api.routes.run import _json_default, _sse

    assert _json_default(np.float64(0.5)) == 0.5
    assert isinstance(_json_default(np.float64(0.5)), float)
    assert _json_default(np.int64(3)) == 3

    with pytest.raises(TypeError, match="not JSON-serialisable"):
        _json_default(object())

    # A well-formed payload still round-trips.
    frame = _sse("stage", {"stage": "fit", "eps_spent": np.float64(0.25)})
    assert '"eps_spent": 0.25' in frame


def test_histograms_expose_out_of_range_synthetic_mass():
    """Renormalising over in-range mass alone would hide out-of-domain output."""
    events = _run()
    done = next(p for e, p in events if e == "done")

    for col, hist in done["histograms"].items():
        assert len(hist["real"]) == len(hist["synthetic"]), col
        assert len(hist["edges"]) == len(hist["real"]) + 1, col
        assert 0.0 <= hist["synthetic_out_of_range"] <= 1.0, col
        # Mass must not be rescaled back up to 1 when values fall outside the range.
        assert sum(hist["synthetic"]) <= 1.0 + 1e-6, col


def test_destructive_ledger_endpoints_are_refused_outside_demo_mode(monkeypatch):
    """These endpoints destroy audit records and must not be reachable by default.

    Against a file-backed ledger they would be unauthenticated remote primitives for
    rewriting a spend and deleting the entire history.
    """
    # Patch where the GUARD reads it. Since the 2026-10-16 app factory that is the app's
    # AppContext (`ctx.require_demo_ledger`). Twice before, this test patched a copy -- first the
    # name `main` re-exported, then a module attribute -- and went green against a service that
    # had not been locked down at all; the factory refactor caught the second one.
    ctx = client.app.state.ctx

    monkeypatch.setattr(ctx, "demo_mode", False)
    assert client.post("/api/ledger/reset").status_code == 403
    assert (
        client.post("/api/ledger/tamper", json={"entry_id": "x", "eps_spent": 0.1}).status_code
        == 403
    )

    # Demo mode on, but pointed at a persistent database: still refused. The path is a
    # sentinel that is never opened — the guard only compares it against ":memory:" — so it
    # deliberately avoids /tmp, which bandit flags as a hardcoded temp directory (B108).
    monkeypatch.setattr(ctx, "demo_mode", True)
    monkeypatch.setattr(ctx, "ledger_db", "persistent-ledger.db")
    assert client.post("/api/ledger/reset").status_code == 403
    assert (
        client.post("/api/ledger/tamper", json={"entry_id": "x", "eps_spent": 0.1}).status_code
        == 403
    )


def test_audit_result_reports_the_instruments_working_range():
    """A reported epsilon of 0 is meaningless without the range that produced it.

    The floor study (results/DETECTION_FLOOR.md) measured that at 60 canaries the auditor
    cannot report above ~2.7 even against a 100%-verbatim release, while the proved epsilon
    in the H1 experiments is 7.36. Shipping the zero without the ceiling is how a structural
    limit gets read as evidence about a mechanism.
    """
    from synthproof.audit.steinke import max_provable_epsilon

    events = _run(num_canaries=50)
    done = next(p for e, p in events if e == "done")
    a = done["audit"]

    assert a["auditor"] == "one_run"
    # For the one-run estimator the ceiling is a closed form in the guess count, not an
    # interpolation, so it can be checked exactly.
    assert a["ceiling"] == pytest.approx(max_provable_epsilon(a["guesses"]))
    assert a["audited_eps"] <= a["ceiling"] + 1e-9, "audit exceeded its own ceiling"
    assert "resolution" in a["range_note"]


def test_audit_ceiling_is_monotone_in_canary_count():
    """More canaries must never buy a looser bound."""
    # Moved out of main.py in the 2026-09-13 split. It is reference data about what the
    # auditor can see, so it lives with the rest of that vocabulary.
    from synthproof.api.descriptions import audit_ceiling

    counts = [10, 25, 50, 60, 100, 200, 400, 800, 5000]
    ceilings = [audit_ceiling(m) for m in counts]
    assert ceilings == sorted(ceilings)
    # The measured anchors are reproduced exactly.
    assert audit_ceiling(10) == pytest.approx(0.81)
    assert audit_ceiling(800) == pytest.approx(5.38)
    # Past the measured grid it saturates rather than extrapolating optimistically.
    assert audit_ceiling(5000) == pytest.approx(5.38)


def test_the_console_is_told_which_attacks_ran():
    """It received `attacks_not_implemented` but never `attacks_run`.

    So the console showed one attack -- the distance-MIA block -- where five had run, and
    could not agree with the certificate about what the pipeline did. Under-reporting a
    capability is the same defect as over-reporting one, just in the flattering direction.
    Derived from the run's artefacts, exactly as `frontier/certificate.py` derives it.
    """
    events = _run()
    done = next(p for e, p in events if e == "done")

    assert "attacks_run" in done, "console cannot report what ran"
    assert "canary_audit" in done["attacks_run"]
    assert "domias" in done["attacks_run"], done["attacks_run"]

    absent = {a["name"].lower() for a in done["attacks_not_implemented"]}
    assert not {a.lower() for a in done["attacks_run"]} & absent, "claimed both run and absent"


def test_no_console_asset_reaches_out_to_a_third_party():
    """A demo that needs the network is a demo that fails in the room it matters.

    The legacy console loaded Inter and JetBrains Mono from Google Fonts, so it degraded
    with no internet -- and it is a page that displays privacy measurements, which is a poor
    place to add a third-party request. System stacks render identically without one.
    """
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "synthproof" / "api"
    for html in root.rglob("static/*.html"):
        text = html.read_text(encoding="utf-8")
        # Ignore URLs inside HTML comments -- the explanation of the fix names the CDN.
        stripped = re.sub(r"<!--.*?-->", "", text, flags=re.S)
        external = re.findall(r'(?:href|src)\s*=\s*["\'](https?://[^"\']+)', stripped)
        assert not external, f"{html.name} loads external assets: {external}"


def test_domain_source_is_a_valid_boundary_value_not_a_marketing_string():
    """Regression: the run route once shipped domain_source="SynthProof ... Pipeline", a
    string RB6 cannot interpret. The value must be one the boundary auditor recognises, and
    it must honestly reflect how the schema was obtained (declared vs inferred-nonprivate)."""
    from synthproof.api import state
    from synthproof.audit.boundary import audit_sheet

    valid = {"declared", "codebook", "charged", "dp-estimated", "inferred-nonprivate"}
    assert state.domain_source_for("adult") == "declared"
    assert state.domain_source_for("toy") == "declared"
    for name in ("adult", "toy", "does-not-exist"):
        assert state.domain_source_for(name) in valid

    # A declared domain_source must not raise an RB6 open/unverifiable-for-absent finding.
    rb6 = [f for f in audit_sheet({"domain_source": "declared"}).findings if f.code == "RB6"]
    assert rb6 == []
    # The old bogus value would have been flagged (unrecognised -> unverifiable), proving the
    # auditor would have caught the regression.
    rb6_bad = [
        f
        for f in audit_sheet(
            {"domain_source": "SynthProof Autonomous Verification Pipeline"}
        ).findings
        if f.code == "RB6"
    ]
    assert rb6_bad and rb6_bad[0].severity != "note"


# ------------------------------------------------------------------ measured, not simulated


def test_the_run_reports_measured_correlation_matrices():
    # The console drew its correlation matrix from a sin() formula under real column names.
    done = next(p for e, p in _run(num_canaries=4) if e == "done")
    corr = done["correlations"]
    assert corr is not None and len(corr["columns"]) >= 2
    for m in (corr["real"], corr["synth"]):
        a = np.asarray(m)
        assert a.shape == (len(corr["columns"]),) * 2
        assert np.allclose(np.diag(a), 1.0) and np.allclose(a, a.T)
        assert np.all(np.abs(a) <= 1.0 + 1e-9)


def test_the_profile_stage_reports_what_profiling_spent_not_the_running_total():
    events = _run(num_canaries=4)
    profile = next(p for e, p in events if e == "stage" and p.get("stage") == "profile")
    done = next(p for e, p in events if e == "done")
    # The toy table declares its domain, so profiling is free; the release still spends eps.
    assert profile["eps_spent"] == 0.0
    assert done["measurements"]["proved_eps"] > 0.0


def test_the_console_contains_no_simulated_measurements():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "web" / "src" / "components"
    frontier = (src / "FrontierStudio.tsx").read_text(encoding="utf-8")
    chamber = (src / "PrivacyChamber.tsx").read_text(encoding="utf-8")
    assert "Math.sin(rIdx" not in frontier, "correlation values must come from the run"
    assert "98.4%" not in frontier and "2.14</strong>" not in frontier
    assert "AIM (ε=1.0)" not in chamber, "the mechanism label must name what actually ran"


def test_run_reports_every_published_channel_with_its_evidence():
    """The console's channel panel: the seed is withheld, and side channels carry audits."""
    events = _run()
    done = next(p for e, p in events if e == "done")
    by = {c["channel"]: c for c in done["channels"]}
    assert {"C1", "C2", "C3", "C4"} <= set(by)
    assert by["C4"]["published"] is False and by["C4"]["how"] == "seed withheld"
    assert by["C2"]["measured"]["naive"]["above_proved"] >= 1
    for c in done["channels"]:
        if c["channel"] == "other":
            assert c["measured"] is None
