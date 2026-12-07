"""Fail if a submission file could identify the authors (PoPETs reviews are anonymous).

    python scripts/check_anonymity.py FILE_OR_DIR [...]     exit 1 on any hit

Looks for: every author name and email in research/paper_tool/main.tex, the institution, the
GitHub account and repository, the HotCRP id, and the disclosure identifiers (advisory id,
upstream issue/PR numbers), all of which would de-anonymise the submission.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "research" / "paper_tool" / "main.tex"
FIXED = ["MIT World Peace", "MIT-WPU", "mitwpu", "rajmodi262", "SynthProof", "HotCRP", "#214",
         "GHSA-vw9p-gg68-rwg6", "smartnoise-sdk#647", "#647", "#648", "Pune"]
TEXT = {".tex", ".bib", ".md", ".txt", ".py", ".json", ".cfg", ".toml", ".yaml", ".yml", ".csv"}


def patterns() -> list:
    src = MAIN.read_text(encoding="utf-8")
    src = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("%"))
    names = re.findall(r"\\author\{(?:\\ifdefined\\namedversion Dr\.~\\fi )?([^}]+)\}", src)
    emails = re.findall(r"\\email\{([^}]+)\}", src)
    words = {w for n in names for w in n.split() if len(w) > 2}  # surnames and first names
    return sorted(set(FIXED) | set(emails) | words)


def scan(paths: list) -> list:
    # whole words only: "Raj" must not match "trajectory"
    pats = [(p, re.compile(rf"(?<!\w){re.escape(p)}(?!\w)", re.IGNORECASE)) for p in patterns()]
    hits = []
    for root in map(Path, paths):
        files = [root] if root.is_file() else [f for f in root.rglob("*") if f.is_file()]
        for f in files:
            if f.suffix.lower() == ".pdf":  # the PDF is what reviewers see
                text = subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True,
                                      text=True, encoding="utf-8", errors="replace").stdout
            elif f.suffix.lower() in TEXT:
                text = f.read_text(encoding="utf-8", errors="replace")
            else:
                continue
            for n, line in enumerate(text.splitlines(), 1):
                for p, rx in pats:
                    if rx.search(line):
                        hits.append(f"{f}:{n}: '{p}'")
    return hits


def main() -> None:
    hits = scan(sys.argv[1:] or [str(MAIN.parent / "jisa.tex")])
    print("\n".join(hits) or "no identifying strings found")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
