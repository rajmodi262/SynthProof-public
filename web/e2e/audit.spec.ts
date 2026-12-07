import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

/* Door 4, "Audit a release" (E05, U03), end to end against the real API (no mocks).
 *
 * The fixtures are invented (no real person): a source of 80 rows in which one person holds a
 * unique income maximum (987654.321), a release that copies that maximum and the row count, and
 * an unsigned data sheet that publishes its seed (unsigned so that no high-entropy key sits in the
 * repository for the secret scanner; the signed case is covered by vitest and pytest). The spec drags all three into the form and checks
 * that the response never carries the private maximum, that the page reports the C4 seed leak,
 * the exact row count and the rare maximum (with the threshold read from the response, not typed),
 * and that the page passes axe in light and dark mode and fits a phone.
 */
const HERE = path.dirname(fileURLToPath(import.meta.url))
const FIXTURE = (name: string) => path.join(HERE, 'fixtures', name)
const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

const RELEASE = 'The release (CSV, required)'
const SHEET = 'Its data sheet (JSON, optional)'
const SOURCE = 'The source table (CSV, optional: only if you hold it)'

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

/** Fills the form with all three fixtures, submits, and returns the response body as text. */
async function auditAll(page: Page): Promise<{ text: string; threshold: number }> {
  await page.goto('/#/audit')
  await expect(page.getByRole('heading', { level: 1, name: 'Audit a release' })).toBeVisible()
  const submit = page.getByRole('button', { name: 'Audit this release' })
  await expect(submit).toBeDisabled()
  await page.getByLabel(RELEASE).setInputFiles(FIXTURE('ext_release.csv'))
  await page.getByLabel(SHEET).setInputFiles(FIXTURE('ext_sheet.json'))
  await page.getByLabel(SOURCE).setInputFiles(FIXTURE('ext_source.csv'))
  await expect(submit).toBeEnabled()
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/api/audit/external')),
    submit.click(),
  ])
  expect(response.status()).toBe(200)
  const text = await response.text()
  const threshold = (JSON.parse(text) as { source: { rare_threshold: number } }).source
    .rare_threshold
  await expect(page.getByRole('heading', { level: 2, name: 'Audit report' })).toBeFocused()
  return { text, threshold }
}

