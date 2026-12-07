"""Public schema declarations for tabular datasets.

Differential privacy needs a *public* domain. If the clipping bounds or the category domain
are derived from the sensitive data itself, they leak — and any sensitivity claimed on top of
them is unjustified. This module makes that boundary explicit:

  * A `Schema` is **public metadata** supplied by the data holder. Column names, coarse types,
    and numeric bounds are assumed to be publishable facts about the domain (an age lies in
    [0, 120]; an income in [0, 1e7]). Nothing here is measured from the data.
  * `Schema.infer_nonprivate()` exists for convenience, and its name is deliberately loud: it
    reads the sensitive table and therefore **must not** be used for a real release. It is
    fine for tests and for exploring a dataset you already own.

Declared bounds are what make the profiler's sensitivity defensible: clipping a column to a
public [lower, upper] gives a mean sensitivity of (upper - lower) / n rather than the unbounded
sensitivity of an unclipped column. See brutal_project_audit.md, finding F5.

HOW A COLUMN'S DOMAIN IS OBTAINED (`ColumnSpec.domain`). A schema says, per column:

  * ``"declared"`` (the default): the bounds and the category list are public facts, released
    whole and free.
  * ``"dp-estimate"``: the domain is ESTIMATED UNDER DP and charged to the budget. A categorical
    column then carries no category list (a thresholded noisy histogram picks the levels); a
    numerical column keeps `lower`/`upper` as the PUBLIC OUTER range that a noisy histogram over
    a public grid searches inside (`DPDomainProfiler._profile_numeric_grid`).

`missing_codes` declares public codebook tokens ("N", "NA") that mean "no value" in a numerical
column. Each such column gains a public indicator column ``<col>__missing`` with the fixed levels
"0"/"1" (`Schema.with_missing_indicators`), so a code is neither imputed silently nor turned into
a category list read from the data (`synthproof.data.text_codes`).

`release_domain_source` turns a schema into the single `domain_source` the Privacy Data Sheet
signs and the boundary checker reads (RB6).
"""

import json
import math
import numbers
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

NUMERICAL = "numerical"
CATEGORICAL = "categorical"

# How a column's domain is obtained. See the module docstring.
DOMAIN_DECLARED = "declared"
DOMAIN_DP = "dp-estimate"
DOMAINS = (DOMAIN_DECLARED, DOMAIN_DP)
# Suffix of the public indicator column derived from a numerical column's `missing_codes`.
MISSING_SUFFIX = "__missing"
MISSING_LEVELS = ("0", "1")
MAX_MISSING_CODE_LEN = 32
# The keys a column declaration may carry. Anything else is refused by name.
COLUMN_KEYS = ("name", "kind", "lower", "upper", "categories", "domain", "missing_codes")

# `domain_source` values a release built from a schema can sign (sheet.py has the vocabulary).
SOURCE_DECLARED = "declared"
SOURCE_DP = "dp-estimated"
SOURCE_INFERRED = "inferred-nonprivate"


def _is_bound(value: Any) -> bool:
    """A real, finite number. A bool is not one (True < 2 is legal Python, not a bound), and
    neither is a string: '1' < '9' compares as text, then pandas clip raises a TypeError."""
    if isinstance(value, bool) or not isinstance(value, numbers.Real):
        return False
    return math.isfinite(float(value))


def _is_category(value: Any) -> bool:
    """A scalar a category level can be written as: str, bool, int or a finite float."""
    if isinstance(value, (str, bool)):
        return True
    return isinstance(value, numbers.Real) and math.isfinite(float(value))


def _is_number(token: str) -> bool:
    try:
        float(token)
    except (TypeError, ValueError):
        return False
    return True


