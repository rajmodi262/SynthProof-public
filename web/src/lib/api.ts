import type {
  AttackType,
  CertificateVerifyResult,
  DatasetOption,
  DomainCostRequest,
  DomainCostResult,
  LedgerState,
  Mechanism,
  NotImplementedAttack,
  RunRequest,
  RunResult,
  StageEvent,
  StartEvent,
  TamperResult,
  UploadPreview,
  UploadResult,
} from '@/types'

import { readSse } from './sse'

const BASE = '/api'

/**
 * Optional API key, injected at build time via VITE_SYNTHPROOF_API_KEY.
 *
 * The service is unauthenticated by default so the local demo needs no configuration. When a
 * deployment sets SYNTHPROOF_API_KEY, the console must send it or every data endpoint answers
 * 401. Sent as X-API-Key rather than a cookie, so there is nothing a browser attaches
 * automatically and nothing for CSRF to abuse.
 *
 * A build-time key is visible to anyone who can read the bundle. That is acceptable for a
 * console served from the same origin as the API it talks to, and unacceptable for a public
 * deployment — which would need a real login rather than a shared secret.
 */
const API_KEY = (import.meta.env?.VITE_SYNTHPROOF_API_KEY ?? '') as string

/**
 * This browser's console session: a random 32-byte value, base64url, made once and kept in
 * localStorage under 'synthproof.session'. It goes to the server in `X-SynthProof-Session` on
 * every request, and the server keys uploads, jobs and releases by its hash, so on a service with
 * no key (or one shared key) another browser cannot list or read this one's jobs. It is not a
 * login and proves nothing about a person.
 *
 * Storage access can throw (blocked site data, some private windows): the value then lives in
 * memory for this tab only, so jobs still work but history is lost on refresh.
 */
export const SESSION_HEADER = 'X-SynthProof-Session'
export const SESSION_STORAGE_KEY = 'synthproof.session'
const SESSION_RE = /^[A-Za-z0-9_-]{32,128}$/
let memorySession: string | null = null

function newSession(): string {
  const bytes = new Uint8Array(32)
  crypto.getRandomValues(bytes)
  let bin = ''
  for (const b of bytes) bin += String.fromCharCode(b)
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

export function session(): string {
  try {
    const stored = localStorage.getItem(SESSION_STORAGE_KEY)
    if (stored && SESSION_RE.test(stored)) return stored
    const fresh = memorySession ?? newSession()
    localStorage.setItem(SESSION_STORAGE_KEY, fresh)
    memorySession = fresh
    return fresh
  } catch {
    memorySession ??= newSession()
    return memorySession
  }
}

/** The headers every request carries: the session, and the API key when one is configured. */
export function authHeaders(init?: RequestInit): RequestInit {
  const headers: Record<string, string> = {
    ...((init?.headers as Record<string, string> | undefined) ?? {}),
    [SESSION_HEADER]: session(),
  }
  if (API_KEY) headers['X-API-Key'] = API_KEY
  return { ...init, headers }
}

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, authHeaders(init))
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(detail ? `${res.status}: ${detail}` : `Request failed (${res.status})`)
  }
  return res.json() as Promise<T>
}

/**
 * The server's own message for a refused request. FastAPI answers `{"detail": "..."}`; the
 * wizard shows that sentence (it names the column and the token), not the JSON around it.
 */
export async function errorText(res: Response, fallback: string): Promise<string> {
  const text = await res.text().catch(() => '')
  if (!text) return `${fallback} (${res.status})`
  try {
    const detail = (JSON.parse(text) as { detail?: unknown }).detail
    if (typeof detail === 'string' && detail) return detail
  } catch {
    // not JSON: show the body as it came
  }
  return text
}

