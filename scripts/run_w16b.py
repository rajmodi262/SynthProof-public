"""W16 Part B: do real DP releases in the NIST CRC archive emit one-person INDP values?
Preregistered in docs/prereg/W16_rarity_and_real_releases.md before this script ran.
Reuses W14e's archive pinning and release index. Reads files only; fits nothing.

    python scripts/run_w16b.py   ->  results/crc/w16b_indp.json
"""
import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
import run_crc_channel_audit as w14e  # noqa: E402

ZIP = ROOT / "data" / "crc" / "crc_data_and_metric_bundle_1.3.zip"
OUT = ROOT / "results" / "crc" / "w16b_indp.json"
COL = "INDP"


def main() -> None:
    if w14e._file_sha(ZIP) != w14e.PINNED["zip"]:
        raise SystemExit("archive SHA-256 does not match the preregistered one")
    z = zipfile.ZipFile(ZIP)
    read = lambda name: z.read(w14e.BUNDLE + name)  # noqa: E731
    src = {t: pd.read_csv(io.BytesIO(read(p)), dtype=str, keep_default_na=False)[COL]
           for t, p in w14e.TARGETS.items()}
    values = {t: set(s) for t, s in src.items()}
    single = {t: set(s.value_counts()[lambda v: v == 1].index) for t, s in src.items()}
    other_only = {t: set().union(*(values[u] for u in src if u != t)) - values[t] for t in src}

    index = pd.read_csv(io.BytesIO(read("index.csv")))
    rows, summary = [], defaultdict(lambda: dict(releases=0, with_singleton=0, own_singletons_max=0,
                                                 other_only_total=0, epsilons=set()))
    for _, r in index.iterrows():
        if r["privacy category"] != "dp" or "subsample_40pcnt" in str(r["data path"]):
            continue
        try:
            rel = pd.read_csv(io.BytesIO(read(r["data path"])), dtype=str, keep_default_na=False)
        except (KeyError, ValueError, pd.errors.ParserError):
            continue
        if COL not in rel:
            continue
        t, released = r["target dataset"], set(rel[COL])
        rec = dict(library=r["library name"], algorithm=r["algorithm name"], target=t,
                   epsilon=w14e._eps(r), data_path=r["data path"],
                   own_singletons=len(released & single[t]), other_only=len(released & other_only[t]))
        rows.append(rec)
        s = summary[f"{rec['library']} / {rec['algorithm']}"]
        s["releases"] += 1
        s["with_singleton"] += rec["own_singletons"] > 0
        s["own_singletons_max"] = max(s["own_singletons_max"], rec["own_singletons"])
        s["other_only_total"] += rec["other_only"]
        s["epsilons"].add(rec["epsilon"])

    sn = [x for x in rows if x["library"] == "smartnoise-synth" and x["algorithm"] in ("aim", "mst")]
    preds = dict(
        B1="not testable" if not sn else ("held" if all(x["own_singletons"] > 0 for x in sn) else "did not hold"),
        B2="not testable" if not sn else ("held" if all(x["other_only"] == 0 for x in sn) else "did not hold"),
    )
    for s in summary.values():
        s["epsilons"] = sorted(e for e in s["epsilons"] if e is not None)
    OUT.write_text(json.dumps(dict(
        what="W16 Part B: one-person INDP values in DP releases of the NIST CRC archive",
        prereg="docs/prereg/W16_rarity_and_real_releases.md", column=COL,
        source_singletons={t: len(v) for t, v in single.items()},
        smartnoise_aim_mst_releases=len(sn), predictions=preds,
        by_algorithm=dict(sorted(summary.items())), releases=rows), indent=1), encoding="utf-8")
    print(f"{len(rows)} DP releases with {COL}; predictions {preds} -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
