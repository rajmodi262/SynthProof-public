"""LaTeX tables for the CODASPY 2027 submission, generated from committed results only.

Every number in the paper's tables comes from a file under results/; nothing is typed. Run after
any re-run and commit the output with it:

    python -m scripts.build_paper_tables            # writes research/paper_codaspy27/tables/
    python -m scripts.build_paper_tables --check    # fail if a committed table is stale
"""

import argparse
import json
import re
import sys
from pathlib import Path

# The channel-audit tables reuse the results document's own logic (which channels, which keys,
# how the checker is scored, how E1-E5, F1-F5 and G1-G5 are decided), so the paper and
# results/CHANNEL_AUDIT.md cannot disagree.
try:
    from scripts.build_results_docs import (
        ADV_CONFIGS,
        ADV_KEYS,
        CHANNEL_ROWS,
        EPS_SERIES,
        EPS_SWEEP,
        EXT_MIT_KEYS,
        EXT_NAIVE_KEYS,
        _adv_above,
        _checker_tally,
        adv_prediction_outcomes,
        adv_results,
        eps_prediction_outcomes,
        eps_results,
        ext_prediction_outcomes,
        ext_results,
        w14_prediction_outcomes,
    )
except ImportError:  # run as a plain file: python scripts/build_paper_tables.py
    from build_results_docs import (
        ADV_CONFIGS,
        ADV_KEYS,
        CHANNEL_ROWS,
        EPS_SERIES,
        EPS_SWEEP,
        EXT_MIT_KEYS,
        EXT_NAIVE_KEYS,
        _adv_above,
        _checker_tally,
        adv_prediction_outcomes,
        adv_results,
        eps_prediction_outcomes,
        eps_results,
        ext_prediction_outcomes,
        ext_results,
        w14_prediction_outcomes,
    )

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "paper_codaspy27" / "tables"


def _load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _tt(name: str) -> str:
    return r"\texttt{" + name.replace("_", r"\_") + "}"


def _tex(s: str) -> str:
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_")


def real_release_table() -> str:
    d = _load("results/real_release_study.json")
    props = list(d["property_definitions"])
    mark = {
        "documented": r"\ding{51}",
        "partial": r"$\sim$",
        "not_documented": r"--",
        "not_applicable": r"n/a",
    }
    short = {
        "israel_births_2014": "Israel births (synthetic)",
        "census_2020_redistricting": "Census 2020 P.L.~94-171",
        "census_2020_ddhca": "Census 2020 DDHC-A",
        "google_mobility": "Google Mobility",
        "microsoft_broadband": "MS Broadband",
        "wikimedia_pageviews": "Wikimedia pageviews",
    }
    lines = [
        r"\begin{table*}[t]",
        r"\centering\small",
        r"\caption{Boundary properties documented by six real DP releases, coded from their own "
        r"primary documentation (\ding{51}~documented, $\sim$~partial, --~not found in the fetched "
        r"sources, n/a~not applicable), and what the boundary auditor reports on the documented "
        r"values. P1~privacy parameter, P2~$\delta$, P3~mechanism, P4~unit of privacy, P5~basis of "
        r"exact sizes, P6~randomness withheld, P7~keyed fingerprint, "
        r"P8~measurements on confidential data labelled, P9~audit operating range, "
        r"P10~signed, P11~machine-checkable.}",
        r"\label{tab:real-releases}",
        r"\begin{tabular}{l" + "c" * len(props) + "rr}",
        r"\toprule",
        "Release & " + " & ".join(props) + r" & Leaks & Unverif. \\",
        r"\midrule",
    ]
    for r in d["releases"]:
        cells = " & ".join(mark[r["properties"][p]] for p in props)
        a = r["audit"]
        lines.append(
            f"{short.get(r['id'], _tex(r['name']))} & {cells} & "
            f"{a['leaks']} & {a['unverifiable']} \\\\"
        )
    totals = []
    for p in props:
        app = d["n_releases"] - d["coverage"][p]["not_applicable"]
        totals.append(f"{d['coverage'][p]['documented']}/{app}" if app else "n/a")
    lines += [
        r"\midrule",
        "Documented & " + " & ".join(totals) + r" & & \\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}",
    ]
    return "\n".join(lines)


W9_CELLS = [
    (m, e) for m in ("independent", "moments", "pairwise", "fixed_workload", "mst") for e in (1, 4)
]
W9_CELLS += [("aim", 1), ("dpvae", 1)]


