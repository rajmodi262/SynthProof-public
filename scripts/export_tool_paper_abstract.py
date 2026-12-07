"""Write the tool paper's abstract as plain text, for submission forms such as HotCRP.

The abstract is taken from research/paper_tool/main.tex and every number macro is expanded from
research/paper_tool/tables/numbers.tex, so the plain-text abstract can never drift from the paper
or carry a hand-typed number.

    python scripts/export_tool_paper_abstract.py           # writes research/paper_tool/abstract.txt
    python scripts/export_tool_paper_abstract.py --check   # fails if abstract.txt is stale
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "research" / "paper_tool"
OUT = PAPER / "abstract.txt"


def _macros() -> dict:
    text = (PAPER / "tables" / "numbers.tex").read_text(encoding="utf-8")
    # A value may hold one level of braces, e.g. 2{,}000 for a thousands separator.
    found = re.findall(r"\\newcommand\{\\(\w+)\}\{((?:[^{}]|\{[^{}]*\})*)\}", text)
    return {name: value.replace("{,}", ",") for name, value in found}


def render() -> str:
    tex = (PAPER / "main.tex").read_text(encoding="utf-8")
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", tex, re.S)
    if not m:
        raise SystemExit("no abstract found in main.tex")
    body = "\n".join(line for line in m.group(1).splitlines() if not line.strip().startswith("%"))
    macros = _macros()

    def expand(match: re.Match) -> str:
        name = match.group(1)
        if name not in macros:
            raise SystemExit(f"abstract uses an undefined macro: \\{name}")
        return macros[name]

    body = re.sub(r"\\([A-Z]\w*)\{\}", expand, body)
    body = re.sub(r"\\textsc\{([^}]*)\}", r"\1", body)
    body = re.sub(r"\\emph\{([^}]*)\}", r"\1", body)
    body = re.sub(r"\$\\varepsilon\s*=\s*([^$]*)\$", r"epsilon = \1", body)
    body = body.replace("\\varepsilon", "epsilon").replace("$", "")
    body = body.replace("``", '"').replace("''", '"').replace("~", " ").replace("\\%", "%")
    if "\\" in body:
        raise SystemExit("unconverted LaTeX left in the abstract: " + body[body.index("\\") :][:40])
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body) if p.strip()]
    return "\n\n".join(paragraphs) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if abstract.txt is stale")
    args = ap.parse_args(argv)
    text = render()
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            sys.exit(f"{OUT.relative_to(ROOT)} is stale; run without --check")
        print("up to date")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(text.split())} words)")


if __name__ == "__main__":
    main()
