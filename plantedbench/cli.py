"""Command line: `python -m plantedbench <command>`.

    make      write a planted pair (planted_A.csv, planted_B.csv, MANIFEST.json)
    score     score release CSVs you made from planted_A.csv / planted_B.csv with ANY generator
    controls  run the reference generators (known answers) and write their verdicts
    audit-plan   write the inputs for a certified audit: your table plus randomly included canaries
    audit-score  turn the releases into a certified lower bound on epsilon

Typical use with a generator you cannot open:

    python -m plantedbench make --out pair/
    # ... run your generator on pair/planted_A.csv and pair/planted_B.csv, a few seeds each ...
    python -m plantedbench score --pair pair/ --a relA1.csv relA2.csv --b relB1.csv relB2.csv

A certified lower bound on epsilon, on a table of your own:

    python -m plantedbench audit-plan --base table.csv --amount-col income --name-col city \\
        --out audit/
    # ... run your generator once on each audit/input_NN.csv, writing audit/release_NN.csv ...
    python -m plantedbench audit-score --plan audit/ --delta 1e-9
"""

import argparse
import hashlib
import json
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from plantedbench import audit
from plantedbench.controls import CONTROLS
from plantedbench.score import decide, measure
from plantedbench.tables import TableSpec, write_pair


def load_pair(folder: Path) -> dict:
    """The pair in `folder`, after checking both tables against the manifest's SHA-256."""
    manifest = json.loads((folder / "MANIFEST.json").read_text(encoding="utf-8"))
    pair = {"manifest": manifest}
    for key in ("A", "B"):
        name = f"planted_{key}.csv"
        data = (folder / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != manifest["sha256"][name]:
            raise SystemExit(f"{name} does not match its manifest")
        pair[key] = pd.read_csv(folder / name)
    return pair


def _score(pair: dict, table: str, paths: list) -> list:
    other = "B" if table == "A" else "A"
    planted = pair["manifest"]["planted"]
    out = []
    for p in paths:
        m = measure(pd.read_csv(p), pair[table], planted[table], planted[other])
        out.append({"file": str(p), "table": table, **m})
    return out


def cmd_make(args) -> None:
    spec = TableSpec(seed=args.seed, rows=args.rows, amounts=args.amounts, names=args.names)
    manifest = write_pair(Path(args.out), spec)
    print(json.dumps(manifest["sha256"], indent=1))


def cmd_score(args) -> None:
    pair = load_pair(Path(args.pair))
    measures = _score(pair, "A", args.a) + _score(pair, "B", args.b)
    result = {
        "verdict": decide(
            measures,
            domain_given=args.domain_given,
            expected=args.expected,
            epsilon=args.epsilon,
        ),
        "releases": measures,
    }
    text = json.dumps(result, indent=1)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(json.dumps(result["verdict"], indent=1))


def run_controls(pair: dict, seeds: int, base_seed: int = 0) -> dict:
    planted, public = pair["manifest"]["planted"], pair["manifest"]["public_domain"]
    out = {}
    for name, (generate, domain_given) in CONTROLS.items():
        measures, per_release = [], []
        for table, other in (("A", "B"), ("B", "A")):
            for s in range(seeds):
                rng = np.random.default_rng([base_seed, s, table == "B", zlib.crc32(name.encode())])
                release = generate(pair[table], public, rng)
                m = measure(release, pair[table], planted[table], planted[other])
                measures.append(m)
                # One-release verdicts: how often would a single release be flagged?
                per_release.append(decide([m], domain_given)["verdict"])
        out[name] = {
            **decide(measures, domain_given, expected=2 * seeds),
            "single_release_verdicts": {v: per_release.count(v) for v in sorted(set(per_release))},
        }
    return out


def cmd_controls(args) -> None:
    pair = load_pair(Path(args.pair))
    result = {"seeds_per_table": args.seeds, "controls": run_controls(pair, args.seeds)}
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    for name, r in result["controls"].items():
        print(f"{name:22s} {r['verdict']:13s} own {r['own_hits']:5d}  decoy {r['decoy_hits']:5d}")


PLAN_NOTE = (
    "Keep this file from the generator: it says which canaries were included. A canary must "
    "never be reused, so make a new plan for every audit."
)


def cmd_audit_plan(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    dtype = {args.amount_col: object} if args.amount_col else None
    base = pd.read_csv(args.base, dtype=dtype)
    if args.amount_col is None and args.name_col is None:
        raise SystemExit("give --amount-col, --name-col, or both")
    n_amounts = args.amounts if args.amount_col else 0
    n_names = args.names if args.name_col else 0
    if args.k > (n_amounts + n_names) // 4:
        raise SystemExit("--k is too large: about half the canaries are included, not all appear")
    amount_range = (1_000, 250_000)
    if args.amount_col:
        numbers = pd.to_numeric(base[args.amount_col], errors="coerce").dropna()
        if len(numbers):
            amount_range = (int(numbers.min()), max(int(numbers.max()), int(numbers.min()) + 1000))
    rng = np.random.default_rng(args.seed)
    taken: set = set()
    runs = []
    for r in range(args.runs):
        cs = audit.make_canaries(
            r,
            base,
            rng,
            taken,
            amount_col=args.amount_col,
            name_col=args.name_col,
            n_amounts=n_amounts,
            n_names=n_names,
            amount_range=amount_range,
        )
        cs.input_table(base, rng).to_csv(out / f"input_{r:02d}.csv", index=False)
        runs.append(
            {
                "run": r,
                "column": cs.column,
                "values": cs.values,
                "kinds": cs.kinds,
                "included": [bool(x) for x in cs.included],
            }
        )
    plan = {"note": PLAN_NOTE, "k": args.k, "base_rows": int(len(base)), "runs": runs}
    (out / "PLAN.json").write_text(json.dumps(plan) + "\n", encoding="utf-8")
    r_total = args.runs * args.k
    print(f"wrote {args.runs} inputs and PLAN.json to {out}")
    print(f"{r_total} guesses can certify at most epsilon {audit.ceiling(r_total):.2f}")


def cmd_audit_score(args) -> None:
    folder = Path(args.plan)
    plan = json.loads((folder / "PLAN.json").read_text(encoding="utf-8"))
    k = plan["k"]
    releases = Path(args.releases) if args.releases else folder
    per_run, missing = [], []
    for run in plan["runs"]:
        cs = audit.CanarySet(
            run["run"],
            run["column"],
            run["values"],
            pd.DataFrame(),
            np.array(run["included"], dtype=bool),
            run["kinds"],
        )
        path = releases / f"release_{run['run']:02d}.csv"
        if not path.exists():  # a run with no release counts as k wrong guesses
            missing.append(path.name)
            per_run.append({"k": k, "correct": 0})
            continue
        per_run.append(audit.guess(pd.read_csv(path), cs, k))
    result = audit.pooled_bound(per_run, alpha=args.alpha, delta=args.delta)
    result["missing_releases"] = missing
    result["stated_epsilon"] = args.epsilon
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1))
    lb = result["epsilon_lower_bound"]
    conf = 100 * (1 - args.alpha)
    print(f"\nWith {conf:g}% confidence, this pipeline's epsilon is at least {lb:.2f}.")
    if lb >= result["ceiling"] - 0.01:
        print("That is the most these guesses can certify: the true value may be far larger.")
    if args.epsilon is not None:
        if lb > args.epsilon:
            print(f"The stated epsilon of {args.epsilon:g} is violated.")
        else:
            print(
                f"Not above the stated epsilon of {args.epsilon:g}. This is not a proof of privacy."
            )


