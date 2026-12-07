import AxeBuilder from '@axe-core/playwright'
import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

/* The real-releases page (U04), end to end against the real API (no mocks).
 *
 * Every figure on the page must be the API's own: the spec reads GET /api/alice/real-releases and
 * checks each per-algorithm row and each seed range on the page against it, so a typed-in or
 * stale figure fails here. Then: axe in light and dark mode, no sideways scroll at phone width,
 * and the two ways in (the landing page's Evidence link and the Catch Alice finale's card).
 */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

type KOfN = { k: number; n: number }
type Evidence = {
  dp_releases: number
  per_algorithm: {
    library: string
    algorithm: string
    releases: number
    row_count_exact: KOfN
    rare_extreme: KOfN
    chance_rare: KOfN
  }[]
  repro_seeds: null | {
    seeds: number
    arms: {
      arm: string
      epsilon: number
      runs: number
      singletons_released_min: number
      singletons_released_max: number
      singletons: number
      max_released: KOfN
    }[]
  }
}

async function evidence(request: APIRequestContext): Promise<Evidence> {
  const res = await request.get('/api/alice/real-releases')
  expect(res.status(), 'the server has the committed CRC result files').toBe(200)
  return (await res.json()) as Evidence
}

const kn = (x: KOfN) => `${x.k} of ${x.n}`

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

async function openPage(page: Page) {
  await page.goto('/#/real-releases')
  await expect(page.getByRole('heading', { level: 1, name: 'Real releases, audited' })).toBeVisible()
}

test.describe('the real-releases page', () => {
  test('every algorithm row and seed range is the API value', async ({ page, request }) => {
    const ev = await evidence(request)
    expect(ev.per_algorithm.length).toBeGreaterThan(0)
    await openPage(page)

    const rows = page.getByTestId('algo-row')
    await expect(rows).toHaveCount(ev.per_algorithm.length)
    for (const [i, r] of ev.per_algorithm.entries()) {
      const row = rows.nth(i)
      await expect(row.locator('[data-cell="library"]')).toHaveText(r.library)
      await expect(row.locator('[data-cell="algorithm"]')).toHaveText(r.algorithm)
      await expect(row.locator('[data-cell="releases"]')).toHaveText(String(r.releases))
      await expect(row.locator('[data-cell="row_count_exact"]')).toHaveText(kn(r.row_count_exact))
      await expect(row.locator('[data-cell="rare_extreme"]')).toHaveText(kn(r.rare_extreme))
      await expect(row.locator('[data-cell="chance_rare"]')).toHaveText(kn(r.chance_rare))
    }

    const seeds = ev.repro_seeds
    expect(seeds, 'the committed seeds file is served').not.toBeNull()
    await expect(page.getByRole('heading', { name: `The reproduction, over ${seeds!.seeds} seeds` })).toBeVisible()
    const arms = page.getByTestId('seed-range')
    await expect(arms).toHaveCount(seeds!.arms.length)
    for (const [i, a] of seeds!.arms.entries()) {
      const range =
        a.singletons_released_min === a.singletons_released_max
          ? `${a.singletons_released_min}`
          : `${a.singletons_released_min}–${a.singletons_released_max}`
      await expect(arms.nth(i)).toHaveText(
        `released ${range} of ${a.singletons} one-person incomes over ${a.runs} run${a.runs === 1 ? '' : 's'}; the largest income in ${a.max_released.k} of ${a.max_released.n}`,
      )
    }

    await expect(page.getByText('Post hoc (amendment A1): exploratory, not a tested prediction')).toBeVisible()
    await expect(page.getByText(new RegExp(`measured in ${ev.dp_releases} differentially private releases`))).toBeVisible()
  })

  test('axe finds no serious or critical violation, in light and dark mode', async ({ page }) => {
    for (const scheme of ['light', 'dark'] as const) {
      await page.emulateMedia({ colorScheme: scheme })
      await openPage(page)
      await expect(page.getByTestId('algo-row').first()).toBeVisible()
      expect(await seriousViolations(page), `${scheme} mode`).toEqual([])
    }
  })

  // axe rates heading-order as moderate, so the serious/critical filter above cannot see it.
  test('headings never skip a level, and the card quotes no single seeded run', async ({
    page,
    request,
  }) => {
    const ev = await evidence(request)
    await openPage(page)
    await expect(page.getByTestId('algo-row').first()).toBeVisible()
    await settled(page)
    const { violations } = await new AxeBuilder({ page }).withRules(['heading-order']).analyze()
    expect(violations.map((v) => v.nodes.map((n) => n.target.join(' ')))).toEqual([])
    const levels = await page
      .locator('main')
      .locator('h1, h2, h3, h4, h5, h6')
      .evaluateAll((hs) => hs.map((h) => Number(h.tagName[1])))
    expect(levels[0]).toBe(1)
    for (let i = 1; i < levels.length; i++) {
      expect(levels[i] - levels[i - 1], `levels ${levels.join(',')}`).toBeLessThanOrEqual(1)
    }
    if (ev.repro_seeds) {
      // The seed section says its ranges are the figures to quote; the card must not quote a run.
      await expect(page.getByTestId('crc-repro')).toHaveCount(0)
      await expect(page.getByTestId('crc-repro-seeds')).toContainText(
        `over ${ev.repro_seeds.seeds} seeds: the ranges are below`,
      )
    }
  })

  test.describe('at 375 px', () => {
    test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true })

    test('no sideways scroll, and the rows are stacked cards', async ({ page, request }) => {
      const ev = await evidence(request)
      await openPage(page)
      await expect(page.getByTestId('algo-card')).toHaveCount(ev.per_algorithm.length)
      await expect(page.getByTestId('algo-card').first()).toBeVisible()
      await expect(page.getByTestId('algo-row').first()).toBeHidden()
      await settled(page)
      const { scroll, client } = await page.evaluate(() => ({
        scroll: document.documentElement.scrollWidth,
        client: document.documentElement.clientWidth,
      }))
      expect(scroll, 'the page scrolls sideways').toBeLessThanOrEqual(client)
    })
  })
})

