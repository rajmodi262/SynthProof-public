"""W14 P1-P5 are scored as preregistered (docs/prereg/W14_channel_audit.md section 5).

P2 asks for ALL five naive channels above the proved epsilon, so a single undetected channel
fails it; that is the reading CORRECTIONS.md 2026-11-05 adopted. Synthetic results pin it.
"""

import pytest

from scripts import build_results_docs as b

KEYS = ["C1", "C2_naive", "C2_mit", "C3_naive", "C3_mit", "C4_naive", "C4_mit"]
KEYS += ["C5", "C6", "C7", "C8"]


def _result(**eps):
    channels = {k: {"eps_emp": eps.get(k, 0.0)} for k in KEYS}
    return {"proved_eps": 1.0, "channels": channels}


def _verdicts(monkeypatch, d):
    monkeypatch.setattr(b, "_load", lambda rel: d)
    return {pid: held for pid, _t, _r, held in b.w14_prediction_outcomes()}


def test_all_five_naive_channels_above_holds_p2(monkeypatch):
    d = _result(C2_naive=9, C3_naive=9, C4_naive=9, C5=9, C6=9, C8=9)
    assert _verdicts(monkeypatch, d) == {"P1": True, "P2": True, "P3": True, "P4": True, "P5": True}


@pytest.mark.parametrize("missing", ["C2_naive", "C3_naive", "C4_naive", "C5", "C6"])
def test_one_undetected_naive_channel_fails_p2(monkeypatch, missing):
    eps = {k: 9 for k in ["C2_naive", "C3_naive", "C4_naive", "C5", "C6"]}
    eps[missing] = 0.5
    assert _verdicts(monkeypatch, _result(**eps, C8=9))["P2"] is False


def test_a_mitigated_channel_above_fails_p5_but_c8_does_not(monkeypatch):
    assert _verdicts(monkeypatch, _result(C8=9))["P5"] is True
    assert _verdicts(monkeypatch, _result(C8=9, C3_mit=2))["P5"] is False


def test_the_committed_result_scores_p2_as_failed_on_c6():
    out = {pid: (r, held) for pid, _t, r, held in b.w14_prediction_outcomes()}
    assert out["P2"][1] is False and "C6" in out["P2"][0]
    assert all(out[p][1] for p in ("P1", "P3", "P4", "P5"))