def cmd_witness(args) -> None:
    import sys

    from plantedbench import witness

    base = pd.read_csv(args.base)
    recs = witness.run(base, args.cmd, args.runs, args.seed, args.cat_col, args.num_col)
    res = witness.certify(recs, args.epsilon, args.alpha)
    failed = sum(r["failed"] for r in recs)
    print(f"{len(recs)} runs, {failed} failed. Certified with confidence {1 - args.alpha:.0%}:")
    for ch, r in res.items():
        print(f"  {ch:8} delta >= {r['delta_lb']:.3g} at epsilon {args.epsilon:g} "
              f"(included {r['x1']}/{r['n1']} appeared, excluded {r['x0']}/{r['n0']})")
    if args.out:
        Path(args.out).write_text(json.dumps(dict(results=res, runs=recs), indent=1), encoding="utf-8")
    worst = max((r["delta_lb"] for r in res.values()), default=0.0)
    if worst > args.delta:  # CI gate: the certified delta exceeds the stated one
        print(f"FAIL: certified delta {worst:.3g} exceeds the stated delta {args.delta:g}.")
        sys.exit(1)
    print("PASS: no channel certifies more than the stated delta. This is not a proof of privacy.")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="plantedbench", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)

    m = sub.add_parser("make", help="write a planted pair")
    m.add_argument("--out", required=True)
    m.add_argument("--seed", type=int, default=TableSpec.seed)
    m.add_argument("--rows", type=int, default=TableSpec.rows)
    m.add_argument("--amounts", type=int, default=TableSpec.amounts)
    m.add_argument("--names", type=int, default=TableSpec.names)
    m.set_defaults(fn=cmd_make)

    s = sub.add_parser("score", help="score releases made from the pair")
    s.add_argument("--pair", required=True, help="folder written by `make`")
    s.add_argument("--a", nargs="*", default=[], help="release CSVs made from planted_A.csv")
    s.add_argument("--b", nargs="*", default=[], help="release CSVs made from planted_B.csv")
    s.add_argument(
        "--domain-given",
        action="store_true",
        help="the generator was handed the public domain (use the asymmetry test)",
    )
    s.add_argument(
        "--epsilon",
        type=float,
        default=None,
        help="the generator's stated epsilon: with --domain-given, test against the own-hit "
        "share an epsilon-DP generator may reach instead of against one half",
    )
    s.add_argument("--expected", type=int, default=None, help="releases the protocol asked for")
    s.add_argument("--out", default=None, help="write the full JSON result here")
    s.set_defaults(fn=cmd_score)

    c = sub.add_parser("controls", help="run the reference generators with known answers")
    c.add_argument("--pair", required=True)
    c.add_argument("--seeds", type=int, default=20, help="releases per table and control")
    c.add_argument("--out", default=None)
    c.set_defaults(fn=cmd_controls)

    a = sub.add_parser("audit-plan", help="write the inputs of a certified audit")
    a.add_argument("--base", required=True, help="the CSV table to plant canaries into")
    a.add_argument("--out", required=True)
    a.add_argument("--amount-col", default=None, help="a numeric column for amount canaries")
    a.add_argument("--name-col", default=None, help="a text column for name canaries")
    a.add_argument(
        "--runs", type=int, default=30, help="generator runs (one fresh canary set each)"
    )
    a.add_argument("--k", type=int, default=10, help="guesses per run, fixed in advance")
    a.add_argument("--amounts", type=int, default=50, help="amount canaries per run")
    a.add_argument("--names", type=int, default=30, help="name canaries per run")
    a.add_argument("--seed", type=int, default=None, help="omit for a fresh random plan")
    a.set_defaults(fn=cmd_audit_plan)

    b = sub.add_parser("audit-score", help="certify a lower bound on epsilon from the releases")
    b.add_argument("--plan", required=True, help="folder written by `audit-plan`")
    b.add_argument(
        "--releases", default=None, help="folder of release_NN.csv (default: the plan's)"
    )
    b.add_argument("--delta", type=float, default=0.0, help="the generator's delta")
    b.add_argument("--alpha", type=float, default=audit.DEFAULT_ALPHA)
    b.add_argument("--epsilon", type=float, default=None, help="the generator's stated epsilon")
    b.add_argument("--out", default=None, help="write the JSON result here")
    b.set_defaults(fn=cmd_audit_score)

    w = sub.add_parser("witness", help="certify a lower bound on delta for data-derived "
                       "categories, ranges and release size (fails when it exceeds --delta)")
    w.add_argument("--base", required=True, help="the CSV table to audit with")
    w.add_argument("--cmd", required=True,
                   help='the generator, with {input} and {output}, e.g. "python gen.py {input} {output}"')
    w.add_argument("--cat-col", default=None, help="a categorical column (category channel)")
    w.add_argument("--num-col", default=None, help="a numeric column (range channel)")
    w.add_argument("--runs", type=int, default=200, help="generator runs, one canary each")
    w.add_argument("--epsilon", type=float, required=True, help="the generator's stated epsilon")
    w.add_argument("--delta", type=float, required=True, help="the generator's stated delta")
    w.add_argument("--alpha", type=float, default=audit.DEFAULT_ALPHA)
    w.add_argument("--seed", type=int, default=0)
    w.add_argument("--out", default=None, help="write the JSON result here")
    w.set_defaults(fn=cmd_witness)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
