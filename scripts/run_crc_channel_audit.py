"""W14e: channel leaks in the DP releases of the NIST CRC archive.

Preregistration: docs/prereg/W14e_crc_real_releases.md (amendments beside it).

Reads the pinned archive zip directly (nothing is extracted or executed), measures the row count
(C2), data-derived extremes against the public range with a cross-state chance control and a 40%
subsample positive control (C3), and stated seeds (C4), and writes
results/crc/crc_channel_audit.json.

    python -m scripts.run_crc_channel_audit --zip data/crc/crc_data_and_metric_bundle_1.3.zip
"""

import argparse
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# The measurement lives in the package (synthproof/audit/external.py) so the external-audit
# endpoint runs the same code; this script keeps the names its tests import.
from synthproof.audit.external import (  # noqa: F401  (re-exported for tests/test_crc_channel_audit)
    COPY_SHARE,
    RARE,
    TOL,
    copies_private_value_set,
    is_rare,
    matches,
    numeric,
    public_range,
    singletons,
    value_set_stats,
)
from synthproof.audit.external import informative_extremes as _informative_extremes

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14e_crc_real_releases.md"
OUT = ROOT / "results" / "crc" / "crc_channel_audit.json"
BUNDLE = "crc_data_and_metric_bundle_1.3/"
PINNED = {
    "zip": "c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45",
    "index.csv": "70adc0671daaa90453d4952284726b7aaa7c883ad3e50b3bcaa25b85154ee19c",
    "diverse_communities_data_excerpts/massachusetts/ma2019.csv": (
        "4f1e49c938674f6f623a86f6abef75c6c466012cc9296df21c3d678fb08ad0b0"
    ),
    "diverse_communities_data_excerpts/texas/tx2019.csv": (
        "33b17bc20ea97c7b1752e1d42cd90dbd1b368700c88ea4273b0b95466e9a579f"
    ),
    "diverse_communities_data_excerpts/national/national2019.csv": (
        "b49ba83e18472b6b76438bb511a01668bdbe2c1ace54521614a32edcc748f79a"
    ),
    "diverse_communities_data_excerpts/data_dictionary.json": (
        "d3f176d2c3a3bb0843656c82803920a47f6b0392ed03bc0432f81a09961d93f0"
    ),
}
TARGETS = {
    "ma2019": "diverse_communities_data_excerpts/massachusetts/ma2019.csv",
    "tx2019": "diverse_communities_data_excerpts/texas/tx2019.csv",
    "national2019": "diverse_communities_data_excerpts/national/national2019.csv",
}
# DENSITY is excluded: it is a deterministic function of the public PUMA code (prereg).
COLUMNS = ["AGEP", "NOC", "NPF", "PINCP", "POVPIP", "WGTP", "PWGTP"]
# POST HOC (docs/prereg/W14e_crc_real_releases.amendments.md A1): the high-cardinality columns
# whose released value set is compared with the private one.
VALUE_SET_COLUMNS = ["PINCP", "POVPIP", "WGTP", "PWGTP"]


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _file_sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def informative_extremes(
    table: pd.DataFrame, dictionary: Dict[str, Any]
) -> Dict[Tuple[str, str], Dict[str, Any]]:
    """(column, side) -> private extreme that differs from the public bound, with its holders."""
    return _informative_extremes(table, dictionary, COLUMNS)


_matches = matches
_rare = is_rare


def _eps(row) -> Optional[float]:
    try:
        return float(row["epsilon"])
    except (TypeError, ValueError):
        return None


