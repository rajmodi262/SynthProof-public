/* Catch Alice (Door 1). The API module is mocked; these tests pin the page's logic:
 * the secret world is shown only after a guess, each round asks the server for the right
 * channels, the tally and the bound come from the responses, the replay marks the matching world,
 * and the finale reads its counts from the evidence rather than typing them in.
 */
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { CatchAlice } from '../CatchAlice'
import type {
  AliceChallenge,
  AliceChannel,
  AliceEvidence,
  AliceSimulation,
  AliceVerdict,
} from './api'
import { aliceApi } from './api'
import { addResult, EMPTY_TALLY, nextStep, pct, rate } from './game'

vi.mock('./api', () => ({
  aliceApi: {
    challenge: vi.fn(),
    replay: vi.fn(),
    guess: vi.fn(),
    simulate: vi.fn(),
    evidence: vi.fn(),
    realReleases: vi.fn(),
  },
}))

const api = vi.mocked(aliceApi)

let counter = 0

function challenge(publish: AliceChannel[]): AliceChallenge {
  counter += 1
  return {
    challenge_id: `c${counter}`,
    alice: {
      age: 67,
      education_num: 11,
      hours_per_week: 29,
      workclass: 'Public',
      high_income: 'Yes',
    },
    publish,
    published: {
      row_count: publish.includes('row_count') ? 301 : null,
      age_min: publish.includes('bounds') ? 20 : null,
      age_max: publish.includes('bounds') ? 67 : null,
      seed: publish.includes('seed') ? 424242 : null,
    },
    synthetic_rows: 300,
    sample_rows: [
      {
        age: 40.5,
        education_num: 9.2,
        hours_per_week: 38.1,
        workclass: 'Private',
        high_income: 'No',
      },
    ],
    look_alikes: 3,
    look_alike_rule: 'same workclass, same income, and age within 3 years of 67',
    real_look_alikes_without_alice: 6,
    real_look_alikes_with_alice: 7,
    rows_with_alice: 301,
    rows_without_alice: 300,
    proved_eps: 0.99995,
    delta: 0.01,
    dp_bound: 0.7337,
    mechanism: 'pairwise',
  }
}

function verdict(id: string, decided: AliceVerdict['decided_by'], correct = true): AliceVerdict {
  return {
    challenge_id: id,
    guess: 'in',
    truth: correct ? 'in' : 'out',
    correct,
    decided_by: decided,
    reason: `reason for ${decided}`,
    proved_eps: 0.99995,
    seed: 1,
    sheet: {},
    channels: [
      {
        channel: 'C1',
        name: 'synthetic table',
        published: true,
        how: 'the released rows',
        check: 'RB5',
        checker_outside: false,
        verdict: 'inside',
        findings: ['RB5 note'],
        measured: null,
      },
    ],
    configurations: 13,
  }
}

const measure = (lo: number, hi: number, above: number) => ({
  audited_eps_min: lo,
  audited_eps_max: hi,
  above_proved: above,
  configurations: 13,
  max_ceiling: 22.44,
})

const EVIDENCE: AliceEvidence = {
  configurations: 13,
  channels: {
    C7: { naive: measure(0, 0, 0), mitigated: measure(0, 0, 0) },
    C8: { naive: measure(8.43, 18.84, 13), mitigated: measure(8.43, 18.84, 13) },
  },
  sources: ['results/channel_audit/channel_audit.json'],
  checker: {
    W14: { configurations: 1, missed: 0, over_flags: 4 },
    W14b: { configurations: 12, missed: 0, over_flags: 60 },
  },
  missed: 0,
  over_flags: 64,
  proved_eps_min: 0.99995,
  proved_eps_max: 0.99995,
}

function sim(publish: AliceChannel[], winRate: number): AliceSimulation {
  return {
    publish,
    decided_by: publish.length ? (publish[0] as AliceSimulation['decided_by']) : 'table',
    attacker: 'counts look-alikes',
    trials_requested: 100,
    trials: 100,
    wins: Math.round(winRate * 100),
    win_rate: winRate,
    ci95_low: winRate - 0.1,
    ci95_high: Math.min(1, winRate + 0.1),
    proved_eps: 0.99995,
    delta: 0.01,
    dp_bound: 0.7337,
    elapsed_seconds: 4.2,
    cap_note: null,
  }
}

beforeEach(() => {
  counter = 0
  window.scrollTo = vi.fn() as unknown as typeof window.scrollTo // jsdom has none
  vi.clearAllMocks()
  api.challenge.mockImplementation(async (publish) => challenge(publish))
  api.evidence.mockResolvedValue(EVIDENCE)
  api.realReleases.mockRejectedValue(new Error('results/crc/ is not present'))
  api.guess.mockImplementation(async (id) => verdict(id, 'table'))
  api.simulate.mockImplementation(async (publish) => sim(publish, 0.52))
  api.replay.mockImplementation(async (id) => ({
    challenge_id: id,
    seed: 424242,
    published_sha256: 'a'.repeat(64),
    in_sha256: 'a'.repeat(64),
    out_sha256: 'b'.repeat(64),
    match: 'in' as const,
  }))
})

const click = (name: RegExp) => fireEvent.click(screen.getByRole('button', { name }))

describe('game arithmetic', () => {
  it('tallies and formats', () => {
    const t = addResult(addResult(EMPTY_TALLY, true), false)
    expect(t).toEqual({ played: 2, won: 1 })
    expect(rate(t)).toBe(0.5)
    expect(rate(EMPTY_TALLY)).toBeNull()
    expect(pct(0.7337)).toBe('73%')
    expect(pct(null)).toBe('—')
    expect(nextStep('intro')).toBe(1)
    expect(nextStep(5)).toBe('finale')
    expect(nextStep('finale')).toBe('finale')
  })
})

