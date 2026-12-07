"""Release-only delta certification on the NIST CRC archive's DP releases.
Method: plantedbench/release_bound.py (Markov per release; Hoeffding across releases of one
configuration on one input). Inputs are counts ALREADY measured: income (W14e, post hoc A1) and
industry INDP (W16 Part B, preregistered). This file adds the bound, not new measurements.
Premise per library: 'traced' = the domain-from-data code path was read in the library source
(smartnoise-synth LabelTransformer, W14e; synthcity DataLoader.encode, W14e); otherwise the
bound is CONDITIONAL on that premise.

    python scripts/run_release_bound.py  ->  results/crc/release_bound.json (+ .md table)
"""
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from plantedbench import release_bound as rb  # noqa: E402

CRC = ROOT / "results" / "crc"
ZIP = ROOT / "data" / "crc" / "crc_data_and_metric_bundle_1.3.zip"
TRACED = {"smartnoise-synth", "synthcity"}
ALPHA = 0.05


def main() -> None:
    z = zipfile.ZipFile(ZIP)
    ix = pd.read_csv(io.BytesIO(z.read("crc_data_and_metric_bundle_1.3/index.csv")))
    meta = {r["data path"]: r for _, r in ix.iterrows()}
    obs = []  # (column, data_path, m, s)
    for r in json.loads((CRC / "crc_channel_audit.json").read_text(encoding="utf-8"))["releases"]:
        v = (r.get("value_sets") or {}).get("PINCP")
        if r.get("role") == "dp" and v and v.get("private_singletons"):
            obs.append(("PINCP", r["data_path"], v["private_singletons_released"], v["private_singletons"]))
    w16 = json.loads((CRC / "w16b_indp.json").read_text(encoding="utf-8"))
    for r in w16["releases"]:
        obs.append(("INDP", r["data_path"], r["own_singletons"], w16["source_singletons"][r["target"]]))

    groups = defaultdict(list)
    for col, path, m, s in obs:
        x = meta[path]
        key = (col, x["library name"], x["algorithm name"], x["target dataset"], str(x["epsilon"]),
               str(x["delta"]), str(x["feature set name"]))
        groups[key].append((m, s))
    rows = []
    for (col, lib, algo, tgt, eps, delta, feats), rel in sorted(groups.items()):
        c = rb.certify(rel, ALPHA)
        rows.append(dict(column=col, library=lib, algorithm=algo, target=tgt, epsilon=eps,
                         stated_delta=delta, feature_set=feats, premise="traced" if lib in TRACED
                         else "conditional", max_share=max(m / s for m, s in rel), **c))
    # Pooled: delta bounds EVERY neighbouring pair, so E[share] <= delta for each release whatever
    # its input; independent runs on different targets/feature sets pool under Hoeffding.
    pooled = defaultdict(list)
    for (col, lib, algo, tgt, eps, delta, feats), rel in groups.items():
        pooled[(col, lib, algo, eps)] += rel
    pooled_rows = []
    for (col, lib, algo, eps), rel in sorted(pooled.items()):
        c = rb.certify(rel, ALPHA)
        pooled_rows.append(dict(column=col, library=lib, algorithm=algo, epsilon=eps,
                                premise="traced" if lib in TRACED else "conditional",
                                mean_share=sum(m / s for m, s in rel) / len(rel), **c))
    (CRC / "release_bound.json").write_text(json.dumps(dict(pooled=pooled_rows,
        what="release-only certified delta lower bounds, NIST CRC DP releases", alpha=ALPHA,
        method="plantedbench/release_bound.py", rows=rows), indent=1), encoding="utf-8")
    md = ["| Column | Library / algorithm | Target | ε | Stated δ | Releases | Max share | Certified δ ≥ | Premise |",
          "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['column']} | {r['library']} / {r['algorithm']} | {r['target']} | {r['epsilon']} | "
           f"{r['stated_delta']} | {r['releases']} | {r['max_share']:.2f} | {r['delta_lb']:.3g} | {r['premise']} |"
           for r in rows]
    md += ["", "Pooled across targets and feature sets (independent runs; Hoeffding):", "",
           "| Column | Library / algorithm | ε | Releases | Mean share | Certified δ ≥ | Premise |",
           "|---|---|---|---|---|---|---|"]
    md += [f"| {r['column']} | {r['library']} / {r['algorithm']} | {r['epsilon']} | {r['releases']} | "
           f"{r['mean_share']:.2f} | {r['delta_lb']:.3g} | {r['premise']} |" for r in pooled_rows]
    (CRC / "release_bound.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    pos = [r for r in rows if r["delta_lb"] > 0]
    print(f"{len(rows)} configurations; {len(pos)} with a certified delta > 0 "
          f"({sum(r['premise'] == 'traced' for r in pos)} with a traced premise)")


if __name__ == "__main__":
    main()