def run(zip_path: Path, only: Optional[set] = None) -> Dict[str, Any]:
    """The audit of every release in the archive, or only of those whose data path is in `only`."""
    if _file_sha(zip_path) != PINNED["zip"]:
        raise SystemExit(f"{zip_path}: SHA-256 does not match the preregistered archive")
    z = zipfile.ZipFile(zip_path)

    def read(name: str) -> bytes:
        return z.read(BUNDLE + name)

    for name, digest in PINNED.items():
        if name != "zip" and _sha(read(name)) != digest:
            raise SystemExit(f"{name}: SHA-256 does not match the preregistration")

    index = pd.read_csv(io.BytesIO(read("index.csv")))
    dictionary = json.loads(read("diverse_communities_data_excerpts/data_dictionary.json"))
    sources = {t: pd.read_csv(io.BytesIO(read(p))) for t, p in TARGETS.items()}
    extremes = {t: informative_extremes(df, dictionary) for t, df in sources.items()}
    private_values = {
        t: {c: set(numeric(df[c]).tolist()) for c in VALUE_SET_COLUMNS} for t, df in sources.items()
    }
    singles_by_target = {
        t: {c: singletons(numeric(df[c])) for c in VALUE_SET_COLUMNS} for t, df in sources.items()
    }

    def role(row) -> Optional[str]:
        if "subsample_40pcnt" in str(row["data path"]):
            return "positive_control"
        return {"dp": "dp", "non_dp": "non_dp"}.get(row["privacy category"])

    rows = []
    for _, r in index.iterrows():
        if only is not None and r["data path"] not in only:
            continue
        kind = role(r)
        if kind is None:
            continue
        rec: Dict[str, Any] = {
            "role": kind,
            "library": r["library name"],
            "algorithm": r["algorithm name"],
            "team": None if pd.isna(r["team"]) else r["team"],
            "target": r["target dataset"],
            "epsilon": _eps(r),
            "variant": None if pd.isna(r["variant label"]) else str(r["variant label"]),
            "data_path": r["data path"],
        }
        try:
            release = pd.read_csv(io.BytesIO(read(r["data path"])), low_memory=False)
        except (KeyError, ValueError, pd.errors.ParserError) as exc:
            rec["error"] = f"{type(exc).__name__}: {exc}"[:200]
            rows.append(rec)
            continue
        own = extremes[r["target dataset"]]
        hits = _matches(release, own)
        chance = []
        for t, ex in extremes.items():
            if t != r["target dataset"]:
                chance += [dict(h, other_target=t) for h in _matches(release, ex, skip=own)]
        value_sets = {}  # POST HOC (amendment A1): is the released value set the private one?
        for c in VALUE_SET_COLUMNS:
            if c not in release:
                continue
            v = set(numeric(release[c]).tolist())
            if not v:
                continue
            own_v = private_values[r["target dataset"]][c]
            other_v = (
                set().union(
                    *[private_values[t][c] for t in private_values if t != r["target dataset"]]
                )
                - own_v
            )
            singles = singles_by_target[r["target dataset"]][c]
            value_sets[c] = value_set_stats(v, own_v, singles, other_v)
        labels_text = ""
        lp = r["labels path"]
        if isinstance(lp, str):
            try:
                labels_text = read(lp).decode("utf-8", "replace")
            except KeyError:
                labels_text = ""
        detail = "" if pd.isna(r["variant label detail"]) else str(r["variant label detail"])
        seed_text = (labels_text + " " + detail).lower()
        pre = re.search(r"preprocessor-epsilon:\s*([0-9.]+)", str(rec["variant"] or ""))
        rp = r["report path"]
        rec.update(
            {
                "rows": int(len(release)),
                "target_rows": int(len(sources[r["target dataset"]])),
                "row_count_exact": int(len(release)) == int(len(sources[r["target dataset"]])),
                "informative_pairs": sum(1 for (c, _s) in own if c in release),
                "rare_pairs": sum(
                    1 for (c, _s), e in own.items() if c in release and e["holders"] <= RARE
                ),
                "reproduced": hits,
                "discloses_rare_extreme": _rare(hits),
                "chance_matches": chance,
                "chance_rare": _rare(chance),
                "value_sets": value_sets,
                "states_seed": bool(re.search(r"\bseed\b\s*[:=]?\s*\d", seed_text)),
                "mentions_seed": "seed" in seed_text,
                "preprocessor_epsilon": float(pre.group(1)) if pre else None,
                "ships_report_json": isinstance(rp, str)
                and (BUNDLE + rp.rstrip("/") + "/report.json") in z.namelist(),
            }
        )
        rows.append(rec)
    return {"extremes": extremes, "rows": rows}


