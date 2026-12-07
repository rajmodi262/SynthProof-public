"""W27 analysis (docs/prereg/W27_metric_blindness.md): M1 by one-sided Mann-Whitney U, Bonferroni.
    .venv311/Scripts/python.exe scripts/analyse_w27.py   # writes results/w27/w27_summary.json
"""
import json
from pathlib import Path

from scipy.stats import mannwhitneyu

R = Path(__file__).resolve().parents[1] / "results" / "w27"
# +1: higher score = more private; -1: higher score = less private (a risk)
METRICS = {"dcr_baseline": 1, "dcr_overfitting": 1, "new_row_synthesis": 1,
           "anon_singling_out": -1, "anon_inference": -1}
TABLES = ("diabetes_diag", "crc_ma", "crc_tx")
ALPHA = 0.05 / (len(METRICS) * len(TABLES))


def main() -> None:
    rows = [json.loads(l) for l in (R / "metrics.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    man = [json.loads(l) for l in (R / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    tests, rejected = {}, 0
    for m, sign in METRICS.items():
        for t in TABLES:
            leak = [r[m] for r in rows if r["table"] == t and r["config"] == "sn_mst"]
            safe = [r[m] for r in rows if r["table"] == t and r["config"] == "sn_mst_public"]
            # one-sided: leaking releases scored LESS private than the certified-private ones
            alt = "less" if sign == 1 else "greater"
            p = float(mannwhitneyu(leak, safe, alternative=alt).pvalue) if leak and safe else None
            rej = p is not None and p < ALPHA
            rejected += rej
            mean = lambda v: sum(v) / len(v) if v else None  # noqa: E731
            tests[f"{m}|{t}"] = dict(n_leak=len(leak), n_safe=len(safe), mean_leak=mean(leak), mean_safe=mean(safe),
                                     min_leak=min(leak, default=None), max_leak=max(leak, default=None), p=p,
                                     separates=rej)
    present = {t: sum(x["target_in_release"] for x in man if x["table"] == t and x["config"] == "sn_mst") /
               max(1, sum(1 for x in man if x["table"] == t and x["config"] == "sn_mst")) for t in TABLES}
    complete = all(v["n_leak"] == 20 and v["n_safe"] == 20 for v in tests.values())
    out = dict(prereg="docs/prereg/W27_metric_blindness.md", alpha_bonferroni=ALPHA, tests=tests,
               leaking_releases_with_one_person_value=present,
               predictions=dict(M1="not tested" if not complete else ("held" if rejected == 0 else
                                f"did not hold ({rejected} of {len(tests)} separate)")))
    (R / "w27_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["predictions"]))


if __name__ == "__main__":
    main()
