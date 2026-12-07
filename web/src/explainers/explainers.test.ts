/* The ledger explainer for a pre-fix entry (F0 review of 83cfe39).
 *
 * GET /api/ledger withholds the entry_id and hash of an entry that still stores its run seed:
 * entry_id reads 'withheld-<position>' and hash reads 'withheld'. The explainer used to slice
 * both and append an ellipsis, so it showed 'withheld-1…' and 'withheld…' as if they were
 * truncated values, with no reason given.
 */
import { describe, expect, it } from 'vitest'

import type { LedgerState } from '@/types'
import { EXPLAINERS } from './explainers'

const STORED = {
  entry_id: '0123456789abcdef0123',
  mechanism_name: 'pairwise',
  eps_spent: 0.5,
  hash: 'c'.repeat(64),
  prev_hash: 'b'.repeat(64),
  timestamp: '2026-11-06T00:00:01Z',
  seed: null,
  withheld: ['seed'],
}

const LEGACY = {
  ...STORED,
  entry_id: 'withheld-1',
  hash: 'withheld',
  prev_hash: '0'.repeat(64),
  withheld: ['seed', 'run_id', 'entry_id', 'hash'],
}

function ledgerParams(entries: unknown[], index: number) {
  const ledger = {
    verified: true,
    head: 'a'.repeat(64),
    count: entries.length,
    total_eps_spent: 1,
    eps_by_actor: {},
    entries,
  } as unknown as LedgerState
  const params = EXPLAINERS.ledger.params({ result: null, ledger, selectedLedgerIndex: index })
  return Object.fromEntries(params.map((p) => [p.label, p.value]))
}

describe('ledger explainer', () => {
  it('says why a pre-fix entry withholds its id and hash, with no ellipsis', () => {
    const p = ledgerParams([LEGACY, STORED], 0)
    for (const label of ['Entry ID', 'Entry Hash']) {
      expect(p[label]).toBe('withheld (pre-fix entry stores its run seed)')
      expect(p[label]).not.toContain('…')
    }
    // Shown as stored: the next entry's prev_hash cannot be recomputed without the entry_id.
    expect(p['Previous Hash']).toBe('0'.repeat(16) + '…')
  })

  it('still truncates a stored id and hash', () => {
    const p = ledgerParams([LEGACY, STORED], 1)
    expect(p['Entry ID']).toBe('0123456789abcdef…')
    expect(p['Entry Hash']).toBe('c'.repeat(16) + '…')
  })
})