def _rate(xs: List[bool]) -> Dict[str, Any]:
    n = len(xs)
    k = sum(bool(x) for x in xs)
    return {"k": k, "n": n, "rate": (k / n) if n else None}


def summarise(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ok = [r for r in rows if "error" not in r]
    dp = [r for r in ok if r["role"] == "dp"]
    by_lib: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_alg: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)
    for r in dp:
        by_lib[r["library"]].append(r)
        by_alg[(r["library"], r["algorithm"])].append(r)
    libs = {
        lib: {
            "releases": len(rs),
            "row_count_exact": _rate([r["row_count_exact"] for r in rs]),
            "discloses_rare_extreme": _rate([r["discloses_rare_extreme"] for r in rs]),
            "chance_rare": _rate([r["chance_rare"] for r in rs]),
        }
        for lib, rs in sorted(by_lib.items())
    }
    algs = {}
    for (lib, alg), rs in sorted(by_alg.items()):
        every_eps = {}
        for t in sorted({r["target"] for r in rs}):
            on_t = [r for r in rs if r["target"] == t]
            eps_vals = sorted({r["epsilon"] for r in on_t if r["epsilon"] is not None})
            every_eps[t] = {
                "epsilons": eps_vals,
                "any_release_discloses_at_every_eps": bool(eps_vals)
                and all(
                    any(r["discloses_rare_extreme"] for r in on_t if r["epsilon"] == e)
                    for e in eps_vals
                ),
                "all_releases_disclose": all(r["discloses_rare_extreme"] for r in on_t),
            }
        algs[f"{lib} / {alg}"] = {
            "library": lib,
            "algorithm": alg,
            "releases": len(rs),
            "row_count_exact": _rate([r["row_count_exact"] for r in rs]),
            "discloses_rare_extreme": _rate([r["discloses_rare_extreme"] for r in rs]),
            "chance_rare": _rate([r["chance_rare"] for r in rs]),
            "by_target": every_eps,
        }
    roles = {
        role: {
            "releases": len(rs),
            "row_count_exact": _rate([r["row_count_exact"] for r in rs]),
            "discloses_rare_extreme": _rate([r["discloses_rare_extreme"] for r in rs]),
            "chance_rare": _rate([r["chance_rare"] for r in rs]),
        }
        for role in ("dp", "positive_control", "non_dp")
        for rs in [[r for r in ok if r["role"] == role]]
    }
    value_sets: Dict[str, Dict[str, Any]] = {}
    for role in ("dp", "non_dp", "positive_control"):
        for r in (x for x in ok if x["role"] == role):
            key = f"{role}: {r['library']} / {r['algorithm']}"
            for c, v in r["value_sets"].items():
                e = value_sets.setdefault(key, {}).setdefault(
                    c,
                    {
                        "releases_with_column": 0,
                        "copies_private_value_set": 0,
                        "min_share_in_private_set": 1.0,
                        "max_share_only_in_other_states": 0.0,
                        "private_singletons_released_max": 0,
                        "epsilons_copying": set(),
                    },
                )
                e["releases_with_column"] += 1
                copies = copies_private_value_set(v)
                e["copies_private_value_set"] += copies
                if copies and r["epsilon"] is not None and r["epsilon"] == r["epsilon"]:
                    e["epsilons_copying"].add(r["epsilon"])
                e["min_share_in_private_set"] = min(
                    e["min_share_in_private_set"], v["share_in_private_set"]
                )
                e["max_share_only_in_other_states"] = max(
                    e["max_share_only_in_other_states"], v["share_only_in_other_states"]
                )
                e["private_singletons_released_max"] = max(
                    e["private_singletons_released_max"], v["private_singletons_released"]
                )
    for cols in value_sets.values():
        for e in cols.values():
            e["epsilons_copying"] = sorted(e["epsilons_copying"])
    pre = [r for r in dp if r["preprocessor_epsilon"] is not None and r["epsilon"] is not None]
    return {
        "errors": [
            {"data_path": r["data_path"], "error": r["error"]} for r in rows if "error" in r
        ],
        "roles": roles,
        "libraries": libs,
        "algorithms": algs,
        "seed": {
            "states_seed": _rate([r["states_seed"] for r in dp]),
            "mentions_seed": _rate([r["mentions_seed"] for r in dp]),
        },
        "value_sets_post_hoc": value_sets,
        "exploratory": {
            "preprocessor_epsilon_stated": len(pre),
            "preprocessor_epsilon_ge_total_epsilon": sum(
                1 for r in pre if r["preprocessor_epsilon"] >= r["epsilon"]
            ),
            "ships_report_json": _rate([r["ships_report_json"] for r in dp]),
        },
    }


