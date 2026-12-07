import math

import numpy as np
import pandas as pd

from plantedbench.dp_domain import OTHER, dp_categories, dp_domain, pass_probability, threshold


def test_one_record_category_passes_with_probability_delta():
    eps, delta = 0.5, 1e-2  # large delta so the frequency is measurable
    assert math.isclose(pass_probability(1, eps, delta), delta)
    rng = np.random.default_rng(0)
    vals = pd.Series(["common"] * 1000 + ["lonely"])
    hits = sum("lonely" in dp_categories(vals, eps, delta, rng) for _ in range(20000))
    assert abs(hits / 20000 - delta) < 0.004  # ~6 standard errors


def test_common_category_kept_and_rare_recoded():
    eps, delta = 1.0, 1e-6
    assert threshold(eps, delta) > 13
    df = pd.DataFrame({"c": ["a"] * 500 + ["b"]})
    out, dom = dp_domain(df, "c", eps, delta, np.random.default_rng(1))
    assert "a" in dom and "b" not in dom and OTHER in dom
    assert (out["c"] == OTHER).sum() == 1 and set(out["c"]) <= set(dom)


def test_mostlyai_parameters_explain_w23():
    # mostlyai-engine: threshold 5, Laplace scale 6/eps per column at eps = 1 (W23)
    p = 0.5 * math.exp(-(5 - 1) / 6)
    assert round(p, 3) == 0.257
    assert threshold(1 / 6, 1e-6) > 79  # the threshold its noise needs for delta = 1e-6
