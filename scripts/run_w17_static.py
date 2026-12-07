"""W17 Part 1: static check of every PyPI release for the data-derived category domain.
Preregistered in docs/prereg/W17_version_history.md before this script ran.
Downloads one distribution file per version (SHA-256 checked against PyPI), reads it as text;
never imports or runs package code.

    python scripts/run_w17_static.py  ->  results/w17/w17_static.json
"""
import hashlib
import io
import json
import re
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKGS = ROOT / "data" / "w17_pkgs"
OUT = ROOT / "results" / "w17" / "w17_static.json"
TODAY = "2026-11-18"

# (library, signature name, module path suffix or None for any file under prefix, prefix, regex)
SIGS = [
    ("smartnoise-synth", "label_fit", None, "snsynth/", r"self\.categories\[self\.category\]\s*=\s*val"),
    ("DataSynthesizer", "unique_bins", "DataSynthesizer/datatypes/AbstractAttribute.py", None,
     r"distribution_bins\s*=\s*self\.data_dropna\.unique\(\)"),
    ("dpmm", "pipeline", "dpmm/processing/table_binner.py", None, r"categories\s*=\s*series\.unique\(\)"),
    ("dpmm", "model", "dpmm/models/base/mechanisms/mechanism.py", None,
     r"df\.astype\(int\)\.max\(axis=0\)\s*\+\s*1"),
    ("synthcity", "privbayes", "synthcity/plugins/privacy/plugin_privbayes.py", None,
     r"LabelEncoder\(\)\.fit\(data\[col\]\)"),
]
PUBLIC_OPTION = re.compile(r"categorical_domain|domain=|constraints")


def py_files(blob: bytes, name: str) -> dict:
    """{path inside the package (top folder of an sdist stripped): text} for every .py file."""
    out = {}
    if name.endswith((".whl", ".zip")):
        z = zipfile.ZipFile(io.BytesIO(blob))
        items = [(n, lambda n=n: z.read(n)) for n in z.namelist()]
    else:
        t = tarfile.open(fileobj=io.BytesIO(blob))
        items = [(m.name, lambda m=m: t.extractfile(m).read()) for m in t.getmembers() if m.isfile()]
    for n, read in items:
        if n.endswith(".py"):
            out[n] = read().decode("utf-8", "replace")
    return out


def classify(files: dict, module, prefix, regex) -> dict:
    """present / absent / no module, with the matching lines (for change points)."""
    sel = {p: s for p, s in files.items()
           if (module and p.replace("\\", "/").endswith(module))
           or (prefix and ("/" + prefix in "/" + p.replace("\\", "/")))}
    if not sel:
        return dict(status="no module", lines=[], public_option=False)
    rx = re.compile(regex)
    lines = [ln.strip() for s in sel.values() for ln in s.splitlines() if rx.search(ln)]
    return dict(status="present" if lines else "absent", lines=lines,
                public_option=any(PUBLIC_OPTION.search(s) for s in sel.values()))


def vkey(v: str):
    return tuple(int(x) if x.isdigit() else -1 for x in re.split(r"[.]", v))


def score_v1(rows: list) -> str:
    """Held iff every version that has the module has the signature."""
    have = [r for r in rows if r["status"] != "no module"]
    if not have:
        return "not testable"
    return "held" if all(r["status"] == "present" for r in have) else "did not hold"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "w17-static-check"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def main() -> None:
    res = {}
    for lib in dict.fromkeys(s[0] for s in SIGS):
        meta = json.loads(fetch(f"https://pypi.org/pypi/{lib}/json"))
        rows = {}
        for ver in sorted(meta["releases"], key=vkey):
            files = meta["releases"][ver]
            if not files:
                continue
            pick = next((f for f in files if f["filename"].endswith(".whl")), None) or next(
                (f for f in files if f["packagetype"] == "sdist"), None)
            if pick is None:
                continue
            dest = PKGS / lib / pick["filename"]
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(fetch(pick["url"]))
            blob = dest.read_bytes()
            if hashlib.sha256(blob).hexdigest() != pick["digests"]["sha256"]:
                raise SystemExit(f"{dest}: SHA-256 does not match PyPI")
            pyf = py_files(blob, pick["filename"])
            rows[ver] = dict(file=pick["filename"], sha256=pick["digests"]["sha256"],
                             uploaded=min(f["upload_time_iso_8601"] for f in files)[:10],
                             sigs={name: classify(pyf, mod, pre, rx)
                                   for l, name, mod, pre, rx in SIGS if l == lib})
            print(f"{lib} {ver} read", flush=True)  # no outcomes
        out = {}
        for l, name, *_ in SIGS:
            if l != lib:
                continue
            seq = [dict(version=v, uploaded=r["uploaded"], **r["sigs"][name]) for v, r in rows.items()]
            first = next((x for x in seq if x["status"] == "present"), None)
            changes = [dict(before=a["version"], after=b["version"], before_lines=a["lines"],
                            after_lines=b["lines"], before_status=a["status"], after_status=b["status"])
                       for a, b in zip(seq, seq[1:]) if a["status"] != b["status"]]
            out[name] = dict(V1=score_v1(seq), versions=len(seq),
                             present=sum(x["status"] == "present" for x in seq),
                             absent=[x["version"] for x in seq if x["status"] == "absent"],
                             no_module=[x["version"] for x in seq if x["status"] == "no module"],
                             first_present=first and first["version"],
                             first_present_uploaded=first and first["uploaded"],
                             newest=seq[-1]["version"] if seq else None,
                             newest_status=seq[-1]["status"] if seq else None,
                             change_points=changes, per_version=seq)
        res[lib] = dict(files={v: dict(file=r["file"], sha256=r["sha256"]) for v, r in rows.items()},
                        signatures=out)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(
        what="W17 Part 1: static check of every PyPI release", prereg="docs/prereg/W17_version_history.md",
        checked_on=TODAY, libraries=res), indent=1), encoding="utf-8")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
