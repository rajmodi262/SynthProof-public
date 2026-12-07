/**
 * Releases as jobs (synthproof/api/jobs.py, routes/jobs.py).
 *
 * A job is charged to the ledger when it is created, before the server reads a row of the
 * table, and it runs on the server whether or not this page is still listening. That is what
 * lets the console survive a refresh (it reconnects and replays the stored events) and offer a
 * cancel that stops the work -- but never refunds the budget.
 *
 * The job token is a capability: status, events and cancel need it. It travels in the
 * `X-Job-Token` header, never in a URL, so it stays out of logs and history.
 */
import type { components } from '@/api/schema'
import type { RunRequest, RunResult, StageEvent, StartEvent } from '@/types'
import { authHeaders } from './api'
import { readSse } from './sse'

type Schemas = components['schemas']
export type JobStatus = Schemas['JobStatus']
export type JobCreated = Schemas['JobCreated']
export type JobList = Schemas['JobList']
export type JobCancelledFrame = Schemas['JobCancelledFrame']

const BASE = '/api/jobs'
export const TOKEN_HEADER = 'X-Job-Token'
/** Backoff between reconnect attempts after a dropped stream: five tries, then give up. */
export const RETRY_DELAYS_MS = [1000, 2000, 4000, 4000, 4000]
/** Backoff between re-sends of a create that failed on the network or with a 5xx. */
export const CREATE_RETRY_DELAYS_MS = [1000, 3000]
const TERMINAL_EVENTS = new Set(['done', 'error', 'cancelled'])

/** A refused job request. `status` is the HTTP status (404 = gone or not yours). */
export class JobError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'JobError'
    this.status = status
  }
}

async function failure(res: Response, fallback: string): Promise<JobError> {
  let message = `${fallback} (${res.status})`
  try {
    const text = await res.text()
    const detail = (JSON.parse(text) as { detail?: unknown }).detail
    if (typeof detail === 'string' && detail) message = detail
    else if (detail && typeof (detail as { message?: unknown }).message === 'string') {
      message = (detail as { message: string }).message
    }
  } catch {
    // no readable body: the status is all there is
  }
  return new JobError(message, res.status)
}

export function idempotencyKey(): string {
  const c = globalThis.crypto as Crypto | undefined
  if (c && typeof c.randomUUID === 'function') return c.randomUUID()
  const bytes = new Uint8Array(16)
  c?.getRandomValues(bytes)
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
}

/** Submits a release. It is charged now. A retry with the same key returns the same job. */
export async function createJob(
  req: RunRequest,
  key: string = idempotencyKey(),
): Promise<{ status: JobStatus; job_token: string }> {
  const res = await fetch(
    BASE,
    authHeaders({
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
      body: JSON.stringify(req),
    }),
  )
  if (!res.ok) throw await failure(res, 'The server refused the release')
  const { job_token, ...status } = (await res.json()) as JobCreated
  return { status, job_token }
}

export async function getJob(id: string, token: string): Promise<JobStatus> {
  const res = await fetch(
    `${BASE}/${encodeURIComponent(id)}`,
    authHeaders({ headers: { [TOKEN_HEADER]: token } }),
  )
  if (!res.ok) throw await failure(res, 'Could not read the release')
  return (await res.json()) as JobStatus
}

/** Asks the server to stop the job. The epsilon charged at its start stays spent. */
export async function cancelJob(id: string, token: string): Promise<JobStatus> {
  const res = await fetch(
    `${BASE}/${encodeURIComponent(id)}/cancel`,
    authHeaders({ method: 'POST', headers: { [TOKEN_HEADER]: token } }),
  )
  if (!res.ok) throw await failure(res, 'Could not cancel the release')
  return (await res.json()) as JobStatus
}

export async function listJobs(): Promise<JobList> {
  const res = await fetch(BASE, authHeaders())
  if (!res.ok) throw await failure(res, 'Could not list releases')
  return (await res.json()) as JobList
}

export interface JobHandlers {
  /**
   * The stream dropped and five reconnects failed. The job is still on the server, charged, so
   * a caller must NOT forget it: a refresh reconnects. Without this handler it is an onError.
   */
  onLost?: (message: string) => void
  onStart?: (e: StartEvent) => void
  onStage?: (e: StageEvent) => void
  onDone?: (e: RunResult) => void
  onError?: (message: string, status?: number) => void
  onCancelled?: (e: JobCancelledFrame) => void
  /** A stored event index arrived (the start event is 0). */
  onEvent?: (index: number) => void
  /** The server no longer holds the job (404): expired, restarted, or never this browser's. */
  onGone?: () => void
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const t = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(t)
      resolve()
    })
  })
}

