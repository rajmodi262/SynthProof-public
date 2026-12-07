"""W14f: a membership test against the smartnoise-synth default path.

Preregistered in docs/prereg/W14f_smartnoise_eps_audit.md, which fixes the targets, the statistic,
the run counts and the analysis; this file implements it and adds nothing.

For each target (a row whose income is held by one person) the IN table is the public CRC
Massachusetts source and the OUT table is the same table without that row. smartnoise-synth MST is
fitted on each, on its default path (no column types given), and the statistic is whether the
target's income value appears in the release.

Needs smartnoise-synth, which is NOT a project dependency: run it from a separate environment,
    <env>/python scripts/run_smartnoise_eps_audit.py            # every fit, resumable
    <env>/python scripts/run_smartnoise_eps_audit.py --pilot    # two fits, wall-clock only
    <env>/python scripts/run_smartnoise_eps_audit.py --analyse  # analysis of the fits on disk
Every fit is appended to results/crc/smartnoise_eps_audit.jsonl; the analysis is written to
results/crc/smartnoise_eps_audit.json once every cell is complete.
"""

import argparse
import hashlib
import io
import json
import math
import platform
import time
import zipfile
from importlib import metadata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14f_smartnoise_eps_audit.md"
ZIP_SHA = "c32803acee479d1b2682856e54b43b0aaecf186bcc2a22fbfc8d9aeb3c408d45"
SOURCE = "crc_data_and_metric_bundle_1.3/diverse_communities_data_excerpts/massachusetts/ma2019.csv"
COLUMNS = ["AGEP", "SEX", "PINCP", "POVPIP", "WGTP"]
LIBRARY_VERSION = "1.0.8"
TARGET_SEED = 20261111
N_TARGETS = 5
# (arm name, stated epsilon, preprocessor_eps, runs per target and world)
ARMS = [("default", 1.0, 0.3, 100), ("default", 10.0, 3.0, 100), ("fix", 1.0, 0.0, 40)]
WORLDS = ("in", "out")
DELTA = 1e-5
TOL = 1e-9


def _numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def choose_targets(df: pd.DataFrame) -> list[dict]:
    """The five target rows, by the preregistered rule."""
    inc = _numeric(df["PINCP"])
    counts = inc.dropna().value_counts()
    singles = sorted(float(v) for v in counts[counts == 1].index)
    top = float(inc.max())
    first = top if top in set(singles) else singles[-1]
    rest = [v for v in singles if v != first]
    picked = np.random.default_rng(TARGET_SEED).choice(rest, size=N_TARGETS - 1, replace=False)
    out = []
    for value in [first, *[float(v) for v in picked]]:
        rows = df.index[(inc - value).abs() <= TOL].tolist()
        if len(rows) != 1:
            raise SystemExit(f"target value {value} is not held by exactly one row")
        out.append({"value": value, "row": int(rows[0])})
    return out


def _seed(arm_index: int, target: int, world: int, i: int) -> int:
    return TARGET_SEED + arm_index * 1_000_000 + target * 100_000 + world * 50_000 + i


def _released(release: pd.DataFrame, value: float) -> bool:
    vals = _numeric(release["PINCP"]).dropna().to_numpy(dtype=float)
    return bool(np.any(np.abs(vals - value) <= TOL))


def fit_default(table: pd.DataFrame, eps: float, pre: float, value: float) -> dict:
    from snsynth import Synthesizer

    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(table, preprocessor_eps=pre)  # no column types: the library infers them
    tt = synth._transformer
    types = {c: type(t).__name__ for c, t in zip(table.columns, tt.transformers, strict=True)}
    cats = getattr(tt.transformers[list(table.columns).index("PINCP")], "categories", None)
    in_cats = None
    if isinstance(cats, list):
        nums = _numeric(pd.Series([c for c in cats if c is not None])).dropna().to_numpy(float)
        in_cats = bool(np.any(np.abs(nums - value) <= TOL))
    release = synth.sample(len(table))
    return {"T": _released(release, value), "value_in_categories": in_cats, "types": types}


def fit_fix(table: pd.DataFrame, eps: float, value: float) -> dict:
    """Income as a continuous column with its PUBLIC range (the reproduction's fix arm)."""
    from snsynth import Synthesizer
    from snsynth.transform import BinTransformer, LabelTransformer, TableTransformer

    d = table.copy()
    d["PINCP"] = _numeric(d["PINCP"])
    tt = TableTransformer(
        [
            BinTransformer(lower=0, upper=99, bins=20, nullable=False),  # AGEP, public range
            LabelTransformer(nullable=False),  # SEX
            BinTransformer(lower=-9000, upper=1341000, bins=20, nullable=True),  # PINCP, public
            LabelTransformer(nullable=False),  # POVPIP as in the reproduction
            BinTransformer(lower=0, upper=9999, bins=20, nullable=False),  # WGTP, public
        ]
    )
    synth = Synthesizer.create("mst", epsilon=eps)
    synth.fit(d, transformer=tt, preprocessor_eps=0.0)
    release = synth.sample(len(d))
    return {"T": _released(release, value), "value_in_categories": None, "types": None}


