# W18 — Ecosystem scan: which open-source DP tabular generators read their category list from the data?

Preregistered 18 Nov 2026, before any generator below was installed, read or run for W18.

## Why
W15 tests four libraries. A measurement paper needs the population: every installable
open-source Python DP tabular generator, each run the way a user runs it by default.

## Population (fixed here from PyPI listings checked 18 Nov 2026)
Packages on PyPI that ship a tabular synthesizer documented as (ε, δ)- or ε-DP:
smartnoise-synth (mst, aim, mwem, pacsynth, dpctgan, patectgan), synthcity (privbayes, aim,
pategan, dpgan), DataSynthesizer (correlated attribute mode), dpmm (mst, aim, priv-bayes), dpart
(its DP synthesizers), mostlyai-engine (DP training), dp-cgans. Each package at its newest PyPI
version. A generator is EXCLUDED, with the reason logged, if its own documentation does not claim
DP, if it does not install in a fresh venv on this laptop, or if it cannot take a table with one
categorical and one numeric column. Generators already measured in W15 (sn mst, ds correlated,
dpmm mst, synthcity privbayes) reuse their W15 `__planted` cells and are not re-run.

## Step 1 — static verdict, recorded BEFORE each generator's witness run
For each included generator, from its source on the default call path: does it take the
category list of a categorical column from the input data when the user passes no domain?
Recorded as yes / no / unclear with file:line, in `results/w18/static_verdicts.json`, committed
before any W18 fit runs.

## Step 2 — black-box witness (fits; after W15_DONE only)
Protocol as W15 `<config>__planted`: planted table, categorical channel, 200 runs, one canary each,
inclusion 1/2, stated ε = 1 (each library's default δ), Clopper–Pearson, α = 0.05, failed runs
conservative, W15 failure stop rule and 4-hour cap. The user-facing default call with no domain
argument. Each package in its own venv; one environment at a time; torch-based generators and
synthcity alone. Numeric channel reported, not scored.

## Predictions (confirmatory)
- **E1 (static predicts behaviour).** For every included generator with a yes/no static verdict,
  δ_LB(ε = 1) > 1e-3 if and only if the verdict is "yes". "unclear" verdicts are reported, not
  scored. A generator stopped by the failure rule is "not testable".
- **E2.** At least one generator NOT in W15 certifies δ_LB(ε = 1) > 1e-3.
Reported (no prediction): number certifying / tested; δ_LB per generator; which offer a
public-domain argument.

## Not claimed
A certified δ is for these inputs and versions only. "No" means the witness did not certify on
this table, not that the generator is DP.

## Output
`scripts/run_w18.py` (wrappers per generator + runner) → `results/w18/w18_witness.json`;
tests on fake generators; runner committed before it runs.
