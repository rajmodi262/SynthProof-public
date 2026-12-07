"""G01: our own measurement of the domain channel, on SynthProof's own release path.

With an INFERRED schema the release's categorical domain is the private value set, singletons
included: a numeric income column with one "N" code becomes a categorical column whose levels are
the private incomes, and the release reproduces some of them verbatim. With a DECLARED or a
DP-ESTIMATED schema no private-only singleton value appears in the release. For the DP arm that is
"not detected by this measurement" at a fixed seed, never a claim that the release is safe.

The table and schemas are the ones `scripts/run_g01_domain_leak.py` commits a result for. The
mechanism is `independent` (fast); the deliberately leaky control is never used here.
"""

import pandas as pd
import pytest

from scripts.run_g01_domain_leak import (
    DELTA,
    MECHANISM,
    NUM_CANARIES,
    RELEASE_ROWS,
    SINGLETON,
    TARGET_EPS,
    arm_schemas,
    g01_table,
)
from synthproof.audit.boundary import audit_sheet
from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import Schema, release_domain_source
from synthproof.frontier.experiment import run_cell
from synthproof.frontier.sheet import mechanism_events_from_spends

SEED = 0


@pytest.fixture(scope="module")
def table():
    return g01_table()


@pytest.fixture(scope="module")
def schemas(table):
    return arm_schemas(table)


def _release(table, schema):
    return run_cell(
        TabularDataset(table, name="g01", schema=schema),
        MECHANISM,
        TARGET_EPS,
        seed=SEED,
        delta=DELTA,
        num_canaries=NUM_CANARIES,
        target_col="label",
        return_artifacts=True,
        release_rows=RELEASE_ROWS,
    )


def _singletons(series):
    counts = series.astype(str).value_counts()
    return set(counts[counts == 1].index)


def _rb6(source, events=None):
    sheet = {"domain_source": source, "mechanism_events": events or []}
    return [f for f in audit_sheet(sheet).findings if f.code == "RB6"]


def test_an_inferred_domain_is_the_private_value_set_and_leaks_singletons(table, schemas):
    out = _release(table, schemas["inferred"])
    prof, synth = out["_profile"], out["_synth"]
    private = set(table["income"].astype(str))
    # The profile's "public" income domain IS the private value set: every income, every
    # single-person income, and the text code.
    assert set(prof.columns["income"].categories) == private
    assert "N" in prof.columns["income"].categories
    assert SINGLETON in prof.columns["region"].categories
    released = set(synth["income"].astype(str))
    assert released <= private
    assert released & _singletons(table["income"])  # single-person incomes, verbatim
    source = release_domain_source(schemas["inferred"], inferred=True)
    assert source == "inferred-nonprivate"
    assert [f.severity for f in _rb6(source)] == ["leak"]


def test_a_declared_domain_releases_no_private_only_singleton(table, schemas):
    out = _release(table, schemas["declared"])
    synth = out["_synth"]
    assert synth["income"].dtype.kind == "f"
    assert synth["income"].between(0, 200000).all()
    assert set(synth["region"]) <= {"east", "north", "south", "west"}
    assert set(synth["income__missing"]) <= {"0", "1"}
    released = {str(int(v)) for v in synth["income"] if float(v).is_integer()}
    assert not released & _singletons(table["income"])
    assert SINGLETON not in set(synth["region"])
    assert release_domain_source(schemas["declared"], inferred=False) == "declared"
    assert _rb6("declared") == []


def test_a_dp_estimated_domain_suppresses_the_singleton_and_is_charged(table, schemas):
    out = _release(table, schemas["dp-estimated"])
    prof, synth = out["_profile"], out["_synth"]
    assert SINGLETON not in prof.columns["region"].categories
    assert SINGLETON not in set(synth["region"])
    # Sentinels are allowed by the plan; none is expected from this mechanism.
    assert set(synth["region"]) <= {"east", "north", "south", "__other__", "__OTHER__"}
    income = prof.columns["income"]
    assert income.range_source == "dp-grid"
    assert 0 <= income.min_val < income.max_val <= 1e7
    assert synth["income"].between(income.min_val, income.max_val).all()
    released = {str(int(v)) for v in synth["income"] if float(v).is_integer()}
    assert not released & _singletons(table["income"])
    run_ids = [s.run_id for s in out["_spends"]]
    assert "profile_bounds_income" in run_ids and "profile_domain_region" in run_ids
    assert out["proved_eps"] <= TARGET_EPS * (1 + 1e-6)
    assert out["_domain_delta"] == pytest.approx(DELTA / 2)
    events = mechanism_events_from_spends(out["_spends"])
    assert any(e.get("stage") == "domain" for e in events)
    source = release_domain_source(schemas["dp-estimated"], inferred=False)
    assert source == "dp-estimated"
    assert _rb6(source, events) == []
    assert [f.severity for f in _rb6(source)] == ["unverifiable"]


# ------------------------------------------------------------------ the numeric bounds channel


def test_exact_match_cannot_see_a_numeric_income_so_the_bounds_are_measured_instead(table):
    """Findings 4 and 11: in the declared and DP arms income is released as a continuous float,
    so an exact match against private integer incomes reads 0 by construction, whatever the
    bounds were. The runner now reports that count as not measurable for a numeric income and
    measures the numeric channel directly: how many endpoints of the profile's income range
    equal a private extreme. An arm whose income bounds are read from the data (inferred
    numeric) scores 2; the declared and DP arms must score 0."""
    from scripts.run_g01_domain_leak import arm_tables, run_arm

    tables = arm_tables(table)
    schemas = arm_schemas(table)
    assert set(schemas) == {"inferred", "inferred-numeric", "declared", "dp-estimated"}
    got = {arm: run_arm(tables[arm], arm, schemas[arm], SEED)["income"] for arm in schemas}
    assert got["inferred-numeric"]["range_endpoints_at_private_extreme"] == 2
    assert got["inferred-numeric"]["released_private_singletons"] is None
    for arm in ("declared", "dp-estimated"):
        assert got[arm]["range_endpoints_at_private_extreme"] == 0, arm
        assert got[arm]["released_private_singletons"] is None, arm
    # Categorical income (the inferred arm) is still measured by exact match.
    assert got["inferred"]["released_private_singletons"] > 0
    assert got["inferred"]["range_endpoints_at_private_extreme"] is None


@pytest.mark.parametrize("arm", ["declared", "dp-estimated"])
def test_the_bounds_measure_sees_data_derived_bounds_in_the_declared_and_dp_arms(table, arm):
    """Positive control for findings 4 and 11: the 0 the declared and DP arms score must not be
    a 0 by construction. Give either arm's income column the private minimum and maximum as its
    declared bounds (declared) or its public outer range (DP) -- a schema written from the
    data, signed as if it were not -- and the same measure reads 2."""
    import copy

    from scripts.run_g01_domain_leak import DECLARED, DP, run_arm

    values = pd.to_numeric(table["income"], errors="coerce").dropna()
    leaky = copy.deepcopy(DECLARED if arm == "declared" else DP)
    income = next(c for c in leaky["columns"] if c["name"] == "income")
    income["lower"], income["upper"] = int(values.min()), int(values.max())
    got = run_arm(table, arm, Schema.from_dict(leaky), SEED)["income"]
    assert got["range_endpoints_at_private_extreme"] == 2
