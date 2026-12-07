"""W14h: the product's external audit, run on the NIST CRC releases.

Preregistered in docs/prereg/W14h_external_audit_on_crc.md. Every release W14e audited is sent to
`POST /api/audit/external` through the application's own ASGI app, with its source table and
nothing else, and the endpoint's report is compared with W14e's committed result.

    python scripts/run_external_audit_on_crc.py            # every release (resumable)
    python scripts/run_external_audit_on_crc.py --analyse  # score what is on disk

One line per release goes to results/crc/external_audit_on_crc.jsonl; the scored result is written
to results/crc/external_audit_on_crc.json once every release has a line.
"""

import argparse
import hashlib
import io
import json
import time
import zipfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14h_external_audit_on_crc.md"
W14E = ROOT / "results" / "crc" / "crc_channel_audit.json"
# TAG "" is the run as preregistered. "_a1" is the exploratory rerun after the copied-record
# check was added to the endpoint (W14h amendment A1); it writes its own files.
TAG = "_a1"
LOG = ROOT / "results" / "crc" / f"external_audit_on_crc{TAG}.jsonl"
OUT = ROOT / "results" / "crc" / f"external_audit_on_crc{TAG}.json"
ZIP_SHA = "c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45"
BUNDLE = "crc_data_and_metric_bundle_1.3/"
TARGETS = {
    "ma2019": "diverse_communities_data_excerpts/massachusetts/ma2019.csv",
    "tx2019": "diverse_communities_data_excerpts/texas/tx2019.csv",
    "national2019": "diverse_communities_data_excerpts/national/national2019.csv",
}
INCOME = "PINCP"
COPY_SHARE = 0.999


def w14e_income_label(rel: dict):
    """'copying', 'clean' or None (no PINCP value-set entry), from W14e's committed row."""
    vs = (rel.get("value_sets") or {}).get(INCOME)
    if not vs:
        return None
    copying = (
        vs["share_in_private_set"] >= COPY_SHARE
        and vs.get("share_only_in_other_states", 0.0) == 0.0
        and vs["private_singletons_released"] >= 1
    )
    return "copying" if copying else "clean"


def flagged_columns(report: dict) -> list:
    """Columns with a value-set flag, as the preregistration defines it."""
    src = report.get("source") or {}
    return [
        v["column"]
        for v in src.get("value_sets", [])
        if v["informative"] and v["copies_private_value_set"] and v["private_singletons_released"]
    ]


def run(zip_path: Path, releases: list, done: set) -> None:
    from fastapi.testclient import TestClient

    from synthproof.api.main import app

    if hashlib.sha256(zip_path.read_bytes()).hexdigest() != ZIP_SHA:
        raise SystemExit("archive SHA-256 does not match the preregistration")
    z = zipfile.ZipFile(zip_path)
    sources = {t: z.read(BUNDLE + p) for t, p in TARGETS.items()}
    client = TestClient(app)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        for n, rel in enumerate(releases):
            if rel["data_path"] in done:
                continue
            rec = {"data_path": rel["data_path"]}
            t0 = time.perf_counter()
            try:
                body = z.read(BUNDLE + rel["data_path"])
            except KeyError as exc:
                rec.update(status=None, refused=f"not in the archive: {exc}"[:200])
            else:
                rec["release_bytes"] = len(body)
                for _attempt in range(20):
                    res = client.post(
                        "/api/audit/external",
                        files=[
                            ("release", ("release.csv", io.BytesIO(body), "text/csv")),
                            (
                                "source",
                                ("source.csv", io.BytesIO(sources[rel["target"]]), "text/csv"),
                            ),
                        ],
                    )
                    if res.status_code != 429:
                        break
                    time.sleep(float(res.headers.get("Retry-After", "2")))
                rec["status"] = res.status_code
                if res.status_code == 200:
                    report = res.json()
                    src = report.get("source") or {}
                    rec.update(
                        flagged_columns=flagged_columns(report),
                        informative_columns=[
                            v["column"] for v in src.get("value_sets", []) if v["informative"]
                        ],
                        row_count_exact=src.get("row_count_exact"),
                        rare_extremes_reproduced=src.get("rare_extremes_reproduced"),
                        source_retained=report.get("source_retained"),
                        records={
                            k: v for k, v in (src.get("records") or {}).items() if k != "note"
                        },
                    )
                else:
                    rec["refused"] = res.text[:300]
            rec["seconds"] = round(time.perf_counter() - t0, 2)
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            if (n + 1) % 25 == 0:
                print(f"{n + 1} of {len(releases)}", flush=True)


