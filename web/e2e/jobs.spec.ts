import { expect, test, type Page } from '@playwright/test'

/* Door 3's run flow as jobs (synthproof/api/jobs.py), against the real stack.
 *
 * A release is charged when it is submitted and runs on the server, not in the page. So a
 * refresh mid-run must reconnect and replay it -- and must not charge it again -- and a cancel
 * must stop it while saying, truthfully, that its budget stays spent. Live stages are visible
 * only because the event streams are not compressed (D-GZIP): through a buffering GZip the
 * first stage would arrive with the last.
 */

async function ledgerCount(page: Page): Promise<number> {
  return ((await (await page.request.get('/api/ledger')).json()) as { count: number }).count
}

/** The console's own session header, so a request from the test is this browser's. */
async function jobsAsThisBrowser(page: Page) {
  return page.evaluate(async () => {
    const session = localStorage.getItem('synthproof.session') ?? ''
    const res = await fetch('/api/jobs', { headers: { 'X-SynthProof-Session': session } })
    return (await res.json()) as { jobs: { job_id: string; status: string }[]; note: string | null }
  })
}

const stages = (page: Page) => page.getByTestId('pipeline-stage')
const abort = (page: Page) => page.getByRole('button', { name: /Abort Verification Pipeline/i })

async function smallHrRelease(page: Page) {
  await page.goto('/#/console')
  await page.getByRole('button', { name: /HR Attrition/i }).first().click()
  await page.getByText(/Run parameters/i).first().click()
  await page.locator('label:has-text("canary pairs") input').fill('4')
}

test.describe('the console runs releases as jobs', () => {
  test.setTimeout(300_000)

  test('a refresh reconnects and replays the running release', async ({ page }) => {
    await smallHrRelease(page)
    const before = await ledgerCount(page)
    await page.getByRole('button', { name: /Run release & compute proof/i }).first().click()

    // At least one LIVE stage before the refresh: the stream reached the page uncompressed.
    await expect(stages(page).first()).toBeVisible({ timeout: 120_000 })
    await page.reload()

    await expect(page.getByTestId('job-reconnected')).toBeVisible({ timeout: 30_000 })
    // The stages that already ran are replayed from the server's copy.
    await expect(stages(page).first()).toBeVisible({ timeout: 30_000 })
    await expect(abort(page)).toHaveCount(0, { timeout: 240_000 })
    await expect(page.getByTestId('charged-at-start')).toBeVisible()
    // Charged once, at submission: neither the refresh nor the replay charged it again.
    expect(await ledgerCount(page)).toBe(before + 1)
  })

  test('cancel keeps the budget spent', async ({ page }) => {
    // The default toy release (2,000 rows, 60 canary pairs) runs long enough to cancel.
    await page.goto('/#/console')
    const before = await ledgerCount(page)
    await page.getByRole('button', { name: /Run release & compute proof/i }).first().click()
    await expect(stages(page).first()).toBeVisible({ timeout: 120_000 })
    await abort(page).click()

    const note = page.getByTestId('job-note')
    await expect(note).toContainText(/stays spent/, { timeout: 30_000 })
    await expect(note).toContainText(/ε \d/)
    await expect(abort(page)).toHaveCount(0)
    expect(await ledgerCount(page)).toBe(before + 1)

    // The server stops it at its next stage boundary; the charge is never refunded.
    await expect
      .poll(async () => (await jobsAsThisBrowser(page)).jobs[0]?.status, { timeout: 240_000 })
      .toBe('cancelled')
    expect(await ledgerCount(page)).toBe(before + 1)
  })

  test("a second browser context cannot see the first one's job", async ({ page, browser }) => {
    await smallHrRelease(page)
    await page.getByRole('button', { name: /Run release & compute proof/i }).first().click()
    await expect(stages(page).first()).toBeVisible({ timeout: 120_000 })
    const mine = await jobsAsThisBrowser(page)
    expect(mine.jobs.length).toBeGreaterThan(0)

    const other = await browser.newContext()
    try {
      const stranger = await other.newPage()
      await stranger.goto('/#/console')
      await expect(stranger.getByText(/Demo Presets/i).first()).toBeVisible()
      const theirs = await jobsAsThisBrowser(stranger)
      expect(theirs.jobs).toEqual([])
    } finally {
      await other.close()
    }
    await expect(abort(page)).toHaveCount(0, { timeout: 240_000 })
  })
})
