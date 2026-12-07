/* The toy generator and the audit bound behind "Play the audit". The bound is checked against
 * the ceilings in the generated result file, so the game's gauge and the paper agree.
 */
import { describe, expect, it } from 'vitest'

import data from './data.generated.json'
import {
  auditRun,
  binomialTail,
  ceiling,
  certifiedEpsilon,
  generate,
  makeTable,
  PUBLIC_CITIES,
  rng,
} from './toy'

describe('toy generator', () => {
  it('never releases a value outside a declared domain', () => {
    const random = rng(7)
    const table = makeTable(300, ['Only-Alice'], random)
    for (let i = 0; i < 50; i += 1) {
      const release = generate(table, 'public', 1, 600, random)
      expect(release.counts['Only-Alice']).toBeUndefined()
      expect(Object.keys(release.counts).every((v) => PUBLIC_CITIES.includes(v as never))).toBe(
        true,
      )
    }
  })

  it('can release a one-person value when the domain is read from the data', () => {
    const random = rng(7)
    const table = makeTable(300, ['Only-Alice'], random)
    let seen = 0
    for (let i = 0; i < 200; i += 1) {
      if (generate(table, 'data', 1, 600, random).counts['Only-Alice']) seen += 1
    }
    expect(seen).toBeGreaterThan(60)
  })

  it('never shows an excluded canary when the domain is read from the data', () => {
    const random = rng(11)
    for (let i = 0; i < 100; i += 1) {
      const run = auditRun('data', 1, 10, 3, random)
      const excluded = new Set(run.canaries.filter((c) => !c.included).map((c) => c.name))
      expect(run.appeared.some((name) => excluded.has(name))).toBe(false)
    }
  })

  it('is certified above its stated budget with a data-derived domain, not with a public one', () => {
    const tally = (source: 'data' | 'public') => {
      const random = rng(3)
      let correct = 0
      let guesses = 0
      for (let i = 0; i < 150; i += 1) {
        const run = auditRun(source, 1, 10, 2, random)
        correct += run.correct
        guesses += run.guesses
      }
      return certifiedEpsilon(correct, guesses)
    }
    expect(tally('data')).toBeGreaterThan(1)
    expect(tally('public')).toBeLessThanOrEqual(1)
  })
})

describe('audit bound', () => {
  it('has a binomial tail that sums to one from zero', () => {
    expect(binomialTail(40, 0, 0.3)).toBe(1)
    expect(binomialTail(40, 41, 0.3)).toBe(0)
    expect(binomialTail(2, 2, 0.5)).toBeCloseTo(0.25, 10)
  })

  it('reproduces the ceilings recorded with the real audits', () => {
    for (const cell of [data.certified.smartnoise_mst, data.certified.smartnoise_mst_census]) {
      expect(cell.correct).toBe(cell.guesses)
      expect(ceiling(cell.guesses, data.alpha)).toBeCloseTo(cell.ceiling, 2)
      expect(certifiedEpsilon(cell.correct, cell.guesses, data.alpha)).toBeCloseTo(
        cell.certified,
        2,
      )
    }
  })

  it('certifies nothing when half the guesses are right', () => {
    expect(certifiedEpsilon(500, 1000)).toBe(0)
    expect(certifiedEpsilon(0, 0)).toBe(0)
  })
})
