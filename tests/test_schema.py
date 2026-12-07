"""Tests for public schema declarations and CSV ingestion."""

import json

import pandas as pd
import pytest

from synthproof.data.dataset import TabularDataset
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema


def test_numerical_column_requires_public_bounds():
    """The whole point: a numeric domain must be declared, not measured."""
    with pytest.raises(ValueError, match="require public"):
        ColumnSpec("age", NUMERICAL)


def test_bounds_must_be_ordered():
    with pytest.raises(ValueError, match="lower"):
        ColumnSpec("age", NUMERICAL, lower=70.0, upper=18.0)


def test_unknown_kind_rejected():
    with pytest.raises(ValueError, match="kind must be"):
        ColumnSpec("age", "continuous", lower=0.0, upper=1.0)


def test_width_is_the_basis_for_sensitivity():
    assert ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0).width == 120.0
    with pytest.raises(ValueError, match="categorical"):
        _ = ColumnSpec("c", CATEGORICAL, categories=["a"]).width


def test_schema_rejects_duplicate_columns():
    with pytest.raises(ValueError, match="Duplicate"):
        Schema([ColumnSpec("a", CATEGORICAL), ColumnSpec("a", CATEGORICAL)])


def test_schema_roundtrips_through_json(tmp_path):
    schema = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
            ColumnSpec("city", CATEGORICAL, categories=["pune", "delhi"]),
        ]
    )
    p = tmp_path / "schema.json"
    schema.to_json(str(p))

    back = Schema.from_json(str(p))
    assert back.names == ["age", "city"]
    assert back["age"].upper == 120.0
    assert back["city"].categories == ["pune", "delhi"]
    assert json.loads(schema.to_json())["columns"][0]["kind"] == NUMERICAL


def test_clipping_uses_declared_bounds_not_observed_ones():
    """Values beyond the public range are clipped, so extremes never reach a mechanism."""
    df = pd.DataFrame({"age": [-5, 30, 500], "grp": ["a", "b", "a"]})
    schema = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
            ColumnSpec("grp", CATEGORICAL, categories=["a", "b"]),
        ]
    )
    ds = TabularDataset(df, schema=schema)

    assert ds.df["age"].min() == 0.0
    assert ds.df["age"].max() == 120.0
    assert ds.bounds("age") == (0.0, 120.0)
    assert ds.bounds("grp") is None


def test_undeclared_categories_go_to_a_sentinel():
    """An unexpected value must not silently widen the domain the release commits to."""
    df = pd.DataFrame({"grp": ["a", "b", "surprise"]})
    ds = TabularDataset(df, schema=Schema([ColumnSpec("grp", CATEGORICAL, categories=["a", "b"])]))
    assert set(ds.df["grp"]) == {"a", "b", "__OTHER__"}


def test_schema_selects_and_orders_columns():
    df = pd.DataFrame({"z": [1, 2], "a": ["x", "y"], "ignored": [9, 9]})
    ds = TabularDataset(
        df,
        schema=Schema(
            [ColumnSpec("a", CATEGORICAL), ColumnSpec("z", NUMERICAL, lower=0.0, upper=10.0)]
        ),
    )
    assert ds.columns == ["a", "z"]


def test_missing_declared_column_is_an_error():
    with pytest.raises(ValueError, match="absent from data"):
        TabularDataset(pd.DataFrame({"a": [1]}), schema=Schema([ColumnSpec("nope", CATEGORICAL)]))


def test_from_csv_roundtrip(tmp_path):
    csv = tmp_path / "people.csv"
    csv.write_text("age,income,city\n34,50000,pune\n61,120000,delhi\n", encoding="utf-8")

    schema = Schema(
        [
            ColumnSpec("age", NUMERICAL, lower=0.0, upper=120.0),
            ColumnSpec("income", NUMERICAL, lower=0.0, upper=1e6),
            ColumnSpec("city", CATEGORICAL, categories=["pune", "delhi"]),
        ]
    )
    ds = TabularDataset.from_csv(str(csv), schema=schema)

    assert ds.name == "people"
    assert ds.num_rows == 2
    assert ds.numerical_cols == ["age", "income"]
    assert ds.categorical_cols == ["city"]


def test_from_csv_drops_incomplete_rows(tmp_path):
    csv = tmp_path / "gappy.csv"
    csv.write_text("a,b\n1,x\n,y\n3,z\n", encoding="utf-8")
    assert TabularDataset.from_csv(str(csv)).num_rows == 2


def test_infer_nonprivate_produces_a_usable_schema():
    df = pd.DataFrame({"v": range(50), "g": ["a", "b"] * 25})
    schema = Schema.infer_nonprivate(df)
    assert schema["v"].kind == NUMERICAL
    assert schema["g"].kind == CATEGORICAL
    assert schema["v"].lower == 0.0 and schema["v"].upper == 49.0


