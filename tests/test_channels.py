"""synthproof.audit.channels: each published channel, its verdict and the measured evidence."""

import json

from click.testing import CliRunner

from synthproof.audit.channels import channel_report, format_report, load_evidence
from synthproof.cli import main

NAIVE = {
    "mechanism": "pairwise",
    "num_rows": 301,
    "seed": 42,
    "domain_source": "inferred-nonprivate",
    "evaluation": {"trtr_f1": 0.8, "tstr_f1": 0.6, "mia_auc": 0.5},
}
MITIGATED = {
    "mechanism": "pairwise",
    "num_rows": 300,
    "release_rows_source": "declared",
    "seed": None,
    "domain_source": "declared",
    "evaluation": {"tstr_f1": 0.6},
    "evaluation_privacy": "measured on the real holdout; outside epsilon",
}


def _by(rows, ch):
    return [r for r in rows if r.channel == ch]


def test_a_naive_release_has_every_side_channel_flagged():
    rows = channel_report(NAIVE, {"channels": {}})
    for ch in ("C2", "C3", "C4", "C5"):
        (r,) = _by(rows, ch)
        assert r.published and r.checker_outside, ch


def test_a_withheld_seed_is_listed_as_not_published_and_inside():
    (seed,) = _by(channel_report(MITIGATED, {"channels": {}}), "C4")
    assert not seed.published and not seed.checker_outside and seed.how == "seed withheld"


def test_a_holdout_score_appears_twice_for_the_two_people_it_concerns():
    rows = channel_report(MITIGATED, {"channels": {}})
    assert _by(rows, "C7") and _by(rows, "C8")


def test_an_unaudited_measurement_is_never_reported_as_measured():
    (other,) = [r for r in channel_report(NAIVE, {"channels": {}}) if r.channel == "other"]
    assert other.measured is None and "mia_auc" in other.name
    assert "not audited" in format_report([other])


def test_the_committed_audits_supply_evidence_for_the_side_channels():
    ev = load_evidence()
    assert ev["configurations"] >= 1
    row_count = ev["channels"]["C2"]
    assert row_count["naive"]["above_proved"] == row_count["naive"]["configurations"]
    assert row_count["mitigated"]["audited_eps_max"] == 0.0


def test_the_cli_exits_1_on_an_open_channel(tmp_path):
    path = tmp_path / "sheet.json"
    path.write_text(json.dumps(NAIVE), encoding="utf-8")
    r = CliRunner().invoke(main, ["audit-channels", str(path), "--json"])
    assert r.exit_code == 1
    out = json.loads(r.output)
    assert {c["channel"] for c in out["channels"]} >= {"C1", "C2", "C3", "C4", "C5"}


def test_the_verdict_says_why_a_channel_is_outside():
    naive = {r.channel: r.verdict for r in channel_report(NAIVE, {"channels": {}})}
    assert naive["C2"] == "leak" and naive["C4"] == "leak"
    mitigated = {r.channel: r.verdict for r in channel_report(MITIGATED, {"channels": {}})}
    # A declared size cannot be shown public from the artefact: unverifiable, not a leak.
    assert mitigated["C2"] == "unverifiable"
    assert mitigated["C4"] == "withheld"
    assert mitigated["C7"] == "outside"


def test_the_api_reports_channels_for_any_sheet():
    from fastapi.testclient import TestClient

    from synthproof.api.context import build_context
    from synthproof.api.main import create_app

    client = TestClient(create_app(build_context({}), env={}))
    r = client.post("/api/channels/report", json={"sheet": NAIVE})
    assert r.status_code == 200
    body = r.json()
    verdicts = {c["channel"]: c["verdict"] for c in body["channels"]}
    assert verdicts["C2"] == "leak" and body["configurations"] >= 13


def test_an_unpublished_row_count_says_so_rather_than_none():
    (c2,) = [
        r for r in channel_report({"mechanism": "pairwise"}, {"channels": {}}) if r.channel == "C2"
    ]
    assert c2.how == "row count not published" and not c2.published


def test_c3_states_the_domain_events_of_a_dp_estimated_domain():
    event = {"name": "laplace", "sensitivity": 1.0, "noise_scale": 5.0, "steps": 2}
    sheet = dict(
        MITIGATED,
        domain_source="dp-estimated",
        mechanism_events=[dict(event, stage="domain"), dict(event, noise_scale=9.0)],
    )
    (c3,) = _by(channel_report(sheet, {"channels": {}}), "C3")
    assert c3.how == "domain_source = dp-estimated (1 domain event(s) in mechanism_events)"
    assert c3.verdict == "inside"
    bare = dict(sheet, mechanism_events=[event])
    (c3,) = _by(channel_report(bare, {"channels": {}}), "C3")
    assert c3.verdict == "unverifiable"
