"""W24 (docs/prereg/W24_large_cell.md): the W15 cell sn_mst__texas with 2,000 runs and fresh seeds.

Same code path as run_w15.py; only the run count, seeds, records file and cell cap differ.
    ../envs/snvenv/Scripts/python.exe scripts/run_w24.py --cell sn_mst__texas --max-fits 8
    ../envs/snvenv/Scripts/python.exe scripts/run_w24.py --cell sn_mst__texas --mark-timeout
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402

w15.RUNS = 2000
w15.CANARY_SEED, w15.FIT_SEED = 20262400, 20262500  # fresh: no W15 run repeated
w15.CELL_SECONDS = 12 * 3600
w15.RECORDS = w15.ROOT / "results" / "w24" / "w24.jsonl"

if __name__ == "__main__":
    if "--records" not in sys.argv:
        sys.argv += ["--records", str(w15.RECORDS)]
    w15.main()
