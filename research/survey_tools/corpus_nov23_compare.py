"""Compare the 23 Nov 2026 corpus papers with each other and with our JISA paper.

    .venv311/Scripts/python.exe research/survey_tools/corpus_nov23_compare.py
Reads corpus_2026-11-23/txt/*.txt and selected.json, and paper_tool/main.tex as "ours".
Writes corpus_2026-11-23/features.csv, similarity.csv, compare.json.

Method (all mechanical; nothing here is a judgement):
- Features: each feature is a set of regexes; a paper "has" a feature when the patterns match at
  least MIN_HITS times in its full text (references section cut off first, so a citation alone
  does not count).
- Text similarity: TF-IDF (1-2 grams, English stop words) cosine on the reference-stripped text.
- Clusters: k-means on the TF-IDF vectors, k=8, seed 0; top terms per cluster reported.
"""
import csv, json, re
from pathlib import Path

import numpy as np
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

R = Path(__file__).resolve().parents[1]
C = R / "corpus_2026-11-23"
MIN_HITS = 2

FEATURES = {
    "F01 domain/metadata read from the input": [r"domain[^.]{0,60}(extract|infer|deriv|learn)[^.]{0,40}(data|input)",
                                                r"metadata (violation|leak)", r"(extract|infer)\w* the (data )?domain"],
    "F02 public/declared domain as remedy": [r"(public|provided|declared|user[- ]specified) domain", r"codebook"],
    "F03 structural zero / value never appears": [r"structural zero", r"never (appear|occur)s?", r"cannot appear",
                                                  r"zero probability"],
    "F04 certified lower bound on delta": [r"lower bound on (the )?δ", r"lower bound on (the )?delta",
                                           r"δ[_ ]?lb", r"certif\w+ (lower )?bound"],
    "F05 Clopper-Pearson / exact binomial CI": [r"clopper", r"binomial confidence"],
    "F06 black-box / release-only access": [r"black[- ]box", r"only (the )?(synthetic|release|output)"],
    "F07 named DP synth libraries": [r"smartnoise", r"synthcity", r"\bdpmm\b", r"datasynthesizer",
                                     r"mostly ?ai", r"\bdpart\b", r"private[- ]pgm", r"opendp"],
    "F08 preregistration": [r"pre-?regist"],
    "F09 rare values / outliers / unique records": [r"\boutlier", r"rare (value|categor|record)", r"unique (value|record)",
                                                    r"vulnerable record"],
    "F10 DP partition selection / private set union / threshold": [r"partition selection", r"set union",
                                                                   r"noisy threshold", r"key (discovery|selection)"],
    "F11 suppression / min-count threshold": [r"suppress", r"min(imum)?[- ]count", r"small cell", r"k-anonym"],
    "F12 similarity privacy metrics (DCR, anonymeter)": [r"distance to (the )?closest record", r"\bDCR\b",
                                                         r"anonymeter", r"sdmetrics"],
    "F13 NIST CRC / deidentification archive": [r"collaborative research cycle", r"\bCRC\b", r"\bnist\b"],
    "F14 responsible disclosure to maintainers": [r"responsible disclosure", r"(reported|disclosed) (this|these|them|the \w+) to",
                                                  r"maintainers"],
    "F15 epsilon auditing / one-run / canaries": [r"one (\(1\) )?(training )?run", r"\bcanar(y|ies)\b",
                                                  r"empirical (ε|epsilon|privacy)"],
    "F16 membership inference attack": [r"membership inference"],
    "F17 implementation bugs / violations in libraries": [r"(bug|violation)s? in", r"implementation (bug|error|flaw)"],
    "F18 multi-version / release-history scan": [r"(every|all|each) (release|version)s?\b", r"pypi",
                                                 r"python package index", r"version history"],
}
OUR_FEATURES = list(FEATURES)  # our paper covers every feature by construction; checked below


def strip_refs(t: str) -> str:
    m = list(re.finditer(r"\n\s*(references|bibliography)\s*\n", t, re.I))
    return t[: m[-1].start()] if m and m[-1].start() > len(t) * 0.4 else t


