"""Tests for plantedbench.audit: the certified one-run lower bound on epsilon (W14l)."""

import math

import numpy as np
import pandas as pd
import pytest

from plantedbench import audit


def _base(n: int = 400, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    income = rng.choice(np.arange(10, 160) * 1000, size=n).astype(object)
    income[rng.random(n) < 0.05] = "N"  # the text code that makes libraries type it categorical
    return pd.DataFrame(
        {
            "age": rng.integers(18, 90, size=n),
            "income": income,
            "city": rng.choice(["Alpha", "Beta", "Gamma", "Delta"], size=n),
        }
    )


# ------------------------------------------------------------------ the bound itself


def test_chance_guessing_certifies_nothing():
    assert audit.epsilon_lower_bound(150, 300) == 0.0


def test_more_correct_guesses_never_lower_the_bound():
    bounds = [audit.epsilon_lower_bound(c, 300) for c in range(150, 301, 10)]
    assert bounds == sorted(bounds)


def test_a_delta_that_consumes_alpha_certifies_nothing():
    assert audit.epsilon_lower_bound(300, 300, alpha=0.05, delta=0.05 / 300) == 0.0


# ------------------------------------------------------------------ canaries


def test_canaries_are_fresh_disjoint_and_absent_from_the_base():
    base, taken, rng = _base(), set(), np.random.default_rng(1)
    runs = [audit.make_canaries(r, base, rng, taken, n_amounts=50, n_names=30) for r in range(30)]
    values = [v for cs in runs for v in cs.values]
    assert len(values) == len(set(values)) == 30 * 80, "a canary was reused across runs"
    base_amounts = audit._present_amounts(base["income"])
    for cs in runs:
        for v, kind in zip(cs.values, cs.kinds, strict=True):
            if kind == "amount":
                assert v % 100 != 0 and float(v) not in base_amounts
        assert len(cs.rows) == 80 and set(cs.rows.columns) == set(base.columns)


def test_inclusion_is_roughly_half_and_recorded():
    base, taken, rng = _base(), set(), np.random.default_rng(2)
    included = np.concatenate(
        [audit.make_canaries(r, base, rng, taken).included for r in range(40)]
    )
    assert 0.45 < included.mean() < 0.55


def test_the_input_table_holds_exactly_the_included_canaries():
    base, rng = _base(), np.random.default_rng(3)
    cs = audit.make_canaries(0, base, rng, set())
    table = cs.input_table(base, rng)
    assert len(table) == len(base) + int(cs.included.sum())
    seen = audit.appearances(table, cs)
    assert (seen == cs.included).all(), "input holds an excluded canary or lacks an included one"


# ------------------------------------------------------------------ guessing


def test_a_shortfall_counts_as_incorrect():
    base, rng = _base(), np.random.default_rng(4)
    cs = audit.make_canaries(0, base, rng, set())
    shown = [i for i in np.flatnonzero(cs.included)][:3]
    release = cs.rows.iloc[shown].reset_index(drop=True)
    g = audit.guess(release, cs, k=10)
    assert g == {**g, "k": 10, "guessed": 3, "correct": 3}


def test_guesses_never_exceed_k():
    base, rng = _base(), np.random.default_rng(5)
    cs = audit.make_canaries(0, base, rng, set())
    g = audit.guess(cs.rows, cs, k=10)  # every canary value appears
    assert g["guessed"] == 10 and g["appeared"] == len(cs)
    assert g["appeared_excluded"] == len(cs) - g["appeared_included"]


def test_amounts_match_as_numbers_not_strings():
    base, rng = _base(), np.random.default_rng(6)
    cs = audit.make_canaries(0, base, rng, set(), n_names=0)
    as_text = cs.rows.copy()
    as_text["income"] = [f"{float(v):.1f}" for v in cs.values]  # "123457.0", as some libraries emit
    assert audit.appearances(as_text, cs).all()


# ------------------------------------------------------------------ end to end


def _audit(mechanism, runs: int = 30, k: int = 10, seed: int = 7) -> dict:
    base, taken, rng = _base(), set(), np.random.default_rng(seed)
    per_run = []
    for r in range(runs):
        cs = audit.make_canaries(r, base, rng, taken)
        per_run.append(audit.guess(mechanism(cs.input_table(base, rng), cs, rng), cs, k))
    return audit.pooled_bound(per_run)


def test_a_verbatim_copy_reaches_the_ceiling():
    result = _audit(lambda table, cs, rng: table)
    assert result["appeared_excluded"] == 0
    assert result["epsilon_lower_bound"] == pytest.approx(result["ceiling"], abs=0.05)


def test_a_correct_mechanism_is_not_certified_above_its_epsilon():
    """Validity, which every number this auditor reports depends on.

    A per-canary randomised-response release with true epsilon 1: an included canary appears with
    probability e/(1+e), an excluded one with 1/(1+e). Over many independent audits the certified
    bound must exceed 1 in at most about alpha = 5% of them.
    """
    eps = 1.0
    p_in, p_out = math.exp(eps) / (1 + math.exp(eps)), 1 / (1 + math.exp(eps))

    def rr(table, cs, rng):
        show = np.where(cs.included, rng.random(len(cs)) < p_in, rng.random(len(cs)) < p_out)
        return cs.rows.loc[show].reset_index(drop=True)

    over = sum(_audit(rr, seed=s)["epsilon_lower_bound"] > eps for s in range(60))
    assert over <= 6, f"certified above the true epsilon in {over} of 60 audits"


# ------------------------------------------------------------------ command line


def _plan(tmp_path, runs=6, k=10, seed=11):
    from plantedbench.cli import main

    tmp_path.mkdir(parents=True, exist_ok=True)
    base = tmp_path / "base.csv"
    _base().to_csv(base, index=False)
    out = tmp_path / "audit"
    main(
        ["audit-plan", "--base", str(base), "--out", str(out), "--amount-col", "income"]
        + ["--name-col", "city", "--runs", str(runs), "--k", str(k), "--seed", str(seed)]
    )
    return out


def test_cli_plan_then_score_a_copying_generator(tmp_path, capsys):
    """The whole command-line path: plan, a generator that releases its input, score."""
    import json

    from plantedbench.cli import main

    out = _plan(tmp_path)
    plan = json.loads((out / "PLAN.json").read_text(encoding="utf-8"))
    assert len(plan["runs"]) == 6 and plan["k"] == 10
    for r in range(6):
        pd.read_csv(out / f"input_{r:02d}.csv").to_csv(out / f"release_{r:02d}.csv", index=False)
    capsys.readouterr()
    main(["audit-score", "--plan", str(out), "--epsilon", "1", "--out", str(tmp_path / "r.json")])
    result = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert result["guesses"] == 60 and result["correct"] == 60
    assert result["appeared_excluded"] == 0
    assert result["epsilon_lower_bound"] == pytest.approx(audit.ceiling(60), abs=1e-6)
    assert "stated epsilon of 1 is violated" in capsys.readouterr().out


def test_cli_a_missing_release_counts_as_wrong_guesses(tmp_path):
    import json

    from plantedbench.cli import main

    out = _plan(tmp_path)
    for r in range(5):  # run 5 has no release
        pd.read_csv(out / f"input_{r:02d}.csv").to_csv(out / f"release_{r:02d}.csv", index=False)
    main(["audit-score", "--plan", str(out), "--out", str(tmp_path / "r.json")])
    result = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert result["missing_releases"] == ["release_05.csv"]
    assert result["guesses"] == 60 and result["correct"] == 50


def test_cli_plans_are_reproducible_with_a_seed_and_differ_without(tmp_path):
    a = (_plan(tmp_path / "a", seed=3) / "PLAN.json").read_text(encoding="utf-8")
    b = (_plan(tmp_path / "b", seed=3) / "PLAN.json").read_text(encoding="utf-8")
    c = (_plan(tmp_path / "c", seed=4) / "PLAN.json").read_text(encoding="utf-8")
    assert a == b and a != c


def test_cli_refuses_a_guess_count_the_canaries_cannot_support(tmp_path):
    from plantedbench.cli import main

    tmp_path.mkdir(parents=True, exist_ok=True)
    base = tmp_path / "base.csv"
    _base().to_csv(base, index=False)
    with pytest.raises(SystemExit):
        main(
            ["audit-plan", "--base", str(base), "--out", str(tmp_path / "x"), "--name-col", "city"]
            + ["--names", "20", "--k", "10"]
        )
