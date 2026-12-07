"""W19: release-only certification on three NIST archives not used before.
Preregistered in docs/prereg/W19_new_nist_archives.md (commit 0766338) before this script ran.
Reads files only; fits nothing.

    python scripts/run_w19.py  ->  results/crc/w19_new_archives.json
"""
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd
from scipy.stats import fisher_exact

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from plantedbench import release_bound as rb  # noqa: E402

X = ROOT / "data" / "crc_extra"
OUT = ROOT / "results" / "crc" / "w19_new_archives.json"
ALPHA = 0.05
PINNED = {
    "benchmark/crc_privacy_metric_benchmark_data.zip": "ee3071ab5324df47a3adc7c2b4f7fd55f4e04585b5997ab83097d05a5d007559",
    "redteam/NIST_Red-Team_PracticeProblem.zip": "4b0c88edcae76095d7318f6f2df9536704ef4e65cd712b9b55401a61355ed09b",
    "sbo/crc_sbo_data.zip": "3e5bcee5c6e01e665dff4b52bd30a88126511839c8cd3c56cdb222e80bd8de13",
}
B = "crc_privacy_metric_benchmark_data/"
S = "crc_sbo_data/"
ARCHIVES = {
    "benchmark": dict(
        zip="benchmark/crc_privacy_metric_benchmark_data.zip",
        source=B + "ground_truth_input_data_2019/national2019_demographic_focused.csv",
        withheld=B + "withheld_data_2018/national2018_demographic_focused.csv", dictionary=None,
        dp={f"smartnoise-synth/{a}/eps{e}": B + "deidentified_data_samples/non-ai_model_based_synthesis/" + p
            for a, e, p in [("aim", 1, "smartnoise_aim/aim_e_1_demographic.csv"),
                            ("aim", 10, "smartnoise_aim/aim_e_10_demographic.csv"),
                            ("mst", 1, "smartnoise_mst/mst_e_1_demographic_na2019.csv")]}),
    "redteam": dict(
        zip="redteam/NIST_Red-Team_PracticeProblem.zip", source="25_PracticeProblem/25_Demo_25f_OriginalData.csv",
        withheld=None, dictionary=None,
        dp={"smartnoise-synth/aim/eps1": "25_PracticeProblem/25_Demo_AIM_e1_25f_Deid.csv",
            "smartnoise-synth/mst/eps10": "25_PracticeProblem/25_Demo_MST_e10_25f_Deid.csv"}),
    "sbo": dict(
        zip="sbo/crc_sbo_data.zip", source=S + "SBODataExcerpts/sbo_target.csv",
        withheld=S + "SBODataExcerpts/sbo_withheld.csv", dictionary=S + "SBODataExcerpts/data_dictionary.json",
        dp={f"smartnoise-synth/{a}/eps{e}": S + f"deid/smartnoise_{a}/{a}_e_{e}.csv"
            for a in ("mst", "patectgan") for e in (1, 5, 10)}),
}


def public_pred(v):
    """Predicate for values a dictionary entry declares: a code list, or a range {min, max, step_size}
    (any value on the declared grid is public, so it cannot be a structural zero)."""
    if isinstance(v, dict) and {"min", "max"} <= set(v):
        lo, hi, step = float(v["min"]), float(v["max"]), float(v.get("step_size") or 0)

        def on_grid(x: str) -> bool:
            try:
                f = float(x)
            except ValueError:
                return False
            k = (f - lo) / step if step else 0.0
            return lo <= f <= hi and (not step or abs(k - round(k)) < 1e-6)
        return on_grid
    codes = {str(x) for x in v} if isinstance(v, (dict, list)) else set()
    return codes.__contains__


def default_delta(name: str, n: int) -> float:
    """smartnoise-synth 1.0.8 defaults, read from source (prereg)."""
    return 1 / (n * n ** 0.5) if "/patectgan/" in name else 1e-9


