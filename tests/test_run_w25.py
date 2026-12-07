import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_w25  # noqa: E402


def test_target_is_natural_and_inclusion_removes_only_it(monkeypatch):
    base = pd.DataFrame({"diag_1": ["a", "a", "b", "c", "c"], "x": [1, 2, 3, 4, 5]})
    monkeypatch.setattr(run_w25, "_public", lambda t: {"pool": [2], "domain": ["a", "b", "c", "z"]})
    seen = set()
    for run in range(40):
        c = run_w25.canary(run, base, "diabetes_diag")
        assert c["token"] == "b"  # the only one-person value; nothing is planted or edited
        df = run_w25.input_table(base, c, seed=run)
        assert (df["diag_1"] == "b").sum() == (1 if c["included"] else 0)
        assert len(df) == len(base) - (0 if c["included"] else 1)
        seen.add(c["included"])
    assert seen == {True, False}
    pub = run_w25.public_domain(base, c, "diabetes_diag")
    assert pub["diag_1"] == ("cat", ["a", "b", "c", "z"]) and pub["x"][0] == "num"
    rel = pd.DataFrame({"diag_1": ["a", "b"]})
    assert run_w25.appeared(rel, c, "diabetes_diag") == (True, None)
