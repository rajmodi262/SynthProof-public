"""The release-boundary auditor: does it find every channel outside epsilon, and only real ones?

synthproof/audit/boundary.py reads a published artefact and reports what it discloses beyond the
headline epsilon. The tests are adversarial in both directions: a clean sheet must raise no leak,
and each defect the module names must be reintroduced and caught. A checker whose failure paths are
never exercised is one nobody has reason to trust.
"""

import json

import numpy as np
import pandas as pd
import pytest
from click.testing import CliRunner

from synthproof.audit import boundary
from synthproof.cli import main
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema
from synthproof.frontier import croissant as croissant_mod
from synthproof.frontier.certificate import FrontierEngine
from synthproof.ledger import signing


def _table(n=1200, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(
        {
            "age": rng.integers(18, 90, n).astype(float),
            "region": rng.choice(list("abcdefgh"), n),
            "dx": rng.choice(["x", "y", "z"], n),
        }
    )
    schema = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
            ColumnSpec("region", CATEGORICAL, categories=list("abcdefgh")),
            ColumnSpec("dx", CATEGORICAL, categories=["x", "y", "z"]),
        ]
    )
    return TabularDataset(df, name="boundary", schema=schema)


@pytest.fixture
def keys(tmp_path, monkeypatch):
    monkeypatch.setenv("SYNTHPROOF_KEY_DIR", str(tmp_path / "keys"))
    signing.generate_keypair()
    return signing.load_fingerprint_key(create=True)


def _clean_sheet(keys):
    """A sheet from the current, fixed pipeline: declared size, keyed fingerprint, no seed."""
    sheet = FrontierEngine(seed=7).run_sweep(
        _table(),
        eps_grid=[1.0],
        mechanism="independent",
        num_canaries=10,
        release_rows=800,
        fingerprint_key=keys,
    )
    signing.sign_datasheet(sheet)
    return sheet


# ------------------------------------------------------------------ a clean release


def test_a_current_release_has_no_open_channel(keys):
    report = boundary.audit_sheet(_clean_sheet(keys).to_dict())
    assert report.passed, [f.to_dict() for f in report.leaks]
    # It still names what only the producer's honesty settles: a declared size cannot be checked.
    codes = {f.code: f.severity for f in report.findings}
    assert codes["RB2"] == boundary.UNVERIFIABLE  # declared size
    assert codes["RB1"] == boundary.NOTE  # seed withheld
    assert codes["RB4"] == boundary.NOTE  # evaluation labelled


def test_the_clean_croissant_record_also_passes(keys):
    record = croissant_mod.to_croissant(_clean_sheet(keys))
    report = boundary.audit_croissant(record)
    assert report.passed, [f.to_dict() for f in report.leaks]


# ------------------------------------------------------------------ each leak, reintroduced


def test_a_published_seed_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet["seed"] = 1234567
    report = boundary.audit_sheet(sheet)
    assert not report.passed
    rb1 = next(f for f in report.leaks if f.code == "RB1")
    assert "1234567" in rb1.finding and "15 of 15" in rb1.consequence


def test_an_exact_row_count_with_no_basis_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    del sheet["release_rows_source"]
    report = boundary.audit_sheet(sheet)
    assert any(f.code == "RB2" and f.severity == boundary.LEAK for f in report.findings)


def test_a_dp_count_with_no_charge_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet["release_rows_source"] = "dp_count"
    sheet["release_rows_eps"] = 0.0
    report = boundary.audit_sheet(sheet)
    rb2 = next(f for f in report.findings if f.code == "RB2")
    assert rb2.severity == boundary.LEAK and "uncharged" in rb2.consequence.lower()


def test_a_legacy_unkeyed_fingerprint_is_a_leak():
    """A 64-hex fingerprint on a sheet that predates release_rows_source is an unkeyed SHA-256."""
    legacy = {
        "num_rows": 6000,
        "input_fingerprint": "a" * 64,
        "total_proved_eps": 7.0,
    }
    report = boundary.audit_sheet(legacy)
    assert any(f.code == "RB3" and f.severity == boundary.LEAK for f in report.findings)


def test_unlabelled_evaluation_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    del sheet["evaluation_privacy"]
    report = boundary.audit_sheet(sheet)
    rb4 = next(f for f in report.findings if f.code == "RB4")
    assert rb4.severity == boundary.LEAK


