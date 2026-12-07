// Re-takes every screenshot in docs/demo/img by walking DEMO_SCRIPT.md against a running API.
//
//   cd web && npm ci && npm run build && cd ..
//   SYNTHPROOF_LEDGER_DB=:memory: SYNTHPROOF_DEMO=1 python -m uvicorn synthproof.api.main:app --port 8000
//   node docs/demo/capture.cjs http://127.0.0.1:8000 docs/demo/img /tmp/demo-text.json
//
// Uses the `playwright` package (npm i -g playwright, or run from web/ where it is installed).
// The text dump records what each screen said, to check DEMO_SCRIPT.md against.
const { chromium } = require('playwright')
const fs = require('fs')
const path = require('path')

const [base, outDir, dumpPath] = process.argv.slice(2)
fs.mkdirSync(outDir, { recursive: true })
const dump = []

;(async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 2 })
  page.setDefaultTimeout(60_000)
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))

  async function shot(name, note, locator) {
    await page.waitForLoadState('networkidle').catch(() => {})
    await page
      .waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' && !a.pending), null, { timeout: 15_000 })
      .catch(() => {})
    const file = path.join(outDir, `${name}.jpg`)
    if (locator) await locator.scrollIntoViewIfNeeded().catch(() => {})
    await page.screenshot({ path: file, type: 'jpeg', quality: 82 })
    const text = locator ? await locator.innerText().catch(() => '') : await page.locator('main').first().innerText().catch(() => '')
    dump.push({ step: name, note, url: page.url(), text: text.slice(0, 3000) })
    console.log('shot', name)
  }

  // 1. Landing
  await page.goto(base + '/')
  await page.getByRole('navigation', { name: 'Ways in' }).waitFor()
  await shot('01-landing', 'the three doors')

  // 2. Catch Alice
  await page.getByRole('link', { name: /Catch Alice/ }).first().click()
  await page.getByRole('button', { name: /Start round 1/ }).waitFor()
  await page.getByRole('button', { name: /Start round 1/ }).isEnabled()
  await shot('02-alice-intro', 'Alice and the rules')
  await page.getByRole('button', { name: /Start round 1/ }).click()
  await page.getByRole('group', { name: 'Your guess' }).waitFor()
  await shot('03-alice-r1-release', 'round 1: only the synthetic table')
  await page.getByRole('button', { name: 'Alice is IN' }).click()
  await page.getByTestId('verdict').waitFor()
  await shot('04-alice-r1-verdict', 'round 1 verdict', page.getByTestId('verdict'))
  await page.getByTestId('robot').getByRole('button', { name: /Let a robot attack/ }).click()
  await page.getByTestId('robot-rate').waitFor({ timeout: 120_000 })
  await shot('05-alice-r1-robot', 'round 1: the robot vs the bound', page.getByTestId('robot'))
  await page.getByRole('button', { name: 'Next round →' }).click()

  // Round 2: row count
  const card2 = page.getByTestId('published-channels')
  await card2.waitFor()
  const t2 = await card2.innerText()
  const shown = Number(t2.match(/training data\s+(\d+)/)?.[1])
  const withAlice = Number(t2.match(/With Alice the training data has (\d+)/)?.[1])
  await shot('06-alice-r2-rowcount', 'round 2: the row count is published', card2)
  await page.getByRole('button', { name: shown === withAlice ? 'Alice is IN' : 'Alice is OUT' }).click()
  await page.getByTestId('verdict').waitFor()
  await shot('07-alice-r2-verdict', 'round 2 verdict: the count decides', page.getByTestId('verdict'))
  await page.getByRole('button', { name: 'Next round →' }).click()

  // Round 3: bounds
  const card3 = page.getByTestId('published-channels')
  await card3.waitFor()
  const t3 = await card3.innerText()
  const max = Number(t3.match(/[–-]\s*([\d.]+)/)?.[1])
  const age = Number(t3.match(/Alice is ([\d.]+)/)?.[1])
  await page.getByRole('button', { name: max === age ? 'Alice is IN' : 'Alice is OUT' }).click()
  await page.getByTestId('verdict').waitFor()
  await shot('08-alice-r3-verdict', 'round 3 verdict: data-derived bounds decide', page.getByTestId('verdict'))
  await page.getByRole('button', { name: 'Next round →' }).click()

  // Round 4: seed replay
  await page.getByTestId('replay').getByRole('button', { name: /Rebuild both worlds/ }).click()
  const matched = page.getByTestId('replay').locator('[data-match="true"]')
  await matched.waitFor({ timeout: 120_000 })
  await shot('09-alice-r4-replay', 'round 4: replaying both worlds with the seed', page.getByTestId('replay'))
  const world = await matched.getAttribute('data-world')
  await page.getByRole('button', { name: world === 'in' ? 'Alice is IN' : 'Alice is OUT' }).click()
  await page.getByTestId('verdict').waitFor()
  await page.getByRole('button', { name: /Next: the accuracy score/ }).click()

  // Round 5 and finale
  await page.getByRole('button', { name: /See what the checker said/ }).waitFor()
  await shot('10-alice-r5-holdout', 'round 5: the holdout score, measured')
  await page.getByRole('button', { name: /See what the checker said/ }).click()
  await page.getByTestId('checker-record').waitFor()
  await shot('11-alice-finale', 'finale: same proof, every time')

  // 3. Build a release
  await page.goto(base + '/#/build')
  await page.getByTestId('headline').filter({ hasText: /leak/ }).waitFor()
  await page.getByRole('group', { name: 'Presets' }).getByRole('button', { name: 'Naive release' }).click()
  await page.waitForTimeout(800)
  await page.getByTestId('headline').filter({ hasText: /leak/ }).waitFor()
  await shot('12-build-naive', 'switchboard: the naive release', page.locator('section[aria-labelledby="switchboard-title"]'))
  await page.getByRole('group', { name: 'Presets' }).getByRole('button', { name: 'Fewest channels' }).click()
  await page.waitForTimeout(800)
  await shot('13-build-fewest', 'switchboard: fewest channels', page.locator('section[aria-labelledby="switchboard-title"]'))

  const guided = page.locator('section[aria-labelledby="guided-title"]')
  await guided.scrollIntoViewIfNeeded()
  await guided.locator('input[name="dataset"]').first().waitFor({ timeout: 60_000 })
  await guided.locator('input[name="dataset"]').first().check()
  await shot('14-build-guided-data', 'guided release: pick data', guided)
  await guided.getByRole('button', { name: 'Next →' }).click()
  await shot('15-build-guided-privacy', 'guided release: set epsilon', guided)
  await guided.getByRole('button', { name: 'Next →' }).click()
  await guided.getByRole('button', { name: 'Run the release' }).click()
  await guided.getByRole('button', { name: /Run it again/ }).waitFor({ timeout: 600_000 })
  await shot('16-build-guided-run', 'guided release: the real run', guided)
  await guided.getByRole('button', { name: 'Next →' }).click()
  await shot('17-build-guided-leaked', 'guided release: what leaked', guided)
  await guided.getByRole('button', { name: 'Next →' }).click()
  await page.waitForTimeout(1500)
  await shot('18-build-guided-verify', 'guided release: verify the signed sheet', guided)
  await guided.locator('select').selectOption({ label: 'proved epsilon' })
  await guided.getByLabel('New value').fill('0.1')
  await guided.getByRole('button', { name: 'Verify the edited sheet' }).click()
  await page.getByTestId('verdict-edited').getByText(/Signature does NOT verify/).waitFor()
  await shot('18b-build-guided-tamper', 'guided release: an edited sheet fails', guided)

  // 4. Expert console
  await page.goto(base + '/#/console')
  const runBtn = page.getByRole('button', { name: /Run release & compute proof/i }).first()
  await runBtn.waitFor()
  await shot('19-console', 'expert console before a run')
  await page.getByRole('button', { name: /HR Attrition/i }).first().click()
  // Run parameters stay at their defaults: very few canary pairs show a negative ceiling (see
  // FAILURE_DRILL.md section 2).
  await runBtn.click()
  const abort = page.getByRole('button', { name: /Abort Verification Pipeline/i })
  await abort.waitFor({ timeout: 60_000 })
  await abort.waitFor({ state: 'detached', timeout: 900_000 })
  await page.getByText(/audit ceiling/i).first().waitFor()
  await page.getByText(/Detection Reach/i).first().scrollIntoViewIfNeeded()
  await shot('20-console-run', 'expert console: proved, audited, ceiling')
  const body = await page.locator('body').innerText()
  dump.push({ step: '20-console-run-body', text: body.slice(0, 6000) })

  fs.writeFileSync(dumpPath, JSON.stringify({ errors, steps: dump }, null, 2))
  await browser.close()
  console.log('done; page errors:', errors.length)
})().catch((e) => {
  fs.writeFileSync(dumpPath, JSON.stringify({ failed: String(e), steps: dump }, null, 2))
  console.error('FAILED', e)
  process.exit(1)
})
