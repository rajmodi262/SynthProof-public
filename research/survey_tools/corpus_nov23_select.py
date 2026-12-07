"""Merge the 23 Nov 2026 research-search results into one ranked candidate list.

Inputs: the saved search-result JSON files (paths given on the command line) and refs.bib.
Output: research/corpus_2026-11-23/candidates.json (every arXiv paper with its hits and score)
        and selected.json (the papers to download).
Selection: a paper is kept when its title+abstract match the topic filter. Ranking: number of
searches that returned it, then the best score. Papers cited in refs.bib are always kept.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "corpus_2026-11-23"
OUT.mkdir(exist_ok=True)
TOPIC = re.compile(r"privac|differential|membership|anonymi|disclosure|de-?identif", re.I)
NEAR = re.compile(r"synthetic|audit|tabular|generat|domain|marginal|librar|implement|"
                  r"partition selection|set union|side channel|suppress|census|attack", re.I)

papers = {}
for f in sys.argv[1:]:
    try:
        data = json.loads(Path(f).read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print("skip", f, e)
        continue
    for r in data.get("results", []):
        ax = (r.get("ids") or {}).get("arxiv")
        if not ax:
            continue
        aid = ax[0]
        p = papers.setdefault(aid, dict(arxiv=aid, title=r["title"], abstract=r.get("abstract", ""),
                                        authors=r.get("authors", []), date=r.get("createdDate", "")[:10],
                                        hits=0, best=0.0, cited=False))
        p["hits"] += 1
        p["best"] = max(p["best"], r.get("score") or 0)

bib = (ROOT / "paper_tool" / "refs.bib").read_text(encoding="utf-8")
cited = set(re.findall(r"(\d{4}\.\d{4,5})", bib))
for aid in cited:
    papers.setdefault(aid, dict(arxiv=aid, title="", abstract="", authors=[], date="",
                                hits=0, best=0.0))["cited"] = True

def relevant(p):
    t = p["title"] + " " + p["abstract"]
    return p.get("cited") or (TOPIC.search(t) and NEAR.search(t))

cands = sorted(papers.values(), key=lambda p: (-p.get("cited", False), -p["hits"], -p["best"]))
sel = [p for p in cands if relevant(p)]
(OUT / "candidates.json").write_text(json.dumps(cands, indent=1), encoding="utf-8")
(OUT / "selected.json").write_text(json.dumps(sel, indent=1), encoding="utf-8")
print(f"{len(papers)} arXiv papers seen, {len(sel)} relevant, {len(cited)} cited in refs.bib")
assert len(sel) >= 100, "fewer than 100 relevant papers: run more searches"
