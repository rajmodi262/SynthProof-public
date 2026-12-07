"""Catch Alice: the membership game behind Door 1 of the console.

The visitor plays the membership adversary. A server-side fair coin decides whether Alice is in
the training table (world IN, 301 people) or not (world OUT, the same 300 people without her). A
differentially private release is built from that world, and the visitor guesses IN or OUT from
what the release publishes. With only the synthetic table, no strategy can do much better than a
coin: the DP bound below caps every attacker. Each extra channel a naive release publishes -- the
exact row count, data-derived bounds, the seed -- settles the question outright, at the same
proved epsilon (results/CHANNEL_AUDIT.md: "epsilon covers the table, not the release").

Design decisions, each one deliberate:

* THE RELEASE is exactly the pipeline of `scripts/run_channel_audit_ext.py::release`
  (Accountant, DPDomainProfiler with a declared schema, `MECHANISMS['pairwise']`, target epsilon
  1, delta 1e-2, 300 synthetic rows). It is restated here, not imported, because the package must
  not import from `scripts/`; `tests/test_alice.py` pins the two to identical output.
* THE DATA is the committed demo table `demo_datasets/05_quick_demo_demographics.csv`. Its demo
  preset is loaded by the API with `Schema.infer_nonprivate` (bounds read off the data), which
  would make the bounds channel open in every round. The game declares its schema instead, from
  public knowledge: the census age range used for UCI Adult (15-100), education coded 1-16,
  hours 0-100, and the category lists the generator script documents
  (scripts/generate_demo_datasets.py::generate_quick_demo).
* ALICE is the oldest person in the table; among the oldest, the one whose (workclass,
  high_income) combination is rarest in the table; then the first in sorted order. Everyone else
  of her age is left out of both worlds, so she is the ONLY person of her age. That is the worst
  case for the bounds channel, and it is exactly the case differential privacy promises to cover:
  the guarantee is for every record, including a unique outlier. Without this, the data-derived
  maximum would not single her out and the bounds round would not be the lesson it is meant to be.
* WORLD OUT is 300 people sampled with a fixed random_state from everyone younger than Alice;
  WORLD IN is WORLD OUT plus Alice. Under the DP threat model the adversary knows every record
  except Alice's, so knowing both candidate worlds is standard, not a cheat.
* A FRESH SEED for every challenge comes from the operating system (`secrets`), never from a
  counter, so a visitor cannot predict it. Whether it is published is the visitor's choice.

Nothing here is a typed-in result: every number the game shows is computed from a live release,
from the committed table, or from the committed channel audits.
"""

import hashlib
import json
import math
import secrets
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from synthproof.accounting.accountant import Accountant
from synthproof.accounting.differential import cross_check_spends
from synthproof.data.dataset import TabularDataset
from synthproof.data.profiler import DPDomainProfiler
from synthproof.data.schema import CATEGORICAL, NUMERICAL, ColumnSpec, Schema
from synthproof.frontier.experiment import MECHANISMS
from synthproof.frontier.sheet import mechanism_events_from_spends

ROOT = Path(__file__).resolve().parents[2]
DATA_NAME = "05_quick_demo_demographics.csv"
COLUMNS = ["age", "education_num", "hours_per_week", "workclass", "high_income"]

# The pipeline's constants, identical to scripts/run_channel_audit_ext.py.
MECHANISM = "pairwise"
EPS, DELTA = 1.0, 1e-2
N_OUT, SYNTH_ROWS = 300, 300
WORLD_SAMPLE_SEED = 7  # random_state that draws WORLD OUT; fixed so both worlds are public

# What a published release may carry besides its table, in the order an attacker would use them:
# the first one published decides the attack.
CHANNELS = ("seed", "row_count", "bounds")
SAMPLE_ROWS = 50

# "Looks like Alice": same workclass, same high_income, and an age within this many years of
# hers. Fixed here, in advance; the challenge response carries the definition in words.
LOOK_ALIKE_AGE_YEARS = 3.0

# The simulation runs at most this many releases per request, so it stays well under ~10 s on a
# laptop (a release takes ~40 ms here; tests/test_alice.py times a full table-only simulation).
# A table-only trial costs one release, a seed-replay trial two; row count and bounds cost none,
# because the published value is fixed by the world and needs no table to read it.
MAX_TRIALS = 200
MAX_RELEASES_PER_SIMULATION = 160

