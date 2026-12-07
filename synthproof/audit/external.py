"""Channel checks on a synthetic release someone else made (tracker E05, U03).

Moved here from `scripts/run_crc_channel_audit.py` (W14e) without a change in behaviour, so that the
same measurement serves two callers:

  * the preregistered audit of the NIST CRC archive, which knows each column's public range from
    the archive's data dictionary and has two other states' tables as a chance control;
  * `POST /api/audit/external`, which audits one arbitrary release against one source table the
    caller holds, and has neither.

WHAT IT MEASURES, AND ON WHAT. Every check compares the release with the private table it was made
from (the "source"):

  C2  row count:     does the release have exactly the source's number of rows?
  C3  extremes:      does the release's minimum or maximum of a column equal the source's? An
                     extreme held by at most RARE people that reappears points at those people.
  C3  value sets:    is (almost) every distinct released value one the source holds, and how many
                     values held by exactly one person does the release repeat?

WHAT IT CANNOT SAY. A match is evidence of copying, not proof: a common value can be matched by
chance, and a natural bound (an age of 0) is reproduced by any sound release. The CRC audit had a
public range to tell an informative extreme from a natural bound and other states' tables to
estimate chance; an arbitrary upload has neither, so `audit_external` says so in every report and
never turns "not detected" into "not there".

NOTHING HERE KEEPS STATE. There is no cache and no module-level table: the source the API passes in
is dropped when the call returns. Results carry counts, shares, booleans and column names, never a
value from the source.
"""

from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple

import numpy as np
import pandas as pd

RARE = 5  # an extreme held by at most this many people is "rare"
TOL = 1e-9
COPY_SHARE = 0.999  # "copies the private value set": at least this share of released values
# A value-set comparison means something only when both sides have this many distinct values; a
# release with a handful of values in the source's set says little about copying.
VALUE_SET_MIN_DISTINCT = 20
# A column is compared as numbers when at least this share of its non-empty cells parse as one.
NUMERIC_SHARE = 0.5

# Copied records (added after W14h, whose value-set checks passed verbatim subsamples). A record
# comparison means something only when most source rows are unique on the compared columns:
# otherwise every release matches by chance. With that, a release that repeats this share of the
# source's unique rows is reported as copying records.
RECORD_UNIQUE_SHARE = 0.5
RECORD_COPY_SHARE = 0.10
RECORD_NOTE = (
    "Exact row matches on the columns both tables have. Informative only when at least half of "
    "the source rows are unique on those columns; otherwise a match says nothing and no verdict "
    "is given. There is no chance control: a sound generator can reproduce a unique real row by "
    "coincidence, so a high share is evidence of copied records, not proof."
)
METHOD = (
    "Channel checks from the W14e CRC audit (synthproof/audit/external.py): exact row count (C2), "
    "source extremes reproduced (C3) and per-column value-set copying with private singletons "
    "(C3, post hoc in W14e), plus the release-boundary audit (RB1-RB15) and channel report of a "
    "SynthProof Privacy Data Sheet."
)
CHANCE_CONTROL_NOTE = (
    "No chance control is available for an arbitrary upload: there is no comparable table to "
    "estimate how often a sound release would match a source value by chance. A reproduced "
    "extreme or value set is evidence of copying, not proof."
)
PUBLIC_RANGE_NOTE = (
    "No public range is available: every extreme of the source was checked, including natural "
    "bounds (an age of 0, say) that a sound release reproduces too. Only rare extremes, held by "
    "a few people, point at someone."
)


def public_range(entry: Mapping[str, Any]) -> Tuple[float, float]:
    """The dictionary's min/max, widened by any numeric code it lists (NOC 0, POVPIP 501, ...)."""
    vals = entry["values"]
    lo, hi = float(vals["min"]), float(vals["max"])
    for k in vals:
        try:
            x = float(k)
        except ValueError:
            continue
        lo, hi = min(lo, x), max(hi, x)
    return lo, hi


def numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").dropna()


