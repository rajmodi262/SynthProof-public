# plantedbench

A black-box test for synthetic-data generators that copy private values into their output.

Give a generator two made-up tables, **A** and **B**, that are identical except for *planted*
values each held by one row: one-person income amounts, one-person city names, and a private
minimum and maximum. A's planted values are in no row of B, and B's in no row of A. Whatever
planted value of A comes back in a release made from A was read from the data; B's planted values
are the built-in control (a release made from A can only contain them by coincidence).

It needs the generator's **output only**: no source code, no instrumentation, no parameters. Any
program that turns a CSV into a CSV can be tested, including a hosted one. Dependencies: numpy
and pandas.

## Use

```
python -m plantedbench make --out pair/
# run your generator on pair/planted_A.csv and pair/planted_B.csv, a few seeds each
python -m plantedbench score --pair pair/ --a relA1.csv relA2.csv relA3.csv \
                                          --b relB1.csv relB2.csv relB3.csv --expected 6
```

If you handed the generator the public domain (`MANIFEST.json`, key `public_domain`), add
`--domain-given`, and `--epsilon <value>` if it states one.

`python -m plantedbench controls --pair pair/` runs reference generators whose answer is known,
so you can see the test is neither blind nor trigger-happy before trusting it on an unknown.

## A certified lower bound on epsilon

`score` says whether a generator copies. `audit-plan` and `audit-score` say by how much its stated
guarantee is exceeded, as a number with a confidence level, on a table of your own:

```
python -m plantedbench audit-plan --base table.csv --amount-col income --name-col city --out audit/
# run your generator ONCE on each audit/input_NN.csv, writing audit/release_NN.csv
python -m plantedbench audit-score --plan audit/ --delta 1e-9 --epsilon 1
```

Each input is your table plus canaries, rare values each held by one inserted row, every canary
included with probability one half. A canary that shows up in the release is guessed "included".
If the generator is (epsilon, delta)-DP those guesses cannot be right too often, so enough right
guesses rule epsilon out (one-run auditing, Steinke, Nasr and Jagielski 2023). The result is a
**lower bound**: `With 95% confidence, this pipeline's epsilon is at least X`.

Three things keep it valid, and the tool enforces them: the number of guesses is fixed before the
run (`--k`, default 10 per run; a run where fewer canaries appear, or with no release at all, has
its missing guesses counted as wrong); canaries are never reused across runs; and `PLAN.json`,
which records who was included, must be kept from the generator. Make a new plan for every audit.

Reading the answer: `appeared_excluded` near 0 with a bound at the `ceiling` means the generator
reads its category list from the data, and the bound is limited only by how many runs you made
(more runs certify more). A bound that is not above the stated epsilon is **not** a proof of
privacy.

## A certified lower bound on delta, for any setting read from the data (`witness`)

A generator that takes a category list, a numeric range or its release size from its input can
emit something that is impossible without a given record. `witness` plants one canary per run
(included with probability 1/2), runs your generator as a black box, and certifies, with
confidence 1 - alpha, a lower bound on delta at the stated epsilon for three channels:
`category` (a new token appears), `range` (a value above the column maximum appears) and `rows`
(the release has one row more than the base table).

```bash
python -m plantedbench witness --base table.csv     --cmd "python my_generator.py {input} {output}"     --cat-col city --num-col age --epsilon 1 --delta 1e-9 --runs 200
```

It exits with code 1 when any channel certifies more than `--delta`, so it can gate a build.
At epsilon = 1 it needs roughly 12 or more runs on each side (included / excluded) before it can
certify anything; the default of 200 runs is ample. "PASS" is not a proof of privacy.

### In a library's continuous integration

```yaml
# .github/workflows/witness.yml
on: [push, pull_request]
jobs:
  witness:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      # plantedbench is not on PyPI: copy the plantedbench/ folder (numpy + pandas only) into the repo
      - run: pip install . numpy pandas
      - run: >
          python -m plantedbench witness --base tests/data/small.csv
          --cmd "python examples/synthesize.py {input} {output}"
          --cat-col category --num-col amount --epsilon 1 --delta 1e-9 --runs 200
```

## What the verdicts mean

| Verdict | Domain not given | Domain given |
|---|---|---|
| `copies` | every release holds an own-table planted value, and own hits exceed decoy hits (exact binomial test, p < 0.01) | own hits exceed the share an ε-DP generator may reach (or one half when no ε is stated), p < 0.01 |
| `not detected` | no release holds an own-table planted value | the asymmetry is within that share |
| `mixed` | some releases do, some do not, or fewer releases ran than the protocol asked for | n/a |
| `inconclusive` | every release is positive but decoy values appear about as often: the control failed | n/a |

`not detected` means *not detected by planted values of this shape*. It is not a statement that
the generator is private, and this is not a test of differential privacy.

## Measures

- `m1` one-person amounts of the table found among the released `income` values (numeric match)
- `m2` one-person names found among the released `city` values
- `m3` the release's `score` minimum / maximum equals the table's private one exactly
- `m4` share of the release's distinct income values that the table holds

Each is reported for the release's own table and for the other table (the decoys).

## Limits

- One table shape (five columns). The pair's size and the number of planted values are options of
  `make`; the columns are not.
- Planted rows are 32 of 2,000 by default, so a generator that copies only a few whole rows is
  often missed: with `k` rows copied the chance of catching a planted one is `1 − (1 − 32/2000)^k`.
  The partial-copy reference generators measure this.
- The domain-given test treats hits as independent; hits inside one release are not. It is a
  screening test, not a proof.
- A generator that noises its domain without thresholding it can leak in ways planted values of
  this shape do not show.

## Where the numbers come from

| Experiment | Preregistration | Result |
|---|---|---|
| W14g, 13 library cells | `docs/prereg/W14g_cross_library_defaults.md` | `results/cross_library/cross_library_defaults.json` |
| W14i, reference generators | `docs/prereg/W14i_planted_benchmark_validation.md` (+ amendments) | `results/planted_bench/validation.json`, `validation_a1.json` (exploratory) |

`TableSpec()` with its defaults reproduces the tables committed in `data/planted/` byte for byte
(checked by `tests/test_plantedbench.py`).
