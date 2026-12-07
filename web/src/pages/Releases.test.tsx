/* Release history (F2, tracker E04/U02). Every figure on the page must be the stored release's
 * own, so the fixtures are invented values: nothing here can pass by reading a typed-in number.
 * Pinned: the list is newest first and Compare needs exactly two; a reopened release shows its
 * own channels through ChannelsPanel; downloads ask the API for that id and kind; compare marks
 * the rows that differ in text, not colour alone; the empty state shows the API's note; and a
 * release kept in memory only says so.
 */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { hashSegments, releasesPath } from '@/lib/hashPath'
import {
  ReleaseApiError,
  releasesApi,
  type ReleaseList,
  type ReleaseRecord,
  type ReleaseSummary,
} from '@/pages/releases/releasesApi'
import type { Channel } from '@/types'

import { Releases } from './Releases'

vi.mock('@/pages/releases/releasesApi', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/pages/releases/releasesApi')>()
  return { ...real, releasesApi: { list: vi.fn(), get: vi.fn(), download: vi.fn() } }
})
const api = vi.mocked(releasesApi)

const A = 'rel_' + 'a'.repeat(32)
const B = 'rel_' + 'b'.repeat(32)

function summary(id: string, over: Partial<ReleaseSummary> = {}): ReleaseSummary {
  return {
    release_id: id,
    created_at: '2026-11-01T10:00:00.000000+00:00',
    dataset_name: 'fixture_table',
    mechanism: 'independent',
    num_rows: 321,
    columns: ['x', 'y'],
    delta: 1e-5,
    target_eps: 1.25,
    total_proved_eps: 1.2345,
    total_audited_eps: 0.0,
    audit_ceiling: 0.4321,
    domain_source: 'declared',
    evaluation: { tstr_f1: 0.111, trtr_f1: 0.222, mia_auc: 0.333, correlation_error: 0.444 },
    verdicts: { leak: 0, unverifiable: 1, outside: 2, inside: 3, withheld: 1 },
    eps_charged: 1.2501,
    ledger_entry_id: 'entry-1',
    bytes: 1234,
    persisted: 'durable',
    ...over,
  }
}

const CHANNELS: Channel[] = [
  {
    channel: 'C3',
    name: 'column bounds',
    published: true,
    how: 'domain_source = fixture',
    check: 'RB6',
    checker_outside: true,
    verdict: 'leak',
    findings: ['RB6 leak'],
    measured: null,
  },
  {
    channel: 'C4',
    name: 'seed',
    published: false,
    how: 'seed withheld',
    check: 'RB1',
    checker_outside: false,
    verdict: 'withheld',
    findings: [],
    measured: null,
  },
]

function record(s: ReleaseSummary, channels: Channel[] = CHANNELS): ReleaseRecord {
  return {
    summary: s,
    sheet: { signature: 'ab', public_key: 'cd', seed: null },
    channels,
    preview: { columns: ['x', 'y'], rows: [['01', 'NA'], ['02', 'True']] },
  }
}

const LIST: ReleaseList = {
  releases: [
    summary(A, { created_at: '2026-11-01T10:00:00.000000+00:00', mechanism: 'older_mech' }),
    summary(B, { created_at: '2026-11-02T10:00:00.000000+00:00', mechanism: 'newer_mech' }),
  ],
  durable: false,
  keep_per_principal: 7,
  max_mb_per_principal: 9,
  note: 'Fixture policy note from the API.',
}

function go(hash: string) {
  window.location.hash = hash
}

beforeEach(() => {
  vi.resetAllMocks()
  go('#/releases')
})

afterEach(() => {
  go('')
})

describe('the release list', () => {
  it('lists own releases newest first, and enables Compare at exactly two', async () => {
    api.list.mockResolvedValue(LIST)
    api.get.mockImplementation(async (id: string) => record(summary(id)))
    const user = userEvent.setup()
    render(<Releases />)
    const rows = await screen.findAllByTestId('release-row')
    expect(rows.map((r) => r.getAttribute('data-release-id'))).toEqual([B, A])
    expect(within(rows[0]).getByText(/fixture_table · newer_mech/)).toBeInTheDocument()

    const compare = screen.getByRole('button', { name: 'Compare the two selected' })
    expect(compare).toBeDisabled()
    await user.click(screen.getByLabelText(/Select the newer_mech release of fixture_table/))
    expect(compare).toBeDisabled()
    await user.click(screen.getByLabelText(/Select the older_mech release of fixture_table/))
    expect(compare).toBeEnabled()
    await user.click(compare)
    expect(window.location.hash).toBe(`#/releases/compare/${B}/${A}`)
    expect(await screen.findByTestId('compare-table')).toBeInTheDocument()
  })

  it('shows the empty state and the API note', async () => {
    api.list.mockResolvedValue({ ...LIST, releases: [] })
    render(<Releases />)
    expect(await screen.findByTestId('releases-empty')).toHaveTextContent(
      'No release is stored for you yet.',
    )
    expect(screen.getByTestId('releases-note')).toHaveTextContent('Fixture policy note from the API.')
    expect(screen.queryByRole('button', { name: /Compare/ })).toBeNull()
  })

  it('tags a release kept in memory only', async () => {
    api.list.mockResolvedValue({
      ...LIST,
      releases: [summary(A, { persisted: 'memory' }), summary(B, { created_at: '2026-10-01T00:00:00+00:00' })],
    })
    render(<Releases />)
    const rows = await screen.findAllByTestId('release-row')
    expect(within(rows[0]).getByTestId('memory-tag')).toHaveTextContent('kept in memory only')
    expect(within(rows[1]).queryByTestId('memory-tag')).toBeNull()
  })

  it('shows the figures the API sent, and focuses the view heading', async () => {
    api.list.mockResolvedValue(LIST)
    render(<Releases />)
    const rows = await screen.findAllByTestId('release-row')
    expect(rows[0].querySelector('[data-cell="proved"]')).toHaveTextContent('1.234')
    expect(rows[0].querySelector('[data-cell="charged"]')).toHaveTextContent('1.250')
    await waitFor(() =>
      expect(screen.getByRole('heading', { level: 2, name: 'Your releases' })).toHaveFocus(),
    )
  })
})

