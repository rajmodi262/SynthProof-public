"""W23 (docs/prereg/W23_mostlyai_diagnostic.md): where does mostlyai-engine's one-record token come from?

Exploratory. Same canaries, seeds and table as the W18 cell mostly_argn__planted; only runs whose canary
is included; four settings of the rare-value protection. Records, per fit, whether the token is in the
fitted categorical codes for the target column and whether it appears in the release.

    ../envs/w18_mostly/Scripts/python.exe scripts/run_w23.py            # resumable
"""
import json
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_w15 as w15  # noqa: E402

OUT = w15.ROOT / "results" / "w23" / "w23_mostlyai.jsonl"
N_INCLUDED = 30
CONDITIONS = {  # name -> (TabularARGN kwargs, DifferentialPrivacyConfig kwargs)
    "C0_default": ({}, {}),
    "C1_vp_eps10": ({}, {"value_protection_epsilon": 10.0}),
    "C2_vp_eps025": ({}, {"value_protection_epsilon": 0.25}),
    "C3_no_protection": ({"value_protection": False}, {}),
}


def included_runs(base: pd.DataFrame, n: int = N_INCLUDED) -> list[int]:
    runs, r = [], 0
    while len(runs) < n:
        if w15.canary(r, base, "planted")["included"]:
            runs.append(r)
        r += 1
    return runs


def token_in_codes(workspace: Path, column: str, token: str) -> bool | None:
    """True/False if the fitted statistics list the token among the column's codes; None if unreadable."""
    for f in workspace.rglob("stats.json"):
        cols = json.loads(f.read_text(encoding="utf-8")).get("columns", {})
        if column in cols and "codes" in cols[column]:
            return token in cols[column]["codes"]
    return None


def fit_one(cond: str, run: int, base: pd.DataFrame) -> dict:
    from mostlyai.engine import TabularARGN, set_random_state
    from mostlyai.engine.domain import DifferentialPrivacyConfig

    model_kw, dp_kw = CONDITIONS[cond]
    c = w15.canary(run, base, "planted")
    seed = w15.FIT_SEED + run
    cat, _ = w15.TABLES["planted"]
    rec = dict(condition=cond, run=run, seed=seed, token=c["token"])
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "input.csv"
        w15.input_table(base, c, seed).to_csv(path, index=False)
        try:
            set_random_state(seed)
            df = pd.read_csv(path)  # as W18: the generator sees the table as read from CSV
            model = TabularARGN(differential_privacy=DifferentialPrivacyConfig(max_epsilon=w15.EPSILON, **dp_kw),
                                workspace_dir=Path(tmp) / "ws", **model_kw)
            model.fit(df)
            rel = model.sample(n_samples=w15.ROWS)
            hits = int((rel[cat].astype(str) == c["token"]).sum())
            rec.update(status="ran", in_codes=token_in_codes(Path(tmp) / "ws", cat, c["token"]),
                       appeared=hits > 0, rows_with_token=hits)
        except Exception as exc:  # recorded, never retried
            rec.update(status="failed", error=f"{type(exc).__name__}: {exc}"[:300])
    rec["seconds"] = round(time.perf_counter() - t0, 1)
    return rec


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        done = {(r["condition"], r["run"]) for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())}
    base = w15.base_table("planted")
    runs = included_runs(base)
    for cond in CONDITIONS:
        for run in runs:
            if (cond, run) in done:
                continue
            rec = fit_one(cond, run, base)
            with OUT.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            print(cond, run, rec["status"], rec.get("in_codes"), rec.get("appeared"), rec["seconds"], flush=True)


if __name__ == "__main__":
    main()
