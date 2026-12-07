"""Tabular dataset abstraction.

A `TabularDataset` carries the data plus, ideally, a public `Schema`. When a schema is
supplied, numeric columns are clipped to their declared public bounds on construction, which is
what makes any downstream sensitivity claim defensible.

Without a schema the dataset falls back to inferring column kinds from the data itself
(`nunique() > 10`). That fallback is convenient for tests but is a non-private decision derived
from sensitive values, so a real release should always pass a schema.
"""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from synthproof.data.rng import global_rng_lock
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema

# Threshold used only by the schema-free fallback path.
_FALLBACK_CATEGORICAL_MAX_UNIQUE = 10


def complete_row_subset(df: pd.DataFrame, schema: Optional[Schema]) -> Optional[List[str]]:
    """The columns whose empty cells make a row incomplete, for `DataFrame.dropna(subset=...)`.

    Without a schema, every column (None). With one, only the declared columns: a column the
    schema leaves out is not released, so it must not decide which rows are (a mostly-empty
    'notes' column left out of the wizard dropped 196 of 200 rows). A column with declared
    missing_codes keeps its empty cells too -- they are flagged in '<col>__missing' instead.
    """
    if schema is None:
        return None
    coded = {c.name for c in schema.columns if c.missing_codes}
    return [c for c in schema.names if c in df.columns and c not in coded]


def _is_code(series: pd.Series, codes: List[str]) -> pd.Series:
    """True where a cell is empty or holds one of the declared missing codes (after strip)."""
    wanted = {c.strip() for c in codes}
    return series.isna() | series.astype(str).str.strip().isin(wanted)


def _declared_levels(series: pd.Series, allowed: set, keep_na: bool) -> pd.Series:
    """Each cell as the declared category string it matches, or "__OTHER__".

    A code column 1/2/3 with one blank cell is read by pandas as float64, so `astype(str)` gives
    '1.0', which matches none of the declared '1'/'2'/'3': every row went to __OTHER__ while the
    upload signed 'declared'. An integer-valued float therefore also matches its integer
    spelling. The plain spelling is tried first, so a schema that declared '1.0' (one inferred by
    `Schema.infer_nonprivate` from such a column) keeps matching as before. With `keep_na` an
    empty cell stays NaN; without it, it is the string 'nan' as `astype(str)` always made it.
    """
    is_na = series.isna()
    text = series.astype(str)
    if pd.api.types.is_float_dtype(series):
        whole = series.map(
            lambda v: str(int(v)) if np.isfinite(v) and float(v).is_integer() else None
        )
        text = text.where(text.isin(allowed) | ~whole.isin(allowed), whole)
    out = text.where(text.isin(allowed), other="__OTHER__")
    return out.where(~is_na, series) if keep_na else out


