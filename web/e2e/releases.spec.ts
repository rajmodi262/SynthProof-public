import AxeBuilder from '@axe-core/playwright'
import { readFile } from 'node:fs/promises'
import { expect, test, type Browser, type Page } from '@playwright/test'

/* Release history (F2, tracker E04/U02), end to end against the real API (no mocks).
 *
 * The page's session is fixed before it loads, and the spec makes two quick HR Attrition releases
 * AS that session through POST /api/jobs, so the releases are this browser's. Then: the list
 * shows both; a reopened one shows ChannelsPanel and downloads its CSV, whose header is the
 * preview's; compare marks the ε rows 'differs'; axe in light and dark mode; no sideways scroll
 * at 375 px; and a second browser with another session sees an empty list (I3, T24).
 */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']
const SESSION_KEY = 'synthproof.session'

function newSession(tag: string): string {
  const alphabet = 'abcdefghijklmnopqrstuvwxyz0123456789'
  let out = `e2e-${tag}-`
  while (out.length < 43) out += alphabet[Math.floor(Math.random() * alphabet.length)]
  return out
}

const SESSION = newSession('owner')

async function withSession(page: Page, session: string) {
  await page.addInitScript(
    ([key, value]) => {
      try {
        window.localStorage.setItem(key, value)
      } catch {
        // storage blocked: the page then makes its own session, and the test would fail loudly
      }
    },
    [SESSION_KEY, session],
  )
}

type Created = { job_id: string; job_token: string }

/** One quick release as `session`, polled to `done` with its token. Returns its target ε. */
async function release(page: Page, session: string, eps: number) {
  const headers = { 'X-SynthProof-Session': session }
  const res = await page.request.post('/api/jobs', {
    headers,
    data: {
      dataset: '04_hr_employee_attrition',
      mechanism: 'independent',
      target_eps: eps,
      rows: 200,
      num_canaries: 4,
    },
  })
  expect(res.status(), await res.text()).toBe(202)
  const job = (await res.json()) as Created
  await expect
    .poll(
      async () => {
        const s = await page.request.get(`/api/jobs/${job.job_id}`, {
          headers: { ...headers, 'X-Job-Token': job.job_token },
        })
        return ((await s.json()) as { status: string }).status
      },
      { timeout: 150_000, intervals: [500, 1000] },
    )
    .toBe('done')
}

async function settled(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() =>
    document.getAnimations().every((a) => a.playState !== 'running' && !a.pending),
  )
}

async function seriousViolations(page: Page) {
  await settled(page)
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze()
  return violations
    .filter((v) => v.impact === 'serious' || v.impact === 'critical')
    .map((v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s), e.g. ${v.nodes[0]?.target.join(' ')}`)
}

async function noSidewaysScroll(page: Page) {
  await settled(page)
  const { scroll, client } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    client: document.documentElement.clientWidth,
  }))
  expect(scroll, 'the page scrolls sideways').toBeLessThanOrEqual(client)
}

const rows = (page: Page) => page.getByTestId('release-row')

async function openList(page: Page) {
  await page.goto('/#/releases')
  await expect(page.getByRole('heading', { level: 1, name: 'Releases' })).toBeVisible()
}

/** The two rows, opened and compared: the views every check below walks through. */
async function compareBoth(page: Page) {
  await openList(page)
  await expect(rows(page)).toHaveCount(2)
  for (const box of await page.getByRole('checkbox').all()) await box.check()
  await page.getByRole('button', { name: 'Compare the two selected' }).click()
  await expect(page.getByTestId('compare-table')).toBeVisible()
}

async function emptyFor(browser: Browser, session: string) {
  const context = await browser.newContext()
  const other = await context.newPage()
  await withSession(other, session)
  await openList(other)
  await expect(other.getByTestId('releases-empty')).toBeVisible()
  await expect(other.getByTestId('release-row')).toHaveCount(0)
  await context.close()
}

test.describe.configure({ mode: 'serial' })

test.describe('release history', () => {
  test.setTimeout(360_000)

  test.beforeAll(async ({ browser }) => {
    const context = await browser.newContext()
    const page = await context.newPage()
    await release(page, SESSION, 1)
    await release(page, SESSION, 2)
    await context.close()
  })

  test.beforeEach(async ({ page }) => {
    await withSession(page, SESSION)
  })

  test('lists both, reopens one with its channels, and downloads its CSV', async ({ page }) => {
    await openList(page)
    await expect(rows(page)).toHaveCount(2)
    // Inferred-domain demo table: kept in memory only, and the page says so.
    await expect(rows(page).first().getByTestId('memory-tag')).toBeVisible()

    await rows(page).first().getByRole('link', { name: /^Open/ }).click()
    await expect(page).toHaveURL(/#\/releases\/rel_[0-9a-f]{32}$/)
    await expect(page.getByTestId('channels-panel')).toBeVisible()
    await expect(page.getByRole('heading', { level: 2, name: /04_hr_employee_attrition/ })).toBeFocused()

    const columns = await page.getByTestId('preview-table').locator('thead th').allTextContents()
    expect(columns.length).toBeGreaterThan(0)
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Synthetic table (CSV)' }).click(),
    ])
    expect(download.suggestedFilename()).toMatch(/^rel_[0-9a-f]{32}_synthetic\.csv$/)
    const id = page.url().split('/').pop()
    expect(download.suggestedFilename()).toBe(`${id}_synthetic.csv`)
    const text = await readFile((await download.path())!, 'utf-8')
    expect(text.split(/\r?\n/)[0]).toBe(columns.join(','))
  })

  test("compare marks the ε rows 'differs'", async ({ page }) => {
    await compareBoth(page)
    for (const key of ['target', 'proved', 'charged']) {
      const row = page.locator(`[data-testid="compare-row"][data-row="${key}"]`)
      await expect(row).toHaveAttribute('data-differs', 'true')
      await expect(row.getByText('differs', { exact: true })).toBeVisible()
    }
    const same = page.locator('[data-testid="compare-row"][data-row="dataset"]')
    await expect(same).toHaveAttribute('data-differs', 'false')
  })

  test('axe finds no serious or critical violation, in light and dark mode', async ({ page }) => {
    for (const scheme of ['light', 'dark'] as const) {
      await page.emulateMedia({ colorScheme: scheme })
      await openList(page)
      await expect(rows(page)).toHaveCount(2)
      expect(await seriousViolations(page), `${scheme} list`).toEqual([])
      await rows(page).first().getByRole('link', { name: /^Open/ }).click()
      await expect(page.getByTestId('channels-panel')).toBeVisible()
      expect(await seriousViolations(page), `${scheme} release`).toEqual([])
      await compareBoth(page)
      expect(await seriousViolations(page), `${scheme} compare`).toEqual([])
    }
  })

  test.describe('at 375 px', () => {
    test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true })

    test('no sideways scroll on the list, a release or compare', async ({ page }) => {
      await openList(page)
      await expect(rows(page)).toHaveCount(2)
      await noSidewaysScroll(page)
      await rows(page).first().getByRole('link', { name: /^Open/ }).click()
      await expect(page.getByTestId('channels-panel')).toBeVisible()
      await noSidewaysScroll(page)
      await compareBoth(page)
      await noSidewaysScroll(page)
    })
  })

  test('a second browser with another session sees an empty list', async ({ browser }) => {
    await emptyFor(browser, newSession('other'))
  })
})
