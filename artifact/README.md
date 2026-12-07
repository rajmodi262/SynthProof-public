# Artifact guide

Everything needed to check the paper's tables. Three levels, cheapest first.

| Level | What it checks | Needs | Time |
|---|---|---|---|
| 1 | The tool works: tests, table reproduction, reference generators, a certified audit end to end | Python 3.11, numpy, pandas, pytest | about 2 minutes |
| 2 | The tables in the paper are the committed results | level 1 | seconds |
| 3 | The library results themselves | one environment per library | minutes to about 2 hours per library |

## Level 1: the benchmark

```
pip install numpy pandas pytest
pip install .                                    # optional: installs the `plantedbench` command
python -m pytest tests/test_plantedbench.py tests/test_plantedbench_audit.py -q -p no:cacheprovider -o addopts=""
python -m plantedbench make --out pair/
python -m plantedbench controls --pair pair/ --seeds 20
```

Expected: 29 tests pass. `make` prints the SHA-256 of the two tables, equal to
`data/planted/MANIFEST.json`. `controls` prints `not detected` for `public_uniform` and
`dp_histogram_public`, and `copies` with a decoy count of 0 for `domain_from_data` and `copy_1.0`.

### The certified audit, end to end

The paper's headline number is a certified lower bound on epsilon. This runs the whole path on a
"generator" that releases its input unchanged, which must reach the ceiling:

```
python -m plantedbench audit-plan --base pair/planted_A.csv --amount-col income --name-col city --out audit/ --seed 1
python -c "import shutil,glob; [shutil.copy(f, f.replace('input_','release_')) for f in glob.glob('audit/input_*.csv')]"
python -m plantedbench audit-score --plan audit/ --epsilon 1
```

Expected: `"guesses": 300`, `"correct": 300`, `"appeared_excluded": 0`, a bound of 4.60 equal to
the ceiling, and the line `The stated epsilon of 1 is violated.` To audit a real generator, run it
once on each `audit/input_NN.csv`, write `audit/release_NN.csv`, and score the same way with its
`--delta`. `PLAN.json` says which canaries were included: keep it from the generator.

## Level 2: the tables

```
python scripts/run_planted_bench_validation.py     # rewrites results/planted_bench/*_a1.json
python scripts/analyse_cross_library_defaults.py   # rewrites results/cross_library/cross_library_defaults.json
python scripts/build_tool_paper_tables.py --check  # "up to date"
```

`git diff` (or a file comparison) should show no change in `results/` after the first two.

## Level 3: one library

Each library runs in its own environment; the exact packages used are in
`artifact/requirements/<library>.txt` (Python 3.11.4).

```
python -m venv env-dpmm
env-dpmm/bin/pip install -r artifact/requirements/dpmm.txt
env-dpmm/bin/python scripts/run_cross_library_defaults.py --library dpmm
```

The runner resumes: to rerun from nothing, delete `results/cross_library/dpmm.json` first. Then
run `scripts/analyse_cross_library_defaults.py` and compare with the committed result.

