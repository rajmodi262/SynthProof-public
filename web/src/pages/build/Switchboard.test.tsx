/* Door 2, part 1: the switchboard.
 *
 * What could go wrong: a switch that does not change the sheet field the checker reads, a
 * preset that sets the wrong recipe, a verdict or measured range drawn from anything but the
 * API's answer, and an API failure that leaves the page looking as if the checker had agreed.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'

import type { Channel } from '@/types'
import { channelsReport } from './channelsApi'
import {
  activeForm,
  AUDITED_MITIGATED,
  buildSheet,
  headline,
  headlineText,
  NAIVE,
  reasonFor,
  SYNTHPROOF_DEFAULTS,
} from './recipe'
import { Switchboard } from './Switchboard'

vi.mock('./channelsApi', () => ({ channelsReport: vi.fn() }))

const measure = (lo: number, hi: number, above: number) => ({
  audited_eps_min: lo,
  audited_eps_max: hi,
  above_proved: above,
  configurations: 13,
  max_ceiling: 22.44,
})

function ch(channel: string, verdict: Channel['verdict'], extra: Partial<Channel> = {}): Channel {
  return {
    channel,
    name: `name of ${channel}`,
    published: verdict !== 'withheld',
    how: `how ${channel}`,
    check: 'RB0',
    checker_outside: verdict !== 'inside' && verdict !== 'withheld',
    verdict,
    findings: [],
    measured: { naive: measure(0, 0, 0), mitigated: measure(0, 0, 0) },
    ...extra,
  }
}

// A stand-in for the API that answers from the sheet, so a test can see a switch move a verdict.
function fakeReport(sheet: Record<string, unknown>) {
  const channels: Channel[] = [ch('C1', 'unverifiable')]
  channels.push(
    ch('C2', sheet.release_rows_source ? 'unverifiable' : 'leak', {
      measured: { naive: measure(18.84, 22.44, 13), mitigated: measure(0, 0, 0) },
    }),
  )
  channels.push(ch('C3', sheet.domain_source === 'declared' ? 'inside' : 'leak'))
  channels.push(ch('C4', sheet.seed === null ? 'withheld' : 'leak'))
  const ev = (sheet.evaluation ?? {}) as Record<string, unknown>
  const v: Channel['verdict'] = sheet.evaluation_privacy ? 'outside' : 'leak'
  if ('trtr_f1' in ev) channels.push(ch('C5', v, { measured: { naive: measure(0, 22.44, 7) } }))
  if ('correlation_error' in ev) channels.push(ch('C6', v, { measured: null }))
  if ('tstr_f1' in ev) channels.push(ch('C7', v), ch('C8', v))
  return Promise.resolve({ channels, configurations: 13, sources: [] })
}

const lastSheet = () => vi.mocked(channelsReport).mock.calls.at(-1)![0]

beforeEach(() => {
  vi.mocked(channelsReport).mockImplementation(fakeReport)
})
afterEach(() => vi.clearAllMocks())

describe('buildSheet', () => {
  it('maps the row-count switch onto num_rows and release_rows_source', () => {
    expect(buildSheet(NAIVE)).not.toHaveProperty('release_rows_source')
    expect(buildSheet(NAIVE).num_rows).toBeTruthy()
    expect(buildSheet({ ...NAIVE, rows: 'declared' }).release_rows_source).toBe('declared')
  })

  it('maps the bounds switch onto domain_source', () => {
    expect(buildSheet(NAIVE).domain_source).toBe('inferred-nonprivate')
    expect(buildSheet({ ...NAIVE, bounds: 'schema' }).domain_source).toBe('declared')
    expect(buildSheet({ ...NAIVE, bounds: 'dp' }).domain_source).toBe('dp-estimated')
  })

  it('marks no audited lane for a DP-estimated domain, which no channel audit measured', () => {
    expect(activeForm('C3', NAIVE)).toBe('naive')
    expect(activeForm('C3', { ...NAIVE, bounds: 'schema' })).toBe('mitigated')
    expect(activeForm('C3', { ...NAIVE, bounds: 'dp' })).toBeNull()
  })

  it('withholds the seed as an explicit null, never by leaving the key out', () => {
    expect(buildSheet(NAIVE).seed).toBe('published')
    const withheld = buildSheet({ ...NAIVE, seed: 'withheld' })
    expect(withheld).toHaveProperty('seed')
    expect(withheld.seed).toBeNull()
  })

  it('publishes each score under the key the checker maps to its channel', () => {
    const only = (k: 'trtr' | 'corr' | 'tstr') =>
      buildSheet({ ...NAIVE, trtr: false, corr: false, tstr: false, [k]: true }).evaluation
    expect(Object.keys(only('trtr') as object)).toEqual(['trtr_f1'])
    expect(Object.keys(only('corr') as object)).toEqual(['correlation_error'])
    expect(Object.keys(only('tstr') as object)).toEqual(['tstr_f1'])
  })

  it('omits evaluation (and its label) when no score is published', () => {
    const none = buildSheet({ ...SYNTHPROOF_DEFAULTS, trtr: false, corr: false, tstr: false })
    expect(none).not.toHaveProperty('evaluation')
    expect(none).not.toHaveProperty('evaluation_privacy')
  })

  it('labels the scores outside epsilon only when asked', () => {
    expect(buildSheet(NAIVE)).not.toHaveProperty('evaluation_privacy')
    expect(buildSheet(SYNTHPROOF_DEFAULTS).evaluation_privacy).toBeTruthy()
  })

  it('carries no invented number anywhere in the sheet', () => {
    const values = (o: unknown): unknown[] =>
      o !== null && typeof o === 'object' ? Object.values(o).flatMap(values) : [o]
    for (const r of [NAIVE, SYNTHPROOF_DEFAULTS, AUDITED_MITIGATED]) {
      for (const v of values(buildSheet(r))) {
        expect(typeof v === 'number' || /\d/.test(String(v))).toBe(false)
      }
    }
  })
})

describe('headline and reasons', () => {
  it('counts leaks and not-covered channels around the table, not the table itself', () => {
    const h = headline([
      ch('C1', 'unverifiable'),
      ch('C2', 'leak'),
      ch('C3', 'leak'),
      ch('C4', 'withheld'),
      ch('C7', 'outside'),
      ch('C2', 'unverifiable'),
    ])
    expect(h).toEqual({ leaks: 2, notCovered: 2 })
    expect(headlineText(h)).toBe('2 leaks · 2 not covered')
    expect(headlineText({ leaks: 1, notCovered: 0 })).toBe('1 leak · 0 not covered')
  })

  it('has a reason for every verdict, falling back by verdict for unknown channels', () => {
    expect(reasonFor({ channel: 'C4', verdict: 'leak' })).toMatch(/replay/)
    expect(reasonFor({ channel: 'other', verdict: 'outside' })).toMatch(/outside epsilon/)
  })
})

describe('Switchboard', () => {
  it('asks the checker about the naive recipe first and renders its verdicts', async () => {
    render(<Switchboard debounceMs={0} />)
    await waitFor(() => expect(screen.getByTestId('headline')).toHaveTextContent('7 leaks'))
    expect(lastSheet()).toEqual(buildSheet(NAIVE))
    expect(screen.getByTestId('headline')).toHaveTextContent('7 leaks · 0 not covered')

    const c2 = document.querySelector('[data-channel="C2"]') as HTMLElement
    expect(within(c2).getByText('leak')).toBeInTheDocument()
    expect(within(c2).getByTestId('reason')).toHaveTextContent(/exact count/i)
    // The measured range and the above-proved count come from the API, for the active form.
    expect(within(c2).getByText('audited ε 18.84–22.44')).toBeInTheDocument()
    const active = c2.querySelector('[data-active="true"]') as HTMLElement
    expect(active.dataset.form).toBe('naive')
    expect(active).toHaveTextContent(
      'above the proved epsilon of the audited releases in 13 of 13 configurations',
    )

    // A channel no audit covered says so, never shows a bar.
    const c6 = document.querySelector('[data-channel="C6"]') as HTMLElement
    expect(c6).toHaveTextContent('not audited')
  })

  it('rebuilds the sheet when a switch changes', async () => {
    const user = userEvent.setup()
    render(<Switchboard debounceMs={0} />)
    await waitFor(() => expect(channelsReport).toHaveBeenCalled())

    await user.click(screen.getByLabelText('declared in advance'))
    await waitFor(() => expect(lastSheet().release_rows_source).toBe('declared'))
    await waitFor(() =>
      expect(document.querySelector('[data-channel="C2"]')).toHaveAttribute(
        'data-verdict',
        'unverifiable',
      ),
    )

    await user.click(screen.getByLabelText('declared schema'))
    await waitFor(() => expect(lastSheet().domain_source).toBe('declared'))

    await user.click(screen.getByLabelText('withheld'))
    await waitFor(() => expect(lastSheet().seed).toBeNull())
    await waitFor(() =>
      expect(document.querySelector('[data-channel="C4"]')).toHaveAttribute(
        'data-verdict',
        'withheld',
      ),
    )

    // Unpublishing a score removes it from the sheet and lists it as not published.
    const trtr = screen.getByRole('group', { name: /TRTR/ })
    await user.click(within(trtr).getByLabelText('don’t publish'))
    await waitFor(() => expect(lastSheet().evaluation).not.toHaveProperty('trtr_f1'))
    await waitFor(() =>
      expect(document.querySelector('[data-channel="C5"]')).toHaveAttribute(
        'data-verdict',
        'not-published',
      ),
    )

    await user.click(screen.getByLabelText('labelled outside ε'))
    await waitFor(() => expect(lastSheet().evaluation_privacy).toBeTruthy())
  })

  it('applies each preset in full', async () => {
    const user = userEvent.setup()
    render(<Switchboard debounceMs={0} />)
    await waitFor(() => expect(channelsReport).toHaveBeenCalled())
    expect(screen.getByRole('button', { name: 'Naive release' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )

    await user.click(screen.getByRole('button', { name: 'SynthProof defaults' }))
    await waitFor(() => expect(lastSheet()).toEqual(buildSheet(SYNTHPROOF_DEFAULTS)))
    expect(screen.getByRole('button', { name: 'SynthProof defaults' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.getByLabelText('declared in advance')).toBeChecked()
    expect(screen.getByLabelText('declared schema')).toBeChecked()
    expect(screen.getByLabelText('withheld')).toBeChecked()
    await waitFor(() =>
      expect(screen.getByTestId('headline')).toHaveTextContent('0 leaks · 5 not covered'),
    )

    await user.click(screen.getByRole('button', { name: 'Fewest channels' }))
    await waitFor(() => expect(lastSheet()).toEqual(buildSheet(AUDITED_MITIGATED)))

    await user.click(screen.getByRole('button', { name: 'Naive release' }))
    await waitFor(() => expect(lastSheet()).toEqual(buildSheet(NAIVE)))
    expect(screen.getByLabelText('exact count')).toBeChecked()
  })

  it('shows a failure visibly and retries on request', async () => {
    vi.mocked(channelsReport).mockRejectedValueOnce(new Error('503: down'))
    const user = userEvent.setup()
    render(<Switchboard debounceMs={0} />)
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('503: down')
    expect(screen.getByTestId('headline')).toHaveTextContent('No verdict')

    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(screen.getByTestId('headline')).toHaveTextContent('7 leaks'))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
