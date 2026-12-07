/* Door 2, part 2: the guided release.
 *
 * What could go wrong: stepping past the run before it has finished, a run failure that leaves
 * the stepper looking finished, figures that do not come from the done frame, and an edited
 * sheet that is never actually sent to the verifier. And (finding 3, workflow 1) a DP-estimated
 * upload whose domain cost was only ever priced inside the wizard, at an ε the release does not
 * run at, so a release that cannot clear the category threshold is started without a warning.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'

import { api, runRelease, type RunHandlers } from '@/lib/api'
import type { Channel, RunResult, UploadResult } from '@/types'
import { BuildRelease } from '@/pages/BuildRelease'
import { EPS_CHOICES, GuidedRelease } from './GuidedRelease'

vi.mock('@/lib/api', () => ({
  api: {
    datasets: vi.fn(),
    verifyCertificate: vi.fn(),
    uploadPreview: vi.fn(),
    upload: vi.fn(),
    domainCost: vi.fn(),
  },
  runRelease: vi.fn(),
}))
vi.mock('./channelsApi', () => ({
  channelsReport: vi.fn(() => Promise.resolve({ channels: [], configurations: 0, sources: [] })),
}))

const DATASETS = [
  { id: 'toy', label: 'Toy table', rows: null, kind: 'built-in' as const, note: 'independent' },
  { id: 'demo_a', label: 'Demo A', rows: 800, kind: 'demo' as const, note: null },
]

const CHANNEL: Channel = {
  channel: 'C2',
  name: 'row count',
  published: true,
  how: 'num_rows = 800 (declared)',
  check: 'RB2',
  checker_outside: true,
  verdict: 'unverifiable',
  findings: ['RB2 unverifiable'],
  measured: null,
}

const SHEET = { total_proved_eps: 0.987, num_rows: 800, public_key: 'ab'.repeat(32) }

const RESULT = {
  sheet: SHEET,
  channels: [CHANNEL],
  measurements: { proved_eps: 0.987, audited_eps: 0.123, audit_ceiling: 2.71 },
  attack: { name: 'distance MIA', auc: 0.512, advantage: 0.012 },
  audit: { range_note: 'below the instrument ceiling' },
} as unknown as RunResult

const verdict = (ok: boolean) => ({
  signature_valid: ok,
  publisher_authenticated: false,
  key_source: 'embedded' as const,
  key_fingerprint: '0123456789abcdef',
  claim_in_audit_range: true,
  range_code: 'X',
  range_tone: 'ok' as const,
  range_explanation: '',
  lod_status: '',
  error: ok ? null : 'Signature verification failed',
  details: {},
})

let handlers: RunHandlers = {}
const cancel = vi.fn()

beforeEach(() => {
  vi.mocked(api.datasets).mockResolvedValue({ datasets: DATASETS })
  vi.mocked(runRelease).mockImplementation((_req, h) => {
    handlers = h
    return cancel
  })
  vi.mocked(api.verifyCertificate).mockImplementation((sheet) =>
    Promise.resolve(verdict(sheet.total_proved_eps === SHEET.total_proved_eps)),
  )
})
afterEach(() => vi.clearAllMocks())

const stepButton = (n: number) =>
  within(screen.getByRole('navigation', { name: 'Release steps' })).getAllByRole('button')[n - 1]
const next = () => screen.getByRole('button', { name: /Next|Run it first/ })

describe('GuidedRelease', () => {
  it('walks all five steps, from dataset to a failed verification', async () => {
    const user = userEvent.setup()
    render(<GuidedRelease />)

    // Step 1: datasets come from the API; the first is chosen; later steps are locked.
    await screen.findByLabelText(/Demo A/)
    expect(screen.getByLabelText(/Toy table/)).toBeChecked()
    expect(stepButton(4)).toBeDisabled()
    expect(stepButton(5)).toBeDisabled()
    expect(stepButton(1)).toHaveAttribute('aria-current', 'step')
    await user.click(screen.getByLabelText(/Demo A/))

    // Step 2: the slider moves through the epsilon choices.
    await user.click(next())
    expect(stepButton(2)).toHaveAttribute('aria-current', 'step')
    fireEvent.change(screen.getByLabelText(/Epsilon/), { target: { value: '4' } })
    expect(screen.getByTestId('eps-value')).toHaveTextContent(String(EPS_CHOICES[4]))

    // Step 3: running sends the chosen dataset and epsilon, and Next waits for the done frame.
    await user.click(next())
    expect(next()).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Run the release' }))
    expect(runRelease).toHaveBeenCalledTimes(1)
    const req = vi.mocked(runRelease).mock.calls[0][0]
    expect(req).toMatchObject({ dataset: 'demo_a', target_eps: EPS_CHOICES[4], rows: 800 })
    act(() => handlers.onStage?.({ stage: 'split' }))
    act(() => handlers.onStage?.({ stage: 'fit' }))
    expect(screen.getByText('Fit the private model')).toBeInTheDocument()
    expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '2')
    expect(next()).toBeDisabled()
    act(() => handlers.onDone?.(RESULT))
    expect(next()).toBeEnabled()

    // Step 4: the done frame's channels and attack summary, in words.
    await user.click(next())
    expect(screen.getByTestId('channels-panel')).toBeInTheDocument()
    expect(screen.getByText('0.512')).toBeInTheDocument()
    expect(screen.getByText('0.123')).toBeInTheDocument()
    expect(screen.getByText(/coin/)).toBeInTheDocument()

    // Step 5: the signed sheet verifies against its own key...
    await user.click(next())
    expect(await screen.findByTestId('verdict-original')).toHaveTextContent('Signature verifies')
    // The sheet's own key is not passed back as if supplied by the publisher.
    expect(api.verifyCertificate).toHaveBeenCalledWith(SHEET)
    expect(screen.getByTestId('verdict-original')).toHaveTextContent(/not who signed it/)

    // ...and an edited one does not.
    const input = screen.getByLabelText('New value')
    await user.clear(input)
    await user.type(input, '0.1')
    await user.click(screen.getByRole('button', { name: 'Verify the edited sheet' }))
    expect(await screen.findByTestId('verdict-edited')).toHaveTextContent('does NOT verify')
    expect(vi.mocked(api.verifyCertificate).mock.calls.at(-1)![0]).toEqual({
      ...SHEET,
      total_proved_eps: 0.1,
    })
    expect(next()).toBeDisabled()
  })

  it('goes back, and a new choice clears the finished release', async () => {
    const user = userEvent.setup()
    render(<GuidedRelease />)
    await screen.findByLabelText(/Demo A/)
    await user.click(stepButton(3))
    await user.click(screen.getByRole('button', { name: 'Run the release' }))
    act(() => handlers.onDone?.(RESULT))
    expect(stepButton(5)).toBeEnabled()

    await user.click(screen.getByRole('button', { name: '← Back' }))
    expect(stepButton(2)).toHaveAttribute('aria-current', 'step')
    fireEvent.change(screen.getByLabelText(/Epsilon/), { target: { value: '0' } })
    expect(stepButton(4)).toBeDisabled()
    expect(stepButton(5)).toBeDisabled()
  })

  it('shows a run failure and keeps the later steps locked', async () => {
    const user = userEvent.setup()
    render(<GuidedRelease />)
    await screen.findByLabelText(/Demo A/)
    await user.click(stepButton(3))
    await user.click(screen.getByRole('button', { name: 'Run the release' }))
    act(() => handlers.onError?.('Server refused the run (403).'))
    expect(screen.getByRole('alert')).toHaveTextContent('Server refused the run (403).')
    expect(next()).toBeDisabled()
    expect(stepButton(4)).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Run it again' })).toBeInTheDocument()
  })

  it('uploads a CSV through the wizard, tags its domain source, and selects it', async () => {
    const user = userEvent.setup()
    vi.mocked(api.uploadPreview).mockResolvedValue({
      rows: 3,
      columns: [
        {
          name: 'age',
          suggested_kind: 'numerical',
          numeric_fraction: 1,
          text_codes: [],
          non_numeric_tokens: 0,
          sample: [],
        },
      ],
    })
    vi.mocked(api.upload).mockResolvedValue({
      id: 'upload:feed0001',
      dataset: { name: 'mine.csv' },
      domain_source: 'inferred-nonprivate',
    } as unknown as UploadResult)
    render(<GuidedRelease />)
    await screen.findByLabelText(/Demo A/)

    vi.mocked(api.datasets).mockResolvedValue({
      datasets: [
        ...DATASETS,
        {
          id: 'upload:feed0001',
          label: 'Uploaded: mine.csv',
          rows: 3,
          kind: 'upload' as const,
          note: null,
          domain_source: 'inferred-nonprivate',
        },
      ],
    })
    await user.click(screen.getByRole('button', { name: 'Upload your own CSV' }))
    const wizard = screen.getByTestId('upload-wizard')
    const csv = new File(['age\n1\n'], 'mine.csv', { type: 'text/csv' })
    await user.upload(within(wizard).getByLabelText('CSV file'), csv)
    await within(wizard).findByTestId('preview-rows')
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByLabelText(/leave inferred/))
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByRole('button', { name: 'Upload with an inferred schema' }))

    const mine = await screen.findByLabelText(/Uploaded: mine\.csv/)
    expect(mine).toBeChecked()
    expect(screen.queryByTestId('upload-wizard')).not.toBeInTheDocument()
    expect(screen.getByText('inferred: leaks (RB6)')).toBeInTheDocument()
  })

  it('re-prices a DP-estimated upload on the Set-privacy step, at the ε and rows it runs at', async () => {
    const user = userEvent.setup()
    const schema = {
      columns: [
        { name: 'region', kind: 'categorical', domain: 'dp-estimate' },
        { name: 'label', kind: 'categorical', categories: ['yes', 'no'] },
      ],
    }
    vi.mocked(api.uploadPreview).mockResolvedValue({
      rows: 700,
      columns: [
        {
          name: 'region',
          suggested_kind: 'categorical',
          numeric_fraction: 0,
          text_codes: [],
          non_numeric_tokens: 3,
          sample: [],
        },
      ],
    })
    vi.mocked(api.upload).mockResolvedValue({
      id: 'upload:dp000001',
      dataset: { name: 'dp.csv', rows: 700 },
      schema,
      domain_source: 'dp-estimated',
    } as unknown as UploadResult)
    // Odd figures, so a match proves they came from the mocked API.
    vi.mocked(api.domainCost).mockImplementation((body) =>
      Promise.resolve({
        domain_source: 'dp-estimated',
        dp_columns: ['region'],
        n_queries: 1,
        profile_eps: body.target_eps / 10,
        synthesis_eps: (body.target_eps * 9) / 10,
        accountant_delta: 5e-6,
        domain_delta: 5e-6,
        laplace_scale: 1,
        category_threshold: body.target_eps === 1 ? 239 : 61,
        bounds_bins: null,
        fit_rows: 490,
        max_passing_categories: body.target_eps === 1 ? 2 : 8,
      }),
    )
    render(<GuidedRelease />)
    await screen.findByLabelText(/Demo A/)
    vi.mocked(api.datasets).mockResolvedValue({
      datasets: [
        ...DATASETS,
        {
          id: 'upload:dp000001',
          label: 'Uploaded: dp.csv',
          rows: 700,
          kind: 'upload' as const,
          note: null,
          domain_source: 'dp-estimated',
        },
      ],
    })
    await user.click(screen.getByRole('button', { name: 'Upload your own CSV' }))
    const wizard = screen.getByTestId('upload-wizard')
    await user.upload(
      within(wizard).getByLabelText('CSV file'),
      new File(['region\neast\n'], 'dp.csv', { type: 'text/csv' }),
    )
    await within(wizard).findByTestId('preview-rows')
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByLabelText('DP-estimate'))
    await user.click(within(wizard).getByRole('button', { name: 'Next →' }))
    await user.click(within(wizard).getByRole('button', { name: 'Upload with this schema' }))
    expect(await screen.findByLabelText(/Uploaded: dp\.csv/)).toBeChecked()
    vi.mocked(api.domainCost).mockClear()

    await user.click(next())
    expect(stepButton(2)).toHaveAttribute('aria-current', 'step')
    await waitFor(() => expect(api.domainCost).toHaveBeenCalled())
    expect(vi.mocked(api.domainCost).mock.calls.at(-1)![0]).toEqual({
      schema,
      target_eps: 1,
      delta: 1e-5,
      rows: 700,
    })
    const panel = screen.getByTestId('privacy-domain-cost')
    expect(await within(panel).findByText(/at most 2 categor/)).toHaveTextContent('490')
    expect(within(panel).getByText(/at least 239/)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText(/Epsilon/), { target: { value: '4' } })
    await waitFor(() =>
      expect(vi.mocked(api.domainCost).mock.calls.at(-1)![0].target_eps).toBe(EPS_CHOICES[4]),
    )
    expect(await within(panel).findByText(/at most 8 categor/)).toBeInTheDocument()
  })

  it('shows a dataset failure with a retry', async () => {
    vi.mocked(api.datasets).mockRejectedValueOnce(new Error('Could not reach the API'))
    const user = userEvent.setup()
    render(<GuidedRelease />)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Could not reach the API')
    expect(next()).toBeDisabled()
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.getByLabelText(/Demo A/)).toBeInTheDocument())
  })
})

describe('BuildRelease page', () => {
  it('links back to all doors and across to the other two', async () => {
    render(<BuildRelease />)
    await screen.findByLabelText(/Demo A/)
    const nav = screen.getByRole('navigation', { name: 'Doors' })
    expect(within(nav).getByRole('link', { name: '← all doors' })).toHaveAttribute('href', '#/')
    expect(within(nav).getByRole('link', { name: 'Catch Alice' })).toHaveAttribute(
      'href',
      '#/alice',
    )
    expect(within(nav).getByRole('link', { name: 'Expert console' })).toHaveAttribute(
      'href',
      '#/console',
    )
  })
})