describe('a reopened release', () => {
  it('shows the verdicts from its record through ChannelsPanel, and its rows as stored', async () => {
    go(`#/releases/${A}`)
    api.get.mockResolvedValue(record(summary(A)))
    render(<Releases />)
    const panel = await screen.findByTestId('channels-panel')
    expect(api.get).toHaveBeenCalledWith(A)
    expect(within(panel).getByText('column bounds')).toBeInTheDocument()
    expect(panel.querySelector('[data-channel="C3"]')).toHaveTextContent('leak · RB6')
    expect(panel.querySelector('[data-channel="C4"]')).toHaveTextContent('withheld · RB1')
    const table = screen.getByTestId('preview-table')
    expect(within(table).getByText('01')).toBeInTheDocument()
    expect(within(table).getByText('NA')).toBeInTheDocument()
    expect(screen.getByText(/The first 2 of 321 rows/)).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getByRole('heading', { level: 2, name: 'fixture_table · independent' })).toHaveFocus(),
    )
  })

  it('downloads ask the API for this id and each kind', async () => {
    go(`#/releases/${A}`)
    api.get.mockResolvedValue(record(summary(A)))
    api.download.mockResolvedValue(undefined)
    const user = userEvent.setup()
    render(<Releases />)
    await user.click(await screen.findByRole('button', { name: 'Synthetic table (CSV)' }))
    await user.click(screen.getByRole('button', { name: 'Signed sheet (JSON)' }))
    await user.click(screen.getByRole('button', { name: 'Capsule (HTML)' }))
    expect(api.download.mock.calls).toEqual([
      [A, 'synthetic.csv'],
      [A, 'sheet.json'],
      [A, 'capsule.html'],
    ])
  })

  it('says a failed download in an alert', async () => {
    go(`#/releases/${A}`)
    api.get.mockResolvedValue(record(summary(A)))
    api.download.mockRejectedValue(new Error('nope'))
    const user = userEvent.setup()
    render(<Releases />)
    await user.click(await screen.findByRole('button', { name: 'Capsule (HTML)' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('The download failed.')
  })

  it("answers another owner's or a missing id with the server's 404 wording", async () => {
    go(`#/releases/${A}`)
    api.get.mockRejectedValue(new ReleaseApiError('No such release here, or it is not yours.', 404))
    render(<Releases />)
    expect(await screen.findByRole('alert')).toHaveTextContent('No such release here, or it is not yours.')
  })
})

describe('compare', () => {
  it('marks the rows that differ with a text label wired by aria-describedby', async () => {
    go(`#/releases/compare/${A}/${B}`)
    api.get.mockImplementation(async (id: string) =>
      id === A
        ? record(summary(A))
        : record(summary(B, { target_eps: 2.5, total_proved_eps: 2.4, eps_charged: 2.5000025 }), [
            { ...CHANNELS[0], verdict: 'inside' },
            CHANNELS[1],
          ]),
    )
    render(<Releases />)
    await screen.findByTestId('compare-table')
    const row = (key: string) =>
      screen.getAllByTestId('compare-row').find((r) => r.getAttribute('data-row') === key)!
    for (const key of ['target', 'proved', 'charged', 'channel-C3']) {
      const r = row(key)
      expect(r).toHaveAttribute('data-differs', 'true')
      const label = within(r).getByText('differs')
      const cells = within(r).getAllByRole('cell')
      for (const cell of cells) expect(cell).toHaveAttribute('aria-describedby', label.id)
    }
    for (const key of ['dataset', 'mechanism', 'rows', 'channel-C4']) {
      expect(row(key)).toHaveAttribute('data-differs', 'false')
      expect(within(row(key)).queryByText('differs')).toBeNull()
    }
    expect(within(row('proved')).getAllByRole('cell').map((c) => c.textContent)).toEqual([
      '1.234',
      '2.400',
    ])
    await waitFor(() =>
      expect(screen.getByRole('heading', { level: 2, name: 'Two releases side by side' })).toHaveFocus(),
    )
  })

  it('needs both releases to be readable', async () => {
    go(`#/releases/compare/${A}/${B}`)
    api.get.mockImplementation(async (id: string) => {
      if (id === A) return record(summary(A))
      throw new ReleaseApiError('No such release here, or it is not yours.', 404)
    })
    render(<Releases />)
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Comparing needs two releases that are both yours.',
    )
  })

  it('follows the hash between views', async () => {
    api.list.mockResolvedValue(LIST)
    api.get.mockResolvedValue(record(summary(A)))
    render(<Releases />)
    await screen.findAllByTestId('release-row')
    act(() => {
      go(`#/releases/${A}`)
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    expect(await screen.findByTestId('channels-panel')).toBeInTheDocument()
  })
})

describe('hash paths', () => {
  it('parses the three views', () => {
    expect(releasesPath('#/releases')).toEqual({ view: 'list' })
    expect(releasesPath(`#/releases/${A}`)).toEqual({ view: 'release', id: A })
    expect(releasesPath('#/releases/compare/rel_a/rel_b')).toEqual({
      view: 'compare',
      a: 'rel_a',
      b: 'rel_b',
    })
    expect(releasesPath('#/releases/compare/rel_a')).toEqual({ view: 'list' })
    expect(hashSegments('#/releases/%E0%A4%A')).toEqual(['releases'])
  })
})
