import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

/* The four doors, end to end against the real API (no mocks; see playwright.config.ts).
 *
 * Landing (/) -> Door 1 Catch Alice (#/alice) -> Door 2 Build a release (#/build) -> Door 3 the
 * expert console (#/console) -> Door 4 Audit a release (#/audit; played in audit.spec.ts). The
 * Catch Alice rounds are PLAYED: rounds 2-4 are won the way an attacker would win them, by
 * reading only what the page shows (the published row count, the published age range, the seed
 * replay), so a pass means the leak each round teaches is real on the live server, not just that
 * the buttons click. Round 1 (the table alone) is a coin toss and only has to produce a verdict.
 */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

// axe measures colours as rendered, so a card caught mid fade-in reads as low contrast. Wait for
// the page's requests and every running animation to finish before measuring.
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

async function noHorizontalOverflow(page: Page) {
  const { scroll, client } = await page.evaluate(() => ({
    scroll: document.documentElement.scrollWidth,
    client: document.documentElement.clientWidth,
  }))
  expect(scroll, 'the page scrolls sideways').toBeLessThanOrEqual(client)
}

const DOORS = [
  { name: /Catch Alice/, hash: '#/alice', lands: /Catch Alice/ },
  { name: /Build a release/, hash: '#/build', lands: /Build a release/ },
  { name: /Expert console/, hash: '#/console', lands: null },
  { name: /Audit a release/, hash: '#/audit', lands: /Audit a release/ },
] as const

// ------------------------------------------------------------------------------------- landing

test.describe('landing: every door is reachable', () => {
  test('the landing page lists the four doors', async ({ page }) => {
    await page.goto('/')
    const nav = page.getByRole('navigation', { name: 'Ways in' })
    await expect(nav.getByRole('link')).toHaveCount(DOORS.length)
    for (const d of DOORS) {
      await expect(nav.getByRole('link', { name: d.name })).toHaveAttribute('href', d.hash)
    }
  })

  for (const d of DOORS) {
    test(`clicking "${d.name.source}" opens ${d.hash}`, async ({ page }) => {
      await page.goto('/')
      await page.getByRole('navigation', { name: 'Ways in' }).getByRole('link', { name: d.name }).click()
      await expect(page).toHaveURL(new RegExp(`${d.hash.replace('/', '\\/')}$`))
      if (d.lands) {
        await expect(page.getByRole('heading', { level: 1, name: d.lands })).toBeVisible()
      } else {
        await expect(page.getByRole('button', { name: /Run release & compute proof/i }).first()).toBeVisible()
      }
    })
  }

  test('the doors link back to the landing page', async ({ page }) => {
    for (const hash of ['#/alice', '#/build', '#/audit']) {
      await page.goto(`/${hash}`)
      await page.getByRole('link', { name: /all doors/i }).first().click()
      await expect(page.getByRole('navigation', { name: 'Ways in' })).toBeVisible()
    }
  })

  test('an unknown route falls back to the landing page', async ({ page }) => {
    await page.goto('/#/no-such-door')
    await expect(page.getByRole('navigation', { name: 'Ways in' })).toBeVisible()
  })
})

// ---------------------------------------------------------------------------------- Catch Alice

async function guess(page: Page, world: 'in' | 'out') {
  await page.getByRole('group', { name: 'Your guess' }).getByRole('button', {
    name: world === 'in' ? 'Alice is IN' : 'Alice is OUT',
  }).click()
  const verdict = page.getByTestId('verdict')
  await expect(verdict).toBeVisible()
  // The verdict fades in; wait for it to settle so axe measures the colours at rest.
  await expect(verdict).toHaveCSS('opacity', '1')
  return verdict
}

async function publishedCard(page: Page, label: string) {
  const card = page.getByTestId('published-channels').locator('div', { hasText: label }).last()
  await expect(card).toBeVisible()
  return card
}

async function playRound(page: Page, n: number, read: () => Promise<'in' | 'out'>) {
  await expect(page.getByText(`Round ${n} of 5`)).toBeVisible()
  await expect(page.getByRole('group', { name: 'Your guess' })).toBeVisible()
  const world = await read()
  const verdict = await guess(page, world)
  await expect(verdict).toContainText('Right.')
  await expect(verdict).toContainText(`Alice was ${world === 'in' ? 'IN' : 'OUT'}`)
}