def ours_text() -> str:
    t = (R / "paper_tool" / "main.tex").read_text(encoding="utf-8")
    t = re.sub(r"(?m)%.*$", " ", t)
    t = re.sub(r"\\(cite|ref|label|input|IfFileExists)\{[^}]*\}", " ", t)
    t = re.sub(r"\\[A-Za-z]+", " ", t)
    return re.sub(r"[{}$\\]", " ", t)


def features(t: str) -> dict:
    return {f: sum(len(re.findall(p, t, re.I)) for p in pats) for f, pats in FEATURES.items()}


def main() -> None:
    meta = {p["arxiv"]: p for p in json.loads((C / "selected.json").read_text(encoding="utf-8"))}
    ids, texts = [], []
    for f in sorted((C / "txt").glob("*.txt")):
        t = f.read_text(encoding="utf-8", errors="ignore")
        if len(t) < 2000:
            continue
        ids.append(f.stem)
        texts.append(strip_refs(t))
    ids.append("OURS")
    texts.append(ours_text())

    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, max_df=0.8,
                          max_features=40000, sublinear_tf=True)
    X = vec.fit_transform(texts)
    S = cosine_similarity(X)
    k = KMeans(n_clusters=8, random_state=0, n_init=10).fit(X[:-1])
    terms = np.array(vec.get_feature_names_out())
    clusters = {}
    for c in range(8):
        top = terms[np.argsort(-k.cluster_centers_[c])[:10]].tolist()
        clusters[c] = dict(top_terms=top, members=[ids[i] for i in range(len(ids) - 1) if k.labels_[i] == c])

    feats = {i: features(t) for i, t in zip(ids, texts)}
    have = {i: {f for f, n in v.items() if n >= MIN_HITS} for i, v in feats.items()}
    print("OURS lacks:", sorted(set(FEATURES) - have["OURS"]))  # reported, not forced

    rows = []
    for j, i in enumerate(ids[:-1]):
        m = meta.get(i, {})
        rows.append(dict(arxiv=i, title=m.get("title", ""), date=m.get("date", ""), cited=m.get("cited", False),
                         cluster=int(k.labels_[j]), sim_ours=round(float(S[j, -1]), 4),
                         n_features=len(have[i]), features=sorted(have[i])))
    rows.sort(key=lambda r: -r["sim_ours"])

    with open(C / "features.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["arxiv", "title", "date", "cited", "cluster", "sim_ours"] + list(FEATURES))
        for r in rows:
            w.writerow([r["arxiv"], r["title"], r["date"], r["cited"], r["cluster"], r["sim_ours"]]
                       + [feats[r["arxiv"]][f] for f in FEATURES])
    pairs = [(ids[a], ids[b], float(S[a, b])) for a in range(len(ids) - 1) for b in range(a + 1, len(ids) - 1)]
    pairs.sort(key=lambda x: -x[2])
    with open(C / "similarity.csv", "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows([("a", "b", "cosine")] + [(a, b, round(s, 4)) for a, b, s in pairs])

    per_feature = {f: sorted([r["arxiv"] for r in rows if f in r["features"]]) for f in FEATURES}
    combos = {}
    for r in rows:  # papers sharing the core combination of our paper
        core = {"F01 domain/metadata read from the input", "F03 structural zero / value never appears",
                "F04 certified lower bound on delta"}
        combos[r["arxiv"]] = len(core & set(r["features"]))
    out = dict(n_papers=len(rows), min_hits=MIN_HITS, ours_features=sorted(have["OURS"]),
               ours_counts=feats["OURS"], clusters=clusters, papers=rows,
               per_feature=per_feature, top_pairs=pairs[:40],
               core_overlap=sorted(combos.items(), key=lambda x: -x[1])[:25])
    (C / "compare.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{len(rows)} papers compared; clusters {[len(c['members']) for c in clusters.values()]}")
    for f, v in per_feature.items():
        print(f"{len(v):4d}  {f}")


if __name__ == "__main__":
    main()
