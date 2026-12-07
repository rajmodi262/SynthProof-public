import { afterEach, describe, expect, it, vi } from 'vitest'

import { SESSION_HEADER } from './api'
import {
  CREATE_RETRY_DELAYS_MS,
  createJob,
  RETRY_DELAYS_MS,
  runJob,
  streamJob,
  TOKEN_HEADER,
} from './jobs'

/* The job client. What could go wrong, and is pinned here:
 *   the token leaks into a URL (logs, history, Referer) instead of a header
 *   a retry after a dropped stream replays from 0, or skips an event, instead of last + 1
 *   the stream keeps reconnecting after the terminal event
 *   a create retry charges twice because no Idempotency-Key was sent
 */

function sse(chunks: string[], status = 200): Response {
  const encoder = new TextEncoder()
  let i = 0
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      if (i < chunks.length) controller.enqueue(encoder.encode(chunks[i++]))
      else controller.close()
    },
  })
  return { ok: status < 400, status, body, text: () => Promise.resolve('') } as unknown as Response
}

const frame = (event: string, id: number, data: unknown) =>
  `event: ${event}\nid: ${id}\ndata: ${JSON.stringify(data)}\n\n`

const headersOf = (init: RequestInit) => init.headers as Record<string, string>

afterEach(() => {
  vi.restoreAllMocks()
  vi.useRealTimers()
})

describe('createJob', () => {
  it('sends the Idempotency-Key and the session header', async () => {
    const f = vi.fn().mockResolvedValue({
      ok: true,
      status: 202,
      json: () => Promise.resolve({ job_id: 'job_1', job_token: 'tok', status: 'queued' }),
    } as unknown as Response)
    vi.stubGlobal('fetch', f)
    const out = await createJob({ dataset: 'toy' } as never, 'key-1')
    const [url, init] = f.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/jobs')
    expect(init.method).toBe('POST')
    expect(headersOf(init)['Idempotency-Key']).toBe('key-1')
    expect(headersOf(init)[SESSION_HEADER]).toMatch(/^[A-Za-z0-9_-]{32,128}$/)
    expect(out.job_token).toBe('tok')
    expect(out.status).not.toHaveProperty('job_token')
  })

  it('raises the server sentence with its status', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 403,
        text: () => Promise.resolve('{"detail":"Budget exceeded: nothing was run."}'),
      } as unknown as Response),
    )
    await expect(createJob({} as never, 'k')).rejects.toMatchObject({
      status: 403,
      message: 'Budget exceeded: nothing was run.',
    })
  })
})

