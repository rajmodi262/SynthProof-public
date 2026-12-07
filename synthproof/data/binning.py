"""Public binning grids, shared by the marginal encoders and the DP bounds estimator.

`bin_edges` reads only the two bounds it is given and the bin count. When those are public (a
declared range, or a DP-released one) the grid is public too, which is what lets a histogram
over it release noisy counts for EVERY bin, empty ones included, with no stability threshold.
"""

import numpy as np

# A non-negative public range reaching this far is treated as heavy-tailed (money, counts).
LOG_BIN_MIN_UPPER = 1000.0


def bin_edges(lo: float, hi: float, k: int) -> np.ndarray:
    """k bins over [lo, hi]: geometric for a wide non-negative range, uniform otherwise."""
    lo, hi = float(lo), float(hi)
    if lo >= 0.0 and hi >= LOG_BIN_MIN_UPPER:
        if lo == 0.0:
            # [0, 1) holds the exact zeros of a zero-inflated column; the rest is geometric.
            return np.concatenate([[0.0], np.geomspace(1.0, hi, k)])
        return np.geomspace(lo, hi, k + 1)
    return np.linspace(lo, hi, k + 1)
