"""Cost of each certified cell, from the committed run records (fits and wall-clock seconds).
Writes research/paper_tool/tables/cost.md. The comparison figure for tight auditing (about
10,000 trained models, Ganev et al., arXiv 2604.18352) is cited in the paper, not computed here.

    python scripts/build_cost_table.py
"""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "planted_bench"
OUT = ROOT / "research" / "paper_tool" / "tables" / "cost.md"
FILES = ["certified_audit_w14n.jsonl", "certified_audit_w14o.jsonl", "w15.jsonl", "w15_dpsynth.jsonl"]


def main() -> None:
    cost = defaultdict(lambda: dict(fits=0, failed=0, seconds=0.0))
    for name in FILES:
        f = RESULTS / name
        if not f.exists():
            continue
        for line in filter(str.strip, f.read_text(encoding="utf-8").splitlines()):
            r = json.loads(line)
            c = cost[(name.removesuffix(".jsonl"), r["cell"])]
            c["fits"] += 1
            c["failed"] += r.get("status") != "ran"
            c["seconds"] += float(r.get("seconds") or 0)
    rows = ["| Study | Cell | Fits | Failed | Total hours | Seconds per fit |", "|---|---|---|---|---|---|"]
    for (study, cell), c in sorted(cost.items()):
        rows.append(f"| {study} | {cell} | {c['fits']} | {c['failed']} | {c['seconds'] / 3600:.2f} "
                    f"| {c['seconds'] / max(c['fits'], 1):.1f} |")
    OUT.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"{len(cost)} cells -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
