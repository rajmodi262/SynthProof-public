"""W15 analysis: the bound, the conservative failure rule and the prediction scoring."""
import importlib.util
import math
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "analyse_w15", Path(__file__).resolve().parents[1] / "scripts" / "analyse_w15.py")
w15 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w15)


def run(cell, role, included, cat, num=False, status="ran"):
    return dict(cell=cell, role=role, included=included, status=status,
                appeared_cat=cat, appeared_num=num)


def leaky(cell="leaky", n=100):
    # data-derived domain: every included canary appears, no excluded one does
    return [run(cell, "derived", True, True) for _ in range(n)] + \
           [run(cell, "derived", False, False) for _ in range(n)]


def test_clopper_pearson_closed_forms():
    # x = n gives a**(1/n); x = 0 gives 1 - a**(1/n)
    assert math.isclose(w15.lower(100, 100, 0.025), 0.025 ** (1 / 100), rel_tol=1e-9)
    assert math.isclose(w15.upper(0, 100, 0.025), 1 - 0.025 ** (1 / 100), rel_tol=1e-9)
    assert w15.lower(0, 100, 0.025) == 0.0 and w15.upper(100, 100, 0.025) == 1.0


def test_leaky_cell_certifies_delta():
    s = w15.cell_summary(leaky())
    l1, u0 = 0.025 ** (1 / 100), 1 - 0.025 ** (1 / 100)
    assert math.isclose(s["cat"]["delta_lb_eps1"], l1 - math.e * u0, rel_tol=1e-9)
    assert s["cat"]["delta_lb_eps1"] > 0.8
    assert s["cat"]["every_eps_if_source_confirms"] == s["cat"]["L1"]
    # the curve falls with epsilon and never goes negative
    ys = [y for _, y in s["cat"]["curve"]]
    assert ys == sorted(ys, reverse=True) and min(ys) == 0.0


def test_correct_mechanism_certifies_nothing():
    # included and excluded canaries appear at the same rate: no violation implied
    runs = [run("ok", "control", inc, i % 2 == 0) for inc in (True, False) for i in range(100)]
    assert w15.cell_summary(runs)["cat"]["delta_lb_eps1"] == 0.0


def test_failed_runs_are_conservative_on_both_sides():
    runs = leaky(n=100) + [run("leaky", "derived", False, None, None, status="failed")]
    s = w15.cell_summary(runs)["cat"]
    assert s["x0"] == 1 and s["x0_completed"] == 0   # failed excluded run counts as appeared
    runs = leaky(n=100) + [run("leaky", "derived", True, None, None, status="failed")]
    s = w15.cell_summary(runs)["cat"]
    assert (s["x1"], s["n1"]) == (100, 101)           # failed included run counts as absent


def test_ceiling_has_the_closed_form_in_the_theory_note():
    # THEORY_W15.md Prop. 4: eps_max(r) = ln(q / (1 - q)), q = alpha**(1/r)
    from plantedbench import audit

    for r in (10, 300, 2000):
        q = 0.05 ** (1 / r)
        assert math.isclose(audit.ceiling(r), math.log(q / (1 - q)), rel_tol=1e-9)


def test_runner_stops_a_cell_whose_first_20_runs_all_failed(tmp_path):
    spec2 = importlib.util.spec_from_file_location(
        "run_w15", Path(__file__).resolve().parents[1] / "scripts" / "run_w15.py")
    runner = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(runner)
    rec = tmp_path / "r.jsonl"
    rec.write_text("".join(
        f'{{"cell": "ref_dphist__planted", "run": {i}, "status": "failed"}}\n' for i in range(20)))
    assert runner.run_cell("ref_dphist__planted", 8, rec) == 0   # stops before loading any data
    assert len(rec.read_text().splitlines()) == 20               # and fits nothing more


def test_runner_cell_cap_survives_a_restart(tmp_path):
    spec2 = importlib.util.spec_from_file_location(
        "run_w15b", Path(__file__).resolve().parents[1] / "scripts" / "run_w15.py")
    runner = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(runner)
    rec = tmp_path / "r.jsonl"
    rec.write_text("".join(f'{{"cell": "ref_dphist__planted", "run": {i}, "status": "ran", '
                           f'"seconds": 1000}}\n' for i in range(15)))   # 15,000 s > 4 h
    assert runner.run_cell("ref_dphist__planted", 8, rec) == 0
    assert len(rec.read_text().splitlines()) == 15


def test_duplicate_runs_count_once_first_record_wins():
    a = dict(cell="c", role="derived", run=0, included=True, status="ran", appeared_cat=True, appeared_num=False)
    b = dict(a, appeared_cat=False)                     # same run recorded again, different outcome
    out = w15.analyse([a, b] + [dict(a, run=i) for i in range(1, 30)] +
                      [dict(a, run=i, included=False, appeared_cat=False) for i in range(30, 60)])
    assert out["duplicates_dropped"] == 1
    assert out["cells"]["c"]["cat"]["x1"] == 30         # the first record (appeared) was kept


def test_prediction_scoring_and_not_tested():
    records = leaky("d1", 100) + leaky("tiny", 50) + \
        [run("c1", "control", inc, i % 2 == 0) for inc in (True, False) for i in range(100)]
    p = w15.analyse(records)["predictions"]
    assert p["Q1"] == {"tested": 1, "held": 1}
    assert p["Q2"] == {"tested": 1, "held": 1}
    assert p["Q3"] == {"tested": 1, "held": 1}
    assert p["not_tested"] == ["tiny"]   # 100 completed runs < 150


def test_runner_never_fits_a_cell_another_worker_holds(tmp_path):
    spec2 = importlib.util.spec_from_file_location(
        "run_w15c", Path(__file__).resolve().parents[1] / "scripts" / "run_w15.py")
    runner = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(runner)
    runner.WAIT_SECONDS = 0
    a, b = tmp_path / "w15_a.jsonl", tmp_path / "w15_b.jsonl"
    assert runner.claim("ref_dphist__planted", a)
    assert not runner.claim("ref_dphist__planted", b)              # held by a, fresh
    assert runner.run_cell("ref_dphist__planted", 8, b) == 3      # waits, fits nothing
    assert not b.exists()
    (tmp_path / "w15_locks" / "ref_dphist__planted").write_text("done")
    assert runner.claim("ref_dphist__planted", b)                  # released
