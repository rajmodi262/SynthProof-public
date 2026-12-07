"""E03: numeric columns that carry text codes ("N") are reported, never silently re-typed.

results/CRC_CHANNEL_AUDIT.md found that one "N" in an income column makes every inferring library
treat the column as categorical, with the private incomes as its levels. The detector exists so
the upload route can say so; it must not itself build a schema or touch the filesystem.
"""

import builtins

import pandas as pd

from synthproof.data.text_codes import detect_text_codes, numeric_fraction, suggested_kinds


def _frame():
    return pd.DataFrame(
        {
            "income": ["1200", "N", "3400", "5600", "N", "7800", "9100", "10200"],
            "region": ["east", "west", "east", "north", "1", "east", "west", "south"],
            "age": [30, 41, 52, 23, 34, 45, 56, 67],
            "notes": ["a", "b", "c", "d", "e", "f", "g", "1"],
        }
    )


def test_a_numeric_column_with_a_text_code_is_flagged():
    findings = {f.column: f for f in detect_text_codes(_frame())}
    assert set(findings) == {"income"}
    f = findings["income"]
    assert f.codes == ["N"]
    assert f.code_rows == 2
    assert f.numeric_fraction == 0.75


def test_categorical_numeric_dtype_and_free_text_columns_are_not_flagged():
    findings = {f.column for f in detect_text_codes(_frame())}
    assert "region" not in findings  # mostly text: genuinely categorical
    assert "age" not in findings  # numeric dtype: nothing to report
    many = pd.DataFrame({"x": [str(i) for i in range(20)] + [f"t{i}" for i in range(10)]})
    assert detect_text_codes(many, max_codes=8) == []  # too many distinct tokens
    assert [f.column for f in detect_text_codes(many, max_codes=10)] == ["x"]


def test_a_column_of_numeric_strings_is_not_a_text_code_column():
    df = pd.DataFrame({"x": ["1", "2", "3"]})
    assert detect_text_codes(df) == []


def test_suggested_kinds_carry_a_kind_and_nothing_else():
    kinds = suggested_kinds(_frame())
    assert kinds == {
        "income": "numerical",
        "region": "categorical",
        "age": "numerical",
        "notes": "categorical",
    }
    assert numeric_fraction(_frame()["age"]) == 1.0
    assert numeric_fraction(pd.Series([None, None])) == 0.0


def test_detection_writes_no_file(monkeypatch):
    opened = []
    real_open = builtins.open

    def spy(*a, **k):
        opened.append(a[0] if a else k)
        return real_open(*a, **k)

    monkeypatch.setattr(builtins, "open", spy)
    detect_text_codes(_frame())
    suggested_kinds(_frame())
    assert opened == []
