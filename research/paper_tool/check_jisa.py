"""Submission-readiness check for the JISA (Elsevier) version of the tool paper.

Rules come from JISA's Guide for Authors (sciencedirect.com, read 2026-11-18). This script only
measures; it changes nothing. Run after build_jisa:

    python check_jisa.py        # prints PASS / FAIL / TODO per rule; exit 1 if any FAIL
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
tex = (HERE / "jisa.tex").read_text(encoding="utf-8")
log = (HERE / "jisa.log").read_text(encoding="latin-1") if (HERE / "jisa.log").exists() else ""
macros = dict(re.findall(r"\\newcommand\{\\(\w+)\}\{([^}]*)\}", (HERE / "tables/numbers.tex").read_text(encoding="utf-8")))

rows = []


def rule(status, name, detail=""):
    rows.append((status, name, detail))


def plain(latex):
    """Rough plain text: expand number macros, drop commands and maths markup."""
    t = re.sub(r"\\(\w+)\{\}", lambda m: macros.get(m.group(1), m.group(0)), latex)
    t = re.sub(r"%.*", "", t)
    t = re.sub(r"\\textsc\{([^}]*)\}", r"\1", t)
    t = re.sub(r"\$[^$]*\$", "X", t)
    t = re.sub(r"\\[a-zA-Z]+", " ", t)
    return re.sub(r"[{}~]", " ", t)


abstract = tex.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0]
n = len(plain(abstract).split())
rule("PASS" if n <= 250 else "FAIL", "Abstract at most 250 words", f"{n} words")

kw = tex.split(r"\begin{keyword}")[1].split(r"\end{keyword}")[0].split(r"\sep")
rule("PASS" if 1 <= len(kw) <= 7 else "FAIL", "Keywords 1 to 7", f"{len(kw)} keywords")

hl = HERE / "jisa_highlights.txt"
if not hl.exists():
    rule("TODO", "Highlights file (3-5 bullets, max 85 characters each)", "jisa_highlights.txt not written yet (authors)")
else:
    bullets = [l.strip().lstrip("-• ").strip() for l in hl.read_text(encoding="utf-8").splitlines() if l.strip()]
    long = [b for b in bullets if len(b) > 85]
    ok = 3 <= len(bullets) <= 5 and not long
    rule("PASS" if ok else "FAIL", "Highlights 3-5 bullets, max 85 characters",
         f"{len(bullets)} bullets" + (f"; too long: {[len(b) for b in long]}" if long else ""))

for heading in ("Data availability",
                "Declaration of generative AI and AI-assisted technologies in the manuscript preparation process"):
    rule("PASS" if heading in tex else "FAIL", f"Section '{heading[:40]}...'" if len(heading) > 40 else f"Section '{heading}'")

ai = tex.split("manuscript preparation process}")[1][:1500] if "manuscript preparation process}" in tex else ""
rule("PASS" if "take(s) full responsibility" in ai or "take full responsibility for the content of the published article" in ai
     else "TODO", "AI declaration uses Elsevier's template sentence",
     "\"During the preparation of this work the author(s) used [TOOL] to [REASON]. ... take(s) full responsibility "
     "for the content of the published article.\" (authors)")

for heading, why in (("CRediT", "CRediT author statement (authors)"),
                     ("Funding", "funding statement, or 'no funding' (authors)"),
                     ("Acknowledgements", "acknowledgements before the references, if any (authors)")):
    rule("PASS" if re.search(rf"\\section\*?\{{[^}}]*{heading}", tex) else "TODO", f"Section: {heading}", why)
ci = HERE / "jisa_declaration_of_competing_interest.docx"
rule("PASS" if ci.exists() else "TODO", "Declaration of competing interest",
     ci.name if ci.exists() else "separate .docx (Elsevier's declarations tool or the standard sentence)")

body = tex.split(r"\end{frontmatter}")[1]
for phrase, why in (("supplementary material", "Availability still describes the CODASPY upload"),
                    ("anonymi", "leftover anonymity wording"), ("CODASPY", "conference name left in"),
                    ("HotCRP", "conference system named")):
    hits = [l for l in body.splitlines() if phrase.lower() in l.lower() and not l.lstrip().startswith("%")]
    rule("FAIL" if hits else "PASS", f"No '{phrase}' in the text", why if hits else "")

over = re.findall(r"Overfull \\hbox \(([\d.]+)pt", log)
big = [float(o) for o in over if float(o) > 1.0]
rule("PASS" if not big else "FAIL", "Nothing past the margin", f"{len(big)} overfull lines" if big else "")
rule("PASS" if "undefined" not in log.lower() else "FAIL", "All references and citations resolve")
pages = re.search(r"Output written on jisa\.pdf \((\d+) pages", log)
rule("PASS" if pages else "FAIL", "PDF builds", f"{pages.group(1)} pages" if pages else "no jisa.pdf in log")

figs = sorted((HERE / "figures").glob("Figure_*.pdf"))
rule("PASS" if len(figs) == 5 else "FAIL", "Each figure as its own file", ", ".join(f.name for f in figs))

bib = (HERE / "refs.bib").read_text(encoding="utf-8")
published = re.findall(r"@(article|inproceedings)\{(\w+),(.*?)\n\}", bib, re.S)
nodoi = [k for _, k, b in published if "doi" not in b.lower() and "url" not in b.lower()]  # USENIX has no DOIs
rule("PASS" if not nodoi else "TODO", "DOIs on published references",
     ("missing: " + ", ".join(nodoi) + " (verify at source before adding)") if nodoi else "")

w = max(len(r[1]) for r in rows)
for s, name, d in rows:
    print(f"{s:4}  {name:{w}}  {d}")
fails = sum(r[0] == "FAIL" for r in rows)
todos = sum(r[0] == "TODO" for r in rows)
print(f"\n{len(rows) - fails - todos} pass, {fails} fail, {todos} for the authors")
sys.exit(1 if fails else 0)
