# W17 — Since when has each library shipped the data-derived category domain?

Preregistered 18 Nov 2026, before any old version was downloaded or read. The signatures below
were taken from the versions installed for W15 (the newest on PyPI for all four libraries).

## Why
W15 certifies the leak in today's versions. A measurement paper should also say how long users
have been exposed: from which release each library has shipped the code path W15 certifies, and
whether any release removed it.

## Part 1 — static check of every PyPI release (file reading only, no install, no execution)
Population: every version listed by the PyPI JSON API on 18 Nov 2026 for smartnoise-synth,
DataSynthesizer, dpmm and synthcity. Per version, one distribution file (the first wheel listed,
else the sdist), its SHA-256 checked against the digest PyPI publishes, stored under
`data/w17_pkgs/` (gitignored), read as text, never imported or run. Upload date = the earliest
upload time of that version's files.

Signatures (regular expressions on the package's .py files, fixed here from the W15 versions):
| Library | Module (must exist) | Signature: category list read from the data |
|---|---|---|
| smartnoise-synth | any `snsynth/**/*.py` | `self.categories[self.category] = val` (LabelTransformer adds each value it sees; label.py) |
| DataSynthesizer | `DataSynthesizer/datatypes/AbstractAttribute.py` | `distribution_bins = self.data_dropna.unique()` |
| dpmm | `dpmm/processing/table_binner.py` (pipeline) | `categories = series.unique()` |
| dpmm | `dpmm/models/base/mechanisms/mechanism.py` (model) | `df.astype(int).max(axis=0) + 1` |
| synthcity | `synthcity/plugins/privacy/plugin_privbayes.py` | `LabelEncoder().fit(data[col])` |

Each version is classified **present** (module exists, signature matches), **absent** (module
exists, no match: the code changed; NOT evidence of no leak) or **no module** (that code path does
not exist in that version). For every change point (present ↔ absent between consecutive
versions) the matching lines are logged so a reader can check the change.

**V1 (confirmatory).** For each of the four libraries, every version that has the module also
has the signature (the leak has shipped unchanged since the module first appeared). Scored per
library; a library with any "absent" version scores "did not hold" for that library.
Reported (no prediction): first version and upload date with the signature, days shipped to
18 Nov 2026, number of versions, whether a public-domain option exists in that version
(smartnoise `categorical_columns`/constraints; DataSynthesizer `categorical_domain`; dpmm
`domain=`; synthcity: none known), counted by the regex `categorical_domain|domain=|constraints`
in the same module (descriptive only).

## Part 2 — black-box confirmation of the oldest and newest version (fits; after W15_DONE only)
For each library: the oldest version with the signature that installs in a fresh venv on this
laptop (Python 3.10/3.11, pinned deps resolved by pip; "not installable" is reported, never scored
as a failure) and the newest version. Same protocol as W15 cell `<config>__planted`: planted
table, categorical channel, 200 runs, one canary each, inclusion 1/2, stated ε = 1,
Clopper–Pearson, α = 0.05, failures conservative, failure stop rule and 4-hour cap as W15.
The newest version's W15 cell is reused (not re-run).
**V2 (confirmatory).** Every oldest-with-signature version that installs certifies
δ_LB(ε = 1) > 1e-3, the W15 Q1 threshold (above every configured δ in W15).
Memory rule: one environment at a time; synthcity alone; nothing runs while W15 runs.

## Not claimed
"Absent" means the code changed, not that the leak is gone. Static matching proves the code path
exists, not that the default user configuration reaches it; Part 2 is the behavioural check.

## Output
`scripts/run_w17_static.py` → `results/w17/w17_static.json`; tests `tests/test_run_w17.py` on
fake package files. Part 2 runner written after Part 1, committed before it runs.

## Result note, Part 1 (18 Nov 2026, after the run; numbers in results/w17/w17_static.json)
No code was changed after the run. V1 held for DataSynthesizer (every version from 0.1.0), dpmm
pipeline and model signatures (every PyPI version, 0.1.1 to 0.1.9: the January 2026 GitHub fix is
in no PyPI release) and synthcity PrivBayes (every version that has the module, from 0.1.1).
V1 did NOT hold for smartnoise-synth: the signature is absent in every 0.2.x version and present
in every version from 0.3.0 on, with no gap after that.
Post hoc reading of that change point (descriptive, not a prediction): in 0.2.8.1,
`snsynth/mst/mst.py` lines 43-59 load the domain from a user-supplied JSON file
(`domain_path` / `domains_dict`) and raise an error if none is found; it does not read it from
the data. The data-derived `LabelTransformer` arrives with `TableTransformer` in 0.3.0. So for
smartnoise-synth MST the channel was introduced by the 0.3.0 refactor, not present from the start.
Not checked for the other 0.2.x synthesizers (mwem, quail, GANs). Part 2 not yet run (after W15).
