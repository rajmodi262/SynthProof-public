"""Write the mechanical part of the corpus report from compare.json (no hand-typed numbers).

    .venv311/Scripts/python.exe research/survey_tools/corpus_nov23_report.py
Output: corpus_2026-11-23/REPORT_tables.md
"""
import json, re
from pathlib import Path

R = Path(__file__).resolve().parents[1]
C = R / "corpus_2026-11-23"
d = json.loads((C / "compare.json").read_text(encoding="utf-8"))
bib = (R / "paper_tool" / "refs.bib").read_text(encoding="utf-8")
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())  # noqa: E731
bib_titles = {norm(m)[:40] for m in re.findall(r"title\s*=\s*\{+(.+?)\}+\s*,?\s*$", bib, re.I | re.M)}
P = {p["arxiv"]: p for p in d["papers"]}
# cited = arXiv id in refs.bib, or the first 40 normalised title characters match a bib title
cited = set(re.findall(r"(\d{4}\.\d{4,5})", bib)) | {i for i, p in P.items() if norm(p["title"])[:40] in bib_titles}
short = lambda f: f.split(" ")[0]  # noqa: E731
t = lambda i: P[i]["title"].replace("|", "/")[:90]  # noqa: E731

L = [f"# Corpus comparison tables (generated)\n",
     f"{d['n_papers']} papers with full text; a feature counts when its patterns match at least "
     f"{d['min_hits']} times outside the reference list. OURS = paper_tool/main.tex.\n",
     f"OURS has {len(d['ours_features'])} of {len(d['per_feature'])} features: "
     + ", ".join(short(f) for f in d["ours_features"]) + "\n",
     "\n## 1. How many corpus papers share each of our features\n",
     "| Feature | Papers | Which (arXiv) |", "|---|---|---|"]
for f, ids in d["per_feature"].items():
    shown = ", ".join(ids) if len(ids) <= 8 else f"{len(ids)} papers (see features.csv)"
    L.append(f"| {f} | {len(ids)} | {shown} |")

L += ["\n## 2. The 30 papers closest to ours by full-text similarity\n",
      "| # | Cosine | arXiv | Title | Date | Our features it has | Cited by us |", "|---|---|---|---|---|---|---|"]
for n, r in enumerate(d["papers"][:30], 1):
    L.append(f"| {n} | {r['sim_ours']:.3f} | {r['arxiv']} | {t(r['arxiv'])} | {r['date']} | "
             f"{' '.join(short(f) for f in r['features'])} | {'yes' if r['arxiv'] in cited else '**no**'} |")

L += ["\n## 3. Most-overlapping papers by feature count\n", "| Features | arXiv | Title |", "|---|---|---|"]
for r in sorted(d["papers"], key=lambda r: -r["n_features"])[:15]:
    L.append(f"| {r['n_features']} | {r['arxiv']} | {t(r['arxiv'])} |")

L += ["\n## 4. Topic clusters (k-means on TF-IDF, k=8)\n"]
for c, v in d["clusters"].items():
    L.append(f"**Cluster {c}** ({len(v['members'])} papers). Top terms: {', '.join(v['top_terms'])}.")
    sims = sorted(v["members"], key=lambda i: -P[i]["sim_ours"])
    L.append("Closest to ours in this cluster: " + "; ".join(f"{i} ({t(i)[:60]})" for i in sims[:4]) + "\n")

L += ["\n## 5. The 20 most similar pairs of corpus papers (paper vs paper)\n",
      "| Cosine | Paper A | Paper B |", "|---|---|---|"]
for a, b, s in d["top_pairs"][:20]:
    L.append(f"| {s:.3f} | {a} {t(a)[:55]} | {b} {t(b)[:55]} |")

unc = [r for r in d["papers"][:60] if r["arxiv"] not in cited]
L += ["\n## 6. Among the 60 closest papers, those our bibliography does not cite\n",
      "| Cosine | arXiv | Title |", "|---|---|---|"]
L += [f"| {r['sim_ours']:.3f} | {r['arxiv']} | {t(r['arxiv'])} |" for r in unc]
(C / "REPORT_tables.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("wrote REPORT_tables.md;", len(unc), "uncited among top 60")