test.describe('Door 4: audit a release someone else made', () => {
  test('reports the seed, the row count and the rare maximum, and never the private value', async ({
    page,
  }) => {
    const { text, threshold } = await auditAll(page)
    expect(text).not.toContain('987654')

    const report = page.getByTestId('audit-report')
    await expect(report).not.toContainText('987654')
    // What the data sheet says: no signature, and the C4 seed leak.
    await expect(report.getByTestId('sheet-signature')).toContainText('Signature: absent')
    const c4 = report.locator('li[data-channel="C4"]')
    await expect(c4).toBeVisible()
    await expect(c4).toContainText('leak')
    // Against the source: the exact row count and the rare maximum, by column and side.
    await expect(report.getByTestId('row-count')).toContainText('exactly as many rows')
    const rare = report.locator('[data-testid="extreme"][data-rare="true"]')
    await expect(rare).toHaveCount(1)
    await expect(rare).toContainText('income: the source maximum is reproduced')
    await expect(rare).toContainText(`at most ${threshold} people`)
    // Its limits.
    await expect(report.getByTestId('chance-note')).toContainText('No chance control')
  })

  test('the plain-English toggle rewords the report', async ({ page }) => {
    await auditAll(page)
    await page.getByRole('button', { name: /plain english/i }).click()
    await expect(page.getByRole('heading', { level: 2, name: 'What the check found' })).toBeVisible()
    await expect(page.getByTestId('row-count')).toContainText('exactly as many rows as your table')
  })

  test('every boundary finding is listed, the sheet ε is called declared, and a stale report comes down', async ({
    page,
  }) => {
    // The committed sheet plus an unkeyed fingerprint and a contribution bound of 3: the server
    // answers RB3 (leak) and RB7, which no channel row carries (F3 review).
    const sheet = JSON.parse(readFileSync(FIXTURE('ext_sheet.json'), 'utf-8')) as Record<
      string,
      unknown
    >
    Object.assign(sheet, {
      fingerprint_scheme: 'sha256',
      input_fingerprint: 'ab'.repeat(32),
      contribution_bound: 3,
    })
    await page.goto('/#/audit')
    await page.getByLabel(RELEASE).setInputFiles(FIXTURE('ext_release.csv'))
    await page.getByLabel(SHEET).setInputFiles({
      name: 'ext_sheet_rb3.json',
      mimeType: 'application/json',
      buffer: Buffer.from(JSON.stringify(sheet)),
    })
    await page.getByLabel(SOURCE).setInputFiles(FIXTURE('ext_source.csv'))
    await page.getByRole('button', { name: 'Audit this release' }).click()
    const report = page.getByTestId('audit-report')
    const rb3 = report.locator('[data-testid="boundary-finding"][data-code="RB3"]')
    await expect(rb3).toHaveAttribute('data-in-channel', 'false')
    await expect(rb3).toContainText('leak · RB3 · fingerprint_scheme')
    await expect(report.locator('[data-testid="boundary-finding"][data-code="RB7"]')).toBeVisible()
    const panel = report.getByTestId('channels-panel')
    await expect(panel).toContainText('The sheet declares ε = 1.00; SynthProof did not prove it')
    await expect(panel).not.toContainText('Proved ε')

    // Removing the source leaves no report describing files that are no longer chosen.
    await page.getByRole('button', { name: 'Remove ext_source.csv' }).click()
    await expect(page.getByTestId('audit-report')).toHaveCount(0)
  })

  test('a release alone is audited, and says it was not compared with a source', async ({ page }) => {
    await page.goto('/#/audit')
    await page.getByLabel(RELEASE).setInputFiles(FIXTURE('ext_release.csv'))
    await page.getByRole('button', { name: 'Audit this release' }).click()
    const report = page.getByTestId('audit-report')
    await expect(report).toContainText('No source table was given')
    await expect(report).toContainText('No data sheet was given')
  })

  test('a server refusal is shown in an alert, without the file', async ({ page }) => {
    await page.goto('/#/audit')
    await page.getByLabel(RELEASE).setInputFiles({
      name: 'not-a-table.bin',
      mimeType: 'application/octet-stream',
      buffer: Buffer.from('ZZ_PRIVATE_ZZ'),
    })
    await page.getByRole('button', { name: 'Audit this release' }).click()
    const alert = page.getByRole('alert')
    await expect(alert).toContainText('The release must be a .csv file.')
    await expect(alert).not.toContainText('ZZ_PRIVATE_ZZ')
  })
})

test.describe('Door 4: accessibility and layout', () => {
  test('no serious WCAG violations, before and after a report', async ({ page }) => {
    await page.goto('/#/audit')
    await expect(page.getByRole('heading', { level: 1, name: 'Audit a release' })).toBeVisible()
    expect(await seriousViolations(page)).toEqual([])
    await auditAll(page)
    expect(await seriousViolations(page)).toEqual([])
  })

  test('nor in dark mode', async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'dark' })
    await auditAll(page)
    expect(await seriousViolations(page)).toEqual([])
  })

  test.describe('at 375 px', () => {
    test.use({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true })

    test('the form and the report fit the screen', async ({ page }) => {
      await page.goto('/#/audit')
      await noHorizontalOverflow(page)
      await auditAll(page)
      await noHorizontalOverflow(page)
      const box = await page.getByRole('button', { name: 'Audit this release' }).boundingBox()
      expect(box).not.toBeNull()
      expect(box!.x + box!.width).toBeLessThanOrEqual(375)
    })
  })
})
