"""One table of every preregistered prediction and its outcome, read from the committed result
files (never typed). Writes research/paper_tool/tables/prereg_record.tex and .md.

    python scripts/build_prereg_table.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "planted_bench"
OUT = ROOT / "research" / "paper_tool" / "tables"
STATUSES = {"held", "did not hold", "not testable"}


def rows() -> list:
    out = []
    for f in sorted(RESULTS.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for key in (k for k in d if k.startswith("predictions")):
            preds = d[key]
            if f.name == "w15_summary.json":  # counts per prediction, not one status
                preds = {k: f"{v['held']}/{v['tested']} held" for k, v in preds.items()
                         if isinstance(v, dict) and "held" in v}
            label = "" if key == "predictions" else key.removeprefix("predictions").strip("_")
            for pid, status in preds.items():
                assert f.name == "w15_summary.json" or status in STATUSES, (f.name, pid, status)
                out.append(dict(study=Path(d.get("prereg", f.stem)).stem, file=f.name,
                                variant=label, id=pid, status=status))
    return out


def main() -> None:
    rs = rows()
    OUT.mkdir(parents=True, exist_ok=True)
    md = ["| Study (prereg) | Result file | Variant | Prediction | Outcome |", "|---|---|---|---|---|"]
    md += [f"| {r['study']} | {r['file']} | {r['variant']} | {r['id']} | {r['status']} |" for r in rs]
    (OUT / "prereg_record.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    esc = lambda s: s.replace("_", r"\_")
    tex = [r"\begin{tabular}{llll}", r"\toprule", r"Study & Variant & Prediction & Outcome \\", r"\midrule"]
    tex += [f"{esc(r['study'])} & {esc(r['variant'])} & {r['id']} & {r['status']} \\\\" for r in rs]
    tex += [r"\bottomrule", r"\end{tabular}"]
    (OUT / "prereg_record.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    held = sum(r["status"] == "held" for r in rs)
    print(f"{len(rs)} predictions from {len({r['file'] for r in rs})} result files; {held} held")


if __name__ == "__main__":
    main()
