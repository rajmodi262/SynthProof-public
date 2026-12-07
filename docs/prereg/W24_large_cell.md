# W24 — One cell, 2,000 runs: the certified bound at large epsilon and the attack at low FPR

Written 21 Nov 2026 before any W24 run. Confirmatory for P1–P4 below.

## Why
W15's curves reach zero by epsilon = 3.5 and W22 cannot certify a false-positive rate below about
4%. Both are limits of 200 runs per cell (about 91 excluded runs bound U0 only to 0.06), not of the
leak. One cell with ten times the runs measures how far the bound and the attack go.

## Design
- Cell: smartnoise-synth 1.0.8 `mst`, default path, table `texas`, exactly as the W15 cell
  `sn_mst__texas` (same base table, same canary construction, same scoring, same stated
  epsilon = 1 and default delta), with code unchanged: `scripts/run_w24.py` only sets
  `run_w15.RUNS = 2000`, fresh seeds (canary seed 20262400 + run, fit seed 20262500 + run, so no
  W15 run is repeated), its own records file `results/w24/w24.jsonl`, and the cell time cap below.
- Inclusion probability one half, independently per run. Clopper–Pearson at alpha/2 = 0.025 per
  side, joint 95%, as W15 and W22 (`analyse_w15.cell_summary`, `analyse_w22.attack`).
- Time rules: 30-minute limit per fit, one attempt (W18 A6 rule); cell cap 12 hours of summed fit
  time (W15's 4 h cap would stop the cell near 1,800 runs at its median fit time); 5-crash stop.
  The cell is *tested* if at least 1,500 runs complete.
- Runs one job at a time on the laptop, after W23 has finished.

## Predictions (fixed now)
- P1. delta_LB(1) >= 0.9 on the categorical channel.
- P2. delta_LB(5) > 0 (W15's curves were zero from 3.5).
- P3. The attack "member iff the token appears" has a certified FPR upper bound <= 0.005 and a TPR
  95% lower bound >= 0.95.
- P4. No excluded canary appears (x0 = 0).

## Reported, not predicted
The largest epsilon with delta_LB > 0; the numeric channel; the time per fit.