The certified bounds (the paper's certified-bound table) are rerun one cell at a time, in the
library's environment, and then scored:

```
env-smartnoise/bin/python scripts/run_certified_audit.py --cell sn_mst --max-fits 8   # repeat until 30 runs
python scripts/run_certified_audit.py --cell ref_dphist                               # no library needed
python scripts/run_certified_audit.py --summarise
```

Cells: `sn_mst`, `sn_aim`, `sn_mst_public`, `dpmm_mst`, `sc_privbayes`, `ds_correlated`,
`ref_dphist`, `verbatim`; `sn_mst_ma2019` also needs the NIST archive (see the limits below). The
runner appends to `results/planted_bench/certified_audit.jsonl` and resumes; to rerun a cell from
nothing, remove its lines first. smartnoise-synth's memory grows across fits, hence `--max-fits 8`
and a restart. About 16 seconds a fit for smartnoise-synth, 75 for dpmm, 130 for synthcity.
`ref_dphist` and `verbatim` reproduce exactly; library cells reproduce the bound's size, not every
count. `scripts/run_certified_audit_w14m.py` is the same runner at larger guess counts, and
`scripts/run_certified_audit_w14n.py` the confirmatory audit, the small canary sets for
DataSynthesizer and synthcity, and the nearest-record attack (cells `sn_mst`, `sn_mst_ma2019`,
`sn_mst_public`, `ref_dphist`, `ds_small`, `sc_small`, `ref_dphist_small`, `sn_mst_natural`;
`ds_small` runs in the DataSynthesizer environment, `sc_small` in synthcity's).

DPSynth needs Python 3.12 or later, so its audit (`scripts/run_certified_audit_w14o.py`, cells
`declared` and `data_derived`) runs in a container built from `artifact/requirements/dpsynth.Dockerfile`:

```
docker build -t dpsynth-audit -f artifact/requirements/dpsynth.Dockerfile .
docker run --rm -v "$PWD":/w -w /w dpsynth-audit python scripts/run_certified_audit_w14o.py --cell declared
docker run --rm -v "$PWD":/w -w /w dpsynth-audit python scripts/run_certified_audit_w14o.py --cell data_derived
python scripts/run_certified_audit_w14o.py --summarise
```

About 3 seconds a fit; 400 fits in all.

| Library | Time on a 16-core, 16 GB machine | Notes |
|---|---|---|
| `datasynthesizer` | about 5 minutes | 4 of 24 fits fail inside the library on the text code `N`; that is the recorded result |
| `dpmm` | about 30 minutes | run with `n_jobs=1`; a Windows-only integer-width shim is applied (amendment A4) |
| `smartnoise` | about 15 minutes, plus up to 30 for `mwem` | `mwem` did not return within 30 minutes and is recorded as "did not run" |
| `synthcity` | about 2 hours, most of it `dpgan` | CPU only |

Counts are not expected to match digit for digit: several libraries are not fully determined by
their seed. The classification of each cell (`copies`, `mixed`, `did not run`) and a decoy count
of 0 are what should reproduce.

## What is where

| Path | Content |
|---|---|
| `plantedbench/` | the tool: tables, scoring, reference generators, the certified auditor (`audit.py`), command line |
| `scripts/run_certified_audit.py`, `run_certified_audit_w14m.py`, `_w14n.py`, `_w14o.py` | the certified-bound experiments |
| `ARTIFACT_REDACTIONS.md` | the one substitution made for anonymity, with the original's SHA-256 |
| `data/planted/` | the planted pair used in the paper, with its manifest |
| `scripts/run_cross_library_defaults.py`, `analyse_cross_library_defaults.py` | the library study |
| `scripts/run_planted_bench_validation.py` | the reference-generator validation |
| `scripts/build_tool_paper_tables.py` | tables and number macros, from results only |
| `results/cross_library/`, `results/planted_bench/` | committed results |
| `docs/prereg/W14g_*`, `W14i_*`, `W14j_*`, `W14k_*`, `W14l_*`, `W14m_*`, `W14n_*`, `W14o_*` | preregistrations and their amendments |

## Known limits of the artifact

- Running a library on the planted tables takes that library's own time and memory; nothing here
  speeds it up.
- The audit-endpoint results on the NIST archive are included as a result file only. Rerunning
  them needs the 710 MB archive, which is not redistributed here, and the endpoint's own code,
  which is left out of the anonymous bundle together with that experiment's preregistration
  (its SHA-256 is in the result file).
- `tests/test_plantedbench_audit.py` checks the bound's validity by simulation. The check of
  the bound against a second, independent implementation needs code outside this bundle; it
  runs in the authors' continuous integration.
- A p-value may differ in its last printed digit between machines (floating point); counts and
  verdicts do not.

