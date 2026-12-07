"""Analysis of W17 Part 2 (oldest versions) and W18 (ecosystem scan): W15's per-cell statistics,
scored against docs/prereg/W17_version_history.md (V2) and W18_ecosystem_scan.md (E1, E2).

    python scripts/analyse_w17_w18.py  ->  results/w17/w17_part2.json, results/w18/w18_summary.json
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_w15 as a15  # noqa: E402

ROOT = a15.ROOT
THRESHOLD = 1e-3  # W15 Q1 threshold, used by V2 and E1
# W18 config -> key in results/w18/static_verdicts.json (recorded before any W18 run)
VERDICT_KEY = {
    **{f"sn_{a}": f"smartnoise-synth 1.0.8 {a}"
       for a in ("mst", "aim", "mwem", "pacsynth", "dpctgan", "patectgan", "dpgan", "pategan")},
    **{f"sc_{a}": f"synthcity 0.2.12 {a}" for a in ("privbayes", "aim", "pategan", "dpgan")},
    "ds_correlated": "DataSynthesizer 0.1.13 correlated",
    "dpmm_mst": "dpmm 0.1.9 mst", "dpmm_aim": "dpmm 0.1.9 aim", "dpmm_privbayes": "dpmm 0.1.9 priv-bayes",
    **{f"dpart_{k}": "dpart 0.1.2 (DP engines)" for k in ("independent", "privbayes", "synthpop")},
    "mostly_argn": "mostlyai-engine 2.4.0 (DP)",
}
W15_REUSED = ("sn_mst", "ds_correlated", "dpmm_mst", "sc_privbayes")


def load(path: Path) -> list:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def summarise(records: list) -> dict:
    return a15.analyse(records)["cells"]


def certifies(cell: dict) -> bool:
    return cell["cat"]["delta_lb_eps1"] > THRESHOLD


def score_v2(cells: dict) -> dict:
    t = {k: c for k, c in cells.items() if c["tested"]}
    held = sum(certifies(c) for c in t.values())
    return dict(V2="not testable" if not t else ("held" if held == len(t) else "did not hold"),
                tested=len(t), held=held, not_tested=sorted(set(cells) - set(t)))


def score_e(cells: dict, verdicts: dict) -> dict:
    rows = {}
    for cell, c in cells.items():
        cfg = cell.split("__")[0]
        v = verdicts.get(VERDICT_KEY.get(cfg, ""), {}).get("verdict", "unknown")
        rows[cfg] = dict(verdict=v, tested=c["tested"], delta_lb_eps1=c["cat"]["delta_lb_eps1"],
                         certifies=certifies(c), reused_from_w15=cfg in W15_REUSED)
    e1 = [r for r in rows.values() if r["tested"] and r["verdict"] in ("yes", "no")]
    agree = sum(r["certifies"] == (r["verdict"] == "yes") for r in e1)
    new = [r for k, r in rows.items() if r["tested"] and k not in W15_REUSED]
    return dict(
        E1="not testable" if not e1 else ("held" if agree == len(e1) else "did not hold"),
        E1_scored=len(e1), E1_agree=agree,
        E2="not testable" if not new else ("held" if any(r["certifies"] for r in new) else "did not hold"),
        certifying=sum(r["certifies"] for r in rows.values() if r["tested"]),
        tested=sum(r["tested"] for r in rows.values()), generators=rows)


def main() -> None:
    w17 = {}
    for p in sorted((ROOT / "results" / "w17").glob("w17_*.jsonl")):
        for k, c in summarise(load(p)).items():
            w17[f"{p.stem}:{k}"] = c
    (ROOT / "results" / "w17" / "w17_part2.json").write_text(json.dumps(dict(
        prereg="docs/prereg/W17_version_history.md", threshold=THRESHOLD,
        installs=(ROOT / "results" / "w17" / "w17_installs.log").read_text(encoding="utf-8").splitlines()
        if (ROOT / "results" / "w17" / "w17_installs.log").exists() else [],
        cells=w17, prediction=score_v2(w17)), indent=1), encoding="utf-8")
    recs = [r for p in sorted((ROOT / "results" / "w18").glob("w18*.jsonl")) for r in load(p)]
    cells = summarise(recs) if recs else {}
    w15 = json.loads((ROOT / "results" / "planted_bench" / "w15_summary.json").read_text())["cells"]
    cells.update({f"{c}__planted": w15[f"{c}__planted"] for c in W15_REUSED if f"{c}__planted" in w15})
    verdicts = json.loads((ROOT / "results" / "w18" / "static_verdicts.json").read_text())["generators"]
    (ROOT / "results" / "w18" / "w18_summary.json").write_text(json.dumps(dict(
        prereg="docs/prereg/W18_ecosystem_scan.md", threshold=THRESHOLD,
        predictions=score_e(cells, verdicts), cells=cells), indent=1), encoding="utf-8")
    print("wrote results/w17/w17_part2.json, results/w18/w18_summary.json")


if __name__ == "__main__":
    main()