def gdp_table() -> str:
    lines = [
        r"\begin{table}[t]",
        r"\centering\small",
        r"\caption{GDP audit of every mechanism on the worst-case instance (preregistered; "
        r"$\delta=10^{-2}$, $\alpha=0.05$, held-out threshold). Audited $\varepsilon$ is a lower "
        r"bound; the ceiling is the most the run count could certify. No cell claims a violation.}",
        r"\label{tab:gdp}",
        r"\begin{tabular}{lrrrrr}",
        r"\toprule",
        r"Mechanism & target $\varepsilon$ & proved & audited & ceiling & runs \\",
        r"\midrule",
    ]
    for mech, eps in W9_CELLS:
        d = _load(f"results/gdp/{mech}_eps{eps}.json")
        lines.append(
            f"{_tt(mech)} & {d['target_eps']:g} & {d['proved_eps']:.3f} & {d['eps_emp']:.3f} & "
            f"{d['eps_ceiling_at_this_n']:.1f} & {d['bounded_per_world']} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


def h1_table() -> str:
    d = _load("results/h1_confirmatory/analysis.json")
    r = d["comparisons"][0]
    lines = [
        r"\begin{table}[t]",
        r"\centering\small",
        r"\caption{Preregistered confirmatory comparison (UCI Adult, $\varepsilon=8$, "
        r"15 fresh seeds per mechanism): mean correlation error with 95\% CI.}",
        r"\label{tab:h1}",
        r"\begin{tabular}{lrl}",
        r"\toprule",
        r"Mechanism & Mean & 95\% CI \\",
        r"\midrule",
    ]
    for mech, c in r["cells"].items():
        lo, hi = c["ci95"]
        lines.append(f"{_tt(mech)} & {c['mean']:.4f} & [{lo:.4f}, {hi:.4f}] \\\\")
    lines += [
        r"\midrule",
        r"\multicolumn{3}{l}{AIM$-$pairwise "
        + f"{r['difference_aim_minus_pairwise']:+.4f}"
        + r", Welch $p="
        + f"{r['welch_p']:.4f}"
        + r"$, MDE "
        + f"{r['mde_at_80pct_power']:.4f}"
        + r"} \\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table}",
    ]
    return "\n".join(lines)


def lira_table() -> str:
    d = _load("results/lira_w10.json")
    lines = [
        r"\begin{table}[t]",
        r"\centering\small",
        r"\caption{LiRA (64 shadows, 40 targets, UCI Adult). The verbatim-copy control must reach "
        r"AUC~$\geq 0.9$ before any DP mechanism is attacked.}",
        r"\label{tab:lira}",
        r"\begin{tabular}{lrlr}",
        r"\toprule",
        r"Mechanism & $\varepsilon$ & AUC [95\% CI] & TPR@1\% \\",
        r"\midrule",
    ]
    for row in d["rows"]:
        lo, hi = row["auc_ci_95"]
        eps = "control" if row["target_eps"] is None else f"{row['target_eps']:g}"
        lines.append(
            f"{_tt(row['mechanism'])} & {eps} & {row['auc']:.3f} [{lo:.3f}, {hi:.3f}] & "
            f"{row['tpr_at_1pct_fpr']:.3f} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular}", r"\end{table}"]
    return "\n".join(lines)


# Short channel names for a one-column table; the ids and meanings are those of CHANNEL_ROWS.
CHANNEL_SHORT = {
    "C1": "C1 synthetic table",
    "C2": "C2 row count",
    "C3": "C3 column bounds",
    "C4": "C4 seed",
    "C5": "C5 TRTR accuracy",
    "C6": "C6 corr.\\ error (train)",
    "C7": "C7 TSTR, target in train",
    "C8": "C8 TSTR, target in holdout",
}

_FINDING_KIND = {"leak": "leak", "note": "note", "unverifiable": "unverif."}


def _eps(x: float, proved: float, places: int) -> str:
    """An audited epsilon, bold when it is above the proved epsilon."""
    s = f"{x:.{places}f}"
    return r"\textbf{" + s + "}" if x > proved else s


def _checker_cell(verdict: dict, above: bool) -> str:
    """'out: RB2 leak' / 'in: RB5 note', marked when it disagrees with the measurement."""
    findings = []
    for f in verdict["findings"]:
        rule, _, kind = f.partition(" ")
        findings.append(f"{rule} {_FINDING_KIND.get(kind, kind)}".strip())
    cell = "out" if verdict["outside"] else "in"
    if findings:
        cell += ": " + ", ".join(findings)
    if verdict["outside"] and not above:
        cell += r"$^{\dagger}$"  # over-flag
    elif above and not verdict["outside"]:
        cell += r"$^{\ddagger}$"  # missed leak
    return cell


def channel_audit_table() -> str:
    """W14: every channel of one release, naive and mitigated, beside the checker's verdict."""
    d = _load("results/channel_audit/channel_audit.json")
    proved, ch, chk = d["proved_eps"], d["channels"], d["checker"]
    agree, missed, over = _checker_tally(d)
    lines = [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{Every published channel of one release, audited for one record "
        r"(preregistered W14: UCI Adult, \texttt{pairwise}, target $\varepsilon="
        + f"{d['target_eps']:g}"
        + r"$, $\delta="
        + f"{d['delta']:g}"
        + r"$, $\alpha="
        + f"{d['alpha']:g}"
        + r"$, GDP lower bound with a held-out threshold, "
        + f"{d['runs_per_world']}"
        + r" runs per world). Naive: as a typical release publishes it; mitigated: declared row "
        r"count and schema bounds, seed withheld, only held-out utility published. "
        r"\textbf{Bold}: above the proved $\varepsilon="
        + f"{proved:.3f}"
        + r"$. Ceiling "
        + f"{ch['C1']['eps_ceiling']:.2f}"
        + r" at "
        + f"{ch['C1']['bounded_per_world']}"
        + r" bounded runs per world: a value at the ceiling is set by the run count. Checker: "
        r"the static checker on the sheet alone (out = outside $\varepsilon$); "
        r"$^{\dagger}$over-flag, $^{\ddagger}$missed leak. "
        + f"{agree} agree, {missed} missed, {over} over-flags."
        + r"}",
        r"\label{tab:channel-audit}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrlrl@{}}",
        r"\toprule",
        r" & \multicolumn{2}{c}{Naive} & \multicolumn{2}{c}{Mitigated} \\",
        r"\cmidrule(lr){2-3}\cmidrule(l){4-5}",
        r"Channel & $\hat\varepsilon$ & Checker & $\hat\varepsilon$ & Checker \\",
        r"\midrule",
    ]
    for cid, _name, naive_key, mit_key in CHANNEL_ROWS:
        cells = []
        for cfg, key in (("naive", naive_key), ("mitigated", mit_key)):
            if key is None:
                cells.append(r"\multicolumn{2}{c}{not published}")
                continue
            e = ch[key]["eps_emp"]
            cells.append(f"{_eps(e, proved, 3)} & {_checker_cell(chk[cfg][cid], e > proved)}")
        lines.append(f"{CHANNEL_SHORT[cid]} & {cells[0]} & {cells[1]} \\\\")
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table}"]
    return "\n".join(lines)


def _tex_prediction(text: str) -> str:
    return re.sub(r"\beps\b", r"$\\varepsilon$", _tex(text))


def channel_audit_ext_table() -> str:
    """W14b: the channel audit over 3 datasets x 2 mechanisms x 2 targets, and E1-E5."""
    found = ext_results()
    if not found:
        raise SystemExit("no results/channel_audit/ext/*.json: run scripts/run_channel_audit_ext")
    first = found[0][1]
    proved_all = {f"{d['proved_eps']:.3f}" for _c, d in found}
    ceilings = {
        (f"{d['channels']['C1']['eps_ceiling']:.2f}", d["channels"]["C1"]["bounded_per_world"])
        for _c, d in found
    }
    runs = {d["runs_per_world"] for _c, d in found}
    if len(proved_all) != 1 or len(ceilings) != 1 or len(runs) != 1:
        raise SystemExit("W14b configurations differ in proved eps, ceiling or runs; split caption")
    (proved_s,) = proved_all
    ((ceiling_s, bounded),) = ceilings
    (n_runs,) = runs
    dname = {"adult": "Adult", "bank": "Bank", "diabetes": "Diabetes"}
    lines = [
        r"\begin{table*}[t]",
        r"\centering\small",
        r"\caption{The channel audit of Table~\ref{tab:channel-audit} over three datasets, two "
        r"mechanisms and two target records (preregistered W14b: "
        + f"{len(found)}"
        + r" configurations, "
        + f"{n_runs}"
        + r" runs per world, target $\varepsilon="
        + f"{first['target_eps']:g}"
        + r"$, proved $\varepsilon="
        + proved_s
        + r"$ in every configuration, ceiling "
        + ceiling_s
        + r" at "
        + f"{bounded}"
        + r" bounded runs per world). C1--C8: audited $\hat\varepsilon$ of the naive release "
        r"(C1 synthetic table, C2 row count, C3 column bounds, C4 seed, C5 TRTR accuracy, "
        r"C6 correlation error vs.\ training data, C7 TSTR on holdout with the target in training, "
        r"C8 the same with the target in the holdout). Mitigated max: largest $\hat\varepsilon$ "
        r"over C1--C4 and C7 with the mitigations. C8 3\,d.p.: C8 with the score rounded to three "
        r"decimals. \textbf{Bold}: above the proved $\varepsilon$. Checker: missed leaks / "
        r"over-flags over every channel, naive and mitigated.}",
        r"\label{tab:channel-audit-ext}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}lll" + "r" * 10 + "c@{}}",
        r"\toprule",
        r" & & & \multicolumn{8}{c}{Naive release, audited $\hat\varepsilon$} & Mitigated & C8 "
        r"& Checker \\",
        r"\cmidrule(lr){4-11}",
        r"Dataset & Mechanism & Target & "
        + " & ".join(f"C{i}" for i in range(1, 9))
        + r" & max & 3\,d.p. & missed / over \\",
        r"\midrule",
    ]
    tot_missed = tot_over = 0
    for (dset, mech, kind), d in found:
        ch, proved = d["channels"], d["proved_eps"]
        _agree, missed, over = _checker_tally(d)
        tot_missed += missed
        tot_over += over
        cells = " & ".join(_eps(ch[k]["eps_emp"], proved, 2) for k in EXT_NAIVE_KEYS)
        mit = max(ch[k]["eps_emp"] for k in EXT_MIT_KEYS)
        lines.append(
            f"{dname.get(dset, dset)} & {_tt(mech)} & {kind} & {cells} & "
            f"{_eps(mit, proved, 2)} & {_eps(ch['C8_3dp']['eps_emp'], proved, 2)} & "
            f"{missed} / {over} \\\\"
        )
    lines += [
        r"\midrule",
        r"\multicolumn{13}{l}{Total over "
        + f"{len(found)}"
        + r" configurations} & "
        + f"{tot_missed} / {tot_over}"
        + r" \\",
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table*}",
        "",
    ]
    n, outcomes = ext_prediction_outcomes()
    lines += [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{The five W14b predictions, fixed before the first run and decided mechanically "
        r"from the results of Table~\ref{tab:channel-audit-ext} (" + f"{n}" + r" configurations).}",
        r"\label{tab:channel-audit-pred}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lp{0.47\columnwidth}"
        r"p{0.25\columnwidth}l@{}}",
        r"\toprule",
        r" & Prediction & Result & Verdict \\",
        r"\midrule",
    ]
    for pid, text, result, held in outcomes:
        verdict = "held" if held else r"\textbf{did not hold}"
        lines.append(f"{pid} & {_tex_prediction(text)} & {_tex(result)} & {verdict} \\\\")
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table}"]
    return "\n".join(lines)


