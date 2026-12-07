"""W26 analysis (docs/prereg/W26_dp_domain.md + A1): F1-F3.

    .venv311/Scripts/python.exe scripts/analyse_w26.py   # writes results/w26/w26_summary.json
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_w15 as a15  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results" / "w26"


def load(name: str) -> list:
    f = R / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []


def main() -> None:
    out = a15.analyse(load("w26.jsonl") + load("w26_d.jsonl"))
    out["prereg"] = "docs/prereg/W26_dp_domain.md"
    out.pop("predictions")
    for s in out["cells"].values():
        s.pop("num", None)
    proved = {k: s for k, s in out["cells"].items() if s["role"] == "control" and s["tested"]}
    held = lambda ok: "held" if ok else "did not hold"  # noqa: E731
    # F2 counts appearances among completed runs only (a failed run releases nothing)
    appeared = {k: s["cat"]["x0_completed"] + sum(
        bool(r.get("appeared_cat")) for r in load("w26.jsonl") + load("w26_d.jsonl")
        if r["cell"] == k and r["included"] and r["status"] == "ran") for k, s in proved.items()}
    util = defaultdict(list)
    for u in load("w26_utility.jsonl"):
        util[(u["table"], u["pipeline"], u["eps_d"])].append(u)
    mean = lambda rows, k: sum(r[k] for r in rows) / len(rows)  # noqa: E731
    f3 = {}
    for t in ("diabetes_diag", "crc_ma", "crc_tx"):
        pub, dp = util.get((t, "sn_mst_public", None)), util.get((t, "sn_mst_dpdom", 0.1))
        if pub and dp:
            f3[t] = dict(public=mean(pub, "tvd1_others"), dpdom=mean(dp, "tvd1_others"),
                         diff=mean(dp, "tvd1_others") - mean(pub, "tvd1_others"))
    out["predictions"] = dict(
        F1=dict(tested=len(proved), held=sum(s["cat"]["delta_lb_eps1"] == 0.0 for s in proved.values())),
        F2=dict(tested=len(proved), held=sum(v == 0 for v in appeared.values()), appearances=appeared),
        F3=dict(per_table=f3, verdict=held(len(f3) == 3 and all(abs(v["diff"]) <= 0.05 for v in f3.values()))
                if f3 else "not tested"),
    )
    out["utility"] = {f"{t}|{p}|{e}": {k: mean(v, k) for k in ("tvd1_others", "tvd1_target", "tvd2_mean",
                                                              "recoded_share", "kept")}
                      for (t, p, e), v in sorted(util.items(), key=str)}
    (R / "w26_summary.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out["predictions"]))


if __name__ == "__main__":
    main()
