"""Apply rewritten paragraphs to main.tex. Usage: python apply.py new_b1.py

Refuses to write unless, for every paragraph, the rewrite keeps exactly the same citations, cross-
references, labels, number macros and inline maths as the original (multiset equality), so no
number, equation or reference can change. Line ranges come from paras.json, applied bottom-up.
"""
import json, re, shutil, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEX = HERE.parent / "main.tex"
paras = {p["id"]: p for p in json.loads((HERE / "paras.json").read_text(encoding="utf-8"))}
ns = {}
exec((HERE / sys.argv[1]).read_text(encoding="utf-8"), ns)
NEW = ns["NEW"]


def tokens(t):
    t = re.sub(r"(?<!\\)%.*", "", t)
    c = Counter()
    for k in re.findall(r"\\cite[pt]?\{([^}]*)\}", t):
        c.update("cite:" + x.strip() for x in k.split(","))
    c.update("ref:" + k for k in re.findall(r"\\(?:eq)?ref\{([^}]*)\}", t))
    c.update("label:" + k for k in re.findall(r"\\label\{([^}]*)\}", t))
    c.update("macro:" + k for k in re.findall(r"\\([A-Z][A-Za-z]+)", t))
    c.update("math:" + re.sub(r"\s+", "", k) for k in re.findall(r"\$([^$]+)\$", t))
    c.update("env:" + k for k in re.findall(r"\\(?:begin|end)\{(\w+)\}", t))
    c["items"] = len(re.findall(r"\\item\b", t))
    return c


lines = TEX.read_text(encoding="utf-8").split("\n")
bad = []
for pid, new in NEW.items():
    p = paras[pid]
    old = "\n".join(lines[p["start"] - 1:p["end"]])
    a, b = tokens(old), tokens(new)
    if a != b:
        bad.append((pid, dict(a - b), dict(b - a)))
if bad:
    for pid, miss, extra in bad:
        print(f"P{pid}: missing {miss} extra {extra}")
    sys.exit("refused: tokens differ")
bak = TEX.with_suffix(".tex.before_humanise")
if not bak.exists():
    shutil.copy(TEX, bak)
for pid in sorted(NEW, key=lambda i: -paras[i]["start"]):
    p = paras[pid]
    lines[p["start"] - 1:p["end"]] = NEW[pid].split("\n")
TEX.write_text("\n".join(lines), encoding="utf-8", newline="\n")
print(f"applied {len(NEW)} paragraphs; backup at {bak.name}")