test.describe('Door 1: Catch Alice, played end to end', () => {
  test('all five rounds, against live releases, to the finale', async ({ page }) => {
    await page.goto('/#/alice')
    await expect(page.getByRole('heading', { level: 1, name: 'Catch Alice' })).toBeVisible()
    await expect(page.getByRole('figure', { name: "Alice's record" }).first()).toBeVisible()
    await page.getByRole('button', { name: /Start round 1/ }).click()

    // Round 1: the table alone. Any guess gets a verdict; the robot runs a live simulation.
    await expect(page.getByText('Round 1 of 5')).toBeVisible()
    await expect(page.getByTestId('look-alikes')).toBeVisible()
    await expect(page.getByTestId('published-channels')).toHaveCount(0)
    const first = await guess(page, 'in')
    await expect(first).toContainText(/Right\.|Wrong\./)
    await expect(first).toContainText('What settled it: the synthetic table')
    await expect(page.getByTestId('tally')).toContainText('of 1 right')
    await page.getByTestId('robot').getByRole('button', { name: /Let a robot attack/ }).click()
    await expect(page.getByTestId('robot-rate')).toBeVisible({ timeout: 60_000 })
    await page.getByRole('button', { name: 'Next round →' }).click()

    // Round 2: the exact row count settles it.
    await playRound(page, 2, async () => {
      const card = await publishedCard(page, 'Number of people in the training data')
      const text = await card.innerText()
      const shown = Number(text.match(/training data\s+(\d+)/)?.[1])
      const withAlice = Number(text.match(/With Alice the training data has (\d+)/)?.[1])
      expect(Number.isFinite(shown) && Number.isFinite(withAlice)).toBe(true)
      return shown === withAlice ? 'in' : 'out'
    })
    await page.getByRole('button', { name: 'Next round →' }).click()

    // Round 3: the age range read from the data settles it (Alice is the oldest person).
    await playRound(page, 3, async () => {
      const card = await publishedCard(page, 'Age range, read from the real people')
      const text = await card.innerText()
      const max = Number(text.match(/[–-]\s*([\d.]+)/)?.[1])
      const alice = Number(text.match(/Alice is ([\d.]+)/)?.[1])
      expect(Number.isFinite(max) && Number.isFinite(alice)).toBe(true)
      return max === alice ? 'in' : 'out'
    })
    await page.getByRole('button', { name: 'Next round →' }).click()

    // Round 4: the seed. Rebuild both worlds and see which reproduces the release.
    await expect(page.getByText('Round 4 of 5')).toBeVisible()
    await page.getByTestId('replay').getByRole('button', { name: /Rebuild both worlds with seed \d+/ }).click()
    const matched = page.getByTestId('replay').locator('[data-match="true"]')
    await expect(matched).toHaveCount(1, { timeout: 60_000 })
    const world = (await matched.getAttribute('data-world')) as 'in' | 'out'
    expect(['in', 'out']).toContain(world)
    const fourth = await guess(page, world)
    await expect(fourth).toContainText('Right.')
    await expect(fourth).toContainText('What settled it: the seed')
    await page.getByRole('button', { name: /Next: the accuracy score/ }).click()

    // Round 5: the holdout score, measured in the committed audits; then the finale.
    await expect(page.getByText('Round 5 of 5')).toBeVisible()
    await page.getByRole('button', { name: /See what the checker said/ }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Same proof, every time' })).toBeVisible()
    await expect(page.getByTestId('checker-record')).toBeVisible()
    const next = page.getByRole('navigation', { name: 'Where next' })
    await expect(next.getByRole('link', { name: /Build a release/ })).toHaveAttribute('href', '#/build')
  })

  test('"Try another release" draws a fresh release in the same round', async ({ page }) => {
    await page.goto('/#/alice')
    await page.getByRole('button', { name: /Start round 1/ }).click()
    await guess(page, 'out')
    await page.getByRole('button', { name: 'Try another release' }).click()
    await expect(page.getByTestId('verdict')).toHaveCount(0)
    await guess(page, 'in')
    await expect(page.getByTestId('tally')).toContainText('of 2 right')
  })
})

// ------------------------------------------------------------------------- Build a release

function channel(page: Page, id: string) {
  return page.locator(`li[data-channel="${id}"]`)
}

async function choose(page: Page, legend: string | RegExp, option: string) {
  await page.getByRole('group', { name: legend }).getByText(option, { exact: true }).click()
}

test.describe('Door 2: the release builder', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/#/build')
    await expect(page.getByRole('heading', { level: 1, name: 'Build a release' })).toBeVisible()
    await expect(page.getByTestId('headline')).toContainText(/leak/)
  })

  // Each switch, flipped both ways, changes the live checker's verdict for its own channel.
  const SWITCHES = [
    { legend: 'Row count', id: 'C2', open: 'exact count', closed: 'declared in advance' },
    { legend: 'Column bounds', id: 'C3', open: 'read from the data', closed: 'declared schema' },
    { legend: 'Random seed', id: 'C4', open: 'published', closed: 'withheld' },
  ]

  for (const s of SWITCHES) {
    test(`"${s.legend}" changes the verdict for ${s.id}`, async ({ page }) => {
      await choose(page, s.legend, s.open)
      await expect(channel(page, s.id)).toHaveAttribute('data-verdict', 'leak')
      await choose(page, s.legend, s.closed)
      await expect(channel(page, s.id)).not.toHaveAttribute('data-verdict', 'leak')
      await choose(page, s.legend, s.open)
      await expect(channel(page, s.id)).toHaveAttribute('data-verdict', 'leak')
    })
  }

  test('publishing a score, then labelling it, changes its verdict', async ({ page }) => {
    await choose(page, /\(TSTR\)/, 'publish')
    const c7 = channel(page, 'C7')
    await expect(c7).toBeVisible()
    await choose(page, 'Label the scores in the sheet', 'no label')
    const unlabelled = await c7.getAttribute('data-verdict')
    await choose(page, 'Label the scores in the sheet', 'labelled outside ε')
    await expect(c7).not.toHaveAttribute('data-verdict', unlabelled ?? '')
  })

  test('the headline counts the leaks the switches open', async ({ page }) => {
    const leaks = async () =>
      Number((await page.getByTestId('headline').innerText()).match(/(\d+) leaks?/)?.[1])
    for (const s of SWITCHES) await choose(page, s.legend, s.closed)
    for (const s of SWITCHES) await expect(channel(page, s.id)).not.toHaveAttribute('data-verdict', 'leak')
    await expect(page.getByTestId('headline')).toContainText(/leak/)
    const closed = await leaks()
    for (const s of SWITCHES) await choose(page, s.legend, s.open)
    for (const s of SWITCHES) await expect(channel(page, s.id)).toHaveAttribute('data-verdict', 'leak')
    await expect.poll(leaks).toBeGreaterThanOrEqual(closed + SWITCHES.length)
  })

  test('presets set the switches', async ({ page }) => {
    const presets = page.getByRole('group', { name: 'Presets' }).getByRole('button')
    const n = await presets.count()
    expect(n).toBeGreaterThan(0)
    for (let i = 0; i < n; i++) {
      await presets.nth(i).click()
      await expect(presets.nth(i)).toHaveAttribute('aria-pressed', 'true')
    }
  })
})

