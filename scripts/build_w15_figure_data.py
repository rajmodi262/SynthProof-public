"""Data for two pgfplots figures (same pattern as tables/sweep_plot.dat):
  ceiling_curve.dat     eps_max(r) of one-run auditing, r = guesses (THEORY_W15.md Prop. 4)
  w15_delta_curves.dat  delta_LB(eps) per W15 cell, categorical channel (when the summary exists)

    python scripts/build_w15_figure_data.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from plantedbench import audit  # noqa: E402

TABLES = ROOT / "research" / "paper_tool" / "tables"
SUMMARY = ROOT / "results" / "planted_bench" / "w15_summary.json"


def main() -> None:
    rs = sorted({int(round(10 ** (i / 20))) for i in range(0, 81)})  # 1 .. 10,000, log-spaced
    lines = ["r eps_max"] + [f"{r} {audit.ceiling(r):.6f}" for r in rs]
    (TABLES / "ceiling_curve.dat").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"ceiling_curve.dat: {len(rs)} points")
    if not SUMMARY.exists():
        print("w15_summary.json not found yet: delta curves skipped")
        return
    cells = json.loads(SUMMARY.read_text(encoding="utf-8"))["cells"]
    names = [c for c in cells if cells[c]["tested"]]
    grid = [e for e, _ in cells[names[0]]["cat"]["curve"]] if names else []
    out = ["eps " + " ".join(n.replace("__", "_") for n in names)]
    for i, e in enumerate(grid):
        out.append(f"{e} " + " ".join(f"{cells[n]['cat']['curve'][i][1]:.6g}" for n in names))
    (TABLES / "w15_delta_curves.dat").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"w15_delta_curves.dat: {len(names)} tested cells")


if __name__ == "__main__":
    main()
