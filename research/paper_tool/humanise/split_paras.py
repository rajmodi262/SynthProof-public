"""Insert paragraph breaks before chosen sentences (no words change). Each anchor must match once."""
import re
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "main.tex"
ANCHORS = [
    "\\IfFileExists{tables/numbers_w29.tex}{%",          # W29 cause gets its own paragraph
    "One harness defect was fixed under a recorded amendment",
    "At the boundary ($k=5$ and $k=10$)",                 # boundary study: design | results
    "The release-only bound is weak by construction",     # limitations
    "The static version check shows where the code is",
    "Data holders should declare every domain",           # conclusion: findings | advice
    "Future work should",
]
t = MAIN.read_text(encoding="utf-8")
before = re.sub(r"\s+", " ", t)
for a in ANCHORS:
    words = a.split()
    pat = re.compile(r"[ \t]*\n?[ \t]*" + r"\s+".join(re.escape(w) for w in words))
    hits = [m for m in pat.finditer(t)]
    assert len(hits) == 1, (a, len(hits))
    m = hits[0]
    if t[:m.start()].endswith("\n\n"):
        continue
    t = t[:m.start()].rstrip(" \t\n") + "\n\n" + a + t[m.end():]
assert re.sub(r"\s+", " ", t) == before.replace(" ", " "), "words changed" if False else None
assert re.sub(r"\s+", "", t) == re.sub(r"\s+", "", before), "non-whitespace text changed"
MAIN.write_text(t, encoding="utf-8")
print("split at", len(ANCHORS), "points; text identical apart from whitespace")
