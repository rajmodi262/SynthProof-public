# Amendments to the W14e preregistration

The preregistration (`docs/prereg/W14e_crc_real_releases.md`) is frozen: the result file records
its SHA-256. Amendments are recorded here.

## A1 (2026-11-05, after the first run): a post-hoc measure of the released value set

**Why.** The preregistered C3 measure tests only the two extremes of a column. In the first run,
SmartNoise `aim` and `mst` reproduced private income extremes, against prediction P3. Reading the
releases to find out why (`results/crc/crc_channel_audit.json`, `releases[].reproduced`) showed
that their income values looked like the private table's exact set of values, not like samples
from the public range.

**What was added, after seeing results.** For the high-cardinality columns PINCP, POVPIP, WGTP and
PWGTP, each release now also records: the share of its distinct values that occur in its own
private source table; the share that occur only in the other two states' tables (a value the
release could not have learnt from its own input: the chance control for this measure); and how
many of the private table's **singleton** values (held by exactly one person) it outputs. A
release **copies the private value set** when at least 99.9% of its distinct values occur in its
own source and none occurs only in another state's.

**Status.** POST HOC. It was defined after the first run and is reported as exploratory, never as
a tested prediction. P1-P5 are scored exactly as preregistered. The detector's code is in
`scripts/run_crc_channel_audit.py` (`VALUE_SET_COLUMNS`, `COPY_SHARE`).