/**
 * Streams a job's events from index `from`, resuming at last-seen + 1 after a dropped
 * connection (up to five retries, 1, 2, 4, 4, 4 s apart) and stopping at the terminal event.
 */
export async function streamJob(
  id: string,
  token: string,
  from: number,
  handlers: JobHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let next = from
  let attempt = 0
  for (;;) {
    let terminal = false
    let progressed = false
    try {
      const res = await fetch(
        `${BASE}/${encodeURIComponent(id)}/events?from=${next}`,
        authHeaders({ headers: { [TOKEN_HEADER]: token, Accept: 'text/event-stream' }, signal }),
      )
      if (res.status === 404) {
        handlers.onGone?.()
        return
      }
      if (!res.ok || !res.body) throw await failure(res, 'The release stream was refused')
      await readSse(res.body, (event, payload, eventId) => {
        if (eventId !== null) {
          next = eventId + 1
          handlers.onEvent?.(eventId)
        }
        progressed = true
        if (event === 'start') handlers.onStart?.(payload as StartEvent)
        else if (event === 'stage') handlers.onStage?.(payload as StageEvent)
        else if (event === 'done') handlers.onDone?.(payload as RunResult)
        else if (event === 'cancelled') handlers.onCancelled?.(payload as JobCancelledFrame)
        else if (event === 'error') {
          handlers.onError?.((payload as { message?: string }).message ?? 'Run failed.')
        }
        if (TERMINAL_EVENTS.has(event)) terminal = true
      })
      if (terminal) return
    } catch (err) {
      if (signal?.aborted || (err as Error).name === 'AbortError') return
      if (err instanceof JobError && err.status < 500 && err.status !== 429) {
        handlers.onError?.(err.message, err.status)
        return
      }
    }
    if (signal?.aborted) return
    if (progressed) attempt = 0
    if (attempt >= RETRY_DELAYS_MS.length) {
      const message =
        'Lost the connection to the release. It is still running on the server, and its ε is ' +
        'already spent; refresh the page to reconnect.'
      if (handlers.onLost) handlers.onLost(message)
      else handlers.onError?.(message)
      return
    }
    await sleep(RETRY_DELAYS_MS[attempt++], signal)
    if (signal?.aborted) return
  }
}

export interface RunJobHandlers extends JobHandlers {
  /**
   * Called with the Idempotency-Key BEFORE the request is sent: remember it with the request, so
   * a refresh before the answer arrives can re-send it and get the same job, charged once.
   */
  onPending?: (idempotencyKey: string) => void
  /** The job exists and is charged; remember it so a refresh can reconnect. */
  onCreated?: (status: JobStatus, token: string) => void
}

/** A create that may be re-sent with the same key: the network failed, or the server 5xx-ed. */
function retriable(err: unknown): boolean {
  if (err instanceof JobError) return err.status >= 500
  return (err as Error)?.name !== 'AbortError'
}

/**
 * Creates a job and streams it. `cancel` asks the server to stop it (the charge stays);
 * `detach` only stops listening -- the job keeps running on the server.
 *
 * `key` is the Idempotency-Key: a fresh one, or the remembered one of a request a refresh
 * interrupted. A create that fails on the network or with a 5xx is re-sent with the same key,
 * so it can never be charged twice.
 */
export function runJob(
  req: RunRequest,
  handlers: RunJobHandlers,
  key: string = idempotencyKey(),
): { cancel: () => Promise<JobStatus | null>; detach: () => void } {
  const controller = new AbortController()
  const created = (async () => {
    try {
      handlers.onPending?.(key)
      let out: { status: JobStatus; job_token: string } | null = null
      for (let attempt = 0; out === null; attempt++) {
        try {
          out = await createJob(req, key)
        } catch (err) {
          if (!retriable(err) || attempt >= CREATE_RETRY_DELAYS_MS.length) throw err
          await sleep(CREATE_RETRY_DELAYS_MS[attempt], controller.signal)
          if (controller.signal.aborted) return null
        }
      }
      handlers.onCreated?.(out.status, out.job_token)
      return out
    } catch (err) {
      if (!controller.signal.aborted) {
        handlers.onError?.(
          (err as Error).message || 'Could not reach the API.',
          (err as JobError).status,
        )
      }
      return null
    }
  })()
  void created.then((out) => {
    if (out && !controller.signal.aborted) {
      void streamJob(out.status.job_id, out.job_token, 0, handlers, controller.signal)
    }
  })
  return {
    cancel: async () => {
      const out = await created
      return out ? cancelJob(out.status.job_id, out.job_token) : null
    },
    detach: () => controller.abort(),
  }
}
