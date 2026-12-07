"""W14e detector logic on toy tables: what counts as an informative, rare, reproduced extreme."""

import pandas as pd

from scripts import run_crc_channel_audit as crc

DICT = {
    "AGEP": {"values": {"min": 0, "max": 99}},
    "NOC": {"values": {"N": "n/a", "0": "none", "min": 1, "max": 19}},
    "PWGTP": {"values": {"min": 1, "max": 9999}},
}


def test_public_range_includes_numeric_codes_but_not_text_codes():
    assert crc.public_range(DICT["NOC"]) == (0.0, 19.0)
    assert crc.public_range(DICT["AGEP"]) == (0.0, 99.0)


def test_only_extremes_that_differ_from_the_public_bound_are_informative():
    t = pd.DataFrame({"AGEP": [0, 40, 94], "NOC": ["N", "0", "5"], "PWGTP": [2, 3, 661]})
    ex = crc.informative_extremes(t, DICT)
    assert ("AGEP", "min") not in ex  # 0 is the public minimum: says nothing
    assert ex[("AGEP", "max")] == {"value": 94.0, "public_bound": 99.0, "holders": 1}
    assert ("NOC", "min") not in ex  # the code 0 widens the public range
    assert ex[("NOC", "max")]["value"] == 5.0
    assert ex[("PWGTP", "min")]["value"] == 2.0


def test_a_release_that_copies_the_private_maximum_is_flagged_and_one_inside_is_not():
    ex = {("PWGTP", "max"): {"value": 661.0, "public_bound": 9999.0, "holders": 1}}
    leaky = pd.DataFrame({"PWGTP": [5, 661]})
    sound = pd.DataFrame({"PWGTP": [5, 660]})
    hits = crc._matches(leaky, ex)
    assert hits == [{"column": "PWGTP", "side": "max", "value": 661.0, "holders": 1}]
    assert crc._rare(hits)
    assert crc._matches(sound, ex) == []


def test_chance_control_skips_values_that_are_also_the_releases_own_extreme():
    own = {("AGEP", "max"): {"value": 94.0, "public_bound": 99.0, "holders": 3}}
    other = {("AGEP", "max"): {"value": 94.0, "public_bound": 99.0, "holders": 1}}
    release = pd.DataFrame({"AGEP": [10, 94]})
    assert crc._matches(release, other, skip=own) == []
    other2 = {("AGEP", "max"): {"value": 92.0, "public_bound": 99.0, "holders": 1}}
    assert crc._matches(pd.DataFrame({"AGEP": [10, 92]}), other2, skip=own)


def test_a_common_extreme_is_reproduced_but_not_rare():
    hits = [{"column": "AGEP", "side": "max", "value": 94.0, "holders": 74}]
    assert not crc._rare(hits)
