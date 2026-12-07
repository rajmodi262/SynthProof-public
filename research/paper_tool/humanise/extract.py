"""Split main.tex into prose paragraphs and render each as plain text for an online humanizer.

Writes humanise/paras.json: [{id, start, end, section, tex, plain}] (lines 1-based, inclusive).
Only paragraphs outside math/figure/table/algorithm environments are taken; the AI declaration
and other end-matter statements are skipped so their wording stays exact.
"""
import json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEX = HERE.parent / "main.tex"
lines = TEX.read_text(encoding="utf-8").split("\n")

macros = {}
for f in (HERE.parent / "tables").glob("*.tex"):
    for m in re.finditer(r"\\newcommand\{\\(\w+)\}\{((?:[^{}]|\{[^{}]*\})*)\}", f.read_text(encoding="utf-8")):
        macros[m.group(1)] = m.group(2).replace("{,}", ",").replace("{", "").replace("}", "")

PROSE_ENVS = {"abstract", "itemize", "enumerate", "description"}
SKIP_SECTIONS = ("Declaration", "CRediT", "Funding", "Acknowledg", "Data availability", "Competing", "Use of AI")
SYM = {r"\delta": "δ", r"\varepsilon": "ε", r"\epsilon": "ε", r"\alpha": "α", r"\tau": "τ",
       r"\le": "≤", r"\leq": "≤", r"\ge": "≥", r"\geq": "≥", r"\times": "×", r"\cdot": "·",
       r"\approx": "≈", r"\ln": "ln", r"\log": "log", r"\infty": "∞", r"\pm": "±", r"\neq": "≠"}


def plain(t):
    t = re.sub(r"(?<!\\)%.*", "", t)
    t = re.sub(r"\\IfFileExists\{[^}]*\}\{", "", t).replace("}{}", "")
    t = re.sub(r"~?\\cite[pt]?\{[^}]*\}", "", t)
    t = re.sub(r"(Section|Table|Figure|Appendix|Proposition|Algorithm|Definition|Lemma|Theorem)s?~\\ref\{[^}]*\}",
               r"\1 X", t)
    t = re.sub(r"\\(?:eq)?ref\{[^}]*\}", "X", t)
    t = re.sub(r"\\label\{[^}]*\}", "", t)
    t = re.sub(r"\\([A-Za-z]+)(?:\{\})?", lambda m: macros.get(m.group(1), m.group(0)), t)
    t = t.replace("\\,\\%", "%").replace("\\%", "%").replace("\\,", " ")
    t = re.sub(r"\\(?:textsc|emph|textit|textbf|texttt|text|mathrm|mathit|url|path)\{([^{}]*)\}", r"\1", t)
    def math(m):
        s = m.group(1)
        s = re.sub(r"\\(\w+)\{\}", lambda k: macros.get(k.group(1), k.group(0)), s)
        for k in sorted(SYM, key=len, reverse=True):
            s = s.replace(k, SYM[k])
        s = re.sub(r"\^\{([^}]*)\}", r"^\1", s).replace("{", "").replace("}", "")
        return s.replace("\\,", " ").replace("\\", "")
    t = re.sub(r"\$([^$]*)\$", math, t)
    t = t.replace("~", " ").replace("``", '"').replace("''", '"').replace("---", " - ").replace("--", "-")
    t = re.sub(r"\\item\s*", "- ", t)
    t = re.sub(r"\\(begin|end)\{\w+\}", "", t)
    return re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", " ", t)).strip()


start = next(i for i, l in enumerate(lines) if l.startswith(r"\begin{abstract}"))
stop = next(i for i, l in enumerate(lines) if l.startswith(r"\bibliographystyle"))
paras, buf, env, section = [], [], [], "Abstract"


def flush():
    global buf
    if buf:
        tex = "\n".join(lines[a] for a in buf)
        body = [lines[a] for a in buf if not lines[a].lstrip().startswith("%")]
        if body and not any(s in section for s in SKIP_SECTIONS):
            p = plain("\n".join(body))
            if len(p.split()) >= 12:
                paras.append({"id": len(paras) + 1, "start": buf[0] + 1, "end": buf[-1] + 1,
                              "section": section, "tex": tex, "plain": p})
    buf = []


for i in range(start, stop):
    l = lines[i]
    s = l.strip()
    m = re.match(r"\\(sub)*section\*?\{([^}]*)\}|\\paragraph\{([^}]*)\}", s)
    if m:
        flush()
        if m.group(2):
            section = m.group(2)
        continue
    for b in re.findall(r"\\begin\{(\w+\*?)\}", s):
        if b not in PROSE_ENVS:
            flush()
        env.append(b)
    inside_nonprose = any(e not in PROSE_ENVS for e in env)
    for e in re.findall(r"\\end\{(\w+\*?)\}", s):
        if e in env:
            env.remove(e)
    if inside_nonprose or s.startswith("\\end{") and not any(e not in PROSE_ENVS for e in env) and s[5:-1] not in PROSE_ENVS:
        flush()
        continue
    if not s:
        flush()
    elif re.fullmatch(r"\\(begin|end)\{\w+\*?\}", s):
        pass
    elif not (s.startswith("\\label") or s.startswith("\\maketitle") or s.startswith("\\appendix")):
        buf.append(i)
flush()

(HERE / "paras.json").write_text(json.dumps(paras, indent=1, ensure_ascii=False), encoding="utf-8")
words = sum(len(p["plain"].split()) for p in paras)
print(f"{len(paras)} paragraphs, {words} words")
from collections import Counter
for s, n in Counter(p["section"] for p in paras).items():
    print(f"  {n:3d}  {s}")
