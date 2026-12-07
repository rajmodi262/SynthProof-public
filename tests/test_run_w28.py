import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_w28  # noqa: E402


def test_k_holder_target_and_one_removed(monkeypatch):
    base = pd.DataFrame({"diag_1": ["a"] * 5 + ["b"] * 3 + ["c"], "x": range(9)})
    monkeypatch.setattr(run_w28, "base_table", lambda t: base)
    seen = set()
    for run in range(40):
        c = run_w28.canary(run, base, "diabetes_diag-k5")
        assert c["token"] == "a" and base.at[c["index"], "diag_1"] == "a"
        df = run_w28.input_table(base, c, seed=run)
        assert (df["diag_1"] == "a").sum() == (5 if c["included"] else 4)
        seen.add(c["included"])
    assert seen == {True, False}
    assert run_w28.role("mostly_vp__crc_ma-k5") == "derived" and run_w28.role("mostly_vp__crc_ma-k1") == "control"
    assert run_w28.role("ref_supp10__crc_tx-k10") == "derived"
