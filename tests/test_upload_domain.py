"""E01/E02/E03 through the API: an upload's declared, DP-estimated or inferred domain is what its
release signs, the DP charge is in the sheet and the ledger, and text codes are never converted
silently.

Every test builds its own app (`create_app(build_context({}), env={})`), so no upload, ledger
entry or budget leaks between tests or into the module-level clients of other files.
"""

import io
import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from synthproof.accounting.types import MechanismSpec, PrivacySpend
from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.frontier.experiment import release_budget_cap
from synthproof.frontier.sheet import mechanism_events_from_spends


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


@pytest.fixture
def client():
    return TestClient(create_app(build_context({}), env={}))


def _csv(n=700, seed=3):
    """income: mostly-unique integers as text plus a few "N" codes; region: three common
    values; label: the prediction target."""
    rng = np.random.default_rng(seed)
    inc = [str(int(v)) for v in rng.integers(1000, 190000, n)]
    for i in rng.choice(n, 30, replace=False):
        inc[i] = "N"
    df = pd.DataFrame(
        {
            "income": inc,
            "region": rng.choice(["east", "north", "south"], n),
            "label": rng.choice(["yes", "no"], n),
        }
    )
    return df.to_csv(index=False)


DECLARED = {
    "columns": [
        {
            "name": "income",
            "kind": "numerical",
            "lower": 0,
            "upper": 200000,
            "missing_codes": ["N"],
        },
        {"name": "region", "kind": "categorical", "categories": ["east", "north", "south", "west"]},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}
DP = {
    "columns": [
        {
            "name": "income",
            "kind": "numerical",
            "lower": 0,
            "upper": 10000000,
            "domain": "dp-estimate",
            "missing_codes": ["N"],
        },
        {"name": "region", "kind": "categorical", "domain": "dp-estimate"},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}


def _upload(client, csv, schema=None):
    data = {"schema_json": json.dumps(schema)} if schema is not None else None
    return client.post(
        "/api/upload",
        files={"file": ("table.csv", io.BytesIO(csv.encode()), "text/csv")},
        data=data,
    )


def _run(client, dataset, eps=4.0):
    res = client.post(
        "/api/run",
        json={
            "dataset": dataset,
            "mechanism": "independent",
            "target_eps": eps,
            "rows": 700,
            "num_canaries": 10,
            "seed": 0,
            "target": "label",
        },
    )
    assert res.status_code == 200
    return _sse(res.text)


def _done(events):
    done = [p for e, p in events if e == "done"]
    assert done, [p for e, p in events if e == "error"]
    return done[0]


def _channel(done, ch):
    return next(c for c in done["channels"] if c["channel"] == ch)


# ------------------------------------------------------------------ E01 declared


def test_a_declared_upload_signs_declared_and_passes_rb6(client):
    res = _upload(client, _csv(), DECLARED)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["domain_source"] == "declared"
    assert body["schema_inferred"] is False and body["warning"] is None
    names = [c["name"] for c in body["schema"]["columns"]]
    assert names == ["income", "income__missing", "region", "label"]
    listed = {d["id"]: d for d in client.get("/api/datasets").json()["datasets"]}
    assert listed[body["id"]]["domain_source"] == "declared"

    done = _done(_run(client, body["id"]))
    assert done["sheet"]["domain_source"] == "declared"
    assert _channel(done, "C3")["verdict"] == "inside"
    assert not [f for f in _channel(done, "C3")["findings"] if f.startswith("RB6")]


def test_the_schema_travels_in_the_body_not_the_url(client):
    """A schema in a query string ends up in URLs and access logs; the route ignores one."""
    res = client.post(
        "/api/upload",
        files={"file": ("table.csv", io.BytesIO(_csv().encode()), "text/csv")},
        params={"schema_json": json.dumps(DECLARED)},
    )
    assert res.status_code == 200
    assert res.json()["domain_source"] == "inferred-nonprivate"


# ------------------------------------------------------------------ E02 dp-estimated


def test_a_dp_upload_signs_dp_estimated_with_its_domain_charge(client):
    body = _upload(client, _csv(), DP).json()
    assert body["domain_source"] == "dp-estimated"
    done = _done(_run(client, body["id"]))
    sheet = done["sheet"]
    assert sheet["domain_source"] == "dp-estimated"
    domain = [e for e in sheet["mechanism_events"] if e.get("stage") == "domain"]
    assert domain and all(e["name"] == "laplace" and e["sensitivity"] == 1.0 for e in domain)
    # The charge is in the epsilon, the ledger, and the checker's recomposition. The ledger
    # records the release's budget, charged when it was submitted (api/jobs.py, F1); the proved
    # epsilon, domain charge included, is never larger.
    ledger = done["ledger"]
    entries = client.get("/api/ledger").json()["entries"]
    entry = next(e for e in entries if e["entry_id"] == ledger["entry_id"])
    assert entry["eps_spent"] == release_budget_cap(4.0) == ledger["eps_charged"]
    assert 0 < sheet["total_proved_eps"] <= entry["eps_spent"]
    assert entry["run_id"].endswith("_dpdomain")
    assert sheet["accountant_agreement"]["verdict"] in ("agree", "conservative")
    c1 = _channel(done, "C1")
    assert c1["verdict"] not in ("leak", "unverifiable"), c1
    c3 = _channel(done, "C3")
    assert c3["verdict"] == "inside"
    assert "domain event(s)" in c3["how"]
    # Released values stay inside what was estimated: no category outside the three common ones.
    assert set(r["region"] for r in done["sample_records"]) <= {"east", "north", "south"}


def test_a_dp_run_the_budget_cannot_support_errors_and_keeps_its_charge(client):
    """It used to write no ledger entry. But the profiler raises only after the noised category
    counts were drawn from the private table, so the failure is data-dependent: refunding it
    would hand an attacker a free probe at tiny epsilon. The charge, made when the release was
    submitted (api/jobs.py, F1), stays."""
    body = _upload(client, _csv(n=120), DP).json()
    before = client.get("/api/ledger").json()["entries"]
    events = _run(client, body["id"], eps=0.05)
    errors = [p for e, p in events if e == "error"]
    assert errors and errors[0]["type"] == "InsufficientBudgetError"
    assert "trace" not in errors[0]
    assert not any(e == "done" for e, _ in events)
    after = client.get("/api/ledger").json()["entries"]
    assert len(after) == len(before) + 1
    assert after[-1]["eps_spent"] == release_budget_cap(0.05)


# ------------------------------------------------------------------ inferred, unchanged


def test_an_inferred_upload_is_flagged_and_names_its_text_code_column(client):
    body = _upload(client, _csv()).json()
    assert body["domain_source"] == "inferred-nonprivate"
    assert body["schema_inferred"] is True
    assert "leak" in body["warning"].lower()
    assert "income" in body["warning"] and '"N"' in body["warning"]
    income = next(c for c in body["schema"]["columns"] if c["name"] == "income")
    assert income["kind"] == "categorical"  # the leak RB6 flags, kept on purpose
    done = _done(_run(client, body["id"]))
    assert done["sheet"]["domain_source"] == "inferred-nonprivate"
    assert _channel(done, "C3")["verdict"] == "leak"


# ------------------------------------------------------------------ E03 text codes


def test_text_codes_are_reported_and_never_converted_silently(client):
    csv = _csv()
    inferred = _upload(client, csv).json()
    [finding] = inferred["text_codes"]
    assert finding["column"] == "income" and finding["codes"] == ["N"]
    assert finding["code_rows"] == 30

    no_codes = json.loads(json.dumps(DECLARED))
    del no_codes["columns"][0]["missing_codes"]
    res = _upload(client, csv, no_codes)
    assert res.status_code == 400
    assert "'N'" in res.json()["detail"] and "income" in res.json()["detail"]

    kept = _upload(client, csv, DECLARED).json()
    assert kept["dataset"]["rows"] == 700  # the 30 coded rows are kept, flagged missing


def test_a_declared_categorical_without_categories_is_refused(client):
    bad = json.loads(json.dumps(DECLARED))
    del bad["columns"][1]["categories"]
    res = _upload(client, _csv(), bad)
    assert res.status_code == 400
    assert "dp-estimate" in res.json()["detail"]


def test_an_unknown_schema_key_is_a_400(client):
    bad = {"columns": [{"name": "income", "kind": "numerical", "lower": 0, "upper": 1, "min": 0}]}
    res = _upload(client, _csv(), bad)
    assert res.status_code == 400
    assert "Allowed keys" in res.json()["detail"]


# ------------------------------------------------------------------ preview and cost


def test_preview_reports_kinds_and_codes_and_registers_nothing(client, monkeypatch):
    import builtins

    ctx = client.app.state.ctx
    opened = []
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda *a, **k: opened.append(a) or real_open(*a, **k))
    res = client.post(
        "/api/upload/preview",
        files={"file": ("table.csv", io.BytesIO(_csv().encode()), "text/csv")},
    )
    monkeypatch.setattr(builtins, "open", real_open)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rows"] == 700
    cols = {c["name"]: c for c in body["columns"]}
    assert cols["income"]["suggested_kind"] == "numerical"
    assert cols["income"]["text_codes"] == ["N"]
    assert cols["region"]["suggested_kind"] == "categorical"
    assert len(cols["region"]["sample"]) == 5
    # No bounds and no level list: nothing to accept wholesale into a "declared" schema.
    assert set(cols["income"]) == {
        "name",
        "suggested_kind",
        "numeric_fraction",
        "text_codes",
        "non_numeric_tokens",
        "sample",
    }
    # A count of the unparsable values ("N"), never the values of a column.
    assert cols["income"]["non_numeric_tokens"] == 1
    assert len(ctx.uploads) == 0
    assert opened == []


def test_domain_cost_is_the_profilers_own_arithmetic(client):
    from synthproof.accounting.calibration import PROFILE_FRAC, calibrate_noise_scale, split_delta
    from synthproof.data.profiler import DP_BOUNDS_BINS, DPDomainProfiler
    from synthproof.data.schema import Schema

    res = client.post("/api/domain/cost", json={"schema": DP, "target_eps": 4.0, "delta": 1e-5})
    assert res.status_code == 200, res.text
    got = res.json()
    schema = Schema.from_dict(DP).with_missing_indicators()
    n = DPDomainProfiler.query_count_for_schema(schema)
    acc_delta, dom_delta = split_delta(1e-5, True)
    scale = calibrate_noise_scale(PROFILE_FRAC * 4.0, acc_delta, "laplace", 1.0, n)
    from synthproof.accounting.accountant import Accountant

    threshold = DPDomainProfiler(
        Accountant(budget_eps=float("inf"), budget_delta=acc_delta),
        eps_budget=1.0,
        domain_delta=dom_delta,
    )._category_threshold(scale, 1)
    assert got["domain_source"] == "dp-estimated"
    assert got["n_queries"] == n == 2
    assert got["profile_eps"] == pytest.approx(PROFILE_FRAC * 4.0)
    assert got["accountant_delta"] == pytest.approx(acc_delta)
    assert got["domain_delta"] == pytest.approx(dom_delta)
    assert got["laplace_scale"] == pytest.approx(scale)
    assert got["category_threshold"] == threshold
    assert got["bounds_bins"] == DP_BOUNDS_BINS

    declared = client.post("/api/domain/cost", json={"schema": DECLARED}).json()
    assert declared["n_queries"] == 0 and declared["profile_eps"] == 0.0
    assert declared["category_threshold"] is None and declared["domain_source"] == "declared"
    assert client.post("/api/domain/cost", json={"schema": {"columns": [1]}}).status_code == 400


@pytest.mark.parametrize("target_eps", [0.5, 4.0])
def test_domain_cost_reads_only_the_dp_columns(client, target_eps):
    """The upload wizard asks for the cost while a draft is half filled in, sending only the
    DP-estimated columns, with a placeholder outer range where none is typed yet
    (web/src/pages/build/upload/schemaDraft.ts `costSchema`). That is honest only if the cost
    depends on nothing else: not the declared columns, not the outer range's values."""
    sketch = {
        "columns": [
            {
                "name": "income",
                "kind": "numerical",
                "lower": 0,
                "upper": 1,
                "domain": "dp-estimate",
            },
            {"name": "region", "kind": "categorical", "domain": "dp-estimate"},
        ]
    }

    def cost(schema):
        body = {"schema": schema, "target_eps": target_eps, "delta": 1e-5}
        res = client.post("/api/domain/cost", json=body)
        assert res.status_code == 200, res.text
        return res.json()

    assert cost(sketch) == cost(DP)


# ------------------------------------------------------------------ sheet and CLI


def _spend(run_id, name="gaussian", scale=2.0, steps=1):
    return PrivacySpend(mechanism=MechanismSpec(name, 1.0, scale, steps=steps), run_id=run_id)


def test_events_without_profiling_are_unchanged_and_profiling_is_tagged():
    plain = [_spend("marginal_a"), _spend("marginal_b"), _spend("select", "exponential", 3.0)]
    assert mechanism_events_from_spends(plain) == [
        {
            "name": "gaussian",
            "sensitivity": 1.0,
            "noise_scale": 2.0,
            "steps": 2,
            "sampling_rate": None,
        },
        {
            "name": "exponential",
            "sensitivity": 1.0,
            "noise_scale": 3.0,
            "steps": 1,
            "sampling_rate": None,
        },
    ]
    mixed = [_spend("profile_domain_r", "laplace", 5.0), _spend("marginal_r", "laplace", 5.0)]
    events = mechanism_events_from_spends(mixed)
    assert len(events) == 2  # same parameters, kept apart by stage
    assert events[0]["stage"] == "domain" and "stage" not in events[1]


def test_the_cli_signs_dp_estimated_for_a_dp_schema(tmp_path):
    from synthproof.cli._common import _load

    csv = tmp_path / "t.csv"
    csv.write_text(_csv(n=60), encoding="utf-8")
    sch = tmp_path / "s.json"
    sch.write_text(json.dumps(DP), encoding="utf-8")
    ds, source = _load(str(csv), str(sch), 60, 0)
    assert source == "dp-estimated"
    assert "income__missing" in ds.columns
    sch.write_text(json.dumps(DECLARED), encoding="utf-8")
    assert _load(str(csv), str(sch), 60, 0)[1] == "declared"


# ------------------------------------------------------------------ review fixes (workflow 1)
# Each test below reproduced a finding of the adversarial review of 4f1ad92 at that commit.


def _notes_csv(n=200, seed=5):
    """A complete table plus a 'notes' column that is empty in most rows."""
    rng = np.random.default_rng(seed)
    notes = [""] * n
    for i in rng.choice(n, 4, replace=False):
        notes[i] = "checked"
    df = pd.DataFrame(
        {
            "income": [str(int(v)) for v in rng.integers(1000, 190000, n)],
            "region": rng.choice(["east", "north", "south"], n),
            "label": rng.choice(["yes", "no"], n),
            "notes": notes,
        }
    )
    return df.to_csv(index=False)


@pytest.mark.parametrize("schema", [DECLARED, DP])
def test_a_column_left_out_of_the_schema_does_not_decide_which_rows_are_kept(client, schema):
    """Findings 0 and 16: a mostly-empty column the uploader left out still drove dropna, so 196
    of 200 rows vanished because of a column that is not in the release."""
    res = _upload(client, _notes_csv(), schema)
    assert res.status_code == 200, res.text
    assert res.json()["dataset"]["rows"] == 200
    assert "notes" not in [c["name"] for c in res.json()["schema"]["columns"]]


def test_from_csv_ignores_columns_the_schema_leaves_out(tmp_path):
    from synthproof.data.dataset import TabularDataset
    from synthproof.data.schema import Schema

    path = tmp_path / "t.csv"
    path.write_text(_notes_csv(), encoding="utf-8")
    ds = TabularDataset.from_csv(str(path), schema=Schema.from_dict(DECLARED))
    assert ds.num_rows == 200


def test_cost_and_preview_calls_do_not_use_up_the_upload_quota():
    """Finding 5: /api/domain/cost and /api/upload/preview spent the same bucket as /api/upload,
    so a wizard that re-priced a draft five times had its real upload refused with a 429."""
    client = TestClient(create_app(build_context({"SYNTHPROOF_RATE_LIMIT": "5"}), env={}))
    for _ in range(5):
        r = client.post("/api/domain/cost", json={"schema": DP, "target_eps": 1.0})
        assert r.status_code == 200, r.text
    for _ in range(5):
        r = client.post(
            "/api/upload/preview",
            files={"file": ("table.csv", io.BytesIO(_csv().encode()), "text/csv")},
        )
        assert r.status_code == 200, r.text
    assert _upload(client, _csv(), DECLARED).status_code == 200
    # Still limited, in a bucket of their own.
    again = client.post("/api/domain/cost", json={"schema": DP, "target_eps": 1.0})
    assert again.status_code == 429


def _with_income(**fields):
    schema = json.loads(json.dumps(DECLARED))
    schema["columns"][0].update(fields)
    return schema


@pytest.mark.parametrize(
    "bounds",
    [
        {"lower": float("nan"), "upper": 200000},
        {"lower": 0, "upper": float("inf")},
        {"lower": float("-inf"), "upper": 200000},
        {"lower": "1", "upper": "9"},
        {"lower": "a", "upper": "b"},
        {"lower": False, "upper": True},
        {"lower": [0], "upper": [1]},
    ],
)
def test_non_finite_or_non_numeric_bounds_are_a_400(client, bounds):
    """Findings 6, 13 and 14: NaN and infinite bounds were signed 'declared' and failed at
    release time with a traceback; string bounds raised a TypeError the route answered 500."""
    # json.dumps writes NaN/Infinity as bare tokens, exactly what a hostile client can send.
    res = _upload(client, _csv(), _with_income(**bounds))
    assert res.status_code == 400, res.text
    dp = json.loads(json.dumps(DP))
    dp["columns"][0].update(bounds)
    body = json.dumps({"schema": dp, "target_eps": 1.0})
    res = client.post(
        "/api/domain/cost", content=body, headers={"content-type": "application/json"}
    )
    assert res.status_code in (400, 422), res.text


def test_domain_cost_at_an_unreachable_delta_is_a_400_not_a_500(client):
    """Finding 7: calibration's ValueError at delta=1e-300 escaped the route as a bare 500."""
    res = client.post("/api/domain/cost", json={"schema": DP, "target_eps": 1.0, "delta": 1e-300})
    assert res.status_code == 400, res.text
    assert "delta" in res.json()["detail"]


def test_an_evicted_upload_never_signs_declared():
    """Finding 8: a run whose upload was evicted while it ran (8 later uploads) looked its
    domain_source up again at the end, fell through to 'declared', and signed that for a table
    whose category lists were read from the private data."""
    from synthproof.api.context import MAX_UPLOADS
    from synthproof.api.routes.run import RunRequest, _run_stream
    from synthproof.data.dataset import TabularDataset
    from synthproof.data.schema import Schema

    ctx = build_context({})
    df = pd.read_csv(io.StringIO(_csv(n=300)))
    victim = TabularDataset(df, name="victim", schema=Schema.infer_nonprivate(df))
    ctx.register_upload("upload:victim", victim, domain_source="inferred-nonprivate")
    req = RunRequest(
        dataset="upload:victim",
        mechanism="independent",
        target_eps=4.0,
        rows=300,
        num_canaries=10,
        seed=0,
        target="label",
    )
    stream = _run_stream(req, ctx=ctx)
    first = next(stream)
    assert first.startswith("event: start")
    for i in range(MAX_UPLOADS):
        ctx.register_upload(f"upload:other{i}", victim, domain_source="declared")
    assert "upload:victim" not in ctx.uploads
    done = _done(_sse(first + "".join(stream)))
    assert done["sheet"]["domain_source"] == "inferred-nonprivate"
    # And the lookup itself fails closed for a name it no longer knows.
    assert ctx.domain_source_for("upload:victim") == "inferred-nonprivate"
    assert ctx.domain_source_for("upload:never-registered") == "inferred-nonprivate"
    assert ctx.domain_source_for("toy") == ctx.domain_source_for("adult") == "declared"


def test_a_dp_estimated_release_is_cross_checked_at_the_delta_it_was_charged_at(client):
    """Finding 9: the release charged epsilon at accountant_delta = delta/2 but cross-checked at
    the full delta, so every DP-estimated release signed a misleading 'conservative' verdict and
    the sheet never said which delta the epsilon was computed at."""
    from synthproof.accounting.calibration import split_delta

    body = _upload(client, _csv(), DP).json()
    sheet = _done(_run(client, body["id"]))["sheet"]
    acc_delta, dom_delta = split_delta(sheet["delta"], True)
    assert sheet["accountant_delta"] == pytest.approx(acc_delta)
    assert sheet["domain_delta"] == pytest.approx(dom_delta)
    assert sheet["accountant_agreement"]["verdict"] == "agree", sheet["accountant_agreement"]

    declared = _upload(client, _csv(), DECLARED).json()
    plain = _done(_run(client, declared["id"]))["sheet"]
    assert plain.get("domain_delta") is None
    assert plain.get("accountant_delta") in (None, plain["delta"])


def _coded_csv(n=220, seed=2):
    """A categorical code column g holding 1/2/3, with one blank cell, so pandas reads it as
    float64 and astype(str) would give '1.0'/'2.0'/'3.0'."""
    rng = np.random.default_rng(seed)
    g = [str(v) for v in rng.integers(1, 4, n)]
    g[0] = ""
    df = pd.DataFrame(
        {
            "g": g,
            "x": rng.integers(0, 100, n),
            "label": rng.choice(["yes", "no"], n),
        }
    )
    return df.to_csv(index=False)


CODED = {
    "columns": [
        {"name": "g", "kind": "categorical", "categories": ["1", "2", "3"]},
        {"name": "x", "kind": "numerical", "lower": 0, "upper": 100},
        {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
    ]
}


def test_declared_integer_codes_in_a_column_with_a_blank_keep_their_values(client):
    """Finding 12: a blank cell made pandas read the codes as float64, '1.0' matched none of the
    declared '1'/'2'/'3', and every row of g became __OTHER__ while the upload signed
    'declared' without a word."""
    res = _upload(client, _coded_csv(), CODED)
    assert res.status_code == 200, res.text
    upload_id = res.json()["id"]
    ds = client.app.state.ctx.uploads[upload_id]
    assert set(ds.df["g"]) == {"1", "2", "3"}
    done = _done(_run(client, upload_id))
    assert {r["g"] for r in done["sample_records"]} <= {"1", "2", "3"}


def test_a_declared_categorical_whose_values_mostly_miss_its_categories_is_a_400(client):
    """Finding 12, second half: the release would carry only the __OTHER__ sentinel."""
    bad = json.loads(json.dumps(CODED))
    bad["columns"][0]["categories"] = ["a", "b", "c"]
    res = _upload(client, _coded_csv(), bad)
    assert res.status_code == 400, res.text
    assert "'g'" in res.json()["detail"] and "categories" in res.json()["detail"]


@pytest.mark.parametrize(
    "schema",
    [
        {"columns": []},
        {"columns": [{"name": "region", "kind": "categorical", "categories": [{"a": 1}]}]},
        {"columns": [{"name": "region", "kind": "categorical", "categories": [None]}]},
        {"columns": [{"name": "region", "kind": "categorical", "categories": [["east"]]}]},
    ],
)
def test_an_empty_schema_or_non_scalar_categories_are_a_400(client, schema):
    """Finding 17 (and the server half of 1): {"columns": []} registered a 0-column 'declared'
    dataset; dict, list and null categories became the levels "{'a': 1}", "['east']", "None"."""
    res = _upload(client, _csv(), schema)
    assert res.status_code == 400, res.text
    res = client.post("/api/domain/cost", json={"schema": schema, "target_eps": 1.0})
    assert res.status_code == 400, res.text


# ------------------------------------------------------------------ workflow 1, web step


def _many_token_csv(n=200, seed=4):
    """A mostly-numeric column `score` (94% numbers) with 12 distinct text tokens: too many for
    `detect_text_codes` to list, so the preview reports no text code for it."""
    rng = np.random.default_rng(seed)
    score = [str(int(v)) for v in rng.integers(0, 100, n)]
    tokens = [f"code{i}" for i in range(12)]
    for i, j in enumerate(rng.choice(n, 12, replace=False)):
        score[j] = tokens[i]
    return pd.DataFrame({"score": score, "label": rng.choice(["yes", "no"], n)}).to_csv(index=False)


def test_preview_counts_unlisted_non_numeric_tokens_in_a_numeric_column(client):
    """Finding 2: a column with more than eight distinct text tokens previewed as numerical with
    text_codes [] and nothing else, so the wizard could not tell the uploader that a numerical
    declaration would be refused for undeclared tokens. The preview now counts them."""
    res = client.post(
        "/api/upload/preview",
        files={"file": ("t.csv", io.BytesIO(_many_token_csv().encode()), "text/csv")},
    )
    assert res.status_code == 200, res.text
    cols = {c["name"]: c for c in res.json()["columns"]}
    assert cols["score"]["suggested_kind"] == "numerical"
    assert cols["score"]["text_codes"] == []
    assert cols["score"]["non_numeric_tokens"] == 12
    # Typing those tokens as missing_codes is the fix the wizard now offers; the server accepts it.
    schema = {
        "columns": [
            {
                "name": "score",
                "kind": "numerical",
                "lower": 0,
                "upper": 100,
                "missing_codes": [f"code{i}" for i in range(12)],
            },
            {"name": "label", "kind": "categorical", "categories": ["yes", "no"]},
        ]
    }
    up = _upload(client, _many_token_csv(), schema)
    assert up.status_code == 200, up.text
    assert up.json()["dataset"]["rows"] == 200


def test_door2_pairwise_on_a_dp_estimated_upload_is_predicted_by_the_cost_preview(client):
    """Finding 3: Door 2 runs `pairwise` at the epsilon of its Set-privacy step on
    `min(rows, 2000)` rows, and the run profiles only the fit split. On this 700-row upload with
    three regions it fails at eps 1 ('no category survived the DP threshold'), while the wizard's
    cost panel had shown a threshold with nothing to compare it with. The cost route, given the
    run's row count, now says how many categories can hold the threshold's worth of fitted rows;
    at eps 1 that is fewer than the three regions, at eps 4 it is not, and the runs agree."""
    up = _upload(client, _csv(), DP).json()

    def cost(eps):
        body = {"schema": DP, "target_eps": eps, "delta": 1e-5, "rows": 700}
        res = client.post("/api/domain/cost", json=body)
        assert res.status_code == 200, res.text
        return res.json()

    def door2(eps):
        res = client.post(
            "/api/run",
            json={
                "dataset": up["id"],
                "mechanism": "pairwise",
                "target_eps": eps,
                "delta": 1e-5,
                "num_canaries": 60,
                "rows": 700,
            },
        )
        assert res.status_code == 200
        return _sse(res.text)

    low, high = cost(1.0), cost(4.0)
    assert low["fit_rows"] == high["fit_rows"] == 490
    assert low["max_passing_categories"] == int(490 // low["category_threshold"]) < 3
    assert high["max_passing_categories"] >= 3
    errors = [p for e, p in door2(1.0) if e == "error"]
    assert errors and errors[0]["type"] == "InsufficientBudgetError"
    assert "no category survived" in errors[0]["message"]
    _done(door2(4.0))
    # Without a row count the route still prices the schema and says nothing about rows.
    plain = client.post("/api/domain/cost", json={"schema": DP, "target_eps": 1.0}).json()
    assert plain["fit_rows"] is None and plain["max_passing_categories"] is None
