/* Door 3's run flow as jobs (lib/jobs.ts). What could go wrong, and is pinned here:
 *
 *   a refresh mid-run loses the release: the page forgets the job, or reconnects without
 *     replaying the stages that already ran
 *   a job the server no longer holds hangs the console on "running", or is shown as refunded
 *   cancel implies the budget came back, or shows a figure the API did not send
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '@testing-library/jest-dom/vitest'

import App from './App'
import { ACTIVE_JOB_KEY, PENDING_JOB_KEY } from '@/lib/activeJob'
import { TERMS } from '@/components/terms/terms'

const jobs = vi.hoisted(() => ({
  getJob: vi.fn(),
  streamJob: vi.fn(),
  cancelJob: vi.fn(),
  runJob: vi.fn(),
  createJob: vi.fn(),
  listJobs: vi.fn(),
}))
vi.mock('@/lib/jobs', () => jobs)

vi.mock('@/lib/api', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/lib/api')>()
  return {
    ...real,
    api: {
      ...real.api,
      datasets: vi.fn().mockResolvedValue({ datasets: [] }),
      mechanisms: vi.fn().mockResolvedValue({ mechanisms: [], attacks_not_implemented: [] }),
      ledger: vi.fn().mockResolvedValue({
        verified: true,
        head: '0'.repeat(64),
        count: 0,
        total_eps_spent: 0,
        eps_by_actor: {},
        entries: [],
      }),
    },
  }
})
// The 3D chamber and the verifier need WebGL and big chunks; neither is under test here.
vi.mock('@/components/PrivacyChamber', () => ({ PrivacyChamber: () => null }))
vi.mock('@/components/VerifierModal', () => ({ VerifierModal: () => null }))

const JOB_ID = `job_${'c'.repeat(32)}`
const REMEMBERED = {
  job_id: JOB_ID,
  job_token: 'tok-1',
  mechanism: 'pairwise',
  dataset: 'toy',
  target_eps: 1,
  sweep: false,
}
const STATUS = {
  job_id: JOB_ID,
  status: 'running',
  charge: { entry_id: 'e1', eps_charged: 0.731, hash: 'h' },
}

beforeEach(() => {
  // jsdom has no matchMedia; the console reads it for the system theme.
  vi.stubGlobal(
    'matchMedia',
    vi.fn().mockReturnValue({
      matches: false,
      addEventListener() {},
      removeEventListener() {},
      addListener() {},
      removeListener() {},
    }),
  )
  sessionStorage.setItem(ACTIVE_JOB_KEY, JSON.stringify(REMEMBERED))
})

afterEach(() => {
  vi.clearAllMocks()
  sessionStorage.clear()
})

describe('the console run flow, as jobs', () => {
  it('resumes the running release after a refresh and replays its stages', async () => {
    jobs.getJob.mockResolvedValue(STATUS)
    jobs.streamJob.mockImplementation((_id, _token, _from, handlers) => {
      handlers.onStage?.({ stage: 'split', fit_rows: 480, holdout_rows: 120 })
      return new Promise(() => undefined) // still running
    })
    render(<App />)
    expect(await screen.findByTestId('job-reconnected')).toHaveTextContent(
      TERMS['jobs.reconnected'].expert,
    )
    expect(jobs.getJob).toHaveBeenCalledWith(JOB_ID, 'tok-1')
    // Replayed from the start of the stored events.
    expect(jobs.streamJob.mock.calls[0].slice(0, 3)).toEqual([JOB_ID, 'tok-1', 0])
    expect(await screen.findAllByTestId('pipeline-stage')).toHaveLength(1)
    expect(screen.getByRole('button', { name: /Abort Verification Pipeline/i })).toBeInTheDocument()
  })

  it('a job the server no longer holds says its budget stays spent, and is forgotten', async () => {
    jobs.getJob.mockRejectedValue(Object.assign(new Error('gone'), { status: 404 }))
    render(<App />)
    const note = await screen.findByTestId('job-note')
    expect(note).toHaveTextContent(/no longer held/)
    expect(note).toHaveTextContent(/stays spent/)
    expect(sessionStorage.getItem(ACTIVE_JOB_KEY)).toBeNull()
    expect(jobs.streamJob).not.toHaveBeenCalled()
  })

  it("cancel shows the API's charged epsilon and says it stays spent", async () => {
    jobs.getJob.mockResolvedValue(STATUS)
    let handlers: { onCancelled?: (f: unknown) => void } = {}
    jobs.streamJob.mockImplementation((_id, _token, _from, h) => {
      handlers = h
      return new Promise(() => undefined)
    })
    jobs.cancelJob.mockResolvedValue({ ...STATUS, status: 'running', cancel_requested: true })
    render(<App />)
    const abort = await screen.findByRole('button', { name: /Abort Verification Pipeline/i })
    await userEvent.click(abort)
    await waitFor(() => expect(jobs.cancelJob).toHaveBeenCalledWith(JOB_ID, 'tok-1'))
    const note = await screen.findByTestId('job-note')
    expect(note).toHaveTextContent('0.731')
    expect(note).toHaveTextContent(/stays spent/)
    // Cooperative: not forgotten, and not called cancelled, until the server says how it ended.
    expect(note).not.toHaveTextContent(/^Cancelled/)
    expect(sessionStorage.getItem(ACTIVE_JOB_KEY)).not.toBeNull()
    expect(screen.queryByRole('button', { name: /Abort Verification Pipeline/i })).toBeNull()
    expect(screen.getByTestId('cancelling')).toBeInTheDocument()
    // The terminal event arrives: now it is cancelled, and forgotten.
    act(() => handlers.onCancelled?.({ eps_charged: 0.731, entry_id: 'e1', message: 'm' }))
    await waitFor(() => expect(sessionStorage.getItem(ACTIVE_JOB_KEY)).toBeNull())
    expect(screen.getByTestId('job-note')).toHaveTextContent(/^Cancelled/)
  })

  it("shows the server's note, not a fixed 'cancelled', when cancel is only requested", async () => {
    jobs.getJob.mockResolvedValue(STATUS)
    jobs.streamJob.mockImplementation(() => new Promise(() => undefined))
    const note = 'Cancel requested: it takes effect at the next stage boundary. Server note 42.'
    jobs.cancelJob.mockResolvedValue({ ...STATUS, cancel_requested: true, note })
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: /Abort Verification Pipeline/i }))
    expect(await screen.findByTestId('job-note')).toHaveTextContent('Server note 42.')
    // The stream was not detached: the job may still finish.
    expect(sessionStorage.getItem(ACTIVE_JOB_KEY)).not.toBeNull()
  })

  it('a cancel request that fails keeps the job, which is still running', async () => {
    jobs.getJob.mockResolvedValue(STATUS)
    jobs.streamJob.mockImplementation(() => new Promise(() => undefined))
    jobs.cancelJob.mockRejectedValue(Object.assign(new Error('Server error'), { status: 502 }))
    render(<App />)
    await userEvent.click(await screen.findByRole('button', { name: /Abort Verification Pipeline/i }))
    await waitFor(() => expect(jobs.cancelJob).toHaveBeenCalled())
    expect(await screen.findByText(/still running/)).toBeInTheDocument()
    expect(sessionStorage.getItem(ACTIVE_JOB_KEY)).not.toBeNull()
    // And it can be asked again.
    expect(screen.getByRole('button', { name: /Abort Verification Pipeline/i })).toBeInTheDocument()
  })

  it('a stream lost after its retries keeps the job, so a refresh reconnects', async () => {
    jobs.getJob.mockResolvedValue(STATUS)
    const lost = 'Lost the connection to the release. Refresh the page to reconnect.'
    jobs.streamJob.mockImplementation((_id, _token, _from, h) => {
      if (h.onLost) h.onLost(lost)
      else h.onError?.(lost)
      return Promise.resolve()
    })
    render(<App />)
    expect(await screen.findByText(/Lost the connection/)).toBeInTheDocument()
    expect(JSON.parse(sessionStorage.getItem(ACTIVE_JOB_KEY)!).job_id).toBe(JOB_ID)
  })

  it('a request whose answer a refresh interrupted is re-sent with the same key', async () => {
    sessionStorage.removeItem(ACTIVE_JOB_KEY)
    const request = {
      dataset: 'toy',
      mechanism: 'pairwise',
      target_eps: 2,
      delta: 1e-5,
      seed: null,
      num_canaries: 4,
      rows: 500,
    }
    sessionStorage.setItem(
      PENDING_JOB_KEY,
      JSON.stringify({ idempotency_key: 'key-123', request, sweep: false }),
    )
    jobs.runJob.mockReturnValue({ cancel: vi.fn(), detach: vi.fn() })
    render(<App />)
    await waitFor(() => expect(jobs.runJob).toHaveBeenCalled())
    const [req, , key] = jobs.runJob.mock.calls[0]
    expect(key).toBe('key-123')
    expect(req).toMatchObject(request)
  })

  it('an interrupted sweep resumes only the running release, and says so', async () => {
    sessionStorage.setItem(ACTIVE_JOB_KEY, JSON.stringify({ ...REMEMBERED, sweep: true }))
    jobs.getJob.mockResolvedValue(STATUS)
    jobs.streamJob.mockImplementation(() => new Promise(() => undefined))
    render(<App />)
    expect(await screen.findByTestId('job-note')).toHaveTextContent(
      TERMS['jobs.sweepInterrupted'].expert,
    )
  })
})
