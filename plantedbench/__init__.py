"""plantedbench: a black-box test for generators that copy private values into a release.

Give a generator two made-up tables that differ only in planted one-person values; whatever of
those values comes back in its output was read from the data, and the other table's planted
values are the built-in control. Needs numpy and pandas only.
"""

from plantedbench.score import decide, measure, score_release
from plantedbench.tables import TableSpec, build_pair, write_pair

__all__ = ["TableSpec", "build_pair", "write_pair", "measure", "decide", "score_release"]
__version__ = "0.1.0"
