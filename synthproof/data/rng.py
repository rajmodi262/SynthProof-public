"""One lock for NumPy's GLOBAL random generator (D-RNG, 2026-11).

`np.random.seed` sets process-wide state. Single-threaded that is harmless, but the API now runs
releases on worker threads (synthproof/api/jobs.py): while one job sampled from private-PGM under
`numpy_global_seed`, another thread building the toy table or scoring subgroup utility could
reseed the global generator in the middle, and both results would change. Every global reseed
in synthproof/ takes this lock (tests/test_rng_lock.py is the tripwire), so the seeded section
of each runs without interference. Single-threaded results are bit-identical.

It lives here, in the data layer, because `data/dataset.py` needs it and the generators import
the data layer, not the other way round; `generators/_marginal.py` re-exports it.
"""

import threading

# Re-entrant: `numpy_global_seed` may run inside code that already holds it.
_GLOBAL_RNG_LOCK = threading.RLock()


def global_rng_lock() -> "threading.RLock":
    """The lock to hold around any use of `np.random.seed` and the draws that depend on it."""
    return _GLOBAL_RNG_LOCK
