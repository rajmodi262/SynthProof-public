"""W14d: the likelihood-ratio adversary, and that the runners' feature hook changes nothing.

The second adversary must behave like the first on the cases where the answer is known (identical
worlds audit to zero, a channel that separates the worlds reaches the ceiling, noise does not
leak), and regenerating features through `keep_features` must leave every audited value as the
runner reports it without the hook.
"""

import numpy as np
import pandas as pd
import pytest

import scripts.run_channel_audit_ext as ext
from scripts.run_channel_audit import audit
from scripts.run_second_adversary import CONFIGS, UTILITY, lr_audit, lr_channels, lr_scores
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema

rng = np.random.default_rng(0)


def test_identical_worlds_audit_to_zero():
    x = rng.normal(size=(400, 3))
    assert lr_audit(x, x)["eps_emp"] == 0.0


def test_a_channel_constant_in_both_worlds_audits_to_zero():
    assert lr_audit(np.full((400, 1), 300.0), np.full((400, 1), 300.0))["eps_emp"] == 0.0


def test_a_channel_that_separates_the_worlds_reaches_the_ceiling():
    r = lr_audit(np.full((400, 1), 301.0), np.full((400, 1), 300.0))
    assert r["eps_emp"] == pytest.approx(r["eps_ceiling"])
    assert r["eps_emp"] == pytest.approx(audit([[301.0]] * 400, [[300.0]] * 400)["eps_emp"])


def test_noise_alone_does_not_leak():
    assert lr_audit(rng.normal(size=(800, 2)), rng.normal(size=(800, 2)))["eps_emp"] == 0.0


def test_a_shift_in_one_feature_is_detected():
    shifted = rng.normal(size=(800, 2)) + np.array([1.0, 0.0])
    assert lr_audit(shifted, rng.normal(size=(800, 2)))["eps_emp"] > 0.0


def test_the_score_is_the_summed_log_ratio_and_favours_the_right_world():
    fit_in = rng.normal(2.0, 1.0, size=(300, 1))
    fit_out = rng.normal(-2.0, 1.0, size=(300, 1))
    s = lr_scores(fit_in, fit_out, np.array([[2.0], [-2.0]]))
    assert s[0] > 0 > s[1]


def test_the_output_fields_match_the_first_adversary():
    a = audit(rng.normal(size=(200, 1)), rng.normal(size=(200, 1)))
    b = lr_audit(rng.normal(size=(200, 1)), rng.normal(size=(200, 1)))
    assert set(a) == set(b)


def test_the_five_preregistered_configurations():
    assert CONFIGS["w14"] is None
    assert sorted(k for k in CONFIGS if k != "w14") == [
        "adult_independent_outlier",
        "bank_pairwise_outlier",
        "bank_pairwise_typical",
        "diabetes_pairwise_typical",
    ]


def _fake_adult():
    r = np.random.default_rng(0)
    n = 1500
    df = pd.DataFrame(
        {
            "age": r.integers(17, 91, n).astype(float),
            "sex": r.choice(["Female", "Male"], n),
            "race": r.choice(["A", "B", "C"], n),
            "income": r.choice(["<=50K", ">50K"], n, p=[0.75, 0.25]),
        }
    )
    schema = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=15.0, upper=100.0),
            ColumnSpec("sex", CATEGORICAL, categories=["Female", "Male"]),
            ColumnSpec("race", CATEGORICAL, categories=["A", "B", "C"]),
            ColumnSpec("income", CATEGORICAL, categories=["<=50K", ">50K"]),
        ]
    )
    return TabularDataset(df, name="fake", schema=schema)


def test_keeping_features_changes_no_audited_value(monkeypatch):
    monkeypatch.setitem(ext.DATASETS, "adult", (_fake_adult, "age", ("sex", "race"), "income"))
    plain = ext.run_config("adult", "pairwise", "outlier", 6, "sha")
    kept = ext.run_config("adult", "pairwise", "outlier", 6, "sha", keep_features=True)
    features = kept.pop("_features")
    for d in (plain, kept):
        d.pop("elapsed_seconds")
    assert plain == kept
    # The stored features are exactly what the first adversary audited.
    assert (
        audit(features["C2_naive"]["in"], features["C2_naive"]["out"])
        == plain["channels"]["C2_naive"]
    )
    lr = lr_channels(features)
    assert set(lr) == set(plain["channels"]) and all(k + "_3dp" in lr for k in UTILITY)