def column_stats(t: pd.Series, r: pd.Series, w, public: set) -> dict:
    """Per-column measures of the prereg. t source, r release, w withheld (or None)."""
    tv, rv = set(t), set(r)
    closed = rv <= (tv | public)  # decided from r and T only, before m
    vc = t.value_counts()
    single = set(vc[vc == 1].index) - public
    rec = dict(closed=bool(closed), S=len(single), m=len(rv & single))
    if w is not None:
        other = set(w) - tv - public
        rec.update(O=len(other), o=len(rv & other))
    return rec


def release_summary(cols: dict, has_withheld: bool) -> dict:
    sm, ss = sum(c["m"] for c in cols.values()), sum(c["S"] for c in cols.values())
    elig = {k: c for k, c in cols.items() if c["closed"] and c["S"] > 0}
    a = ALPHA / max(1, len(elig))
    bound = max((rb.markov_lb(c["m"], c["S"], a) for c in elig.values()), default=0.0)
    out = dict(sum_m=sm, sum_S=ss, closed_columns=len(elig), certified_delta=bound)
    if has_withheld:
        so, sO = sum(c["o"] for c in cols.values()), sum(c["O"] for c in cols.values())
        p = fisher_exact([[sm, ss - sm], [so, sO - so]], alternative="greater")[1] if sm > 0 else None
        out.update(sum_o=so, sum_O=sO, fisher_p=p)
    return out


def score(rel: dict) -> dict:
    # prereg: a release with no one-person value (sum_S = 0) is "not testable", never "did not hold"
    # (code aligned to the prereg text after the first run; see results note)
    sn = {k: v for k, v in rel.items() if ("/mst/" in k or "/aim/" in k) and v.get("sum_S", 1) > 0}
    r1 = "not testable" if not sn else ("held" if all(v["sum_m"] >= 1 for v in sn.values()) else "did not hold")
    tw = [v for v in rel.values() if "fisher_p" in v and v["fisher_p"] is not None]
    r2 = "not testable" if not tw else ("held" if all(v["fisher_p"] < ALPHA / 9 for v in tw) else "did not hold")
    arch = {}
    for k, v in rel.items():
        if v.get("closed_columns", 1) > 0:  # an archive with no closed column holding a one-person value is not testable
            arch.setdefault(k.split(":")[0], []).append(v["certified_delta"] > v["stated_delta_default"])
    r3 = "not testable" if not arch else ("held" if all(any(x) for x in arch.values()) else "did not hold")
    return dict(R1=r1, R1_testable=len(sn), R2=r2, R2_testable=len(tw), R3=r3,
                R3_by_archive={a: any(x) for a, x in arch.items()})


def main() -> None:
    for rel_path, sha in PINNED.items():
        if hashlib.sha256((X / rel_path).read_bytes()).hexdigest() != sha:
            raise SystemExit(f"{rel_path}: SHA-256 does not match the preregistered one")
    rel = {}
    for arch, spec in ARCHIVES.items():
        z = zipfile.ZipFile(X / spec["zip"])
        read = lambda p: pd.read_csv(io.BytesIO(z.read(p)), dtype=str, keep_default_na=False)  # noqa: E731
        t = read(spec["source"])
        w = read(spec["withheld"]) if spec["withheld"] else None
        pub = {}
        if spec["dictionary"]:
            for c, d in json.loads(z.read(spec["dictionary"])).items():
                pub[c] = public_pred(d.get("values") if isinstance(d, dict) else None)
        for name, path in spec["dp"].items():
            r = read(path)
            cols = {}
            for c in r.columns:
                if c not in t.columns:
                    continue
                wc = None if w is None or c not in w else w[c]
                seen = set(t[c]) | set(r[c]) | (set(wc) if wc is not None else set())
                pred = pub.get(c)
                cols[c] = column_stats(t[c], r[c], wc, {x for x in seen if pred(x)} if pred else set())
            s = release_summary(cols, w is not None)
            s.update(stated_delta_default=default_delta(name, len(t)), columns=cols)
            rel[f"{arch}:{name}"] = s
            print(f"{arch}:{name} done", flush=True)  # no outcomes
    OUT.write_text(json.dumps(dict(
        what="W19: release-only certification on three NIST archives not used before",
        prereg="docs/prereg/W19_new_nist_archives.md", alpha=ALPHA, predictions=score(rel),
        releases=rel), indent=1), encoding="utf-8")
    print(f"-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