// ------------------------------------------------------------------------------ accessibility

test.describe('accessibility of the doors', () => {
  test('landing', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('navigation', { name: 'Ways in' })).toBeVisible()
    expect(await seriousViolations(page)).toEqual([])
  })

  test('Catch Alice: intro, a round with its verdict, and the replay', async ({ page }) => {
    await page.goto('/#/alice')
    await expect(page.getByRole('button', { name: /Start round 1/ })).toBeEnabled()
    expect(await seriousViolations(page)).toEqual([])
    await page.getByRole('button', { name: /Start round 1/ }).click()
    await guess(page, 'in')
    expect(await seriousViolations(page)).toEqual([])
  })

  test('Build a release', async ({ page }) => {
    await page.goto('/#/build')
    await expect(page.getByTestId('headline')).toContainText(/leak/)
    expect(await seriousViolations(page)).toEqual([])
  })

  test('in dark mode', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' })
    const ready: Record<string, () => Promise<void>> = {
      '': () => expect(page.getByRole('navigation', { name: 'Ways in' })).toBeVisible(),
      '#/alice': () => expect(page.getByRole('button', { name: /Start round 1/ })).toBeEnabled(),
      '#/build': () => expect(page.getByTestId('headline')).toContainText(/leak/),
    }
    for (const [hash, isReady] of Object.entries(ready)) {
      await page.goto(`/${hash}`)
      await isReady()
      expect(await seriousViolations(page), `dark mode ${hash || '/'}`).toEqual([])
    }
  })
})

// ------------------------------------------------------------------------------- phone width

test.describe('at 375 px', () => {
  test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true })

  test('landing: no sideways scroll, every door on screen', async ({ page }) => {
    await page.goto('/')
    await noHorizontalOverflow(page)
    for (const d of DOORS) {
      const box = await page.getByRole('link', { name: d.name }).boundingBox()
      expect(box).not.toBeNull()
      expect(box!.x).toBeGreaterThanOrEqual(0)
      expect(box!.x + box!.width).toBeLessThanOrEqual(375)
    }
  })

  test('Catch Alice: a round is playable by tap', async ({ page }) => {
    await page.goto('/#/alice')
    await noHorizontalOverflow(page)
    await page.getByRole('button', { name: /Start round 1/ }).tap()
    await expect(page.getByRole('group', { name: 'Your guess' })).toBeVisible()
    await noHorizontalOverflow(page)
    await page.getByRole('button', { name: 'Alice is OUT' }).tap()
    await expect(page.getByTestId('verdict')).toBeVisible()
    await noHorizontalOverflow(page)
  })

  test('Build a release: switches work and nothing overflows', async ({ page }) => {
    await page.goto('/#/build')
    await expect(page.getByTestId('headline')).toContainText(/leak/)
    await noHorizontalOverflow(page)
    await page.getByRole('group', { name: 'Random seed' }).getByText('published', { exact: true }).tap()
    await expect(channel(page, 'C4')).toHaveAttribute('data-verdict', 'leak')
    await noHorizontalOverflow(page)
  })
})
