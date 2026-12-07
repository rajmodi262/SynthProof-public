"""W14e evidence for the Catch Alice finale: copied from the committed result files, never typed.

Each figure the endpoint serves is checked against the JSON it is read from, so the console
cannot show a number the measurement did not produce; a server without the files answers 404.
"""

import json
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from synthproof.api.context import build_context
from synthproof.api.main import create_app
from synthproof.api.schemas import CrcEvidence
from synthproof.audit.crc_evidence import CRC_RESULTS, crc_evidence


def _raw():
    a = json.loads((CRC_RESULTS / "crc_channel_audit.json").read_text(encoding="utf-8"))
    r = json.loads((CRC_RESULTS / "smartnoise_repro.json").read_text(encoding="utf-8"))
    return a, r


def test_every_figure_is_the_result_files_own():
    a, r = _raw()
    ev = crc_evidence()
    s = a["summary"]
    assert ev["dp_releases"] == s["roles"]["dp"]["releases"]
    assert ev["row_count_exact"]["k"] == s["roles"]["dp"]["row_count_exact"]["k"]
    assert ev["seed_stated"]["k"] == s["seed"]["states_seed"]["k"]
    assert [(p["id"], p["held"]) for p in ev["predictions"]] == [
        (p["id"], p["held"]) for p in a["predictions"]
    ]
    for c in ev["income_copying_post_hoc"]:
        e = s["value_sets_post_hoc"]["dp: " + c["algorithm"]]["PINCP"]
        assert c["copying"] == e["copies_private_value_set"] > 0
        assert c["singletons_max"] == e["private_singletons_released_max"]
    d0 = r["default_path"][0]["release_income"]
    assert ev["repro_default"][0]["singletons_released"] == d0["private_singletons_released"]
    assert ev["repro_fix"][0]["singletons_released"] == (
        r["public_range_fix"][0]["release_income"]["private_singletons_released"]
    )


def test_only_dp_releases_are_listed_as_copying():
    ev = crc_evidence()
    assert ev["income_copying_post_hoc"]
    assert all(
        not c["algorithm"].startswith(("dp:", "non_dp:")) for c in ev["income_copying_post_hoc"]
    )


def test_missing_result_files_give_none(tmp_path: Path):
    assert crc_evidence(tmp_path) is None
    shutil.copy(CRC_RESULTS / "crc_channel_audit.json", tmp_path)
    assert crc_evidence(tmp_path) is None  # the reproduction file is required too


def test_the_endpoint_serves_the_evidence():
    res = TestClient(create_app(build_context({}), env={})).get("/api/alice/real-releases")
    assert res.status_code == 200
    assert res.json() == crc_evidence()


def _seeds_raw():
    return json.loads((CRC_RESULTS / "smartnoise_repro_seeds.json").read_text(encoding="utf-8"))


def test_per_algorithm_rows_are_the_summary_algorithms():
    a, _ = _raw()
    s = a["summary"]
    ev = crc_evidence()
    expected = [
        (
            x["library"],
            x["algorithm"],
            x["releases"],
            (x["row_count_exact"]["k"], x["row_count_exact"]["n"]),
            (x["discloses_rare_extreme"]["k"], x["discloses_rare_extreme"]["n"]),
            (x["chance_rare"]["k"], x["chance_rare"]["n"]),
        )
        for x in s["algorithms"].values()
    ]
    got = [
        (
            r["library"],
            r["algorithm"],
            r["releases"],
            (r["row_count_exact"]["k"], r["row_count_exact"]["n"]),
            (r["rare_extreme"]["k"], r["rare_extreme"]["n"]),
            (r["chance_rare"]["k"], r["chance_rare"]["n"]),
        )
        for r in ev["per_algorithm"]
    ]
    assert got and got == expected  # same rows, same order
    # summary.algorithms covers the DP releases only: a re-run that adds non-DP rows fails here.
    assert sum(r["releases"] for r in ev["per_algorithm"]) == s["roles"]["dp"]["releases"]
    assert ev["algorithms"] == len(ev["per_algorithm"])


def test_seed_ranges_are_the_seed_files_min_and_max():
    raw = _seeds_raw()
    ev = crc_evidence()
    rs = ev["repro_seeds"]
    assert rs is not None
    assert rs["seeds"] == len(raw["seeds"])
    assert rs["library"] == f"smartnoise-synth {raw['smartnoise_synth']}"
    assert rs["source"] in ev["sources"]
    expected = []
    for arm, key in (("default", "default_path"), ("public_range_fix", "public_range_fix")):
        for a in raw[key]:
            inc = [r["release_income"] for r in a["runs"]]
            released = [r["private_singletons_released"] for r in inc]
            singles = {r["private_singletons"] for r in inc}
            assert len(singles) == 1, f"{arm} eps {a['epsilon']}: private_singletons varies"
            expected.append(
                {
                    "arm": arm,
                    "epsilon": a["epsilon"],
                    "runs": len(inc),
                    "singletons_released_min": min(released),
                    "singletons_released_max": max(released),
                    "singletons": next(iter(singles)),
                    "max_released": {
                        "k": sum(1 for r in inc if r["private_max_released"]),
                        "n": len(inc),
                    },
                }
            )
    assert rs["arms"] == expected
    assert {a["arm"] for a in rs["arms"]} == {"default", "public_range_fix"}


