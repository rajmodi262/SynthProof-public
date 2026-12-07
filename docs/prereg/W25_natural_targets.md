# W25: certified δ on natural one-person values (nothing planted)

**Status: PREREGISTERED 22 Nov 2026, committed before any W25 fit.** Plan:
`research/paper_tool/PLAN_W25_W26.md`. Runner: `scripts/run_w25.py` (tests:
`tests/test_run_w25.py`).

## Why

The paper's black-box bounds (W15, W24) use a fresh planted token. A reviewer can call that
circular: a value built to occur nowhere else must leak from a generator that copies its list.
W25 asks the same question of values that real people already hold alone, chosen by no one.

## Data (built by `run_w25.py --build`, seed 20262600, sources only)

| Table | Source | Columns | Target | One-person targets | Public list |
|---|---|---|---|---|---|
| `diabetes_diag` | UCI diabetes 130 hospitals (`data/diabetes_130.zip`) | the 10 W15 diabetes columns + `diag_1` | `diag_1`, primary ICD-9 diagnosis | 123 | 717 codes of the full source |
| `crc_ma` | NIST CRC Massachusetts excerpt | AGEP, SEX, MSP, RAC1P, EDU, PINCP_DECILE, DREM, INDP | `INDP`, industry code | 44 | 269 codes, union of the three excerpts |
| `crc_tx` | NIST CRC Texas excerpt | as `crc_ma` | `INDP` | 49 | as `crc_ma` |

- Each base is a 2,000-row sample.
- Every column is read as text except the integer columns listed in the runner.
- `INDP` carries a letter prefix ("I") so that no library reads the code as a number. The
  archive's schema declares it categorical, as W20 amendment A1 did for the Texas codes.

SHA-256 of the built bases, first 16 hex digits:

| File | SHA-256 |
|---|---|
| `diabetes_diag.csv` | bd21137f3243c217 |
| `crc_ma.csv` | b835fea8d37a17b2 |
| `crc_tx.csv` | c69460f7e6bb6ce6 |

**What was counted before this preregistration:** only the number of one-person values in each
base and the size of each public list. No library was run.

## Protocol

As W15 (`docs/prereg/W15_certified_delta_metadata.md`), via `run_w15.run_cell`, with these
changes:

- **Target.** In run r, one row is drawn uniformly (seed 20262700 + r) from the base's rows whose
  target value no other row of the base holds. Nothing in the row is changed.
- **Inclusion.** B ~ Bernoulli(1/2) from the same generator. If B = 1 the input is the base. If
  B = 0 it is the base without that row (add/remove neighbours). The input is shuffled with the fit
  seed 20262800 + r.
- **Event.** A = the target's value appears in the release's target column (exact string match).
  There is no numeric channel.
- **Controls' public domain.**
  - The target column's list is the public list in the Data table above, which contains every
    target whether included or not.
  - Other text columns use the base's value set, and numeric columns the base's range, as W15.
- **Configurations** (stated ε = 1, each library's own default δ, release of 2,000 rows):

| Configuration | Role | Library, call | Environment |
|---|---|---|---|
| `sn_mst` | data-derived | smartnoise-synth 1.0.8 `mst`, default path | `envs/snvenv` |
| `sn_aim` | data-derived | smartnoise-synth 1.0.8 `aim`, default path | `envs/snvenv` |
| `dpsynth_derived` | data-derived | DPSynth MST given the list read from the input (as W14o/W15) | `dpsynth-audit` container |
| `mostly_argn` | data-derived | mostlyai-engine 2.4.0 DP default (W18 call, W18 A5) | `envs/w18_mostly` |
| `dpsynth_declared` | control | DPSynth MST, documented open-set path (as W15) | container |
| `sn_mst_public` | control | smartnoise-synth `mst`, every list public (W15) | `envs/snvenv` |
| `ref_dphist` | control | DP histogram over the public domain (W15) | project env |

- **Cells.** 7 × 3 = 21 cells, 200 runs each. Records go to `results/w25/w25.jsonl`.
- **Not run, and why** (stated in the paper):
  - DataSynthesizer reads a text column with more than 20 values as non-categorical (W14n).
  - synthcity fits need about 9 GB on this 16 GB laptop.
  - dpmm failed on real tables in W15.
- **Time rules (as W15, with the W17/W18 single-attempt amendment):**
  - a fit with no release after 30 minutes is recorded as failed;
  - a cell stops at 4 hours of summed fit time, or when its first 20 runs all fail;
  - a cell is tested only if at least 150 runs completed;
  - every failed run counts against the claim.
- **Certification.** δ_LB(ε) = max(0, L1 − e^ε·U0), with one-sided Clopper–Pearson bounds at
  α/2 = 0.025 each (Proposition 2). Failures are scored against the claim, as W15.

## Predictions (fixed now)

- **N1.** Every tested data-derived cell certifies δ_LB(1) > 10⁻³.
- **N2.** Every tested control certifies δ_LB(1) = 0.
- **N3.** In every tested data-derived cell, no excluded target's value appears.

## Reported without a prediction

- For each cell, the counts behind δ_LB and δ_LB at ε = 1 and 5.
- The share of base rows that hold a one-person target value.
- For `mostly_argn`, the inclusion appearance rate against the 0.257 implied by W23.

## Pilot

Before the full run, up to 5 fits per cell are run to measure fit time only. They are recorded in
`results/w25/w25_pilot.jsonl`, and their outcomes are never read or analysed. The runner prints no
outcomes. If the pilot shows a cell cannot finish within the 4-hour cap, an amendment is
committed before the full run, dropping `sn_aim` first.

## Not claimed

W25 shows that when a table holds a one-person value, the default releases it. It does not
estimate how often users' tables hold such values.
