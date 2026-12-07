"""W30 (docs/prereg/W30_scale.md): the W15 protocol at 20,000 rows and on the full tables.

Same code path as run_w15.py; only tables/sizes, release size (= input size), seeds, run counts,
records file and cell cap differ.
    .venv311/Scripts/python.exe scripts/run_w30.py --build          # project env, once
    <lib env> scripts/run_w30.py --pilot --cell sn_mst__texas_full  # 5 timing fits, no outcomes
    <lib env> scripts/run_w30.py --cell sn_mst__texas_full [--max-fits 8] [--mark-timeout]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402

SIZES = {"20k": 20000, "full": None}
SOURCES = ("texas", "diabetes")
TABLES = {f"{t}_{s}": w15.TABLES[t] for t in SOURCES for s in SIZES}
CONFIGS = {k: w15.CONFIGS[k] for k in ("sn_mst", "dpsynth_derived", "sn_mst_public", "ref_dphist")}
CELLS = ([f"{c}__{t}" for c in ("sn_mst", "dpsynth_derived") for t in TABLES]
         + ["sn_mst_public__texas_full", "ref_dphist__texas_full"])
BASE_SEED = 20263200
RECORDS = w15.ROOT / "results" / "w30" / "w30.jsonl"
PILOT = w15.ROOT / "results" / "w30" / "pilot" / "w30_pilot.jsonl"  # own lock folder: never marks a scored cell done
# A1: filled from the pilot by the prereg rule, committed before any scored run; None = not run
RUNS = {
    "sn_mst__texas_20k": 800,
    "sn_mst__texas_full": 500,
    "sn_mst__diabetes_20k": 500,
    "sn_mst__diabetes_full": 500,
    "dpsynth_derived__texas_20k": 800,
    "dpsynth_derived__texas_full": 700,
    "dpsynth_derived__diabetes_20k": 1000,
    "dpsynth_derived__diabetes_full": 1000,
    "sn_mst_public__texas_full": 700,
    "ref_dphist__texas_full": 1000
}


def _build_base(table: str):
    from synthproof.data.datasets import load

    src, size = table.rsplit("_", 1)
    d = load(src)
    df = d.df if hasattr(d, "df") else d.data
    n = SIZES[size]
    return df.sample(n=n, random_state=BASE_SEED).reset_index(drop=True) if n else df.reset_index(drop=True)


def install(cell: str, pilot: bool) -> None:
    w15.TABLES, w15.CONFIGS, w15.CELLS = TABLES, CONFIGS, CELLS
    w15.BASES = w15.ROOT / "data" / "w30_bases"
    w15._build_base = _build_base
    w15.CANARY_SEED, w15.FIT_SEED = (20263900, 20263950) if pilot else (20263000, 20263100)
    w15.CELL_SECONDS = 3 * 3600
    w15.RUNS = 5 if pilot else RUNS[cell]
    rows = len(w15.base_table(cell.split("__")[1]))
    w15.ROWS = rows  # release size = input size (prereg)
    if cell.startswith("sn_mst__"):  # the only cell type that releases through the W14g runners
        import run_cross_library_defaults as w14g
        w14g.ROWS = rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cell", choices=CELLS)
    p.add_argument("--max-fits", type=int, default=10 ** 9)
    p.add_argument("--records", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--build", action="store_true")
    p.add_argument("--mark-timeout", action="store_true")
    a = p.parse_args()
    if a.build:
        for t in TABLES:
            w15.BASES, w15._build_base = w15.ROOT / "data" / "w30_bases", _build_base
            print(t, len(w15.base_table(t)), "rows")
        return
    if not a.cell:
        print("\n".join(CELLS))
        return
    if not a.pilot and RUNS[a.cell] is None:
        sys.exit(f"{a.cell}: no run count yet (prereg A1) or not run (too slow)")
    install(a.cell, a.pilot)
    records = a.records or (PILOT if a.pilot else RECORDS)
    if a.mark_timeout:
        w15.mark_timeout(a.cell, records)
        return
    rc = w15.run_cell(a.cell, a.max_fits, records)
    if rc == 0:  # complete, or stopped by a prereg rule: the drivers end a cell only on this lock (A3)
        (records.parent / "w15_locks" / a.cell).write_text("done")
    sys.exit(rc)


if __name__ == "__main__":
    main()
