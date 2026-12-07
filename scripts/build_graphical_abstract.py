"""Graphical abstract for the JISA submission, generated from committed results (no typed numbers).

    python scripts/build_graphical_abstract.py   ->  research/paper_tool/figures/graphical_abstract.{html,png,pdf}

JISA: at least 1328 px wide, longest side horizontal, readable at 13 cm. Rendered with headless Edge.
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "research" / "paper_tool" / "figures"
EDGE = next(p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.exists())


def facts() -> dict:
    b = json.loads((ROOT / "results/crc/w16b_indp.json").read_text(encoding="utf-8"))
    rb = json.loads((ROOT / "results/crc/release_bound.json").read_text(encoding="utf-8"))
    algs = b["by_algorithm"].values()
    top = max((r for r in rb["pooled"] if r["premise"] == "traced"), key=lambda r: r["delta_lb"])
    return dict(dp=sum(g["releases"] for g in algs), leak=sum(g["with_singleton"] for g in algs),
                top_lib=top["library"], top_alg=top["algorithm"].upper(), top_eps=f"{float(top['epsilon']):g}",
                top_delta=f"{top['delta_lb']:.3g}", top_col=top["column"])


def html(f: dict) -> str:
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size: 1600px 700px; margin: 0 }}
body{{margin:0;width:1600px;height:700px;font-family:"Segoe UI",Arial,sans-serif;color:#111;background:#fff}}
.w{{padding:40px 48px;box-sizing:border-box;height:700px;display:flex;flex-direction:column}}
h1{{font-size:40px;margin:0 0 26px;font-weight:800}}
.row{{display:flex;align-items:center;gap:0;flex:1}}
.box{{border:3px solid #111;border-radius:10px;padding:18px 20px;font-size:23px;line-height:1.35;width:250px;min-height:250px;box-sizing:border-box}}
.box b{{display:block;font-size:28px;margin-bottom:8px}}
.leak{{border-color:#b3261e;color:#b3261e}}
.arrow{{align-self:center;font-size:56px;padding:0 14px;color:#111}}
.res{{flex:1;margin-left:30px;min-height:420px;box-sizing:border-box;background:#111;color:#fff;border-radius:10px;padding:24px 28px;font-size:25px;line-height:1.4}}
.res .n{{font-size:46px;font-weight:800;display:block;margin:4px 0 2px}}
.res p{{margin:0 0 18px}}
.foot{{font-size:20px;color:#444;margin-top:18px}}
</style></head><body><div class="w">
<h1>A DP synthetic-data release can certify its own privacy violation</h1>
<div class="row">
  <div class="box"><b>Private table</b>One person holds a rare value (a code, an income)</div>
  <div class="arrow">&rarr;</div>
  <div class="box leak"><b>Domain read from the data</b>before the DP mechanism runs: the rare value enters the output vocabulary</div>
  <div class="arrow">&rarr;</div>
  <div class="box"><b>Release</b>Without that person the value could never appear, so its appearance bounds &delta; from below</div>
  <div class="res">
    <p><span class="n">{f['leak']} of {f['dp']}</span>published DP releases in the NIST CRC archive emit a code held by one person in their own source</p>
    <p><span class="n">&delta; &ge; {f['top_delta']}</span>certified from the releases alone ({f['top_lib']} {f['top_alg']}, &epsilon; = {f['top_eps']}); the library's default &delta; is 10<sup>&minus;9</sup></p>
  </div>
</div>
<div class="foot">plantedbench: black-box certified audit &middot; release-only bound &middot; CI check &middot; preregistered</div>
</div></body></html>"""


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    page = FIG / "graphical_abstract.html"
    page.write_text(html(facts()), encoding="utf-8")
    url = page.resolve().as_uri()
    common = [str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1"]
    subprocess.run(common + ["--window-size=1600,700", f"--screenshot={FIG / 'graphical_abstract.png'}", url],
                   check=True, capture_output=True, timeout=120)
    subprocess.run(common + ["--no-pdf-header-footer", f"--print-to-pdf={FIG / 'graphical_abstract.pdf'}", url],
                   check=True, capture_output=True, timeout=120)
    print("wrote", ", ".join(p.name for p in sorted(FIG.glob("graphical_abstract.*"))))


if __name__ == "__main__":
    main()
