"""One command for the JISA submission: regenerate, build, export figures, check, and pack.

    python build_jisa.py

Produces jisa.pdf, figures/Figure_*.pdf, and dist/jisa_submission.zip (the editable LaTeX
sources Elsevier asks for: jisa.tex, jisa.bbl, refs.bib, tables/, figures/). Then runs
check_jisa.py.
"""
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(*cmd):
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, errors="replace")
    if r.returncode and cmd[0] != "pdflatex":
        sys.exit(f"failed: {' '.join(cmd)}\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
    return r


run(sys.executable, "make_jisa.py")
for step in (["pdflatex", "-interaction=nonstopmode", "jisa"], ["bibtex", "jisa"],
             ["pdflatex", "-interaction=nonstopmode", "jisa"], ["pdflatex", "-interaction=nonstopmode", "jisa"]):
    run(*step)
if not (HERE / "jisa.pdf").exists():
    sys.exit("jisa.pdf was not produced; see jisa.log")
for step in (["pdflatex", "-interaction=nonstopmode", "jisa_supplementary"], ["bibtex", "jisa_supplementary"],
             ["pdflatex", "-interaction=nonstopmode", "jisa_supplementary"],
             ["pdflatex", "-interaction=nonstopmode", "jisa_supplementary"]):  # the supplement cites three works
    run(*step)
if not (HERE / "jisa_supplementary.pdf").exists():
    sys.exit("jisa_supplementary.pdf was not produced; see jisa_supplementary.log")
for fig in sorted((HERE / "figures").glob("Figure_*.tex")):
    run("pdflatex", "-interaction=nonstopmode", "-output-directory", "figures", f"figures/{fig.name}")
    if not fig.with_suffix(".pdf").exists():
        sys.exit(f"{fig.name} did not build; see figures/{fig.stem}.log")

dist = HERE / "dist"
dist.mkdir(exist_ok=True)
files = ["jisa.tex", "jisa.bbl", "refs.bib", "jisa.pdf", "jisa_supplementary.tex", "jisa_supplementary.bbl",
         "jisa_supplementary.pdf"]
files += [str(p.relative_to(HERE)).replace("\\", "/") for p in sorted((HERE / "tables").iterdir()) if p.is_file()]
files += [str(p.relative_to(HERE)).replace("\\", "/") for p in sorted((HERE / "figures").glob("Figure_*.*"))
          if p.suffix in (".tex", ".pdf")]
# No graphical abstract: Elsevier (policy of June 2026) forbids general-purpose AI tools for it, and ours was AI-made.
for extra in ("jisa_highlights.txt", "jisa_highlights.docx", "jisa_declaration_of_competing_interest.docx"):
    if (HERE / extra).exists():
        files.append(extra)
with zipfile.ZipFile(dist / "jisa_submission.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        z.write(HERE / f, f)
print(f"packed {len(files)} files -> dist/jisa_submission.zip\n")

sys.exit(subprocess.run([sys.executable, "check_jisa.py"], cwd=HERE).returncode)