test.describe('the ways in', () => {
  test("the landing page's Evidence link lands on the page", async ({ page }) => {
    await page.goto('/')
    const nav = page.getByRole('navigation', { name: 'Evidence' })
    await nav.getByRole('link', { name: /releases made by others/ }).click()
    await expect(page).toHaveURL(/#\/real-releases$/)
    await expect(page.getByRole('heading', { level: 1, name: 'Real releases, audited' })).toBeVisible()
  })

  test("the Catch Alice finale's card links to the page", async ({ page, request }) => {
    const ev = await evidence(request)
    await page.goto('/#/alice')
    await page.getByRole('button', { name: /Start round 1/ }).click()
    // Any guess moves the game on; the finale is what is under test here, not the rounds.
    for (const n of [1, 2, 3, 4]) {
      await expect(page.getByText(`Round ${n} of 5`)).toBeVisible()
      await page.getByRole('group', { name: 'Your guess' }).getByRole('button', { name: 'Alice is IN' }).click()
      await expect(page.getByTestId('verdict')).toBeVisible()
      await page.getByRole('button', { name: n === 4 ? /Next: the accuracy score/ : 'Next round →' }).click()
    }
    await expect(page.getByText('Round 5 of 5')).toBeVisible()
    await page.getByRole('button', { name: /See what the checker said/ }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Same proof, every time' })).toBeVisible()

    const link = page.getByTestId('real-releases-link')
    await expect(link).toHaveAttribute('href', '#/real-releases')
    await expect(link).toHaveText(
      ev.repro_seeds
        ? `Every algorithm and the ${ev.repro_seeds.seeds}-seed reproduction →`
        : 'Every algorithm →',
    )
    await link.click()
    await expect(page).toHaveURL(/#\/real-releases$/)
    await expect(page.getByRole('heading', { level: 1, name: 'Real releases, audited' })).toBeVisible()
    await expect(page.getByTestId('algo-row')).toHaveCount(ev.per_algorithm.length)
  })
})