def test_toy_dataset_now_carries_a_schema():
    ds = TabularDataset.create_synthetic_toy(50)
    assert ds.schema is not None
    assert ds.numerical_cols == ["age", "income"]
    assert ds.categorical_cols == ["category"]
    # Clipped to the declared public range, not to whatever the sample happened to produce.
    assert ds.df["age"].between(18, 70).all()


def test_dataset_without_schema_still_works():
    """The schema-free fallback stays available for tests and exploration."""
    df = pd.DataFrame({"n": range(30), "c": ["a"] * 30})
    ds = TabularDataset(df)
    assert ds.schema is None
    assert ds.numerical_cols == ["n"]
    assert ds.categorical_cols == ["c"]


# ------------------------------------------------------------------ E01/E03: domain + codes


def test_a_legacy_schema_round_trips_byte_identically():
    """New ColumnSpec fields are emitted only when not the default, so every committed schema
    and result keeps its exact JSON."""
    legacy = {
        "columns": [
            {"name": "age", "kind": "numerical", "lower": 0.0, "upper": 120.0},
            {"name": "g", "kind": "categorical", "categories": ["a", "b"]},
            {"name": "h", "kind": "categorical"},
        ]
    }
    assert Schema.from_dict(legacy).to_dict() == legacy


def test_domain_and_missing_codes_round_trip():
    d = {
        "columns": [
            {
                "name": "income",
                "kind": "numerical",
                "lower": 0,
                "upper": 1e7,
                "domain": "dp-estimate",
                "missing_codes": ["N"],
            },
            {"name": "occ", "kind": "categorical", "domain": "dp-estimate"},
        ]
    }
    assert Schema.from_dict(d).to_dict() == d


def test_an_unknown_key_is_refused_by_name():
    with pytest.raises(ValueError, match="Allowed keys"):
        Schema.from_dict({"columns": [{"name": "a", "kind": "numerical", "min": 0}]})
    with pytest.raises(ValueError):
        Schema.from_dict({"columns": ["a"]})
    with pytest.raises(ValueError):
        Schema.from_dict([])


def test_a_dp_estimate_categorical_may_not_list_categories():
    with pytest.raises(ValueError, match="must not"):
        ColumnSpec("r", CATEGORICAL, categories=["a"], domain="dp-estimate")


def test_a_dp_estimate_numeric_still_needs_a_public_outer_range():
    with pytest.raises(ValueError, match="OUTER"):
        ColumnSpec("x", NUMERICAL, domain="dp-estimate")
    with pytest.raises(ValueError):
        ColumnSpec("x", NUMERICAL, lower=5.0, upper=5.0, domain="dp-estimate")


def test_an_unknown_domain_value_is_refused():
    with pytest.raises(ValueError, match="domain must be"):
        ColumnSpec("x", NUMERICAL, lower=0.0, upper=1.0, domain="guessed")


def test_missing_codes_are_numerical_only_and_must_be_text():
    with pytest.raises(ValueError, match="numerical columns only"):
        ColumnSpec("g", CATEGORICAL, categories=["a"], missing_codes=["N"])
    for bad in ([], [""], ["-1"], ["x" * 40], [3]):
        with pytest.raises(ValueError):
            ColumnSpec("x", NUMERICAL, lower=0.0, upper=1.0, missing_codes=bad)


def test_with_missing_indicators_adds_a_public_column_after_its_source():
    s = Schema(
        [
            ColumnSpec("inc", NUMERICAL, lower=0.0, upper=10.0, missing_codes=["N"]),
            ColumnSpec("g", CATEGORICAL, categories=["a"]),
        ]
    )
    out = s.with_missing_indicators()
    assert out.names == ["inc", "inc__missing", "g"]
    assert out["inc__missing"].categories == ["0", "1"]
    assert out.with_missing_indicators().names == out.names  # idempotent


def test_release_domain_source_aggregates_the_columns():
    from synthproof.data.schema import release_domain_source

    declared = Schema([ColumnSpec("g", CATEGORICAL, categories=["a"])])
    mixed = Schema(
        [
            ColumnSpec("g", CATEGORICAL, categories=["a"]),
            ColumnSpec("h", CATEGORICAL, domain="dp-estimate"),
        ]
    )
    assert release_domain_source(declared, inferred=True) == "inferred-nonprivate"
    assert release_domain_source(None, inferred=False) == "inferred-nonprivate"
    assert release_domain_source(declared, inferred=False) == "declared"
    assert release_domain_source(mixed, inferred=False) == "dp-estimated"


def _coded_schema():
    return Schema(
        [
            ColumnSpec("inc", NUMERICAL, lower=0.0, upper=100.0, missing_codes=["N"]),
            ColumnSpec("g", CATEGORICAL, categories=["a", "b"]),
        ]
    )