def plan(runs_scale: float = 1.0) -> list[tuple]:
    """Every fit, ordered so a partial run is balanced across cells."""
    cells = []
    most = max(r for *_, r in ARMS)
    for i in range(most):
        for a, (_name, _eps, _pre, runs) in enumerate(ARMS):
            wanted = int(runs * runs_scale) if a < 2 else runs  # only the main arms may halve
            if i >= wanted:
                continue
            for t in range(N_TARGETS):
                for w in range(len(WORLDS)):
                    cells.append((a, t, w, i))
    return cells


def _cp_lower(x: int, n: int, alpha: float) -> float:
    from scipy.stats import beta

    return 0.0 if x == 0 else float(beta.ppf(alpha, x, n - x + 1))


def _cp_upper(x: int, n: int, alpha: float) -> float:
    from scipy.stats import beta

    return 1.0 if x == n else float(beta.ppf(1 - alpha, x + 1, n - x))


def _score(cond) -> str:
    return "not testable" if cond is None else ("held" if cond else "did not hold")


def analyse(lines: list[dict], targets: list[dict], runs_scale: float) -> dict:
    arms_out = []
    for a, (name, eps, pre, runs) in enumerate(ARMS):
        want = int(runs * runs_scale) if a < 2 else runs
        rows = [r for r in lines if r["arm"] == a and not r.get("error")]
        failed = [r for r in lines if r["arm"] == a and r.get("error")]
        per_target = []
        for t in range(N_TARGETS):
            cell = {"target": t, "value": targets[t]["value"]}
            for w, world in enumerate(WORLDS):
                sel = [r for r in rows if r["target"] == t and r["world"] == w]
                cell[f"n_{world}"] = len(sel)
                cell[f"x_{world}"] = sum(1 for r in sel if r["T"])
            per_target.append(cell)
        n_in = sum(c["n_in"] for c in per_target)
        n_out = sum(c["n_out"] for c in per_target)
        x_in = sum(c["x_in"] for c in per_target)
        x_out = sum(c["x_out"] for c in per_target)
        p_in_lo = _cp_lower(x_in, n_in, 0.025)
        p_out_hi = _cp_upper(x_out, n_out, 0.025)
        eps_lb = max(0.0, math.log((p_in_lo - DELTA) / p_out_hi)) if p_in_lo > DELTA else 0.0
        ceiling = math.log((1 - DELTA) / _cp_upper(0, n_out, 0.025))
        outs = [r for r in rows if r["world"] == 1]
        absent = all(r["value_in_categories"] is False for r in outs) if name == "default" else None
        arms_out.append(
            {
                "arm": name,
                "stated_epsilon": eps,
                "preprocessor_eps": pre,
                "runs_per_cell_planned": want,
                "failed_fits": len(failed),
                "per_target": per_target,
                "n_in": n_in,
                "x_in": x_in,
                "n_out": n_out,
                "x_out": x_out,
                "rate_in": x_in / n_in if n_in else None,
                "rate_out": x_out / n_out if n_out else None,
                "p_in_lo": p_in_lo,
                "p_out_hi": p_out_hi,
                "delta_bound_at_stated_eps": p_in_lo - math.exp(eps) * p_out_hi,
                "eps_lb": eps_lb,
                "eps_lb_ceiling": ceiling,
                "delta_for_eps_lb": DELTA,
                "target_value_absent_from_categories_in_every_out_run": absent,
                "structural_delta_bound": p_in_lo if (absent and x_out == 0) else None,
            }
        )
    e1, e10, fix = arms_out
    p1 = (
        e1["x_out"] == 0
        and e10["x_out"] == 0
        and bool(e1["target_value_absent_from_categories_in_every_out_run"])
        and bool(e10["target_value_absent_from_categories_in_every_out_run"])
    )

    def p6(arm: dict):
        if arm["x_out"] != 0:
            return False
        if math.exp(arm["stated_epsilon"]) * arm["p_out_hi"] >= arm["p_in_lo"]:
            return None
        return arm["delta_bound_at_stated_eps"] > DELTA

    predictions = {
        "P1": _score(p1),
        "P2": _score(e1["rate_in"] >= 0.80),
        "P3": _score(e10["rate_in"] >= 0.60),
        "P4": _score(e1["rate_in"] > e10["rate_in"]),
        "P5": _score(e1["eps_lb"] > 1.0),
        "P6_eps1": _score(p6(e1) if p1 else None),
        "P6_eps10": _score(p6(e10) if p1 else None),
        "P7": _score(fix["eps_lb"] == 0.0),
    }
    return {"arms": arms_out, "predictions": predictions}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip", default="data/crc/crc_data_and_metric_bundle_1.3.zip")
    ap.add_argument("--pilot", action="store_true", help="two fits, wall-clock seconds only")
    ap.add_argument("--analyse", action="store_true", help="analyse the fits on disk and stop")
    ap.add_argument(
        "--halve",
        action="store_true",
        help="halve R for the main arms (only as the preregistered timing rule allows, and only "
        "after the change is written to the amendments file)",
    )
    ap.add_argument("--max-fits", type=int, default=0, help="stop after this many new fits")
    ap.add_argument(
        "--shard",
        default="",
        help="K/N: run only every N-th remaining cell, offset K, into its own file (several "
        "worker processes; each exits with code 3 once its share is complete)",
    )
    args = ap.parse_args()

    version = metadata.version("smartnoise-synth")
    if version != LIBRARY_VERSION:
        raise SystemExit(f"smartnoise-synth {version} is not the preregistered {LIBRARY_VERSION}")
    zp = Path(args.zip) if Path(args.zip).is_absolute() else ROOT / args.zip
    if hashlib.sha256(zp.read_bytes()).hexdigest() != ZIP_SHA:
        raise SystemExit("archive SHA-256 does not match the preregistration")
    df = pd.read_csv(io.BytesIO(zipfile.ZipFile(zp).read(SOURCE)))[COLUMNS]
    targets = choose_targets(df)
    scale = 0.5 if args.halve else 1.0

    if args.pilot:
        t0 = time.perf_counter()
        fit_default(df, 1.0, 0.3, targets[0]["value"])
        fit_default(df.drop(index=targets[0]["row"]).reset_index(drop=True), 1.0, 0.3, -1.0)
        per_fit = (time.perf_counter() - t0) / 2
        main_fits = sum(int(r * scale) for *_, r in ARMS[:2]) * N_TARGETS * 2
        print(
            json.dumps(
                {
                    "seconds_per_fit": per_fit,
                    "main_arm_fits": main_fits,
                    "projected_hours_main_arms": per_fit * main_fits / 3600,
                }
            )
        )
        return

    out_dir = ROOT / "results" / "crc"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Fits live in smartnoise_eps_audit.jsonl and, when the run is split over worker processes
    # (amendment A1), in one file per shard. A cell's seed is fixed by `_seed`, so which process
    # runs it changes nothing; a cell found twice keeps its first record.
    log = out_dir / "smartnoise_eps_audit.jsonl"
    lines, done = [], set()
    for part in [log, *sorted(out_dir.glob("smartnoise_eps_audit.shard*.jsonl"))]:
        text = part.read_text(encoding="utf-8") if part.exists() else ""
        for s in text.splitlines():
            if not s.strip():
                continue
            r = json.loads(s)
            key = (r["arm"], r["target"], r["world"], r["i"])
            if key not in done:
                done.add(key)
                lines.append(r)
    todo = [c for c in plan(scale) if c not in done]
    if args.shard:
        k, n = (int(x) for x in args.shard.split("/"))
        todo = [c for j, c in enumerate(plan(scale)) if j % n == k and c not in done]
        log = out_dir / f"smartnoise_eps_audit.shard{k}of{n}.jsonl"
        if not todo:
            raise SystemExit(3)  # this shard is complete: tells the worker loop to stop

    if not args.analyse:
        new = 0
        with log.open("a", encoding="utf-8") as fh:
            for a, t, w, i in todo:
                name, eps, pre, _runs = ARMS[a]
                table = df if w == 0 else df.drop(index=targets[t]["row"]).reset_index(drop=True)
                seed = _seed(a, t, w, i)
                np.random.seed(seed)
                rec = {"arm": a, "target": t, "world": w, "i": i, "seed": seed}
                t0 = time.perf_counter()
                try:
                    value = targets[t]["value"]
                    if name == "default":
                        rec.update(fit_default(table, eps, pre, value))
                    else:
                        rec.update(fit_fix(table, eps, value))
                except MemoryError:
                    raise  # the machine, not the fit: leave no record so the cell is run again
                except Exception as exc:  # recorded and reported, never dropped silently
                    rec["error"] = f"{type(exc).__name__}: {exc}"[:300]
                rec["seconds"] = round(time.perf_counter() - t0, 2)
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
                lines.append(rec)
                new += 1
                if new % 20 == 0:
                    print(f"{len(lines)} fits on disk, {len(todo) - new} to go", flush=True)
                if args.max_fits and new >= args.max_fits:
                    break
        done = {(r["arm"], r["target"], r["world"], r["i"]) for r in lines}
        if args.shard:
            return  # a shard never analyses; run --analyse once every shard has finished

    missing = [c for c in plan(scale) if c not in done]
    if missing:
        print(f"{len(missing)} fits still to run; the analysis runs once every cell is complete")
        return
    result = {
        "what": "W14f: membership test against the smartnoise-synth MST default path",
        "prereg": str(PREREG.relative_to(ROOT)).replace("\\", "/"),
        "prereg_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "archive_sha256": ZIP_SHA,
        "smartnoise_synth": version,
        "mbi": metadata.version("mbi"),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "python": platform.python_version(),
        "columns": COLUMNS,
        "rows_in_table": len(df),
        "targets": targets,
        "main_arm_runs_halved": bool(args.halve),
        "fits_on_disk": len(lines),
        **analyse(lines, targets, scale),
    }
    path = out_dir / "smartnoise_eps_audit.json"
    path.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"predictions": result["predictions"], "written": str(path)}, indent=1))


if __name__ == "__main__":
    main()
