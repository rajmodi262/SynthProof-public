"""W31 analysis (docs/prereg/W31_published_release.md): the release-only bound on a published dataset.

One-person values S come from a record-level source (--source) or an official exact-count table
(--counts, columns value,count; route (b)). Writes S, m, the bound and file hashes, never values.
    .venv311/Scripts/python.exe scripts/analyse_w31.py --column C --source src.csv \
        --release rel.csv [--release rel2.csv ...] --out results/w31/<name>.json
    .venv311/Scripts/python.exe scripts/analyse_w31.py --self-check
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from plantedbench.release_bound import certify  # noqa: E402


def one_person(values: pd.Series) -> set:
    counts = values.astype(str).value_counts()
    return set(counts.index[counts == 1])


def one_person_from_counts(table: pd.DataFrame) -> set:
    # only exact published counts of 1; rounded/suppressed/noised tables are refused upstream (prereg)
    return set(table.loc[pd.to_numeric(table["count"]) == 1, "value"].astype(str))


def bound(s_values: set, releases: list, alpha: float = 0.05) -> dict:
    if not s_values:
        return dict(S=0, note="no one-person values: bound not computed")
    ms = [len(s_values & set(r.astype(str))) for r in releases]
    return dict(S=len(s_values), m=ms, **certify([(m, len(s_values)) for m in ms], alpha))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _self_check() -> None:
    src = pd.Series(["a", "a", "b", "c", "d"])  # b, c, d are one-person values
    assert one_person(src) == {"b", "c", "d"}
    assert one_person_from_counts(pd.DataFrame({"value": ["x", "y"], "count": [1, 7]})) == {"x"}
    out = bound({"b", "c", "d"}, [pd.Series(["a", "b"])])
    assert out["m"] == [1] and abs(out["markov"] - 0.025 / 3) < 1e-12
    assert bound(set(), [src])["S"] == 0
    print("self-check ok")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--column")
    p.add_argument("--source", type=Path)
    p.add_argument("--counts", type=Path)
    p.add_argument("--release", type=Path, action="append", default=[])
    p.add_argument("--out", type=Path)
    p.add_argument("--self-check", action="store_true")
    a = p.parse_args()
    _self_check()
    if a.self_check:
        return
    if not (a.column and a.release and a.out) or (a.source is None) == (a.counts is None):
        sys.exit("need --column, --release, --out and exactly one of --source / --counts")
    read = lambda f: pd.read_csv(f, dtype=str, keep_default_na=False)  # noqa: E731
    s_values = (one_person(read(a.source)[a.column]) if a.source
                else one_person_from_counts(read(a.counts)))
    out = dict(prereg="docs/prereg/W31_published_release.md", column=a.column,
               route="a" if a.source else "b",
               files={str(f): sha(f) for f in [a.source or a.counts, *a.release]},
               **bound(s_values, [read(f)[a.column] for f in a.release]))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in out if k != "files"}))


if __name__ == "__main__":
    main()
