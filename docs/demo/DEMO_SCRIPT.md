# Demo script — 7 minutes, click by click

Landing page → Catch Alice → Build a release → Expert console. Each screen has one point to make.
Every screenshot in [`img/`](img/) was taken on 2026-11-05 by driving this exact path with
Playwright against the real API (console built from this branch, `uvicorn` with an in-memory
ledger, `SYNTHPROOF_DEMO=1`).

**No figure is typed in this script.** Every number on screen is computed live (the release you
just made) or read from a committed result. Where a number matters, the script names the file it
comes from, so you can say where it is from if asked. If anything breaks, go to
[`FAILURE_DRILL.md`](FAILURE_DRILL.md). The older Windows runbook is [`../../DEMO.md`](../../DEMO.md).

**Before you start:** the API is running and `http://127.0.0.1:8000/api/health` answers
`"status": "ok"` (see FAILURE_DRILL §0). Open `http://127.0.0.1:8000/` in a fresh window.

| time | screen | the one point |
|---|---|---|
| 0:00 | Landing | Epsilon covers the table, not the release |
| 0:30 | Catch Alice, rounds 1–5 | The table holds; what is published next to it does not |
| 3:30 | Build a release | Each channel is checkable from the release file alone |
| 5:30 | Expert console | An audited epsilon means nothing without its ceiling |
| 7:00 | stop | |

---

## 0:00 — Landing (30 s)

![The landing page](img/01-landing.jpg)

- **What appears:** the headline "Epsilon covers the table. Not the release." and three doors.
- **Say:** "A private release publishes more than its synthetic table: a row count, column bounds,
  a seed, accuracy scores. We audited each of those channels on its own."
- **Click:** **Catch Alice** (Door 1).
- **The one point:** the proof is about the table; the rest of the release is a separate question.

## 0:30 — Catch Alice (3 min)

### Intro (15 s)

![Alice and the rules](img/02-alice-intro.jpg)

- **What appears:** Alice's record and the rules. A server-side coin decides whether Alice is IN or
  OUT of the training data; the page never learns which before you guess.
- **Click:** **Start round 1 →**.

### Round 1 — only the table (45 s)

![Round 1 release](img/03-alice-r1-release.jpg)

- **What appears:** a fresh release built just now by the audited pipeline, its proved epsilon,
  and how many synthetic people look like Alice.
- **Click:** **Alice is IN** (any guess). The verdict appears with "What settled it: the synthetic
  table". Then **Let a robot attack 100 times**.

![Round 1 robot](img/05-alice-r1-robot.jpg)

- **What appears:** the robot's win rate with its confidence range, next to the best rate the
  guarantee allows any attacker.
- **The one point:** against the table alone, nobody beats the guarantee; the robot lands near a
  coin toss. (Live numbers: a fresh simulation each time.)
- **Click:** **Next round →**.

### Round 2 — table + the exact row count (30 s)

![Round 2 row count](img/06-alice-r2-rowcount.jpg)

- **What appears:** "Number of people in the training data" with the hint giving both possible
  counts.
- **Click:** the guess the count implies. The verdict says **Right**, and "What settled it: the
  exact row count".

![Round 2 verdict](img/07-alice-r2-verdict.jpg)

- **The one point:** one number published next to the table answers the question, with the same
  proof in force.
- **Click:** **Next round →**.

### Round 3 — the age range read from the data (20 s)

![Round 3 verdict](img/08-alice-r3-verdict.jpg)

- **What appears:** the youngest and oldest age, taken from the real people; Alice is the oldest.
- **Click:** IN if the published maximum is Alice's age. **Right** again.
- **The one point:** bounds read from the data move when an unusual person is added; declared
  bounds would not. **Click:** **Next round →**.

### Round 4 — the seed (40 s)

![Round 4 replay](img/09-alice-r4-replay.jpg)

- **Click:** **Rebuild both worlds with seed …**. Two lanes run the release program; exactly one
  fingerprint equals the published table.
- **Click:** the world that matched. **Right**.
- **The one point:** with the seed, the noise is no longer random to the attacker. The guarantee
  allows the attacker to know both candidate tables, so this is fair play, not a cheat.
- **Click:** **Next: the accuracy score →**.

### Round 5 — the holdout score, and the reveal (30 s)

![Round 5](img/10-alice-r5-holdout.jpg)

- **What appears:** "Measured, not computed here": the score's audited epsilon from the committed
  channel audits.
- **Say where it is from:** [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md), section
  "Extension … (W14b)", column C8 of the generated table.
- **Click:** **See what the checker said →**.

