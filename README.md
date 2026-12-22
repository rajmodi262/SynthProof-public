# SynthProof

Can fake data still give away a real person? Companies share made-up data to protect people. SynthProof checks whether a real person still shines through, and signs the result.

![A round of the demo: was Alice in the data or not?](docs/demo/img/04-alice-r1-verdict.jpg)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22746910.svg)](https://doi.org/10.5281/zenodo.22746910)

It is for teams that want to share a table under privacy rules and must show their work.

## How it works

1. It makes a synthetic copy of a table with differential privacy. That is a method that adds controlled noise.
2. It counts how much privacy each step has used.
3. It attacks its own result in five ways, as a curious person would.
4. It signs a report. Anyone with the public key can check that nobody changed it.

The report gives two numbers: the leak that the maths allows, and the leak that the attacks found. It also says how small a leak the attacks could have missed.

## Run it

```bash
git clone https://github.com/rajmodi262/SynthProof-public.git
cd SynthProof-public
pip install -e ".[dev]"
python -m synthproof.cli demo --rows 200 --eps 1.0
```

Or with Docker: `docker compose up`, then open http://localhost:8000.

## How it works inside

```mermaid
flowchart LR
  C["CSV table"] --> P["Private synthesis<br/>adds noise"] --> S["Synthetic table"]
  P --> L["Privacy ledger"]
  S --> A["Five attacks"]
  L & A --> R["Signed report"] --> V["Anyone can verify"]
```

## Limits

- **This is a research prototype.** Do not release real data with it.
- It works on one CSV table at a time.
- A finding on one dataset did not repeat on a second one. The report says so.
- Sign-in uses shared keys, so it is not ready for a company.
- The history here starts at one commit, because this is the public copy of a longer project.

More: [full description](docs/FULL_README.md), [corrections](CORRECTIONS.md), [demo guide](DEMO.md). Licence: [MIT](LICENSE)
