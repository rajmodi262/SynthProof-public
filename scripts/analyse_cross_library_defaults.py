"""W14g: score the cross-library runs (docs/prereg/W14g_cross_library_defaults.md).

Reads results/cross_library/<library>.json for every library that has one and writes
results/cross_library/cross_library_defaults.json: one row per cell with its classification, the
control, the declared-arm test and the preregistered predictions G1 to G6, each scored held, did
not hold or not testable. Uses the standard library only.

    python scripts/analyse_cross_library_defaults.py
"""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "cross_library"
PREREG = ROOT / "docs" / "prereg" / "W14g_cross_library_defaults.md"
LIBRARIES = ["smartnoise", "synthcity", "dpmm", "datasynthesizer"]
EXPECTED = 6  # 3 seeds on each of the two tables


def _positive(r: dict, side: str) -> bool:
    return bool(r[f"m1_{side}"] or r[f"m2_{side}"] or r[f"m3_min_{side}"] or r[f"m3_max_{side}"])


def _sum(recs: list, side: str) -> int:
    return sum(
        r[f"m1_{side}"] + r[f"m2_{side}"] + int(r[f"m3_min_{side}"]) + int(r[f"m3_max_{side}"])
        for r in recs
    )


def classify(default: list) -> str:
    ran = [r for r in default if r["status"] == "ran"]
    if not ran:
        return "did not run"
    hits = [_positive(r, "own") for r in ran]
    if len(ran) == EXPECTED and all(hits):
        return "copies"
    if len(ran) == EXPECTED and not any(hits):
        return "not detected"
    return "mixed"


def cell_row(library: str, version: str, cell: str, recs: list) -> dict:
    default = [r for r in recs if r["arm"] == "default"]
    declared = [r for r in recs if r["arm"] == "declared"]
    ran = [r for r in default if r["status"] == "ran"]
    dran = [r for r in declared if r["status"] == "ran"]
    notes = {}
    for r in ran:
        for k, v in (r.get("note") or {}).items():
            notes.setdefault(k, v)
    row = {
        "library": library,
        "version": version,
        "cell": cell,
        "default_releases_ran": len(ran),
        "default_releases_failed": len(default) - len(ran),
        "errors": sorted({r["error"][:160] for r in default if r["status"] == "did not run"}),
        "classification": classify(default),
        "releases_with_own_planted_value": sum(_positive(r, "own") for r in ran),
        "m1_own_amounts": [r["m1_own"] for r in ran],
        "m2_own_names": [r["m2_own"] for r in ran],
        "m3_own_extremes": [int(r["m3_min_own"]) + int(r["m3_max_own"]) for r in ran],
        "m4_share_in_private_set": [r["m4_share_in_private_set"] for r in ran],
        "control_other_table_hits": _sum(ran, "other"),
        "required_argument": notes.get("required_argument"),
        "library_warnings": notes.get("library_warnings"),
        "transformers": notes.get("transformers"),
    }
    if dran:
        asym = _sum(dran, "own") - _sum(dran, "other")
        row["declared"] = {
            "releases_ran": len(dran),
            "own_minus_other": asym,
            "m2_own_names": [r["m2_own"] for r in dran],
            "m2_other_names": [r["m2_other"] for r in dran],
            "result": "not detected" if asym <= 0 else "detected",
            "note": next((r["note"] for r in dran if r.get("note")), None),
        }
    else:
        reasons = sorted({r.get("reason") or r.get("error", "")[:160] for r in declared})
        row["declared"] = {"releases_ran": 0, "result": "no declared arm", "reasons": reasons}
    return row


def _score(cond) -> str:
    return "not testable" if cond is None else ("held" if cond else "did not hold")


def main() -> None:
    rows, versions, missing = [], {}, []
    for lib in LIBRARIES:
        path = OUT / f"{lib}.json"
        if not path.exists():
            missing.append(lib)
            continue
        doc = json.loads(path.read_text(encoding="utf-8"))
        versions[lib] = {k: doc[k] for k in ("package", "version", "python", "pandas", "numpy")}
        cells = []
        for r in doc["records"]:
            if r["cell"] not in cells:
                cells.append(r["cell"])
        for cell in cells:
            rows.append(
                cell_row(
                    lib, doc["version"], cell, [r for r in doc["records"] if r["cell"] == cell]
                )
            )

    def find(lib, cell):
        return next((r for r in rows if r["library"] == lib and r["cell"] == cell), None)

    def copies(lib, cell):
        r = find(lib, cell)
        return (
            None
            if r is None or r["classification"] == "did not run"
            else (r["classification"] == "copies")
        )

    ran = [r for r in rows if r["classification"] != "did not run"]
    copying = [r for r in ran if r["classification"] == "copies"]
    g1 = [copies("smartnoise", c) for c in ("mst", "aim")]
    dp = [r for r in rows if r["library"] == "dpmm" and r["classification"] != "did not run"]
    with_declared = [r for r in copying if r["declared"]["releases_ran"]]
    predictions = {
        "G1": _score(None if None in g1 else all(g1)),
        "G2": _score(copies("synthcity", "pategan")),
        "G3": _score(any(r["classification"] == "copies" for r in dp) if dp else None),
        "G4": _score(len(copying) * 2 >= len(ran) if ran and not missing else None),
        "G5": _score(sum(r["control_other_table_hits"] for r in ran) == 0 if ran else None),
        "G6": _score(
            all(r["declared"]["result"] == "not detected" for r in with_declared)
            if with_declared
            else None
        ),
    }
    result = {
        "what": "W14g: default-path copying of planted values across DP synthesis libraries",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "libraries_missing": missing,
        "versions": versions,
        "headline": {
            "cells_that_ran": len(ran),
            "cells_copying": len(copying),
            "cells_not_detected": sum(r["classification"] == "not detected" for r in ran),
            "cells_mixed": sum(r["classification"] == "mixed" for r in ran),
            "cells_did_not_run": len(rows) - len(ran),
            "control_other_table_hits": sum(r["control_other_table_hits"] for r in ran),
        },
        "predictions": predictions,
        "cells": rows,
    }
    path = OUT / "cross_library_defaults.json"
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"headline": result["headline"], "predictions": predictions}, indent=1))
    for r in rows:
        print(
            f"{r['library']:16s} {r['cell']:12s} {r['classification']:13s} "
            f"declared: {r['declared']['result']}"
        )


if __name__ == "__main__":
    main()
