/* The toy generator behind "Play the audit".
 *
 * It is a small, honest model of the pipeline the project audits: a noisy histogram over one
 * categorical column, released by sampling. The only thing that varies is where the list of
 * categories comes from: read from the private table ("data"), or declared in advance ("public").
 * It runs in the browser and is labelled a toy on the page; nothing here is a result about a real
 * library. Those numbers come from data.generated.json.
 */

export type DomainSource = 'data' | 'public'

export const PUBLIC_CITIES = [
  'Pune',
  'Mumbai',
  'Delhi',
  'Chennai',
  'Kolkata',
  'Jaipur',
  'Indore',
  'Nagpur',
] as const

export const CANARY_NAMES = [
  'Zyrell',
  'Quenby',
  'Oxmere',
  'Varnok',
  'Ilthane',
  'Brixow',
  'Dunmyr',
  'Kestrow',
  'Yarvell',
  'Mordux',
  'Pellith',
  'Ruvane',
  'Thoxby',
  'Wexmar',
  'Sylcor',
  'Jantiq',
  'Hollusk',
  'Feldry',
  'Growyn',
  'Nympha',
] as const

/** A small seeded generator (mulberry32), so a level can be replayed and tested. */
export function rng(seed: number): () => number {
  let a = seed >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = a
    t = Math.imul(t ^ (t >>> 15), t | 1)
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61)
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

function laplace(scale: number, random: () => number): number {
  const u = random() - 0.5
  return -scale * Math.sign(u) * Math.log(1 - 2 * Math.abs(u))
}

/** The private table: ordinary people in public cities, plus one row for each extra value. */
export function makeTable(rows: number, extras: readonly string[], random: () => number): string[] {
  const table: string[] = []
  for (let i = 0; i < rows; i += 1) {
    table.push(PUBLIC_CITIES[Math.floor(random() * PUBLIC_CITIES.length)])
  }
  return [...table, ...extras]
}

export interface Release {
  /** value -> number of released rows carrying it */
  counts: Record<string, number>
  rows: number
  /** the category list the mechanism sampled from */
  domain: string[]
}

/**
 * Release `size` synthetic rows at privacy budget `epsilon`.
 *
 * With `source = 'data'` the category list is the distinct values of the table, which is the step
 * the stated guarantee does not cover. With `source = 'public'` the list is `publicDomain` and any
 * table value outside it is dropped before counting.
 */
export function generate(
  table: readonly string[],
  source: DomainSource,
  epsilon: number,
  size: number,
  random: () => number,
  publicDomain: readonly string[] = PUBLIC_CITIES,
): Release {
  const domain = source === 'data' ? [...new Set(table)] : [...publicDomain]
  const index = new Map(domain.map((value, i) => [value, i]))
  const noisy = new Array<number>(domain.length).fill(0)
  for (const value of table) {
    const i = index.get(value)
    if (i !== undefined) noisy[i] += 1
  }
  let total = 0
  for (let i = 0; i < noisy.length; i += 1) {
    noisy[i] = Math.max(0, noisy[i] + laplace(1 / epsilon, random))
    total += noisy[i]
  }
  const counts: Record<string, number> = {}
  if (total > 0) {
    for (let row = 0; row < size; row += 1) {
      let pick = random() * total
      let i = 0
      while (i < noisy.length - 1 && pick >= noisy[i]) {
        pick -= noisy[i]
        i += 1
      }
      counts[domain[i]] = (counts[domain[i]] ?? 0) + 1
    }
  }
  return { counts, rows: size, domain }
}

export interface Canary {
  name: string
  included: boolean
}

/** Fresh canaries, each put into the table by a fair coin. */
export function planCanaries(count: number, random: () => number, offset = 0): Canary[] {
  return Array.from({ length: count }, (_, i) => ({
    name: `${CANARY_NAMES[(i + offset) % CANARY_NAMES.length]}-${Math.floor(random() * 9000) + 1000}`,
    included: random() < 0.5,
  }))
}

export interface AuditRun {
  canaries: Canary[]
  appeared: string[]
  guesses: number
  correct: number
}

export const TABLE_ROWS = 300
export const RELEASE_ROWS = 1200

/**
 * One audit run, by the rule the paper uses: plant, release, and guess "included" for canaries
 * whose value appears. The number of guesses is fixed in advance at `k`; if fewer canaries
 * appear, the missing guesses count as wrong.
 */
export function auditRun(
  source: DomainSource,
  epsilon: number,
  canaryCount: number,
  k: number,
  random: () => number,
  offset = 0,
): AuditRun {
  const canaries = planCanaries(canaryCount, random, offset)
  const table = makeTable(
    TABLE_ROWS,
    canaries.filter((c) => c.included).map((c) => c.name),
    random,
  )
  // A declared domain is fixed before the coins are flipped, so it lists every canary name.
  const publicDomain = [...PUBLIC_CITIES, ...canaries.map((c) => c.name)]
  const release = generate(table, source, epsilon, RELEASE_ROWS, random, publicDomain)
  const appeared = canaries.filter((c) => (release.counts[c.name] ?? 0) > 0)
  const guessed = appeared
    .slice()
    .sort((a, b) => (release.counts[b.name] ?? 0) - (release.counts[a.name] ?? 0))
    .slice(0, k)
  return {
    canaries,
    appeared: appeared.map((c) => c.name),
    guesses: k,
    correct: guessed.filter((c) => c.included).length,
  }
}

function logChoose(n: number, k: number): number {
  let value = 0
  for (let i = 1; i <= k; i += 1) value += Math.log(n - k + i) - Math.log(i)
  return value
}

/** P[Binomial(n, q) >= c], summed in log space so large n does not underflow. */
export function binomialTail(n: number, c: number, q: number): number {
  if (c <= 0) return 1
  if (q >= 1) return 1
  if (q <= 0) return 0
  let sum = 0
  for (let i = c; i <= n; i += 1) {
    sum += Math.exp(logChoose(n, i) + i * Math.log(q) + (n - i) * Math.log(1 - q))
  }
  return Math.min(1, sum)
}

/**
 * The one-run audit's lower bound on epsilon at confidence 1 - alpha (delta ignored): the
 * largest epsilon for which `correct` of `guesses` would be too many for an epsilon-DP mechanism,
 * whose correct guesses are dominated by Binomial(guesses, e^eps / (1 + e^eps)).
 */
export function certifiedEpsilon(correct: number, guesses: number, alpha = 0.05): number {
  if (guesses <= 0 || correct <= 0) return 0
  const ruledOut = (eps: number) => {
    const q = Math.exp(eps) / (1 + Math.exp(eps))
    return binomialTail(guesses, correct, q) < alpha
  }
  if (!ruledOut(0)) return 0
  let low = 0
  let high = 20
  for (let i = 0; i < 60; i += 1) {
    const mid = (low + high) / 2
    if (ruledOut(mid)) low = mid
    else high = mid
  }
  return low
}

/** The most that `guesses` correct guesses can certify: ln(q / (1 - q)) with q = alpha^(1/guesses). */
export function ceiling(guesses: number, alpha = 0.05): number {
  if (guesses <= 0) return 0
  const q = Math.pow(alpha, 1 / guesses)
  return Math.log(q / (1 - q))
}