def test_a_declared_missing_code_keeps_the_row_and_sets_the_indicator():
    df = pd.DataFrame({"inc": ["5", " N", "250", None], "g": ["a", "b", "a", "b"]})
    ds = TabularDataset(df, schema=_coded_schema())
    assert ds.num_rows == 4
    assert ds.df["inc"].isna().sum() == 0
    assert list(ds.df["inc__missing"]) == ["0", "1", "0", "1"]
    # The code row holds the PUBLIC lower bound, paired with its flag; 250 is clipped.
    assert list(ds.df["inc"]) == [5.0, 0.0, 100.0, 0.0]
    assert ds.categorical_cols == ["inc__missing", "g"]
    # Rebuilding from the processed frame (a split, a canary copy) keeps the indicator.
    again = TabularDataset(ds.df, schema=ds.schema)
    assert list(again.df["inc__missing"]) == ["0", "1", "0", "1"]


def test_an_undeclared_token_in_a_coded_column_is_refused():
    df = pd.DataFrame({"inc": ["5", "N", "x"], "g": ["a", "b", "a"]})
    with pytest.raises(ValueError, match="undeclared"):
        TabularDataset(df, schema=_coded_schema())


def test_from_csv_keeps_rows_whose_only_gap_is_a_coded_column(tmp_path):
    csv = tmp_path / "coded.csv"
    csv.write_text("inc,g\n5,a\n,b\nN,a\n7,\n", encoding="utf-8")
    ds = TabularDataset.from_csv(str(csv), schema=_coded_schema())
    # The row with an empty `g` is still incomplete; the empty and "N" incomes are kept.
    assert ds.num_rows == 3
    assert list(ds.df["inc__missing"]) == ["0", "1", "1"]


def test_clip_numeric_to_returns_a_clipped_copy():
    ds = TabularDataset.create_synthetic_toy(50)
    clipped = ds.clip_numeric_to({"income": (40000.0, 60000.0)})
    assert clipped.df["income"].between(40000.0, 60000.0).all()
    assert not ds.df["income"].between(40000.0, 60000.0).all()
    assert clipped.schema is ds.schema


# ------------------------------------------------------------------ review fixes (workflow 1)


@pytest.mark.parametrize(
    "lower, upper",
    [
        (float("nan"), 1.0),
        (0.0, float("nan")),
        (0.0, float("inf")),
        (float("-inf"), 1.0),
        ("1", "9"),
        (False, True),
        ([0], [1]),
    ],
)
def test_bounds_must_be_finite_real_numbers(lower, upper):
    """Findings 6, 13 and 14: NaN slipped past `lower >= upper` (always False), an infinite
    bound passed it, and '1' < '9' compared as strings."""
    with pytest.raises(ValueError, match="finite"):
        ColumnSpec("x", NUMERICAL, lower=lower, upper=upper)


def test_numpy_scalar_bounds_are_still_numbers():
    import numpy as np

    spec = ColumnSpec("x", NUMERICAL, lower=np.int64(0), upper=np.float64(9.5))
    assert spec.width == 9.5


def test_a_schema_with_no_columns_is_refused():
    """Finding 17: an empty schema registered a 0-column 'declared' dataset."""
    with pytest.raises(ValueError, match="at least one column"):
        Schema.from_dict({"columns": []})


@pytest.mark.parametrize("bad", [None, {"a": 1}, ["a"], float("nan")])
def test_categories_must_be_scalars(bad):
    """Finding 17: dict/list/null categories became the levels "{'a': 1}", "['a']", "None"."""
    data = {"columns": [{"name": "g", "kind": "categorical", "categories": ["a", bad]}]}
    with pytest.raises(ValueError, match="categor"):
        Schema.from_dict(data)


def test_integer_valued_float_codes_match_their_declared_categories():
    """Finding 12: a blank cell makes pandas read 1/2/3 as float64; '1.0' then matched none of
    the declared '1'/'2'/'3' and the whole column became __OTHER__."""
    df = pd.DataFrame({"g": [1.0, 2.0, 3.0, 2.0, 4.0]})
    schema = Schema([ColumnSpec("g", CATEGORICAL, categories=["1", "2", "3"])])
    assert list(TabularDataset(df, schema=schema).df["g"]) == ["1", "2", "3", "2", "__OTHER__"]
    gappy = df.assign(g=[1.0, None, 3.0, 2.0, 4.0])
    kept = TabularDataset(gappy, schema=schema, preserve_missing=True)
    assert kept.df["g"].isna().sum() == 1
    assert list(kept.df["g"].dropna()) == ["1", "3", "2", "__OTHER__"]
    # An inferred schema's own '1.0'-style levels still match, as before.
    legacy = Schema([ColumnSpec("g", CATEGORICAL, categories=["1.0", "2.0", "3.0"])])
    expected = ["1.0", "2.0", "3.0", "2.0", "__OTHER__"]
    assert list(TabularDataset(df, schema=legacy).df["g"]) == expected
