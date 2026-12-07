/* Door 4, "Audit a release" (E05, U03). What could go wrong, and is pinned here:
 *
 *   the form submits without a release, or sends a file the visitor did not choose
 *   a sentence types a figure instead of reading it from the response: the fixture's
 *     rare_threshold is deliberately NOT the server's RARE constant, so a typed "5" fails
 *   the report drops the no-chance-control statement, or treats an unrecognised sheet as read
 *   a server refusal is swallowed instead of shown in an alert
 *   the plain-English toggle changes nothing
 *   (F3 review) a non-exact row count is worded as absent rather than not detected; a third
 *     party's own epsilon is shown as proved; a boundary finding no channel row carries (RB3,
 *     RB7, a Croissant-layer one) is dropped from the page; a report stays up after the files
 *     it describes were changed
 */
import { cleanup, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { auditRelease } from '@/pages/audit/auditApi'
import type { Channel, ExternalAuditReport, ExternalSheet } from '@/types'
import { AuditRelease } from './AuditRelease'

vi.mock('@/pages/audit/auditApi', () => ({ auditRelease: vi.fn() }))
const send = vi.mocked(auditRelease)

const CHANNELS: Channel[] = [
  {
    channel: 'C4',
    name: 'random seed',
    published: true,
    how: 'seed published',
    check: 'RB1',
    checker_outside: true,
    verdict: 'leak',
    findings: ['RB1 leak'],
    measured: null,
  },
]

const SHEET: ExternalSheet = {
  recognised: true,
  kind: 'privacy-data-sheet',
  note: 'A SynthProof Privacy Data Sheet.',
  signature: 'valid-embedded-key',
  proved_eps: 1,
  findings: [],
  channels: CHANNELS,
  declared_rows: 61,
  rows_match_release: true,
}

const NOT_RECOGNISED: ExternalSheet = {
  ...SHEET,
  recognised: false,
  kind: null,
  note: 'server note',
  signature: 'absent',
  proved_eps: null,
  channels: [],
  declared_rows: null,
  rows_match_release: null,
}

function report(over: Partial<ExternalAuditReport> = {}): ExternalAuditReport {
  return {
    method: 'fixture method',
    release: { rows: 61, columns: ['age', 'income'] },
    sheet: null,
    source: {
      source_rows: 61,
      release_rows: 61,
      row_count_exact: true,
      common_columns: ['age', 'income'],
      release_only_columns: [],
      source_only_columns_count: 0,
      extremes_checked: 4,
      extremes_reproduced: [
        { column: 'income', side: 'max', rare: true },
        { column: 'age', side: 'min', rare: false },
      ],
      rare_extremes_reproduced: 1,
      rare_threshold: 7,
      value_sets: [
        {
          column: 'income',
          informative: true,
          distinct_released: 40,
          share_in_private_set: 1,
          copies_private_value_set: true,
          private_singletons_released: 3,
          private_singletons: 9,
        },
      ],
      records: {
        columns_compared: 2,
        informative: true,
        unique_source_rows: 50,
        unique_source_share: 0.82,
        release_rows_matching_source: 12,
        release_match_share: 0.2,
        unique_source_rows_reproduced: 10,
        unique_reproduced_share: 0.2,
        copies_records: true,
        unique_share_needed: 0.5,
        copy_share_flagged: 0.1,
        note: 'FIXTURE: exact row matches are evidence, not proof.',
      },
      chance_control_available: false,
      chance_control_note: 'FIXTURE: no chance control is available for an arbitrary upload.',
      public_range_available: false,
      public_range_note: 'FIXTURE: no public range.',
    },
    source_retained: false,
    notes: ['fixture note'],
    ...over,
  }
}

const csv = (name: string) => new File(['a,b\n1,2\n'], name, { type: 'text/csv' })
const json = (name: string) => new File(['{}'], name, { type: 'application/json' })

const submit = () => screen.getByRole('button', { name: 'Audit this release' })

async function choose(label: string, file: File) {
  await userEvent.upload(screen.getByLabelText(label), file)
}

beforeEach(() => {
  send.mockReset()
  window.localStorage.clear()
})

describe('the audit form', () => {
  it('keeps submit disabled until a release is chosen', async () => {
    render(<AuditRelease />)
    expect(screen.getByRole('heading', { level: 1, name: 'Audit a release' })).toBeInTheDocument()
    expect(submit()).toBeDisabled()
    await choose('Its data sheet (JSON, optional)', json('sheet.json'))
    expect(submit()).toBeDisabled()
    await choose('The release (CSV, required)', csv('release.csv'))
    expect(submit()).toBeEnabled()
    expect(screen.getByText('Read in memory for this check and not kept on the server.')).toBeInTheDocument()
  })

  it('sends only the files that were chosen, and a removed one is not sent', async () => {
    send.mockResolvedValue(report())
    render(<AuditRelease />)
    const release = csv('release.csv')
    await choose('The release (CSV, required)', release)
    await choose('The source table (CSV, optional: only if you hold it)', csv('source.csv'))
    await userEvent.click(screen.getByRole('button', { name: 'Remove source.csv' }))
    await userEvent.click(submit())
    await waitFor(() => expect(send).toHaveBeenCalledTimes(1))
    const sent = send.mock.calls[0][0]
    expect(sent.release).toBe(release)
    expect(sent.sheet ?? null).toBeNull()
    expect(sent.source ?? null).toBeNull()
  })

  it('shows the server refusal in an alert', async () => {
    send.mockRejectedValue(new Error('release exceeds 25 MB'))
    render(<AuditRelease />)
    await choose('The release (CSV, required)', csv('release.csv'))
    await userEvent.click(submit())
    expect(await screen.findByRole('alert')).toHaveTextContent('release exceeds 25 MB')
  })

  it('says it is auditing while the request runs', async () => {
    let finish: (r: ExternalAuditReport) => void = () => undefined
    send.mockReturnValue(new Promise((resolve) => (finish = resolve)))
    render(<AuditRelease />)
    await choose('The release (CSV, required)', csv('release.csv'))
    await userEvent.click(submit())
    expect(await screen.findByRole('status')).toHaveTextContent('Auditing…')
    expect(submit()).toBeDisabled()
    finish(report())
    await screen.findByRole('heading', { name: 'Audit report' })
  })
})

async function audited(r: ExternalAuditReport) {
  send.mockResolvedValue(r)
  render(<AuditRelease />)
  await choose('The release (CSV, required)', csv('release.csv'))
  await userEvent.click(submit())
  const heading = await screen.findByRole('heading', { level: 2, name: 'Audit report' })
  await waitFor(() => expect(heading).toHaveFocus())
  return screen.getByTestId('audit-report')
}

describe('the report', () => {
  it('states the exact row count from the response', async () => {
    const view = await audited(report())
    expect(within(view).getByTestId('row-count')).toHaveTextContent(
      'exactly as many rows as the source table (61)',
    )
  })

  it('says when the row count differs', async () => {
    const base = report()
    const view = await audited(
      report({ source: { ...base.source!, release_rows: 50, row_count_exact: false } }),
    )
    const line = within(view).getByTestId('row-count')
    expect(line).toHaveTextContent('50 rows and the source 61')
    expect(line).not.toHaveTextContent('exactly as many rows')
  })

  it('lists a reproduced rare extreme by column and side, with the threshold from the response', async () => {
    const view = await audited(report())
    const items = within(view).getAllByTestId('extreme')
    expect(items[0]).toHaveTextContent('income: the source maximum is reproduced')
    expect(items[0]).toHaveTextContent('held by at most 7 people')
    expect(items[0]).toHaveAttribute('data-rare', 'true')
    expect(items[1]).toHaveTextContent('age: the source minimum is reproduced')
    expect(items[1]).not.toHaveTextContent('at most')
    expect(within(view).getByTestId('extremes-summary')).toHaveTextContent(
      '2 of 4 source extremes reappear in the release; 1 of them held by at most 7 people',
    )
    expect(view).not.toHaveTextContent(/at most 5 people/)
  })

  it('reports value-set copying and the singletons released', async () => {
    const view = await audited(report())
    expect(within(view).getByTestId('value-set')).toHaveTextContent(
      "income: 100% of 40 distinct released values are in the source's value set (copies the private value set)",
    )
    expect(within(view).getByTestId('value-set')).toHaveTextContent('3 of 9 one-person values')
  })

  it('reports copied records with the counts from the response, as evidence and not proof', async () => {
    const view = await audited(report())
    const line = within(view).getByTestId('records')
    expect(line).toHaveTextContent("10 of the source's 50 unique rows (20%) reappear")
    expect(line).toHaveTextContent('(copies records)')
    expect(line).toHaveTextContent('evidence, not proof')
  })

  it('gives no record verdict when rows are not distinctive', async () => {
    const base = report()
    const view = await audited(
      report({
        source: {
          ...base.source!,
          records: { ...base.source!.records, informative: false, copies_records: false },
        },
      }),
    )
    const line = within(view).getByTestId('records')
    expect(line).toHaveTextContent('no verdict is given')
    expect(line).not.toHaveTextContent('copies records')
  })

  it('states that no chance control is available', async () => {
    const view = await audited(report())
    expect(within(view).getByTestId('chance-note')).toHaveTextContent(
      'FIXTURE: no chance control is available for an arbitrary upload.',
    )
    expect(within(view).getByTestId('range-note')).toHaveTextContent('FIXTURE: no public range.')
    expect(view).not.toHaveTextContent(/\bsafe\b/i)
  })

  it('without a source, says the release was not compared', async () => {
    const view = await audited(report({ source: null }))
    expect(view).toHaveTextContent('No source table was given')
    expect(within(view).queryByTestId('row-count')).toBeNull()
  })

  it('says an unrecognised sheet was not read', async () => {
    const view = await audited(report({ sheet: NOT_RECOGNISED }))
    expect(within(view).getByTestId('sheet-not-recognised')).toHaveTextContent(
      'Not recognised as a SynthProof Privacy Data Sheet',
    )
    expect(within(view).queryByTestId('channels-panel')).toBeNull()
  })

  it('shows the channels panel and the signature line for a recognised sheet', async () => {
    const view = await audited(report({ sheet: SHEET }))
    expect(within(view).getByTestId('sheet-signature')).toHaveTextContent(
      'valid against the public key the sheet itself carries',
    )
    const panel = within(view).getByTestId('channels-panel')
    const c4 = panel.querySelector('li[data-channel="C4"]')
    expect(c4).not.toBeNull()
    expect(c4).toHaveTextContent('leak · RB1')
    expect(view).toHaveTextContent('The sheet declares 61 rows; the release has exactly that many.')
  })

  it('says a Croissant record with edited mirrors has an intact signed sheet, never "invalid"', async () => {
    const view = await audited(
      report({ sheet: { ...SHEET, kind: 'croissant', signature: 'record-altered' } }),
    )
    const line = within(view).getByTestId('sheet-signature')
    expect(line).toHaveTextContent('the embedded sheet is valid against the public key it carries')
    expect(line).toHaveTextContent('Trust the signed sheet, not the record')
    expect(line).not.toHaveTextContent(/INVALID|edited after signing, or signed/)
    expect(line).toHaveClass('text-seal')
    await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
    expect(line).toHaveTextContent('the signed sheet inside it was not changed')
    expect(line).not.toHaveTextContent(/does not check out|sheet was changed after it was signed/)
  })

  it('in plain English, a non-exact row count is not detected, never "does not give it away"', async () => {
    const base = report()
    const view = await audited(
      report({ source: { ...base.source!, release_rows: 62, row_count_exact: false } }),
    )
    await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
    const line = within(view).getByTestId('row-count')
    expect(line).not.toHaveTextContent(/does not give it away/)
    expect(line).toHaveTextContent('does not copy your exact row count')
    expect(line).toHaveTextContent('a count close to yours can still give it away')
  })

  it("calls the sheet's epsilon declared, never proved, whatever its signature", async () => {
    for (const signature of ['absent', 'invalid', 'valid-embedded-key'] as const) {
      const view = await audited(report({ sheet: { ...SHEET, signature, proved_eps: 0.1 } }))
      const panel = within(view).getByTestId('channels-panel')
      expect(panel).not.toHaveTextContent(/Proved ε/)
      expect(panel).toHaveTextContent('The sheet declares ε = 0.10; SynthProof did not prove it')
      await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
      expect(panel).not.toHaveTextContent(/privacy promise \(ε/)
      expect(panel).toHaveTextContent('The sheet says its privacy promise is ε = 0.10')
      cleanup()
      window.localStorage.clear()
    }
  })

  it('lists every boundary finding, including ones no channel row carries', async () => {
    const findings: ExternalSheet['findings'] = [
      {
        code: 'RB1',
        severity: 'leak',
        field: 'seed',
        finding: 'The sheet publishes the run seed.',
        consequence: 'c',
        remedy: 'r',
      },
      {
        code: 'RB3',
        severity: 'leak',
        field: 'fingerprint_scheme',
        finding: 'An unkeyed hash of the input.',
        consequence: 'A membership test.',
        remedy: 'Use a keyed HMAC.',
      },
      {
        code: 'RB7',
        severity: 'unverifiable',
        field: 'contribution_bound',
        finding: 'Up to 3 rows per person.',
        consequence: 'c7',
        remedy: 'r7',
      },
    ]
    const view = await audited(report({ sheet: { ...SHEET, findings } }))
    const items = within(view).getAllByTestId('boundary-finding')
    expect(items.map((i) => i.getAttribute('data-code'))).toEqual(['RB1', 'RB3', 'RB7'])
    const rb3 = items[1]
    expect(rb3).toHaveAttribute('data-in-channel', 'false')
    expect(rb3).toHaveTextContent('leak · RB3 · fingerprint_scheme')
    expect(rb3).toHaveTextContent('An unkeyed hash of the input.')
    expect(items[0]).toHaveAttribute('data-in-channel', 'true')
    expect(within(view).getByTestId('findings-summary')).toHaveTextContent(
      '3 boundary findings: 2 leaks, 1 unverifiable, 0 notes; 2 not in a channel row above.',
    )
    await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
    expect(rb3).toHaveTextContent('Leaks: published outside the privacy promise')
    expect(rb3).toHaveTextContent('a fingerprint of the real table')
    expect(rb3).toHaveTextContent('An unkeyed hash of the input.')
  })

  it('says when a recognised sheet has no boundary finding at all', async () => {
    const view = await audited(report({ sheet: SHEET }))
    expect(within(view).getByTestId('findings-summary')).toHaveTextContent(
      'The release-boundary checks returned no finding',
    )
    expect(within(view).queryAllByTestId('boundary-finding')).toHaveLength(0)
  })

  it('takes the report down when a chosen file changes or is removed', async () => {
    const view = await audited(report())
    expect(view).toBeInTheDocument()
    await choose('The source table (CSV, optional: only if you hold it)', csv('other.csv'))
    expect(screen.queryByTestId('audit-report')).toBeNull()

    await userEvent.click(submit())
    await screen.findByTestId('audit-report')
    await userEvent.click(screen.getByRole('button', { name: 'Remove other.csv' }))
    expect(screen.queryByTestId('audit-report')).toBeNull()
  })

  it('takes the report down when a different release is dropped in, or the release is removed', async () => {
    // The F3 review scenario exactly: report for release A, then B (or nothing) in the form.
    const view = await audited(report())
    expect(view).toBeInTheDocument()
    await choose('The release (CSV, required)', csv('release-b.csv'))
    expect(screen.queryByTestId('audit-report')).toBeNull()

    await userEvent.click(submit())
    await screen.findByTestId('audit-report')
    await userEvent.click(screen.getByRole('button', { name: 'Remove release-b.csv' }))
    expect(screen.queryByTestId('audit-report')).toBeNull()
    expect(submit()).toBeDisabled()
  })

  it('clears a failure alert when a new file is chosen', async () => {
    send.mockRejectedValue(new Error('release exceeds 25 MB'))
    render(<AuditRelease />)
    await choose('The release (CSV, required)', csv('release.csv'))
    await userEvent.click(submit())
    await screen.findByRole('alert')
    await choose('The release (CSV, required)', csv('smaller.csv'))
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('switches to plain English with the toggle', async () => {
    const view = await audited(report({ sheet: SHEET }))
    await userEvent.click(screen.getByRole('button', { name: /plain english/i }))
    expect(screen.getByRole('heading', { level: 2, name: 'What the check found' })).toBeInTheDocument()
    expect(within(view).getByTestId('row-count')).toHaveTextContent(
      'exactly as many rows as your table (61)',
    )
    expect(within(view).getAllByTestId('extreme')[0]).toHaveTextContent(
      'the largest value in your table appears in the release, and it belongs to at most 7 people',
    )
    expect(within(view).getByTestId('chance-note')).toHaveTextContent('no lookalike table')
    expect(screen.getByRole('button', { name: 'Check this release' })).toBeInTheDocument()
  })
})