def channel_audit_overflags_table() -> str:
    """W14b: where the checker's over-flags fall, by channel, form and target kind.

    Same scoring as _checker_tally (outside but measured at or below the proved epsilon); the
    total must equal the over-flag total of Table channel-audit-ext, and is checked here.
    """
    found = ext_results()
    groups: dict = {}
    for (_dset, _mech, kind), d in found:
        proved, ch, chk = d["proved_eps"], d["channels"], d["checker"]
        for cid, _name, naive_key, mit_key in CHANNEL_ROWS:
            for form, key in (("naive", naive_key), ("mitigated", mit_key)):
                if key is None:
                    continue
                v = chk[form][cid]
                if v["outside"] and not ch[key]["eps_emp"] > proved:
                    g = groups.setdefault(
                        cid,
                        {"rules": set(), "naive": 0, "mitigated": 0, "outlier": 0, "typical": 0},
                    )
                    g["rules"].update(f.split(" ")[0] for f in v["findings"])
                    g[form] += 1
                    g[kind] += 1
    total = sum(g["naive"] + g["mitigated"] for g in groups.values())
    expected = sum(_checker_tally(d)[2] for _c, d in found)
    if total != expected:
        raise SystemExit(f"over-flag breakdown {total} != _checker_tally total {expected}")
    missed = sum(_checker_tally(d)[1] for _c, d in found)
    missed_txt = (
        r"No channel measured above the proved $\varepsilon$ was missed."
        if missed == 0
        else f"{missed} channels measured above the proved " + r"$\varepsilon$ were missed."
    )
    lines = [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{Where the checker's "
        + f"{total}"
        + r" over-flags in Table~\ref{tab:channel-audit-ext} fall: channels the checker puts "
        r"outside $\varepsilon$ that measured at or below it, by release form and target kind. "
        + missed_txt
        + "}",
        r"\label{tab:channel-audit-overflags}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}llrrrrr@{}}",
        r"\toprule",
        r"Channel & Rule & naive & mitig. & outlier & typical & total \\",
        r"\midrule",
    ]
    for cid, _name, _n, _m in CHANNEL_ROWS:
        if cid not in groups:
            continue
        g = groups[cid]
        lines.append(
            f"{CHANNEL_SHORT[cid]} & {', '.join(sorted(g['rules']))} & {g['naive']} & "
            f"{g['mitigated']} & {g['outlier']} & {g['typical']} & "
            f"{g['naive'] + g['mitigated']} \\\\"
        )
    lines += [
        r"\midrule",
        r"\multicolumn{6}{l}{Total} & " + f"{total}" + r" \\",
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table}",
    ]
    return "\n".join(lines)


