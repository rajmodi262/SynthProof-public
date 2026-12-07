"""W17 Part 2 runner: run_w15.run_cell unchanged, in an old-version environment, plus the API
adapters of docs/prereg/W17_version_history.amendments.md A1 (dpmm 0.1.x: synth/proc epsilon).

    python scripts/run_w17.py --cell dpmm_mst__planted --records results/w17/w17_dpmm_0.1.1.jsonl
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402


def install() -> None:
    try:
        from dpmm.pipelines import PIPELINE_DICT
    except ImportError:
        return
    if "epsilon" in inspect.signature(PIPELINE_DICT["mst"].__init__).parameters:
        return
    proc = 0.1  # dpmm 0.1.x default proc_epsilon; total stays the stated epsilon

    def wrap(cls):
        return lambda epsilon, **kw: cls(synth_epsilon=epsilon - proc, proc_epsilon=proc, **kw)
    for k in list(PIPELINE_DICT):
        PIPELINE_DICT[k] = wrap(PIPELINE_DICT[k])


if __name__ == "__main__":
    install()
    sys.argv[0] = w15.__file__
    w15.main()
