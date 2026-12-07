"""W14o runner: the fixed design and the canary sets (the library itself is not needed here)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

w14o = pytest.importorskip("run_certified_audit_w14o")


def test_the_design_is_the_preregistered_one():
    assert (w14o.RUNS, w14o.K, w14o.NAMES) == (200, 5, 30)
    assert (w14o.EPSILON, w14o.DELTA, w14o.ALPHA) == (1.0, 1e-6, 0.05)
    assert w14o.CANARY_SEED == {"declared": 20261116, "data_derived": 20261117}
    assert w14o.FIT_SEED == 20261500
    text = w14o.PREREG.read_text(encoding="utf-8")
    for needle in ("k = 5", "200 runs per arm", "20261116", "20261117", "20261500", "delta=1e-6"):
        assert needle in text


def test_canaries_are_names_only_and_never_reused_across_runs_or_arms():
    base = w14o.w14l.planted_base(w14o.w14l._manifest())
    seen: set = set()
    for cell in w14o.CANARY_SEED:
        sets = w14o.canary_sets(cell, base)
        assert len(sets) == w14o.RUNS
        for cs in sets:
            assert set(cs.kinds) == {"name"} and len(cs.values) == w14o.NAMES
            assert list(cs.rows["city"]) == cs.values  # the row holds the value that is scored
            assert not seen & set(cs.values)
            assert not set(cs.values) & set(base["city"].astype(str))
            seen |= set(cs.values)
    assert len(seen) == 2 * w14o.RUNS * w14o.NAMES
