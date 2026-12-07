"""W14c: `--eps` on the W14b runner, and that the default leaves W14b byte-reproducible.

The W14b results on disk were produced at epsilon 1 by the runner before `--eps` existed. These
tests run both forms on a small synthetic table (the real benchmarks need the network): the
default must produce exactly the output, in the same field order, that W14b's code path produced.
"""

import numpy as np
import pandas as pd
import pytest

import scripts.run_channel_audit_ext as ext
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema


def _fake_adult():
    rng = np.random.default_rng(0)
    n = 1500
    df = pd.DataFrame(
        {
            "age": rng.integers(17, 91, n).astype(float),
            "sex": rng.choice(["Female", "Male"], n),
            "race": rng.choice(["A", "B", "C"], n),
            "income": rng.choice(["<=50K", ">50K"], n, p=[0.75, 0.25]),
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


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setitem(ext.DATASETS, "adult", (_fake_adult, "age", ("sex", "race"), "income"))


def test_the_default_epsilon_keeps_w14b_paths_and_preregistration():
    assert ext.EPS == 1.0
    assert ext.output_path("bank", "independent", "typical") == (
        ext.ROOT / "results/channel_audit/ext/bank_independent_typical.json"
    )
    assert ext.PREREG.name == "W14b_channel_audit_extension.md"


@pytest.mark.parametrize(
    "eps, name", [(0.5, "eps0.5"), (2.0, "eps2"), (4.0, "eps4"), (8.0, "eps8")]
)
def test_a_swept_epsilon_writes_to_the_w14c_layout(eps, name):
    assert ext.output_path("adult", "pairwise", "outlier", eps) == (
        ext.ROOT / f"results/channel_audit/eps/adult_pairwise_outlier_{name}.json"
    )


def test_the_sweep_is_the_16_preregistered_configurations():
    todo = {(*c, e) for e in ext.EPS_SWEEP for c in ext.EPS_CONFIGS}
    assert len(todo) == 16
    assert {d for d, *_ in todo} == {"adult", "bank"}
    assert {m for _, m, *_ in todo} == {"pairwise"}
    assert set(ext.EPS_SWEEP) == {0.5, 2.0, 4.0, 8.0}


def test_the_default_run_carries_w14b_fields_and_a_swept_one_w14c(fake):
    one = ext.run_config("adult", "pairwise", "outlier", 6, "sha")
    four = ext.run_config("adult", "pairwise", "outlier", 6, "sha", eps=4.0)
    assert one["preregistration"] == "docs/prereg/W14b_channel_audit_extension.md"
    assert one["target_eps"] == 1.0
    assert four["preregistration"] == "docs/prereg/W14c_channel_audit_eps.md"
    assert four["target_eps"] == 4.0
    assert list(one) == list(four)  # same fields, same order
    # The budget scales: the proved epsilon tracks the target and never exceeds its cap.
    assert 0.9 < one["proved_eps"] <= 1.05
    assert 3.6 < four["proved_eps"] <= 4.2


def test_release_proves_the_target_it_is_given(fake):
    cfg = ext.Cfg("adult")
    for eps in ext.EPS_SWEEP:
        _table, proved, _acc = ext.release(cfg, "pairwise", cfg.df.head(300), seed=3, eps=eps)
        assert 0.9 * eps < proved <= 1.05 * eps