def test_an_under_reporting_accountant_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet["accountant_agreement"] = {"verdict": "under_report"}
    report = boundary.audit_sheet(sheet)
    assert any(f.code == "RB5" and f.severity == boundary.LEAK for f in report.findings)


def test_an_inferred_domain_is_a_leak(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet["domain_source"] = "inferred-nonprivate"
    report = boundary.audit_sheet(sheet)
    assert any(f.code == "RB6" and f.severity == boundary.LEAK for f in report.findings)


# ------------------------------------------------------------------ Croissant-only channels


def test_a_seed_in_croissant_provenance_is_caught_even_if_the_sheet_hid_it(keys):
    """The provenance layer is outside the signature, so a seed there is a real, separate leak."""
    record = croissant_mod.to_croissant(_clean_sheet(keys))
    record.setdefault("prov:wasGeneratedBy", {})["dp:seed"] = 99
    report = boundary.audit_croissant(record)
    rb1 = next(f for f in report.leaks if f.code == "RB1")
    assert "provenance" in rb1.finding.lower() and "99" in rb1.finding


def test_a_sha256_labelled_fingerprint_in_provenance_is_a_leak(keys):
    record = croissant_mod.to_croissant(_clean_sheet(keys))
    prov = record.setdefault("prov:wasGeneratedBy", {})
    prov.setdefault("prov:used", {})["dp:inputFingerprintSha256"] = "b" * 64
    report = boundary.audit_croissant(record)
    assert any(f.code == "RB3" and f.severity == boundary.LEAK for f in report.leaks)


# ------------------------------------------------------------------ the CLI


def test_the_cli_passes_a_clean_sheet_and_fails_a_leaky_one(keys, tmp_path):
    clean = tmp_path / "clean.json"
    clean.write_text(_clean_sheet(keys).to_json(), encoding="utf-8")
    r = CliRunner().invoke(main, ["boundary-audit", str(clean)])
    assert r.exit_code == 0, r.output
    assert "PASSED" in r.output

    leaky = json.loads(clean.read_text(encoding="utf-8"))
    leaky["seed"] = 42
    leaky_path = tmp_path / "leaky.json"
    leaky_path.write_text(json.dumps(leaky), encoding="utf-8")
    r = CliRunner().invoke(main, ["boundary-audit", str(leaky_path)])
    assert r.exit_code == 1
    assert "FAILED" in r.output and "RB1" in r.output


def test_the_cli_emits_json(keys, tmp_path):
    p = tmp_path / "s.json"
    p.write_text(_clean_sheet(keys).to_json(), encoding="utf-8")
    r = CliRunner().invoke(main, ["boundary-audit", str(p), "--json"])
    assert r.exit_code == 0, r.output
    payload = json.loads(r.output)
    assert payload["passed"] is True
    assert payload["artefact"] == "privacy-data-sheet"


def _codes(sheet):
    return {f.code: f for f in boundary.audit_sheet(sheet).findings}


def test_rb8_public_invariants_declared_vs_undeclared():
    """RB8: an invariant declared outside epsilon WITH a basis is a sound label (note); WITHOUT a
    basis it cannot be told from an uncharged private statistic (unverifiable)."""
    ok = _codes({"public_invariants": [{"name": "state_total", "basis": "statutory"}]})
    assert "RB8" in ok and ok["RB8"].severity == boundary.NOTE
    # reintroduce the defect: drop the basis
    bad = _codes({"public_invariants": ["state_total", "structural_zero"]})
    assert bad["RB8"].severity == boundary.UNVERIFIABLE
    # absent -> no RB8 finding at all
    assert "RB8" not in _codes({"num_rows": 1})


def test_rb9_discretization_source():
    """RB9: bins read from the data (uncharged) are a leak; public/charged bins are sound."""
    assert "RB9" not in _codes({"discretization_source": "uniform-public"})
    assert "RB9" not in _codes({"discretization_source": "dp-charged"})
    leak = _codes({"discretization_source": "data-derived"})
    assert leak["RB9"].severity == boundary.LEAK
    unknown = _codes({"discretization_source": "quantile-magic"})
    assert unknown["RB9"].severity == boundary.UNVERIFIABLE
    assert "RB9" not in _codes({})  # not stated / not applicable


def test_rb10_amplification_disclosure():
    """RB10: a claimed amplification with no stated basis is a leak; with a basis it is a note."""
    leak = _codes({"privacy_amplification": {"factor": 0.3}})
    assert leak["RB10"].severity == boundary.LEAK
    ok = _codes({"privacy_amplification": {"factor": 0.3, "basis": "poisson-subsampling q=0.01"}})
    assert ok["RB10"].severity == boundary.NOTE
    assert "RB10" not in _codes({})


def test_rb3_declared_keyed_scheme_is_verifiable_not_unverifiable():
    """RB3 improvement (2026-09-17): a declared keyed scheme WITH a named key is checkable
    accountability (note), not the old blanket 'unverifiable'. This is the whole point -- it
    moves the common honest case out of unverifiable."""
    keyed = _codes(
        {
            "input_fingerprint": "a" * 64,
            "fingerprint_scheme": "hmac-sha256",
            "fingerprint_key_id": "curator-key-2026",
            "release_rows_source": "declared",
        }
    )
    assert keyed["RB3"].severity == boundary.NOTE


def test_rb3_declared_keyed_scheme_without_a_key_is_not_bound():
    """A keyed scheme with no named key binds nothing -> still unverifiable, never a note."""
    unbound = _codes(
        {
            "input_fingerprint": "a" * 64,
            "fingerprint_scheme": "hmac-sha256",
            "release_rows_source": "declared",
        }
    )
    assert unbound["RB3"].severity == boundary.UNVERIFIABLE


def test_rb3_self_declared_unkeyed_hash_is_a_leak_regardless_of_legacy():
    """REINTRODUCE the leak by declaration: a sheet that says its fingerprint is plain sha256 is
    a self-declared membership test, caught even on a modern (non-legacy) sheet."""
    declared = _codes(
        {
            "input_fingerprint": "a" * 64,
            "fingerprint_scheme": "sha256",
            "release_rows_source": "declared",  # NOT legacy; the old heuristic would miss it
        }
    )
    assert declared["RB3"].severity == boundary.LEAK


def test_rb3_unrecognised_scheme_is_unverifiable():
    bad = _codes({"input_fingerprint": "a" * 64, "fingerprint_scheme": "rot13-magic"})
    assert bad["RB3"].severity == boundary.UNVERIFIABLE


# --------------------------------------------------------------------------- multi-table RB11-14


def test_single_table_sheet_has_no_relational_findings():
    """RB11-14 must stay silent on an ordinary single-table sheet (no relational fields set)."""
    codes = _codes({"num_rows": 6000, "total_proved_eps": 7.0})
    for c in ("RB11", "RB12", "RB13", "RB14"):
        assert c not in codes


def test_rb11_relational_unit_row_and_missing_are_leaks_entity_is_clean():
    """RB11: a multi-table release must declare an entity-level unit; 'row' or none is a leak."""
    missing = _codes({"tables": ["patients", "admissions"]})
    assert missing["RB11"].severity == boundary.LEAK
    row = _codes({"tables": ["patients", "admissions"], "relational_unit": "row"})
    assert row["RB11"].severity == boundary.LEAK
    ok = _codes({"tables": ["patients", "admissions"], "relational_unit": "entity"})
    assert "RB11" not in ok  # entity is sound -> no finding
    weird = _codes({"tables": ["patients"], "relational_unit": "household-ish"})
    assert weird["RB11"].severity == boundary.UNVERIFIABLE


def test_rb12_fk_degree_source():
    """RB12: a foreign-key degree distribution read off the data (uncharged) is a leak."""
    leak = _codes({"fk_degree_source": "data-derived"})
    assert leak["RB12"].severity == boundary.LEAK
    assert "RB12" not in _codes({"fk_degree_source": "dp-charged"})
    assert "RB12" not in _codes({"fk_degree_source": "uniform-public"})
    assert _codes({"fk_degree_source": "mystery"})["RB12"].severity == boundary.UNVERIFIABLE
    assert "RB12" not in _codes({})


def test_rb13_join_cardinality_source():
    """RB13: exact join/per-table counts read off the data are private under an entity neighbour."""
    leak = _codes({"join_cardinality_source": "data-derived"})
    assert leak["RB13"].severity == boundary.LEAK
    assert "RB13" not in _codes({"join_cardinality_source": "declared"})
    assert "RB13" not in _codes({"join_cardinality_source": "dp-charged"})
    assert _codes({"join_cardinality_source": "guess"})["RB13"].severity == boundary.UNVERIFIABLE
    assert "RB13" not in _codes({})


def test_rb14_cross_table_fingerprint_mirrors_rb3():
    """RB14: a cross-table linkage hash -- keyed+named is bound (note), unkeyed is a leak."""
    keyed = _codes(
        {
            "cross_table_fingerprint": "b" * 64,
            "cross_table_fingerprint_scheme": "hmac-sha256",
            "cross_table_fingerprint_key_id": "curator-key-2026",
        }
    )
    assert keyed["RB14"].severity == boundary.NOTE
    unkeyed = _codes(
        {"cross_table_fingerprint": "b" * 64, "cross_table_fingerprint_scheme": "sha256"}
    )
    assert unkeyed["RB14"].severity == boundary.LEAK
    no_scheme = _codes({"cross_table_fingerprint": "b" * 64})
    assert no_scheme["RB14"].severity == boundary.UNVERIFIABLE
    assert "RB14" not in _codes({})


# ------------------------------------------------------------------ audit C4 (research/27)


def test_rb5_is_recomputed_from_the_signed_event_list(keys):
    """RB5 used to read the maker's self-reported verdict; now the checker recomposes epsilon."""
    sheet = _clean_sheet(keys).to_dict()
    assert sheet["mechanism_events"], "a release must carry its event list"
    rb5 = [f for f in boundary.audit_sheet(sheet).findings if f.code == "RB5"]
    assert rb5 and rb5[0].severity == boundary.NOTE and "Recomputed" in rb5[0].finding


def test_an_understated_epsilon_is_caught_by_recomputation(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet["total_proved_eps"] = sheet["total_proved_eps"] / 2  # claim half of what was spent
    sheet["accountant_agreement"] = {"verdict": "agree"}  # and say the cross-check agreed
    report = boundary.audit_sheet(sheet)
    assert any(f.code == "RB5" and f.severity == boundary.LEAK for f in report.findings)


def test_a_self_reported_verdict_without_events_is_not_trusted(keys):
    sheet = _clean_sheet(keys).to_dict()
    sheet.pop("mechanism_events")
    sheet["accountant_agreement"] = {"verdict": "agree"}
    rb5 = [f for f in boundary.audit_sheet(sheet).findings if f.code == "RB5"]
    assert rb5[0].severity == boundary.UNVERIFIABLE


def test_the_signature_is_checked_first_when_a_key_is_given(keys, tmp_path):
    from synthproof.ledger.signing import PUBLIC_KEY_NAME, resolve_key_dir

    sheet = _clean_sheet(keys).to_dict()
    pub = resolve_key_dir() / PUBLIC_KEY_NAME
    ok = boundary.audit_release(sheet, public_key_path=pub)
    assert ok.findings[0].code == "RB0" and ok.findings[0].severity == boundary.NOTE
    sheet["num_rows"] = 1  # edit the signed label
    bad = boundary.audit_release(sheet, public_key_path=pub)
    assert bad.findings[0].code == "RB0" and bad.findings[0].severity == boundary.LEAK
    assert not bad.passed
    unchecked = boundary.audit_release(sheet)
    assert unchecked.findings[0].severity == boundary.UNVERIFIABLE


# ------------------------------------------------------------- malformed artefacts (2026-10-11)
# The checker reads untrusted files. A malformed field must become a finding, never a crash, and an
# absent field must not be reported as a disclosure.


def _rb(sheet, code):
    return [f for f in boundary.audit_sheet(sheet).findings if f.code == code]


def test_a_sheet_with_no_size_at_all_has_no_size_channel():
    assert _rb({"domain_source": "declared"}, "RB2") == []


def test_a_non_numeric_count_epsilon_is_a_finding_not_a_crash():
    sheet = {"num_rows": 100, "release_rows_source": "dp_count", "release_rows_eps": "0.1"}
    (finding,) = _rb(sheet, "RB2")
    assert finding.severity == boundary.LEAK


def test_an_event_list_without_delta_is_unverifiable_not_infinite():
    events = [{"name": "gaussian", "sensitivity": 1.0, "noise_scale": 5.0, "steps": 1}]
    (finding,) = _rb({"mechanism_events": events, "total_proved_eps": 1.0}, "RB5")
    assert finding.severity == boundary.UNVERIFIABLE
    assert "delta" in finding.finding


_DOMAIN_EVENT = {
    "name": "laplace",
    "sensitivity": 1.0,
    "noise_scale": 5.0,
    "steps": 1,
    "sampling_rate": None,
    "stage": "domain",
}


def test_a_dp_estimated_domain_with_its_charge_is_not_flagged():
    sheet = {"domain_source": "dp-estimated", "mechanism_events": [dict(_DOMAIN_EVENT)]}
    assert _rb(sheet, "RB6") == []


def test_a_dp_estimated_domain_with_no_signed_charge_is_unverifiable():
    """Claiming a DP-estimated domain is not enough: the domain charge must be in the signed
    event list, or the claim cannot be told apart from a domain read from the table."""
    untagged = {k: v for k, v in _DOMAIN_EVENT.items() if k != "stage"}
    for events in (None, [], [untagged]):
        sheet = {"domain_source": "dp-estimated", "mechanism_events": events}
        (finding,) = _rb(sheet, "RB6")
        assert finding.severity == boundary.UNVERIFIABLE


def test_charged_keeps_its_meaning():
    assert _rb({"domain_source": "charged"}, "RB6") == []


# ------------------------------------------------------------------ review fix (workflow 1)


def _split_delta_sheet():
    """2 Laplace + 3 Gaussian charges composed at accountant_delta = delta / 2, the split a
    DP-estimated release with a thresholded category histogram makes."""
    from synthproof.accounting.accountant import Accountant
    from synthproof.accounting.calibration import split_delta
    from synthproof.accounting.types import MechanismSpec
    from synthproof.frontier.sheet import mechanism_events_from_spends

    delta = 1e-5
    acc_delta, dom_delta = split_delta(delta, True)
    acc = Accountant(budget_eps=float("inf"), budget_delta=acc_delta)
    acc.charge(MechanismSpec("laplace", 1.0, 2.0, steps=2), run_id="profile_domain_r")
    acc.charge(MechanismSpec("gaussian", 1.0, 1.5, steps=3), run_id="marginal_a")
    sheet = {
        "domain_source": "dp-estimated",
        "delta": delta,
        "accountant_delta": acc_delta,
        "domain_delta": dom_delta,
        "total_proved_eps": acc.total(),
        "release_rows_eps": 0.0,
        "mechanism_events": mechanism_events_from_spends(acc.spends),
    }
    return sheet


def test_rb5_recomposes_at_the_accountant_delta_the_sheet_signs():
    """Finding 9: RB5 recomposed at the sheet's full delta while the epsilon was charged at
    delta/2, so the independent accountant read 'conservative' for every DP-estimated release
    and a real under-report smaller than that gap could pass unseen."""
    sheet = _split_delta_sheet()
    (finding,) = _rb(sheet, "RB5")
    assert finding.severity == boundary.NOTE
    assert f"epsilon {sheet['total_proved_eps']:.4f}" in finding.finding, finding.finding
    assert "second accountant: agree" in finding.finding, finding.finding
    # An epsilon under-stated by 2% -- less than the gap the wrong delta opened -- is caught.
    under = dict(sheet, total_proved_eps=0.98 * sheet["total_proved_eps"])
    (finding,) = _rb(under, "RB5")
    assert finding.severity == boundary.LEAK, finding


def test_rb5_refuses_an_accountant_delta_larger_than_the_release_delta():
    sheet = _split_delta_sheet()
    sheet["accountant_delta"] = 2 * sheet["delta"]
    (finding,) = _rb(sheet, "RB5")
    assert finding.severity == boundary.UNVERIFIABLE
    assert "accountant_delta" in finding.field


def test_the_cli_sheet_signs_its_accountant_delta_and_cross_checks_at_it(keys):
    from synthproof.accounting.calibration import split_delta

    t = _table()
    dp = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
            ColumnSpec("region", CATEGORICAL, domain="dp-estimate"),
            ColumnSpec("dx", CATEGORICAL, categories=["x", "y", "z"]),
        ]
    )
    ds = TabularDataset(t.df, name="boundary", schema=dp)
    sheet = FrontierEngine(seed=7).run_sweep(
        ds,
        eps_grid=[4.0],
        mechanism="independent",
        num_canaries=10,
        release_rows=800,
        fingerprint_key=keys,
        domain_source="dp-estimated",
    )
    acc_delta, dom_delta = split_delta(sheet.delta, True)
    assert sheet.accountant_delta == pytest.approx(acc_delta)
    assert sheet.domain_delta == pytest.approx(dom_delta)
    assert sheet.accountant_agreement["verdict"] == "agree", sheet.accountant_agreement
    plain = _clean_sheet(keys)
    assert plain.domain_delta is None and plain.accountant_delta == plain.delta
