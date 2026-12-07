/**
 * The Catch Alice endpoints (synthproof/api/routes/alice.py). Response types are generated from
 * the server's OpenAPI document, so a field the server drops is a type error here.
 */
import type { components } from '@/api/schema'

type Schemas = components['schemas']

export type AliceChannel = 'row_count' | 'bounds' | 'seed'
export type AliceWorld = 'in' | 'out'
export type AliceChallenge = Schemas['AliceChallenge']
export type AliceReplay = Schemas['AliceReplay']
export type AliceVerdict = Schemas['AliceVerdict']
export type AliceSimulation = Schemas['AliceSimulation']
export type AliceEvidence = Schemas['AliceEvidence']
export type CrcEvidence = Schemas['CrcEvidence']

// Same optional build-time key as the console (src/lib/api.ts).
const API_KEY = (import.meta.env?.VITE_SYNTHPROOF_API_KEY ?? '') as string

/** A refusal from the server, with its HTTP status (a network failure is a plain TypeError). */
export class AliceApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'AliceApiError'
    this.status = status
  }
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (API_KEY) headers['X-API-Key'] = API_KEY
  const res = await fetch(`/api/alice${path}`, {
    method: body === undefined ? 'GET' : 'POST',
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!res.ok) {
    let detail = ''
    try {
      const j = await res.json()
      detail = typeof j?.detail === 'string' ? j.detail : JSON.stringify(j?.detail ?? j)
    } catch {
      detail = ''
    }
    throw new AliceApiError(res.status, detail || `Request failed (${res.status})`)
  }
  return (await res.json()) as T
}

export const aliceApi = {
  challenge: (publish: AliceChannel[]) => call<AliceChallenge>('/challenge', { publish }),
  replay: (challengeId: string) => call<AliceReplay>('/replay', { challenge_id: challengeId }),
  guess: (challengeId: string, guess: AliceWorld) =>
    call<AliceVerdict>('/guess', { challenge_id: challengeId, guess }),
  simulate: (publish: AliceChannel[], trials: number) =>
    call<AliceSimulation>('/simulate', { publish, trials }),
  evidence: () => call<AliceEvidence>('/evidence'),
  realReleases: () => call<CrcEvidence>('/real-releases'),
}
