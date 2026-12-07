import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'

/* The upload wizard, end to end against the real API (no mocks; see playwright.config.ts).
 *
 * A CSV whose income column holds the text code "N" goes through Door 2's wizard: the preview
 * flags the code, the code is declared missing, every domain is declared by hand, and a real
 * release is run on the upload. The signed sheet must then say `declared`, and the checker's
 * C3 row must not be a leak. A wizard that silently fell back to an inferred schema would make
 * that row read "leak · RB6".
 */
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

async function seriousViolations(page: Page) {
  await page.waitForLoadState('networkidle')
  await page.waitForFunction(() =>
    document.getAnimations().every((a) => a.playState !== 'running' && !a.pending),
  )
  const { violations } = await new AxeBuilder({ page }).withTags(WCAG).analyze()
  return violations
    .filter((v) => v.impact === 'serious' || v.impact === 'critical')
    .map((v) => `${v.id} (${v.impact}): ${v.nodes.length} node(s), e.g. ${v.nodes[0]?.target.join(' ')}`)
}

/** 400 rows; one income in 25 is the text code "N". Deterministic, so the run is repeatable. */
function table(): Buffer {
  const regions = ['east', 'west', 'north', 'south']
  const lines = ['age,income,region']
  for (let i = 0; i < 400; i++) {
    const income = i % 25 === 0 ? 'N' : String(1000 + ((i * 7919) % 150000))
    lines.push(`${18 + ((i * 37) % 70)},${income},${regions[i % 4]}`)
  }
  return Buffer.from(lines.join('\n') + '\n')
}

// Uploads are process-wide state on a reused server, so each run's file has its own name.
const NAME = `coded${Date.now().toString(36)}`

async function openWizard(page: Page) {
  await page.goto('/#/build')
  await page.getByRole('button', { name: 'Upload your own CSV' }).click()
  const wizard = page.getByTestId('upload-wizard')
  await wizard
    .getByLabel('CSV file')
    .setInputFiles({ name: `${NAME}.csv`, mimeType: 'text/csv', buffer: table() })
  await expect(wizard.getByTestId('preview-rows')).toBeVisible()
  return wizard
}