def test_the_seed_file_is_optional(tmp_path: Path):
    shutil.copy(CRC_RESULTS / "crc_channel_audit.json", tmp_path)
    shutil.copy(CRC_RESULTS / "smartnoise_repro.json", tmp_path)
    ev = crc_evidence(tmp_path)
    assert ev is not None
    assert ev["repro_seeds"] is None
    assert ev["per_algorithm"]
    assert not any("seeds" in src for src in ev["sources"])
    # The endpoint's schema accepts the response without the seeds file.
    assert CrcEvidence.model_validate(ev).repro_seeds is None


def _with_seeds(tmp_path: Path, seeds_text: str) -> Path:
    shutil.copy(CRC_RESULTS / "crc_channel_audit.json", tmp_path)
    shutil.copy(CRC_RESULTS / "smartnoise_repro.json", tmp_path)
    (tmp_path / "smartnoise_repro_seeds.json").write_text(seeds_text, encoding="utf-8")
    return tmp_path


def _malformed_seeds():
    """Seeds files a partial or reshaped re-run could leave behind (F4 review)."""
    raw = _seeds_raw()
    no_fix = {k: v for k, v in raw.items() if k != "public_range_fix"}
    no_income = json.loads(json.dumps(raw))
    del no_income["default_path"][0]["runs"][0]["release_income"]
    varying = json.loads(json.dumps(raw))
    varying["default_path"][0]["runs"][0]["release_income"]["private_singletons"] += 1
    return {
        "truncated": json.dumps(raw)[:200],
        "missing public_range_fix": json.dumps(no_fix),
        "missing release_income": json.dumps(no_income),
        "private_singletons differs": json.dumps(varying),
        "a list, not an object": "[]",
    }


def test_a_malformed_seed_file_never_hides_the_preregistered_evidence(tmp_path: Path):
    good = crc_evidence()
    for name, text in _malformed_seeds().items():
        d = tmp_path / name.replace(" ", "_").replace(",", "")
        d.mkdir()
        root = _with_seeds(d, text)
        ev = crc_evidence(root)
        assert ev is not None, name
        assert ev["repro_seeds"] is None, name
        assert not any("seeds" in src for src in ev["sources"]), name
        # The rest is served unchanged, and the response says the seeds file could not be read.
        assert ev["per_algorithm"] == good["per_algorithm"], name
        assert ev["repro_default"] == good["repro_default"], name
        assert ev["dp_releases"] == good["dp_releases"], name
        assert "smartnoise_repro_seeds.json" in (ev["repro_seeds_error"] or ""), name
        assert CrcEvidence.model_validate(ev).repro_seeds is None, name


def test_a_readable_seed_file_reports_no_error():
    ev = crc_evidence()
    assert ev["repro_seeds"] is not None
    assert ev["repro_seeds_error"] is None


def test_the_endpoint_answers_200_with_a_malformed_seed_file(tmp_path: Path, monkeypatch):
    import synthproof.audit.crc_evidence as mod

    root = _with_seeds(tmp_path, "{not json")
    monkeypatch.setattr(mod, "CRC_RESULTS", root)
    mod.cached_crc_evidence.cache_clear()
    try:
        res = TestClient(create_app(build_context({}), env={})).get("/api/alice/real-releases")
        assert res.status_code == 200
        body = res.json()
        assert body["repro_seeds"] is None
        assert body["per_algorithm"]
        assert "smartnoise_repro_seeds.json" in body["repro_seeds_error"]
    finally:
        mod.cached_crc_evidence.cache_clear()


def test_the_membership_test_is_the_w14f_result_files_own():
    d = json.loads((CRC_RESULTS / "smartnoise_eps_audit.json").read_text(encoding="utf-8"))
    m = crc_evidence()["membership_test"]
    assert m["rows"] == d["rows_in_table"] and m["targets"] == len(d["targets"])
    assert len(m["arms"]) == len(d["arms"])
    for got, src in zip(m["arms"], d["arms"], strict=True):
        assert got["appears_in"] == {"k": src["x_in"], "n": src["n_in"]}
        assert got["appears_out"] == {"k": src["x_out"], "n": src["n_out"]}
        assert got["eps_lower_bound"] == src["eps_lb"]
        assert got["eps_ceiling"] == src["eps_lb_ceiling"]
        assert got["delta_needed"] == src["structural_delta_bound"]
    assert {p["id"]: p["outcome"] for p in m["predictions"]} == d["predictions"]


def test_the_cross_library_section_is_the_w14g_result_files_own():
    path = CRC_RESULTS.parent / "cross_library" / "cross_library_defaults.json"
    d = json.loads(path.read_text(encoding="utf-8"))
    c = crc_evidence()["cross_library"]
    assert c["cells_ran"] == d["headline"]["cells_that_ran"]
    assert c["cells_copying"] == d["headline"]["cells_copying"]
    assert c["decoy_hits"] == d["headline"]["control_other_table_hits"]
    assert [(x["algorithm"], x["classification"]) for x in c["cells"]] == [
        (x["cell"], x["classification"]) for x in d["cells"]
    ]
    assert {p["id"]: p["outcome"] for p in c["predictions"]} == d["predictions"]


def test_the_new_sections_are_optional_and_an_unreadable_file_is_named(tmp_path: Path):
    for name in ("crc_channel_audit.json", "smartnoise_repro.json"):
        shutil.copy(CRC_RESULTS / name, tmp_path)
    ev = crc_evidence(tmp_path)
    assert ev["membership_test"] is None and ev["membership_test_error"] is None
    assert ev["cross_library"] is None and ev["cross_library_error"] is None
    (tmp_path / "smartnoise_eps_audit.json").write_text("{not json", encoding="utf-8")
    ev = crc_evidence(tmp_path)
    assert ev["membership_test"] is None
    assert "smartnoise_eps_audit.json" in ev["membership_test_error"]
