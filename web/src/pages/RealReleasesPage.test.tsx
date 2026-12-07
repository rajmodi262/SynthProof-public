/* The real-releases page (U04). Every figure must come from GET /api/alice/real-releases, so the
 * fixture's numbers are deliberately NOT the committed ones: a test that passes here cannot be
 * reading a figure typed into the page. The post-hoc rows must say they are post hoc, and a
 * server without the result files gets a status message, not a blank page.
 */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AliceApiError, aliceApi, type CrcEvidence } from '@/pages/alice/api'
import { RealReleasesPage } from './RealReleasesPage'

// Keep the real AliceApiError class; only the network call is replaced.
vi.mock('@/pages/alice/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/pages/alice/api')>()),
  aliceApi: { realReleases: vi.fn() },
}))
const api = vi.mocked(aliceApi)

const EV: CrcEvidence = {
  dp_releases: 9,
  libraries: 2,
  algorithms: 2,
  row_count_exact: { k: 4, n: 9 },
  seed_stated: { k: 0, n: 9 },
  chance_rare: { k: 1, n: 9 },
  predictions: [
    { id: 'Q1', text: 'first fixture prediction', held: false },
    { id: 'Q2', text: 'second fixture prediction', held: true },
  ],
  income_copying_post_hoc: [
    { algorithm: 'libA / algoX', copying: 5, with_income: 6, epsilons: [2, 20], singletons_max: 33 },
  ],
  repro_library: 'somelib 9.9',
  repro_default: [{ epsilon: 2, singletons_released: 12, singletons: 40, max_released: true }],
  repro_fix: [{ epsilon: 2, singletons_released: 0, singletons: 40, max_released: false }],
  sources: ['results/crc/a.json', 'results/crc/b.json'],
  per_algorithm: [
    {
      library: 'libA',
      algorithm: 'algoX',
      releases: 7,
      row_count_exact: { k: 3, n: 7 },
      rare_extreme: { k: 2, n: 7 },
      chance_rare: { k: 1, n: 7 },
    },
    {
      library: 'libB',
      algorithm: 'algoY',
      releases: 2,
      row_count_exact: { k: 1, n: 2 },
      rare_extreme: { k: 0, n: 2 },
      chance_rare: { k: 0, n: 2 },
    },
  ],
  repro_seeds: {
    library: 'somelib 9.9',
    seeds: 3,
    arms: [
      {
        arm: 'default',
        epsilon: 2,
        runs: 3,
        singletons_released_min: 11,
        singletons_released_max: 13,
        singletons: 40,
        max_released: { k: 2, n: 3 },
      },
      {
        arm: 'public_range_fix',
        epsilon: 2,
        runs: 3,
        singletons_released_min: 0,
        singletons_released_max: 0,
        singletons: 40,
        max_released: { k: 0, n: 3 },
      },
    ],
    source: 'results/crc/seeds.json',
  },
}

beforeEach(() => vi.resetAllMocks())

async function renderPage(ev: CrcEvidence = EV) {
  api.realReleases.mockResolvedValue(ev)
  const view = render(<RealReleasesPage />)
  await waitFor(() => expect(screen.getAllByTestId('algo-row').length).toBeGreaterThan(0))
  return view
}

