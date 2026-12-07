"""W29 runner (docs/prereg/W29_ds_index_range.md): W20's two DataSynthesizer cells, rerun with the
canary token prefixed by "!" so that it sorts FIRST in the declared category list. Everything else is
W20 unchanged (tables, base and fit seeds, canary rows and inclusion draws, declared domains, A1).

    <dsvenv>/Scripts/python.exe scripts/run_w29.py --cell ds_correlated_public_first__planted [--max-fits 8]
Exit codes as run_w15.py (0 complete or stopped by a prereg rule, 3 more to do).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402
import run_w20 as w20  # noqa: E402

PREFIX = "!"  # code point 33: below every digit and letter, so the token sorts first
CONFIG = "ds_correlated_public_first"
CELLS = [f"{CONFIG}__{t}" for t in ("planted", "texas")]
RECORDS = w15.ROOT / "results" / "w29" / "w29.jsonl"


def first_canary(orig):
    """Wrap run_w15.canary: same random draws (so the run is paired with W20), token renamed."""
    def canary(run, base, table):
        c = orig(run, base, table)
        cat, _ = w15.TABLES[table]
        c["token"] = PREFIX + c["token"]
        c["row"][cat] = c["token"]
        return c
    return canary


def install() -> None:
    w20.install()  # W20 configs, release dispatch and 100 runs per cell
    w15.CONFIGS = {CONFIG: ("control", "datasynthesizer", "correlated")}
    w20_release = w15.release

    def release(config, table, df, public, seed):
        w20.w14g._seed_everything(seed)
        if config == CONFIG:
            return w20.ds_public(df, public, seed)
        return w20_release(config, table, df, public, seed)

    w15.release = release
    if not getattr(w15.canary, "_w29", False):
        w15.canary = first_canary(w15.canary)
        w15.canary._w29 = True


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cell", choices=CELLS)
    p.add_argument("--max-fits", type=int, default=10 ** 9)
    p.add_argument("--records", type=Path, default=RECORDS)
    p.add_argument("--mark-timeout", action="store_true")
    a = p.parse_args()
    if not a.cell:
        print("\n".join(CELLS))
        return
    install()
    if a.mark_timeout:
        w15.mark_timeout(a.cell, a.records)
        return
    sys.exit(w15.run_cell(a.cell, a.max_fits, a.records))


if __name__ == "__main__":
    main()
