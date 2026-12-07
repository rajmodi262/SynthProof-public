"""W14d: re-score the channel audit's per-run features with a second, differently built adversary.

Implements docs/prereg/W14d_second_adversary.md. The first adversary (`run_channel_audit.audit`)
is a gradient-boosted classifier. The second is a per-channel likelihood-ratio test: for each
feature of a channel, a one-dimensional Gaussian kernel density in each world, fitted on the first
half of the runs; a run's score is the sum of the per-feature log density ratios; the scored half
goes through the same held-out GDP bound (`mu_lower_bound_heldout`) and `eps_for_mu`.

Per-run features are regenerated with the W14 and W14b runners' own feature code (their
`keep_features` option), and both adversaries score the same runs.

    python -m scripts.run_second_adversary --config w14
    python -m scripts.run_second_adversary --all          # the 5 preregistered configurations
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.special import logsumexp

from synthproof.audit.gdp import eps_for_mu, max_provable_mu, mu_lower_bound_heldout

ROOT = Path(__file__).resolve().parents[1]
PREREG = ROOT / "docs" / "prereg" / "W14d_second_adversary.md"
OUT_DIR = ROOT / "results" / "channel_audit" / "adversary"
ALPHA, DELTA = 0.05, 1e-2

# name -> W14 or a W14b (dataset, mechanism, target kind)
CONFIGS = {
    "w14": None,
    "adult_independent_outlier": ("adult", "independent", "outlier"),
    "bank_pairwise_outlier": ("bank", "pairwise", "outlier"),
    "bank_pairwise_typical": ("bank", "pairwise", "typical"),
    "diabetes_pairwise_typical": ("diabetes", "pairwise", "typical"),
}
UTILITY = ("C5", "C6", "C7", "C8")


# ------------------------------------------------------------------ the likelihood-ratio adversary


def _bandwidth(pooled: np.ndarray) -> float:
    """Silverman's rule on the pooled fitting values, floored so a constant feature still works."""
    n = pooled.size
    sd = float(np.std(pooled))
    q75, q25 = np.percentile(pooled, [75, 25])
    spread = min(sd, (q75 - q25) / 1.34) if q75 > q25 else sd
    h = 0.9 * spread * n ** (-0.2) if spread > 0 else 0.0
    floor = 1e-6 * max(1.0, float(np.max(np.abs(pooled))))
    return max(h, floor)


def _log_kde(train: np.ndarray, x: np.ndarray, h: float) -> np.ndarray:
    z = (x[:, None] - train[None, :]) / h
    return (
        logsumexp(-0.5 * z * z, axis=1)
        - math.log(train.size)
        - math.log(h * math.sqrt(2 * math.pi))
    )


def lr_scores(fit_in: np.ndarray, fit_out: np.ndarray, test: np.ndarray) -> np.ndarray:
    """Sum over features of log f_in - log f_out, densities fitted per world on the fitting half."""
    score = np.zeros(test.shape[0])
    for j in range(test.shape[1]):
        h = _bandwidth(np.r_[fit_in[:, j], fit_out[:, j]])
        score += _log_kde(fit_in[:, j], test[:, j], h) - _log_kde(fit_out[:, j], test[:, j], h)
    return score


def lr_audit(x_in, x_out) -> dict:
    """The second adversary on one channel: same split, bound and output fields as `audit`."""
    x_in, x_out = np.asarray(x_in, float), np.asarray(x_out, float)
    if x_in.ndim == 1:
        x_in, x_out = x_in[:, None], x_out[:, None]
    x_in, x_out = np.nan_to_num(x_in, nan=-1.0), np.nan_to_num(x_out, nan=-1.0)
    half = len(x_in) // 2
    if np.allclose(np.vstack([x_in, x_out]), np.vstack([x_in, x_out])[0]):
        s_in, s_out = np.zeros(len(x_in) - half), np.zeros(len(x_out) - half)
    else:
        s_in = lr_scores(x_in[:half], x_out[:half], x_in[half:])
        s_out = lr_scores(x_in[:half], x_out[:half], x_out[half:])
    res = mu_lower_bound_heldout(s_in, s_out, alpha=ALPHA)
    ceiling = max_provable_mu(res.n_positive, res.n_negative, ALPHA)
    return {
        "mu_emp": res.mu_emp,
        "eps_emp": eps_for_mu(res.mu_emp, DELTA),
        "eps_ceiling": eps_for_mu(ceiling, DELTA),
        "bounded_per_world": res.n_positive,
        "fpr": res.fpr,
        "fnr": res.fnr,
    }


def lr_channels(features: dict) -> dict:
    """Every channel, and each utility score at three decimals, as the runners audit them."""
    out = {k: lr_audit(v["in"], v["out"]) for k, v in features.items()}
    for k in UTILITY:
        out[k + "_3dp"] = lr_audit(
            [r[1:] for r in features[k]["in"]], [r[1:] for r in features[k]["out"]]
        )
    return out


# ------------------------------------------------------------------ the five configurations


def regenerate(name: str, runs: int) -> dict:
    """The runner's own result at `runs` runs per world, with its per-run features."""
    if CONFIGS[name] is None:
        from scripts.run_channel_audit import run

        return run(runs, keep_features=True)
    from scripts.run_channel_audit_ext import PREREG as EXT_PREREG
    from scripts.run_channel_audit_ext import run_config

    sha = hashlib.sha256(EXT_PREREG.read_bytes()).hexdigest()
    return run_config(*CONFIGS[name], runs, sha, keep_features=True)


def _save_features(path: Path, features: dict) -> None:
    arrays = {f"{k}__{w}": np.asarray(v[w], dtype=float) for k, v in features.items() for w in v}
    np.savez_compressed(path, **arrays)


def run_one(name: str, runs: int) -> dict:
    base = regenerate(name, runs)
    features = base.pop("_features")
    _save_features(OUT_DIR / f"{name}_features.npz", features)
    return {
        "preregistration": "docs/prereg/W14d_second_adversary.md",
        "preregistration_sha256": hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        "config": name,
        "source_preregistration": base["preregistration"],
        "runs_per_world": runs,
        "target": base["target"],
        "proved_eps": base["proved_eps"],
        "gradient_boosting": base["channels"],
        "likelihood_ratio": lr_channels(features),
        "checker": base["checker"],
        "features_file": f"results/channel_audit/adversary/{name}_features.npz",
        "regeneration_elapsed_seconds": base["elapsed_seconds"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", choices=sorted(CONFIGS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--runs", type=int, default=1000)
    args = ap.parse_args()
    todo = list(CONFIGS) if args.all else [args.config]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name in todo:
        path = OUT_DIR / f"{name}.json"
        if path.exists():  # resumable: a finished configuration is never re-run
            print(f"skip {path.name}", flush=True)
            continue
        res = run_one(name, args.runs)
        path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        gb, lr = res["gradient_boosting"], res["likelihood_ratio"]
        print(f"wrote {path.name}: proved {res['proved_eps']:.3f}", flush=True)
        for k in gb:
            print(f"  {k:10s} GB {gb[k]['eps_emp']:6.2f}   LR {lr[k]['eps_emp']:6.2f}", flush=True)


if __name__ == "__main__":
    main()
