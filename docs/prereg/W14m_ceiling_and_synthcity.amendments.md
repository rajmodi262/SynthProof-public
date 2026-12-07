# W14m — amendments

## A1 (2026-11-14): a numerical fix to the scorer, decided after the runs and before any bound

Scoring the results failed with `OverflowError: int too large to convert to float`: the binomial
tail in `plantedbench` summed `comb(n, i) * p**i * (1-p)**(n-i)` directly, which overflows a float
at n = 2,000. The tail is now summed in log space (`plantedbench.audit.binomial_tail`). It agrees
with the scipy implementation in `synthproof/audit/steinke.py` to 1e-6 at 1,000 to 5,000 guesses
(tests added), and re-scoring W14l with it changes no bound by more than 4e-14 and no printed
digit. No data and no prediction changed.

## A2 (2026-11-14): machine conditions

The preregistration asked for nothing to run beside the fits. During the `ref_dphist` and the first
`sn_mst` fits, unit tests (under 10 seconds each) and an artifact build ran beside them. The synthcity
cell ran alone, as preregistered.

## E1 (2026-11-14, EXPLORATORY: decided after seeing the results)

M1 and M2 did not hold. Every guess lost in the two default smartnoise-synth cells was a shortfall
(fewer canaries appeared in a run than the fixed guess count), not a false positive: across the 200
runs, **0 of 8,129 excluded canaries appeared** (4,062 on the planted base, 4,067 on `ma2019`; a 95%
upper bound on the per-canary chance of an excluded canary appearing is 3/8,129, about 0.00037).

Re-scored after the fact with smaller guess counts, the same runs certify:

| Cell | k as preregistered | Result | k = 10 | k = 5 |
|---|---|---|---|---|
| `mst`, planted base (100 runs) | 20: 1,972/2,000, bound 3.94 | M1 did not hold | 1,000/1,000, 5.81 (ceiling) | 500/500, 5.11 (ceiling) |
| `mst`, `ma2019` (100 runs) | 10: 995/1,000, bound 4.55 | M2 did not hold | (as preregistered) | 500/500, 5.11 (ceiling) |

Choosing k after seeing how many canaries appeared is exactly what the fixed-k rule exists to
prevent, so these figures are **not** certified bounds. They say that the preregistered failures come
from the guess counts chosen, not from false positives, and they are reported as such.