def _predictions_table(
    label: str, caption: str, outcomes: list, failed_word: str = r"\textbf{did not hold}"
) -> list:
    """A preregistered-prediction table: id, prediction, result, verdict (None = reported)."""
    lines = [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{" + caption + "}",
        r"\label{" + label + "}",
        r"\setlength{\tabcolsep}{4pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lp{0.40\columnwidth}"
        r"p{0.30\columnwidth}l@{}}",
        r"\toprule",
        r" & Prediction & Result & Verdict \\",
        r"\midrule",
    ]
    for pid, text, result, held in outcomes:
        if held is None:
            verdict = "reported"
        else:
            verdict = "held" if held else failed_word
        lines.append(f"{pid} & {_tex_prediction(text)} & {_tex(result)} & {verdict} \\\\")
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table}"]
    return lines


def channel_audit_eps_table() -> str:
    """W14c: the Adult/Bank pairwise series over target epsilon, with W14b's epsilon-1 rows."""
    found = dict(eps_results())
    total = len(EPS_SERIES) * len(EPS_SWEEP)
    if len(found) != total:
        raise SystemExit(
            f"W14c: {len(found)} of {total} results/channel_audit/eps/*.json present; "
            "run scripts/run_channel_audit_ext --sweep before building the paper table"
        )
    ceilings = {
        (f"{d['channels']['C1']['eps_ceiling']:.2f}", d["channels"]["C1"]["bounded_per_world"])
        for d in found.values()
    }
    runs = {d["runs_per_world"] for d in found.values()}
    if len(ceilings) != 1 or len(runs) != 1:
        raise SystemExit("W14c configurations differ in ceiling or runs; split the caption")
    ((ceiling_s, bounded),) = ceilings
    (n_runs,) = runs
    sweep = ", ".join(f"{e:g}" for e in EPS_SWEEP)
    dname = {"adult": "Adult", "bank": "Bank"}
    lines = [
        r"\begin{table*}[t]",
        r"\centering\small",
        r"\caption{The channel audit of Table~\ref{tab:channel-audit-ext} over target "
        r"$\varepsilon$ (preregistered W14c: Adult and Bank, \texttt{pairwise}, outlier and "
        r"typical target, target $\varepsilon \in \{"
        + sweep
        + r"\}$, "
        + f"{len(found)}"
        + r" configurations, "
        + f"{n_runs}"
        + r" runs per world, ceiling "
        + ceiling_s
        + r" at "
        + f"{bounded}"
        + r" bounded runs per world at every $\varepsilon$). Rows marked $\varepsilon=1$ are the "
        r"W14b results, not re-run. Columns as in Table~\ref{tab:channel-audit-ext}; "
        r"C2$-$proved: the naive row count's audited $\hat\varepsilon$ minus the proved "
        r"$\varepsilon$. \textbf{Bold}: above the proved $\varepsilon$. Checker: missed leaks / "
        r"over-flags over every channel, naive and mitigated; the total row counts the W14c "
        r"configurations only.}",
        r"\label{tab:channel-audit-eps}",
        r"\setlength{\tabcolsep}{2.5pt}",
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llrr" + "r" * 11 + "c@{}}",
        r"\toprule",
        r" & & & & \multicolumn{8}{c}{Naive release, audited $\hat\varepsilon$} & Mitigated & C8 "
        r"& C2$-$ & Checker \\",
        r"\cmidrule(lr){5-12}",
        r"Dataset & Target & $\varepsilon$ & proved & "
        + " & ".join(f"C{i}" for i in range(1, 9))
        + r" & max & 3\,d.p. & proved & missed / over \\",
        r"\midrule",
    ]
    tot_missed = tot_over = 0
    for i, (dset, kind) in enumerate(EPS_SERIES):
        if i:
            lines.append(r"\addlinespace")
        for e in sorted((1.0, *EPS_SWEEP)):
            if e == 1.0:
                d = _load(f"results/channel_audit/ext/{dset}_pairwise_{kind}.json")
                eps_cell = r"1$^{*}$"
            else:
                d = found[(dset, kind, e)]
                eps_cell = f"{e:g}"
            ch, proved = d["channels"], d["proved_eps"]
            _agree, missed, over = _checker_tally(d)
            if e != 1.0:
                tot_missed += missed
                tot_over += over
            cells = " & ".join(_eps(ch[k]["eps_emp"], proved, 2) for k in EXT_NAIVE_KEYS)
            mit = max(ch[k]["eps_emp"] for k in EXT_MIT_KEYS)
            gap = ch["C2_naive"]["eps_emp"] - proved
            lines.append(
                f"{dname.get(dset, dset)} & {kind} & {eps_cell} & {proved:.3f} & {cells} & "
                f"{_eps(mit, proved, 2)} & {_eps(ch['C8_3dp']['eps_emp'], proved, 2)} & "
                f"{gap:.2f} & {missed} / {over} \\\\"
            )
    lines += [
        r"\midrule",
        r"\multicolumn{15}{l}{Total over the "
        + f"{len(found)}"
        + r" W14c configurations ($^{*}$W14b rows excluded)} & "
        + f"{tot_missed} / {tot_over}"
        + r" \\",
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table*}",
        "",
    ]
    n, outcomes = eps_prediction_outcomes()
    lines += _predictions_table(
        "tab:channel-audit-eps-pred",
        r"The five W14c predictions, fixed before any run and decided mechanically from "
        r"the results of Table~\ref{tab:channel-audit-eps} (" + f"{n}" + r" configurations). "
        r"F3 counts the C2 series and the C3 outlier series.",
        outcomes,
    )
    return "\n".join(lines)


