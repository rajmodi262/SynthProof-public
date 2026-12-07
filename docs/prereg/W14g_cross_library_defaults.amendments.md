# W14g amendments

Anything here was decided after the preregistration was committed (`a4185ca`) and is labelled as
such. Entries are dated and written **before** the run they affect.

## A1 (2026-11-11, before any fit) — the dpmm cells

The preregistration fixes dpmm's cells as "every DP pipeline the package exposes". dpmm 0.1.9
exposes three (`dpmm.pipelines.PIPELINE_DICT`): `mst`, `aim`, `priv-bayes`. Those are the cells.
With the four smartnoise-synth, four synthcity and two DataSynthesizer cells, the study has 13.

## A2 (2026-11-11, before any fit) — where a declared arm exists

Found by reading each API's signatures, before any fit:

- **smartnoise-synth.** `LabelTransformer.__init__(nullable)` takes no category list, so a public
  category list cannot be passed for `city` or `sex`; numeric ranges can (`BinTransformer`). The
  declared arm therefore declares the three numeric columns and leaves the two categorical columns
  to the library. It is run for `mst` and `aim` only; `patectgan` and `mwem` are scored "no
  declared arm". G6 for smartnoise-synth is read with this limit stated beside it: a declared arm
  that still releases one-person city names is reported as such, not as "not detected".
- **synthcity.** No public-domain argument was looked for beyond the plugin and data-loader
  signatures; its cells are scored "no declared arm" unless one is found before its first fit, in
  which case a further amendment records it.
- **dpmm** and **DataSynthesizer** accept ranges and category lists; their declared arms pass the
  whole public domain.

## A4 (2026-11-11, after six dpmm fits raised, before any dpmm release existed) — Windows shim

The first six dpmm fits (`mst`, default arm, both tables' first seeds) raised
`ValueError: bins must increase monotonically` in `dpmm.processing.utils.approx_bounds` within
three seconds, before any release was produced. Cause, checked directly: dpmm 0.1.9 pins numpy
1.26.4, whose default integer is 32-bit on Windows, so the routine's `2 ** np.arange(32)` bin
edges overflow. It fails for every numeric column, including the float `score`, so it is a
platform fault and says nothing about the table or about copying. The runner now gives `arange`
its 64-bit default inside that one module (what it has on Linux) and changes nothing else. The six
error records were deleted and the cells rerun from the start; no measure had been computed. The
result reports dpmm as "run with a Windows integer-width shim".

## A5 (2026-11-11, before any dpmm release existed) — dpmm runs with `n_jobs=1`

With the shim of A4 the first dpmm fit spawned about 38 worker processes (`n_jobs=-1`, the
default) on a 16 GB machine and was stopped after ten minutes without producing a release; the
memory pressure also killed the W14f run, which was resumed from its checkpoint. dpmm cells now
pass `n_jobs=1`. This is the one non-default dpmm argument besides epsilon; it sets parallelism
and is reported beside dpmm's rows.

## A3 (2026-11-11, before any fit) — smartnoise-synth default path

`Synthesizer.fit(df)` is tried first with nothing but the table. If it raises because an inferred
continuous column needs a preprocessing budget, the fit is repeated with
`preprocessor_eps = epsilon / 3` and the cell is marked "required argument", with the first error
recorded. The ratio is the one recalled from the library's documented example (epsilon 3.0,
preprocessor_eps 1.0) `[UNVERIFIED: to be checked against the documentation before it is cited]`.

## A6 (2026-11-11, before any DataSynthesizer release existed) — older pandas for DataSynthesizer

All 24 DataSynthesizer fits raised a pandas deprecation warning as an error within seconds
(pandas 3.1.1, numpy 2.4.6: the newest versions its unpinned requirements allow). No release was
produced and no measure computed. With pandas 2.2.3 the declared arm ran but all 12 default-arm fits still raised (a pandas 2.1+
"incompatible dtype" warning, which the library escalates to an error while generating). The
environment now has pandas 2.0.3 and numpy 1.26.4; every DataSynthesizer record made before
that was deleted unread (status and error text only were looked at) and all cells rerun. The versions used are in the result file.


## A7 (2026-11-11, before any synthcity fit) — opacus 1.4.1 for synthcity

synthcity 0.2.12 with torch 2.2.2 could not be imported: the newest opacus its requirements allow
expects a later torch (`torch.nn.RMSNorm`). The environment now has opacus 1.4.1. The plugin
signatures were then read (`epsilon` and `random_state` on all four cells) and match the runner;
no declared-domain argument was found, so synthcity's cells have no declared arm (A2 stands).


## A8 (2026-11-11, before any patectgan, mwem or synthcity release existed) — torch for smartnoise-synth, and a watchdog for the 30-minute rule

- smartnoise-synth's `patectgan` cell needs torch, which the environment did not have: its 12 fits
  raised `ModuleNotFoundError` within seconds and were deleted (no release, no measure). torch
  2.15.0 (CPU) and `packaging` were added and the cell is rerun from the start.
- Each adapter was then tried once on a throwaway 400-row table that contains no planted value,
  printing only whether a release came back. `mst`, `aim` and `patectgan` returned one.
  `mwem` had not returned after more than nine minutes on that table and was stopped.
- The preregistered 30-minute rule is now enforced mechanically: each cell runs under a watchdog,
  and if its result file gets no new record for 30 minutes the fit is stopped and every fit of that
  cell without a record is written as `did not run` with a `TimeoutError`. The rule's second
  half (reduce an iteration parameter and rerun) is applied afterwards, by hand and with a further
  amendment, only where the library has such a parameter; `mwem`'s cost comes from the size of
  the domain it infers, which no iteration setting bounds.

