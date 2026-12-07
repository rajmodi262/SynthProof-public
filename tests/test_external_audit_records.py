"""The copied-record check of the external audit (added after W14h).

W14h showed the value-set checks pass a verbatim subsample of the source when the release has no
column with enough distinct values. This check compares whole rows, and refuses to give a verdict
when rows are not distinctive enough for a match to mean anything.
"""

import io

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from synthproof.api.main import app
from synthproof.audit.external import (
    RECORD_COPY_SHARE,
    RECORD_UNIQUE_SHARE,
    audit_external,
    record_copies,
)


def _source(n: int = 400, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "age": rng.integers(18, 90, n),
            "income": rng.integers(1000, 90000, n),
            "city": rng.choice(list("ABCDEFGH"), n),
        }
    )


def _records(release: pd.DataFrame, source: pd.DataFrame) -> dict:
    return audit_external(release, source)["source"]["records"]


def test_a_verbatim_subsample_is_reported_as_copied_records():
    src = _source()
    r = _records(src.sample(frac=0.4, random_state=1), src)
    assert r["informative"] is True
    assert r["release_match_share"] == 1.0
    assert r["unique_reproduced_share"] >= 0.3
    assert r["copies_records"] is True


def test_an_independent_table_of_the_same_shape_is_not():
    src = _source(seed=0)
    r = _records(_source(seed=99), src)
    assert r["informative"] is True
    assert r["unique_source_rows_reproduced"] == 0
    assert r["copies_records"] is False


def test_rows_that_are_not_distinctive_get_no_verdict_even_when_every_row_matches():
    """One low-cardinality column: a 40% subsample and a sound release look the same."""
    src = pd.DataFrame({"sex": ["F", "M"] * 200})
    r = _records(src.sample(frac=0.4, random_state=1), src)
    assert r["release_match_share"] == 1.0
    assert r["unique_source_share"] < RECORD_UNIQUE_SHARE
    assert r["informative"] is False
    assert r["copies_records"] is False


def test_the_flag_starts_at_the_stated_share_of_unique_rows():
    src = _source()
    other = _source(seed=5)
    below = pd.concat([src.iloc[:20], other.iloc[:380]])
    above = pd.concat([src.iloc[:80], other.iloc[:320]])
    assert _records(below, src)["unique_reproduced_share"] < RECORD_COPY_SHARE
    assert _records(below, src)["copies_records"] is False
    assert _records(above, src)["copies_records"] is True


def test_numbers_match_as_numbers_and_missing_cells_match_each_other():
    src = pd.DataFrame({"a": [1, 2, 3, None], "b": ["x", "y", None, "w"]})
    rel = pd.DataFrame({"a": ["1.0", "2", "3", None], "b": ["x", "y", None, "w"]})
    r = record_copies(rel, src, ["a", "b"], {"a"})
    assert r["release_rows_matching_source"] == 4
    assert r["unique_source_rows_reproduced"] == 4


def test_only_common_columns_are_compared_and_no_row_is_returned():
    src = _source()
    rel = src.sample(frac=0.5, random_state=2).drop(columns=["city"]).assign(extra=1)
    out = audit_external(rel, src)["source"]
    assert out["records"]["columns_compared"] == 2
    text = str(out["records"])
    assert not any(str(v) in text for v in src["income"].head(50))


def test_empty_tables_and_no_common_column_do_not_raise():
    src = _source()
    assert record_copies(src.iloc[:0], src, ["age"], {"age"})["copies_records"] is False
    assert record_copies(src, src, [], set())["columns_compared"] == 0


def test_the_endpoint_returns_the_record_check():
    src = _source()

    def csv(df: pd.DataFrame) -> io.BytesIO:
        return io.BytesIO(df.to_csv(index=False).encode())

    res = TestClient(app).post(
        "/api/audit/external",
        files=[
            ("release", ("r.csv", csv(src.sample(frac=0.4, random_state=3)), "text/csv")),
            ("source", ("s.csv", csv(src), "text/csv")),
        ],
    )
    assert res.status_code == 200
    records = res.json()["source"]["records"]
    assert records["copies_records"] is True
    assert "not proof" in records["note"]