def channel_audit_adversary_table() -> str:
    """W14d: both adversaries on the same regenerated runs, per channel and configuration."""
    found = adv_results()
    if len(found) != len(ADV_CONFIGS):
        raise SystemExit(
            f"W14d: {len(found)} of {len(ADV_CONFIGS)} results/channel_audit/adversary/*.json "
            "present; run scripts/run_second_adversary --all before building the paper table"
        )
    proved_all = {f"{d['proved_eps']:.3f}" for _c, d in found}
    ceilings = {
        (
            f"{d['gradient_boosting']['C1']['eps_ceiling']:.2f}",
            d["gradient_boosting"]["C1"]["bounded_per_world"],
        )
        for _c, d in found
    }
    if len(proved_all) != 1 or len(ceilings) != 1:
        raise SystemExit("W14d configurations differ in proved eps or ceiling; split the caption")
    (proved_s,) = proved_all
    ((ceiling_s, bounded),) = ceilings
    short = {
        "w14": "W14",
        "adult_independent_outlier": r"Adult, ind., out.",
        "bank_pairwise_outlier": r"Bank, pw., out.",
        "bank_pairwise_typical": r"Bank, pw., typ.",
        "diabetes_pairwise_typical": r"Diab., pw., typ.",
    }
    lines = [
        r"\begin{table*}[t]",
        r"\centering\small",
        r"\caption{A second adversary on the same runs (preregistered W14d). Per-run channel "
        r"features regenerated for W14 and four W14b configurations; each cell is the audited "
        r"$\hat\varepsilon$ of the gradient-boosted adversary (GB) / of a per-channel "
        r"likelihood-ratio test with a kernel density per feature and world (LR), both through "
        r"the same held-out GDP bound. Proved $\varepsilon="
        + proved_s
        + r"$ in every configuration; ceiling "
        + ceiling_s
        + r" at "
        + f"{bounded}"
        + r" bounded runs per world. Columns: dataset, mechanism (\texttt{independent} / "
        r"\texttt{pairwise}), target (outlier / typical). \textbf{Bold}: above the proved "
        r"$\varepsilon$. Last column: configurations where both / GB only / LR only / neither "
        r"detect the channel. Not detected means not detected by these two adversaries.}",
        r"\label{tab:channel-audit-adversary}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}l" + "c" * len(found) + "c@{}}",
        r"\toprule",
        r"Channel & " + " & ".join(short.get(c, _tex(c)) for c, _d in found) + r" & "
        r"both / GB / LR / neither \\",
        r"\midrule",
    ]
    for key in ADV_KEYS:
        cells = []
        both = gb_only = lr_only = neither = 0
        for _c, d in found:
            proved = d["proved_eps"]
            g = d["gradient_boosting"][key]["eps_emp"]
            lr = d["likelihood_ratio"][key]["eps_emp"]
            cells.append(f"{_eps(g, proved, 2)} / {_eps(lr, proved, 2)}")
            a = _adv_above(d, "gradient_boosting", key)
            b = _adv_above(d, "likelihood_ratio", key)
            both += a and b
            gb_only += a and not b
            lr_only += b and not a
            neither += not a and not b
        lines.append(
            f"{_tex(key)} & "
            + " & ".join(cells)
            + f" & {both} / {gb_only} / {lr_only} / {neither} \\\\"
        )
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table*}", ""]
    n, outcomes = adv_prediction_outcomes()
    lines += _predictions_table(
        "tab:channel-audit-adversary-pred",
        r"The W14d predictions, fixed before the run and decided mechanically from the results "
        r"of Table~\ref{tab:channel-audit-adversary} (" + f"{n}" + r" configurations). G4 "
        r"compares the regenerated GB values with the committed W14b files; G5 was an open "
        r"question with no direction predicted, so it is reported, not scored.",
        outcomes,
    )
    return "\n".join(lines)


