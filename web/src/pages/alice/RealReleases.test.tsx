/* The W14e card: every count comes from the API response, the post-hoc rows say so, and the card
 * is absent when the server has no result files. The fixture's numbers are deliberately not the
 * committed ones, so a test that passes cannot be reading a typed-in figure.
 */
import { render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { aliceApi, type CrcEvidence } from './api'
import { RealReleases } from './RealReleases'

vi.mock('./api', () => ({ aliceApi: { realReleases: vi.fn() } }))
const api = vi.mocked(aliceApi)

const EV: CrcEvidence = {
  dp_releases: 31,
  libraries: 3,
  algorithms: 4,
  row_count_exact: { k: 17, n: 31 },
  seed_stated: { k: 0, n: 31 },
  chance_rare: { k: 0, n: 31 },
  predictions: [
    { id: 'P1', text: 'p one', held: false },
    { id: 'P2', text: 'p two', held: true },
  ],
  income_copying_post_hoc: [
    {
      algorithm: 'lib / algo',
      copying: 5,
      with_income: 6,
      epsilons: [1, 10],
      singletons_max: 77,
    },
  ],
  repro_library: 'somelib 9.9',
  repro_default: [{ epsilon: 1, singletons_released: 12, singletons: 40, max_released: true }],
  repro_fix: [{ epsilon: 1, singletons_released: 0, singletons: 40, max_released: false }],
  sources: ['results/crc/x.json'],
}

beforeEach(() => vi.resetAllMocks())

describe('RealReleases', () => {
  it('shows the counts from the response', async () => {
    api.realReleases.mockResolvedValue(EV)
    render(<RealReleases />)
    await waitFor(() => expect(screen.getByTestId('real-releases')).toBeInTheDocument())
    expect(screen.getByText(/in 31 DP releases made by others/)).toBeInTheDocument()
    expect(screen.getByTestId('crc-row-count')).toHaveTextContent('17 of 31')
    expect(screen.getByText(/5 of 6 releases/)).toHaveTextContent('up to 77 incomes')
    expect(screen.getByText(/post hoc, exploratory/)).toBeInTheDocument()
    expect(screen.getByTestId('crc-repro')).toHaveTextContent(
      'somelib 9.9 on its default settings released 12 of 40 one-person incomes at ε 1, and the largest income.',
    )
    expect(screen.getByTestId('crc-repro')).toHaveTextContent('it released 0.')
    expect(screen.getByText('P1 did not hold')).toBeInTheDocument()
    expect(screen.getByText('P2 held')).toBeInTheDocument()
  })

  it('links to the real-releases page; an older response without seeds still links', async () => {
    api.realReleases.mockResolvedValue(EV) // no per_algorithm or repro_seeds: an older server
    const { unmount } = render(<RealReleases />)
    const link = await screen.findByTestId('real-releases-link')
    expect(link).toHaveAttribute('href', '#/real-releases')
    expect(link).toHaveTextContent('Every algorithm →')
    unmount()

    api.realReleases.mockResolvedValue({
      ...EV,
      repro_seeds: { library: 'somelib 9.9', seeds: 3, arms: [], source: 'results/crc/s.json' },
    })
    render(<RealReleases />)
    expect(await screen.findByTestId('real-releases-link')).toHaveTextContent(
      'Every algorithm and the 3-seed reproduction →',
    )
  })

  it('keeps its h3 title in the finale', async () => {
    api.realReleases.mockResolvedValue(EV)
    render(<RealReleases />)
    expect(
      await screen.findByRole('heading', { level: 3, name: /in 31 DP releases made by others/ }),
    ).toBeInTheDocument()
  })

  it('is absent when the server has no result files', async () => {
    api.realReleases.mockRejectedValue(new Error('404'))
    const { container } = render(<RealReleases />)
    await waitFor(() => expect(api.realReleases).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })
})
