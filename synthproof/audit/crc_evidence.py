"""The W14e result (results/CRC_CHANNEL_AUDIT.md), shaped for the console: read, never typed in.

Every figure is copied from `results/crc/crc_channel_audit.json` (the preregistered measurement
of the NIST CRC archive's DP releases) and `results/crc/smartnoise_repro.json` (the reproduction
on smartnoise-synth's default path), plus, when it is present, the five-seed repeat of that
reproduction in `results/crc/smartnoise_repro_seeds.json`. The income value-set figures are
POST HOC (amendment A1) and are labelled so in the response; nothing here is about the
visitor's data.
"""

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

CRC_RESULTS = Path(__file__).resolve().parents[2] / "results" / "crc"
AUDIT = "crc_channel_audit.json"
REPRO = "smartnoise_repro.json"
SEEDS = "smartnoise_repro_seeds.json"  # optional: its absence or a bad shape never hides the rest

log = logging.getLogger(__name__)


def _kn(x: Dict[str, Any]) -> Dict[str, int]:
    return {"k": int(x["k"]), "n": int(x["n"])}


def _arm(a: Dict[str, Any]) -> Dict[str, Any]:
    r = a["release_income"]
    return {
        "epsilon": float(a["epsilon"]),
        "singletons_released": int(r["private_singletons_released"]),
        "singletons": int(r["private_singletons"]),
        "max_released": bool(r["private_max_released"]),
    }


def _algorithm(a: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "library": str(a["library"]),
        "algorithm": str(a["algorithm"]),
        "releases": int(a["releases"]),
        "row_count_exact": _kn(a["row_count_exact"]),
        "rare_extreme": _kn(a["discloses_rare_extreme"]),
        "chance_rare": _kn(a["chance_rare"]),
    }


_SEED_ARMS = (("default", "default_path"), ("public_range_fix", "public_range_fix"))