describe('RealReleasesPage', () => {
  it('renders every algorithm row from the response', async () => {
    await renderPage()
    expect(screen.getByRole('heading', { level: 1, name: 'Real releases, audited' })).toBeVisible()
    const rows = screen.getAllByTestId('algo-row')
    expect(rows).toHaveLength(EV.per_algorithm!.length)
    const first = within(rows[0])
    expect(first.getByRole('rowheader', { name: 'algoX' })).toBeInTheDocument()
    expect(rows[0]).toHaveTextContent('libA')
    expect(rows[0].querySelector('[data-cell="releases"]')).toHaveTextContent('7')
    expect(rows[0].querySelector('[data-cell="row_count_exact"]')).toHaveTextContent('3 of 7')
    expect(rows[0].querySelector('[data-cell="rare_extreme"]')).toHaveTextContent('2 of 7')
    expect(rows[0].querySelector('[data-cell="chance_rare"]')).toHaveTextContent('1 of 7')
    expect(rows[1].querySelector('[data-cell="rare_extreme"]')).toHaveTextContent('0 of 2')
    // The phone layout carries the same rows.
    expect(screen.getAllByTestId('algo-card')).toHaveLength(EV.per_algorithm!.length)
    // Shared copy interpolates the response, not a typed figure.
    expect(screen.getByText(/measured in 9 differentially private releases/)).toBeInTheDocument()
    expect(screen.getByTestId('sources')).toHaveTextContent('results/crc/a.json · results/crc/b.json')
    // The table's column headers are scoped, and the caption names what is preregistered.
    expect(screen.getAllByRole('columnheader')).toHaveLength(6)
    expect(screen.getByRole('table')).toHaveAccessibleName(/Preregistered \(W14e\)/)
  })

  it('renders the seed range from the response', async () => {
    await renderPage()
    expect(screen.getByRole('heading', { name: 'The reproduction, over 3 seeds' })).toBeVisible()
    const arms = screen.getAllByTestId('seed-range')
    expect(arms).toHaveLength(2)
    expect(arms[0]).toHaveTextContent(
      'released 11–13 of 40 one-person incomes over 3 runs; the largest income in 2 of 3',
    )
    // min == max is shown as one value, not "0–0".
    expect(arms[1]).toHaveTextContent(
      'released 0 of 40 one-person incomes over 3 runs; the largest income in 0 of 3',
    )
    expect(screen.getByText(/Outside the preregistration/)).toBeInTheDocument()
  })

  it('labels the post-hoc rows', async () => {
    await renderPage()
    expect(screen.getByTestId('post-hoc-label')).toHaveTextContent(
      'Post hoc (amendment A1): exploratory, not a tested prediction',
    )
    const rows = screen.getAllByTestId('post-hoc-row')
    expect(rows).toHaveLength(1)
    expect(rows[0]).toHaveTextContent('5 of 6 releases')
    expect(rows[0]).toHaveTextContent('up to 33 incomes')
    // The predictions are labelled preregistered, with their outcome.
    const preds = screen.getByRole('list', { name: 'Preregistered predictions' })
    expect(within(preds).getByText('Q1 did not hold')).toBeInTheDocument()
    expect(within(preds).getByText('Q2 held')).toBeInTheDocument()
    // Plain English keeps the post-hoc label.
    await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
    expect(screen.getByTestId('post-hoc-label')).toHaveTextContent(/Post hoc/)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Real releases, checked against their sources',
    )
  })

  it('says the result files are absent only when the endpoint answers 404', async () => {
    api.realReleases.mockRejectedValue(
      new AliceApiError(404, 'results/crc/ is not present on this server'),
    )
    render(<RealReleasesPage />)
    expect(await screen.findByRole('status')).toHaveTextContent(
      'The audit result files are not on this server.',
    )
    expect(screen.queryByTestId('algo-row')).not.toBeInTheDocument()
    // Absent files are not fixed by asking again.
    expect(screen.queryByRole('button', { name: /try again/i })).not.toBeInTheDocument()
  })

  it.each([
    [500, 'status 500'],
    [401, 'status 401'],
    [403, 'status 403'],
  ])('a %i is not reported as missing files, and can be retried', async (code, shown) => {
    api.realReleases.mockRejectedValueOnce(new AliceApiError(code, 'Internal Server Error'))
    api.realReleases.mockResolvedValueOnce(EV)
    render(<RealReleasesPage />)
    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent(`Could not load the audit results (${shown}).`)
    expect(status).not.toHaveTextContent('not on this server')
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.getAllByTestId('algo-row').length).toBeGreaterThan(0))
    expect(api.realReleases).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('a network failure is not reported as missing files', async () => {
    api.realReleases.mockRejectedValue(new TypeError('Failed to fetch'))
    render(<RealReleasesPage />)
    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent('Could not load the audit results (network error).')
    expect(status).not.toHaveTextContent('not on this server')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })

  it('says so when the seeds file could not be read, and still shows the rest', async () => {
    await renderPage({
      ...EV,
      repro_seeds: null,
      repro_seeds_error: 'results/crc/fixture_seeds.json could not be read (KeyError)',
    })
    expect(screen.queryByTestId('seed-range')).not.toBeInTheDocument()
    expect(screen.getByTestId('seeds-error')).toHaveTextContent(
      'results/crc/fixture_seeds.json could not be read (KeyError)',
    )
    // The single run is then labelled as one run, and the preregistered rows are all there.
    expect(screen.getByTestId('crc-repro')).toHaveTextContent('In one run')
    expect(screen.getAllByTestId('algo-row')).toHaveLength(EV.per_algorithm!.length)
  })

  it('no committed figure is rendered', async () => {
    const { container } = await renderPage()
    const text = container.textContent ?? ''
    expect(text).not.toContain('260')
    expect(text).not.toContain('751')
  })

  it('quotes no single-run reproduction figure when the seed ranges are on the page', async () => {
    await renderPage()
    // The seed section says its ranges, not any single run, are the figures to quote, so the card
    // above it must not state one run's count (12 of 40, "and the largest income").
    expect(screen.queryByTestId('crc-repro')).not.toBeInTheDocument()
    const text = screen.getByTestId('real-releases').textContent ?? ''
    expect(text).not.toContain('12 of 40')
    expect(text).not.toContain('and the largest income')
    expect(screen.getByTestId('crc-repro-seeds')).toHaveTextContent(
      'over 3 seeds: the ranges are below',
    )
  })

  it('labels the reproduction as one run when there are no seed ranges', async () => {
    await renderPage({ ...EV, repro_seeds: null })
    expect(screen.queryByTestId('crc-repro-seeds')).not.toBeInTheDocument()
    expect(screen.getByTestId('crc-repro')).toHaveTextContent(
      'In one run, somelib 9.9 on its default settings released 12 of 40 one-person incomes at ε 2',
    )
  })

  it('heading levels never skip a level (h1 > h2 > h3)', async () => {
    const { container } = await renderPage()
    const levels = Array.from(container.querySelectorAll('h1, h2, h3, h4, h5, h6')).map((h) =>
      Number(h.tagName[1]),
    )
    expect(levels[0]).toBe(1)
    for (let i = 1; i < levels.length; i++) {
      expect(levels[i] - levels[i - 1], `heading ${i} (levels ${levels.join(',')})`).toBeLessThanOrEqual(1)
    }
    // The card's title is the page's first section heading.
    expect(
      within(screen.getByTestId('real-releases')).getByRole('heading', { level: 2 }),
    ).toHaveTextContent('The same channels, in 9 DP releases made by others')
  })

  it('omits the seed section when the server has no seeds file, and links nowhere new', async () => {
    await renderPage({ ...EV, repro_seeds: null })
    expect(screen.queryByTestId('seed-range')).not.toBeInTheDocument()
    // The card on its own page does not link to itself.
    expect(screen.queryByTestId('real-releases-link')).not.toBeInTheDocument()
  })
})
