"""Cross-check of plantedbench.audit against the project's own one-run bound (W14l prereg).

Kept apart from test_plantedbench_audit.py because the anonymous artifact ships plantedbench
without the rest of the project; this file stays in the repository and runs in CI."""

import pytest

from plantedbench import audit
from synthproof.audit import steinke


@pytest.mark.parametrize("guesses", [10, 60, 300, 800])
def test_ceiling_matches_the_project_implementation(guesses):
    assert audit.ceiling(guesses) == pytest.approx(steinke.max_provable_epsilon(guesses), abs=1e-6)


@pytest.mark.parametrize(
    "correct,guesses,delta",
    [(300, 300, 0.0), (290, 300, 0.0), (270, 300, 1e-5), (200, 300, 0.0), (55, 60, 1e-9)],
)
def test_bound_matches_the_project_implementation(correct, guesses, delta):
    """The prereg says the numpy-only bound is cross-checked against the scipy one."""
    ours = audit.epsilon_lower_bound(correct, guesses, delta=delta)
    theirs = steinke.epsilon_lower_bound(correct, guesses, delta=delta)
    assert ours == pytest.approx(theirs, abs=1e-6)


@pytest.mark.parametrize(
    "correct,guesses,delta",
    [
        (2000, 2000, 1e-9),
        (1993, 2000, 1e-9),
        (1000, 1000, 1e-9),
        (1100, 2000, 0.0),
        (4000, 5000, 0.0),
    ],
)
def test_bound_matches_at_thousands_of_guesses(correct, guesses, delta):
    """The plain binomial sum overflowed here; the log-space tail must agree with scipy's."""
    ours = audit.epsilon_lower_bound(correct, guesses, delta=delta)
    theirs = steinke.epsilon_lower_bound(correct, guesses, delta=delta)
    assert ours == pytest.approx(theirs, abs=1e-6)
