import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_jisa_tables as b  # noqa: E402


def cell(role, x1, n1, x0, n0, lb, tested=True):
    return dict(role=role, runs=200, completed=200 if tested else 10, tested=tested,
                cat=dict(x1=x1, n1=n1, x0=x0, n0=n0, delta_lb_eps1=lb, U0=0.04,
                         curve=[[0.0, lb], [3.0, lb / 2], [3.5, 0.0]]))


FAKE = dict(cells={"sn_mst__planted": cell("derived", 90, 100, 0, 100, 0.85),
                   "ref_dphist__adult": cell("control", 40, 100, 41, 100, 0.0),
                   "dpmm_mst__texas": cell("derived", 0, 100, 100, 100, 0.0, tested=False)},
            predictions=dict(Q1=dict(tested=1, held=1), Q2=dict(tested=1, held=1), Q3=dict(tested=1, held=1),
                             not_tested=["dpmm_mst__texas"]))


def test_w15_tables():
    t, n = b.w15_table(FAKE), b.w15_numbers(FAKE)
    assert "smartnoise-synth MST & planted & derived & 200/200 & 90/100 & 0/100 & 0.85 & -- & yes" in t, t
    assert r"\newcommand{\WfifteenQOneHeld}{1}" in n and r"\newcommand{\WfifteenNotTested}{1}" in n
    assert r"\newcommand{\WfifteenZeroEps}{3.5}" in n and r"\newcommand{\WfifteenMinExcluded}{100}" in n


def test_figure_bodies():
    s18 = dict(predictions=dict(generators={
        "sn_aim": dict(tested=True, delta_lb_eps1=0.25, reused_from_w15=False),
        "sc_aim": dict(tested=False, delta_lb_eps1=0.0, reused_from_w15=False),
        "sn_mst": dict(tested=True, delta_lb_eps1=0.62, reused_from_w15=True)}))
    p = b.w18_plot(s18)
    assert "(0.25,{smartnoise AIM})" in p and "(0.62,{smartnoise MST$^{a}$})" in p, p
    assert "(0,{synthcity AIM (not tested)})" in p and "forget plot" in p  # untested: no scored bar
    lib = lambda vs: {"signatures": {"x": {"per_version": [dict(version=v, uploaded=u, status=s) for v, u, s in vs]}}}  # noqa: E731
    d = {"smartnoise-synth": lib([("0.2.0", "2021-01-01", "absent"), ("1.0.8", "2026-04-15", "present")]),
         "DataSynthesizer": lib([("0.1.0", "2020-06-12", "present")]),
         "synthcity": lib([("0.1.1", "2023-01-11", "present")]), "dpmm": lib([("0.1.1", "2025-06-03", "present")])}
    t = b.w17_timeline(d)
    assert "(2021.000,smartnoise-synth)" in t.split("code absent")[0].split("gray]")[1]
    assert "(2026.288,smartnoise-synth)" in t and "(2020.447,DataSynthesizer)" in t  # 2026+3/12+14/365


def test_w15_tables_only_after_w15_done():
    done = (b.ROOT / "results" / "planted_bench" / "W15_DONE").exists()
    assert ("w15_delta.tex" in b.FILES) == done  # never built from an interim summary


def test_w18_tables():
    s18 = dict(predictions=dict(E1="held", E1_agree=2, E1_scored=2, E2="held", tested=2, certifying=1,
                                generators={"dpart_independent": dict(verdict="yes", tested=True, delta_lb_eps1=0.5,
                                                                      certifies=True, reused_from_w15=False),
                                            "mostly_argn": dict(verdict="no", tested=True, delta_lb_eps1=0.0,
                                                                certifies=False, reused_from_w15=False)}),
               cells={"dpart_independent__planted": dict(completed=200, runs=200)})
    s17 = dict(prediction=dict(V2="held", tested=1, held=1),
               cells={"w17_ds_oldest:ds_correlated__planted": cell("derived", 90, 100, 0, 100, 0.8)})
    t, n = b.w18_table(s18, s17), b.w18_numbers(s18, s17)
    assert r"dpart\_independent & yes & 200/200 & 0.5 & yes" in t, t
    assert r"mostly\_argn & no & -- & 0 & no" in t, t
    assert "DataSynthesizer 0.1.0 (oldest runnable) & yes & 200/200 & 0.8 & yes" in t, t
    assert r"\newcommand{\WeighteenEOne}{held}" in n and r"\newcommand{\WseventeenVTwo}{held}" in n
    assert ("w18_scan.tex" in b.FILES) == (b.ROOT / "results" / "w18" / "W17_W18_DONE").exists()


def test_w20_tables():
    s = dict(cells={"dpmm_mst_public__planted": cell("x", 39, 48, 41, 52, 0.0),
                    "ds_correlated_public__texas": cell("x", 48, 48, 0, 52, 0.74)},
             predictions=dict(R1=dict(tested=2, held=1), R2=dict(tested=2, held=1),
                              R3={"a": dict(held=True), "b": dict(held=False)}),
             amendment_A1=dict(superseded_records=24))
    for c in s["cells"].values():
        c["cat"]["adv_lb"] = c["cat"]["delta_lb_eps1"]
    t, n = b.w20_table(s), b.w20_numbers(s)
    assert "DataSynthesizer correlated & texas & 48/48 & 0/52 & 0.74 & 0.74" in t, t
    assert "dpmm MST & planted & 39/48 & 41/52 & 0 & 0" in t, t
    for m in (r"\WtwentyRepaired}{1}", r"\WtwentyNotRepaired}{1}", r"\WtwentyMinDelta}{0.74}",
              r"\WtwentyRThreeHeld}{1}", r"\WtwentyAOneSuperseded}{24}"):
        assert m in n, n
