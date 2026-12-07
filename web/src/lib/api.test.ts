import { afterEach, describe, expect, it, vi } from 'vitest'

import { SESSION_HEADER, SESSION_STORAGE_KEY, api, runRelease, session } from './api'

/**
 * The console had no tests at all. These target `runRelease`, which hand-parses a
 * server-sent-event stream off a fetch body because the browser's EventSource cannot issue a
 * POST and the run needs a JSON body.
 *
 * That parser is the riskiest code in the frontend: a frame can straddle two network chunks,
 * and getting the buffering wrong drops pipeline stages silently — the console would simply
 * show fewer steps than ran, with no error anywhere.
 */

/** Builds a Response whose body streams the given chunks, so chunk boundaries are testable. */
function sseResponse(chunks: string[], ok = true, status = 200): Response {
  const encoder = new TextEncoder()
  let i = 0
  const body = new ReadableStream<Uint8Array>({
    pull(controller) {
      if (i < chunks.length) controller.enqueue(encoder.encode(chunks[i++]))
      else controller.close()
    },
  })
  return { ok, status, body } as unknown as Response
}

const frame = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`

afterEach(() => {
  vi.restoreAllMocks()
})

describe('runRelease SSE parsing', () => {
  it('dispatches start, stage and done in order', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse([
          frame('start', { stages: ['profile', 'fit'] }),
          frame('stage', { stage: 'profile' }),
          frame('stage', { stage: 'fit' }),
          frame('done', { total_proved_eps: 0.91 }),
        ]),
      ),
    )

    const seen: string[] = []
    const done = vi.fn()
    runRelease({} as never, {
      onStart: () => seen.push('start'),
      onStage: (e) => seen.push(`stage:${e.stage}`),
      onDone: done,
    })
    await vi.waitFor(() => expect(done).toHaveBeenCalled())

    expect(seen).toEqual(['start', 'stage:profile', 'stage:fit'])
    expect(done).toHaveBeenCalledWith({ total_proved_eps: 0.91 })
  })

  it('reassembles a frame split across two chunks', async () => {
    // The case the buffer exists for. Without it this stage is dropped in silence.
    const whole = frame('stage', { stage: 'audit' })
    const cut = Math.floor(whole.length / 2)
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(sseResponse([whole.slice(0, cut), whole.slice(cut)])),
    )

    const onStage = vi.fn()
    runRelease({} as never, { onStage })
    await vi.waitFor(() => expect(onStage).toHaveBeenCalledTimes(1))
    expect(onStage).toHaveBeenCalledWith({ stage: 'audit' })
  })

  it('handles several frames arriving in one chunk', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse([frame('stage', { stage: 'a' }) + frame('stage', { stage: 'b' })]),
      ),
    )
    const onStage = vi.fn()
    runRelease({} as never, { onStage })
    await vi.waitFor(() => expect(onStage).toHaveBeenCalledTimes(2))
  })

  it('reports a server refusal instead of failing silently', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(sseResponse([], false, 422)))
    const onError = vi.fn()
    runRelease({} as never, { onError })
    await vi.waitFor(() => expect(onError).toHaveBeenCalled())
    expect(String(onError.mock.calls[0][0])).toContain('422')
  })

  it('surfaces an error frame message', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(sseResponse([frame('error', { message: 'budget exhausted' })])),
    )
    const onError = vi.fn()
    runRelease({} as never, { onError })
    await vi.waitFor(() => expect(onError).toHaveBeenCalledWith('budget exhausted'))
  })

  it('skips a malformed frame rather than aborting the run', async () => {
    // One bad frame must not cost the user the rest of the pipeline.
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        sseResponse(['event: stage\ndata: {not json\n\n', frame('done', { ok: true })]),
      ),
    )
    const onDone = vi.fn()
    const onStage = vi.fn()
    runRelease({} as never, { onStage, onDone })
    await vi.waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(onStage).not.toHaveBeenCalled()
  })

  it('returns an abort function that stops the stream quietly', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(sseResponse([frame('stage', { stage: 'x' })])))
    const onError = vi.fn()
    const abort = runRelease({} as never, { onError })
    expect(typeof abort).toBe('function')
    abort()
    // An abort is a user action, not a failure, so it must not surface as an error.
    await new Promise((r) => setTimeout(r, 20))
    expect(onError).not.toHaveBeenCalled()
  })
})

describe('api error handling', () => {
  it('raises with the server detail when a request fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 500,
        text: () => Promise.resolve('profiler exploded'),
      } as unknown as Response),
    )
    await expect(api.health()).rejects.toThrow(/profiler exploded/)
  })

  it('still raises when the server sends no detail', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        text: () => Promise.resolve(''),
      } as unknown as Response),
    )
    await expect(api.health()).rejects.toThrow(/503/)
  })

  it('sends requests to the /api prefix the dev proxy expects', async () => {
    const f = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve({}) } as Response)
    vi.stubGlobal('fetch', f)
    await api.datasets()
    expect(String(f.mock.calls[0][0])).toBe('/api/datasets')
  })
})

describe('upload, preview and domain cost', () => {
  const okJson = (body: unknown) =>
    vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(body) } as Response)

  it('sends the declared schema as a multipart form field, never in the URL', async () => {
    const f = okJson({ id: 'upload:1' })
    vi.stubGlobal('fetch', f)
    const file = new File(['a\n1\n'], 't.csv', { type: 'text/csv' })
    const schema = '{"columns":[{"name":"a","kind":"numerical","lower":0,"upper":9}]}'
    await api.upload(file, schema)
    const [url, init] = f.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/upload')
    expect(url).not.toContain('?')
    const form = init.body as FormData
    expect(init.method).toBe('POST')
    expect(form.get('file')).toBeInstanceOf(File)
    expect(form.get('schema_json')).toBe(schema)
  })

  it('sends no schema field when the schema is left inferred', async () => {
    const f = okJson({ id: 'upload:1' })
    vi.stubGlobal('fetch', f)
    await api.upload(new File(['a\n1\n'], 't.csv'))
    const form = (f.mock.calls[0][1] as RequestInit).body as FormData
    expect(form.has('schema_json')).toBe(false)
  })

  it("shows the server's refusal sentence, not the JSON around it", async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        text: () => Promise.resolve('{"detail":"Column \'income\' holds non-numeric token(s)"}'),
      } as unknown as Response),
    )
    await expect(api.upload(new File([''], 't.csv'), '{}')).rejects.toThrow(
      "Column 'income' holds non-numeric token(s)",
    )
  })

  it('posts the preview as multipart and the cost as JSON', async () => {
    const f = okJson({})
    vi.stubGlobal('fetch', f)
    await api.uploadPreview(new File(['a\n1\n'], 't.csv'))
    const [purl, pinit] = f.mock.calls[0] as [string, RequestInit]
    expect(purl).toBe('/api/upload/preview')
    expect((pinit.body as FormData).get('file')).toBeInstanceOf(File)

    const body = { schema: { columns: [] }, target_eps: 2, delta: 1e-5 }
    await api.domainCost(body)
    const [curl, cinit] = f.mock.calls[1] as [string, RequestInit]
    expect(curl).toBe('/api/domain/cost')
    expect(cinit.method).toBe('POST')
    expect(JSON.parse(cinit.body as string)).toEqual(body)
  })
})

describe('the console session', () => {
  const sent = (call: unknown[]) =>
    ((call[1] as RequestInit).headers as Record<string, string>)[SESSION_HEADER]

  it('every request carries the same session header', async () => {
    const f = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve({}) } as Response)
    vi.stubGlobal('fetch', f)
    await api.datasets()
    await api.ledger()
    await api.upload(new File(['a\n1\n'], 't.csv'))
    const values = f.mock.calls.map(sent)
    expect(values).toHaveLength(3)
    expect(new Set(values).size).toBe(1)
    expect(values[0]).toMatch(/^[A-Za-z0-9_-]{32,128}$/)
    expect(localStorage.getItem(SESSION_STORAGE_KEY)).toBe(values[0])
  })

  it('survives localStorage throwing', async () => {
    for (const method of ['getItem', 'setItem'] as const) {
      vi.spyOn(Storage.prototype, method).mockImplementation(() => {
        throw new Error('blocked')
      })
    }
    const first = session()
    expect(first).toMatch(/^[A-Za-z0-9_-]{32,128}$/)
    expect(session()).toBe(first) // the same value for the rest of this tab
    const f = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve({}) } as Response)
    vi.stubGlobal('fetch', f)
    await api.datasets()
    expect(sent(f.mock.calls[0])).toBe(first)
  })
})
