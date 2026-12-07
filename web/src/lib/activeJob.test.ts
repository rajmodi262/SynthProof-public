import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  ACTIVE_JOB_KEY,
  PENDING_JOB_KEY,
  forgetJob,
  forgetPending,
  recallJob,
  recallPending,
  rememberJob,
  rememberPending,
  requestFor,
} from './activeJob'

const JOB = {
  job_id: `job_${'a'.repeat(32)}`,
  job_token: 'tok',
  mechanism: 'pairwise',
  dataset: 'toy',
  target_eps: 1,
  sweep: false,
}

afterEach(() => {
  vi.restoreAllMocks()
  forgetJob()
  forgetPending()
})

const DEFAULTS = {
  dataset: 'toy',
  mechanism: 'pairwise',
  target_eps: 1,
  delta: 1e-5,
  seed: null,
  num_canaries: 60,
  rows: 2000,
}

describe('a reconnected job runs as it was requested', () => {
  it('keeps rows, delta and canary pairs, so the frontier point is filed under its own rows', () => {
    rememberJob({ ...JOB, rows: 500, delta: 1e-6, num_canaries: 4 })
    const back = recallJob()!
    expect(back).toMatchObject({ rows: 500, delta: 1e-6, num_canaries: 4 })
    expect(requestFor(back, DEFAULTS)).toEqual({
      ...DEFAULTS,
      dataset: 'toy',
      mechanism: 'pairwise',
      target_eps: 1,
      rows: 500,
      delta: 1e-6,
      num_canaries: 4,
    })
  })

  it('falls back to the defaults for a record written before these fields existed', () => {
    rememberJob(JOB)
    expect(requestFor(recallJob()!, DEFAULTS).rows).toBe(2000)
  })
})

describe('the pending request', () => {
  it('round-trips the key and the request, without a seed', () => {
    expect(rememberPending({ idempotency_key: 'k-1', request: DEFAULTS, sweep: true })).toBe(true)
    expect(JSON.parse(sessionStorage.getItem(PENDING_JOB_KEY)!).idempotency_key).toBe('k-1')
    expect(recallPending()).toEqual({ idempotency_key: 'k-1', request: DEFAULTS, sweep: true })
    forgetPending()
    expect(recallPending()).toBeNull()
  })

  it('never stores a request with a seed the user typed', () => {
    const seeded = { ...DEFAULTS, seed: 777 }
    expect(rememberPending({ idempotency_key: 'k-2', request: seeded, sweep: false })).toBe(false)
    expect(sessionStorage.getItem(PENDING_JOB_KEY)).toBeNull()
  })
})

describe('the remembered job', () => {
  it('round-trips through sessionStorage', () => {
    rememberJob(JOB)
    expect(JSON.parse(sessionStorage.getItem(ACTIVE_JOB_KEY)!)).toEqual(JOB)
    expect(recallJob()).toEqual(JOB)
    forgetJob()
    expect(recallJob()).toBeNull()
  })

  it('never stores a seed or an event payload, whatever it is handed', () => {
    rememberJob({ ...JOB, seed: 12345, start: { seed: 12345 }, cloud: [1] } as never)
    const stored = sessionStorage.getItem(ACTIVE_JOB_KEY)!
    expect(Object.keys(JSON.parse(stored)).sort()).toEqual(Object.keys(JOB).sort())
    expect(stored).not.toContain('12345')
    expect(stored).not.toMatch(/seed/)
  })

  it('survives sessionStorage throwing', () => {
    for (const method of ['setItem', 'getItem', 'removeItem'] as const) {
      vi.spyOn(Storage.prototype, method).mockImplementation(() => {
        throw new Error('blocked')
      })
    }
    expect(() => rememberJob(JOB)).not.toThrow()
    expect(recallJob()).toEqual(JOB) // held in memory for this page
    expect(() => forgetJob()).not.toThrow()
    expect(recallJob()).toBeNull()
  })

  it('ignores a malformed entry', () => {
    sessionStorage.setItem(ACTIVE_JOB_KEY, '{"job_id":"../x","job_token":"t"}')
    expect(recallJob()).toBeNull()
    sessionStorage.setItem(ACTIVE_JOB_KEY, '{not json')
    expect(recallJob()).toBeNull()
  })
})