CRC_RESULT = "results/crc/crc_channel_audit.json"
CRC_REPRO = "results/crc/smartnoise_repro.json"


def _kn(x: dict) -> str:
    return f"{x['k']}/{x['n']}"


def crc_table() -> str:
    """W14e: the 260 DP releases of the NIST CRC archive, per algorithm, and P1-P5."""
    d = _load(CRC_RESULT)
    s = d["summary"]
    if s["errors"]:
        raise SystemExit(
            f"W14e: {len(s['errors'])} releases could not be read; fix before the table"
        )
    dp, pos = s["roles"]["dp"], s["roles"]["positive_control"]
    lines = [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{Channels in real DP releases made by others (preregistered W14e): the "
        + f"{dp['releases']}"
        + r" DP releases of the NIST CRC Data and Metrics Archive v1.3, per library and "
        r"algorithm. Exact $n$: the release has the source table's row count. Rare extreme: it "
        r"reproduces a minimum or maximum held by at most "
        + f"{d['rare_holders_max']}"
        + r" records of its own private source. Chance: the same test against the other "
        r"states' private extremes. Last row: the positive control (a 40\% subsample of the "
        r"source, not DP). No release states a seed (P5).}",
        r"\label{tab:crc}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrrr@{}}",
        r"\toprule",
        r"Library / algorithm & Releases & Exact $n$ & Rare extreme & Chance \\",
        r"\midrule",
    ]
    for name, a in s["algorithms"].items():
        lines.append(
            f"{_tex(name)} & {a['releases']} & {_kn(a['row_count_exact'])} & "
            f"{_kn(a['discloses_rare_extreme'])} & {_kn(a['chance_rare'])} \\\\"
        )
    lines += [
        r"\midrule",
        f"All DP & {dp['releases']} & {_kn(dp['row_count_exact'])} & "
        f"{_kn(dp['discloses_rare_extreme'])} & {_kn(dp['chance_rare'])} \\\\",
        f"Positive control & {pos['releases']} & {_kn(pos['row_count_exact'])} & "
        f"{_kn(pos['discloses_rare_extreme'])} & {_kn(pos['chance_rare'])} \\\\",
        r"\bottomrule",
        r"\end{tabular*}",
        r"\end{table}",
        "",
    ]
    outcomes = []
    for p in d["predictions"]:
        r = p["result"]
        if isinstance(r, dict) and "k" in r:
            res = f"{r['k']} of {r['n']}"
        elif p["id"] == "P2":
            res = "; ".join(f"{x['library']}: {', '.join(x['algorithms'])}" for x in r)
        elif p["id"] == "P3":
            res = "; ".join(
                f"{a} {v['disclose']:.2f} vs chance {v['chance']:.2f}" for a, v in r.items()
            )
        else:
            res = str(r)
        outcomes.append((p["id"], p["text"], res, p["held"]))
    lines += _predictions_table(
        "tab:crc-pred",
        r"The W14e predictions, fixed before any release was opened (preregistration SHA-256 "
        + d["preregistration_sha256"][:12]
        + r"\ldots) and decided by the runner from Table~\ref{tab:crc}. Three did not hold.",
        outcomes,
    )
    return "\n".join(lines)


def crc_leak_table() -> str:
    """W14e post hoc (amendment A1) and the reproduction on smartnoise-synth's default path."""
    d = _load(CRC_RESULT)
    vs = d["summary"]["value_sets_post_hoc"]
    rp = _load(CRC_REPRO)
    lines = [
        r"\begin{table}[t]",
        r"\centering\footnotesize",
        r"\caption{The income column (\texttt{PINCP}). Top, POST HOC (amendment A1, exploratory): "
        r"CRC DP releases whose distinct incomes all come from their own private source (at "
        r"least 99.9\%, none found only in another state's), the most single-holder private "
        r"incomes any one release outputs, and the epsilons at which copying occurs. Bottom: "
        r"smartnoise-synth "
        + _tex(rp["smartnoise_synth"])
        + r" MST on the public \texttt{ma2019} source, one seed per row: with column types "
        r"inferred (the default) and with income passed as continuous over its public range. "
        r"Singletons: private incomes held by one person.}",
        r"\label{tab:crc-leak}",
        r"\setlength{\tabcolsep}{3pt}",
        r"\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrl@{}}",
        r"\toprule",
        r"CRC algorithm & Copy private set & Singletons (max) & Epsilons \\",
        r"\midrule",
    ]
    for name, cols in vs.items():
        e = cols.get("PINCP")
        if not e or not name.startswith("dp: "):
            continue
        eps = ", ".join(f"{x:g}" for x in e["epsilons_copying"]) or "--"
        lines.append(
            f"{_tex(name[4:])} & {e['copies_private_value_set']}/{e['releases_with_column']} & "
            f"{e['private_singletons_released_max']} & {eps} \\\\"
        )
    lines += [
        r"\midrule",
        r"Reproduction & $\varepsilon$ & Singletons & Max released \\",
        r"\midrule",
    ]
    for arm, rows in (
        ("default (inferred)", rp["default_path"]),
        ("public range", rp["public_range_fix"]),
    ):
        for a in rows:
            r = a["release_income"]
            lines.append(
                f"{arm} & {a['epsilon']:g} & {r['private_singletons_released']} of "
                f"{r['private_singletons']} & {'yes' if r['private_max_released'] else 'no'} \\\\"
            )
    lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table}"]
    return "\n".join(lines)