@dataclass(frozen=True)
class ColumnSpec:
    """Public declaration for one column."""

    name: str
    kind: str  # NUMERICAL or CATEGORICAL
    lower: Optional[float] = None  # public clip bound (numerical); the OUTER range if dp-estimate
    upper: Optional[float] = None  # public clip bound (numerical); the OUTER range if dp-estimate
    categories: Optional[List[Any]] = None  # public domain (categorical), if known
    # "declared" (public, free) or "dp-estimate" (estimated under DP, charged). See module doc.
    domain: str = DOMAIN_DECLARED
    # Public codebook tokens meaning "no value" in a numerical column, e.g. ["N"].
    missing_codes: Optional[List[str]] = None

    def __post_init__(self):
        if self.kind not in (NUMERICAL, CATEGORICAL):
            raise ValueError(
                f"Column {self.name!r}: kind must be {NUMERICAL!r} or {CATEGORICAL!r}, "
                f"got {self.kind!r}"
            )
        if self.domain not in DOMAINS:
            raise ValueError(
                f"Column {self.name!r}: domain must be one of {list(DOMAINS)}, "
                f"got {self.domain!r}"
            )
        if self.kind == NUMERICAL:
            if self.lower is None or self.upper is None:
                raise ValueError(
                    f"Column {self.name!r}: numerical columns require public `lower` and "
                    "`upper` bounds. Deriving them from the data would leak, and the "
                    "sensitivity claimed on top of them would be unjustified. (With domain "
                    f"{DOMAIN_DP!r} they are the public OUTER range the DP estimate searches.)"
                )
            bad = [b for b in (self.lower, self.upper) if not _is_bound(b)]
            if bad:
                # NaN passed `lower >= upper` (every comparison with NaN is False), was signed
                # 'declared', and pandas clip ignored it, so the column was never clipped.
                raise ValueError(
                    f"Column {self.name!r}: lower and upper must be finite real numbers, got "
                    f"{self.lower!r} and {self.upper!r}."
                )
            if self.lower >= self.upper:
                raise ValueError(
                    f"Column {self.name!r}: lower ({self.lower}) must be < upper ({self.upper})"
                )
        if self.kind == CATEGORICAL and self.domain == DOMAIN_DP and self.categories is not None:
            raise ValueError(
                f"Column {self.name!r}: a categorical column with domain {DOMAIN_DP!r} must not "
                "list categories -- the levels are what the DP histogram estimates. Either "
                "declare the categories (domain 'declared') or remove them."
            )
        if self.missing_codes is not None:
            self._check_missing_codes()

    def _check_missing_codes(self) -> None:
        codes = self.missing_codes
        if self.kind != NUMERICAL:
            raise ValueError(
                f"Column {self.name!r}: missing_codes applies to numerical columns only; a "
                "categorical column can declare the code as one of its categories."
            )
        if not isinstance(codes, list) or not codes:
            raise ValueError(
                f"Column {self.name!r}: missing_codes must be a non-empty list of strings."
            )
        for code in codes:
            if not isinstance(code, str) or not code.strip():
                raise ValueError(
                    f"Column {self.name!r}: every missing code must be a non-empty string, "
                    f"got {code!r}."
                )
            if len(code) > MAX_MISSING_CODE_LEN:
                raise ValueError(
                    f"Column {self.name!r}: a missing code is longer than "
                    f"{MAX_MISSING_CODE_LEN} characters; a codebook token is short."
                )
            if _is_number(code):
                raise ValueError(
                    f"Column {self.name!r}: missing code {code!r} is a number, so it is a value "
                    "inside the column's domain rather than a text code. Recode it upstream, or "
                    "declare bounds that exclude it."
                )

    @property
    def missing_column(self) -> Optional[str]:
        """Name of the derived public indicator column, or None without missing codes."""
        return f"{self.name}{MISSING_SUFFIX}" if self.missing_codes else None

    @property
    def width(self) -> float:
        """Public range width — the basis for a defensible sensitivity."""
        if self.kind != NUMERICAL:
            raise ValueError(f"Column {self.name!r} is categorical and has no width.")
        # Not a typing formality. `width` is the basis for a sensitivity, and a sensitivity
        # computed from a missing bound would be silently wrong -- it would produce a real
        # epsilon on a column whose range was never declared. Refuse instead.
        if self.lower is None or self.upper is None:
            raise ValueError(
                f"Column {self.name!r} is numerical but has no declared bounds, so it has "
                f"no defensible sensitivity. Declare lower and upper in the schema."
            )
        return float(self.upper - self.lower)


