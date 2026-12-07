# W29 amendments

## A1 (23 Nov 2026, 19:50, after the runs; corrects the analysis script, no prediction changes)
The prereg fixes W29 as "identical to W20 (... 100 runs per cell, scoring, clock rules)". W20 counts a
cell as tested at >= 90 completed runs of 100 (`analyse_w20.MIN_COMPLETED`). The first version of
`scripts/analyse_w29.py` (committed before any run) scored cells with `analyse_w15.analyse`, whose
rule is W15's (>= 150 of 200), so both cells printed "not tested". This was a coding error against the
prereg's own text, found on the first analysis run. The script now scores each cell with
`analyse_w20.cell`. D1, D2 and their thresholds are unchanged. The Texas cell stopped at 99 runs
under the preregistered four-hour limit (14,528 s of fit time).
