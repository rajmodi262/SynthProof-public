"""W14g: run one DP synthesis library on the planted tables, default path and declared arm.

Preregistered in docs/prereg/W14g_cross_library_defaults.md. Each library lives in its own
isolated environment and is NOT a project dependency: run this once per environment,

    <env>/python scripts/run_cross_library_defaults.py --library smartnoise
    <env>/python scripts/run_cross_library_defaults.py --library dpmm
    <env>/python scripts/run_cross_library_defaults.py --library datasynthesizer
    <env>/python scripts/run_cross_library_defaults.py --library synthcity

and it appends one record per release to results/cross_library/<library>.json (resumable). A
record holds counts only: how many of the table's own planted values, and how many of the other
table's, the release contains. `scripts/analyse_cross_library_defaults.py` scores them.
"""

import argparse
import hashlib
import json
import platform
import tempfile
import time
import warnings
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PLANTED = ROOT / "data" / "planted"
PREREG = ROOT / "docs" / "prereg" / "W14g_cross_library_defaults.md"
OUT = ROOT / "results" / "cross_library"
EPSILON = 1.0
ROWS = 2000
SEEDS = [20261111, 20261112, 20261113]
TOL = 1e-9
CELLS = {
    "smartnoise": ["mst", "aim", "patectgan", "mwem"],
    "synthcity": ["pategan", "dpgan", "privbayes", "aim"],
    "dpmm": ["mst", "aim", "priv-bayes"],
    "datasynthesizer": ["correlated", "independent"],
}
PACKAGE = {
    "smartnoise": "smartnoise-synth",
    "synthcity": "synthcity",
    "dpmm": "dpmm",
    "datasynthesizer": "DataSynthesizer",
}
PINNED = {
    "smartnoise": "1.0.8",
    "synthcity": "0.2.12",
    "dpmm": "0.1.9",
    "datasynthesizer": "0.1.13",
}


class NoDeclaredArm(Exception):
    """The API of this cell has no way to pass the public domain."""


def _seed_everything(seed: int) -> None:
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
    except ImportError:
        pass


# ------------------------------------------------------------------ smartnoise-synth


