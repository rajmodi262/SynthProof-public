/* The Catch Alice client keeps the HTTP status of a refusal, so a page can tell absent result
 * files (404) from a server error, an auth refusal or a network failure (F4 review). */
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AliceApiError, aliceApi } from './api'

afterEach(() => vi.unstubAllGlobals())

function stubFetch(status: number, body: unknown) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(JSON.stringify(body), { status })),
  )
}

describe('aliceApi errors', () => {
  it.each([404, 401, 500])('a %i rejects with an AliceApiError carrying the status', async (code) => {
    stubFetch(code, { detail: 'fixture detail' })
    const err = await aliceApi.realReleases().catch((e: unknown) => e)
    expect(err).toBeInstanceOf(AliceApiError)
    expect((err as AliceApiError).status).toBe(code)
    // The message is unchanged for the callers that show it.
    expect((err as Error).message).toBe('fixture detail')
  })

  it('a body without a detail still names the status', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('not json', { status: 502 })))
    const err = await aliceApi.realReleases().catch((e: unknown) => e)
    expect((err as AliceApiError).status).toBe(502)
    expect((err as Error).message).toBe('Request failed (502)')
  })
})
