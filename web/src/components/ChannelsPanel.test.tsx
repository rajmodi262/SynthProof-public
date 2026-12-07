/* ChannelsPanel: the console face of results/CHANNEL_AUDIT.md.
 *
 * The two ways this panel could argue the wrong thing: presenting a channel no audit covered as
 * if it had been measured, and counting a withheld seed as an open channel.
 */
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'

import { ChannelsPanel } from './ChannelsPanel'
import type { Channel } from '@/types'

const measure = (lo: number, hi: number) => ({
  audited_eps_min: lo,
  audited_eps_max: hi,
  above_proved: hi > 1 ? 4 : 0,
  configurations: 4,
  max_ceiling: 22.44,
})

const rows: Channel[] = [
  {
    channel: 'C2',
    name: 'row count',
    published: true,
    how: 'num_rows = 301',
    check: 'RB2',
    checker_outside: true,
    verdict: 'leak',
    findings: ['RB2 leak'],
    measured: { naive: measure(18.84, 22.44), mitigated: measure(0, 0) },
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
    measured: { naive: measure(9.14, 16.5), mitigated: measure(0, 0) },
  },
  {
    channel: 'other',
    name: 'evaluation.mia_auc',
    published: true,
    how: '= 0.5',
    check: 'RB4',
    checker_outside: true,
    verdict: 'outside',
    findings: ['RB4 note'],
    measured: null,
  },
]

describe('ChannelsPanel', () => {
  it('shows the measured ranges and the open-channel count', () => {
    render(<ChannelsPanel channels={rows} provedEps={1} />)
    expect(screen.getByText('18.84–22.44 | 0.00')).toBeInTheDocument()
    // One leak (C2). The unaudited measurement is outside epsilon by declaration, not a leak;
    // the withheld seed is neither.
    expect(screen.getByText('1 leak')).toBeInTheDocument()
    expect(screen.getByText('withheld · RB1')).toBeInTheDocument()
    expect(screen.getByText('outside ε · RB4')).toBeInTheDocument()
  })

  it('never shows a measurement for a channel no audit covered', () => {
    render(<ChannelsPanel channels={rows} provedEps={1} />)
    const other = document.querySelector('[data-channel="other"]')
    expect(other).toHaveTextContent('not audited')
  })

  it('renders nothing without channels', () => {
    const { container } = render(<ChannelsPanel channels={[]} provedEps={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})