@dataclass
class Schema:
    """A public description of a tabular domain."""

    columns: List[ColumnSpec] = field(default_factory=list)

    def __post_init__(self):
        seen = set()
        for c in self.columns:
            if c.name in seen:
                raise ValueError(f"Duplicate column in schema: {c.name!r}")
            seen.add(c.name)

    # ------------------------------------------------------------------ accessors

    def __len__(self) -> int:
        return len(self.columns)

    def __getitem__(self, name: str) -> ColumnSpec:
        for c in self.columns:
            if c.name == name:
                return c
        raise KeyError(f"No column {name!r} in schema")

    @property
    def names(self) -> List[str]:
        return [c.name for c in self.columns]

    @property
    def numerical(self) -> List[str]:
        return [c.name for c in self.columns if c.kind == NUMERICAL]

    @property
    def categorical(self) -> List[str]:
        return [c.name for c in self.columns if c.kind == CATEGORICAL]

    @property
    def dp_columns(self) -> List[str]:
        """Columns whose domain is estimated under DP (`domain: dp-estimate`)."""
        return [c.name for c in self.columns if c.domain == DOMAIN_DP]

    @property
    def has_missing_codes(self) -> bool:
        return any(c.missing_codes for c in self.columns)

    def with_missing_indicators(self) -> "Schema":
        """This schema plus a public '<col>__missing' indicator after each coded column.

        The indicator's levels ("0", "1") are fixed, so the derived column is declared, never
        read from the data. Idempotent: an indicator already in the schema is not added twice.
        """
        names = set(self.names)
        out: List[ColumnSpec] = []
        for c in self.columns:
            out.append(c)
            ind = c.missing_column
            if ind is not None and ind not in names:
                out.append(ColumnSpec(ind, CATEGORICAL, categories=list(MISSING_LEVELS)))
        return Schema(columns=out)

    # ------------------------------------------------------------------ io

    def to_dict(self) -> Dict[str, Any]:
        out = []
        for c in self.columns:
            d: Dict[str, Any] = {"name": c.name, "kind": c.kind}
            if c.kind == NUMERICAL:
                d["lower"], d["upper"] = c.lower, c.upper
            elif c.categories is not None:
                d["categories"] = list(c.categories)
            # Emitted only when not the default, so every existing schema round-trips unchanged.
            if c.domain != DOMAIN_DECLARED:
                d["domain"] = c.domain
            if c.missing_codes is not None:
                d["missing_codes"] = list(c.missing_codes)
            out.append(d)
        return {"columns": out}

    def to_json(self, path: Optional[str] = None) -> str:
        text = json.dumps(self.to_dict(), indent=2)
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        return text

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Schema":
        """Builds a schema from its wire shape, refusing what it does not recognise.

        `ColumnSpec(**c)` alone raised a bare TypeError on an unknown key and accepted a
        non-object column; both now raise ValueError naming what is allowed.
        """
        if not isinstance(data, dict) or not isinstance(data.get("columns"), list):
            raise ValueError('A schema is an object {"columns": [ ... ]}.')
        if not data["columns"]:
            # A 0-column schema registered as a 'declared' dataset that no release can use.
            raise ValueError("A schema must declare at least one column.")
        specs = []
        for i, c in enumerate(data["columns"]):
            if not isinstance(c, dict):
                raise ValueError(f"Column {i} must be an object, got {type(c).__name__}.")
            unknown = sorted(set(c) - set(COLUMN_KEYS))
            if unknown:
                raise ValueError(
                    f"Column {c.get('name', i)!r}: unknown key(s) {unknown}. "
                    f"Allowed keys: {list(COLUMN_KEYS)}."
                )
            if "name" not in c or "kind" not in c:
                raise ValueError(f"Column {i}: 'name' and 'kind' are required.")
            if c.get("categories") is not None and not isinstance(c["categories"], list):
                raise ValueError(f"Column {c['name']!r}: categories must be a list.")
            bad = [v for v in c.get("categories") or [] if not _is_category(v)]
            if bad:
                # A dict, list or null category became the level "{'a': 1}" or "None" through
                # str(), which no real value matches, so every row went to __OTHER__.
                raise ValueError(
                    f"Column {c['name']!r}: every category must be a string, number or boolean; "
                    f"got {bad[0]!r}."
                )
            specs.append(ColumnSpec(**c))
        return cls(columns=specs)

    @classmethod
    def from_json(cls, path: str) -> "Schema":
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    # ------------------------------------------------------------------ inference

    @classmethod
    def infer_nonprivate(cls, df: pd.DataFrame, max_categories: int = 20) -> "Schema":
        """Infers a schema BY READING THE DATA. Not safe for a real release.

        Every bound this produces is a function of the sensitive table, so publishing a
        dataset profiled against such a schema leaks the true min and max of every numeric
        column. Use it for tests and exploration; supply a real `Schema` for a release.

        The loud name is the point — a reviewer scanning the pipeline should be able to see
        immediately whether any non-private path was taken.

        A numeric column holding a text code ("N" among incomes) has object dtype, so it becomes
        a CATEGORICAL column listing every private value, singletons included.
        `synthproof.data.text_codes.detect_text_codes` reports that case; this function
        deliberately keeps its behaviour, because the leak it produces is the one RB6 flags.
        """
        specs: List[ColumnSpec] = []
        for col in df.columns:
            series = df[col]
            if pd.api.types.is_numeric_dtype(series) and series.nunique() > max_categories:
                lo, hi = float(series.min()), float(series.max())
                if lo >= hi:
                    hi = lo + 1.0
                specs.append(ColumnSpec(name=col, kind=NUMERICAL, lower=lo, upper=hi))
            else:
                specs.append(
                    ColumnSpec(
                        name=col, kind=CATEGORICAL, categories=sorted(map(str, series.unique()))
                    )
                )
        return cls(columns=specs)


def release_domain_source(schema: Optional[Schema], inferred: bool) -> str:
    """The one `domain_source` a release built on `schema` signs.

    inferred (or no schema) -> 'inferred-nonprivate': the domain was read from the table, which
    RB6 flags as a leak. Otherwise any column whose domain is estimated under DP ->
    'dp-estimated', which RB6 accepts only alongside a signed domain charge in mechanism_events.
    Otherwise 'declared'.
    """
    if inferred or schema is None:
        return SOURCE_INFERRED
    if schema.dp_columns:
        return SOURCE_DP
    return SOURCE_DECLARED
