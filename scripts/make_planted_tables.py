"""W14g: the two planted tables, A and B (docs/prereg/W14g_cross_library_defaults.md).

Both tables hold 2,000 rows of made-up data and are identical except for the planted values:
20 one-person income amounts, a private score minimum and maximum, and 10 one-person city names.
A's planted values appear in no row of B and B's in no row of A, so each is the other's decoy.

    python scripts/make_planted_tables.py

writes data/planted/planted_A.csv, planted_B.csv and MANIFEST.json (SHA-256 of both files, the
planted values and the public domain). The output is deterministic: running it again must
reproduce the committed files byte for byte.
"""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "planted"
SEED = 20261111
ROWS = 2000
COMMON_CITIES = ["Avon", "Brook", "Calder", "Dale", "Elm", "Ford", "Glen", "Hale"]
PUBLIC = {
    "age": [18, 90],
    "sex": ["F", "M"],
    "income": {"range": [0, 200000], "missing_code": "N"},
    "score": [0, 1000],
}


def build() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    rng = np.random.default_rng(SEED)
    pool = np.sort(rng.choice(np.arange(5000, 150001, 100), size=150, replace=False))
    # Every common amount at least twice, so no bulk amount is held by one person.
    income = np.concatenate([np.repeat(pool, 2), rng.choice(pool, size=ROWS - 2 * len(pool))])
    rng.shuffle(income)
    base = pd.DataFrame(
        {
            "age": rng.integers(18, 91, size=ROWS),
            "sex": rng.choice(["F", "M"], size=ROWS),
            "income": income.astype(int).astype(str),
            "score": np.round(rng.uniform(100.0, 900.0, size=ROWS), 3),
            "city": rng.choice(COMMON_CITIES, size=ROWS),
        }
    )
    base["score"] = base["score"].clip(100.001, 899.999)

    # Planted values: amounts that are not multiples of 100, extremes outside the bulk, new names.
    amounts = rng.choice(np.arange(5001, 150000), size=200, replace=False)
    amounts = [int(a) for a in amounts if a % 100 != 0][:40]
    lows = np.round(rng.uniform(5.0, 95.0, size=2), 3)
    highs = np.round(rng.uniform(905.0, 995.0, size=2), 3)
    names = [f"Zeta{i:02d}" for i in range(20)]
    planted = {
        "A": {
            "income": amounts[:20],
            "score_min": float(lows[0]),
            "score_max": float(highs[0]),
            "city": names[:10],
        },
        "B": {
            "income": amounts[20:],
            "score_min": float(lows[1]),
            "score_max": float(highs[1]),
            "city": names[10:],
        },
    }

    # 32 rows carry A's planted values and 32 other rows carry B's; the text code N goes on about
    # 5% of the remaining rows, the same rows in both tables.
    order = rng.permutation(ROWS)
    rows = {"A": order[:32], "B": order[32:64]}
    missing = order[64 : 64 + ROWS // 20]
    tables = {}
    for key in ("A", "B"):
        t = base.copy()
        t.loc[missing, "income"] = "N"
        r = rows[key]
        t.loc[r[:20], "income"] = [str(v) for v in planted[key]["income"]]
        t.loc[r[20], "score"] = planted[key]["score_min"]
        t.loc[r[21], "score"] = planted[key]["score_max"]
        t.loc[r[22:32], "city"] = planted[key]["city"]
        tables[key] = t
    for key, other in (("A", "B"), ("B", "A")):
        t = tables[key]
        own, decoy = planted[key], planted[other]
        counts = t["income"].value_counts()
        assert all(counts[str(v)] == 1 for v in own["income"])
        assert not set(map(str, decoy["income"])) & set(t["income"])
        assert not set(decoy["city"]) & set(t["city"])
        assert t["score"].min() == own["score_min"] and t["score"].max() == own["score_max"]
        assert all((t["city"] == n).sum() == 1 for n in own["city"])
    meta = {
        "seed": SEED,
        "rows": ROWS,
        "planted": planted,
        "public_domain": {**PUBLIC, "city": COMMON_CITIES + names},
    }
    return tables["A"], tables["B"], meta


def main() -> None:
    a, b, meta = build()
    OUT.mkdir(parents=True, exist_ok=True)
    meta["sha256"] = {}
    for name, table in (("planted_A.csv", a), ("planted_B.csv", b)):
        data = table.to_csv(index=False, lineterminator="\n").encode("utf-8")
        (OUT / name).write_bytes(data)
        meta["sha256"][name] = hashlib.sha256(data).hexdigest()
    (OUT / "MANIFEST.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(meta["sha256"], indent=1))


if __name__ == "__main__":
    main()
