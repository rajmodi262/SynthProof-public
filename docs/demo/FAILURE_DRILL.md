# Failure drill — if the demo breaks live

Rule one: **do not debug in front of the examiner for more than 30 seconds.** Say what failed,
switch to the screenshots in [`img/`](img/) (taken from the real UI; see
[`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)), and carry on with the point the screen was meant to make.

Commands assume the repository root and port 8000, as in [`../../DEMO.md`](../../DEMO.md). On
Windows use `.venv311\Scripts\python.exe` where this says `python`.

## 0. Before the demo (2 minutes, every time)

```bash
python -m uvicorn synthproof.api.main:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```bash
curl -s http://127.0.0.1:8000/api/health
```

Expect `"status": "ok"` and `"ledger_verified": true`. Then open `http://127.0.0.1:8000/`, click
each door once, and leave the landing page open. Keep [`img/`](img/) open in a file browser.

## 1. The API is down (page says "Could not reach the release server", or nothing loads)

1. Check it:
   ```bash
   curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/api/health
   ```
   `000` means nothing is listening.
2. Restart it (same command as §0). Wait for `/api/health` to answer 200, then reload the page.
3. Port taken by something else? Use another port and open that one:
   ```bash
   python -m uvicorn synthproof.api.main:app --host 127.0.0.1 --port 8010
   ```
   To see what holds 8000: `lsof -i :8000` (macOS/Linux) or `netstat -ano | findstr :8000`
   (Windows).
4. Python environment broken? The Docker image is the fallback:
   ```bash
   docker compose up -d
   ```
   It serves the same console on `127.0.0.1:8000`; check `/api/health` as above.
5. Still down after 30 s: switch to the screenshots and say "the release server is down; here is
   the same path, captured from the real UI".

## 2. A run is slow (console or Build page)

- **Use the ⚡ HR Attrition (fastest) preset** in the console. The built-in toy table is the slow
  path (see the comment in `web/e2e/console.spec.ts`).
- **Leave "canary pairs" at its default.** Do not lower it to speed things up: with very few
  canary pairs the console currently shows a *negative* audit ceiling (the maximum auditable
  epsilon of Steinke et al. / Annamalai et al., reported as a limit of detection per MIQE 2.0; see
  `docs/MEASUREMENT_CONVENTIONS.md`), a known bug in
  `synthproof/audit/steinke.py::max_provable_epsilon`, which does not clamp at zero. A negative
  ceiling on screen invites a question you do not want.
- A run you cannot wait for: click **Abort Verification Pipeline** (console) or **Stop watching**
  (Build page), and show [`img/20-console-run.jpg`](img/20-console-run.jpg) or
  [`img/16-build-guided-run.jpg`](img/16-build-guided-run.jpg).
- The robot in Catch Alice answers **429 "A simulation is already running"** if clicked twice:
  wait a few seconds and click once.

## 3. The browser shows an old page, a blank page, or missing styles

The console's asset files are cached for a year (their names change on every build), but
`index.html` is not. After a rebuild, a browser holding an old `index.html` asks for asset files
that no longer exist.

1. Hard reload: **Ctrl+Shift+R** (Windows/Linux) or **Cmd+Shift+R** (macOS).
2. Still wrong: open a private window at `http://127.0.0.1:8000/`.
3. Still wrong: rebuild the console the API serves, then hard reload:
   ```bash
   cd web && npm ci && npm run build
   ```
4. Check which build is served (the hash should change after step 3):
   ```bash
   curl -s http://127.0.0.1:8000/ | grep -o 'assets/index-[A-Za-z0-9_-]*\.js'
   ```

## 4. Catch Alice says "No such challenge"

Challenges expire after 30 minutes and are used up by their guess. The API answers
`404 "No such challenge: it expired (30 minutes), was already guessed, or never existed."`
Reload `#/alice` (or click **Try another release** inside a round) to draw a fresh one.

## 5. "Rate limit" (429) on a release

Only with a file-backed ledger (`SYNTHPROOF_LEDGER_DB` set to a path); the in-memory demo has no
limit. For the demo, start the API without `SYNTHPROOF_LEDGER_DB`, or wait the number of seconds in
`Retry-After`.

## 6. A number on screen disagrees with the slides

The screen is computed live; the committed results are the evidence. Point at the generated table
the slide came from ([`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md)) and say the live
release is one draw. Before the demo, confirm the documents match their data:

```bash
python -m scripts.build_results_docs --check
```

```bash
python scripts/check_number_provenance.py
```

## 7. Everything is down

Present from [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) with its screenshots, in order. Every screenshot is
the real UI; say so once, then make each screen's one point.
