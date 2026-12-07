"""W19 measures on toy tables: leak, control, closure, bound and scoring."""
import importlib.util
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location(
    "run_w19", Path(__file__).resolve().parents[1] / "scripts" / "run_w19.py")
w19 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w19)

T = pd.Series(["a", "a", "b", "c", "d"])      # one-person values: b, c, d
W = pd.Series(["a", "x", "y"])                 # withheld-only: x, y


def test_leaky_release_counts_singletons_not_withheld_values():
    c = w19.column_stats(T, pd.Series(["a", "b", "c"]), W, set())
    assert c == dict(closed=True, S=3, m=2, O=2, o=0)


def test_public_code_list_is_not_a_one_person_value_and_keeps_closure():
    c = w19.column_stats(T, pd.Series(["b", "z"]), None, {"b", "z"})
    assert c["S"] == 2 and c["m"] == 0 and c["closed"]


def test_off_domain_values_open_the_column_and_drop_it_from_the_bound():
    cols = {"k": w19.column_stats(T, pd.Series(["b", "q"]), W, set())}
    assert not cols["k"]["closed"]
    assert w19.release_summary(cols, True)["certified_delta"] == 0.0


def test_bound_is_bonferroni_markov_and_fisher_separates_leak_from_control():
    cols = {"k": dict(closed=True, S=10, m=10, O=10, o=0), "j": dict(closed=True, S=10, m=0, O=10, o=0)}
    s = w19.release_summary(cols, True)
    assert s["certified_delta"] == 0.05 / 2 * 10 / 10
    assert s["fisher_p"] < 0.01


def test_scoring():
    rel = {"a:smartnoise-synth/mst/eps1": dict(sum_m=3, certified_delta=1e-3, stated_delta_default=1e-9, fisher_p=1e-6),
           "b:smartnoise-synth/patectgan/eps1": dict(sum_m=0, certified_delta=0.0, stated_delta_default=1e-6, fisher_p=None)}
    s = w19.score(rel)
    assert s["R1"] == "held" and s["R2"] == "held" and s["R2_testable"] == 1
    assert s["R3"] == "did not hold" and s["R3_by_archive"] == {"a": True, "b": False}


def test_releases_without_one_person_values_are_not_testable():
    rel = {"a:smartnoise-synth/mst/eps1": dict(sum_m=0, sum_S=0, closed_columns=0, certified_delta=0.0,
                                               stated_delta_default=1e-9, fisher_p=None)}
    s = w19.score(rel)
    assert s["R1"] == "not testable" and s["R3"] == "not testable" and s["R2"] == "not testable"


def test_declared_ranges_and_code_lists_are_public():
    p = w19.public_pred({"min": 0, "max": 100, "step_size": 1})
    assert p("7") and p("100") and not p("101") and not p("7.5") and not p("x")
    q = w19.public_pred({"min": 0, "max": 999.999, "step_size": 0.001})
    assert q("12.345") and not q("12.3456")
    assert w19.public_pred({"01": "Alabama"})("01") and not w19.public_pred({"01": "Alabama"})("03")
    assert not w19.public_pred(None)("anything")