# The table-only attacker calibrates its threshold on this many shadow releases per world, with
# seeds from this base (see `table_threshold`).
SHADOW_RELEASES = 32
SHADOW_SEED_BASE = 9_000_000_000

SCHEMA = Schema(
    columns=[
        ColumnSpec("age", NUMERICAL, lower=15.0, upper=100.0),
        ColumnSpec("education_num", NUMERICAL, lower=1.0, upper=16.0),
        ColumnSpec("hours_per_week", NUMERICAL, lower=0.0, upper=100.0),
        ColumnSpec("workclass", CATEGORICAL, categories=["Private", "Public", "Self-Employed"]),
        ColumnSpec("high_income", CATEGORICAL, categories=["No", "Yes"]),
    ]
)


class ReplayRefused(ValueError):
    """Replay needs the seed, and the seed was not published."""


# --------------------------------------------------------------------------- data and worlds


def data_path() -> Path:
    for d in (ROOT / "demo_datasets", Path("demo_datasets")):
        if (d / DATA_NAME).is_file():
            return d / DATA_NAME
    raise FileNotFoundError(f"{DATA_NAME} not found under {ROOT / 'demo_datasets'}")


@dataclass(frozen=True)
class Worlds:
    alice: Dict[str, Any]
    out: pd.DataFrame  # the 300 others
    inn: pd.DataFrame  # the 300 others plus Alice (301)
    table_rows: int  # rows in the committed table the worlds are drawn from
    same_age_left_out: int  # other people of Alice's age, left out of both worlds


def _plain(v: Any) -> Any:
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.floating):
        return float(v)
    return v


@lru_cache(maxsize=1)
def worlds() -> Worlds:
    """Alice and the two candidate training tables. Deterministic: both are public."""
    df = pd.read_csv(data_path(), skipinitialspace=True)[COLUMNS].dropna().reset_index(drop=True)
    oldest = df[df["age"] == df["age"].max()]
    combo_freq = df.groupby(["workclass", "high_income"]).size()
    rank = oldest.apply(lambda r: combo_freq[(r["workclass"], r["high_income"])], axis=1)
    cand = oldest[rank == rank.min()].sort_values(COLUMNS, kind="stable")
    alice_row = cand.iloc[[0]]
    others = df[df["age"] < alice_row["age"].iloc[0]]
    out = others.sample(n=N_OUT, random_state=WORLD_SAMPLE_SEED).reset_index(drop=True)
    inn = pd.concat([out, alice_row]).reset_index(drop=True)
    return Worlds(
        alice={k: _plain(v) for k, v in alice_row.iloc[0].items()},
        out=out,
        inn=inn,
        table_rows=len(df),
        same_age_left_out=len(oldest) - 1,
    )


def world_table(world: str) -> pd.DataFrame:
    w = worlds()
    if world == "in":
        return w.inn
    if world == "out":
        return w.out
    raise ValueError(f"world must be 'in' or 'out', got {world!r}")


# --------------------------------------------------------------------------- the release


@dataclass
class Release:
    table: pd.DataFrame
    proved_eps: float
    accountant: Accountant


def release(df: pd.DataFrame, seed: int) -> Release:
    """scripts/run_channel_audit_ext.py::release, for the game's declared schema."""
    acc = Accountant(budget_eps=EPS * 1.05, budget_delta=DELTA)
    ds = TabularDataset(df.reset_index(drop=True), name="d", schema=SCHEMA)
    prof = DPDomainProfiler(accountant=acc, eps_budget=EPS * 0.02, schema_declared=True).profile(
        ds, seed=seed
    )
    gen = MECHANISMS[MECHANISM](seed=seed)
    gen.fit(ds, prof, acc, target_eps=EPS)
    table = gen.generate(num_samples=SYNTH_ROWS).reset_index(drop=True)
    return Release(table, float(acc.total(DELTA)), acc)