def record_counts(dp: list, control: list) -> dict:
    """Counts for the copied-record check (exploratory, W14h amendment A1)."""

    def rec(r, key):
        return bool((r.get("records") or {}).get(key))

    informative = [r for r in control if rec(r, "informative")]
    either = [r for r in control if r["flagged_columns"] or rec(r, "copies_records")]
    return {
        "control_record_check_informative": len(informative),
        "control_copies_records": sum(rec(r, "copies_records") for r in control),
        "control_informative_and_copies_records": sum(
            rec(r, "copies_records") for r in informative
        ),
        "control_flagged_by_either_check": len(either),
        "control_unflagged_and_rows_not_distinctive": sum(
            1 for r in control if r not in either and not rec(r, "informative")
        ),
        "control_unflagged_although_rows_distinctive": sum(
            1 for r in control if r not in either and rec(r, "informative")
        ),
        "dp_record_check_informative": sum(rec(r, "informative") for r in dp),
        "dp_copies_records": sum(rec(r, "copies_records") for r in dp),
    }


def _score(cond) -> str:
    return "not testable" if cond is None else ("held" if cond else "did not hold")


def analyse(releases: list, lines: dict) -> dict:
    rows = []
    for rel in releases:
        got = lines[rel["data_path"]]
        rows.append(
            {
                "role": rel["role"],
                "library": rel["library"],
                "algorithm": rel["algorithm"],
                "target": rel["target"],
                "epsilon": rel["epsilon"],
                "data_path": rel["data_path"],
                "w14e_income": w14e_income_label(rel) if rel["role"] == "dp" else None,
                **{k: v for k, v in got.items() if k != "data_path"},
            }
        )
    answered = [r for r in rows if r.get("status") == 200]
    refused = [r for r in rows if r.get("status") != 200]
    dp = [r for r in answered if r["role"] == "dp"]
    copying = [r for r in dp if r["w14e_income"] == "copying"]
    clean = [r for r in dp if r["w14e_income"] == "clean"]
    control = [r for r in answered if r["role"] == "positive_control"]

    def income(r):
        return INCOME in r["flagged_columns"]

    by_algo = defaultdict(lambda: {"releases": 0, "income_flag": 0, "columns": defaultdict(int)})
    for r in answered:
        cell = by_algo[f"{r['role']} | {r['library']} | {r['algorithm']}"]
        cell["releases"] += 1
        cell["income_flag"] += int(income(r))
        for c in r["flagged_columns"]:
            cell["columns"][c] += 1
    table = [
        {"group": k, **{**v, "columns": dict(sorted(v["columns"].items()))}}
        for k, v in sorted(by_algo.items())
    ]
    return {
        "counts": {
            "releases": len(rows),
            "answered": len(answered),
            "refused": len(refused),
            "dp_answered": len(dp),
            "w14e_income_copying": len(copying),
            "w14e_income_copying_flagged": sum(income(r) for r in copying),
            "w14e_income_clean": len(clean),
            "w14e_income_clean_flagged": sum(income(r) for r in clean),
            "positive_control": len(control),
            "positive_control_flagged_any_column": sum(bool(r["flagged_columns"]) for r in control),
            "dp_flagged_on_any_column": sum(bool(r["flagged_columns"]) for r in dp),
            "dp_flagged_only_on_other_columns": sum(
                bool(r["flagged_columns"]) and not income(r) for r in dp
            ),
            "dp_row_count_exact": sum(bool(r["row_count_exact"]) for r in dp),
            "source_retained_true": sum(bool(r.get("source_retained")) for r in answered),
            **record_counts(dp, control),
        },
        "predictions": {
            "H1": _score(not refused),
            "H2": _score(all(income(r) for r in copying) if copying else None),
            "H3": _score(not any(income(r) for r in clean) if clean else None),
            "H4": _score(all(r["flagged_columns"] for r in control) if control else None),
        },
        "refusals": [
            {"data_path": r["data_path"], "status": r.get("status"), "message": r.get("refused")}
            for r in refused
        ],
        "by_algorithm": table,
        "releases": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", default="data/crc/crc_data_and_metric_bundle_1.3.zip")
    ap.add_argument("--analyse", action="store_true")
    args = ap.parse_args()
    w14e = json.loads(W14E.read_text(encoding="utf-8"))
    releases = w14e["releases"]
    text = LOG.read_text(encoding="utf-8") if LOG.exists() else ""
    lines = {}
    for s in text.splitlines():
        if s.strip():
            r = json.loads(s)
            lines.setdefault(r["data_path"], r)
    if not args.analyse:
        zp = Path(args.zip) if Path(args.zip).is_absolute() else ROOT / args.zip
        run(zp, releases, set(lines))
        for s in LOG.read_text(encoding="utf-8").splitlines():
            if s.strip():
                r = json.loads(s)
                lines.setdefault(r["data_path"], r)
    missing = [r["data_path"] for r in releases if r["data_path"] not in lines]
    if missing:
        print(f"{len(missing)} releases still to send; the analysis runs once all are on disk")
        return
    result = {
        "what": "W14h: POST /api/audit/external on every NIST CRC release W14e audited",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "archive_sha256": ZIP_SHA,
        "w14e_result_sha256": hashlib.sha256(W14E.read_bytes()).hexdigest(),
        **analyse(releases, lines),
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"counts": result["counts"], "predictions": result["predictions"]}, indent=1))


if __name__ == "__main__":
    main()
