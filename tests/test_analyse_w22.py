import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyse_w22 import attack  # noqa: E402


def test_perfect_attack_matches_w15_bound_at_eps0():
    a = attack(dict(n1=100, x1=100, n0=100, x0=0))
    assert a["tpr"] == 1 and a["fpr"] == 0
    assert 0.95 < a["tpr_ci95"][0] < 1 and 0.03 < a["fpr_upper"] < 0.04  # n0=100 cannot certify FPR < 3%
    assert abs(a["adv_lb"] - (a["tpr_ci95"][0] - a["fpr_upper"])) < 1e-12


def test_no_signal_gives_zero_advantage():
    a = attack(dict(n1=100, x1=0, n0=100, x0=0))
    assert a["adv_lb"] == 0 and a["bal_acc"] == 0.5
