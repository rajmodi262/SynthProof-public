"""plantedbench.witness: intervals, the three channels, and the CI gate, on toy generators."""
import math
import sys

import pandas as pd
import pytest

from plantedbench import cli, witness

# toy generators in plain Python (no pandas import per run, so many runs stay fast)
LEAKY = "import shutil, sys; shutil.copy(sys.argv[1], sys.argv[2])"  # releases its input
# a correct generator: draws from a fixed public domain and never reads the input's values
SAFE = ("import random, sys; open(sys.argv[2], 'w').write('city,age\\n' + ''.join("
        "f'{random.choice(\"abc\")},{random.randint(18, 89)}\\n' for _ in range(50)))")


def test_clopper_pearson_matches_closed_forms():
    assert math.isclose(witness.cp_lower(40, 40, 0.025), 0.025 ** (1 / 40), rel_tol=1e-9)
    assert math.isclose(witness.cp_upper(0, 40, 0.025), 1 - 0.025 ** (1 / 40), rel_tol=1e-9)
    assert witness.cp_lower(0, 9, 0.025) == 0.0 and witness.cp_upper(9, 9, 0.025) == 1.0
    lo, hi = witness.cp_lower(12, 40, 0.025), witness.cp_upper(12, 40, 0.025)
    assert lo < 12 / 40 < hi


@pytest.fixture
def base(tmp_path):
    df = pd.DataFrame({"city": ["a", "b", "c"] * 20, "age": list(range(20, 80))})
    path = tmp_path / "base.csv"
    df.to_csv(path, index=False)
    return df, path


def gen(tmp_path, code):
    script = tmp_path / "gen.py"
    script.write_text(code)
    return f'"{sys.executable}" "{script}" {{input}} {{output}}'


def test_leaky_generator_certifies_large_delta_on_all_three_channels(tmp_path, base):
    df, _ = base
    res = witness.certify(witness.run(df, gen(tmp_path, LEAKY), 80, 1, "city", "age"), 1.0)
    for ch in ("category", "range", "rows"):
        assert res[ch]["x0"] == 0 and res[ch]["x1"] == res[ch]["n1"]   # impossible when absent
        assert res[ch]["delta_lb"] > 0.5, ch


def test_correct_generator_certifies_nothing(tmp_path, base):
    df, _ = base
    res = witness.certify(witness.run(df, gen(tmp_path, SAFE), 20, 2, "city", "age"), 1.0)
    assert all(r["delta_lb"] == 0.0 for r in res.values())


def test_cli_fails_the_build_when_certified_delta_exceeds_stated(tmp_path, base, capsys):
    _, path = base
    argv = ["witness", "--base", str(path), "--cmd", gen(tmp_path, LEAKY), "--cat-col", "city",
            "--runs", "80", "--epsilon", "1", "--delta", "1e-9"]
    with pytest.raises(SystemExit) as e:
        cli.main(argv)
    assert e.value.code == 1 and "FAIL" in capsys.readouterr().out


def test_failed_runs_are_conservative():
    recs = [dict(included=True, failed=False, category=True)] * 30 + \
           [dict(included=False, failed=False, category=False)] * 30
    clean = witness.certify(recs, 1.0)["category"]["delta_lb"]
    recs += [dict(included=False, failed=True)] * 5   # failures count as events when excluded
    assert witness.certify(recs, 1.0)["category"]["delta_lb"] < clean
