"""Documented literature sweep for the W15 novelty claim (repeatable: same queries, same APIs).
Semantic Scholar (venues incl. PETS/USENIX/CCS/S&P) + arXiv. Writes research/paper_tool/LIT_SWEEP.md.
DBLP is behind a bot check and is not used.

    python scripts/lit_sweep.py
"""
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "paper_tool" / "LIT_SWEEP.md"
QUERIES = [
    "differential privacy synthetic data metadata leakage",
    "auditing differentially private synthetic data generators",
    "differential privacy library implementation bugs audit",
    "data-dependent domain differential privacy violation",
    "categorical domain inferred from data differential privacy",
    "empirical lower bound delta differential privacy audit",
    "canary tabular synthetic data privacy audit",
    "one-run privacy auditing",
    "privacy attacks differentially private synthetic data rare values",
    "public domain assumption differential privacy synthetic data",
]


def get(url: str, tries: int = 6):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "academic-lit-sweep"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8")
        except Exception as exc:  # 429 and timeouts: back off and retry
            time.sleep(15 * (i + 1))
            last = exc
    raise last


def s2(q: str) -> list:
    url = ("https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(
        dict(query=q, limit=40, fields="title,year,venue,authors,externalIds,citationCount")))
    return json.loads(get(url)).get("data", [])


def arxiv(q: str) -> list:
    words = "+AND+".join(f"abs:{urllib.parse.quote(w)}" for w in q.split() if len(w) > 3)
    t = get(f"https://export.arxiv.org/api/query?search_query={words}&max_results=30&sortBy=relevance")
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", t, re.S):
        out.append(dict(
            title=" ".join(re.search(r"<title>(.*?)</title>", e, re.S).group(1).split()),
            year=int(re.search(r"<published>(\d{4})", e).group(1)), venue="arXiv",
            authors=[{"name": n} for n in re.findall(r"<name>(.*?)</name>", e)],
            externalIds={"ArXiv": re.search(r"/abs/([^<v]+)", e).group(1)}))
    return out


def main() -> None:
    seen, lines = {}, []
    for q in QUERIES:
        for src, fn in (("S2", s2), ("arXiv", arxiv)):
            try:
                hits = fn(q)
            except Exception as exc:
                lines.append(f"- `{src}` `{q}`: FAILED ({type(exc).__name__})")
                continue
            lines.append(f"- `{src}` `{q}`: {len(hits)} hits")
            for h in hits:
                key = re.sub(r"\W", "", h["title"].lower())[:80]
                if key and key not in seen:
                    seen[key] = h
            time.sleep(4)
    rows = sorted(seen.values(), key=lambda h: (-(h.get("year") or 0), h["title"]))
    md = ["# Literature sweep (W15 novelty)", "", f"{len(rows)} unique papers from {len(QUERIES)} "
          "queries x 2 sources. Screen by title; read the abstract of anything that measures "
          "metadata/domain leakage or certifies delta.", "", "## Queries", *lines, "",
          "## Papers (newest first)", "| Year | Venue | Title | First author | Id |", "|---|---|---|---|---|"]
    for h in rows:
        ids = h.get("externalIds") or {}
        pid = ids.get("ArXiv") and f"arXiv {ids['ArXiv']}" or ids.get("DOI", "")
        au = (h.get("authors") or [{}])[0].get("name", "")
        md.append(f"| {h.get('year', '')} | {h.get('venue') or ''} | {h['title']} | {au} | {pid} |")
    OUT.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(rows)} papers -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
