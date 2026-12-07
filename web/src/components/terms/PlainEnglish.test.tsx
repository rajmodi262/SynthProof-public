/* Plain-English mode. What could go wrong, and is pinned here:
 *
 *   the toggle changes nothing, or changes only some panels
 *   the choice is forgotten on reload, or a blocked localStorage throws and blanks the console
 *   a component rendered without the provider (every other test) loses its expert wording
 *   the plain vocabulary drifts into the claims the project forbids: calling a release "safe",
 *   or a hand-typed result figure
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'

import {
  PLAIN_STORAGE_KEY,
  PlainEnglishProvider,
  PlainEnglishToggle,
  useTerms,
} from './PlainEnglish'
import { PHRASES, TERMS } from './terms'
import { KpiRow } from '../KpiRow'
import { ChannelsPanel } from '../ChannelsPanel'
import { LedgerChain } from '../LedgerChain'
import type { Channel, LedgerState } from '@/types'

vi.mock('@/lib/api', () => ({ api: {}, runRelease: vi.fn() }))

const measure = {
  audited_eps_min: 0,
  audited_eps_max: 0,
  above_proved: 0,
  configurations: 4,
  max_ceiling: 1,
}
const CHANNELS: Channel[] = [
  {
    channel: 'C2',
    name: 'row count',
    published: true,
    how: 'num_rows = 301',
    check: 'RB2',
    checker_outside: true,
    verdict: 'leak',
    findings: ['RB2 leak'],
    measured: { naive: measure, mitigated: measure },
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

const LEDGER: LedgerState = {
  verified: true,
  head: 'a'.repeat(64),
  count: 1,
  total_eps_spent: 1,
  eps_by_actor: {},
  entries: [
    {
      entry_id: 'e1',
      mechanism_name: 'pairwise',
      eps_spent: 1,
      hash: 'b'.repeat(64),
      prev_hash: '0'.repeat(64),
      timestamp: '2026-11-04T00:00:00Z',
    },
  ] as LedgerState['entries'],
}

function Console() {
  return (
    <PlainEnglishProvider>
      <PlainEnglishToggle />
      <KpiRow result={null} ledger={LEDGER} activeExplainer={null} onOpenExplainer={() => {}} />
      <ChannelsPanel channels={CHANNELS} provedEps={1} />
      <LedgerChain ledger={LEDGER} onRefresh={() => {}} />
    </PlainEnglishProvider>
  )
}

const toggle = () => screen.getByRole('button', { name: /plain english/i })

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.restoreAllMocks())

describe('plain-English mode', () => {
  it('starts in the expert wording', () => {
    render(<Console />)
    expect(toggle()).toHaveAttribute('aria-pressed', 'false')
    expect(screen.getByText('PRIVACY · PROVED')).toBeInTheDocument()
    expect(screen.getByText('AUDIT · CEILING')).toBeInTheDocument()
    expect(screen.getByText('leak · RB2')).toBeInTheDocument()
    expect(screen.getByText('Merkle Hash Corruption')).toBeInTheDocument()
  })

  it('switches labels across the console when toggled, and back', async () => {
    render(<Console />)
    await userEvent.click(toggle())

    expect(toggle()).toHaveAttribute('aria-pressed', 'true')
    // KPI cards
    expect(screen.getByText('Privacy promised')).toBeInTheDocument()
    expect(screen.getByText('Most this test could catch')).toBeInTheDocument()
    expect(screen.queryByText('PRIVACY · PROVED')).not.toBeInTheDocument()
    expect(screen.queryByText('AUDIT · CEILING')).not.toBeInTheDocument()
    // Channels: a sentence per verdict instead of an RB code
    expect(screen.getByText('Leaks: published outside the privacy promise')).toBeInTheDocument()
    expect(screen.getByText('Not published')).toBeInTheDocument()
    expect(screen.queryByText('leak · RB2')).not.toBeInTheDocument()
    expect(screen.getByText('not tested')).toBeInTheDocument()
    // Ledger
    expect(screen.getByText("Corrupt the chain's fingerprint")).toBeInTheDocument()
    expect(screen.getByText(/logbook check: no changes found/i)).toBeInTheDocument()

    await userEvent.click(toggle())
    expect(screen.getByText('PRIVACY · PROVED')).toBeInTheDocument()
    expect(screen.getByText('leak · RB2')).toBeInTheDocument()
  })

  it('remembers the choice across a reload', async () => {
    const { unmount } = render(<Console />)
    await userEvent.click(toggle())
    expect(window.localStorage.getItem(PLAIN_STORAGE_KEY)).toBe('1')
    unmount()

    render(<Console />)
    expect(toggle()).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText('Privacy promised')).toBeInTheDocument()
  })

  it('still works when storage is blocked', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('blocked', 'SecurityError')
    })
    render(<Console />)
    expect(screen.getByText('PRIVACY · PROVED')).toBeInTheDocument()
    await userEvent.click(toggle())
    expect(screen.getByText('Privacy promised')).toBeInTheDocument()
  })

  it('defaults to the expert wording without a provider', () => {
    function Probe() {
      const { plain, t } = useTerms()
      return <p>{`${plain}:${t('kpi.ceiling.key')}`}</p>
    }
    render(<Probe />)
    expect(screen.getByText('false:AUDIT · CEILING')).toBeInTheDocument()
  })
})

describe('the plain vocabulary', () => {
  const plainTexts = [
    ...Object.values(TERMS).map((t) => t.plain),
    // Phrases rendered with placeholder values, so their fixed wording is checked too.
    PHRASES['channels.footer'].plain('X', 4),
    PHRASES['range.exceeded'].plain('X', 'Y'),
    PHRASES['range.within'].plain('Y'),
    PHRASES['range.plainAudited'].plain('X', 'P', true),
    PHRASES['range.plainCeiling'].plain('Y', 'X'),
    PHRASES['upload.textCode'].plain('X', '"N"', 'P'),
    PHRASES['upload.treatAsMissing'].plain('"N"', 'X'),
    PHRASES['upload.rows'].plain(2),
    PHRASES['upload.cost'].plain('X', 'Y'),
    PHRASES['upload.threshold'].plain('T'),
    PHRASES['upload.bins'].plain(2),
    PHRASES['upload.done'].plain('X', 'Y', 2),
    PHRASES['upload.unlisted'].plain('X', 2, 'P'),
    PHRASES['upload.passing'].plain(2, 3, 'T'),
    PHRASES['realReleases.seedRange'].plain(1, 2, 3, 4, 5, 6),
    PHRASES['realReleases.seedRange'].plain(1, 1, 3, 1, 0, 1),
    PHRASES['audit.shape'].plain(2, 1),
    PHRASES['audit.rowCount'].plain(true, 2, 2),
    PHRASES['audit.rowCount'].plain(false, 2, 3),
    PHRASES['audit.columns'].plain(1, 2, 3),
    PHRASES['audit.extremes'].plain(4, 2, 1, 5),
    PHRASES['audit.extreme'].plain('X', 'min', true, 5),
    PHRASES['audit.extreme'].plain('X', 'max', false, 5),
    PHRASES['audit.valueSet'].plain('X', 2, 'P', 1, 3, true, true),
    PHRASES['audit.valueSet'].plain('X', 2, 'P', 0, 3, false, false),
    PHRASES['audit.findingsSummary'].plain(3, 1, 1, 1, 2),
    PHRASES['audit.findingsSummary'].plain(1, 0, 0, 1, 1),
    PHRASES['channels.footerDeclared'].plain('X', 4),
    PHRASES['channels.footerDeclared'].plain('', 1),
    PHRASES['audit.sheetRows'].plain(2, true),
    PHRASES['audit.sheetRows'].plain(2, false),
    PHRASES['jobs.cancelledNote'].plain(2),
    PHRASES['releases.selectLabel'].plain('M', 'D', 'T'),
    PHRASES['releases.verdictCounts'].plain(0, 1, 2, 3, 4),
    PHRASES['releases.previewCaption'].plain(2, 3),
  ]

  it('never calls a release safe or a leak absent', () => {
    for (const text of plainTexts) {
      expect(text, text).not.toMatch(
        /\bsafe\b|\bsecure\b|no leakage|nothing leaked|cannot leak|\bno leaks?\b|does not leak/i,
      )
      // F3 review: a check that did not find a channel says so; it never says the channel is
      // not there ("so the row count does not give it away").
      expect(text, text).not.toMatch(/(does not|doesn't|cannot|can't) give (it|anything) away/i)
    }
  })

  it('types no result figure: values come from the API, not the dictionary', () => {
    for (const text of plainTexts) expect(text, text).not.toMatch(/\d+\.\d+/)
  })

  it('has a plain form for every expert term', () => {
    for (const [key, term] of Object.entries(TERMS)) {
      expect(term.plain.trim(), key).not.toBe('')
      expect(term.expert.trim(), key).not.toBe('')
    }
  })
})