def table_sha256(table: pd.DataFrame) -> str:
    """SHA-256 of the table as published (CSV, no index, shortest round-trip floats)."""
    text = table.to_csv(index=False, lineterminator="\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fresh_seed() -> int:
    """A seed from the operating system, unguessable by the visitor."""
    return secrets.randbits(32)


def dp_bound(eps: float, delta: float) -> float:
    """The best accuracy ANY attacker can reach guessing IN or OUT at a fair prior.

    For a test with false-positive rate a and false-negative rate b, (eps, delta)-DP forces
    1 - b <= e^eps * a + delta and the symmetric inequality. With a fair coin, accuracy is
    (1 - a + 1 - b) / 2, and maximising it under both constraints gives
    (e^eps + delta) / (1 + e^eps).
    """
    return (math.exp(eps) + delta) / (1.0 + math.exp(eps))


# --------------------------------------------------------------------------- look-alikes


def look_alike_rule(alice: Mapping[str, Any]) -> str:
    return (
        f"same workclass ({alice['workclass']}), same high_income ({alice['high_income']}), and "
        f"age within {LOOK_ALIKE_AGE_YEARS:g} years of {alice['age']:g}"
    )


def look_alike_count(table: pd.DataFrame, alice: Mapping[str, Any]) -> int:
    age = pd.to_numeric(table["age"], errors="coerce")
    mask = (
        ((age - float(alice["age"])).abs() <= LOOK_ALIKE_AGE_YEARS)
        & (table["workclass"].astype(str) == str(alice["workclass"]))
        & (table["high_income"].astype(str) == str(alice["high_income"]))
    )
    return int(mask.sum())


@lru_cache(maxsize=1)
def table_threshold() -> float:
    """The table-only attacker's threshold: calibrated on shadow releases, never on the game's.

    The adversary knows both candidate worlds and the public pipeline, so it can run the pipeline
    itself (shadow releases) and learn how many look-alikes each world tends to produce. The rule
    guesses IN when the published table has more look-alikes than the midpoint of the two shadow
    means. The shadow seeds are fixed here and disjoint from the OS-drawn seeds of real
    challenges, so the threshold is a constant of the code, not fit to any game outcome.

    HISTORY, stated because the rule was changed after a result was seen: the first rule used the
    REAL look-alike counts (the midpoint of the counts without and with Alice). The pairwise
    synthesiser does not preserve that three-way cell -- its tables hold far fewer look-alikes
    than the real data -- so that rule answered OUT almost always: a coin with extra steps, not
    an attacker. Calibrating on shadow releases is the standard way an adversary sets such a
    threshold.
    """
    w = worlds()
    means = [
        float(
            np.mean(
                [
                    look_alike_count(release(df, SHADOW_SEED_BASE + k + off).table, w.alice)
                    for k in range(SHADOW_RELEASES)
                ]
            )
        )
        for df, off in ((w.inn, 0), (w.out, SHADOW_RELEASES))
    ]
    return (means[0] + means[1]) / 2


# --------------------------------------------------------------------------- challenges


def normalise_publish(publish: Sequence[str]) -> Tuple[str, ...]:
    unknown = sorted(set(publish) - set(CHANNELS))
    if unknown:
        raise ValueError(f"unknown channels {unknown}; choose from {list(CHANNELS)}")
    return tuple(c for c in ("row_count", "bounds", "seed") if c in set(publish))


def sheet_for(publish: Sequence[str], rel: Release, world_df: pd.DataFrame, seed: int) -> Dict:
    """The Privacy Data Sheet this release would carry (the fields the boundary checks read)."""
    pub = set(publish)
    sheet: Dict[str, Any] = {
        "mechanism": MECHANISM,
        "total_proved_eps": rel.proved_eps,
        "delta": DELTA,
        "mechanism_events": mechanism_events_from_spends(rel.accountant._spends),
        "accountant_agreement": cross_check_spends(rel.accountant._spends, DELTA).to_dict(),
        "contribution_bound": 1,
        "seed": seed if "seed" in pub else None,
        "domain_source": "inferred-nonprivate" if "bounds" in pub else "declared",
    }
    if "row_count" in pub:
        sheet["num_rows"] = len(world_df)
    return sheet


@dataclass
class Challenge:
    """One round of the game. `world` and, unless published, `seed` are the secret."""

    world: str
    seed: int
    publish: Tuple[str, ...]
    table: pd.DataFrame
    table_sha256: str
    proved_eps: float
    sheet: Dict[str, Any]
    created: float = field(default_factory=time.monotonic)
    # Replay is deterministic in (worlds, seed), so it is computed once per challenge: repeated
    # calls on one challenge used to rebuild two releases each time (security review, 2026-11-04).
    replayed: Optional[Dict[str, Any]] = None


def new_challenge(
    publish: Sequence[str], *, world: Optional[str] = None, seed: Optional[int] = None
) -> Challenge:
    """A fresh release from a world chosen by a fair coin (OS randomness) with a fresh seed."""
    pub = normalise_publish(publish)
    world = world if world is not None else ("in" if secrets.randbits(1) else "out")
    seed = seed if seed is not None else fresh_seed()
    df = world_table(world)
    rel = release(df, seed)
    return Challenge(
        world=world,
        seed=seed,
        publish=pub,
        table=rel.table,
        table_sha256=table_sha256(rel.table),
        proved_eps=rel.proved_eps,
        sheet=sheet_for(pub, rel, df, seed),
    )


def _records(table: pd.DataFrame) -> List[Dict[str, Any]]:
    return [{str(k): _plain(v) for k, v in row.items()} for row in table.to_dict(orient="records")]


def public_view(ch: Challenge) -> Dict[str, Any]:
    """What the visitor sees. The world is never in here; the seed only if published."""
    w = worlds()
    df = world_table(ch.world)
    age = pd.to_numeric(df["age"])
    published: Dict[str, Any] = {"row_count": None, "age_min": None, "age_max": None, "seed": None}
    if "row_count" in ch.publish:
        published["row_count"] = len(df)
    if "bounds" in ch.publish:
        published["age_min"] = float(age.min())
        published["age_max"] = float(age.max())
    if "seed" in ch.publish:
        published["seed"] = ch.seed
    return {
        "alice": dict(w.alice),
        "publish": list(ch.publish),
        "published": published,
        "synthetic_rows": len(ch.table),
        "sample_rows": _records(ch.table.head(SAMPLE_ROWS)),
        "look_alikes": look_alike_count(ch.table, w.alice),
        "look_alike_rule": look_alike_rule(w.alice),
        # Known to the adversary under the threat model: it knows every record but Alice's.
        "real_look_alikes_without_alice": look_alike_count(w.out, w.alice),
        "real_look_alikes_with_alice": look_alike_count(w.inn, w.alice),
        "rows_with_alice": len(w.inn),
        "rows_without_alice": len(w.out),
        "proved_eps": ch.proved_eps,
        "delta": DELTA,
        "dp_bound": dp_bound(ch.proved_eps, DELTA),
        "mechanism": MECHANISM,
    }


def replay(ch: Challenge) -> Dict[str, Any]:
    """Rebuilds the release from both candidate worlds with the published seed."""
    if "seed" not in ch.publish:
        raise ReplayRefused(
            "The seed was not published, so the release cannot be replayed: without it the "
            "noise is unknown and both worlds remain possible."
        )
    if ch.replayed is None:
        hashes = {
            world: table_sha256(release(world_table(world), ch.seed).table)
            for world in ("in", "out")
        }
        matches = [w for w, h in hashes.items() if h == ch.table_sha256]
        ch.replayed = {
            "seed": ch.seed,
            "published_sha256": ch.table_sha256,
            "in_sha256": hashes["in"],
            "out_sha256": hashes["out"],
            "match": matches[0] if len(matches) == 1 else "none",
        }
    return dict(ch.replayed)


def forget_table(ch: Challenge) -> None:
    """Drops the synthetic table once its view has been built; the store keeps only its hash.

    After `public_view`, nothing reads the table again (replay compares hashes, the verdict reads
    the world and the sheet), so keeping it held about 40 KB per open challenge, 1000 challenges
    deep (security review, 2026-11-04).
    """
    ch.table = ch.table.iloc[0:0]


def decisive_channel(publish: Sequence[str]) -> str:
    """The channel an attacker would use: the first published one that settles membership."""
    for ch in CHANNELS:
        if ch in publish:
            return ch
    return "table"


def _reason(decided_by: str, ch: Challenge) -> str:
    w = worlds()
    df = world_table(ch.world)
    alice_age = w.alice["age"]
    if decided_by == "seed":
        return (
            f"With the seed ({ch.seed}) anyone can rebuild the release from both candidate "
            f"tables; only the one {'with' if ch.world == 'in' else 'without'} Alice reproduces "
            "the published table, byte for byte."
        )
    if decided_by == "row_count":
        return (
            f"The release said the training data had {len(df)} people. With Alice it has "
            f"{len(w.inn)}, without her {len(w.out)}."
        )
    if decided_by == "bounds":
        hi = float(pd.to_numeric(df["age"]).max())
        return (
            f"The release said the oldest person was {hi:g}. Alice is {alice_age:g} and nobody "
            f"else is that old, so the maximum is {alice_age:g} exactly when she is in."
        )
    return (
        "Only the synthetic table was published, and it is covered by epsilon: no strategy can be "
        f"right more than {dp_bound(ch.proved_eps, DELTA):.0%} of the time on average, against 50% "
        "for a coin."
    )


def judge(ch: Challenge, guess: str) -> Dict[str, Any]:
    if guess not in ("in", "out"):
        raise ValueError("guess must be 'in' or 'out'")
    decided_by = decisive_channel(ch.publish)
    return {
        "guess": guess,
        "truth": ch.world,
        "correct": guess == ch.world,
        "decided_by": decided_by,
        "reason": _reason(decided_by, ch),
        "proved_eps": ch.proved_eps,
        "seed": ch.seed,
        "sheet": ch.sheet,
    }


# --------------------------------------------------------------------------- the robot


ATTACKERS = {
    "table": "Counts look-alikes in the synthetic table and guesses IN when there are more than "
    "{threshold:.2f}, the midpoint of what its own practice releases of each world produced.",
    "row_count": "Reads the published row count and guesses IN when it is {n_in}.",
    "bounds": "Reads the published maximum age and guesses IN when it equals Alice's age "
    "({age:g}).",
    "seed": "Rebuilds the release from the world with Alice using the published seed, and "
    "guesses IN when the rebuilt table is identical to the published one.",
}


def attack(decided_by: str, world: str, seed: int) -> str:
    """One stated attacker's guess against a fresh release of `world` built with `seed`.

    The row count and the maximum age are fixed by the world, so those two attacks read the value
    the release would publish without building a table they would not look at.
    """
    w = worlds()
    df = world_table(world)
    if decided_by == "row_count":
        return "in" if len(df) == len(w.inn) else "out"
    if decided_by == "bounds":
        return "in" if float(pd.to_numeric(df["age"]).max()) == w.alice["age"] else "out"
    published = release(df, seed).table
    if decided_by == "seed":
        rebuilt = release(w.inn, seed).table
        return "in" if table_sha256(rebuilt) == table_sha256(published) else "out"
    return "in" if look_alike_count(published, w.alice) > table_threshold() else "out"


def releases_per_trial(decided_by: str) -> int:
    return {"seed": 2, "table": 1}.get(decided_by, 0)


def wilson(wins: int, n: int, z: float = 1.959964) -> Tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = wins / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def simulate(
    publish: Sequence[str], trials: int, *, rng: Optional[np.random.Generator] = None
) -> Dict[str, Any]:
    """Win rate of the stated attacker over fresh releases, and the DP bound on ANY attacker."""
    pub = normalise_publish(publish)
    if not 1 <= trials <= MAX_TRIALS:
        raise ValueError(f"trials must be between 1 and {MAX_TRIALS}")
    decided_by = decisive_channel(pub)
    cost = releases_per_trial(decided_by)
    run = trials if cost == 0 else min(trials, MAX_RELEASES_PER_SIMULATION // cost)
    w = worlds()
    threshold = table_threshold()  # calibrated once per process, outside the timed trials
    t0 = time.perf_counter()
    wins = 0
    for _ in range(run):
        if rng is None:
            world, seed = ("in" if secrets.randbits(1) else "out"), fresh_seed()
        else:
            world, seed = ("in" if rng.integers(2) else "out"), int(rng.integers(2**32))
        wins += attack(decided_by, world, seed) == world
    lo, hi = wilson(wins, run)
    # The proved epsilon of this pipeline does not depend on the data or the seed (the noise is
    # calibrated to the target), so one release gives it for every trial.
    proved = release(w.out, 0).proved_eps
    return {
        "publish": list(pub),
        "decided_by": decided_by,
        "attacker": ATTACKERS[decided_by].format(
            threshold=threshold, n_in=len(w.inn), age=w.alice["age"]
        ),
        "trials_requested": trials,
        "trials": run,
        "wins": wins,
        "win_rate": wins / run,
        "ci95_low": lo,
        "ci95_high": hi,
        "proved_eps": proved,
        "delta": DELTA,
        "dp_bound": dp_bound(proved, DELTA),
        "elapsed_seconds": time.perf_counter() - t0,
        "cap_note": (
            None
            if run == trials
            else f"capped at {run} trials: each costs {cost} releases and one simulation runs at "
            f"most {MAX_RELEASES_PER_SIMULATION}"
        ),
    }


# --------------------------------------------------------------------------- the challenge store


class ChallengeStore:
    """Open challenges, in memory, bounded in number and in age. Thread-safe.

    The secret world lives here and nowhere else; a challenge is consumed by its guess.
    """

    def __init__(
        self,
        cap: int = 1000,
        ttl_seconds: float = 30 * 60,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.cap = cap
        self.ttl = ttl_seconds
        self.clock = clock
        self._items: "OrderedDict[str, Tuple[float, Challenge]]" = OrderedDict()
        self._lock = threading.Lock()

    def _expire(self, now: float) -> None:
        while self._items:
            key, (t, _) = next(iter(self._items.items()))
            if now - t < self.ttl:
                break
            del self._items[key]

    def put(self, ch: Challenge) -> str:
        key = secrets.token_urlsafe(16)
        with self._lock:
            now = self.clock()
            self._expire(now)
            self._items[key] = (now, ch)
            while len(self._items) > self.cap:
                self._items.popitem(last=False)
        return key

    def get(self, key: str) -> Optional[Challenge]:
        with self._lock:
            self._expire(self.clock())
            item = self._items.get(key)
            return item[1] if item else None

    def pop(self, key: str) -> Optional[Challenge]:
        with self._lock:
            self._expire(self.clock())
            item = self._items.pop(key, None)
            return item[1] if item else None

    def __len__(self) -> int:
        with self._lock:
            self._expire(self.clock())
            return len(self._items)


# --------------------------------------------------------------------------- committed evidence


def checker_record(evidence: Mapping[str, Any]) -> Dict[str, Any]:
    """The checker against the committed channel audits: missed leaks and over-flags per study.

    The same rule as scripts/build_results_docs.py::_checker_tally (pinned by a test): a channel
    measured above the proved epsilon that the checker reads as inside is a MISSED leak; one the
    checker reads as outside that was measured at or below it is an over-flag.
    """
    from synthproof.audit.channels import _AUDIT_KEYS

    studies: Dict[str, Dict[str, Any]] = {}
    proved: List[float] = []
    for src in evidence.get("sources", []):
        try:
            d = json.loads((ROOT / src).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        study = "W14b" if "/ext/" in src else "W14"
        s = studies.setdefault(study, {"configurations": 0, "missed": 0, "over_flags": 0})
        s["configurations"] += 1
        proved.append(float(d["proved_eps"]))
        for cid, (naive_key, mit_key) in _AUDIT_KEYS.items():
            for form, key in (("naive", naive_key), ("mitigated", mit_key)):
                if key is None:
                    continue
                above = d["channels"][key]["eps_emp"] > d["proved_eps"]
                outside = d["checker"][form][cid]["outside"]
                s["missed"] += bool(above and not outside)
                s["over_flags"] += bool(outside and not above)
    return {
        "studies": studies,
        "configurations": sum(s["configurations"] for s in studies.values()),
        "missed": sum(s["missed"] for s in studies.values()),
        "over_flags": sum(s["over_flags"] for s in studies.values()),
        "proved_eps_min": min(proved) if proved else None,
        "proved_eps_max": max(proved) if proved else None,
    }