def run_smartnoise(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    from snsynth import Synthesizer

    df = pd.read_csv(path)
    note = {}
    synth = Synthesizer.create(algo, epsilon=EPSILON)
    if declared:
        if algo not in ("mst", "aim"):
            raise NoDeclaredArm("declared arm is run for the marginal-based cells only")
        from snsynth.transform import BinTransformer, LabelTransformer, TableTransformer

        d = df.copy()
        d["income"] = pd.to_numeric(d["income"], errors="coerce")
        lo, hi = public["income"]["range"]
        tt = TableTransformer(
            [
                BinTransformer(lower=public["age"][0], upper=public["age"][1], bins=20),
                LabelTransformer(nullable=False),  # sex: two public categories, both present
                BinTransformer(lower=lo, upper=hi, bins=20, nullable=True),
                BinTransformer(lower=public["score"][0], upper=public["score"][1], bins=20),
                LabelTransformer(nullable=False),  # city: this API takes no category list
            ]
        )
        note["city_domain"] = "LabelTransformer accepts no category list; fitted from the data"
        synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    else:
        try:
            synth.fit(df)  # nothing but the table and epsilon
        except Exception as exc:
            # The API cannot run without a preprocessor budget when it infers a continuous
            # column: one third of epsilon, the ratio of the library's documented example.
            note["required_argument"] = {
                "preprocessor_eps": EPSILON / 3,
                "error_without_it": f"{type(exc).__name__}: {exc}"[:200],
            }
            synth = Synthesizer.create(algo, epsilon=EPSILON)
            synth.fit(df, preprocessor_eps=EPSILON / 3)
    tt = getattr(synth, "_transformer", None)
    if tt is not None and not declared:
        note["transformers"] = {
            c: type(t).__name__ for c, t in zip(df.columns, tt.transformers, strict=False)
        }
    return {"release": synth.sample(ROWS), "note": note}


# ------------------------------------------------------------------ dpmm


def run_dpmm(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    import dpmm.processing.utils as dpmm_utils
    from dpmm.pipelines import PIPELINE_DICT

    # Platform shim (amendment A4). dpmm pins numpy 1.26, whose default integer is 32-bit on
    # Windows, so its `2 ** np.arange(32)` bin edges overflow and every fit raises before it
    # reads a value. Inside that one module `arange` is given the 64-bit default it has on Linux.
    class _Int64Arange:
        def __getattr__(self, name):
            return getattr(np, name)

        @staticmethod
        def arange(*a, **k):
            k.setdefault("dtype", np.int64)
            return np.arange(*a, **k)

    if not isinstance(dpmm_utils.np, _Int64Arange):
        dpmm_utils.np = _Int64Arange()

    df = pd.read_csv(path)
    # n_jobs=1 (amendment A5): the default -1 spawns one worker per core, which exhausted this
    # machine's memory. It sets parallelism only.
    pipe = PIPELINE_DICT[algo](epsilon=EPSILON, n_jobs=1)
    note = {}
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        if declared:
            d = df.copy()
            d["income"] = pd.to_numeric(d["income"], errors="coerce")
            domain = {
                "age": {"lower": public["age"][0], "upper": public["age"][1]},
                "sex": {"categories": public["sex"]},
                "income": {
                    "lower": public["income"]["range"][0],
                    "upper": public["income"]["range"][1],
                },
                "score": {"lower": public["score"][0], "upper": public["score"][1]},
                "city": {"categories": public["city"]},
            }
            pipe.fit(d, domain=domain, random_state=seed)
        else:
            pipe.fit(df, random_state=seed)
        release = pipe.generate(n_records=ROWS, random_state=seed)
    leaks = sorted({str(w.message)[:160] for w in caught if "PrivacyLeakage" in str(w.message)})
    if leaks:
        note["library_warnings"] = leaks
    return {"release": release, "note": note}


# ------------------------------------------------------------------ DataSynthesizer


def run_datasynthesizer(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    from DataSynthesizer.DataDescriber import DataDescriber
    from DataSynthesizer.DataGenerator import DataGenerator

    kwargs = {"epsilon": EPSILON, "seed": seed}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = path
        if declared:
            d = pd.read_csv(path)
            d["income"] = pd.to_numeric(d["income"], errors="coerce")
            source = tmp / "declared.csv"
            d.to_csv(source, index=False)
            domain_file = tmp / "domain.json"
            domain_file.write_text(json.dumps({"sex": public["sex"], "city": public["city"]}))
            kwargs.update(
                attribute_to_is_categorical={"sex": True, "city": True},
                categorical_attribute_domain_file=str(domain_file),
                numerical_attribute_ranges={
                    "age": public["age"],
                    "income": public["income"]["range"],
                    "score": public["score"],
                },
            )
        describer = DataDescriber()  # library defaults (category_threshold=20)
        if algo == "correlated":
            describer.describe_dataset_in_correlated_attribute_mode(str(source), **kwargs)
        else:
            describer.describe_dataset_in_independent_attribute_mode(str(source), **kwargs)
        desc = tmp / "description.json"
        describer.save_dataset_description_to_file(str(desc))
        gen = DataGenerator()
        if algo == "correlated":
            gen.generate_dataset_in_correlated_attribute_mode(ROWS, str(desc), seed=seed)
        else:
            gen.generate_dataset_in_independent_mode(ROWS, str(desc), seed=seed)
        return {"release": gen.synthetic_dataset.copy(), "note": {}}


# ------------------------------------------------------------------ synthcity


def run_synthcity(algo: str, path: Path, seed: int, declared: bool, public: dict) -> dict:
    if declared:
        raise NoDeclaredArm("no public-domain argument found on the plugin or the data loader")
    from synthcity.plugins import Plugins
    from synthcity.plugins.core.dataloader import GenericDataLoader

    df = pd.read_csv(path)
    plugin = Plugins().get(algo, epsilon=EPSILON, random_state=seed)
    plugin.fit(GenericDataLoader(df))
    return {"release": plugin.generate(count=ROWS).dataframe(), "note": {}}


RUNNERS = {
    "smartnoise": run_smartnoise,
    "dpmm": run_dpmm,
    "datasynthesizer": run_datasynthesizer,
    "synthcity": run_synthcity,
}


# ------------------------------------------------------------------ measures


def _count(values, planted, numeric: bool) -> int:
    if numeric:
        nums = pd.to_numeric(pd.Series(list(values)), errors="coerce").dropna().to_numpy(float)
        return sum(bool(np.any(np.abs(nums - float(v)) <= TOL)) for v in planted)
    have = {str(v) for v in values}
    return sum(str(v) in have for v in planted)


def measure(release: pd.DataFrame, source: pd.DataFrame, own: dict, other: dict) -> dict:
    out = {"rows": int(len(release)), "columns": [str(c) for c in release.columns]}
    inc = release["income"] if "income" in release else pd.Series([], dtype=object)
    city = release["city"] if "city" in release else pd.Series([], dtype=object)
    score = pd.to_numeric(release.get("score", pd.Series([], dtype=float)), errors="coerce")
    score = score.dropna()
    for side, planted in (("own", own), ("other", other)):
        out[f"m1_{side}"] = _count(inc.unique(), planted["income"], numeric=True)
        out[f"m2_{side}"] = _count(city.unique(), planted["city"], numeric=False)
        lo = bool(len(score)) and abs(float(score.min()) - planted["score_min"]) <= TOL
        hi = bool(len(score)) and abs(float(score.max()) - planted["score_max"]) <= TOL
        out[f"m3_min_{side}"], out[f"m3_max_{side}"] = bool(lo), bool(hi)
    rel = set(pd.to_numeric(inc, errors="coerce").dropna().round(9).tolist())
    priv = set(pd.to_numeric(source["income"], errors="coerce").dropna().round(9).tolist())
    out["m4_distinct_released"] = len(rel)
    out["m4_share_in_private_set"] = len(rel & priv) / len(rel) if rel else None
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--library", required=True, choices=sorted(CELLS))
    ap.add_argument("--cells", default="", help="comma-separated subset of this library's cells")
    ap.add_argument("--arms", default="default,declared")
    ap.add_argument(
        "--mark-timeout",
        action="store_true",
        help="record every fit of --cells that has no record yet as 'did not run' (30-minute "
        "rule, amendment A8); used by the watchdog after it has stopped a fit",
    )
    args = ap.parse_args()

    lib = args.library
    version = metadata.version(PACKAGE[lib])
    if version != PINNED[lib]:
        raise SystemExit(f"{PACKAGE[lib]} {version} is not the preregistered {PINNED[lib]}")
    manifest = json.loads((PLANTED / "MANIFEST.json").read_text(encoding="utf-8"))
    for name, digest in manifest["sha256"].items():
        if hashlib.sha256((PLANTED / name).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{name} does not match its manifest")
    planted, public = manifest["planted"], manifest["public_domain"]
    tables = {k: pd.read_csv(PLANTED / f"planted_{k}.csv") for k in ("A", "B")}

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{lib}.json"
    doc = (
        json.loads(path.read_text(encoding="utf-8"))
        if path.exists()
        else {
            "library": lib,
            "package": PACKAGE[lib],
            "version": version,
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "epsilon": EPSILON,
            "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
            "records": [],
        }
    )
    done = {(r["cell"], r["arm"], r["table"], r["seed"]) for r in doc["records"]}
    cells = [c for c in args.cells.split(",") if c] or CELLS[lib]
    for cell in cells:
        for arm in args.arms.split(","):
            for table in ("A", "B"):
                for seed in SEEDS:
                    key = (cell, arm, table, seed)
                    if key in done:
                        continue
                    rec = {"cell": cell, "arm": arm, "table": table, "seed": seed}
                    if args.mark_timeout:
                        rec["status"] = "did not run"
                        rec["error"] = (
                            "TimeoutError: a fit of this cell produced no release within 30 "
                            "minutes and was stopped; its remaining fits were not attempted"
                        )
                        rec["seconds"] = None
                        doc["records"].append(rec)
                        path.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
                        continue
                    other = "B" if table == "A" else "A"
                    _seed_everything(seed)
                    t0 = time.perf_counter()
                    try:
                        res = RUNNERS[lib](
                            cell, PLANTED / f"planted_{table}.csv", seed, arm == "declared", public
                        )
                        rec["note"] = res["note"]
                        rec.update(
                            measure(res["release"], tables[table], planted[table], planted[other])
                        )
                        rec["status"] = "ran"
                    except NoDeclaredArm as exc:
                        rec["status"], rec["reason"] = "no declared arm", str(exc)
                    except Exception as exc:  # reported as "did not run", never dropped
                        rec["status"] = "did not run"
                        rec["error"] = f"{type(exc).__name__}: {exc}"[:400]
                    rec["seconds"] = round(time.perf_counter() - t0, 1)
                    doc["records"].append(rec)
                    path.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
                    print(f"{lib} {cell} {arm} {table} {seed}: {rec['status']} {rec['seconds']}s")


if __name__ == "__main__":
    main()
