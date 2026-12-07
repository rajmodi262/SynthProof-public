/* W14f and W14g on the real-releases page. The fixture's numbers are deliberately not the
 * committed ones, so a passing test cannot be reading a figure typed into a component; both
 * sections are absent when the server has no result file.
 */
import { render, screen, within } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { describe, expect, it } from 'vitest'

import type { CrcEvidence } from '@/pages/alice/api'
import { CrossLibrary } from './CrossLibrary'
import { MembershipTest } from './MembershipTest'

const MEMBERSHIP: NonNullable<CrcEvidence['membership_test']> = {
  library: 'somelib 9.9',
  rows: 1234,
  targets: 3,
  arms: [
    {
      arm: 'default',
      stated_epsilon: 2,
      appears_in: { k: 41, n: 60 },
      appears_out: { k: 0, n: 60 },
      eps_lower_bound: 3.21,
      eps_ceiling: 3.5,
      delta_needed: 0.61,
    },
    {
      arm: 'public_range_fix',
      stated_epsilon: 2,
      appears_in: { k: 0, n: 30 },
      appears_out: { k: 0, n: 30 },
      eps_lower_bound: 0,
      eps_ceiling: 2.9,
      delta_needed: null,
    },
  ],
  predictions: [
    { id: 'Z1', outcome: 'held' },
    { id: 'Z2', outcome: 'not testable' },
  ],
  source: 'results/x/membership.json',
}

const CROSS: NonNullable<CrcEvidence['cross_library']> = {
  cells_ran: 5,
  cells_copying: 3,
  cells_mixed: 1,
  cells_did_not_run: 2,
  decoy_hits: 0,
  cells: [
    {
      library: 'liba 1.0',
      algorithm: 'm1',
      classification: 'copies',
      releases_ran: 4,
      releases_with_planted_value: 4,
      decoy_hits: 0,
    },
    {
      library: 'libb 2.0',
      algorithm: 'm2',
      classification: 'did not run',
      releases_ran: 0,
      releases_with_planted_value: 0,
      decoy_hits: 0,
    },
  ],
  predictions: [{ id: 'Y6', outcome: 'did not hold' }],
  source: 'results/x/cross.json',
}

describe('MembershipTest', () => {
  it('shows each arm from the response, and the delta only where one is given', () => {
    render(<MembershipTest data={MEMBERSHIP} />)
    const [dflt, fix] = screen.getAllByTestId('membership-arm')
    expect(within(dflt).getByTestId('appears-in')).toHaveTextContent('41 of 60')
    expect(within(dflt).getByTestId('appears-out')).toHaveTextContent('0 of 60')
    expect(within(dflt).getByTestId('eps-bound')).toHaveTextContent('3.21')
    expect(within(dflt).getByTestId('delta')).toHaveTextContent('0.61')
    expect(within(fix).queryByTestId('delta')).toBeNull()
    expect(within(fix).getByText(/Not detected by this test/)).toBeInTheDocument()
    expect(screen.getByText(/1,234 rows/)).toBeInTheDocument()
    expect(screen.getByText('Z2 not testable')).toBeInTheDocument()
  })

  it('is absent without data', () => {
    const { container } = render(<MembershipTest data={null} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('CrossLibrary', () => {
  it('shows the headline counts and one row per cell from the response', () => {
    render(<CrossLibrary data={CROSS} />)
    const head = screen.getByTestId('cross-headline')
    expect(head).toHaveTextContent('Of 5 library and method combinations that ran, 3 released')
    expect(head).toHaveTextContent('2 did not finish')
    const rows = screen.getAllByTestId('cross-row')
    expect(rows).toHaveLength(2)
    expect(rows[0]).toHaveTextContent('liba 1.0')
    expect(rows[0]).toHaveTextContent('4 of 4')
    expect(rows[1]).toHaveTextContent('did not run')
    expect(screen.getByText('Y6 did not hold')).toBeInTheDocument()
  })

  it('is absent without data', () => {
    const { container } = render(<CrossLibrary data={undefined} />)
    expect(container).toBeEmptyDOMElement()
  })
})