class TabularDataset:
    """Wraps a dataframe with column-type classification and an optional public schema."""

    # Declared here because TWO methods populate them -- `_apply_schema` when a schema is
    # given, `_classify_columns` when one is not -- and annotating whichever ran first left
    # the other looking like a redefinition.
    numerical_cols: List[str]
    categorical_cols: List[str]

    def __init__(
        self,
        df: pd.DataFrame,
        name: str = "dataset",
        schema: Optional[Schema] = None,
        preserve_missing: bool = False,
    ):
        self.name = name
        self.preserve_missing = preserve_missing

        if schema is not None and schema.has_missing_codes:
            # Declared text codes ("N" = no value) become a PUBLIC indicator column per coded
            # column, computed here from the raw cell before the value is coerced. A table that
            # already carries the indicator (a split, a canary-augmented copy, a subsample) keeps
            # it: its coded cells were filled at first construction and no longer show the code.
            df = df.copy()
            for spec in schema.columns:
                ind = spec.missing_column
                if ind is None or spec.name not in df.columns or ind in df.columns:
                    continue
                df[ind] = np.where(_is_code(df[spec.name], spec.missing_codes or []), "1", "0")
            schema = schema.with_missing_indicators()
        self.schema = schema

        if schema is not None:
            missing = [c for c in schema.names if c not in df.columns]
            if missing:
                raise ValueError(f"Columns declared in schema but absent from data: {missing}")
            # Keep only declared columns, in declared order — the schema defines the release.
            df = df[schema.names]

        self.df = df.copy()

        if schema is not None:
            self._apply_schema(schema)
        else:
            self._classify_columns()

    # ------------------------------------------------------------------ construction

    def _apply_schema(self, schema: Schema) -> None:
        """Clips numerics to their public bounds and records column kinds."""
        self.numerical_cols = list(schema.numerical)
        self.categorical_cols = list(schema.categorical)

        for spec in schema.columns:
            if spec.kind == NUMERICAL and spec.missing_codes:
                self._apply_missing_codes(spec)
            elif spec.kind == NUMERICAL:
                # Clipping to a PUBLIC range is what bounds sensitivity. Clipping against
                # data-derived bounds instead would leak the true extremes.
                num = pd.to_numeric(self.df[spec.name], errors="coerce")
                if not self.preserve_missing:
                    num = num.fillna(spec.lower)
                self.df[spec.name] = num.clip(lower=spec.lower, upper=spec.upper)
            else:
                col = self.df[spec.name]
                if spec.categories is not None:
                    # Values outside the declared domain go to a sentinel rather than silently
                    # widening the domain the release commits to.
                    self.df[spec.name] = _declared_levels(
                        col, set(map(str, spec.categories)), keep_na=self.preserve_missing
                    )
                elif self.preserve_missing:
                    self.df[spec.name] = col.where(col.isna(), col.astype(str))
                else:
                    self.df[spec.name] = col.astype(str)

    def _apply_missing_codes(self, spec: ColumnSpec) -> None:
        """A numerical column with declared text codes: parse the rest, never impute silently.

        Code cells (and empty cells) are flagged in the public '<col>__missing' indicator and
        filled with the PUBLIC lower bound, so the value is a constant paired with its flag
        rather than a guess. Any OTHER token that does not parse is refused by name: it was not
        declared, and coercing it to a number would be exactly the silent imputation this path
        exists to avoid.
        """
        raw = self.df[spec.name]
        code = _is_code(raw, spec.missing_codes or [])
        num = pd.to_numeric(raw.where(~code), errors="coerce")
        bad = num.isna() & ~code
        if bad.any():
            tokens = sorted(set(raw[bad].astype(str).str.strip()))[:5]
            raise ValueError(
                f"Column {spec.name!r} is declared numerical with missing_codes "
                f"{spec.missing_codes}, but also holds undeclared non-numeric token(s) {tokens}. "
                "Add them to missing_codes or fix the file."
            )
        if not self.preserve_missing:
            num = num.fillna(spec.lower)
        self.df[spec.name] = num.clip(lower=spec.lower, upper=spec.upper)

    def clip_numeric_to(self, ranges: Dict[str, Tuple[float, float]]) -> "TabularDataset":
        """A copy with the named numerical columns clipped to `ranges`.

        Used after a DP bounds estimate: clipping each record to a DP-released range is a
        record-local transform of public output, so the generators' widths rest on DP bounds.
        """
        df = self.df.copy()
        for col, (lo, hi) in ranges.items():
            df[col] = df[col].clip(lower=float(lo), upper=float(hi))
        return TabularDataset(
            df, name=self.name, schema=self.schema, preserve_missing=self.preserve_missing
        )

    def _classify_columns(self) -> None:
        """Fallback classification when no schema is supplied."""
        # Annotated once, on the class, rather than in whichever of the two paths happens to
        # run first -- `_apply_schema` sets the same two attributes.
        self.numerical_cols = []
        self.categorical_cols = []

        for col in self.df.columns:
            is_num = pd.api.types.is_numeric_dtype(self.df[col])
            if is_num and self.df[col].nunique() > _FALLBACK_CATEGORICAL_MAX_UNIQUE:
                self.numerical_cols.append(col)
            else:
                self.categorical_cols.append(col)

    @classmethod
    def from_csv(
        cls,
        path: str,
        schema: Optional[Schema] = None,
        name: Optional[str] = None,
        **read_csv_kwargs,
    ) -> "TabularDataset":
        """Loads a CSV, applying a public schema if one is supplied.

        Args:
            path: Path to the CSV.
            schema: Public schema. If omitted, column kinds are inferred FROM THE DATA,
                which is not safe for a real release — see `Schema.infer_nonprivate`.
            name: Dataset name; defaults to the file stem.
            **read_csv_kwargs: Forwarded to `pandas.read_csv` (e.g. `na_values`, `sep`).
        """
        defaults = {"skipinitialspace": True}
        defaults.update(read_csv_kwargs)
        # pandas-stubs enumerates read_csv's overloads explicitly and none of them accepts a
        # `**dict[str, bool]` splat, though every key in it is a documented keyword.
        df = pd.read_csv(path, **defaults)  # type: ignore[call-overload]
        # A column with declared missing_codes keeps its empty cells (they are flagged missing),
        # so only the other columns decide whether a row is complete.
        df = df.dropna(axis=0, how="any", subset=complete_row_subset(df, schema)).reset_index(
            drop=True
        )

        if name is None:
            base = str(path).replace("\\", "/").rsplit("/", 1)[-1]
            name = base.rsplit(".", 1)[0]

        return cls(df=df, name=name, schema=schema)

    @classmethod
    def create_synthetic_toy(cls, num_rows: int = 100, seed: int = 42) -> "TabularDataset":
        """Creates a toy dataset (age, income, category).

        NOTE: the three columns are drawn INDEPENDENTLY, so there is no joint structure for a
        synthesiser to preserve or destroy. Utility measured on this table is close to
        meaningless — it exists for unit tests, not for experiments.
        """
        # The global reseed is kept (callers may rely on the state it leaves), under the global
        # RNG lock so it never lands inside another thread's seeded sampling (D-RNG).
        with global_rng_lock():
            np.random.seed(seed)
        rng = np.random.default_rng(seed)
        df = pd.DataFrame(
            {
                "age": rng.integers(18, 70, size=num_rows),
                "income": rng.normal(50000, 15000, size=num_rows),
                "category": rng.choice(["A", "B", "C"], size=num_rows),
            }
        )
        schema = Schema(
            columns=[
                ColumnSpec("age", NUMERICAL, lower=18.0, upper=70.0),
                ColumnSpec("income", NUMERICAL, lower=0.0, upper=150000.0),
                ColumnSpec("category", CATEGORICAL, categories=["A", "B", "C"]),
            ]
        )
        return cls(df=df, name="toy_dataset", schema=schema)

    # ------------------------------------------------------------------ properties

    @property
    def num_rows(self) -> int:
        return len(self.df)

    @property
    def num_cols(self) -> int:
        return len(self.df.columns)

    @property
    def columns(self) -> List[str]:
        return list(self.df.columns)

    def bounds(self, col: str):
        """Public (lower, upper) for a numeric column, or None if no schema declares it."""
        if self.schema is None:
            return None
        spec = self.schema[col]
        return (spec.lower, spec.upper) if spec.kind == NUMERICAL else None
