"""W20 analysis (docs/prereg/W20_repair_across_libraries.md): R1-R3 from results/w20/w20.jsonl
and W15's committed summary. Written before any W20 outcome was read."""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from analyse_w15 import ALPHA, counts, delta_lb, lower, upper  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / "results/w20/w20.jsonl"
REC_A1 = ROOT / "results/w20/w20_a1.jsonl"  # prereg amendment A1
A1_CELLS = {"ds_correlated_public__texas"}
W15 = ROOT / "results/planted_bench/w15_summary.json"
OUT = ROOT / "results/w20/w20_summary.json"
MIN_COMPLETED, R2_MAX = 90, 0.35
PAIR = {"dpmm_mst_public__planted": "dpmm_mst__planted",
        "ds_correlated_public__planted": "ds_correlated__planted"}


def upper_counts(runs: list, channel: str) -> dict:
    """R2 scoring: failed runs count A=1 if included, A=0 if excluded (conservative for an upper bound)."""
    c = dict(n1=0, x1=0, n0=0, x0=0)
    for r in runs:
        failed = r["status"] != "ran"
        a = r["included"] if failed else bool(r[f"appeared_{channel}"])
        side = "1" if r["included"] else "0"
        c["n" + side] += 1
        c["x" + side] += a
    return c


def cell(runs: list) -> dict:
    out = dict(runs=len(runs), completed=sum(r["status"] == "ran" for r in runs))
    out["tested"] = out["completed"] >= MIN_COMPLETED
    c = counts(runs, "cat")
    l1, u0 = lower(c["x1"], c["n1"], ALPHA / 2), upper(c["x0"], c["n0"], ALPHA / 2)
    cu = upper_counts(runs, "cat")
    u1, l0 = upper(cu["x1"], cu["n1"], ALPHA / 2), lower(cu["x0"], cu["n0"], ALPHA / 2)
    out["cat"] = dict(**c, L1=l1, U0=u0, delta_lb_eps1=delta_lb(l1, u0, 1.0),
                      adv_lb=max(0.0, l1 - u0), U1=u1, L0=l0, adv_ub=u1 - l0)
    return out


def analyse(records: list, w15: dict) -> dict:
    by = defaultdict(list)
    for r in records:  # first record of a run wins, as in run_w15
        if r["run"] not in {x["run"] for x in by[r["cell"]]}:
            by[r["cell"]].append(r)
    cells = {k: cell(v) for k, v in sorted(by.items())}
    tested = [k for k, v in cells.items() if v["tested"]]
    pred = dict(
        R1=dict(tested=len(tested), held=sum(cells[k]["cat"]["delta_lb_eps1"] == 0 for k in tested)),
        R2=dict(tested=len(tested), held=sum(cells[k]["cat"]["adv_ub"] <= R2_MAX for k in tested)),
        R3={})
    for pub, der in PAIR.items():
        if pub in cells and cells[pub]["tested"] and w15["cells"][der]["tested"]:
            d = w15["cells"][der]["cat"]
            pred["R3"][pub] = dict(derived_adv_lb=max(0.0, d["L1"] - d["U0"]),
                                   public_adv_ub=cells[pub]["cat"]["adv_ub"],
                                   held=max(0.0, d["L1"] - d["U0"]) > cells[pub]["cat"]["adv_ub"])
        else:
            pred["R3"][pub] = "not testable"
    return dict(prereg="docs/prereg/W20_repair_across_libraries.md", alpha=ALPHA,
                cells=cells, predictions=pred)


def merge_a1(recs: list, a1: list) -> tuple:
    """A1: for A1_CELLS only the rerun records count; the original ones are superseded."""
    kept = [r for r in recs if r["cell"] not in A1_CELLS]
    return kept + [r for r in a1 if r["cell"] in A1_CELLS], len(recs) - len(kept)


def read(p: Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def main() -> None:
    recs, superseded = merge_a1(read(REC), read(REC_A1))
    s = analyse(recs, json.loads(W15.read_text(encoding="utf-8")))
    s["amendment_A1"] = dict(cells=sorted(A1_CELLS), superseded_records=superseded)
    OUT.write_text(json.dumps(s, indent=1))
    print(json.dumps(s["predictions"], indent=1))


if __name__ == "__main__":
    main()