test.describe('upload wizard', () => {
  test('flags the text code, declares the domain, and the release signs "declared"', async ({
    page,
  }) => {
    const wizard = await openWizard(page)
    await expect(wizard.getByRole('alert').filter({ hasText: 'Column income' })).toContainText('"N"')
    expect(await seriousViolations(page)).toEqual([])

    const next = wizard.getByRole('button', { name: 'Next →' })
    await next.click()
    // The coded column has no default reading: Next does not move on until one is chosen.
    await next.click()
    await expect(wizard.getByTestId('upload-step-title')).toContainText('2. Columns')
    await wizard.getByTestId('column-income').getByText(/treat "N" as missing/).click()
    await next.click()
    await expect(wizard.getByTestId('upload-step-title')).toContainText('3. Domain')

    const age = wizard.getByTestId('domain-age')
    await age.getByLabel('Public lower bound').fill('0')
    await age.getByLabel('Public upper bound').fill('120')
    const income = wizard.getByTestId('domain-income')
    await income.getByLabel('Public lower bound').fill('0')
    await income.getByLabel('Public upper bound').fill('200000')
    await wizard
      .getByTestId('domain-region')
      .getByLabel(/Public categories/)
      .fill('east, west, north, south')
    expect(await seriousViolations(page)).toEqual([])
    await next.click()

    await expect(wizard.getByTestId('signs')).toHaveText('declared')
    await expect(wizard.locator('[data-channel="C3"]')).toContainText('inside')
    await wizard.getByRole('button', { name: 'Upload with this schema' }).click()

    // The wizard closes and the upload is the chosen dataset, tagged with its domain source.
    await expect(page.getByTestId('upload-wizard')).toHaveCount(0)
    const chosen = page.getByRole('radio', { name: new RegExp(`^${NAME}\\b`) })
    await expect(chosen).toBeChecked()
    await expect(chosen).toHaveAccessibleName(/declared/)

    // A real release on the upload: the signed sheet's C3 is not a leak.
    const steps = page.getByRole('navigation', { name: 'Release steps' })
    await steps.getByRole('button').nth(2).click()
    await page.getByRole('button', { name: 'Run the release' }).click()
    await expect(page.getByText(/Released and signed/)).toBeVisible({ timeout: 150_000 })
    await page.getByRole('button', { name: 'Next →' }).click()
    const c3 = page.getByTestId('channels-panel').locator('[data-channel="C3"]')
    await expect(c3).toBeVisible()
    await expect(c3).not.toContainText('leak')
    await expect(c3).toContainText('declared')
  })

  test('leaving the schema inferred is flagged as a leak before anything is sent', async ({
    page,
  }) => {
    const wizard = await openWizard(page)
    const next = wizard.getByRole('button', { name: 'Next →' })
    await next.click()
    await wizard.getByTestId('column-income').getByText(/treat "N" as missing/).click()
    await next.click()
    await wizard.getByText(/leave inferred/).click()
    await expect(wizard.getByTestId('inferred-warning')).toContainText('flags this as a leak')
    await next.click()
    await expect(wizard.getByTestId('signs')).toHaveText('inferred-nonprivate')
    await expect(wizard.locator('[data-channel="C3"]')).toContainText('leak')
  })

  test('a DP-estimated upload is priced again on Set privacy, at the ε the release runs at', async ({
    page,
  }) => {
    // Finding 3 (workflow 1): the wizard priced the domain at the ε it opened with, before
    // Set privacy exists, and nothing compared the threshold with the rows the release fits on.
    const wizard = await openWizard(page)
    const next = wizard.getByRole('button', { name: 'Next →' })
    await next.click()
    await wizard.getByTestId('column-income').getByText(/treat "N" as missing/).click()
    await next.click()
    const age = wizard.getByTestId('domain-age')
    await age.getByLabel('Public lower bound').fill('0')
    await age.getByLabel('Public upper bound').fill('120')
    const income = wizard.getByTestId('domain-income')
    await income.getByLabel('Public lower bound').fill('0')
    await income.getByLabel('Public upper bound').fill('200000')
    await wizard.getByTestId('domain-region').getByText('DP-estimate').click()
    await expect(wizard.getByTestId('passing-categories')).toContainText('at most')
    await next.click()
    await expect(wizard.getByTestId('signs')).toHaveText('dp-estimated')
    await wizard.getByRole('button', { name: 'Upload with this schema' }).click()
    await expect(page.getByTestId('upload-wizard')).toHaveCount(0)

    await page.getByRole('button', { name: 'Next →' }).click()
    const panel = page.getByTestId('privacy-domain-cost')
    const passing = panel.getByTestId('passing-categories')
    await expect(passing).toContainText('at most')
    const before = await passing.textContent()
    await page.getByLabel(/Epsilon/).fill('5')
    await expect(page.getByTestId('eps-value')).toHaveText('8')
    await expect(passing).not.toHaveText(before ?? '')
    expect(await seriousViolations(page)).toEqual([])
  })

  test('fits a phone screen', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 })
    const wizard = await openWizard(page)
    await wizard.getByRole('button', { name: 'Next →' }).click()
    const { scroll, client } = await page.evaluate(() => ({
      scroll: document.documentElement.scrollWidth,
      client: document.documentElement.clientWidth,
    }))
    expect(scroll, 'the page scrolls sideways').toBeLessThanOrEqual(client)
  })
  test('passes the accessibility checks in dark mode', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' })
    const wizard = await openWizard(page)
    const next = wizard.getByRole('button', { name: 'Next →' })
    await next.click()
    await wizard.getByTestId('column-income').getByText(/treat "N" as missing/).click()
    await next.click()
    await wizard.getByTestId('domain-region').getByText('DP-estimate').click()
    await expect(wizard.getByTestId('domain-cost')).toContainText('ε =')
    expect(await seriousViolations(page)).toEqual([])
  })

  test('the console drop zone opens the same wizard on the chosen file', async ({ page }) => {
    await page.goto('/#/console')
    await expect(page.locator('#dataset-select')).toBeVisible()
    await page
      .locator('input[type="file"][accept=".csv,text/csv"]')
      .first()
      .setInputFiles({ name: `${NAME}-console.csv`, mimeType: 'text/csv', buffer: table() })
    const wizard = page.getByTestId('upload-wizard')
    await expect(wizard.getByTestId('preview-rows')).toContainText('400')
    await expect(wizard.getByRole('alert').filter({ hasText: 'Column income' })).toBeVisible()
  })
})