describe('CatchAlice', () => {
  it('introduces Alice and the bound from a live release', async () => {
    render(<CatchAlice animationMs={0} />)
    const card = await screen.findByRole('figure', { name: /alice's record/i })
    expect(within(card).getByText('67')).toBeInTheDocument()
    expect(within(card).getByText('Public')).toBeInTheDocument()
    expect(screen.getByText('73%')).toBeInTheDocument()
    expect(api.challenge).toHaveBeenCalledWith([])
    expect(screen.getByRole('link', { name: /all doors/i })).toHaveAttribute('href', '#/')
  })

  it('round 1 reveals the world only after a guess, and keeps a tally', async () => {
    render(<CatchAlice animationMs={0} />)
    await screen.findByRole('figure', { name: /alice's record/i })
    click(/start round 1/i)
    await screen.findByText(/only the table/i, { selector: 'h1' })
    expect(screen.queryByTestId('verdict')).not.toBeInTheDocument()
    expect(screen.queryByTestId('published-channels')).not.toBeInTheDocument()
    expect(screen.getByTestId('look-alikes')).toHaveTextContent('3')

    click(/alice is in/i)
    const v = await screen.findByTestId('verdict')
    expect(v).toHaveTextContent(/right\. alice was in/i)
    expect(api.guess).toHaveBeenCalledWith('c1', 'in')
    expect(screen.getByTestId('tally')).toHaveTextContent('1 of 1 right (100%)')

    api.guess.mockImplementationOnce(async (id) => verdict(id, 'table', false))
    click(/try another release/i)
    await waitFor(() => expect(api.challenge).toHaveBeenCalledTimes(2))
    click(/alice is in/i)
    await screen.findByText(/wrong\. alice was out/i)
    expect(screen.getByTestId('tally')).toHaveTextContent('1 of 2 right (50%)')
  })

  it('the robot shows its win rate beside the bound', async () => {
    render(<CatchAlice animationMs={0} />)
    await screen.findByRole('figure', { name: /alice's record/i })
    click(/start round 1/i)
    await screen.findByRole('button', { name: /robot attack 100 times/i })
    click(/robot attack/i)
    await screen.findByTestId('robot-rate')
    expect(api.simulate).toHaveBeenCalledWith([], 100)
    expect(screen.getByTestId('robot-rate')).toHaveTextContent('52%')
  })

  it('plays every round, replays the seed, and ends on the evidence', async () => {
    api.guess.mockImplementation(async (id) => {
      const n = Number(id.slice(1))
      const decided = (['table', 'row_count', 'bounds', 'seed'] as const)[n - 1] ?? 'table'
      return verdict(id, decided)
    })
    render(<CatchAlice animationMs={0} />)
    await screen.findByRole('figure', { name: /alice's record/i })
    click(/start round 1/i)

    // Round 1 -> 4: one guess each.
    for (const [publish, label] of [
      [[], /only the table/i],
      [['row_count'], /exact row count/i],
      [['bounds'], /age range/i],
      [['seed'], /the seed/i],
    ] as const) {
      await screen.findByText(label, { selector: 'h1' })
      await screen.findByTestId('look-alikes')
      expect(api.challenge).toHaveBeenLastCalledWith(publish)
      if (publish.length && publish[0] === 'row_count') {
        expect(screen.getByTestId('published-channels')).toHaveTextContent('301')
      }
      if (publish.length && publish[0] === 'seed') {
        click(/rebuild both worlds with seed 424242/i)
        await waitFor(() =>
          expect(screen.getByTestId('replay').querySelector('[data-world="in"]')).toHaveAttribute(
            'data-match',
            'true',
          ),
        )
        expect(screen.getByTestId('replay').querySelector('[data-world="out"]')).toHaveAttribute(
          'data-match',
          'false',
        )
        expect(api.replay).toHaveBeenCalledTimes(1)
      }
      click(/alice is in/i)
      await screen.findByTestId('verdict')
      await act(async () => {
        click(/next/i)
      })
    }

    // Round 5: the holdout score, from the committed audits.
    await screen.findByText(/the accuracy score/i, { selector: 'h1' })
    expect(screen.getByTestId('holdout-c8')).toHaveTextContent('8.43–18.84')
    expect(screen.getByTestId('holdout-c8')).toHaveTextContent('13 of 13')
    expect(screen.getByTestId('holdout-c7')).toHaveTextContent('0.00')
    click(/what the checker said/i)

    // Finale.
    expect(await screen.findByTestId('finale-eps')).toHaveTextContent('ε was 1.00 the whole time')
    expect(screen.getAllByTestId('channels-panel')).toHaveLength(4)
    const record = screen.getByTestId('checker-record')
    expect(record).toHaveTextContent('Across 12 preregistered configurations')
    expect(record).toHaveTextContent('plus 1 in the first audit')
    expect(record).toHaveTextContent('missed no leak')
    expect(record).toHaveTextContent('over-flags 64 times')
    expect(screen.getByRole('link', { name: /build a release/i })).toHaveAttribute(
      'href',
      '#/build',
    )
    expect(screen.getByRole('link', { name: /expert console/i })).toHaveAttribute(
      'href',
      '#/console',
    )
  })

  it('a server error is shown, not swallowed', async () => {
    api.challenge.mockRejectedValueOnce(new Error('Rate limit: 30 per minute.'))
    render(<CatchAlice animationMs={0} />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Rate limit')
    expect(screen.getByRole('button', { name: /start round 1/i })).toBeDisabled()
  })
})
