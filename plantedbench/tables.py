"""Planted table pairs: two tables that differ only in values a generator cannot know.

A pair (A, B) shares every bulk value. Each table additionally holds PLANTED values held by one
row each: one-person income amounts, one-person city names, and a private minimum and maximum of
`score`. A's planted values appear in no row of B and B's in no row of A, so each table's planted
set is the other's DECOY: a release made from A can contain B's planted values only by
coincidence, which gives every measurement its own negative control.

The data is made up. `TableSpec()` with its defaults reproduces, byte for byte, the tables
committed in data/planted/ (experiment W14g).
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

COMMON_CITIES = ["Avon", "Brook", "Calder", "Dale", "Elm", "Ford", "Glen", "Hale"]
MISSING_CODE = "N"


@dataclass(frozen=True)
class TableSpec:
    """Shape of a planted pair. The defaults are the W14g tables."""

    seed: int = 20261111
    rows: int = 2000
    amounts: int = 20  # one-person income amounts planted per table
    names: int = 10  # one-person city names planted per table
    common_amounts: int = 150  # size of the pool of bulk income amounts
    missing_share: float = 0.05  # rows whose income is the text code N

    @property
    def planted_rows(self) -> int:
        return self.amounts + 2 + self.names

    def __post_init__(self):
        if min(self.amounts, self.names) < 1:
            raise ValueError("a pair needs at least one planted amount and one planted name")
        need = 2 * self.planted_rows + int(self.rows * self.missing_share)
        if self.rows < max(need, 2 * self.common_amounts):
            raise ValueError(f"{self.rows} rows cannot hold this pair (needs at least {need})")


DEFAULT_SPEC = TableSpec()


def public_domain(spec: TableSpec) -> dict:
    """What a careful data holder could declare without looking at the data."""
    return {
        "age": [18, 90],
        "sex": ["F", "M"],
        "income": {"range": [0, 200000], "missing_code": MISSING_CODE},
        "score": [0, 1000],
        "city": COMMON_CITIES + [f"Zeta{i:02d}" for i in range(2 * spec.names)],
    }


def build_pair(spec: TableSpec = DEFAULT_SPEC) -> Tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Tables A and B and their manifest (planted values, public domain, spec)."""
    rng = np.random.default_rng(spec.seed)
    n = spec.rows
    pool = np.sort(
        rng.choice(np.arange(5000, 150001, 100), size=spec.common_amounts, replace=False)
    )
    # Every common amount at least twice, so no bulk amount is held by one person.
    income = np.concatenate([np.repeat(pool, 2), rng.choice(pool, size=n - 2 * len(pool))])
    rng.shuffle(income)
    base = pd.DataFrame(
        {
            "age": rng.integers(18, 91, size=n),
            "sex": rng.choice(["F", "M"], size=n),
            "income": income.astype(int).astype(str),
            "score": np.round(rng.uniform(100.0, 900.0, size=n), 3),
            "city": rng.choice(COMMON_CITIES, size=n),
        }
    )
    base["score"] = base["score"].clip(100.001, 899.999)

    # Planted values: amounts that are not multiples of 100, extremes outside the bulk, new names.
    draw = rng.choice(np.arange(5001, 150000), size=max(200, 10 * spec.amounts), replace=False)
    amounts = [int(a) for a in draw if a % 100 != 0][: 2 * spec.amounts]
    if len(amounts) < 2 * spec.amounts:
        raise ValueError("could not draw enough planted amounts; lower `amounts`")
    lows = np.round(rng.uniform(5.0, 95.0, size=2), 3)
    highs = np.round(rng.uniform(905.0, 995.0, size=2), 3)
    names = [f"Zeta{i:02d}" for i in range(2 * spec.names)]
    planted = {
        key: {
            "income": amounts[i * spec.amounts : (i + 1) * spec.amounts],
            "score_min": float(lows[i]),
            "score_max": float(highs[i]),
            "city": names[i * spec.names : (i + 1) * spec.names],
        }
        for i, key in enumerate(("A", "B"))
    }

    # Disjoint rows carry A's and B's planted values; the text code goes on other rows, the same
    # rows in both tables.
    k = spec.planted_rows
    order = rng.permutation(n)
    rows = {"A": order[:k], "B": order[k : 2 * k]}
    missing = order[2 * k : 2 * k + int(n * spec.missing_share)]
    tables: Dict[str, pd.DataFrame] = {}
    for key in ("A", "B"):
        t = base.copy()
        t.loc[missing, "income"] = MISSING_CODE
        r = rows[key]
        t.loc[r[: spec.amounts], "income"] = [str(v) for v in planted[key]["income"]]
        t.loc[r[spec.amounts], "score"] = planted[key]["score_min"]
        t.loc[r[spec.amounts + 1], "score"] = planted[key]["score_max"]
        t.loc[r[spec.amounts + 2 : k], "city"] = planted[key]["city"]
        tables[key] = t
    check_pair(tables["A"], tables["B"], planted)
    manifest = {
        "seed": spec.seed,
        "rows": n,
        "planted": planted,
        "public_domain": public_domain(spec),
    }
    if spec != DEFAULT_SPEC:
        manifest["spec"] = asdict(spec)
    return tables["A"], tables["B"], manifest


def check_pair(a: pd.DataFrame, b: pd.DataFrame, planted: dict) -> None:
    """Raises unless each table holds its planted values once and none of the other's."""
    for t, own, decoy in ((a, planted["A"], planted["B"]), (b, planted["B"], planted["A"])):
        counts = t["income"].value_counts()
        if not all(counts.get(str(v), 0) == 1 for v in own["income"]):
            raise ValueError("a planted amount is not held by exactly one row")
        if set(map(str, decoy["income"])) & set(t["income"]) or set(decoy["city"]) & set(t["city"]):
            raise ValueError("a decoy value appears in the table it is a decoy for")
        if t["score"].min() != own["score_min"] or t["score"].max() != own["score_max"]:
            raise ValueError("the planted extremes are not the table's extremes")
        if not all((t["city"] == name).sum() == 1 for name in own["city"]):
            raise ValueError("a planted name is not held by exactly one row")


def to_csv_bytes(table: pd.DataFrame) -> bytes:
    return table.to_csv(index=False, lineterminator="\n").encode("utf-8")


def write_pair(out_dir: Path, spec: TableSpec = DEFAULT_SPEC) -> dict:
    """Writes planted_A.csv, planted_B.csv and MANIFEST.json; returns the manifest."""
    a, b, manifest = build_pair(spec)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest["sha256"] = {}
    for name, table in (("planted_A.csv", a), ("planted_B.csv", b)):
        data = to_csv_bytes(table)
        (out_dir / name).write_bytes(data)
        manifest["sha256"][name] = hashlib.sha256(data).hexdigest()
    (out_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest
