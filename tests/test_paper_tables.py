"""The W14c and W14d paper tables come from the committed results and state every outcome."""

import re

from scripts import build_paper_tables as bpt
from scripts.build_results_docs import adv_prediction_outcomes, eps_prediction_outcomes


def _rows(tex: str, prefix: str) -> dict:
    return {
        m.group(1): line for line in tex.splitlines() if (m := re.match(rf"({prefix}\d) & ", line))
    }


def test_the_paper_tables_are_registered_and_current():
    assert "channel_audit_eps.tex" in bpt.TABLES
    assert "channel_audit_adversary.tex" in bpt.TABLES
    for name in ("channel_audit_eps.tex", "channel_audit_adversary.tex"):
        committed = (bpt.OUT / name).read_text(encoding="utf-8")
        assert committed.endswith(bpt.TABLES[name]() + "\n"), f"{name} is stale"


def test_every_w14c_prediction_is_in_the_table_with_its_generated_verdict():
    rows = _rows(bpt.channel_audit_eps_table(), "F")
    _n, outcomes = eps_prediction_outcomes()
    assert sorted(rows) == [pid for pid, *_ in outcomes]
    for pid, _text, _result, held in outcomes:
        assert rows[pid].rstrip(" \\").endswith("held" if held else r"\textbf{did not hold}")


def test_every_w14d_prediction_is_in_the_table_and_a_failure_is_not_hidden():
    rows = _rows(bpt.channel_audit_adversary_table(), "G")
    _n, outcomes = adv_prediction_outcomes()
    assert sorted(rows) == [pid for pid, *_ in outcomes]
    for pid, _text, _result, held in outcomes:
        want = "reported" if held is None else ("held" if held else r"\textbf{did not hold}")
        assert rows[pid].rstrip(" \\").endswith(want)


def test_the_adversary_table_shows_both_adversaries_for_every_channel():
    tex = bpt.channel_audit_adversary_table()
    for key in bpt.ADV_KEYS:
        line = next(x for x in tex.splitlines() if x.startswith(key.replace("_", r"\_") + " & "))
        assert line.count(" / ") == len(bpt.ADV_CONFIGS) + 3  # GB / LR per config + tally
