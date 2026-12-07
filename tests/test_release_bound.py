"""plantedbench.release_bound: closed forms and coverage under the worst case it must survive."""
import math

import numpy as np
import pytest

from plantedbench import release_bound as rb


def test_closed_forms():
    assert rb.markov_lb(34, 34, 0.05) == pytest.approx(0.05)
    assert rb.markov_lb(0, 34, 0.05) == 0.0
    assert rb.hoeffding_lb([1.0] * 9, 0.05) == pytest.approx(1 - math.sqrt(math.log(20) / 18))
    assert rb.hoeffding_lb([0.0] * 9, 0.05) == 0.0
    with pytest.raises(ValueError):
        rb.markov_lb(5, 3, 0.05)


@pytest.mark.parametrize("delta", [0.001, 0.05, 0.3])
def test_bound_covers_the_true_delta(delta):
    # worst case for Markov: appearances perfectly correlated (all or none), each with prob delta
    rng = np.random.default_rng(0)
    s, misses, trials = 30, 0, 4000
    for _ in range(trials):
        rel = [(s if rng.random() < delta else 0, s) for _ in range(3)]
        misses += rb.certify(rel, 0.05)["delta_lb"] > delta
    assert misses / trials <= 0.05 + 0.01   # the bound exceeds the truth at most ~alpha of the time
