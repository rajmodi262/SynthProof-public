/**
 * The console's running release, remembered for this tab so a refresh can reconnect to it.
 *
 * sessionStorage, not localStorage: it belongs to this tab and goes when the tab closes. Only
 * what reconnecting needs is kept -- the job id and its token, and the public request fields the
 * console shows and plots while it replays (mechanism, dataset, target, rows, delta, canary
 * pairs). NEVER the seed or any event payload: those stay on the server, readable only with the
 * token, for the job's lifetime.
 *
 * A PENDING record is written before the job is even requested: the request and its
 * Idempotency-Key. The server charges the release before it answers, so a refresh (or a dropped
 * connection) between the charge and the answer used to leave a charged, running release this
 * tab could never reach. On mount the console re-sends a pending request with the SAME key, and
 * the server hands back the same job, charged once (F1 review, 2026-11). A request with a seed
 * the user typed is not kept: the seed never goes to storage.
 *
 * Storage access can throw (blocked site data, some private windows). The job is then held in
 * memory for this page only, so a refresh cannot reconnect, and the console says the release is
 * no longer held -- its epsilon still spent.
 */
import type { RunRequest } from '@/types'

export const ACTIVE_JOB_KEY = 'synthproof.console.activeJob'
export const PENDING_JOB_KEY = 'synthproof.console.pendingJob'

export interface ActiveJob {
  job_id: string
  job_token: string
  mechanism: string
  dataset: string
  target_eps: number
  sweep: boolean
  /** The request's public size fields, so a reconnect plots and shows the release it ran. */
  rows?: number
  delta?: number
  num_canaries?: number
}

export interface PendingJob {
  idempotency_key: string
  request: RunRequest
  sweep: boolean
}

let memory: ActiveJob | null = null
let pendingMemory: PendingJob | null = null

const finite = (v: unknown): number | undefined =>
  typeof v === 'number' && Number.isFinite(v) ? v : undefined

function clean(j: ActiveJob): ActiveJob {
  const out: ActiveJob = {
    job_id: String(j.job_id),
    job_token: String(j.job_token),
    mechanism: String(j.mechanism),
    dataset: String(j.dataset),
    target_eps: Number(j.target_eps),
    sweep: Boolean(j.sweep),
  }
  const rows = finite(j.rows)
  const delta = finite(j.delta)
  const canaries = finite(j.num_canaries)
  if (rows !== undefined) out.rows = rows
  if (delta !== undefined) out.delta = delta
  if (canaries !== undefined) out.num_canaries = canaries
  return out
}

function valid(v: unknown): v is ActiveJob {
  const j = v as ActiveJob
  return (
    !!j &&
    typeof j.job_id === 'string' &&
    /^job_[0-9a-f]{32}$/.test(j.job_id) &&
    typeof j.job_token === 'string' &&
    j.job_token.length > 0 &&
    typeof j.mechanism === 'string' &&
    typeof j.dataset === 'string' &&
    typeof j.target_eps === 'number'
  )
}

export function rememberJob(job: ActiveJob): void {
  memory = clean(job)
  try {
    sessionStorage.setItem(ACTIVE_JOB_KEY, JSON.stringify(memory))
  } catch {
    // kept in memory for this page only
  }
}

export function recallJob(): ActiveJob | null {
  try {
    const raw = sessionStorage.getItem(ACTIVE_JOB_KEY)
    if (raw === null) return memory
    const parsed: unknown = JSON.parse(raw)
    return valid(parsed) ? clean(parsed) : null
  } catch {
    return memory
  }
}

export function forgetJob(): void {
  memory = null
  try {
    sessionStorage.removeItem(ACTIVE_JOB_KEY)
  } catch {
    // nothing stored
  }
}

/** The request a reconnected job ran, rebuilt from what was remembered (never the seed). */
export function requestFor(job: ActiveJob, defaults: RunRequest): RunRequest {
  return {
    ...defaults,
    dataset: job.dataset,
    mechanism: job.mechanism,
    target_eps: job.target_eps,
    seed: null,
    ...(job.rows !== undefined ? { rows: job.rows } : {}),
    ...(job.delta !== undefined ? { delta: job.delta } : {}),
    ...(job.num_canaries !== undefined ? { num_canaries: job.num_canaries } : {}),
  }
}

// ------------------------------------------------------------------ the pending request

const KEY_RE = /^[A-Za-z0-9_-]{1,64}$/

function cleanRequest(r: RunRequest): RunRequest {
  const out: RunRequest = {
    dataset: String(r.dataset),
    mechanism: String(r.mechanism),
    target_eps: Number(r.target_eps),
    delta: Number(r.delta),
    seed: null,
    num_canaries: Number(r.num_canaries),
    rows: Number(r.rows),
  }
  if (typeof r.target === 'string') out.target = r.target
  return out
}

/** Remembers a request about to be sent. Returns false (and keeps nothing) for a seeded one. */
export function rememberPending(p: PendingJob): boolean {
  if (p.request.seed !== null && p.request.seed !== undefined) return false
  if (!KEY_RE.test(p.idempotency_key)) return false
  pendingMemory = {
    idempotency_key: p.idempotency_key,
    request: cleanRequest(p.request),
    sweep: Boolean(p.sweep),
  }
  try {
    sessionStorage.setItem(PENDING_JOB_KEY, JSON.stringify(pendingMemory))
  } catch {
    // kept in memory for this page only
  }
  return true
}

export function recallPending(): PendingJob | null {
  try {
    const raw = sessionStorage.getItem(PENDING_JOB_KEY)
    if (raw === null) return pendingMemory
    const p = JSON.parse(raw) as PendingJob
    if (!p || typeof p.idempotency_key !== 'string' || !KEY_RE.test(p.idempotency_key)) return null
    if (!p.request || typeof p.request.dataset !== 'string') return null
    if (typeof p.request.mechanism !== 'string' || typeof p.request.target_eps !== 'number') {
      return null
    }
    return { idempotency_key: p.idempotency_key, request: cleanRequest(p.request), sweep: !!p.sweep }
  } catch {
    return pendingMemory
  }
}

export function forgetPending(): void {
  pendingMemory = null
  try {
    sessionStorage.removeItem(PENDING_JOB_KEY)
  } catch {
    // nothing stored
  }
}
