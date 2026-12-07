"""Regenerates the results tables inside the results documents from their JSON.

Tables in `results/*.md` were typed by hand, and a re-run that changed the JSON left them stale
(commit a8a31b1 updated eight result files and none of their documents). Each table now lives
between markers and is rebuilt from data:

    <!-- BEGIN GENERATED: adversary-table -->
    ...table...
    <!-- END GENERATED: adversary-table -->

    python -m scripts.build_results_docs            # rewrite every generated block in place
    python -m scripts.build_results_docs --check    # exit 1 if any block is out of date

`tests/test_results_docs_generated.py` runs `--check`, so a JSON change without a document
change fails CI.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _signed(x: float, places: int = 3) -> str:
    return f"{x:+.{places}f}".replace("-", "−")


# ---------------------------------------------------------------------------- generators


def adversary_table() -> str:
    d = _load("results/adversary_comparison.json")
    rows = [
        "| Mechanism | ε | **algorithm-aware** | distance (current) | Δ | focal points |",
        "|---|---:|---|---|---:|---:|",
    ]
    for c in d["cells"]:
        delta = c["delta_auc"]
        cell = _signed(delta)
        rows.append(
            f"| `{c['mechanism']}` | {c['target_eps']:g} | "
            f"{c['aware_auc_mean']:.3f} ± {c['aware_auc_sd']:.3f} | "
            f"{c['distance_auc_mean']:.3f} ± {c['distance_auc_sd']:.3f} | "
            f"{'**' + cell + '**' if delta < 0 else cell} | {c['n_focal_points']} |"
        )
    seeds = sorted({c["seeds"] for c in d["cells"]})
    rows.append("")
    rows.append(
        f"*{len(d['cells'])} cells, {'/'.join(map(str, seeds))} seeds each, "
        f"{d['n_rows']:,} rows; generated from `results/adversary_comparison.json`.*"
    )
    return "\n".join(rows)


def _ablation_table(rel: str) -> str:
    d = _load(rel)
    rows = [
        "| pair | \\|true corr\\| | err measured | err not measured | effect | 95% CI | relative |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    effects = sorted(d["effects"].items(), key=lambda kv: -kv[1]["abs_true_corr"])
    for k, e in effects:
        lo, hi = e["effect_ci_95"]
        spans = " *(spans 0)*" if lo < 0 < hi else ""
        rel_eff = f"{100 * e['relative_effect']:+.1f}%".replace("-", "−")
        rows.append(
            f"| `{k.replace('|', ' x ')}` | {e['abs_true_corr']:.4f} | "
            f"{e['err_when_measured']:.4f} | {e['err_when_not_measured']:.4f} | "
            f"{_signed(e['effect'], 4)} | "
            f"[{_signed(lo, 4)}, {_signed(hi, 4)}]{spans} | {rel_eff} |"
        )
    r_all = d["corr_abs_true_vs_effect"]
    r_ex = d.get("corr_abs_true_vs_effect_excluding_degrading")
    rows.append("")
    line = f"`corr(|true corr|, effect)` = **{_signed(r_all)}** over all {len(effects)} pairs"
    if r_ex is not None and d["pairs_where_measuring_helped"] < d["pairs_compared"]:
        line += f", and **{_signed(r_ex)}** with any pair where measuring hurt excluded"
    rows.append(
        line
        + f". Measuring helped on {d['pairs_where_measuring_helped']} of {d['pairs_compared']} "
        f"pairs. *Generated from `{rel}`.*"
    )
    return "\n".join(rows)


def selection_table_adult() -> str:
    return _ablation_table("results/selection_ablation.json")


def selection_table_acs() -> str:
    return _ablation_table("results/acs/selection_ablation.json")


def selection_floor_table() -> str:
    """Measured vs the `none` arm (no two-way marginal measured at all), both datasets."""
    rows = [
        "| dataset | pair | \\|true corr\\| | err measured | err none arm "
        "| effect vs none | 95% CI |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for label, rel in (
        ("Adult", "results/selection_ablation.json"),
        ("ACS", "results/acs/selection_ablation.json"),
    ):
        effects = _load(rel)["effects"]
        for k, e in sorted(effects.items(), key=lambda kv: -kv[1]["abs_true_corr"]):
            lo, hi = e["effect_vs_none_ci_95"]
            spans = " *(spans 0)*" if lo < 0 < hi else ""
            rows.append(
                f"| {label} | `{k.replace('|', ' x ')}` | {e['abs_true_corr']:.4f} | "
                f"{e['err_when_measured']:.4f} | {e['err_none_arm']:.4f} | "
                f"{_signed(e['effect_vs_none'], 4)} | [{_signed(lo, 4)}, {_signed(hi, 4)}]{spans} |"
            )
    rows.append("")
    rows.append(
        "*Generated from `results/selection_ablation.json` and "
        "`results/acs/selection_ablation.json`.*"
    )
    return "\n".join(rows)


def auditor_table() -> str:
    d = _load("results/auditor_comparison.json")
    rows = [
        "| canary budget | leak | paired ε | one-run ε | one-run ceiling |",
        "|---:|---:|---:|---:|---:|",
    ]
    for c in d["cells"]:
        p, o = c["paired_eps_mean"], c["one_run_eps_mean"]
        ps, os_ = f"{p:.3f}", f"{o:.3f}"
        if o > p:
            os_ = f"**{os_}**"
        elif p > o:
            ps = f"**{ps}**"
        rows.append(
            f"| {c['canary_budget']} | {c['leak_fraction']:.2f} | {ps} | {os_} | "
            f"{c['one_run_ceiling']:.3f} |"
        )
    rows.append("")
    rows.append(
        f"*Means over seeds {d['seeds']}, UCI Adult n = {d['n_rows']:,}, α = {d['alpha']}; "
        "generated from `results/auditor_comparison.json` "
        "(`python -m scripts.run_auditor_comparison`).*"
    )
    return "\n".join(rows)


def _h1_by_mechanism(rel: str) -> Dict[str, Dict[float, dict]]:
    out: Dict[str, Dict[float, dict]] = {}
    for c in _load(rel)["cells"]:
        out.setdefault(c["mechanism"], {})[c["target_eps"]] = c
    return out


def h1_trend_table() -> str:
    """Mean correlation error per mechanism across the epsilon grid (UCI Adult)."""
    rel = "results/h1_all_families.json"
    by = _h1_by_mechanism(rel)
    grid = sorted(next(iter(by.values())))
    rows = [
        f"| mechanism | ε = {grid[0]:g} → {grid[-1]:g} | change |",
        "|---|---|---:|",
    ]
    for mech in ("independent", "pairwise", "aim"):
        vals = [by[mech][e]["correlation_error"]["mean"] for e in grid]
        series = " → ".join(f"{v:.4f}" for v in vals)
        rows.append(f"| {mech} | {series} | {_signed(vals[-1] - vals[0], 4)} |")
    rows.append("")
    rows.append(f"*Means over seeds; generated from `{rel}`.*")
    return "\n".join(rows)


def h1_ratio_table() -> str:
    """proved ε / target ε per mechanism across the grid (UCI Adult)."""
    rel = "results/h1_all_families.json"
    by = _h1_by_mechanism(rel)
    rows = ["| mechanism | proved/target across the grid |", "|---|---|"]
    for mech in ("independent", "pairwise", "aim"):
        cells = by[mech]
        ratios = [cells[e]["proved_eps"]["mean"] / e for e in sorted(cells)]
        rows.append(f"| {mech} | {', '.join(f'{r:.3f}' for r in ratios)} |")
    rows.append("")
    rows.append(f"*Generated from `{rel}`.*")
    return "\n".join(rows)


_IMP = "results/imputation_audit.json"
_ARM_LABEL = {
    "A0": "Complete-case drop (`dropna`)",
    "A1": "Sentinel (`__MISSING__`)",
    "A2": "Uncharged Private Imputation",
    "A3": "Charged DP Imputation",
}
_MECH_LABEL = {"independent": "Independent", "dpvae": "DP-VAE"}


def _ci(stat: dict) -> str:
    lo, hi = stat["ci_95"]
    return f"{stat['mean']:.4f} [{lo:.4f}, {hi:.4f}]"


def _overlap(a: dict, b: dict) -> bool:
    return not (a["ci_95"][1] < b["ci_95"][0] or b["ci_95"][1] < a["ci_95"][0])


def _imp_cell(cells: dict, arm: str, mech: str, eps: float, cond: str) -> dict:
    return cells[f"{arm}_{mech}_eps{eps:.1f}_{cond}"]


def imputation_arms_table() -> str:
    """Every arm, on Adult with its native missingness: research/imputation_audit/RESULTS.md."""
    cells = _load(_IMP)["cells"]
    rows = [
        "| Mechanism | $\\varepsilon$ | Arm | Handling Description | DistanceMIA AUC [95% CI] "
        "| DOMIAS AUC [95% CI] | Verdict vs Pre-Reg |",
        "|---|---|---|---|---|---|---|",
    ]
    for mech in ("independent", "dpvae"):
        for eps in (1.0, 4.0):
            a2 = _imp_cell(cells, "A2", mech, eps, "native")["distance_mia"]
            a3 = _imp_cell(cells, "A3", mech, eps, "native")["distance_mia"]
            for arm in ("A0", "A1", "A2", "A3"):
                c = _imp_cell(cells, arm, mech, eps, "native")
                dist = _ci(c["distance_mia"])
                verdict = {"A0": "Baseline control", "A1": "Structural control"}.get(arm)
                if arm == "A2":
                    dist = f"**{dist}**"
                    verdict = (
                        "**Null ($H_0$): Overlaps A3**"
                        if _overlap(a2, a3)
                        else "**Separates from A3**"
                    )
                elif arm == "A3":
                    dist = f"**{dist}**"
                    verdict = "Charged baseline"
                rows.append(
                    f"| **{_MECH_LABEL[mech]}** | {eps:.1f} | **{arm}** | {_ARM_LABEL[arm]} | "
                    f"{dist} | {_ci(c['domias'])} | {verdict} |"
                )
    rows.append("")
    rows.append(f"*Generated from `{_IMP}`.*")
    return "\n".join(rows)


def imputation_conditions_table() -> str:
    """Injected missingness, IndependentMarginalGenerator: research/imputation_audit/RESULTS.md."""
    cells = _load(_IMP)["cells"]
    label = {"mcar": "MCAR", "mar": "MAR", "mnar": "MNAR"}
    rows = [
        "| Condition | $\\varepsilon$ | Arm A2 (Uncharged) DistMIA | Arm A3 (Charged DP) DistMIA "
        "| Overlap? | Arm A0 (`dropna`) DistMIA |",
        "|---|---|---|---|---|---|",
    ]
    for kind in ("mcar", "mar", "mnar"):
        for rate in (10, 20):
            for eps in (1.0, 4.0):
                cond = f"{kind}_{rate}"
                a2, a3, a0 = (
                    _imp_cell(cells, arm, "independent", eps, cond)["distance_mia"]
                    for arm in ("A2", "A3", "A0")
                )
                ov = "**YES**" if _overlap(a2, a3) else "**NO**"
                rows.append(
                    f"| **{label[kind]} {rate}%** | {eps:.1f} | {_ci(a2)} | {_ci(a3)} | {ov} | "
                    f"{_ci(a0)} |"
                )
    rows.append("")
    rows.append(f"*Generated from `{_IMP}`.*")
    return "\n".join(rows)


def imputation_paper_table() -> str:
    """The same native-missingness cells, one row per mechanism and budget: PAPER_SECTION.md."""
    cells = _load(_IMP)["cells"]
    rows = [
        "| Generative Model | Privacy Budget | Arm A0 (`dropna`) | Arm A1 (Sentinel) "
        "| Arm A2 (Uncharged) | Arm A3 (Charged DP) |",
        "|---|---|---|---|---|---|",
    ]
    for mech in ("independent", "dpvae"):
        for eps in (1.0, 4.0):
            v = [_ci(_imp_cell(cells, a, mech, eps, "native")["distance_mia"]) for a in _ARM_LABEL]
            rows.append(
                f"| **{_MECH_LABEL[mech]}** | $\\varepsilon = {eps:.1f}$ | {v[0]} | {v[1]} | "
                f"**{v[2]}** | **{v[3]}** |"
            )
    rows.append("")
    rows.append(f"*Distance-MIA AUC [95% CI]. Generated from `{_IMP}`.*")
    return "\n".join(rows)


# (document, block name, generator)

# The preregistered W9 cells, in the order docs/prereg/W9_gdp_audit.md lists them.
W9_CELLS = [
    (m, e) for m in ("independent", "moments", "pairwise", "fixed_workload", "mst") for e in (1, 4)
] + [("aim", 1), ("dpvae", 1)]


def gdp_w9_table() -> str:
    """Audited vs proved epsilon per mechanism: results/gdp/*.json (W9)."""
    rows = [
        "| Mechanism | target ε | proved ε | **audited ε** (lower bound) | ceiling ε "
        "| audited / proved | μ_emp | comparator μ | violation | bounded runs/world |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    hashes = set()
    for mech, eps in W9_CELLS:
        rel = f"results/gdp/{mech}_eps{eps}.json"
        if not (ROOT / rel).exists():
            rows.append(f"| `{mech}` | {eps} | not run | | | | | | | |")
            continue
        d = _load(rel)
        hashes.add(d["preregistration_sha256"])
        verdict = (
            "**claimed**"
            if d["violation_claimed"]
            else ("flagged" if d["violation_flagged"] else "none")
        )
        rows.append(
            f"| `{mech}` | {d['target_eps']:g} | {d['proved_eps']:.4f} | "
            f"**{d['eps_emp']:.4f}** | {d['eps_ceiling_at_this_n']:.2f} | "
            f"{d['eps_emp'] / d['proved_eps']:.3f} | {d['mu_emp']:.4f} | "
            f"{d['comparator_mu']:.4f} | {verdict} | {d['bounded_per_world']} |"
        )
    rows.append("")
    rows.append(
        f"*Generated from `results/gdp/*.json`. delta = 1e-2, alpha = 0.05; every cell ran under "
        f"the preregistration with SHA-256 {', '.join(sorted(h[:12] for h in hashes)) or '—'}…*"
    )
    return "\n".join(rows)


_STATUS_MARK = {"documented": "Y", "partial": "~", "not_documented": "N", "not_applicable": "–"}


def real_release_coverage_table() -> str:
    """Which of P1-P11 each release documents: results/real_release_study.json (W11)."""
    d = _load("results/real_release_study.json")
    props = list(d["property_definitions"])
    rows = [
        "| Release | type | " + " | ".join(props) + " |",
        "|---|---|" + ":-:|" * len(props),
    ]
    for r in d["releases"]:
        marks = " | ".join(_STATUS_MARK[r["properties"][p]] for p in props)
        rows.append(f"| {r['name']} | {r['release_type']} | {marks} |")

    def _total(p: str) -> str:
        applicable = d["n_releases"] - d["coverage"][p]["not_applicable"]
        return f"{d['coverage'][p]['documented']}/{applicable}" if applicable else "n/a"

    totals = " | ".join(_total(p) for p in props)
    rows.append(f"| **documented / applicable** | | {totals} |")
    rows.append("")
    rows.append(
        "*Y documented · ~ partial · N not found in the fetched sources · – not applicable. "
        "Generated from `results/real_release_study.json`.*"
    )
    return "\n".join(rows)


def real_release_audit_table() -> str:
    """What the boundary auditor reports on each release's documented values (W11)."""
    d = _load("results/real_release_study.json")
    rows = ["| Release | leaks | unverifiable | findings |", "|---|---:|---:|---|"]
    for r in d["releases"]:
        a = r["audit"]
        found = ", ".join(f"{f['code']} {f['severity']}" for f in a["findings"])
        rows.append(f"| {r['name']} | {a['leaks']} | {a['unverifiable']} | {found} |")
    rows.append("")
    rows.append("*Generated from `results/real_release_study.json`.*")
    return "\n".join(rows)


def h1_confirmatory_table() -> str:
    """The preregistered AIM-vs-pairwise confirmatory run (W10): results/h1_confirmatory/."""
    d = _load("results/h1_confirmatory/analysis.json")
    rows = [
        "| Dataset | eps | mechanism | seeds | correlation error, mean [95% CI] | SD |",
        "|---|---:|---|---:|---|---:|",
    ]
    verdicts = []
    for r in d["comparisons"]:
        for mech, c in r["cells"].items():
            lo, hi = c["ci95"]
            rows.append(
                f"| {r['dataset']} | {r['eps']:g} | `{mech}` | {c['n']} | "
                f"{c['mean']:.4f} [{lo:.4f}, {hi:.4f}] | {c['sd']:.4f} |"
            )
        verdicts.append(
            f"**{r['dataset']}, eps {r['eps']:g}: {r['verdict']}** -- AIM minus pairwise "
            f"{r['difference_aim_minus_pairwise']:+.4f}, Welch p = {r['welch_p']:.4f} "
            f"(Holm-adjusted {r['welch_p_holm']:.4f}); TOST p = {r['tost_p']:.4f} at margin "
            f"+/-{d['margin']:g}; minimum detectable difference at 80% power "
            f"{r['mde_at_80pct_power']:.4f}."
        )
    rows.append("")
    rows.extend(verdicts)
    rows.append("")
    rows.append(
        f"*Generated from `results/h1_confirmatory/analysis.json`. Preregistration SHA-256 "
        f"{d['preregistration_sha256'][:12]}..., amendments {d['amendments_sha256'][:12]}...*"
    )
    return "\n".join(rows)


def lira_w10_table() -> str:
    """LiRA at 64 shadows (W10b): results/lira_w10.json."""
    d = _load("results/lira_w10.json")
    rows = [
        "| Mechanism | eps | AUC [95% CI] | TPR @ 1% FPR | TPR @ 10% FPR | targets | shadows |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for r in d["rows"]:
        lo, hi = r["auc_ci_95"]
        eps = "control" if r["target_eps"] is None else f"{r['target_eps']:g}"
        rows.append(
            f"| `{r['mechanism']}` | {eps} | {r['auc']:.3f} [{lo:.3f}, {hi:.3f}] | "
            f"{r['tpr_at_1pct_fpr']:.3f} | {r['tpr_at_10pct_fpr']:.3f} | {r['num_targets']} | "
            f"{r['num_shadows']} |"
        )
    rows.append("")
    rows.append(
        f"*Generated from `results/lira_w10.json`; preregistration SHA-256 "
        f"{d['preregistration_sha256'][:12]}...*"
    )
    return "\n".join(rows)


def h2_w10_table() -> str:
    """H2 with 4000 canaries and 10 seeds (W10b): results/h2_w10.json and its analysis."""
    raw = _load("results/h2_w10.json")
    an = _load("results/h2_w10_analysis.json")
    rows = [
        "| Attribute | subgroup | eps | canaries | ceiling | audited eps, mean over seeds "
        "| max over seeds | mean accuracy |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in raw["cells"]:
        for g in c["subgroups"]:
            rows.append(
                f"| {c['attribute']} | {g['subgroup']} | {c['target_eps']:g} | "
                f"{g['num_canaries']} | {g['ceiling']:.2f} | {g['mean_audited_eps']:.4f} | "
                f"{g['max_audited_eps']:.4f} | "
                f"{g['mean_accuracy']:.4f} |"
            )
    m = an["multiplicity"]
    n_tests = len(m["labels"])
    n_equiv = sum(1 for e in an["equivalence"] if e["equivalent"])
    det = an["detectability"]
    rows.append("")
    rows.append(
        f"**{n_tests} subgroup tests; surviving Benjamini-Hochberg: "
        f"{sum(m['bh_reject'])}; surviving Bonferroni: {sum(m['bonferroni_reject'])}. "
        f"Equivalent to chance within the pre-specified margin: {n_equiv} of {n_tests}.** "
        f"Largest subgroup mean audited eps {det['observed_max_epsilon']:.4f} against a ceiling of "
        f"{det['ceiling']:.2f} at {det['num_canaries']} canaries per subgroup."
    )
    rows.append("")
    rows.append(
        f"*Generated from `results/h2_w10.json` and `results/h2_w10_analysis.json`; "
        f"{raw['total_canaries']} canaries, {len(raw['seeds'])} seeds; preregistration SHA-256 "
        f"{raw['preregistration_sha256'][:12]}...*"
    )
    return "\n".join(rows)


CHANNEL_ROWS = [
    ("C1", "synthetic table", "C1", "C1"),
    ("C2", "row count", "C2_naive", "C2_mit"),
    ("C3", "column bounds", "C3_naive", "C3_mit"),
    ("C4", "seed", "C4_naive", "C4_mit"),
    ("C5", "TRTR accuracy", "C5", None),
    ("C6", "correlation error vs training data", "C6", None),
    ("C7", "TSTR on holdout (target in training)", "C7", "C7"),
    ("C8", "TSTR on holdout (target in holdout)", "C8", "C8"),
]


def channel_audit_table() -> str:
    """Every channel of one release, audited for one record (W14): results/channel_audit/."""
    d = _load("results/channel_audit/channel_audit.json")
    proved = d["proved_eps"]
    ch, chk = d["channels"], d["checker"]
    rows = [
        "| Channel | release | audited eps | rounded to 3 d.p. | above proved eps? "
        "| checker says outside eps? | agree |",
        "|---|---|---:|---:|---|---|---|",
    ]
    fn = fp = agree = 0
    for cid, name, naive_key, mit_key in CHANNEL_ROWS:
        for cfg, key in (("naive", naive_key), ("mitigated", mit_key)):
            if key is None:
                rows.append(f"| {cid} {name} | {cfg} | not published | | | | |")
                continue
            r = ch[key]
            r3 = ch.get(key + "_3dp")
            above = r["eps_emp"] > proved
            outside = chk[cfg][cid]["outside"]
            ok = above == outside
            agree += ok
            fn += above and not outside
            fp += outside and not above
            rows.append(
                f"| {cid} {name} | {cfg} | {r['eps_emp']:.3f} | {r3['eps_emp']:.3f} | "
                if r3
                else f"| {cid} {name} | {cfg} | {r['eps_emp']:.3f} | | "
            )
            rows[-1] += (
                f"{'yes' if above else 'no'} | {'yes' if outside else 'no'} "
                f"({', '.join(chk[cfg][cid]['findings']) or 'no finding'}) | "
                f"{'yes' if ok else '**no**'} |"
            )
    rows.append("")
    rows.append(
        f"**Proved epsilon {proved:.4f}; ceiling {ch['C1']['eps_ceiling']:.2f} at "
        f"{ch['C1']['bounded_per_world']} bounded runs per world. Checker against measurement: "
        f"{agree} agree, {fn} missed leaks (checker inside, measured above), {fp} over-flags "
        f"(checker outside, measured at or below).**"
    )
    rows.append("")
    rows.append(
        f"*Generated from `results/channel_audit/channel_audit.json`; preregistration SHA-256 "
        f"{d['preregistration_sha256'][:12]}...*"
    )
    return "\n".join(rows)


def _checker_tally(d: dict) -> Tuple[int, int, int]:
    """(agree, missed leaks, over-flags) of the checker against one channel-audit result."""
    proved, ch, chk = d["proved_eps"], d["channels"], d["checker"]
    agree = fn = fp = 0
    for cid, _name, naive_key, mit_key in CHANNEL_ROWS:
        for cfg, key in (("naive", naive_key), ("mitigated", mit_key)):
            if key is None:
                continue
            above = ch[key]["eps_emp"] > proved
            outside = chk[cfg][cid]["outside"]
            agree += above == outside
            fn += above and not outside
            fp += outside and not above
    return agree, fn, fp


EXT_CONFIGS = [
    (d, m, t)
    for d in ("adult", "bank", "diabetes")
    for m in ("pairwise", "independent")
    for t in ("outlier", "typical")
]


# Naive form of every channel, and the channels a mitigated release still publishes (C5 and C6
# are withheld; C8 is reported on its own because no mitigation removes it). Shared with
# scripts/build_paper_tables.py so the paper and the results document cannot diverge.
EXT_NAIVE_KEYS = ["C1", "C2_naive", "C3_naive", "C4_naive", "C5", "C6", "C7", "C8"]
EXT_MIT_KEYS = ["C1", "C2_mit", "C3_mit", "C4_mit", "C7"]


def ext_results() -> List[Tuple[Tuple[str, str, str], dict]]:
    """((dataset, mechanism, target kind), result) for every W14b configuration on disk."""
    return [
        (cfg, _load(f"results/channel_audit/ext/{cfg[0]}_{cfg[1]}_{cfg[2]}.json"))
        for cfg in EXT_CONFIGS
        if (ROOT / f"results/channel_audit/ext/{cfg[0]}_{cfg[1]}_{cfg[2]}.json").exists()
    ]


def channel_audit_ext_table() -> str:
    """W14b: the channel audit over 3 datasets x 2 mechanisms x 2 targets (channel_audit/ext)."""
    found = ext_results()
    naive_keys, mit_keys = EXT_NAIVE_KEYS, EXT_MIT_KEYS
    rows = [
        "| dataset | mechanism | target | proved eps | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 "
        "| mitigated max (C1-C4, C7) | C8 at 3 d.p. | checker: missed / over-flags |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    tot_fn = tot_fp = 0
    for (dset, mech, kind), d in found:
        ch = d["channels"]
        _agree, fn, fp = _checker_tally(d)
        tot_fn += fn
        tot_fp += fp
        cells = " | ".join(f"{ch[k]['eps_emp']:.2f}" for k in naive_keys)
        mit = max(ch[k]["eps_emp"] for k in mit_keys)
        rows.append(
            f"| {dset} | {mech} | {kind} | {d['proved_eps']:.3f} | {cells} | {mit:.2f} | "
            f"{ch['C8_3dp']['eps_emp']:.2f} | {fn} / {fp} |"
        )
    rows.append("")
    rows.append(
        f"**{len(found)} of {len(EXT_CONFIGS)} preregistered configurations. Naive form in the "
        f"C1-C8 columns (audited epsilon). Checker against measurement over every channel and "
        f"both forms: {tot_fn} missed leaks, {tot_fp} over-flags.**"
    )
    rows.append("")
    if found:
        rows.append(
            f"*Generated from `results/channel_audit/ext/*.json`; preregistration SHA-256 "
            f"{found[0][1]['preregistration_sha256'][:12]}...*"
        )
    return "\n".join(rows)


W14_P2_KEYS = ["C2_naive", "C3_naive", "C4_naive", "C5", "C6"]


def w14_prediction_outcomes() -> List[Tuple[str, str, str, bool]]:
    """P1-P5 of docs/prereg/W14_channel_audit.md section 5, read mechanically off the result.

    Scored exactly as stated: P2 asks for ALL FIVE naive channels above the proved epsilon, so
    one undetected channel fails it. "Published" in P5 is the mitigated release's channels
    (EXT_MIT_KEYS), C8 excluded as the prediction says.
    """
    d = _load("results/channel_audit/channel_audit.json")
    proved = d["proved_eps"]

    def eps(key):
        return d["channels"][key]["eps_emp"]

    p2_above = [k for k in W14_P2_KEYS if eps(k) > proved]
    p2_missing = [k for k in W14_P2_KEYS if k not in p2_above]
    p5_above = [k for k in EXT_MIT_KEYS if eps(k) > proved]
    return [
        (
            "P1",
            "C1 at or below the proved eps",
            f"C1 {eps('C1'):.2f} vs proved {proved:.2f}",
            eps("C1") <= proved,
        ),
        (
            "P2",
            "naive C2, C3, C4, C5 and C6 all above it",
            f"{len(p2_above)} of {len(W14_P2_KEYS)} above"
            + (f"; not detected: {', '.join(p2_missing)}" if p2_missing else ""),
            not p2_missing,
        ),
        (
            "P3",
            "C7 (target in training) at or below it",
            f"C7 {eps('C7'):.2f}",
            eps("C7") <= proved,
        ),
        (
            "P4",
            "C8 (target in holdout) above it",
            f"C8 {eps('C8'):.2f} at full precision",
            eps("C8") > proved,
        ),
        (
            "P5",
            "mitigated: every published channel except C8 at or below it",
            f"{len(EXT_MIT_KEYS) - len(p5_above)} of {len(EXT_MIT_KEYS)} at or below"
            + (f"; above: {', '.join(p5_above)}" if p5_above else ""),
            not p5_above,
        ),
    ]


def channel_audit_predictions() -> str:
    """P1-P5 of docs/prereg/W14_channel_audit.md, as a Markdown table."""
    rows = ["| prediction | result | verdict |", "|---|---|---|"]
    for pid, text, result, held in w14_prediction_outcomes():
        verdict = "**held**" if held else "**did not hold**"
        rows.append(f"| {pid} {text} | {result} | {verdict} |")
    rows.append("")
    rows.append(
        "*Scored mechanically from `results/channel_audit/channel_audit.json` by "
        "`w14_prediction_outcomes` in `scripts/build_results_docs.py`, against section 5 of the "
        "preregistration as written.*"
    )
    return "\n".join(rows)


def ext_prediction_outcomes() -> Tuple[int, List[Tuple[str, str, str, bool]]]:
    """E1-E5 of docs/prereg/W14b_channel_audit_extension.md, read mechanically off the results.

    Returns (configurations found, [(id, prediction, result, held), ...]). Shared with
    scripts/build_paper_tables.py.
    """
    found = ext_results()

    def above(d, key):
        return d["channels"][key]["eps_emp"] > d["proved_eps"]

    def count(pred):
        return sum(1 for cfg, d in found if pred(cfg, d))

    n = len(found)
    e1 = count(lambda c, d: not above(d, "C1"))
    e2 = count(lambda c, d: above(d, "C2_naive") and above(d, "C4_naive"))
    out_n = count(lambda c, d: c[2] == "outlier")
    typ_n = n - out_n
    e3o = count(lambda c, d: c[2] == "outlier" and above(d, "C3_naive"))
    e3t = count(lambda c, d: c[2] == "typical" and not above(d, "C3_naive"))
    e4 = count(lambda c, d: above(d, "C8"))
    e5 = sum(_checker_tally(d)[1] for _c, d in found)
    return n, [
        ("E1", "C1 at or below proved eps everywhere", f"{e1} of {n}", e1 == n),
        ("E2", "naive C2 and C4 above it everywhere", f"{e2} of {n}", e2 == n),
        (
            "E3",
            "naive C3 above it for outliers, not for typical targets",
            f"outliers {e3o} of {out_n}; typical {e3t} of {typ_n}",
            e3o == out_n and e3t == typ_n,
        ),
        ("E4", "C8 above it in at least half", f"{e4} of {n}", 2 * e4 >= n),
        ("E5", "checker misses no channel measured above it", f"{e5} missed", e5 == 0),
    ]


def channel_audit_ext_predictions() -> str:
    """E1-E5 of docs/prereg/W14b_channel_audit_extension.md, as a Markdown table."""
    n, outcomes = ext_prediction_outcomes()
    rows = ["| prediction | result | verdict |", "|---|---|---|"]
    for pid, text, result, held in outcomes:
        verdict = "**held**" if held else "**did not hold**"
        rows.append(f"| {pid} {text} | {result} | {verdict} |")
    if n < len(EXT_CONFIGS):
        rows.append("")
        rows.append(f"*Partial: {n} of {len(EXT_CONFIGS)} configurations; not a final verdict.*")
    return "\n".join(rows)


# W14c (docs/prereg/W14c_channel_audit_eps.md): Adult and Bank, pairwise, both targets, swept over
# target epsilon. The epsilon-1 point of each series is the W14b result, not re-run.
EPS_SERIES = [(d, t) for d in ("adult", "bank") for t in ("outlier", "typical")]
EPS_SWEEP = (0.5, 2.0, 4.0, 8.0)


def _eps_path(dset: str, kind: str, eps: float) -> Path:
    return ROOT / f"results/channel_audit/eps/{dset}_pairwise_{kind}_eps{eps:g}.json"


def eps_results() -> List[Tuple[Tuple[str, str, float], dict]]:
    """((dataset, target kind, target eps), result) for every W14c configuration on disk."""
    return [
        ((dset, kind, e), json.loads(_eps_path(dset, kind, e).read_text(encoding="utf-8")))
        for dset, kind in EPS_SERIES
        for e in EPS_SWEEP
        if _eps_path(dset, kind, e).exists()
    ]


def _eps_series_row(dset: str, kind: str, e: float, d: dict, source: str) -> str:
    ch = d["channels"]
    _agree, fn, fp = _checker_tally(d)
    cells = " | ".join(f"{ch[k]['eps_emp']:.2f}" for k in EXT_NAIVE_KEYS)
    mit = max(ch[k]["eps_emp"] for k in EXT_MIT_KEYS)
    gap = ch["C2_naive"]["eps_emp"] - d["proved_eps"]
    return (
        f"| {dset} | {kind} | {e:g}{source} | {d['proved_eps']:.3f} | {cells} | {mit:.2f} | "
        f"{ch['C8_3dp']['eps_emp']:.2f} | {gap:.2f} | {fn} / {fp} |"
    )


def channel_audit_eps_table() -> str:
    """W14c: each (dataset, target) series over target epsilon, with W14b's epsilon-1 point."""
    found = dict(eps_results())
    rows = [
        "| dataset | target | target eps | proved eps | C1 | C2 | C3 | C4 | C5 | C6 | C7 | C8 "
        "| mitigated max (C1-C4, C7) | C8 at 3 d.p. | C2 minus proved "
        "| checker: missed / over-flags |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    tot_fn = tot_fp = 0
    for dset, kind in EPS_SERIES:
        for e in sorted((1.0, *EPS_SWEEP)):
            if e == 1.0:
                p = ROOT / f"results/channel_audit/ext/{dset}_pairwise_{kind}.json"
                if p.exists():
                    rows.append(
                        _eps_series_row(dset, kind, e, _load(str(p.relative_to(ROOT))), " (W14b)")
                    )
                continue
            d = found.get((dset, kind, e))
            if d is None:
                rows.append(f"| {dset} | {kind} | {e:g} | not run yet | | | | | | | | | | | | |")
                continue
            _a, fn, fp = _checker_tally(d)
            tot_fn += fn
            tot_fp += fp
            rows.append(_eps_series_row(dset, kind, e, d, ""))
    n = len(found)
    total = len(EPS_SERIES) * len(EPS_SWEEP)
    rows.append("")
    rows.append(
        f"**{n} of {total} preregistered configurations. Naive form in the C1-C8 columns "
        f"(audited epsilon). Checker against measurement over the W14c configurations, every "
        f"channel and both forms: {tot_fn} missed leaks, {tot_fp} over-flags.**"
    )
    if found:
        any_d = next(iter(found.values()))
        ceil = any_d["channels"]["C1"]
        rows.append("")
        rows.append(
            f"*Ceiling {ceil['eps_ceiling']:.2f} at {ceil['bounded_per_world']} bounded runs per "
            f"world, the same at every epsilon. Generated from `results/channel_audit/eps/*.json` "
            f"(epsilon-1 rows from `results/channel_audit/ext/`); preregistration SHA-256 "
            f"{any_d['preregistration_sha256'][:12]}...*"
        )
    return "\n".join(rows)


# W14d (docs/prereg/W14d_second_adversary.md): both adversaries on the same regenerated runs.
ADV_CONFIGS = [
    "w14",
    "adult_independent_outlier",
    "bank_pairwise_outlier",
    "bank_pairwise_typical",
    "diabetes_pairwise_typical",
]
ADV_KEYS = [
    "C1",
    "C2_naive",
    "C2_mit",
    "C3_naive",
    "C3_mit",
    "C4_naive",
    "C4_mit",
    "C5",
    "C6",
    "C7",
    "C8",
    "C5_3dp",
    "C6_3dp",
    "C7_3dp",
    "C8_3dp",
]
ADV_DETERMINISTIC = ["C2_naive", "C2_mit", "C3_naive", "C3_mit", "C4_naive", "C4_mit"]


def adv_results() -> List[Tuple[str, dict]]:
    """(configuration, result) for every W14d configuration on disk."""
    return [
        (c, _load(f"results/channel_audit/adversary/{c}.json"))
        for c in ADV_CONFIGS
        if (ROOT / f"results/channel_audit/adversary/{c}.json").exists()
    ]


def _adv_above(d: dict, who: str, key: str) -> bool:
    return d[who][key]["eps_emp"] > d["proved_eps"]


def channel_audit_adversary_table() -> str:
    """W14d: audited epsilon per channel, gradient-boosted / likelihood-ratio, same runs."""
    found = adv_results()
    head = " | ".join(c for c, _ in found)
    rows = [
        f"| channel | {head} | detected by both / GB only / LR only / neither |",
        "|---|" + "---:|" * len(found) + "---|",
        "| proved eps | " + " | ".join(f"{d['proved_eps']:.3f}" for _c, d in found) + " | |",
    ]
    for key in ADV_KEYS:
        cells = []
        both = gb_only = lr_only = neither = 0
        for _c, d in found:
            g = d["gradient_boosting"][key]["eps_emp"]
            lr = d["likelihood_ratio"][key]["eps_emp"]
            cells.append(f"{g:.2f} / {lr:.2f}")
            a, b = _adv_above(d, "gradient_boosting", key), _adv_above(d, "likelihood_ratio", key)
            both += a and b
            gb_only += a and not b
            lr_only += b and not a
            neither += not a and not b
        rows.append(
            f"| {key} | " + " | ".join(cells) + f" | {both} / {gb_only} / {lr_only} / {neither} |"
        )
    rows.append("")
    rows.append(
        f"**{len(found)} of {len(ADV_CONFIGS)} preregistered configurations. Each cell: audited "
        "epsilon by the gradient-boosted adversary / by the likelihood-ratio adversary, on the "
        "same regenerated runs. 'Detected' means above the proved epsilon.**"
    )
    if found:
        d0 = found[0][1]
        rows.append("")
        rows.append(
            f"*Ceiling {d0['gradient_boosting']['C1']['eps_ceiling']:.2f} at "
            f"{d0['gradient_boosting']['C1']['bounded_per_world']} bounded runs per world. "
            f"Generated from `results/channel_audit/adversary/*.json`; preregistration SHA-256 "
            f"{d0['preregistration_sha256'][:12]}...*"
        )
    return "\n".join(rows)


def eps_prediction_outcomes() -> Tuple[int, List[Tuple[str, str, str, bool]]]:
    """F1-F5 of docs/prereg/W14c_channel_audit_eps.md, read mechanically off the results."""
    found = eps_results()
    by = dict(found)
    n = len(found)

    def above(d, key):
        return d["channels"][key]["eps_emp"] > d["proved_eps"]

    f1 = sum(1 for _c, d in found if not above(d, "C1"))
    f2 = sum(1 for _c, d in found if above(d, "C2_naive") and above(d, "C4_naive"))
    series = [(dset, kind, "C2_naive") for dset, kind in EPS_SERIES] + [
        (dset, kind, "C3_naive") for dset, kind in EPS_SERIES if kind == "outlier"
    ]
    complete = [s for s in series if all((s[0], s[1], e) in by for e in EPS_SWEEP)]
    shrinking = 0
    for dset, kind, key in complete:
        gaps = [
            by[(dset, kind, e)]["channels"][key]["eps_emp"] - by[(dset, kind, e)]["proved_eps"]
            for e in EPS_SWEEP
        ]
        shrinking += all(b < a for a, b in zip(gaps, gaps[1:], strict=False))
    f4 = sum(1 for _c, d in found if above(d, "C8"))
    f5 = sum(_checker_tally(d)[1] for _c, d in found)
    return n, [
        ("F1", "C1 at or below proved eps in every configuration", f"{f1} of {n}", f1 == n),
        ("F2", "naive C2 and C4 above it in every configuration", f"{f2} of {n}", f2 == n),
        (
            "F3",
            "gap of the deterministic channels to proved eps strictly shrinks as eps grows",
            f"{shrinking} of {len(complete)} complete series (of {len(series)})",
            bool(complete) and shrinking == len(series),
        ),
        ("F4", "C8 above it in at least half", f"{f4} of {n}", 2 * f4 >= n and n > 0),
        ("F5", "checker misses no channel measured above it", f"{f5} missed", f5 == 0),
    ]


def channel_audit_eps_predictions() -> str:
    """F1-F5 of docs/prereg/W14c_channel_audit_eps.md, as a Markdown table."""
    n, outcomes = eps_prediction_outcomes()
    total = len(EPS_SERIES) * len(EPS_SWEEP)
    rows = ["| prediction | result | verdict |", "|---|---|---|"]
    for pid, text, result, held in outcomes:
        verdict = "**held**" if held else "**did not hold**"
        if n < total:
            verdict = "pending"
        rows.append(f"| {pid} {text} | {result} | {verdict} |")
    if n < total:
        rows.append("")
        rows.append(f"*Partial: {n} of {total} configurations; not a final verdict.*")
    return "\n".join(rows)


def adv_prediction_outcomes() -> Tuple[int, List[Tuple[str, str, str, Optional[bool]]]]:
    """G1-G5 of docs/prereg/W14d_second_adversary.md, read mechanically off the results.

    G5 is an open question with no direction predicted, so its verdict is None (reported).
    """
    found = adv_results()
    n = len(found)
    g1 = sum(1 for _c, d in found if not _adv_above(d, "likelihood_ratio", "C1"))
    g2_total = n * len(ADV_DETERMINISTIC)
    g2 = sum(
        _adv_above(d, "gradient_boosting", k) == _adv_above(d, "likelihood_ratio", k)
        for _c, d in found
        for k in ADV_DETERMINISTIC
    )
    gb_c8 = [(c, d) for c, d in found if _adv_above(d, "gradient_boosting", "C8")]
    g3 = sum(1 for _c, d in gb_c8 if _adv_above(d, "likelihood_ratio", "C8"))
    g4_same = g4_total = g4_float = 0
    g4_diff: List[str] = []
    for c, d in found:
        committed = ROOT / f"results/channel_audit/ext/{c}.json"
        if c == "w14" or not committed.exists():
            continue
        ref = _load(f"results/channel_audit/ext/{c}.json")["channels"]
        for key, r in ref.items():
            g4_total += 1
            regen = d["gradient_boosting"][key]["eps_emp"]
            if regen == r["eps_emp"]:
                g4_same += 1
            elif abs(regen - r["eps_emp"]) < 1e-9:  # last-bit floating-point difference
                g4_float += 1
            else:
                g4_diff.append(f"{c} {key}: committed {r['eps_emp']:.2f}, regenerated {regen:.2f}")
    c6 = sum(1 for _c, d in found if _adv_above(d, "likelihood_ratio", "C6"))
    c5_scope = [d for c, d in found if c.startswith(("bank", "diabetes"))]
    c5 = sum(1 for d in c5_scope if _adv_above(d, "likelihood_ratio", "C5"))
    c6_gb = sum(1 for _c, d in found if _adv_above(d, "gradient_boosting", "C6"))
    c5_gb = sum(1 for d in c5_scope if _adv_above(d, "gradient_boosting", "C5"))
    g4_text = (
        f"{g4_same} of {g4_total} channel values bit-identical; {g4_float} differ only below "
        f"1e-9 (floating-point rounding); {len(g4_diff)} materially different"
    )
    if g4_diff:
        g4_text += ": " + "; ".join(g4_diff)
    return n, [
        ("G1", "LR adversary does not detect C1", f"{g1} of {n}", g1 == n),
        (
            "G2",
            "the adversaries agree on C2-C4, naive and mitigated",
            f"{g2} of {g2_total}",
            g2 == g2_total,
        ),
        (
            "G3",
            "wherever GB detects C8, LR does too",
            f"{g3} of {len(gb_c8)}",
            g3 == len(gb_c8),
        ),
        (
            "G4",
            "regenerated GB results equal the committed W14b results",
            g4_text,
            not g4_diff and g4_float == 0,
        ),
        (
            "G5",
            "open: does LR detect C6 anywhere, or C5 on Bank or Diabetes?",
            f"C6: LR {c6} of {n}, GB {c6_gb} of {n}; C5 on Bank/Diabetes: LR {c5} of "
            f"{len(c5_scope)}, GB {c5_gb} of {len(c5_scope)}",
            None,
        ),
    ]


def channel_audit_adversary_predictions() -> str:
    """G1-G5 of docs/prereg/W14d_second_adversary.md, as a Markdown table."""
    n, outcomes = adv_prediction_outcomes()
    rows = ["| prediction | result | verdict |", "|---|---|---|"]
    for pid, text, result, held in outcomes:
        if n < len(ADV_CONFIGS):
            verdict = "pending"
        elif held is None:
            verdict = "reported (no direction predicted)"
        else:
            verdict = "**held**" if held else "**did not hold**"
        rows.append(f"| {pid} {text} | {result} | {verdict} |")
    if n < len(ADV_CONFIGS):
        rows.append("")
        rows.append(f"*Partial: {n} of {len(ADV_CONFIGS)} configurations; not a final verdict.*")
    return "\n".join(rows)


# W14e (docs/prereg/W14e_crc_real_releases.md): the DP releases of the NIST CRC archive.
CRC_RESULT = "results/crc/crc_channel_audit.json"


def _k_of_n(x: dict) -> str:
    return f"{x['k']} of {x['n']}"


def crc_predictions_table() -> str:
    """P1-P5 of the W14e preregistration, scored by the runner."""
    d = _load(CRC_RESULT)
    rows = ["| prediction | result | verdict |", "|---|---|---|"]
    for p in d["predictions"]:
        r = p["result"]
        if isinstance(r, dict) and "k" in r:
            res = _k_of_n(r)
        elif p["id"] == "P2":
            res = "; ".join(f"{x['library']}: {', '.join(x['algorithms'])}" for x in r) or "none"
        elif p["id"] == "P3":
            res = "; ".join(
                f"{a}: {v['disclose']:.2f} against chance {v['chance']:.2f}" for a, v in r.items()
            )
        else:
            res = str(r)
        verdict = "**held**" if p["held"] else "**did not hold**"
        rows.append(f"| {p['id']} {p['text']} | {res} | {verdict} |")
    return "\n".join(rows)


def crc_algorithm_table() -> str:
    """Per DP algorithm: exact row count, rare extremes reproduced, the chance control."""
    d = _load(CRC_RESULT)
    s = d["summary"]
    rows = [
        "| library / algorithm | DP releases | exact row count | reproduces a rare private extreme "
        "| chance control | at every epsilon, on some target |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, a in s["algorithms"].items():
        every = [t for t, v in a["by_target"].items() if v["any_release_discloses_at_every_eps"]]
        rows.append(
            f"| {name} | {a['releases']} | {_k_of_n(a['row_count_exact'])} | "
            f"{_k_of_n(a['discloses_rare_extreme'])} | {_k_of_n(a['chance_rare'])} | "
            f"{', '.join(every) or '-'} |"
        )
    r = s["roles"]
    rows.append("")
    rows.append(
        f"**All DP releases: exact row count {_k_of_n(r['dp']['row_count_exact'])}; a rare private "
        f"extreme reproduced in {_k_of_n(r['dp']['discloses_rare_extreme'])}; chance control "
        f"{_k_of_n(r['dp']['chance_rare'])}. Positive control (40% subsample): "
        f"{_k_of_n(r['positive_control']['discloses_rare_extreme'])}. Stated seeds: "
        f"{_k_of_n(s['seed']['states_seed'])}. Errors reading a release: {len(s['errors'])}.**"
    )
    rows.append("")
    rows.append(
        f"*'Rare': held by at most {d['rare_holders_max']} records of the private source. "
        f"Generated "
        f"from `{CRC_RESULT}`; preregistration SHA-256 {d['preregistration_sha256'][:12]}...*"
    )
    return "\n".join(rows)


def crc_value_set_table() -> str:
    """POST HOC (amendment A1): does each release's income column copy the private value set?"""
    d = _load(CRC_RESULT)
    vs = d["summary"]["value_sets_post_hoc"]
    rows = [
        "| release kind / library / algorithm | releases with income | copy the private income "
        "values | share only in other states (max) | private singleton incomes output (max) "
        "| epsilons that copy |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for name, cols in vs.items():
        e = cols.get("PINCP")
        if not e:
            continue
        eps = ", ".join(f"{x:g}" for x in e["epsilons_copying"]) or "-"
        rows.append(
            f"| {name} | {e['releases_with_column']} | {e['copies_private_value_set']} | "
            f"{e['max_share_only_in_other_states']:.3f} | {e['private_singletons_released_max']} "
            f"| {eps} |"
        )
    rows.append("")
    rows.append(
        "*POST HOC (amendment A1): defined after the first run, reported as exploratory. "
        "'Copy': at "
        "least 99.9% of the release's distinct incomes occur in its own private source and none "
        f"occurs only in another state's. Generated from `{CRC_RESULT}`.*"
    )
    return "\n".join(rows)


def crc_repro_table() -> str:
    """SmartNoise MST on the public CRC source: the default path against the public-range fix."""
    d = _load("results/crc/smartnoise_repro.json")
    rows = [
        "| arm | epsilon | income typed as | income categories = private value set "
        "| released incomes from the private set | private singleton incomes released "
        "| private maximum released |",
        "|---|---:|---|---|---:|---:|---|",
    ]
    for a in d["default_path"]:
        r = a["release_income"]
        rows.append(
            f"| default (types inferred) | {a['epsilon']:g} | "
            f"{a['transformer_per_column']['PINCP']} | "
            f"{'yes' if a['income_categories_equal_private_value_set'] else 'no'} "
            f"({a['income_categories']}) | {r['share_in_private_set']:.3f} | "
            f"{r['private_singletons_released']} of {r['private_singletons']} | "
            f"{'yes' if r['private_max_released'] else 'no'} |"
        )
    for a in d["public_range_fix"]:
        r = a["release_income"]
        rows.append(
            f"| fix: income continuous, public range | {a['epsilon']:g} | BinTransformer | - | "
            f"{r['share_in_private_set']:.3f} | "
            f"{r['private_singletons_released']} of {r['private_singletons']} | "
            f"{'yes' if r['private_max_released'] else 'no'} |"
        )
    rows.append("")
    rows.append(
        f"*smartnoise-synth {d['smartnoise_synth']}, mbi {d['mbi']}, pandas {d['pandas']}, "
        f"Python {d['python']}; columns {', '.join(d['columns'])}; income read as dtype "
        f"`{d['income_dtype_as_read']}`; seed {d['seed']}. Generated from "
        "`results/crc/smartnoise_repro.json` (runner `scripts/repro_smartnoise_category_leak.py`, "
        "run outside the project environment).*"
    )
    return "\n".join(rows)


def crc_repro_seeds_table() -> str:
    """The reproduction repeated over several seeds (outside the preregistration)."""
    d = _load("results/crc/smartnoise_repro_seeds.json")
    rows = [
        "| arm | epsilon | runs | private singleton incomes released (min-max) "
        "| private maximum released | released incomes from the private set (min share) "
        "| income categories = private value set |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, label in (
        ("default_path", "default (types inferred)"),
        ("public_range_fix", "fix: income continuous, public range"),
    ):
        for a in d[arm]:
            rs = [r["release_income"] for r in a["runs"]]
            n = len(rs)
            sing = [r["private_singletons_released"] for r in rs]
            total = rs[0]["private_singletons"]
            mx = sum(1 for r in rs if r["private_max_released"])
            share = min(r["share_in_private_set"] for r in rs)
            cats = [r.get("income_categories_equal_private_value_set") for r in a["runs"]]
            cat_cell = (
                f"{sum(1 for c in cats if c)} of {n}" if any(c is not None for c in cats) else "-"
            )
            rows.append(
                f"| {label} | {a['epsilon']:g} | {n} | {min(sing)}-{max(sing)} of {total} | "
                f"{mx} of {n} | {share:.3f} | {cat_cell} |"
            )
    rows.append("")
    rows.append(
        f"*Seeds {', '.join(str(s) for s in d['seeds'])}; "
        f"smartnoise-synth {d['smartnoise_synth']}, mbi {d['mbi']}. "
        "Generated from `results/crc/smartnoise_repro_seeds.json` (runner "
        "`scripts/repro_smartnoise_category_leak.py --seeds 5`, run outside the project "
        "environment and outside the preregistration).*"
    )
    return "\n".join(rows)


# G01: SynthProof's own domain channel (scripts/run_g01_domain_leak.py).
G01_RESULT = "results/domain_leak/g01_domain_leak.json"


def g01_domain_leak_table() -> str:
    """Per arm: what the profile released as the domain, how many private-only singleton values
    reached the released table, and, for a numeric income, how many endpoints of the profile's
    range equal a private extreme. One count per seed, in seed order; nothing is typed.

    The exact-match count is only defined for a categorical income: a numeric income is released
    as a continuous float, so the runner records it as null and the table says so."""
    d = _load(G01_RESULT)
    rows = [
        "| arm | domain_source | rows | income: private singletons | income: singletons in the "
        "released domain | income: private singletons in the release | income: range endpoints "
        "at a private extreme | region: private singleton in the released domain | region: in "
        "the release | domain charges | proved eps |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for arm, a in d["arms"].items():
        per = a["per_seed"]

        def total(col: str, key: str, none: str, per: list = per) -> str:
            vals = [r[col].get(key) for r in per]
            if any(v is None for v in vals):
                return none
            return " / ".join(str(v) for v in vals)

        eps = sorted({round(r["proved_eps"], 3) for r in per})
        # A table with no one-record region (the inferred-numeric arm drops the "N" rows, and
        # the one-record region may be among them) has nothing for the region columns to find.
        no_single = per[0]["region"]["private_singletons"] == 0
        region_domain = (
            "n/a (no singleton)" if no_single else total("region", "profile_singletons", "none")
        )
        region_released = (
            "n/a (no singleton)"
            if no_single
            else " / ".join(str(r["singleton_region_released"]) for r in per)
        )
        rows.append(
            f"| {arm} | `{a['domain_source']}` | {a.get('rows', d['rows'])} "
            f"| {per[0]['income']['private_singletons']} "
            f"| {total('income', 'profile_singletons', 'none (numeric)')} "
            f"| {total('income', 'released_private_singletons', 'not measurable (numeric)')} "
            f"| {total('income', 'range_endpoints_at_private_extreme', 'n/a (categorical)')} "
            f"| {region_domain} "
            f"| {region_released} "
            f"| {per[0]['domain_events']} "
            f"| {', '.join(f'{e:.3f}' for e in eps)} |"
        )
    rows.append("")
    rows.append(
        f'*{d["rows"]} rows ({d["text_code_rows"]} with the text code "N"; the '
        "inferred-numeric arm drops those rows), mechanism "
        f"`{d['mechanism']}`, target eps {d['target_eps']:g}, delta {d['delta']:g}, "
        f"{d['release_rows']} released rows; counts are per seed, seeds "
        f"{' / '.join(str(s) for s in d['seeds'])}. "
        f"Generated from `{G01_RESULT}` (runner `python -m scripts.run_g01_domain_leak`). "
        "A count of 0 is not detected by this measurement, not a guarantee. A numeric income "
        "is released as a continuous float, so an exact match against private integers is not "
        "a measurement there; its channel is the range endpoints column.*"
    )
    return "\n".join(rows)


BLOCKS: List[Tuple[str, str, Callable[[], str]]] = [
    ("results/ADVERSARY_COMPARISON.md", "adversary-table", adversary_table),
    ("results/SELECTION_ABLATION.md", "selection-table-adult", selection_table_adult),
    ("results/SELECTION_ABLATION.md", "selection-table-acs", selection_table_acs),
    ("results/SELECTION_ABLATION.md", "selection-floor-table", selection_floor_table),
    ("results/AUDITOR_COMPARISON.md", "auditor-table", auditor_table),
    ("results/GDP_AUDIT.md", "gdp-w9-table", gdp_w9_table),
    ("results/REAL_RELEASE_STUDY.md", "real-release-coverage", real_release_coverage_table),
    ("results/REAL_RELEASE_STUDY.md", "real-release-audit", real_release_audit_table),
    ("results/H1_RESULTS.md", "h1-trend-table", h1_trend_table),
    ("results/H1_RESULTS.md", "h1-ratio-table", h1_ratio_table),
    ("results/H1_CONFIRMATORY.md", "h1-confirmatory-table", h1_confirmatory_table),
    ("results/LIRA_H2_W10.md", "lira-w10-table", lira_w10_table),
    ("results/CHANNEL_AUDIT.md", "channel-audit-table", channel_audit_table),
    ("results/CHANNEL_AUDIT.md", "channel-audit-predictions", channel_audit_predictions),
    ("results/CHANNEL_AUDIT.md", "channel-audit-ext-table", channel_audit_ext_table),
    (
        "results/CHANNEL_AUDIT.md",
        "channel-audit-ext-predictions",
        channel_audit_ext_predictions,
    ),
    ("results/CHANNEL_AUDIT.md", "channel-audit-eps-table", channel_audit_eps_table),
    ("results/CHANNEL_AUDIT.md", "channel-audit-eps-predictions", channel_audit_eps_predictions),
    ("results/CHANNEL_AUDIT.md", "channel-audit-adversary-table", channel_audit_adversary_table),
    (
        "results/CHANNEL_AUDIT.md",
        "channel-audit-adversary-predictions",
        channel_audit_adversary_predictions,
    ),
    ("results/CRC_CHANNEL_AUDIT.md", "crc-predictions", crc_predictions_table),
    ("results/CRC_CHANNEL_AUDIT.md", "crc-algorithms", crc_algorithm_table),
    ("results/CRC_CHANNEL_AUDIT.md", "crc-value-sets", crc_value_set_table),
    ("results/CRC_CHANNEL_AUDIT.md", "crc-repro", crc_repro_table),
    ("results/CRC_CHANNEL_AUDIT.md", "crc-repro-seeds", crc_repro_seeds_table),
    ("results/LIRA_H2_W10.md", "h2-w10-table", h2_w10_table),
    ("results/DOMAIN_LEAK.md", "g01_domain_leak", g01_domain_leak_table),
    (
        "research/imputation_audit/RESULTS.md",
        "imputation-arms-table",
        imputation_arms_table,
    ),
    (
        "research/imputation_audit/RESULTS.md",
        "imputation-conditions-table",
        imputation_conditions_table,
    ),
    (
        "research/imputation_audit/PAPER_SECTION.md",
        "imputation-paper-table",
        imputation_paper_table,
    ),
]


def _block_re(name: str) -> re.Pattern:
    n = re.escape(name)
    return re.compile(rf"(<!-- BEGIN GENERATED: {n} -->)(.*?)(<!-- END GENERATED: {n} -->)", re.S)


def build(check_only: bool) -> List[str]:
    stale: List[str] = []
    by_doc: Dict[str, List[Tuple[str, Callable[[], str]]]] = {}
    for doc, name, gen in BLOCKS:
        by_doc.setdefault(doc, []).append((name, gen))
    for doc, blocks in by_doc.items():
        path = ROOT / doc
        raw = path.read_text(encoding="utf-8")
        nl = "\r\n" if "\r\n" in raw else "\n"
        text = raw.replace("\r\n", "\n")
        for name, gen in blocks:
            pat = _block_re(name)
            if not pat.search(text):
                raise SystemExit(f"{doc}: no '{name}' generated block markers")
            body = "\n" + gen() + "\n"
            new = pat.sub(lambda m, b=body: m.group(1) + b + m.group(3), text)
            if new != text:
                stale.append(f"{doc}:{name}")
                text = new
        if not check_only:
            path.write_text(text.replace("\n", nl), encoding="utf-8", newline="")
    return stale


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    stale = build(check_only=args.check)
    if args.check and stale:
        print("Out of date (run `python -m scripts.build_results_docs`):", *stale, sep="\n  ")
        sys.exit(1)
    print("rebuilt:" if not args.check else "up to date", *stale, sep="\n  ")


if __name__ == "__main__":
    main()
