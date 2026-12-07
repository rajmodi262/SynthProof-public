"""Which channels a release publishes, what the checker says about each, and what was measured.

Epsilon covers the synthetic table, not the artefact around it (results/CHANNEL_AUDIT.md). This
module turns that finding into something a reader of one sheet can use: it lists every channel the
sheet publishes (the table, the row count, the column bounds, the seed, each utility score), the
boundary check that covers it and that check's verdict, and the audited epsilon measured for that
kind of channel by the preregistered channel audits (W14, W14b) -- the range over every audited
configuration, for the naive and the mitigated form.

The measured evidence is about the channel TYPE on the audited instances, not about this
release's data. A measurement published on the real data that no audit covered (an attack AUC,
say) is reported as "not audited", never as safe.
"""

import json
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from synthproof.audit.boundary import audit_sheet
from synthproof.audit.boundary._types import domain_events

AUDIT_RESULTS = Path(__file__).resolve().parents[2] / "results" / "channel_audit"


@dataclass
class ChannelReport:
    channel: str  # C1..C8, or "other" for a measurement no audit covered
    name: str
    published: bool
    how: str  # what the sheet publishes for this channel
    check: str  # the boundary check that covers it
    checker_outside: bool  # the checker reads this channel as published outside epsilon
    # Why: "leak" (a check found it), "unverifiable" (nothing in the artefact can show it is
    # public), "outside" (published outside epsilon by the sheet's own declaration), "inside",
    # or "withheld" (not published at all).
    verdict: str
    findings: List[str] = field(default_factory=list)
    measured: Optional[Dict[str, Any]] = None  # audited-epsilon ranges, or None if not audited

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Which result key holds each channel's naive and mitigated audit (see scripts/run_channel_audit).
_AUDIT_KEYS = {
    "C1": ("C1", "C1"),
    "C2": ("C2_naive", "C2_mit"),
    "C3": ("C3_naive", "C3_mit"),
    "C4": ("C4_naive", "C4_mit"),
    "C5": ("C5", None),
    "C6": ("C6", None),
    "C7": ("C7", "C7"),
    "C8": ("C8", "C8"),
}


