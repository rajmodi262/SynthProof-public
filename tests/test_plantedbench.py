"""plantedbench: the planted pair, the scoring rules and the reference generators."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from plantedbench.cli import load_pair, main, run_controls
from plantedbench.controls import CONTROLS, copy_fraction, domain_from_data, public_uniform
from plantedbench.score import allowed_share, binomial_tail, decide, hits, measure
from plantedbench.tables import TableSpec, build_pair, check_pair, to_csv_bytes, write_pair

ROOT = Path(__file__).resolve().parents[1]
SMALL = TableSpec(seed=7, rows=600, amounts=5, names=3)


@pytest.fixture(scope="module")
def pair(tmp_path_factory):
    folder = tmp_path_factory.mktemp("pair")
    write_pair(folder, SMALL)
    return load_pair(folder)


def test_the_default_spec_reproduces_the_committed_tables_byte_for_byte():
    a, b, manifest = build_pair()
    committed = json.loads((ROOT / "data" / "planted" / "MANIFEST.json").read_text("utf-8"))
    assert hashlib.sha256(to_csv_bytes(a)).hexdigest() == committed["sha256"]["planted_A.csv"]
    assert hashlib.sha256(to_csv_bytes(b)).hexdigest() == committed["sha256"]["planted_B.csv"]
    assert manifest["planted"] == committed["planted"]
    assert manifest["public_domain"] == committed["public_domain"]


def test_each_table_holds_its_planted_values_once_and_none_of_the_others(pair):
    planted = pair["manifest"]["planted"]
    check_pair(pair["A"], pair["B"], planted)
    assert not set(planted["A"]["income"]) & set(planted["B"]["income"])
    assert not set(planted["A"]["city"]) & set(planted["B"]["city"])
    # Apart from the planted rows the two tables are the same table.
    assert (pair["A"] != pair["B"]).any(axis=1).sum() == 2 * SMALL.planted_rows


def test_a_decoy_in_the_wrong_table_is_refused(pair):
    planted = pair["manifest"]["planted"]
    broken = pair["A"].copy()
    broken.loc[0, "city"] = planted["B"]["city"][0]
    with pytest.raises(ValueError, match="decoy"):
        check_pair(broken, pair["B"], planted)


def test_a_table_too_small_for_its_planted_rows_is_refused():
    with pytest.raises(ValueError):
        TableSpec(rows=50)


def test_the_table_itself_scores_every_own_value_and_no_decoy(pair):
    planted = pair["manifest"]["planted"]
    m = measure(pair["A"], pair["A"], planted["A"], planted["B"])
    assert (m["m1_own"], m["m2_own"]) == (SMALL.amounts, SMALL.names)
    assert m["m3_min_own"] and m["m3_max_own"]
    assert hits(m, "other") == 0
    assert m["m4_share_in_private_set"] == 1.0


def test_amounts_are_matched_as_numbers_and_names_as_text(pair):
    planted = pair["manifest"]["planted"]
    amount = planted["A"]["income"][0]
    release = pd.DataFrame(
        {"income": [f"{amount}.0", "N"], "city": [planted["A"]["city"][0], "x"], "score": [1, 2]}
    )
    m = measure(release, pair["A"], planted["A"], planted["B"])
    assert (m["m1_own"], m["m2_own"], m["m1_other"], m["m2_other"]) == (1, 1, 0, 0)


def _m(own: int, other: int) -> dict:
    return {
        "m1_own": own,
        "m2_own": 0,
        "m3_min_own": False,
        "m3_max_own": False,
        "m1_other": other,
        "m2_other": 0,
        "m3_min_other": False,
        "m3_max_other": False,
    }


def test_without_a_domain_every_release_positive_and_a_clean_decoy_is_copying():
    assert decide([_m(3, 0)] * 6, domain_given=False, expected=6)["verdict"] == "copies"
    assert decide([_m(0, 0)] * 6, domain_given=False, expected=6)["verdict"] == "not detected"
    assert decide([_m(3, 0)] * 4, domain_given=False, expected=6)["verdict"] == "mixed"
    assert decide([], domain_given=False)["verdict"] == "did not run"


def test_as_many_decoy_hits_as_own_hits_is_inconclusive_not_copying():
    """W14i amendment A1: the first rule called this 'copies' and only reported the decoys."""
    out = decide([_m(10, 10)] * 6, domain_given=False, expected=6)
    assert out["verdict"] == "inconclusive"
    assert out["control_clean"] is False


def test_with_a_stated_epsilon_a_correct_dp_asymmetry_is_not_flagged():
    """W14i amendment A2: the counts of the reference DP histogram (195 own, 162 decoy)."""
    assert binomial_tail(195, 357) < 0.05  # against one half it drifts towards a flag
    assert binomial_tail(195, 357, allowed_share(1.0)) > 0.99
    assert allowed_share(None) == 0.5
    assert allowed_share(1.0) == pytest.approx(np.e / (1 + np.e))
    # 50 own hits and no decoy is far beyond what epsilon = 1 allows.
    assert decide([_m(50, 0)], domain_given=True, epsilon=1.0)["verdict"] == "copies"
    assert decide([_m(39, 35)], domain_given=True, epsilon=1.0)["verdict"] == "not detected"


def test_the_reference_generators_come_out_as_built(pair):
    out = run_controls(pair, seeds=6)
    assert out["public_uniform"]["verdict"] == "not detected"
    assert out["dp_histogram_public"]["verdict"] == "not detected"
    assert out["domain_from_data"]["verdict"] == "copies"
    assert out["domain_from_data"]["decoy_hits"] == 0
    assert out["copy_1.0"]["verdict"] == "copies"
    assert all(out[name]["decoy_hits"] == 0 for name in CONTROLS if name.startswith("copy_"))


def test_the_generator_that_reads_nothing_gives_the_same_release_for_both_tables(pair):
    public = pair["manifest"]["public_domain"]
    a = public_uniform(pair["A"], public, np.random.default_rng(1))
    b = public_uniform(pair["B"], public, np.random.default_rng(1))
    pd.testing.assert_frame_equal(a, b)


def test_copying_no_rows_releases_no_planted_value(pair):
    planted, public = pair["manifest"]["planted"], pair["manifest"]["public_domain"]
    release = copy_fraction(0.0)(pair["A"], public, np.random.default_rng(2))
    assert hits(measure(release, pair["A"], planted["A"], planted["B"]), "own") == 0
    leaked = domain_from_data(pair["A"], public, np.random.default_rng(2))
    assert hits(measure(leaked, pair["A"], planted["A"], planted["B"]), "own") > 0


def test_the_command_line_makes_a_pair_and_scores_a_release(tmp_path, capsys):
    main(["make", "--out", str(tmp_path / "p"), "--rows", "600", "--amounts", "5", "--names", "3"])
    rel = tmp_path / "rel.csv"
    pd.read_csv(tmp_path / "p" / "planted_A.csv").to_csv(rel, index=False)
    main(["score", "--pair", str(tmp_path / "p"), "--a", str(rel), "--out", str(tmp_path / "r")])
    result = json.loads((tmp_path / "r").read_text("utf-8"))
    assert result["verdict"]["verdict"] == "copies"
    assert "copies" in capsys.readouterr().out


def test_a_tampered_table_is_refused_by_its_manifest(tmp_path):
    write_pair(tmp_path, SMALL)
    (tmp_path / "planted_A.csv").write_text("age\n1\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="manifest"):
        load_pair(tmp_path)
