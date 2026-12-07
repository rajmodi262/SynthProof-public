/* The upload wizard. What could go wrong, and is pinned here:
 *
 *   the text-code warning missing, or a text-coded column passing the Columns step with no
 *   reading chosen (a silent conversion of "N")
 *   a declared schema that is not what the person typed, or one sent in the URL
 *   the DP cost typed into the page instead of read from the API
 *   "leave inferred" not flagged as a leak, or sending a schema anyway
 *   a server refusal (400) swallowed instead of shown
 *   a new file dropped on the Review step leaving Upload live on an empty draft (finding 1)
 *   a numeric column with too many text tokens to list passing with no way to declare them
 *   (finding 2)
 *   the cost priced at an ε the caller no longer runs at, or with nothing to compare its
 *   threshold to (finding 3)
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'

import { api } from '@/lib/api'
import type { DomainCostResult, UploadPreview, UploadResult } from '@/types'
import { channelsReport } from '../channelsApi'
import { UploadWizard } from './UploadWizard'

vi.mock('@/lib/api', () => ({
  api: { uploadPreview: vi.fn(), upload: vi.fn(), domainCost: vi.fn() },
  runRelease: vi.fn(),
}))
vi.mock('../channelsApi', () => ({ channelsReport: vi.fn() }))

const PREVIEW: UploadPreview = {
  rows: 642,
  columns: [
    {
      name: 'income',
      suggested_kind: 'categorical',
      numeric_fraction: 0.97,
      text_codes: ['N'],
      non_numeric_tokens: 1,
      sample: ['1200', 'N', '3400'],
    },
    {
      name: 'region',
      suggested_kind: 'categorical',
      numeric_fraction: 0,
      text_codes: [],
      non_numeric_tokens: 3,
      sample: ['east', 'Atlantis', 'west'],
    },
  ],
}

// Odd-looking figures on purpose, so a match proves they came from the mocked API.
const COST: DomainCostResult = {
  domain_source: 'dp-estimated',
  dp_columns: ['region'],
  n_queries: 1,
  profile_eps: 0.4321,
  synthesis_eps: 3.5679,
  accountant_delta: 5e-6,
  domain_delta: 5e-6,
  laplace_scale: 2.5,
  category_threshold: 37,
  bounds_bins: null,
  fit_rows: 429,
  max_passing_categories: 11,
}

const RESULT = {
  id: 'upload:abcd1234',
  dataset: { name: 'people.csv', rows: 642, cols: 3 },
  schema: {},
  schema_inferred: false,
  warning: null,
  domain_source: 'declared',
  text_codes: [],
} as unknown as UploadResult

const csv = () => new File(['income,region\n1200,east\n'], 'people.csv', { type: 'text/csv' })

function c3(verdict: string) {
  return {
    channels: [
      {
        channel: 'C3',
        name: 'column bounds',
        published: true,
        how: 'domain_source',
        check: 'RB6',
        checker_outside: false,
        verdict,
        findings: [],
        measured: null,
      },
    ],
    configurations: 0,
    sources: [],
  }
}

beforeEach(() => {
  vi.mocked(api.uploadPreview).mockResolvedValue(PREVIEW)
  vi.mocked(api.upload).mockResolvedValue(RESULT)
  vi.mocked(api.domainCost).mockResolvedValue(COST)
  vi.mocked(channelsReport).mockImplementation((sheet) =>
    Promise.resolve(
      c3(
        sheet.domain_source === 'declared'
          ? 'inside'
          : sheet.domain_source === 'dp-estimated'
            ? 'unverifiable'
            : 'leak',
      ),
    ) as ReturnType<typeof channelsReport>,
  )
})
afterEach(() => vi.clearAllMocks())

const next = () => userEvent.click(screen.getByRole('button', { name: 'Next →' }))
const stepTitle = () => screen.getByTestId('upload-step-title')

async function openWith(props: Partial<Parameters<typeof UploadWizard>[0]> = {}) {
  const onUploaded = vi.fn()
  render(<UploadWizard onUploaded={onUploaded} debounceMs={0} initialFile={csv()} {...props} />)
  await screen.findByTestId('preview-rows')
  return onUploaded
}

async function toDomainStep() {
  await next()
  const income = screen.getByTestId('column-income')
  await userEvent.click(within(income).getByLabelText(/treat "N" as missing/))
  await next()
  expect(stepTitle()).toHaveTextContent('3. Domain')
}

describe('UploadWizard', () => {
  it('previews the file: row count from the API, sample cells, and a text-code warning', async () => {
    await openWith()
    expect(api.uploadPreview).toHaveBeenCalledTimes(1)
    expect(screen.getByTestId('preview-rows')).toHaveTextContent('642 rows')
    expect(screen.getByRole('columnheader', { name: 'income' })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: 'Atlantis' })).toBeInTheDocument()
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('Column income')
    expect(alert).toHaveTextContent('"N"')
    expect(alert).toHaveTextContent('97%')
  })

  it('previews a file picked through the drop zone', async () => {
    render(<UploadWizard onUploaded={vi.fn()} debounceMs={0} />)
    expect(screen.getByRole('button', { name: 'Next →' })).toBeDisabled()
    await userEvent.upload(screen.getByLabelText('CSV file'), csv())
    await screen.findByTestId('preview-rows')
    expect(api.uploadPreview).toHaveBeenCalledWith(expect.any(File))
  })

  it('shows the server’s refusal of a preview', async () => {
    vi.mocked(api.uploadPreview).mockRejectedValue(new Error('Upload must be a .csv file.'))
    render(<UploadWizard onUploaded={vi.fn()} initialFile={csv()} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Upload must be a .csv file.')
  })

  it('will not pass the Columns step until the text code has a reading', async () => {
    await openWith()
    await next()
    expect(stepTitle()).toHaveTextContent('2. Columns')
    // The two readings exist and neither is chosen.
    const income = screen.getByTestId('column-income')
    const radios = within(income).getAllByRole('radio')
    expect(radios).toHaveLength(2)
    for (const r of radios) expect(r).not.toBeChecked()

    await next()
    expect(stepTitle()).toHaveTextContent('2. Columns')
    expect(screen.getByText('Fix the marked fields first.')).toBeInTheDocument()
    expect(within(income).getByText('Choose what the text code means.')).toBeInTheDocument()

    await userEvent.click(within(income).getByLabelText(/treat "N" as missing/))
    await next()
    expect(stepTitle()).toHaveTextContent('3. Domain')
  })

  it('sends exactly the declared schema, as a form field, and hands back the new id', async () => {
    const onUploaded = await openWith()
    await toDomainStep()

    // Declared fields start empty: nothing was copied from the file.
    expect(screen.getByLabelText('Public lower bound')).toHaveValue('')
    expect(screen.getByLabelText(/Public categories/)).toHaveValue('')
    expect(screen.getByText(/none of ε goes to estimating it/)).toBeInTheDocument()

    await next()
    expect(stepTitle()).toHaveTextContent('3. Domain')
    expect(screen.getByText(/List at least one public category/)).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Public lower bound'), '0')
    await userEvent.type(screen.getByLabelText('Public upper bound'), '200000')
    await userEvent.type(screen.getByLabelText(/Public categories/), 'east, west, north')
    await next()
    expect(stepTitle()).toHaveTextContent('4. Review')
    expect(screen.getByTestId('signs')).toHaveTextContent('declared')
    expect(await screen.findByText('inside · RB6')).toBeInTheDocument()
    expect(api.domainCost).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Upload with this schema' }))
    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith(RESULT))
    const [file, schemaJson] = vi.mocked(api.upload).mock.calls[0]
    expect(file).toBeInstanceOf(File)
    expect(JSON.parse(schemaJson as string)).toEqual({
      columns: [
        { name: 'income', kind: 'numerical', lower: 0, upper: 200000, missing_codes: ['N'] },
        { name: 'region', kind: 'categorical', categories: ['east', 'west', 'north'] },
      ],
    })
    expect(screen.getByRole('status')).toHaveTextContent('people.csv')
  })

  it('shows the DP cost the API returns, and sends a dp-estimate column', async () => {
    await openWith({ defaultEps: 4 })
    await toDomainStep()
    const region = screen.getByTestId('domain-region')
    await userEvent.click(within(region).getByLabelText('DP-estimate'))

    await waitFor(() => expect(api.domainCost).toHaveBeenCalled())
    const body = vi.mocked(api.domainCost).mock.calls.at(-1)![0]
    expect(body.target_eps).toBe(4)
    expect(body.schema).toEqual({
      columns: [{ name: 'region', kind: 'categorical', domain: 'dp-estimate' }],
    })
    const cost = screen.getByTestId('domain-cost')
    expect(await within(cost).findByText(/ε = 0\.432/)).toBeInTheDocument()
    expect(within(cost).getByText(/ε = 3\.568/)).toBeInTheDocument()
    expect(within(cost).getByText(/at least 37/)).toBeInTheDocument()

    // A new ε asks the API again.
    const epsField = within(cost).getByLabelText('ε you plan to release at')
    await userEvent.clear(epsField)
    await userEvent.type(epsField, '2')
    await waitFor(() => expect(vi.mocked(api.domainCost).mock.calls.at(-1)![0].target_eps).toBe(2))

    await userEvent.type(screen.getByLabelText('Public lower bound'), '0')
    await userEvent.type(screen.getByLabelText('Public upper bound'), '200000')
    await next()
    expect(screen.getByTestId('signs')).toHaveTextContent('dp-estimated')
    expect(await screen.findByText('unverifiable · RB6')).toBeInTheDocument()
    expect(screen.getByText(/carries no accounting record/)).toBeInTheDocument()
    const sheet = vi.mocked(channelsReport).mock.calls.at(-1)![0]
    expect(sheet).toEqual({ domain_source: 'dp-estimated', mechanism_events: [] })

    await userEvent.click(screen.getByRole('button', { name: 'Upload with this schema' }))
    await waitFor(() => expect(api.upload).toHaveBeenCalled())
    const schema = JSON.parse(vi.mocked(api.upload).mock.calls[0][1] as string)
    expect(schema.columns[1]).toEqual({ name: 'region', kind: 'categorical', domain: 'dp-estimate' })
  })

  it('flags "leave inferred" as a leak and sends no schema', async () => {
    await openWith()
    await toDomainStep()
    await userEvent.click(screen.getByLabelText(/leave inferred/))
    expect(screen.getByTestId('inferred-warning')).toHaveTextContent(/flags this as a leak/)
    await next()
    expect(screen.getByTestId('signs')).toHaveTextContent('inferred-nonprivate')
    expect(screen.getByText('inferred: leaks (RB6)')).toBeInTheDocument()
    expect(await screen.findByText('leak · RB6')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Upload with an inferred schema' }))
    await waitFor(() => expect(api.upload).toHaveBeenCalled())
    expect(vi.mocked(api.upload).mock.calls[0][1]).toBeUndefined()
  })

  it('shows a server refusal of the upload', async () => {
    vi.mocked(api.upload).mockRejectedValue(
      new Error("Column 'income' is declared numerical but holds non-numeric token(s) 'NA'."),
    )
    const onUploaded = await openWith()
    await toDomainStep()
    await userEvent.click(screen.getByLabelText(/leave inferred/))
    await next()
    await userEvent.click(screen.getByRole('button', { name: /Upload with/ }))
    expect(await screen.findByText(/holds non-numeric token/)).toHaveAttribute('role', 'alert')
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('moves focus to the step heading and marks the current step', async () => {
    await openWith()
    await next()
    await waitFor(() => expect(stepTitle()).toHaveFocus())
    const nav = screen.getByRole('navigation', { name: 'Upload steps' })
    expect(within(nav).getByRole('button', { name: /Columns/ })).toHaveAttribute(
      'aria-current',
      'step',
    )
    // Review is not reachable before the domain is complete.
    expect(within(nav).getByRole('button', { name: /Review/ })).toBeDisabled()
  })

  it('shows how many rows the upload kept', async () => {
    await openWith()
    await toDomainStep()
    await userEvent.click(screen.getByLabelText(/leave inferred/))
    await next()
    await userEvent.click(screen.getByRole('button', { name: /Upload with/ }))
    expect(await screen.findByRole('status')).toHaveTextContent('642 rows')
  })

  it('a new file while on Review returns to the File step and cannot upload the empty draft', async () => {
    const onUploaded = vi.fn()
    const { rerender } = render(
      <UploadWizard onUploaded={onUploaded} debounceMs={0} initialFile={csv()} />,
    )
    await screen.findByTestId('preview-rows')
    await toDomainStep()
    await userEvent.click(screen.getByLabelText(/leave inferred/))
    await next()
    expect(stepTitle()).toHaveTextContent('4. Review')

    // The second file's preview has not arrived yet: the draft is empty meanwhile.
    let resolve: (p: UploadPreview) => void = () => {}
    vi.mocked(api.uploadPreview).mockReturnValueOnce(new Promise((r) => (resolve = r)))
    const other = new File(['income,region\n1,east\n'], 'other.csv', { type: 'text/csv' })
    rerender(<UploadWizard onUploaded={onUploaded} debounceMs={0} initialFile={other} />)
    await waitFor(() => expect(stepTitle()).toHaveTextContent('1. File'))
    expect(screen.queryByRole('button', { name: /Upload with/ })).not.toBeInTheDocument()
    resolve(PREVIEW)
    await screen.findByTestId('preview-rows')
    expect(stepTitle()).toHaveTextContent('1. File')
    // Review is out of reach again until the new draft is complete.
    const nav = screen.getByRole('navigation', { name: 'Upload steps' })
    expect(within(nav).getByRole('button', { name: /Review/ })).toBeDisabled()
    expect(api.upload).not.toHaveBeenCalled()
  })

  it('makes a numeric column with too many text tokens to list declare them or turn categorical', async () => {
    vi.mocked(api.uploadPreview).mockResolvedValue({
      rows: 200,
      columns: [
        {
          name: 'score',
          suggested_kind: 'numerical',
          numeric_fraction: 0.94,
          text_codes: [],
          non_numeric_tokens: 12,
          sample: ['12', 'code3', '40'],
        },
      ],
    })
    const onUploaded = await openWith()
    await next()
    const score = screen.getByTestId('column-score')
    expect(within(score).getByRole('alert')).toHaveTextContent('12')
    await next()
    expect(stepTitle()).toHaveTextContent('2. Columns')
    expect(within(score).getByText(/List the values that mean/)).toBeInTheDocument()

    await userEvent.type(within(score).getByLabelText(/Missing codes/), 'code0, code1')
    await next()
    expect(stepTitle()).toHaveTextContent('3. Domain')
    await userEvent.type(screen.getByLabelText('Public lower bound'), '0')
    await userEvent.type(screen.getByLabelText('Public upper bound'), '100')
    await next()
    await userEvent.click(screen.getByRole('button', { name: 'Upload with this schema' }))
    await waitFor(() => expect(onUploaded).toHaveBeenCalled())
    expect(JSON.parse(vi.mocked(api.upload).mock.calls[0][1] as string)).toEqual({
      columns: [
        { name: 'score', kind: 'numerical', lower: 0, upper: 100, missing_codes: ['code0', 'code1'] },
      ],
    })
  })

  it('a column with too many tokens may instead be made categorical', async () => {
    vi.mocked(api.uploadPreview).mockResolvedValue({
      rows: 200,
      columns: [
        {
          name: 'score',
          suggested_kind: 'numerical',
          numeric_fraction: 0.94,
          text_codes: [],
          non_numeric_tokens: 12,
          sample: [],
        },
      ],
    })
    await openWith()
    await next()
    await userEvent.click(within(screen.getByTestId('column-score')).getByLabelText('categorical'))
    expect(within(screen.getByTestId('column-score')).queryByRole('alert')).not.toBeInTheDocument()
    await next()
    expect(stepTitle()).toHaveTextContent('3. Domain')
  })

  it('prices the cost at the caller’s ε when it changes, and for the file’s rows', async () => {
    const props = { onUploaded: vi.fn(), debounceMs: 0, initialFile: csv() }
    const { rerender } = render(<UploadWizard {...props} defaultEps={1} />)
    await screen.findByTestId('preview-rows')
    await toDomainStep()
    await userEvent.click(within(screen.getByTestId('domain-region')).getByLabelText('DP-estimate'))
    await waitFor(() => expect(api.domainCost).toHaveBeenCalled())
    expect(vi.mocked(api.domainCost).mock.calls.at(-1)![0]).toMatchObject({
      target_eps: 1,
      rows: 642,
    })
    const cost = screen.getByTestId('domain-cost')
    // From the mocked API: at most 11 categories can each hold the threshold of 429 fitted rows.
    expect(await within(cost).findByText(/at most 11 categor/)).toHaveTextContent('429')

    rerender(<UploadWizard {...props} defaultEps={4} />)
    await waitFor(() => expect(vi.mocked(api.domainCost).mock.calls.at(-1)![0].target_eps).toBe(4))
    expect(within(cost).getByLabelText('ε you plan to release at')).toHaveValue('4')
  })
})
