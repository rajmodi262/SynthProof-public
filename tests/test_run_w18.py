"""W18 runner wiring on a fake generator: configs reach run_w15.run_cell and records are written."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("run_w18", SCRIPTS / "run_w18.py")
w18 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w18)


@pytest.mark.skipif(not (w18.w15.BASES / "planted.csv").exists(), reason="W15 base tables not built")
def test_fake_generator_runs_through_w15_protocol(tmp_path, monkeypatch):
    w18.install()
    w18.CONFIGS["fake_copy"] = ("derived", "fake", "copy")
    w18.w14g.RUNNERS["fake"] = lambda algo, path, seed, d, p: {
        "release": __import__("pandas").read_csv(path), "note": {}}
    rec = tmp_path / "w18_fake.jsonl"
    code = w18.w15.run_cell("fake_copy__planted", 6, rec)
    rows = [json.loads(x) for x in rec.read_text().splitlines()]
    assert code == 3 and len(rows) == 6
    assert all(r["status"] == "ran" for r in rows)
    # a generator that copies its input releases the canary token exactly when it was included
    assert all(r["appeared_cat"] == r["included"] for r in rows)


def test_cells_are_planted_only_and_exclude_w15_configs():
    assert all(c.endswith("__planted") for c in w18.CELLS)
    assert not {"sn_mst", "dpmm_mst", "sc_privbayes", "ds_correlated"} & set(w18.CONFIGS)


def _cell(tested, dlb):
    return dict(tested=tested, cat=dict(delta_lb_eps1=dlb))


def test_e1_e2_and_v2_scoring():
    spec = importlib.util.spec_from_file_location("an", SCRIPTS / "analyse_w17_w18.py")
    an = importlib.util.module_from_spec(spec); spec.loader.exec_module(an)
    v = {"smartnoise-synth 1.0.8 aim": {"verdict": "yes"}, "mostlyai-engine 2.4.0 (DP)": {"verdict": "no"},
         "smartnoise-synth 1.0.8 mst": {"verdict": "yes"}}
    s = an.score_e({"sn_aim__planted": _cell(True, 0.5), "mostly_argn__planted": _cell(True, 0.0),
                    "sn_mst__planted": _cell(True, 0.8)}, v)
    assert s["E1"] == "held" and s["E1_scored"] == 3 and s["E2"] == "held"
    s = an.score_e({"mostly_argn__planted": _cell(True, 0.2)}, v)
    assert s["E1"] == "did not hold" and s["E2"] == "held"
    s = an.score_e({"sn_aim__planted": _cell(False, 0.9), "sn_mst__planted": _cell(True, 0.8)}, v)
    assert s["E2"] == "not testable" and s["E1_scored"] == 1  # W15 reuse never counts for E2
    assert an.score_v2({"a": _cell(True, 0.5), "b": _cell(False, 0.0)})["V2"] == "held"
    assert an.score_v2({"a": _cell(True, 1e-4)})["V2"] == "did not hold"
    assert an.score_v2({"a": _cell(False, 0.5)})["V2"] == "not testable"
