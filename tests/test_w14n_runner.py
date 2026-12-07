"""W14n runner: the nearest-record guess rule, the natural targets and the fixed design."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

w14n = pytest.importorskip("run_certified_audit_w14n")

from plantedbench import audit  # noqa: E402

PUBLIC = {
    "age": [18, 90],
    "sex": ["F", "M"],
    "income": {"range": [0, 200000], "missing_code": "N"},
    "score": [0, 1000],
    "city": ["Avon", "Brook"],
}


def _table(rows):
    return pd.DataFrame(rows, columns=["age", "sex", "income", "score", "city"])


def test_distance_is_zero_for_a_released_copy_and_grows_with_each_column():
    release = _table([[30, "F", "50000", 500.0, "Avon"]])
    targets = _table(
        [
            [30, "F", "50000", 500.0, "Avon"],  # the released row itself
            [30, "M", "50000", 500.0, "Avon"],  # one categorical column differs
            [30, "F", "50000", 500.0, "Zed"],  # the other categorical column differs
            [66, "F", "50000", 500.0, "Avon"],  # age differs by half its public range
            [30, "F", "N", 500.0, "Avon"],  # a non-number against a number
        ]
    )
    d = w14n.nearest_record_distance(release, targets, PUBLIC)
    assert d == pytest.approx([0.0, 0.2, 0.2, 0.5 / 5, 0.2])


def test_two_non_numbers_are_at_distance_zero_and_a_missing_column_counts_as_one():
    release = _table([[30, "F", "N", 500.0, "Avon"]])
    targets = _table([[30, "F", "N", 500.0, "Avon"]])
    assert w14n.nearest_record_distance(release, targets, PUBLIC) == pytest.approx([0.0])
    without_city = release.drop(columns=["city"])
    assert w14n.nearest_record_distance(without_city, targets, PUBLIC) == pytest.approx([0.2])


def test_rule_b_makes_exactly_k_guesses_and_prefers_the_nearest_targets():
    rows = _table(
        [
            [20, "F", "10000", 100.0, "Avon"],
            [40, "M", "90000", 400.0, "Brook"],
            [60, "F", "150000", 700.0, "Avon"],
            [80, "M", "190000", 950.0, "Brook"],
        ]
    )
    included = np.array([True, False, True, False])
    targets = audit.CanarySet(0, [], [], rows, included, [])
    release = rows.loc[included].reset_index(drop=True)  # a generator that copies its input
    out = w14n.guess_nearest(release, targets, 2, PUBLIC)
    assert out == {"b_k": 2, "b_correct": 2}
    # Asked for more guesses than there are included targets, it still makes k: the rest are wrong.
    assert w14n.guess_nearest(release, targets, 4, PUBLIC) == {"b_k": 4, "b_correct": 2}


def test_natural_targets_hold_only_values_the_base_table_already_holds():
    base = _table(
        [
            [20 + i, "FM"[i % 2], str(1000 * i), 100.0 + i, ["Avon", "Brook"][i % 2]]
            for i in range(50)
        ]
    )
    cs = w14n.natural_targets(3, base, np.random.default_rng(1))
    assert len(cs.rows) == w14n.NATURAL_TARGETS and len(cs.included) == w14n.NATURAL_TARGETS
    for col in base.columns:
        assert set(cs.rows[col]) <= set(base[col])
    assert 0 < cs.included.sum() < w14n.NATURAL_TARGETS


def test_the_design_is_the_preregistered_one():
    guesses = {cell: d["runs"] * d["k"] for cell, d in w14n.DESIGN.items()}
    assert guesses == {
        "sn_mst": 2000,
        "sn_mst_ma2019": 1200,
        "sn_mst_public": 1000,
        "ref_dphist": 2000,
        "ds_small": 400,
        "sc_small": 400,
        "ref_dphist_small": 400,
        "sn_mst_natural": 500,
    }
    assert w14n.CANARY_SEED == 20261115 and w14n.FIT_SEED == 20261400
    assert w14n.SMALL_NAMES == 12
    text = w14n.PREREG.read_text(encoding="utf-8")
    for needle in ("| 400 | 5 | 2,000 |", "| 300 | 4 | 1,200 |", "| 200 | 2 | 400 |", "20261115"):
        assert needle in text


def test_small_sets_keep_datasynthesizers_city_column_categorical():
    manifest = w14n.w14l._manifest()
    base = w14n.base_table("ds_small", manifest)
    assert (base["income"].astype(str) != w14n.MISSING_CODE).all()
    sets = w14n.target_sets("ds_small", base)
    assert len(sets) == 200
    names = [v for cs in sets for v in cs.values]
    assert len(names) == len(set(names)) == 200 * 12  # disjoint across runs
    # 8 base names plus at most 12 canaries never exceeds the library's threshold of 20.
    assert base["city"].nunique() + 12 <= 20
