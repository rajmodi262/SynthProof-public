"""Apply new_b5: whole paragraphs via apply.py's checked path, then in-place sentence swaps.
Refuses if the multiset of citations, references, labels, number macros and inline maths in the
whole file changes, or if any original sentence is not found exactly once (whitespace-insensitive)."""
import collections, re, runpy, sys
from pathlib import Path

H = Path(__file__).parent
MAIN = H.parent / "main.tex"
TOK = re.compile(r"\\cite\{[^}]*\}|\\ref\{[^}]*\}|\\label\{[^}]*\}|\\([A-Z][A-Za-z]+)|\$[^$]*\$")


def tokens(t):
    return collections.Counter(m.group(0) for m in TOK.finditer(t))


before = MAIN.read_text(encoding="utf-8")
ns = runpy.run_path(str(H / "new_b5.py"))
# 1. whole paragraphs through the existing checked applier
import subprocess
r = subprocess.run([sys.executable, str(H / "apply.py"), str(H / "new_b5.py")], capture_output=True, text=True)
print(r.stdout.strip(), r.stderr.strip())
if r.returncode:
    sys.exit("apply.py refused")
text = MAIN.read_text(encoding="utf-8")
# 2. sentence swaps, whitespace-insensitive, each must match exactly once
for old, new in ns["REPL"]:
    pat = re.compile(r"\s+".join(re.escape(w) for w in old.split()))
    hits = pat.findall(text)
    assert len(hits) == 1, (len(hits), old[:60])
    assert tokens(old) == tokens(new), ("token change", old[:60])
    text = pat.sub(lambda m: new, text)
assert tokens(text) == tokens(before), "whole-file token multiset changed"
MAIN.write_text(text, encoding="utf-8")
print("ok: 3 paragraphs and", len(ns["REPL"]), "sentence groups; tokens unchanged:", sum(tokens(text).values()))
