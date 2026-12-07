"""The W14 channel-audit helpers: a channel that never changes cannot leak, one that separates
the worlds perfectly reaches the ceiling, and the checker verdicts map to the right checks."""

import numpy as np

from scripts.run_channel_audit import audit, checker_verdicts


def test_a_channel_identical_in_both_worlds_audits_to_zero():
    r = audit([[300.0]] * 400, [[300.0]] * 400)
    assert r["eps_emp"] == 0.0


def test_a_channel_that_separates_the_worlds_reaches_the_ceiling():
    r = audit([[301.0]] * 400, [[300.0]] * 400)
    assert r["eps_emp"] > 0 and abs(r["eps_emp"] - r["eps_ceiling"]) < 1e-6


def test_noise_alone_does_not_leak():
    rng = np.random.default_rng(0)
    r = audit(rng.normal(size=(400, 2)), rng.normal(size=(400, 2)))
    assert r["eps_emp"] < 1.0


def test_published_seed_and_exact_count_are_flagged_and_withheld_seed_is_not():
    naive = checker_verdicts({"mechanism": "x", "seed": 7, "num_rows": 301})
    assert naive["C4"]["outside"] and naive["C2"]["outside"]
    mitigated = checker_verdicts({"mechanism": "x", "seed": None, "domain_source": "declared"})
    assert not mitigated["C4"]["outside"] and not mitigated["C3"]["outside"]
