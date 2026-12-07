/**
 * The game's script: which rounds there are, what each release publishes, and the small pieces
 * of arithmetic the page shows. No result is typed in here; every number on screen comes from
 * the API (a live release, a live simulation, or the committed channel audits).
 */
import type { AliceChannel, AliceVerdict } from './api'

export type Step = 'intro' | 1 | 2 | 3 | 4 | 5 | 'finale'

export interface RoundSpec {
  n: 1 | 2 | 3 | 4
  publish: AliceChannel[]
  title: string
  adds: string
  lesson: string
}

export const ROUNDS: RoundSpec[] = [
  {
    n: 1,
    publish: [],
    title: 'Only the table',
    adds: 'The release is the synthetic table and nothing else.',
    lesson:
      'The table holds. No strategy, yours or the robot’s, can beat the limit the guarantee ' +
      'sets for a single release, where the coin is tossed afresh every time.',
  },
  {
    n: 2,
    publish: ['row_count'],
    title: 'Table + the exact row count',
    adds: 'The release also says how many people were in the training data.',
    lesson:
      'One number, published next to the table, answers the question. The guarantee was about ' +
      'the table; the count was never inside it.',
  },
  {
    n: 3,
    publish: ['bounds'],
    title: 'Table + the age range, read from the data',
    adds: 'The release also gives the youngest and oldest age, taken from the real people.',
    lesson:
      'Alice is the oldest person. A range read off the real data moves when she is in it. ' +
      'A range declared in advance (the census range) would not.',
  },
  {
    n: 4,
    publish: ['seed'],
    title: 'Table + the seed',
    adds: 'The release also gives the seed: the number that fixes all of its random noise.',
    lesson:
      'With the seed, the noise is no longer random to you. Rebuild the release both ways and ' +
      'see which one comes out identical.',
  },
]

export const CHANNEL_LABEL: Record<AliceChannel | 'table', string> = {
  table: 'the synthetic table',
  row_count: 'the exact row count',
  bounds: 'the age range read from the data',
  seed: 'the seed',
}

export interface Tally {
  played: number
  won: number
}

export const EMPTY_TALLY: Tally = { played: 0, won: 0 }

export function addResult(t: Tally, correct: boolean): Tally {
  return { played: t.played + 1, won: t.won + (correct ? 1 : 0) }
}

export function rate(t: Tally): number | null {
  return t.played === 0 ? null : t.won / t.played
}

export function pct(x: number | null | undefined, digits = 0): string {
  if (x === null || x === undefined || !Number.isFinite(x)) return '—'
  return `${(x * 100).toFixed(digits)}%`
}

export function fmtEps(x: number | null | undefined): string {
  if (x === null || x === undefined || !Number.isFinite(x)) return '—'
  return x.toFixed(2)
}

/** Next step after `s`. */
export function nextStep(s: Step): Step {
  const order: Step[] = ['intro', 1, 2, 3, 4, 5, 'finale']
  const i = order.indexOf(s)
  return order[Math.min(order.length - 1, i + 1)]
}

/** The last verdict from each round, for the finale's checker panels. */
export type RoundVerdicts = Partial<Record<RoundSpec['n'], AliceVerdict>>

export function shortHash(h: string): string {
  return h.length > 16 ? `${h.slice(0, 8)}…${h.slice(-8)}` : h
}