def _seed_arms(rp_seeds: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Per arm and epsilon: the range of one-person incomes released over the seeded runs."""
    arms = []
    for arm, key in _SEED_ARMS:
        for a in rp_seeds[key]:
            incomes = [r["release_income"] for r in a["runs"]]
            released = [int(r["private_singletons_released"]) for r in incomes]
            singletons = {int(r["private_singletons"]) for r in incomes}
            if len(singletons) != 1:  # the same source table every run, so one fixed count
                raise ValueError(f"{SEEDS}: private_singletons differs across runs of {arm}")
            arms.append(
                {
                    "arm": arm,
                    "epsilon": float(a["epsilon"]),
                    "runs": len(incomes),
                    "singletons_released_min": min(released),
                    "singletons_released_max": max(released),
                    "singletons": singletons.pop(),
                    "max_released": {
                        "k": sum(bool(r["private_max_released"]) for r in incomes),
                        "n": len(incomes),
                    },
                }
            )
    return arms


def _repro_seeds(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The seeded reproduction, or (None, why) when its file is absent or cannot be read.

    The seeds file is optional and written after the preregistered files, so a partial or
    reshaped re-run of it must not take the audit and the single-run reproduction down with it:
    the error is returned (and logged) for the page to state, and its source is left out.
    """
    if not path.is_file():
        return None, None
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        seeds = {
            "library": f"smartnoise-synth {raw['smartnoise_synth']}",
            "seeds": len(raw["seeds"]),
            "arms": _seed_arms(raw),
            "source": f"results/crc/{SEEDS}",
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        why = f"results/crc/{SEEDS} could not be read ({type(e).__name__})"
        log.warning("%s: %s", why, e)
        return None, why
    return seeds, None


EPS_AUDIT = "smartnoise_eps_audit.json"
CROSS_LIBRARY = CRC_RESULTS.parent / "cross_library" / "cross_library_defaults.json"


def _optional(path: Path, build) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """(section, None), (None, None) when the file is absent, or (None, why) when unreadable."""
    if not path.is_file():
        return None, None
    try:
        return build(json.loads(path.read_text(encoding="utf-8"))), None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        why = f"{path.parent.name}/{path.name} could not be read ({type(e).__name__})"
        log.warning("%s: %s", why, e)
        return None, why


def _membership(d: Dict[str, Any]) -> Dict[str, Any]:
    """W14f (docs/prereg/W14f_smartnoise_eps_audit.md): does a one-person income appear in the
    release when its row is in the table, and when it is not."""
    arms = []
    for a in d["arms"]:
        bound = a.get("structural_delta_bound")
        arms.append(
            {
                "arm": "public_range_fix" if a["arm"] == "fix" else "default",
                "stated_epsilon": float(a["stated_epsilon"]),
                "appears_in": {"k": int(a["x_in"]), "n": int(a["n_in"])},
                "appears_out": {"k": int(a["x_out"]), "n": int(a["n_out"])},
                "eps_lower_bound": float(a["eps_lb"]),
                "eps_ceiling": float(a["eps_lb_ceiling"]),
                "delta_needed": None if bound is None else float(bound),
            }
        )
    return {
        "library": f"smartnoise-synth {d['smartnoise_synth']}",
        "rows": int(d["rows_in_table"]),
        "targets": len(d["targets"]),
        "arms": arms,
        "predictions": [{"id": k, "outcome": str(v)} for k, v in d["predictions"].items()],
        "source": f"results/crc/{EPS_AUDIT}",
    }


def _cross_library(d: Dict[str, Any]) -> Dict[str, Any]:
    """W14g (docs/prereg/W14g_cross_library_defaults.md): each library's default path on a
    table with planted one-person values, with a decoy control from a second table."""
    h = d["headline"]
    return {
        "cells_ran": int(h["cells_that_ran"]),
        "cells_copying": int(h["cells_copying"]),
        "cells_mixed": int(h["cells_mixed"]),
        "cells_did_not_run": int(h["cells_did_not_run"]),
        "decoy_hits": int(h["control_other_table_hits"]),
        "cells": [
            {
                "library": f"{c['library']} {c['version']}",
                "algorithm": str(c["cell"]),
                "classification": str(c["classification"]),
                "releases_ran": int(c["default_releases_ran"]),
                "releases_with_planted_value": int(c["releases_with_own_planted_value"]),
                "decoy_hits": int(c["control_other_table_hits"]),
            }
            for c in d["cells"]
        ],
        "predictions": [{"id": k, "outcome": str(v)} for k, v in d["predictions"].items()],
        "source": "results/cross_library/cross_library_defaults.json",
    }


def crc_evidence(results_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """The console's summary of W14e, or None when the result files are not present."""
    root = CRC_RESULTS if results_dir is None else Path(results_dir)
    audit_path, repro_path = root / AUDIT, root / REPRO
    if not audit_path.is_file() or not repro_path.is_file():
        return None
    d = json.loads(audit_path.read_text(encoding="utf-8"))
    rp = json.loads(repro_path.read_text(encoding="utf-8"))
    s = d["summary"]
    dp = s["roles"]["dp"]
    copying = []
    for name, cols in s["value_sets_post_hoc"].items():
        e = cols.get("PINCP")
        if not name.startswith("dp: ") or not e or not e["copies_private_value_set"]:
            continue
        copying.append(
            {
                "algorithm": name[4:],
                "copying": int(e["copies_private_value_set"]),
                "with_income": int(e["releases_with_column"]),
                "epsilons": [float(x) for x in e["epsilons_copying"]],
                "singletons_max": int(e["private_singletons_released_max"]),
            }
        )
    sources = [f"results/crc/{AUDIT}", f"results/crc/{REPRO}"]
    repro_seeds, repro_seeds_error = _repro_seeds(root / SEEDS)
    if repro_seeds is not None:
        sources.append(repro_seeds["source"])
    membership, membership_error = _optional(root / EPS_AUDIT, _membership)
    cross_path = CROSS_LIBRARY if results_dir is None else root / "cross_library_defaults.json"
    cross, cross_error = _optional(cross_path, _cross_library)
    for section in (membership, cross):
        if section is not None:
            sources.append(section["source"])
    return {
        "dp_releases": int(dp["releases"]),
        "libraries": len(s["libraries"]),
        "algorithms": len(s["algorithms"]),
        "row_count_exact": _kn(dp["row_count_exact"]),
        "seed_stated": _kn(s["seed"]["states_seed"]),
        "chance_rare": _kn(dp["chance_rare"]),
        "predictions": [
            {"id": p["id"], "text": p["text"], "held": bool(p["held"])} for p in d["predictions"]
        ],
        "income_copying_post_hoc": copying,
        "repro_library": f"smartnoise-synth {rp['smartnoise_synth']}",
        "repro_default": [_arm(a) for a in rp["default_path"]],
        "repro_fix": [_arm(a) for a in rp["public_range_fix"]],
        "sources": [*sources, "results/CRC_CHANNEL_AUDIT.md"],
        # Every DP algorithm in the archive, in the result file's order (the summary is DP-only).
        "per_algorithm": [_algorithm(a) for a in s["algorithms"].values()],
        "repro_seeds": repro_seeds,
        "repro_seeds_error": repro_seeds_error,
        # W14f and W14g, each optional: absent files leave the page as it was.
        "membership_test": membership,
        "membership_test_error": membership_error,
        "cross_library": cross,
        "cross_library_error": cross_error,
    }


@lru_cache(maxsize=1)
def cached_crc_evidence() -> Optional[Dict[str, Any]]:
    return crc_evidence()
