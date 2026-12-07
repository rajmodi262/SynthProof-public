/* The legacy console at /static/index.html (F0 review of 83cfe39).
 *
 * GET /api/ledger withholds the entry_id of a pre-fix entry (one that still stores its run seed)
 * as 'withheld-<position>'. The legacy console labelled each ledger row with
 * entry_id.substring(0, 6), so every pre-fix row read '#withhe': identical rows whose label looks
 * like a truncated id. This runs the page's own inline script in jsdom against a stubbed
 * /api/ledger and reads the rendered rows.
 */
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'

const PAGE = path.resolve(__dirname, '../../../synthproof/api/static/index.html')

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

function legacy(position: number) {
  return {
    ...STORED,
    entry_id: `withheld-${position}`,
    hash: 'withheld',
    withheld: ['seed', 'run_id', 'entry_id', 'hash'],
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

/** Loads the page's markup into the test document and runs its inline script once. */
async function renderLedger(entries: unknown[]): Promise<string[]> {
  const page = new DOMParser().parseFromString(readFileSync(PAGE, 'utf8'), 'text/html')
  const scripts = Array.from(page.querySelectorAll('script'), (s) => s.textContent ?? '')
  page.querySelectorAll('script').forEach((s) => s.remove())
  document.body.innerHTML = page.body.innerHTML
  const body = JSON.stringify({ verified: true, count: entries.length, entries })
  vi.stubGlobal('fetch', async () => ({ json: async () => JSON.parse(body) }))
  for (const src of scripts) new Function(src)()
  // fetchLedger() runs on load: let its awaited promises settle.
  for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0))
  const rows = document.querySelectorAll('#ledgerContainer .ledger-item')
  return Array.from(rows, (row) => row.querySelector('span')?.textContent ?? '')
}

describe('legacy console ledger list', () => {
  it('labels each pre-fix entry by its position and says the id is withheld', async () => {
    const labels = await renderLedger([legacy(1), legacy(2), STORED])
    expect(labels).toHaveLength(3)
    expect(labels[0]).toBe('#1 (id withheld)')
    expect(labels[1]).toBe('#2 (id withheld)')
    for (const label of labels) expect(label).not.toBe('#withhe')
    expect(new Set(labels).size).toBe(3)
  })

  it('still shows a stored entry by its id prefix', async () => {
    const labels = await renderLedger([legacy(1), STORED])
    expect(labels[1]).toBe('#012345')
  })
})