![Finale](img/11-alice-finale.jpg)

- **What appears:** "Same proof, every time": the proved epsilon never changed; each round's
  release audited by the checker, channel by channel, with the measured ranges.
- **The one point:** the proof was right about the table every time. Alice was given away by what
  was published around it.
- **Scroll to "Outside the game: real releases" (30 s, optional).** The same channels in the 260
  DP releases of the NIST CRC archive, made by others: the exact row count in most of them, and
  SmartNoise releases outputting only incomes from their own private table, reproduced on the
  library's default settings and closed by a public range. Read the numbers off the card (served
  from `results/crc/`); say the income rows are post hoc, and that three of the five
  preregistered predictions did not hold. **Until OpenDP has replied to the disclosure, show this
  only to the faculty panel, not in a public talk or recording.** Source:
  [`results/CRC_CHANNEL_AUDIT.md`](../../results/CRC_CHANNEL_AUDIT.md).
- **Click:** **Build a release →** (in "Where next").

## 3:30 — Build a release (2 min)

### Part 1, the switchboard (50 s)

![Naive release](img/12-build-naive.jpg)

- **Click:** the **Naive release** preset.
- **What appears:** the headline count of leaks and, for each channel, the checker's verdict and a
  bar of what the preregistered audits measured for that kind of channel, with the instrument
  ceiling.
- **Say where the bars come from:** the committed channel audits,
  [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) (W14 table and the W14b table).
- **Click:** **Fewest channels**.

![Fewest channels](img/13-build-fewest.jpg)

- **The one point:** nothing ran. The verdicts come from the release's sheet alone, from the same
  checker a reader would run (`synthproof/audit/boundary/`).

### Part 2, one real release (1 min 10 s)

![Pick data](img/14-build-guided-data.jpg)

- **Click:** the first dataset → **Next →** → keep the default epsilon → **Next →** → **Run the
  release**. Wait for every stage to tick.

![The run](img/16-build-guided-run.jpg)

- **Click:** **Next →**.

![What leaked](img/17-build-guided-leaked.jpg)

- **What appears:** the canary audit's epsilon with the most it could have shown, and the
  membership attack's AUC. Both are live from this run.
- **Say:** "A low audited number means the audit did not detect a leak, not that there is none."
- **Click:** **Next →**.

![Verify](img/18-build-guided-verify.jpg)

- **What appears:** "Signature verifies", the key fingerprint, and "Now change one number".
- **Click:** in "Now change one number", choose Field **proved epsilon**, type a smaller value
  (make the release look more private), then **Verify the edited sheet**.

![Tampered](img/18b-build-guided-tamper.jpg)

- **What appears:** "Signature does NOT verify"; the original still verifies above it.
- **The one point:** the sheet is tamper-evident. The signature proves nobody changed the numbers;
  it does not prove the numbers are true.

## 5:30 — Expert console (1 min 30 s)

![Console before a run](img/19-console.jpg)

- **Navigate:** `http://127.0.0.1:8000/#/console`.
- **Click:** the **⚡ HR Attrition (fastest)** preset, then **Run release & compute proof**. Leave
  the run parameters at their defaults (FAILURE_DRILL §2 says why). The run takes seconds.

![Console after the run](img/20-console-run.jpg)

- **What appears:** the proved epsilon, the audited epsilon, and the **audit ceiling** on the
  detection-reach gauge, with "cannot report above ε ≈ … (the audit ceiling), even against a
  release that is 100% verbatim training data".
- **Say:** "The audited value is zero here. On its own that number is uninterpretable; the
  ceiling beside it says this instrument could not have certified the proved epsilon anyway."
- **Say where it comes from, and that it is not ours:** the ceiling is a corollary of Steinke et
  al. (Thm 2.1), already named the "maximum auditable epsilon" by Annamalai, Ganev & De Cristofaro
  (arXiv:2405.10994); shipping it beside the result is the limit-of-detection convention of
  analytical chemistry (MIQE 2.0, Bustin et al., *Clinical Chemistry* 2025). Both are set out in
  [`docs/MEASUREMENT_CONVENTIONS.md`](../../docs/MEASUREMENT_CONVENTIONS.md); the derivation is in
  [`results/DETECTION_FLOOR.md`](../../results/DETECTION_FLOOR.md).
- **The one point:** every empirical privacy number ships with the range in which it can mean
  anything.

## 7:00 — stop

Close on one sentence: "Epsilon covers the table; we measured what covers the rest, and built a
checker that flags every channel we measured leaking." Then take questions with
[`VIVA_QUESTIONS.md`](VIVA_QUESTIONS.md) open.
