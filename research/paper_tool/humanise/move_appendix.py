"""Move the budget sweep (paragraph + Figure fig:sweep) and the mostlyai diagnostic paragraph from
Section sec:prevalence to a new appendix app:more, leaving one summary sentence for each.
The moved text is unchanged; every token of the old file must still be present afterwards."""
import collections, re
from pathlib import Path

MAIN = Path(__file__).resolve().parents[1] / "main.tex"
BS = chr(92)
TOK = re.compile(r"\\cite\{[^}]*\}|\\ref\{[^}]*\}|\\label\{[^}]*\}|\\([A-Z][A-Za-z]+)|\$[^$]*\$")
tok = lambda t: collections.Counter(m.group(0) for m in TOK.finditer(t))  # noqa: E731

t = MAIN.read_text(encoding="utf-8")
before = tok(t)

# A: budgets paragraph + its figure
a0 = t.index(BS + "emph{Budgets.}")
a1 = t.index(BS + "label{fig:sweep}")
a1 = t.index(BS + "end{figure}", a1) + len(BS + "end{figure}")
budgets = t[a0:a1]
summary_a = (BS + "emph{Budgets.} Raising the budget does not stop the copying. On the default paths of "
             "smartnoise-synth, dpmm and synthcity, every completed release at every budget tested, from "
             "$" + BS + "varepsilon = 0.1$ to $" + BS + "varepsilon = 30$ for smartnoise-synth, contained values "
             "planted in its own input, as Proposition~" + BS + "ref{prop:noise} predicts: the budget changes "
             "how much of a release is affected, not whether it copies (Appendix~" + BS + "ref{app:more}).")
t = t[:a0] + summary_a + t[a1:]

# B: the mostlyai diagnostic paragraph inside its IfFileExists wrapper
b_head = BS + "IfFileExists{tables/numbers_w23.tex}{\n" + BS + "textbf{Why mostlyai-engine releases a one-record category.}"
b0 = t.index(b_head)
b_end_marker = "}{We did not trace either case further.}"
b1 = t.index(b_end_marker, b0) + len(b_end_marker)
diag = t[b0:b1]
summary_b = (BS + "IfFileExists{tables/numbers_w23.tex}{An exploratory diagnostic (Appendix~" + BS + "ref{app:more}) "
             "traces mostlyai-engine's leak to its own rare-value protection: it keeps a category when its noisy "
             "count reaches five, but only among categories present in the data, and with a threshold too low "
             "for its noise. We did not trace why " + BS + "texttt{pacsynth} certifies zero.}{We did not trace "
             "either case further.}")
t = t[:b0] + summary_b + t[b1:]

# new appendix before the supplementary tables
anchor = BS + "section{Supplementary tables}"
appendix = (BS + "section{Further prevalence results}\n" + BS + "label{app:more}\n\n"
            "This appendix gives the budget sweep and the diagnostic summarised in "
            "Section~" + BS + "ref{sec:prevalence}.\n\n" + budgets + "\n\n" + diag + "\n\n")
assert t.count(anchor) == 1
t = t.replace(anchor, appendix + anchor, 1)

after = tok(t)
missing = before - after
assert not missing, missing
MAIN.write_text(t, encoding="utf-8")
print("moved", len(budgets.split()) + len(diag.split()), "words; all", sum(before.values()), "old tokens kept")
