"""Build the tool paper's artifact bundle and scan it for identifying strings.

    python scripts/build_tool_artifact.py --out ../dist/plantedbench-artifact --deny terms.txt

Copies only what artifact/README.md names into a fresh folder (no git history), then searches
every copied text file for the terms in `--deny` (one per line, case-insensitive: author names,
institution, project name, account names). It reports every hit and exits non-zero if there is
one; it never edits a file, because how to reword a hit is the authors' decision.
"""

import argparse
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = [
    "plantedbench",
    "data/planted",
    "artifact",
    "tests/test_plantedbench.py",
    "tests/test_plantedbench_audit.py",
    "scripts/run_certified_audit.py",
    "results/crc/smartnoise_eps_audit.json",  # read by run_certified_audit --summarise (L7)
    "docs/prereg/W14l_certified_one_run_audit.md",
    "docs/prereg/W14l_certified_one_run_audit.amendments.md",
    "scripts/run_certified_audit_w14m.py",
    "docs/prereg/W14m_ceiling_and_synthcity.md",
    "docs/prereg/W14m_ceiling_and_synthcity.amendments.md",
    "scripts/run_certified_audit_w14n.py",
    "docs/prereg/W14n_replication_small_canaries_targets.md",
    "tests/test_w14n_runner.py",
    "scripts/run_certified_audit_w14o.py",
    "docs/prereg/W14o_dpsynth_two_arms.md",
    "tests/test_w14o_runner.py",
    "scripts/make_planted_tables.py",
    "scripts/run_cross_library_defaults.py",
    "scripts/analyse_cross_library_defaults.py",
    "scripts/run_planted_bench_validation.py",
    "scripts/build_tool_paper_tables.py",
    "scripts/run_repair_and_sweep.py",
    "scripts/run_library_sweep.py",
    "results/cross_library",
    "results/planted_bench",
    "results/crc/external_audit_on_crc.json",
    "results/crc/external_audit_on_crc_a1.json",
    "docs/prereg/W14g_cross_library_defaults.md",
    "docs/prereg/W14g_cross_library_defaults.amendments.md",
    "docs/prereg/W14i_planted_benchmark_validation.md",
    "docs/prereg/W14i_planted_benchmark_validation.amendments.md",
    "docs/prereg/W14j_repair_and_epsilon_sweep.md",
    "docs/prereg/W14k_library_epsilon_sweep.md",
    "research/paper_tool/tables",
]
TEXT = {".py", ".md", ".json", ".csv", ".txt", ".tex", ".toml", ".cfg"}
SKIP_DIRS = {"__pycache__"}
# Committed files that name the project but cannot be edited: a preregistration's SHA-256 is
# recorded in its result, so changing it would break the evidence that it came first. The bundle
# carries a redacted copy, and ARTIFACT_REDACTIONS.md gives each original's SHA-256 so the
# substitution can be checked once the authors are known.
REDACT = {
    "docs/prereg/W14l_certified_one_run_audit.md": [
        (
            "`synthproof/audit/steinke.py::epsilon_lower_bound`",
            "the project's independent implementation [name redacted for anonymous review]",
        )
    ],
    "docs/prereg/W14m_ceiling_and_synthcity.amendments.md": [
        (
            "`synthproof/audit/steinke.py`",
            "the project's independent module [name redacted for anonymous review]",
        )
    ],
}


def copy(out: Path) -> list:
    if out.exists():
        shutil.rmtree(out)
    files = []
    redacted = []
    for rel in INCLUDE:
        src = ROOT / rel
        if not src.exists():
            raise SystemExit(f"missing: {rel}")
        for f in [src] if src.is_file() else sorted(src.rglob("*")):
            if f.is_dir() or SKIP_DIRS & set(f.parts):
                continue
            dest = out / f.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix in TEXT:
                # Unix line endings whatever the checkout used: the result files are rewritten
                # with them on Linux, and an evaluator's file comparison must then show no
                # change (found testing the bundle in a Linux container, 2026-11-12). The
                # planted tables are stored with LF already, so their SHA-256 is unchanged.
                data = f.read_bytes().replace(b"\r\n", b"\n")
                key = str(f.relative_to(ROOT)).replace("\\", "/")
                for old, new in REDACT.get(key, []):
                    if data.count(old.encode()) != 1:
                        raise SystemExit(f"redaction target not found exactly once in {key}")
                    data = data.replace(old.encode(), new.encode())
                    redacted.append((key, hashlib.sha256(f.read_bytes()).hexdigest(), old, new))
                dest.write_bytes(data)
            else:
                shutil.copy2(f, dest)
            files.append(dest)
    # `pip install .` at the bundle root: the bundle gets its own small pyproject.
    shutil.copy2(ROOT / "artifact" / "bundle_pyproject.toml", out / "pyproject.toml")
    files.append(out / "pyproject.toml")
    if redacted:
        lines = [
            "# Redactions in this anonymous bundle",
            "",
            "These committed files name the project, and cannot be edited without breaking the",
            "SHA-256 their results record. The bundle carries a copy with one substitution each.",
            "The original's SHA-256 below equals the `prereg_sha256` field of the result file, so",
            "the substitution can be checked against the authors' repository after review.",
            "",
        ]
        for key, digest, _old, new in redacted:
            lines += [
                f"- `{key}`",
                f"  - original SHA-256: `{digest}`",
                "  - replaced: a reference to the project's own bound implementation",
                f"  - with: {new}",
                "",
            ]
        (out / "ARTIFACT_REDACTIONS.md").write_text("\n".join(lines), encoding="utf-8")
        files.append(out / "ARTIFACT_REDACTIONS.md")
    return files


def scan(files: list, out: Path, terms: list) -> list:
    hits = []
    for f in files:
        if f.suffix.lower() not in TEXT:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            low = line.lower()
            for t in terms:
                if t in low:
                    hits.append((str(f.relative_to(out)).replace("\\", "/"), n, t))
    return hits


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--deny", required=True, help="file of identifying terms, one per line")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if ROOT in out.parents or out == ROOT:
        raise SystemExit("write the bundle outside the repository")
    terms = [
        t.strip().lower()
        for t in Path(args.deny).read_text(encoding="utf-8").splitlines()
        if t.strip() and not t.startswith("#")
    ]
    files = copy(out)
    hits = scan(files, out, terms)
    print(f"{len(files)} files copied to {out}")
    by_file = {}
    for f, n, t in hits:
        by_file.setdefault(f, []).append((n, t))
    for f, items in sorted(by_file.items()):
        shown = ", ".join(f"line {n} '{t}'" for n, t in items[:6])
        more = f" (+{len(items) - 6} more)" if len(items) > 6 else ""
        print(f"  IDENTIFYING: {f}: {shown}{more}")
    if hits:
        raise SystemExit(
            f"{len(hits)} identifying strings in {len(by_file)} files: not anonymous yet"
        )
    print("no identifying string found for the given terms")


if __name__ == "__main__":
    main()