def predictions(s: Dict[str, Any]) -> List[Dict[str, Any]]:
    dp = s["roles"]["dp"]
    p1 = dp["row_count_exact"]["rate"]
    p2_libs = []
    for lib, v in s["libraries"].items():
        d, c = v["discloses_rare_extreme"]["rate"], v["chance_rare"]["rate"]
        if d is None or c is None or d <= c:
            continue
        algs = [
            a
            for a in s["algorithms"].values()
            if a["library"] == lib
            and any(t["any_release_discloses_at_every_eps"] for t in a["by_target"].values())
        ]
        if algs:
            p2_libs.append({"library": lib, "algorithms": [a["algorithm"] for a in algs]})
    p3 = {}
    for alg in ("aim", "mst"):
        a = s["algorithms"].get(f"smartnoise-synth / {alg}")
        if a:
            d, c = a["discloses_rare_extreme"]["rate"], a["chance_rare"]["rate"]
            p3[alg] = {"disclose": d, "chance": c, "held": d is not None and d <= c + 0.05}
    p4 = s["roles"]["positive_control"]["discloses_rare_extreme"]["rate"]
    p5 = s["seed"]["states_seed"]["k"]
    return [
        {
            "id": "P1",
            "text": "at least 90% of DP releases have the exact row count",
            "result": dp["row_count_exact"],
            "held": p1 is not None and p1 >= 0.9,
        },
        {
            "id": "P2",
            "text": "a library discloses rare extremes above chance, every eps for one algorithm",
            "result": p2_libs,
            "held": bool(p2_libs),
        },
        {
            "id": "P3",
            "text": "smartnoise aim and mst disclose at most chance + 5 points",
            "result": p3,
            "held": bool(p3) and all(v["held"] for v in p3.values()),
        },
        {
            "id": "P4",
            "text": "at least 50% of the positive control discloses a rare extreme",
            "result": s["roles"]["positive_control"]["discloses_rare_extreme"],
            "held": p4 is not None and p4 >= 0.5,
        },
        {
            "id": "P5",
            "text": "no DP release states a seed value",
            "result": s["seed"]["states_seed"],
            "held": p5 == 0,
        },
    ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", default="data/crc/crc_data_and_metric_bundle_1.3.zip")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    res = run(ROOT / args.zip if not Path(args.zip).is_absolute() else Path(args.zip))
    summary = summarise(res["rows"])
    out = {
        "preregistration": "docs/prereg/W14e_crc_real_releases.md",
        "preregistration_sha256": _sha(PREREG.read_bytes()),
        "archive": (
            "usnistgov/privacy_collaborative_research_cycle v1.3, "
            "crc_data_and_metric_bundle_1.3.zip"
        ),
        "archive_sha256": PINNED["zip"],
        "rare_holders_max": RARE,
        "columns": COLUMNS,
        "extremes": {
            t: {f"{c}.{side}": e for (c, side), e in ex.items()}
            for t, ex in res["extremes"].items()
        },
        "summary": summary,
        "predictions": predictions(summary),
        "releases": res["rows"],
    }
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1, default=str) + "\n", encoding="utf-8")
    for p in out["predictions"]:
        print(p["id"], "held" if p["held"] else "DID NOT HOLD")
    print("wrote", path)


if __name__ == "__main__":
    main()
