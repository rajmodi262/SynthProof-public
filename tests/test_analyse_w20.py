import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyse_w20 import analyse  # noqa: E402


def _runs(cell, n, p_in, p_out, failed_in=0):
    out = []
    for i in range(n):
        inc = i % 2 == 0
        k = i // 2
        fail = inc and k < failed_in
        out.append(dict(cell=cell, run=i, role="control", included=inc,
                        status="failed" if fail else "ran",
                        appeared_cat=(k < p_in * n / 2) if inc else (k < p_out * n / 2), appeared_num=False))
    return out


W15 = {"cells": {"dpmm_mst__planted": {"tested": True, "cat": {"L1": 0.82, "U0": 0.04}},
                 "ds_correlated__planted": {"tested": True, "cat": {"L1": 0.91, "U0": 0.04}}}}


def test_repaired_cell_holds_r1_r2_r3():
    s = analyse(_runs("dpmm_mst_public__planted", 100, 0.5, 0.5), W15)
    c = s["cells"]["dpmm_mst_public__planted"]
    assert c["tested"] and c["cat"]["delta_lb_eps1"] == 0
    assert s["predictions"]["R1"]["held"] == 1 and s["predictions"]["R2"]["held"] == 1
    assert s["predictions"]["R3"]["dpmm_mst_public__planted"]["held"]
    assert s["predictions"]["R3"]["ds_correlated_public__planted"] == "not testable"


def test_leaking_cell_fails_r1_and_failures_widen_the_upper_bound():
    s = analyse(_runs("ds_correlated_public__planted", 100, 1.0, 0.0), W15)
    assert s["predictions"]["R1"]["held"] == 0 and s["predictions"]["R2"]["held"] == 0
    clean = analyse(_runs("x__planted", 100, 0.0, 0.0), W15)["cells"]["x__planted"]["cat"]["adv_ub"]
    failing = analyse(_runs("x__planted", 100, 0.0, 0.0, failed_in=5), W15)["cells"]["x__planted"]["cat"]["adv_ub"]
    assert failing > clean  # R2 scores a failed included run as A=1


def test_too_few_completed_runs_is_not_tested():
    s = analyse(_runs("dpmm_mst_public__planted", 80, 0.5, 0.5), W15)
    assert not s["cells"]["dpmm_mst_public__planted"]["tested"]
    assert s["predictions"]["R1"]["tested"] == 0


def test_a1_rerun_replaces_only_the_texas_cell():
    from analyse_w20 import merge_a1
    old = [dict(cell="ds_correlated_public__texas", run=0, status="failed"),
           dict(cell="dpmm_mst_public__planted", run=0, status="ran")]
    a1 = [dict(cell="ds_correlated_public__texas", run=0, status="ran")]
    recs, superseded = merge_a1(old, a1)
    assert superseded == 1
    assert sorted((r["cell"], r["status"]) for r in recs) == [
        ("dpmm_mst_public__planted", "ran"), ("ds_correlated_public__texas", "ran")]