def informative_extremes(
    table: pd.DataFrame,
    dictionary: Optional[Mapping[str, Any]],
    columns: Iterable[str],
) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """(column, side) -> private extreme, with its holders.

    With a data dictionary, only an extreme that differs from the column's public bound is kept
    (one at the bound says nothing). With `dictionary` None there is no public bound, so every
    extreme of a column with numbers in it is kept, with `public_bound` None.
    """
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for c in columns:
        if c not in table:
            continue
        s = numeric(table[c])
        if dictionary is None:
            if s.empty:
                continue
            for side, value in (("min", s.min()), ("max", s.max())):
                out[(c, side)] = {
                    "value": float(value),
                    "public_bound": None,
                    "holders": int((s - value).abs().le(TOL).sum()),
                }
            continue
        lo, hi = public_range(dictionary[c])
        for side, value, bound in (("min", s.min(), lo), ("max", s.max(), hi)):
            if abs(value - bound) > TOL:
                out[(c, side)] = {
                    "value": float(value),
                    "public_bound": bound,
                    "holders": int((s - value).abs().le(TOL).sum()),
                }
    return out


def matches(release: pd.DataFrame, extremes, skip=None) -> List[Dict[str, Any]]:
    """The extremes the release reproduces exactly (within TOL), skipping `skip`'s equal values."""
    hits = []
    for (c, side), e in extremes.items():
        if c not in release:
            continue
        s = numeric(release[c])
        if s.empty:
            continue
        got = float(s.min() if side == "min" else s.max())
        if (
            skip is not None
            and (c, side) in skip
            and abs(skip[(c, side)]["value"] - e["value"]) <= TOL
        ):
            continue
        if abs(got - e["value"]) <= TOL:
            hits.append({"column": c, "side": side, "value": e["value"], "holders": e["holders"]})
    return hits


def is_rare(hits) -> bool:
    return any(h["holders"] <= RARE for h in hits)


def singletons(values: pd.Series) -> Set[Any]:
    """The values held by exactly one row."""
    counts = values.value_counts()
    return set(counts[counts == 1].index.tolist())


def value_set_stats(
    released: Set[Any], own: Set[Any], singles: Set[Any], other: Optional[Set[Any]] = None
) -> Dict[str, Any]:
    """How much of a released value set is the private one (`released` must not be empty).

    `other` is the chance control's value set (values only other tables hold); without one the
    result has no `share_only_in_other_states`.
    """
    out: Dict[str, Any] = {
        "distinct_released": len(released),
        "share_in_private_set": len(released & own) / len(released),
    }
    if other is not None:
        out["share_only_in_other_states"] = len(released & other) / len(released)
    out["private_singletons_released"] = len(released & singles)
    out["private_singletons"] = len(singles)
    return out


def copies_private_value_set(stats: Mapping[str, Any]) -> bool:
    """At least COPY_SHARE of released values are private ones, and none only other tables hold."""
    return (
        stats["share_in_private_set"] >= COPY_SHARE
        and stats.get("share_only_in_other_states", 0.0) == 0.0
    )


# --------------------------------------------------------------------------- one arbitrary release


def _is_boolean_column(s: pd.Series) -> bool:
    """True/False cells: a bool column, or (with gaps) an object column holding only bools."""
    if pd.api.types.is_bool_dtype(s):
        return True
    if s.dtype != object:
        return False
    present = s.dropna()
    return len(present) > 0 and all(isinstance(v, (bool, np.bool_)) for v in present)


def _is_numeric_column(s: pd.Series) -> bool:
    """Compared as numbers? Never a True/False column (F3 review): pd.to_numeric leaves bools
    alone, so one passed as numeric and `(s - value)` on a bool Series raised TypeError, which
    refused the whole audit. Yes/no answers are categories, compared as a value set."""
    if _is_boolean_column(s):
        return False
    present = int(s.notna().sum())
    return present > 0 and len(numeric(s)) >= NUMERIC_SHARE * present


def _values(s: pd.Series, as_numbers: bool) -> pd.Series:
    return numeric(s) if as_numbers else s.dropna().astype(str)


def _row_keys(df: pd.DataFrame, columns: List[str], numeric_cols: Set[str]) -> pd.Series:
    """One hash per row over `columns`, numbers compared as numbers and everything else as text."""
    parts: Dict[str, Any] = {}
    for c in columns:
        s = df[c]
        if c in numeric_cols:
            parts[c] = pd.to_numeric(s, errors="coerce").astype(float).round(9)
        else:
            parts[c] = s.astype(str).where(s.notna(), "\x00missing")
    return pd.util.hash_pandas_object(pd.DataFrame(parts), index=False)