describe('streamJob', () => {
  it('sends the token in a header, never in the URL, and resumes from last + 1', async () => {
    vi.useFakeTimers()
    const f = vi
      .fn()
      // A stream that drops after two events...
      .mockResolvedValueOnce(
        sse([frame('start', 0, { seed: 1 }), frame('stage', 1, { stage: 'split' })]),
      )
      // ...and the reconnect, which must ask for index 2.
      .mockResolvedValueOnce(sse([frame('stage', 2, { stage: 'fit' }), frame('done', 3, { ok: 1 })]))
    vi.stubGlobal('fetch', f)
    const stages: string[] = []
    const onDone = vi.fn()
    const done = streamJob('job_abc', 'secret-token', 0, {
      onStage: (e) => stages.push(e.stage),
      onDone,
    })
    await vi.advanceTimersByTimeAsync(RETRY_DELAYS_MS[0] + 10)
    await done
    expect(f).toHaveBeenCalledTimes(2)
    for (const [url, init] of f.mock.calls as [string, RequestInit][]) {
      expect(url).not.toContain('secret-token')
      expect(headersOf(init)[TOKEN_HEADER]).toBe('secret-token')
    }
    expect(String(f.mock.calls[0][0])).toContain('from=0')
    expect(String(f.mock.calls[1][0])).toContain('from=2')
    expect(stages).toEqual(['split', 'fit'])
    expect(onDone).toHaveBeenCalledWith({ ok: 1 })
  })

  it('stops on the terminal event without reconnecting', async () => {
    const cancelled = { eps_charged: 1, entry_id: 'e', message: 'm' }
    const f = vi.fn().mockResolvedValue(sse([frame('start', 0, {}), frame('cancelled', 1, cancelled)]))
    vi.stubGlobal('fetch', f)
    const onCancelled = vi.fn()
    await streamJob('job_abc', 't', 0, { onCancelled })
    expect(f).toHaveBeenCalledTimes(1)
    expect(onCancelled).toHaveBeenCalledWith(cancelled)
  })

  it('reports a job the server no longer holds as gone', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(sse([], 404)))
    const onGone = vi.fn()
    await streamJob('job_abc', 't', 0, { onGone })
    expect(onGone).toHaveBeenCalled()
  })

  it('reports a stream lost after its retries as lost, not as an error, when it can', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(sse([]))))
    const onError = vi.fn()
    const onLost = vi.fn()
    const done = streamJob('job_abc', 't', 0, { onError, onLost })
    for (const ms of RETRY_DELAYS_MS) await vi.advanceTimersByTimeAsync(ms + 10)
    await done
    expect(onLost).toHaveBeenCalledTimes(1)
    expect(String(onLost.mock.calls[0][0])).toMatch(/refresh the page to reconnect/)
    expect(onError).not.toHaveBeenCalled()
  })

  it('gives up after five reconnects, saying the budget is already spent', async () => {
    vi.useFakeTimers()
    const f = vi.fn().mockImplementation(() => Promise.resolve(sse([])))
    vi.stubGlobal('fetch', f)
    const onError = vi.fn()
    const done = streamJob('job_abc', 't', 0, { onError })
    for (const ms of RETRY_DELAYS_MS) await vi.advanceTimersByTimeAsync(ms + 10)
    await done
    expect(f).toHaveBeenCalledTimes(RETRY_DELAYS_MS.length + 1)
    expect(String(onError.mock.calls[0][0])).toMatch(/already spent/)
  })
})

describe('runJob', () => {
  const created = {
    ok: true,
    status: 202,
    json: () => Promise.resolve({ job_id: 'job_1', job_token: 'tok', status: 'queued' }),
  } as unknown as Response

  it('hands over the key before the request is sent, and re-sends a 5xx with the same key', async () => {
    vi.useFakeTimers()
    const order: string[] = []
    const f = vi
      .fn()
      .mockImplementationOnce(() => {
        order.push('fetch')
        return Promise.resolve({
          ok: false,
          status: 503,
          text: () => Promise.resolve('{"detail":"busy"}'),
        } as unknown as Response)
      })
      .mockImplementationOnce(() => {
        order.push('fetch')
        return Promise.resolve(created)
      })
      // the event stream that follows the create
      .mockImplementation(() => new Promise(() => undefined))
    vi.stubGlobal('fetch', f)
    const onPending = vi.fn((key: string) => order.push(`pending:${key}`))
    const onCreated = vi.fn()
    const job = runJob({ dataset: 'toy' } as never, { onPending, onCreated }, 'key-9')
    await vi.advanceTimersByTimeAsync(CREATE_RETRY_DELAYS_MS[0] + 10)
    expect(order.slice(0, 2)).toEqual(['pending:key-9', 'fetch'])
    expect(onCreated).toHaveBeenCalledWith(expect.objectContaining({ job_id: 'job_1' }), 'tok')
    const keys = f.mock.calls
      .slice(0, 2)
      .map(([, init]) => headersOf(init as RequestInit)['Idempotency-Key'])
    expect(keys).toEqual(['key-9', 'key-9'])
    job.detach()
  })

  it('does not re-send a refusal (4xx): it is reported once', async () => {
    const f = vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      text: () => Promise.resolve('{"detail":"Budget exceeded"}'),
    } as unknown as Response)
    vi.stubGlobal('fetch', f)
    const onError = vi.fn()
    runJob({ dataset: 'toy' } as never, { onError })
    await vi.waitFor(() => expect(onError).toHaveBeenCalledWith('Budget exceeded', 403))
    expect(f).toHaveBeenCalledTimes(1)
  })
})