def channel_audit_w14_pred_table() -> str:
    """W14: P1-P5, scored by the results document's own function."""
    caption = (
        r"The W14 predictions, fixed before the run (\texttt{docs/prereg/W14\_channel\_audit.md}, "
        r"\S5) and scored mechanically from Table~\ref{tab:channel-audit}. P2 asked "
        r"for all five naive channels above the proved $\varepsilon$; one was not detected."
    )
    lines = _predictions_table("tab:channel-audit-p", caption, w14_prediction_outcomes())
    return "\n".join(lines)


TABLES = {
    "channel_audit_w14_pred.tex": channel_audit_w14_pred_table,
    "crc.tex": crc_table,
    "crc_leak.tex": crc_leak_table,
    "real_releases.tex": real_release_table,
    "gdp.tex": gdp_table,
    "h1.tex": h1_table,
    "lira.tex": lira_table,
    "channel_audit.tex": channel_audit_table,
    "channel_audit_ext.tex": channel_audit_ext_table,
    "channel_audit_overflags.tex": channel_audit_overflags_table,
    "channel_audit_eps.tex": channel_audit_eps_table,
    "channel_audit_adversary.tex": channel_audit_adversary_table,
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    stale = []
    for name, fn in TABLES.items():
        text = (
            "% GENERATED by scripts/build_paper_tables.py from results/ -- do not edit.\n"
            + fn()
            + "\n"
        )
        path = OUT / name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(name)
        else:
            path.write_text(text, encoding="utf-8")
    if stale:
        sys.exit(
            "Stale paper tables: "
            + ", ".join(stale)
            + " (run python -m scripts.build_paper_tables)"
        )
    print("up to date" if args.check else f"wrote {len(TABLES)} tables to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
