"""Detecting numeric columns that carry text codes ("N", "NA", "suppressed").

WHY THIS EXISTS. results/CRC_CHANNEL_AUDIT.md found that a numeric column holding one text code
-- an income column where "N" means "not applicable" -- is read by pandas as an object column,
and every library that infers its domain from the data then treats it as CATEGORICAL, with the
private values as its level set. The release can then emit only private values, single-person
incomes included. `Schema.infer_nonprivate` does exactly that too.

This module only REPORTS the case. It never builds a schema and never turns the column into a
category list: the operator declares the code as a public `missing_codes` entry, or declares the
column categorical on purpose. What it returns (the tokens, the fraction of values that parse as
numbers, how many rows hold a code) are statistics of the uploaded table, so they belong in an
operator-only response and never in a signed sheet.
"""

from dataclasses import asdict, dataclass
from typing import Dict, List

import pandas as pd

from synthproof.data.schema import CATEGORICAL, NUMERICAL

DEFAULT_MIN_NUMERIC_FRACTION = 0.5
DEFAULT_MAX_CODES = 8
DEFAULT_MAX_TOKEN_LEN = 32


@dataclass(frozen=True)
class TextCodeFinding:
    """A mostly-numeric column that also holds a few non-numeric tokens."""

    column: str
    codes: List[str]  # sorted distinct non-numeric tokens, stripped
    numeric_fraction: float  # share of non-null values that parse as numbers
    code_rows: int  # rows holding one of `codes`

    def to_dict(self) -> Dict:
        return asdict(self)


def _non_null_strings(series: pd.Series) -> pd.Series:
    return series.dropna().astype(str).str.strip()


def detect_text_codes(
    df: pd.DataFrame,
    min_numeric_fraction: float = DEFAULT_MIN_NUMERIC_FRACTION,
    max_codes: int = DEFAULT_MAX_CODES,
    max_token_len: int = DEFAULT_MAX_TOKEN_LEN,
) -> List[TextCodeFinding]:
    """Numeric-looking columns of `df` that carry a handful of text codes.

    A column is reported when it does not have a numeric dtype, at least `min_numeric_fraction`
    of its non-null values parse as numbers, and its non-numeric values are at most `max_codes`
    distinct tokens of at most `max_token_len` characters. A genuinely categorical column (few
    values parse) and a free-text column (many distinct tokens) are not reported.

    Reads the frame only; writes nothing.
    """
    out: List[TextCodeFinding] = []
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_numeric_dtype(series):
            continue
        values = _non_null_strings(series)
        values = values[values != ""]
        if values.empty:
            continue
        parsed = pd.to_numeric(values, errors="coerce")
        numeric = parsed.notna()
        fraction = float(numeric.mean())
        if fraction < min_numeric_fraction or fraction >= 1.0:
            continue
        tokens = values[~numeric]
        distinct = sorted(set(tokens))
        if len(distinct) > max_codes or any(len(t) > max_token_len for t in distinct):
            continue
        out.append(
            TextCodeFinding(
                column=str(col),
                codes=distinct,
                numeric_fraction=round(fraction, 6),
                code_rows=int(len(tokens)),
            )
        )
    return out


def suggested_kinds(
    df: pd.DataFrame, min_numeric_fraction: float = DEFAULT_MIN_NUMERIC_FRACTION
) -> Dict[str, str]:
    """A kind per column for an upload preview: numerical when most values parse as numbers.

    A suggestion for the operator to confirm, nothing more: it carries no bound and no category
    list, so accepting it cannot smuggle a data-derived domain into a declared schema.
    """
    kinds: Dict[str, str] = {}
    for col in df.columns:
        series = df[col]
        if pd.api.types.is_bool_dtype(series):
            kinds[str(col)] = CATEGORICAL
            continue
        if pd.api.types.is_numeric_dtype(series):
            kinds[str(col)] = NUMERICAL
            continue
        values = _non_null_strings(series)
        values = values[values != ""]
        frac = float(pd.to_numeric(values, errors="coerce").notna().mean()) if len(values) else 0.0
        kinds[str(col)] = NUMERICAL if frac >= min_numeric_fraction else CATEGORICAL
    return kinds


def non_numeric_token_count(series: pd.Series) -> int:
    """How many distinct non-empty values of `series` do not parse as numbers (0 for a numeric
    dtype).

    For an upload preview: a mostly-numeric column with more tokens than `detect_text_codes`
    lists (`max_codes`) is still refused by a numerical declaration until every token is a
    declared missing code, so the wizard has to know they exist even when they are not listed.
    A count only; the tokens themselves are not returned.
    """
    if pd.api.types.is_numeric_dtype(series):
        return 0
    values = _non_null_strings(series)
    values = values[values != ""]
    if values.empty:
        return 0
    return int(values[pd.to_numeric(values, errors="coerce").isna()].nunique())


def numeric_fraction(series: pd.Series) -> float:
    """Share of the non-null values of `series` that parse as numbers."""
    if pd.api.types.is_numeric_dtype(series):
        return 1.0
    values = _non_null_strings(series)
    values = values[values != ""]
    if values.empty:
        return 0.0
    return float(pd.to_numeric(values, errors="coerce").notna().mean())