def record_copies(
    release_df: pd.DataFrame, source_df: pd.DataFrame, common: List[str], numeric_cols: Set[str]
) -> Dict[str, Any]:
    """Exact row matches between release and source on their common columns. Counts only."""
    out: Dict[str, Any] = {
        "columns_compared": len(common),
        "informative": False,
        "unique_source_rows": 0,
        "unique_source_share": 0.0,
        "release_rows_matching_source": 0,
        "release_match_share": 0.0,
        "unique_source_rows_reproduced": 0,
        "unique_reproduced_share": 0.0,
        "copies_records": False,
        "unique_share_needed": RECORD_UNIQUE_SHARE,
        "copy_share_flagged": RECORD_COPY_SHARE,
        "note": RECORD_NOTE,
    }
    if not common or not len(source_df) or not len(release_df):
        return out
    src = _row_keys(source_df, common, numeric_cols)
    rel = _row_keys(release_df, common, numeric_cols)
    counts = src.value_counts()
    unique = set(counts[counts == 1].index.tolist())
    released = set(rel.tolist())
    reproduced = len(unique & released)
    matching = int(rel.isin(set(counts.index.tolist())).sum())
    out.update(
        unique_source_rows=len(unique),
        unique_source_share=len(unique) / len(src),
        release_rows_matching_source=matching,
        release_match_share=matching / len(rel),
        unique_source_rows_reproduced=reproduced,
        unique_reproduced_share=reproduced / len(unique) if unique else 0.0,
    )
    out["informative"] = out["unique_source_share"] >= RECORD_UNIQUE_SHARE
    out["copies_records"] = bool(
        out["informative"] and out["unique_reproduced_share"] >= RECORD_COPY_SHARE
    )
    return out


def audit_external(release_df: pd.DataFrame, source_df: Optional[pd.DataFrame] = None) -> dict:
    """The release's shape and, with its source table, the CRC-style channel checks.

    Returns `{"release": {...}, "source": None | {...}}`. Nothing in it is a value from either
    table: extremes are reported as (column, side, rare), value sets as counts and shares.
    """
    release_cols = [str(c) for c in release_df.columns]
    out: Dict[str, Any] = {
        "release": {"rows": int(len(release_df)), "columns": release_cols},
        "source": None,
    }
    if source_df is None:
        return out

    source_cols = [str(c) for c in source_df.columns]
    release_df = release_df.set_axis(release_cols, axis=1)
    source_df = source_df.set_axis(source_cols, axis=1)
    in_source = set(source_cols)
    in_release = set(release_cols)
    common = [c for c in source_cols if c in in_release]
    numeric_cols = {c for c in common if _is_numeric_column(source_df[c])}

    extremes = informative_extremes(source_df, None, [c for c in common if c in numeric_cols])
    hits = matches(release_df, extremes)

    value_sets = []
    for c in common:
        as_numbers = c in numeric_cols
        src = _values(source_df[c], as_numbers)
        released = set(_values(release_df[c], as_numbers).tolist())
        if not released:
            continue
        own = set(src.tolist())
        stats = value_set_stats(released, own, singletons(src))
        informative = min(len(own), len(released)) >= VALUE_SET_MIN_DISTINCT
        value_sets.append(
            {
                "column": c,
                "informative": informative,
                "distinct_released": stats["distinct_released"],
                "share_in_private_set": stats["share_in_private_set"],
                "copies_private_value_set": informative and copies_private_value_set(stats),
                "private_singletons_released": stats["private_singletons_released"],
                "private_singletons": stats["private_singletons"],
            }
        )

    reproduced = [
        {"column": h["column"], "side": h["side"], "rare": h["holders"] <= RARE} for h in hits
    ]
    out["source"] = {
        "source_rows": int(len(source_df)),
        "release_rows": int(len(release_df)),
        "row_count_exact": int(len(source_df)) == int(len(release_df)),
        "common_columns": common,
        "release_only_columns": [c for c in release_cols if c not in in_source],
        # A count only: a source exported without a header row has its first private record read
        # as the column names, so a source-only "name" may be a value (T26). A name in
        # common_columns also appears in the public release header, so it is not one of these.
        "source_only_columns_count": sum(1 for c in source_cols if c not in in_release),
        "extremes_checked": len(extremes),
        "extremes_reproduced": reproduced,
        "rare_extremes_reproduced": sum(1 for r in reproduced if r["rare"]),
        "rare_threshold": RARE,
        "value_sets": value_sets,
        "records": record_copies(release_df, source_df, common, numeric_cols),
        "chance_control_available": False,
        "chance_control_note": CHANCE_CONTROL_NOTE,
        "public_range_available": False,
        "public_range_note": PUBLIC_RANGE_NOTE,
    }
    return out