export const api = {
  health: () =>
    json<{
      status: string
      ledger_verified: boolean
      ledger_head: string
      mechanisms_available: string[]
    }>('/health'),

  mechanisms: () =>
    json<{ mechanisms: Mechanism[]; attacks_not_implemented: NotImplementedAttack[] }>(
      '/mechanisms',
    ),

  datasets: () => json<{ datasets: DatasetOption[] }>('/datasets'),

  ledger: () => json<LedgerState>('/ledger'),

  tamper: (entryId: string) =>
    json<{
      verified: boolean
      tampered_entry: string
      broken_from_index: number | null
      broken_count: number
      explanation: string
    }>('/ledger/tamper', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ entry_id: entryId, eps_spent: 0.01, attack_type: 'modify_eps' }),
    }),

  tamperAdvanced: (attackType: AttackType, entryId?: string, epsSpent = 0.01) =>
    json<TamperResult>('/ledger/tamper', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ attack_type: attackType, entry_id: entryId, eps_spent: epsSpent }),
    }),

  exportCapsule: async (
    sheet: Record<string, any>,
    records?: Record<string, any>[],
    curatorName = 'SynthProof Autonomous Curator',
  ): Promise<string> => {
    const res = await fetch(
      `${BASE}/capsule/export`,
      authHeaders({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sheet, records, curator_name: curatorName }),
      }),
    )
    if (!res.ok) throw new Error((await res.text()) || 'Failed to export capsule')
    return res.text()
  },

  verifyCertificate: (sheet: Record<string, any>, publicKey?: string) =>
    json<CertificateVerifyResult>('/certificate/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sheet, public_key: publicKey }),
    }),

  verifyCapsule: (htmlContent: string) =>
    json<{
      verified: boolean
      publisher_authenticated?: boolean
      key_source?: 'supplied' | 'embedded' | null
      key_fingerprint?: string | null
      claim_in_audit_range: boolean
      range_code: string
      range_tone: 'ok' | 'warn' | 'fail'
      range_explanation: string
      lod_status: string
      proved_eps?: number
      audited_eps?: number
      audit_ceiling?: number
      dataset_name?: string
      num_rows?: number
      total_records_in_capsule?: number
      mechanism?: string
      ledger_hash?: string
      public_key?: string
      error?: string
    }>('/capsule/verify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ html_content: htmlContent }),
    }),

  exportCroissant: (sheet: Record<string, any>) =>
    json<Record<string, any>>('/croissant/export', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sheet }),
    }),

  resetLedger: () => json<{ verified: boolean; head: string }>('/ledger/reset', { method: 'POST' }),

  /**
   * Registers a CSV. `schemaJson` is the declared public schema (synthproof/data/schema.py wire
   * shape); it travels as a multipart FORM field, never in the URL, so a schema with long
   * category lists stays out of logs. Without it the server infers the schema from the data and
   * the release signs `inferred-nonprivate`.
   */
  upload: async (file: File, schemaJson?: string): Promise<UploadResult> => {
    const form = new FormData()
    form.append('file', file)
    if (schemaJson !== undefined) form.append('schema_json', schemaJson)
    const res = await fetch(`${BASE}/upload`, authHeaders({ method: 'POST', body: form }))
    if (!res.ok) throw new Error(await errorText(res, 'Upload failed'))
    return res.json()
  },

  /** Previews a CSV: kinds, text codes, raw samples. Registers nothing, stores nothing. */
  uploadPreview: async (file: File): Promise<UploadPreview> => {
    const form = new FormData()
    form.append('file', file)
    const res = await fetch(`${BASE}/upload/preview`, authHeaders({ method: 'POST', body: form }))
    if (!res.ok) throw new Error(await errorText(res, 'Preview failed'))
    return res.json()
  },

  /** What estimating `schema`'s domains under DP would cost a release. Reads no data. */
  domainCost: (body: DomainCostRequest) =>
    json<DomainCostResult>('/domain/cost', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
}

export interface RunHandlers {
  onStart?: (e: StartEvent) => void
  onStage?: (e: StageEvent) => void
  onDone?: (e: RunResult) => void
  onError?: (message: string) => void
}

/**
 * Runs a release and dispatches each pipeline stage as the server completes it.
 *
 * The browser's EventSource cannot issue a POST, and the run needs a JSON body, so this
 * reads the SSE frames off a fetch stream by hand. Frames are separated by a blank line and
 * a partial frame may straddle two chunks — hence the buffer.
 *
 * Returns an abort function; calling it stops the stream but does NOT stop the server-side
 * run, which is already in flight on a worker thread and already charged. The console's own run
 * flow uses jobs instead (lib/jobs.ts), which can be cancelled and reconnected to; this stays
 * for the guided release and the upload wizard.
 */
export function runRelease(req: RunRequest, handlers: RunHandlers): () => void {
  const controller = new AbortController()

  ;(async () => {
    try {
      const res = await fetch(
        `${BASE}/run`,
        authHeaders({
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
          body: JSON.stringify(req),
          signal: controller.signal,
        })!,
      )

      if (!res.ok || !res.body) {
        handlers.onError?.(`Server refused the run (${res.status}).`)
        return
      }

      await readSse(res.body, (event, payload) => {
        if (event === 'start') handlers.onStart?.(payload as StartEvent)
        else if (event === 'stage') handlers.onStage?.(payload as StageEvent)
        else if (event === 'done') handlers.onDone?.(payload as RunResult)
        else if (event === 'error') {
          handlers.onError?.((payload as { message?: string }).message ?? 'Run failed.')
        }
      })
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        handlers.onError?.(
          (err as Error).message ||
            'Could not reach the API. Is uvicorn running on port 8000?',
        )
      }
    }
  })()

  return () => controller.abort()
}