def load_evidence(results_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Audited-epsilon ranges per channel over every committed channel-audit configuration."""
    root = AUDIT_RESULTS if results_dir is None else Path(results_dir)
    files = sorted(root.glob("channel_audit.json")) + sorted((root / "ext").glob("*.json"))
    runs = []
    for p in files:
        try:
            runs.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except (OSError, ValueError):
            continue
    out: Dict[str, Any] = {"configurations": len(runs), "channels": {}}
    for ch, (naive_key, mit_key) in _AUDIT_KEYS.items():
        entry: Dict[str, Any] = {}
        for form, key in (("naive", naive_key), ("mitigated", mit_key)):
            if key is None:
                continue
            vals = [
                (d["channels"][key]["eps_emp"], d["channels"][key]["eps_ceiling"], d["proved_eps"])
                for _, d in runs
                if key in d.get("channels", {})
            ]
            if not vals:
                continue
            emp = [v[0] for v in vals]
            entry[form] = {
                "audited_eps_min": min(emp),
                "audited_eps_max": max(emp),
                "above_proved": sum(1 for e, _, p in vals if e > p),
                "configurations": len(vals),
                "max_ceiling": max(v[1] for v in vals),
            }
        if entry:
            out["channels"][ch] = entry
    out["sources"] = [str(p.relative_to(root.parents[1])).replace("\\", "/") for p, _ in runs]
    return out


@lru_cache(maxsize=1)
def cached_evidence() -> Dict[str, Any]:
    """`load_evidence()` read once per process: the committed audits do not change at runtime."""
    return load_evidence()


def _verdict(findings, code: str):
    fs = [f for f in findings if f.code == code]
    sev = {f.severity for f in fs}
    if "leak" in sev:
        verdict = "leak"
    elif "unverifiable" in sev:
        verdict = "unverifiable"
    elif code == "RB4" and "note" in sev:
        verdict = "outside"
    else:
        verdict = "inside"
    return verdict != "inside", verdict, [f"{f.code} {f.severity}" for f in fs]


def channel_report(
    sheet: Mapping[str, Any], evidence: Optional[Dict[str, Any]] = None
) -> List[ChannelReport]:
    """Every channel `sheet` publishes, with the checker's verdict and the measured evidence."""
    ev = load_evidence() if evidence is None else evidence
    measured = ev.get("channels", {})
    findings = audit_sheet(sheet).findings
    rows: List[ChannelReport] = []

    def add(ch, name, published, how, code):
        outside, verdict, fs = _verdict(findings, code)
        if not published and not outside:  # nothing published, and the check agrees
            verdict = "withheld"
        rows.append(
            ChannelReport(ch, name, published, how, code, outside, verdict, fs, measured.get(ch))
        )

    add("C1", "synthetic table", True, "the released rows", "RB5")
    n = sheet.get("num_rows")
    add(
        "C2",
        "row count",
        n is not None,
        (
            "row count not published"
            if n is None
            else f"num_rows = {n} ({sheet.get('release_rows_source') or 'no stated basis'})"
        ),
        "RB2",
    )
    src = sheet.get("domain_source")
    how = f"domain_source = {src or 'not stated'}"
    if src == "dp-estimated":
        k = len(domain_events(sheet))
        how += f" ({k} domain event(s) in mechanism_events)"
    add("C3", "column bounds", src is not None, how, "RB6")
    seed_stated = "seed" in sheet
    add(
        "C4",
        "seed",
        seed_stated and sheet.get("seed") is not None,
        (
            "seed withheld"
            if seed_stated and sheet.get("seed") is None
            else ("seed not stated" if not seed_stated else f"seed = {sheet.get('seed')}")
        ),
        "RB1",
    )
    ev_fields = sheet.get("evaluation") or {}
    if not isinstance(ev_fields, Mapping):
        # A caller-supplied sheet can carry anything here; reading `.items()` off a number or a
        # list raised, and the public report endpoint answered 500. Report it as published.
        outside, verdict, fs = _verdict(findings, "RB4")
        rows.append(
            ChannelReport(
                "other",
                "evaluation (not an object)",
                True,
                f"evaluation = {type(ev_fields).__name__}",
                "RB4",
                outside,
                verdict,
                fs,
            )
        )
        ev_fields = {}
    mapped = {
        "trtr": ("C5", "accuracy of a model trained on the real data"),
        "correlation_error": ("C6", "correlation error against the training data"),
        "tstr": ("C7", "utility of the synthetic table on a real holdout"),
    }
    seen = set()
    for key, value in ev_fields.items():
        hit = next((m for k, m in mapped.items() if key.startswith(k)), None)
        if hit:
            ch, name = hit
            add(ch, name, True, f"evaluation.{key} = {value}", "RB4")
            seen.add(ch)
            if ch == "C7":  # the same score, read for a record that sits in the holdout
                add(
                    "C8",
                    "the same score, for a person in the holdout",
                    True,
                    f"evaluation.{key} = {value}",
                    "RB4",
                )
        else:
            outside, verdict, fs = _verdict(findings, "RB4")
            rows.append(
                ChannelReport(
                    "other", f"evaluation.{key}", True, f"= {value}", "RB4", outside, verdict, fs
                )
            )
    order = {f"C{i}": i for i in range(1, 9)}
    rows.sort(key=lambda r: order.get(r.channel, 99))
    return rows


def _range(measured: Mapping[str, Any], form: str) -> str:
    x = measured.get(form)
    if not x:
        return "-"
    lo, hi = x["audited_eps_min"], x["audited_eps_max"]
    return f"{lo:.2f}" if abs(hi - lo) < 5e-3 else f"{lo:.2f}-{hi:.2f}"


def format_report(rows: List[ChannelReport]) -> str:
    lines = ["channel  published  checker   measured audited eps (naive | mitigated)   name"]
    for r in rows:
        m = r.measured or {}
        meas = (
            "not audited"
            if r.measured is None
            else f"{_range(m, 'naive')} | {_range(m, 'mitigated')}"
        )
        verdict = r.verdict.upper() if r.checker_outside else r.verdict
        pub = "yes" if r.published else "no"
        lines.append(f"{r.channel:<8} {pub:<10} {verdict:<9} {meas:<41} {r.name} [{r.how}]")
    return "\n".join(lines)
