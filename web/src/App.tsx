import { Suspense, lazy, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { api } from '@/lib/api'
import { releaseHref } from '@/lib/hashPath'
import { cancelJob, getJob, runJob, streamJob, type JobHandlers, type JobStatus } from '@/lib/jobs'
import {
  forgetJob,
  forgetPending,
  recallJob,
  recallPending,
  rememberJob,
  rememberPending,
  requestFor,
} from '@/lib/activeJob'
import type { CloudLayer } from '@/components/PrivacyChamber'
import { KpiRow } from '@/components/KpiRow'
import { RightRail } from '@/components/RightRail'
import { LedgerChain } from '@/components/LedgerChain'
import { Controls } from '@/components/Controls'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { WhenVisible } from '@/components/WhenVisible'
import { PlainEnglishProvider, PlainEnglishToggle, useTerms } from '@/components/terms/PlainEnglish'
import { SWEEP_GRID, pointFromResult, seriesFor, seriesKey, type FrontierPoint } from '@/lib/frontier'
import type { RunStateContext } from '@/explainers/explainers'
import type {
  DatasetOption,
  LedgerState,
  Mechanism,
  RunRequest,
  RunResult,
  StageEvent,
  StartEvent,
} from '@/types'

// Loaded on demand, so the first paint does not wait for three.js (the chamber), KaTeX (the
// frontier and explainer drawer) or the verifier. The main chunk was 1.5 MB before this.
const PrivacyChamber = lazy(() => import('@/components/PrivacyChamber').then((m) => ({ default: m.PrivacyChamber })))
const FrontierStudio = lazy(() => import('@/components/FrontierStudio').then((m) => ({ default: m.FrontierStudio })))
const DetailDrawer = lazy(() => import('@/components/DetailDrawer').then((m) => ({ default: m.DetailDrawer })))
const VerifierModal = lazy(() => import('@/components/VerifierModal').then((m) => ({ default: m.VerifierModal })))
const GuidedTourModal = lazy(() => import('@/components/GuidedTourModal').then((m) => ({ default: m.GuidedTourModal })))

// `className` sets the placeholder's height to the component's own, so nothing below it jumps
// when the chunk arrives (the chamber's 192 px placeholder caused a 0.54 layout shift).
function Loading({ label, className = 'h-48' }: { label: string; className?: string }) {
  return (
    <div role="status" className={`${className} flex items-center justify-center rounded-xl border border-line bg-card/60 font-mono text-xs text-muted`}>
      Loading {label}…
    </div>
  )
}

// True from the first time `on` is true, and from then on. The explainer drawer and the tour are
// mounted on first use, not at load: the drawer's chunk carries KaTeX (78 kB gzipped, plus its
// stylesheet) and was fetched on every first paint for a drawer that starts closed. Once mounted
// they stay mounted, so their close animations run exactly as before.
function useLatch(on: boolean) {
  const [latched, setLatched] = useState(on)
  if (on && !latched) setLatched(true)
  return latched || on
}

const DEFAULT_CONFIG: RunRequest = {
  dataset: 'toy',
  mechanism: 'pairwise',
  target_eps: 1.0,
  delta: 1e-5,
  seed: null,
  num_canaries: 60,
  rows: 2000,
}

// Storage access throws when site data is blocked; the theme then follows the system, unsaved.
function storedTheme(): string | null {
  try {
    return localStorage.getItem('sp-theme')
  } catch {
    return null
  }
}

function useTheme() {
  const [dark, setDark] = useState(() => {
    const stored = storedTheme()
    return stored === 'dark' || (!stored && window.matchMedia('(prefers-color-scheme: dark)').matches)
  })

  // A layout effect, so the theme is on <html> before the first paint. As a plain effect the
  // console painted light and then transitioned (transition-all) to dark, and axe, reading
  // mid-transition, reported light-theme colours on the dark background.
  useLayoutEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light')
    try {
      localStorage.setItem('sp-theme', dark ? 'dark' : 'light')
    } catch {
      // not remembered; the toggle still works for this page
    }
  }, [dark])

  return [dark, setDark] as const
}

type Preset = { id: string; label: string; eps: number; rows: number; refuses?: boolean }
const DEMO_PRESETS: Preset[] = [
  { id: '01_healthcare_patient_outcomes', label: '🏥 Clinical Outcomes', eps: 0.75, rows: 800 },
  { id: '02_financial_credit_risk', label: '💳 Credit Risk', eps: 1.0, rows: 1000 },
  { id: '03_telecom_customer_churn', label: '📱 Telecom Churn', eps: 1.5, rows: 800 },
  { id: '04_hr_employee_attrition', label: '⚡ HR Attrition (fastest)', eps: 1.0, rows: 600 },
  {
    id: '05_quick_demo_demographics',
    label: '🛑 Refusal Demo (400 rows)',
    eps: 0.5,
    rows: 400,
    refuses: true,
  },
]

export type LayoutMode = 'studio' | 'executive'

export default function App() {
  return (
    <PlainEnglishProvider>
      <Console />
    </PlainEnglishProvider>
  )
}

function Console() {
  const [dark, setDark] = useTheme()
  const { t, phrase } = useTerms()

  const [datasets, setDatasets] = useState<DatasetOption[]>([])
  const [mechanisms, setMechanisms] = useState<Mechanism[]>([])
  const [ledger, setLedger] = useState<LedgerState | null>(null)
  const [offline, setOffline] = useState(false)

  const [config, setConfig] = useState<RunRequest>(DEFAULT_CONFIG)
  const [submitted, setSubmitted] = useState<RunRequest | null>(null)
  const [running, setRunning] = useState(false)
  const [stages, setStages] = useState<StageEvent[]>([])
  const [start, setStart] = useState<StartEvent | null>(null)
  const [result, setResult] = useState<RunResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  // The release in flight, as a job on the server (lib/jobs.ts): `cancel` asks the server to
  // stop it (its ε stays spent), `detach` only stops listening. `stopSequence` ends a sweep.
  const current = useRef<{ cancel: () => Promise<unknown>; detach: () => void } | null>(null)
  const stopSequence = useRef<(() => void) | null>(null)
  // Notes about the job flow: reconnected after a refresh, cancelled, gone, sweep interrupted.
  const [reconnected, setReconnected] = useState(false)
  const [jobNote, setJobNote] = useState<string | null>(null)
  // A cancel was requested: the job keeps running until its next stage boundary, and may still
  // finish. The console keeps listening until the terminal event says which.
  const [cancelling, setCancelling] = useState(false)
  // Every release completed in this session, for the measured frontier.
  const [frontier, setFrontier] = useState<FrontierPoint[]>([])
  const [sweepProgress, setSweepProgress] = useState<{ done: number; total: number } | null>(null)

  // Layout mode & presentation state
  const [layoutMode, setLayoutMode] = useState<LayoutMode>('studio')
  const [kpiExpanded, setKpiExpanded] = useState(true)

  // Modals & Drawers
  const [verifierOpen, setVerifierOpen] = useState(false)
  const [tourOpen, setTourOpen] = useState(false)
  const [exportingCapsule, setExportingCapsule] = useState(false)
  const [activeExplainer, setActiveExplainer] = useState<string | null>(null)
  const [selectedLedgerIndex, setSelectedLedgerIndex] = useState<number | undefined>(undefined)
  const drawerMounted = useLatch(activeExplainer !== null)
  const tourMounted = useLatch(tourOpen)

  // 3D Chamber Layer toggles
  const [layer, setLayer] = useState<CloudLayer>('both')
  const [showCanaries, setShowCanaries] = useState(true)
  const [showLinks, setShowLinks] = useState(true)

  const refreshLedger = useCallback(() => {
    api.ledger().then(setLedger).catch(() => undefined)
  }, [])

  useEffect(() => {
    Promise.all([api.datasets(), api.mechanisms(), api.ledger()])
      .then(([d, m, l]) => {
        setDatasets(d.datasets)
        setMechanisms(m.mechanisms)
        setLedger(l)
        const firstAvailable = m.mechanisms.find((x) => x.available)
        if (firstAvailable && !m.mechanisms.find((x) => x.key === DEFAULT_CONFIG.mechanism)?.available) {
          setConfig((c) => ({ ...c, mechanism: firstAvailable.key }))
        }
      })
      .catch(() => setOffline(true))
  }, [])

  // Budget spent so far
  const spent = useMemo(() => {
    for (let i = stages.length - 1; i >= 0; i--) {
      const v = stages[i].eps_spent
      if (typeof v === 'number') return v
    }
    return result?.measurements.proved_eps ?? 0
  }, [stages, result])

  const currentStage = running ? (stages[stages.length - 1]?.stage ?? 'starting') : null

  // The handlers one release's job stream drives. `onDone` continues a sweep.
  //
  // The remembered job is forgotten ONLY when the job has ended for this tab: a terminal event
  // (done, error, cancelled), a 404 (gone), or a refusal. A stream that was lost after its
  // retries keeps it, because the job is still running and charged and a refresh reconnects.
  function releaseHandlers(req: RunRequest, sweep: boolean, onDone: () => void): JobHandlers {
    const ended = () => {
      forgetJob()
      forgetPending()
      setCancelling(false)
    }
    return {
      onStart: setStart,
      onStage: (e) => setStages((prev) => [...prev, e]),
      onDone: (r) => {
        ended()
        setResult(r)
        setFrontier((prev) => [...prev, pointFromResult(req, r)])
        refreshLedger()
        onDone()
      },
      onError: (m, status) => {
        ended()
        current.current = null
        const text = status === 429 ? `${t('jobs.busy')} (${m})` : m
        setError(sweep ? `Sweep stopped at ε = ${req.target_eps}: ${text}` : text)
        setRunning(false)
        setSweepProgress(null)
        refreshLedger()
      },
      onLost: (m) => {
        // Not forgotten: the job runs on, charged; a refresh reconnects to it.
        current.current = null
        setCancelling(false)
        setError(m)
        setRunning(false)
        setSweepProgress(null)
      },
      onCancelled: (f) => {
        ended()
        current.current = null
        setJobNote(phrase('jobs.cancelledNote', f.eps_charged))
        setRunning(false)
        setSweepProgress(null)
        refreshLedger()
      },
      onGone: () => {
        ended()
        current.current = null
        setJobNote(t('jobs.gone'))
        setRunning(false)
        setSweepProgress(null)
      },
    }
  }

  // Runs `reqs` one after another, each as a job (lib/jobs.ts): charged when it is submitted,
  // run on the server, and remembered for this tab so a refresh reconnects to it. Each
  // completed release becomes a frontier point; a failure or a cancel stops the rest.
  function runSequence(reqs: RunRequest[], sweep: boolean, resumeKey?: string) {
    setRunning(true)
    setError(null)
    setJobNote(null)
    setReconnected(false)
    setCancelling(false)
    let stopped = false
    stopSequence.current = () => {
      stopped = true
    }

    const step = (i: number) => {
      if (stopped || i >= reqs.length) {
        current.current = null
        setRunning(false)
        setSweepProgress(null)
        return
      }
      const req = reqs[i]
      setStages([])
      setResult(null)
      setStart(null)
      setSubmitted(req)
      if (sweep) setSweepProgress({ done: i + 1, total: reqs.length })
      current.current = runJob(
        req,
        {
          ...releaseHandlers(req, sweep, () => step(i + 1)),
          // Before the request is sent: the server charges before it answers, so a refresh in
          // between must still be able to reach this job (re-sent with the same key on mount).
          onPending: (key) => rememberPending({ idempotency_key: key, request: req, sweep }),
          onCreated: (status, token) => {
            rememberJob({
              job_id: status.job_id,
              job_token: token,
              mechanism: req.mechanism ?? config.mechanism,
              dataset: req.dataset ?? config.dataset,
              target_eps: req.target_eps ?? config.target_eps,
              rows: req.rows,
              delta: req.delta,
              num_canaries: req.num_canaries,
              sweep,
            })
            forgetPending()
          },
        },
        i === 0 ? resumeKey : undefined,
      )
    }
    step(0)
  }

  // After a refresh: reconnect to the release this tab was running and replay its events from
  // the server's copy. Nothing is re-run or charged again. A 404 means the server no longer
  // holds it (TTL, restart) -- its ε stays spent, and the console says so.
  useEffect(() => {
    const remembered = recallJob()
    if (!remembered) {
      // A request sent before the refresh whose answer never arrived: re-send it with the same
      // Idempotency-Key. The server returns the job it already charged, or -- if the request
      // never reached it -- runs it now, once.
      const pending = recallPending()
      if (pending) {
        setSubmitted(pending.request)
        runSequence([pending.request], false, pending.idempotency_key)
        if (pending.sweep) setJobNote(t('jobs.sweepInterrupted'))
      }
      return
    }
    forgetPending()
    const controller = new AbortController()
    const { job_id: id, job_token: token } = remembered
    // The request as it ran: rows, delta and canary pairs too, so its frontier point and the
    // parameters shown are the job's, not the defaults (never the seed).
    const req = requestFor(remembered, DEFAULT_CONFIG)
    getJob(id, token)
      .then(() => {
        if (controller.signal.aborted) return
        setReconnected(true)
        setRunning(true)
        setSubmitted(req)
        setStages([])
        if (remembered.sweep) setJobNote(t('jobs.sweepInterrupted'))
        current.current = {
          cancel: () => cancelJob(id, token),
          detach: () => controller.abort(),
        }
        setCancelling(false)
        stopSequence.current = null
        void streamJob(
          id,
          token,
          0,
          releaseHandlers(req, false, () => {
            current.current = null
            setRunning(false)
          }),
          controller.signal,
        )
      })
      .catch((err: { status?: number; message?: string }) => {
        if (controller.signal.aborted) return
        if (err?.status === 404) {
          forgetJob()
          setJobNote(t('jobs.gone'))
        } else {
          setError(err?.message ?? 'Could not reconnect to the running release.')
        }
      })
    return () => controller.abort()
    // Once, on mount: the remembered job is this tab's, whatever the vocabulary later becomes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function handleRun() {
    runSequence([config], false)
  }

  function handleSweep() {
    if (running) return
    const base = submitted ?? config
    runSequence(SWEEP_GRID.map((eps) => ({ ...base, target_eps: eps })), true)
  }

  // Cancel asks the server to stop the job at its next stage boundary. Cancellation is
  // cooperative, so a release past its last boundary still finishes: the console shows the
  // server's own note, keeps listening, and reports whichever terminal event arrives --
  // `cancelled` or `done`. The job is forgotten only then (releaseHandlers), never after a
  // failed cancel request: the job is still running and still reachable.
  async function handleCancel() {
    stopSequence.current?.()
    setSweepProgress(null)
    const job = current.current
    if (!job || cancelling) return
    setCancelling(true)
    try {
      const status = (await job.cancel()) as JobStatus | null
      if (status) {
        setJobNote(status.note || phrase('jobs.cancelRequested', status.charge.eps_charged))
      }
    } catch (err) {
      const code = (err as { status?: number }).status
      if (code === 404) {
        // The server no longer holds it: nothing left to listen to.
        job.detach()
        current.current = null
        forgetJob()
        forgetPending()
        setRunning(false)
        setCancelling(false)
        setJobNote(t('jobs.gone'))
      } else if (code === 409) {
        // It had already ended: its terminal event is on its way down the stream.
        setCancelling(false)
      } else {
        setCancelling(false)
        setError(`${(err as Error).message || 'Could not cancel the release.'} ${t('jobs.cancelFailed')}`)
      }
    } finally {
      refreshLedger()
    }
  }

  function selectPreset(preset: Preset) {
    if (running) return
    const found = datasets.find((d) => d.id === preset.id || d.id.includes(preset.id.slice(3, 10)))
    if (found) {
      setError(null)
      setConfig((c) => ({
        ...c,
        dataset: found.id,
        target_eps: preset.eps,
        rows: preset.rows,
      }))
    } else {
      // A missing table used to be a silent no-op: the click did nothing and the next run used
      // whatever dataset was already selected, so a demo preset could run on the toy table.
      setError(
        `Demo table '${preset.id}' is not available on this server (expected in demo_datasets/).`,
      )
    }
  }

  async function handleDownloadCapsule() {
    if (!result?.sheet) return
    setExportingCapsule(true)
    try {
      const html = await api.exportCapsule(result.sheet, result.sample_records || [])
      const blob = new Blob([html], { type: 'text/html' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${result.sheet.dataset_name || 'synthproof'}_verified_capsule.html`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    } catch (err: any) {
      alert(`Export failed: ${err.message}`)
    } finally {
      setExportingCapsule(false)
    }
  }

  const [copiedSheet, setCopiedSheet] = useState(false)
  function copySheetJson() {
    if (!result?.sheet) return
    navigator.clipboard.writeText(JSON.stringify(result.sheet, null, 2))
    setCopiedSheet(true)
    setTimeout(() => setCopiedSheet(false), 2000)
  }

  // Explainer context for DetailDrawer
  const explainerContext: RunStateContext = {
    result,
    ledger,
    targetEps: (submitted ?? config).target_eps,
    selectedLedgerIndex,
  }

  function openExplainer(key: string, ledgerIdx?: number) {
    setSelectedLedgerIndex(ledgerIdx)
    setActiveExplainer(key)
  }

  return (
    <div className="min-h-screen bg-paper text-ink selection:bg-brass selection:text-on-accent">
      {/* ------------------------------------------------------------- 1. Header (Sticky H 56px)
          Below lg the header wraps onto more rows instead of running off the side, and below sm
          it scrolls away rather than pinning those rows over a phone screen. At a 412 px viewport
          it was 673 px wide: a sideways scroll, and mobile Chrome zoomed the page out to fit it,
          which pulled the deferred 3D chamber "into view" and loaded three.js at first paint. */}
      <header className="relative z-30 min-h-14 border-b border-line bg-paper/90 backdrop-blur-md sm:sticky sm:top-0">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-2 sm:px-5 lg:h-14 lg:flex-nowrap lg:py-0">
          {/* Left: back to the three doors (#/), then the Product Lockup */}
          <div className="flex items-center gap-2.5">
            <a
              href="#/"
              className="mr-1 whitespace-nowrap rounded-md border border-line px-2 py-1 font-mono text-xs text-muted transition-colors hover:border-brass hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
            >
              {t('header.allDoors')}
            </a>
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-brass text-on-accent shadow-brass">
              <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
            </div>
            <div>
              <div className="flex items-baseline gap-1.5">
                <span className="font-display text-xl font-normal tracking-tight text-ink">SynthProof</span>
                <span className="rounded bg-paper-2 px-1.5 py-0.2 font-mono text-[9px] font-semibold text-brass border border-line">
                  ATELIER
                </span>
              </div>
            </div>
          </div>

          {/* Center: View Mode Switcher (Executive vs Studio Focus) */}
          <div className="flex items-center rounded-lg border border-line bg-paper-2 p-0.5">
            <button
              type="button"
              onClick={() => setLayoutMode('studio')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 font-mono text-xs font-semibold transition-all ${
                layoutMode === 'studio'
                  ? 'bg-brass text-on-accent shadow-xs'
                  : 'text-muted hover:text-ink'
              }`}
            >
              <span>🔬 3D Studio Focus</span>
            </button>
            <button
              type="button"
              onClick={() => setLayoutMode('executive')}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1 font-mono text-xs font-semibold transition-all ${
                layoutMode === 'executive'
                  ? 'bg-brass text-on-accent shadow-xs'
                  : 'text-muted hover:text-ink'
              }`}
            >
              <span>⬡ Executive Grid</span>
            </button>
          </div>

          {/* Presets (Desktop). xl, not 2xl: at 2xl they vanished below 1536 px, which is most
              laptops -- including the one the viva demo runs on and the e2e viewport. */}
          <div className="hidden xl:flex items-center gap-1">
            <span className="font-mono text-[10px] uppercase tracking-wider text-faint mr-1">
              Demo Presets:
            </span>
            {DEMO_PRESETS.map((p) => {
              const active = config.dataset === p.id || config.dataset.includes(p.id.slice(3, 10))
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => selectPreset(p)}
                  disabled={running}
                  // The refusal preset must say it will be refused BEFORE it is clicked: an
                  // earlier "Viva Quick" button promised a run and produced a refusal.
                  title={
                    p.refuses
                      ? 'Expected to be REFUSED: 400 rows is below the 500-row floor. Demonstrates data-blind refusal — pre-flight sees only the schema and the row count, never the data.'
                      : `${p.rows} rows at eps=${p.eps}`
                  }
                  className={`rounded-full px-2 py-0.5 font-mono text-[10px] font-medium transition-all ${
                    active
                      ? p.refuses
                        ? 'bg-amber-600 text-white shadow-xs'
                        : 'bg-brass text-on-accent shadow-xs'
                      : p.refuses
                      ? 'border border-amber-600/40 bg-amber-600/10 text-amber-800 dark:text-amber-300'
                      : 'border border-line bg-card text-muted hover:border-brass hover:text-ink'
                  }`}
                >
                  {p.label}
                </button>
              )
            })}
          </div>

          {/* Right: Actions and Theme Toggle */}
          <div className="flex items-center gap-2">
            <a
              href="#/releases"
              className="whitespace-nowrap rounded-md border border-line px-2 py-1 font-mono text-xs text-muted transition-colors hover:border-brass hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
            >
              {t('releases.headerLink')}
            </a>
            <PlainEnglishToggle />
            <button
              onClick={() => setTourOpen(true)}
              className="btn-ghost px-2.5! py-1! text-xs! font-mono"
            >
              <span>🎯 Tour</span>
            </button>
            <button
              onClick={() => setVerifierOpen(true)}
              className="btn-brass px-2.5! py-1! text-xs! font-mono"
              aria-label="Open the Zero-Trust Verifier"
            >
              <span>🛡️ Verifier</span>
            </button>
            <button
              onClick={() => setDark(!dark)}
              className="flex h-7 w-7 items-center justify-center rounded-md border border-line text-muted hover:border-brass hover:text-ink"
              aria-label="Toggle theme"
            >
              {dark ? '☀️' : '🌙'}
            </button>
          </div>
        </div>
      </header>

      {offline && (
        <div className="border-b border-seal/40 bg-seal-bg px-6 py-2">
          <p className="mx-auto max-w-[1600px] font-mono text-xs text-seal">
            ⚠️ Cannot reach the API. Start it with <strong>python run_prototype.py</strong>
          </p>
        </div>
      )}

      {/* ------------------------------------------------------------- Main Content Area */}
      <main className="mx-auto max-w-[1600px] px-5 py-4 space-y-5">
        {/* 2. Collapsible KPI Row (Saves vertical space so 3D Chamber is 100% visible on screen) */}
        <section className="rounded-xl border border-line bg-card/60 p-3 shadow-e0">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="font-mono text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
                {t('console.telemetry')}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setKpiExpanded(!kpiExpanded)}
              className="font-mono text-[10px] text-faint hover:text-brass flex items-center gap-1"
            >
              <span>{kpiExpanded ? '▲ Compact Dials' : '▼ Expand 7 Cards'}</span>
            </button>
          </div>

          <AnimatePresence initial={false}>
            {kpiExpanded ? (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-2.5"
              >
                <KpiRow
                  result={result}
                  ledger={ledger}
                  activeExplainer={activeExplainer}
                  onOpenExplainer={(key) => openExplainer(key)}
                />
              </motion.div>
            ) : (
              <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-line/50 pt-2 font-mono text-xs">
                <span className="text-muted">
                  {t('console.compactProved')}: <strong className="text-ink font-mono">{result?.measurements.proved_eps.toFixed(3) ?? '—'}</strong>
                </span>
                <span className="text-muted">
                  {t('console.compactAudited')}: <strong className="text-ink font-mono">{result?.measurements.audited_eps.toFixed(3) ?? '—'}</strong>
                </span>
                <span className="text-muted">
                  {t('console.compactReach')}: <strong className="text-brass font-mono">{result?.audit.ceiling.toFixed(2) ?? '—'}</strong>
                </span>
                <span className="text-muted">
                  {t('console.compactCorr')}: <strong className="text-ink font-mono">{result?.measurements.correlation_error.toFixed(3) ?? '—'}</strong>
                </span>
                <span className="text-muted">
                  Rows: <strong className="text-ink font-mono">{typeof result?.sheet?.num_rows === 'number' ? result.sheet.num_rows : '—'}</strong>
                </span>
                <span className="text-muted">
                  {t('console.compactLedger')}: <strong className="text-ink font-mono">{ledger?.count ?? 0} blocks</strong>
                </span>
                <span className={ledger?.verified ? 'text-verify font-semibold' : 'text-seal font-semibold'}>
                  {ledger?.verified ? t('console.chainIntact') : t('console.chainBroken')}
                </span>
              </div>
            )}
          </AnimatePresence>
        </section>

        {/* 3. Center Stage (3D Chamber) + Controls + Right Rail */}
        {layoutMode === 'studio' ? (
          /* Studio Focus Layout: 3D Chamber is Hero Centerpiece (620px tall on first screen!) */
          <div className="grid gap-5 xl:grid-cols-[280px_minmax(0,1fr)_320px]">
            {/* Left: Release Controls */}
            <div className="order-2 xl:order-1">
              <Controls
                datasets={datasets}
                mechanisms={mechanisms}
                config={config}
                setConfig={setConfig}
                running={running}
                onRun={handleRun}
                onCancel={handleCancel}
                cancelling={cancelling}
                onUploaded={() => api.datasets().then((d) => setDatasets(d.datasets))}
              />
            </div>

            {/* Center Hero: 3D Privacy Chamber Stage (Takes Center Command!) */}
            <div className="order-1 xl:order-2 flex flex-col min-h-[580px] lg:min-h-[620px]">
              <ErrorBoundary fallbackTitle="3D Privacy Chamber Stage">
                <WhenVisible placeholder={<Loading label="the privacy chamber" className="min-h-[580px]" />}>
                <Suspense fallback={<Loading label="the privacy chamber" className="min-h-[580px]" />}>
                <PrivacyChamber
                  cloud={result?.cloud ?? null}
                  layer={layer}
                  showCanaries={showCanaries}
                  showLinks={showLinks}
                  running={running}
                  currentStage={currentStage}
                  mechanism={submitted?.mechanism}
                  eps={submitted?.target_eps}
                  onLayerChange={setLayer}
                  onToggleCanaries={setShowCanaries}
                  onToggleLinks={setShowLinks}
                  onPointClick={(type) => {
                    if (type === 'synthetic') openExplainer('aim')
                    else if (type === 'canary') openExplainer('canary')
                    else openExplainer('boundary')
                  }}
                />
                </Suspense>
                </WhenVisible>
              </ErrorBoundary>
            </div>

            {/* Right: Rail Readouts */}
            <div className="order-3">
              <RightRail
                spent={spent}
                targetEps={(submitted ?? config).target_eps}
                currentStage={currentStage}
                result={result}
                stages={stages}
                running={running}
                onOpenExplainer={(key) => openExplainer(key)}
              />
            </div>
          </div>
        ) : (
          /* Executive Grid Layout */
          <div className="grid gap-5 lg:grid-cols-[300px_minmax(0,1fr)] xl:grid-cols-[300px_minmax(0,1fr)_340px]">
            <div>
              <Controls
                datasets={datasets}
                mechanisms={mechanisms}
                config={config}
                setConfig={setConfig}
                running={running}
                onRun={handleRun}
                onCancel={handleCancel}
                cancelling={cancelling}
                onUploaded={() => api.datasets().then((d) => setDatasets(d.datasets))}
              />
            </div>

            <div className="flex flex-col min-h-[520px]">
              <ErrorBoundary fallbackTitle="3D Privacy Chamber Stage">
                <WhenVisible placeholder={<Loading label="the privacy chamber" className="min-h-[580px]" />}>
                <Suspense fallback={<Loading label="the privacy chamber" className="min-h-[580px]" />}>
                <PrivacyChamber
                  cloud={result?.cloud ?? null}
                  layer={layer}
                  showCanaries={showCanaries}
                  showLinks={showLinks}
                  running={running}
                  currentStage={currentStage}
                  mechanism={submitted?.mechanism}
                  eps={submitted?.target_eps}
                  onLayerChange={setLayer}
                  onToggleCanaries={setShowCanaries}
                  onToggleLinks={setShowLinks}
                  onPointClick={(type) => {
                    if (type === 'synthetic') openExplainer('aim')
                    else if (type === 'canary') openExplainer('canary')
                    else openExplainer('boundary')
                  }}
                />
                </Suspense>
                </WhenVisible>
              </ErrorBoundary>
            </div>

            <div className="lg:col-span-2 xl:col-span-1">
              <RightRail
                spent={spent}
                targetEps={(submitted ?? config).target_eps}
                currentStage={currentStage}
                result={result}
                stages={stages}
                running={running}
                onOpenExplainer={(key) => openExplainer(key)}
              />
            </div>
          </div>
        )}

        {/* The job flow, said plainly: a reconnect after a refresh, a cancel, a gone job. Every
            one of them says the budget stays spent, because it does. */}
        {(reconnected || jobNote) && (
          <div role="status" className="space-y-1 rounded-lg border border-line bg-card p-3">
            {reconnected && (
              <p data-testid="job-reconnected" className="font-mono text-xs text-ink">
                {t('jobs.reconnected')}
              </p>
            )}
            {jobNote && (
              <p data-testid="job-note" className="font-mono text-xs text-ink">
                {jobNote}
              </p>
            )}
          </div>
        )}

        {/* Release history (F2): where the completed release was kept, or why it was not. */}
        {result?.release && !running && (
          <div role="status" data-testid="release-saved" className="rounded-lg border border-line bg-card p-3">
            <p className="font-mono text-xs text-ink">
              {result.release.note}
              {result.release.stored && result.release.release_id && (
                <>
                  {' '}
                  <a
                    href={releaseHref(result.release.release_id)}
                    className="text-brass underline hover:text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
                  >
                    {t('releases.openSaved')}
                  </a>
                </>
              )}
            </p>
          </div>
        )}

        {/* Error notification */}
        <AnimatePresence>
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="rounded-lg border border-seal bg-seal-bg p-4"
            >
              <div className="flex items-center gap-2 font-mono text-xs font-semibold uppercase tracking-wider text-seal">
                <span>⚠️ Run Failed</span>
              </div>
              <p className="mt-1 font-mono text-xs text-ink">{error}</p>
            </motion.div>
          )}
        </AnimatePresence>

        {/* 4. Full 12-Column Ledger Spine & Tamper Studio */}
        <section>
          {result?.ledger.eps_charged != null && (
            <p
              data-testid="charged-at-start"
              title={t('jobs.chargedAtStartTitle')}
              className="mb-2 font-mono text-xs text-muted"
            >
              {t('frontier.colProved')}:{' '}
              <strong className="text-ink">{result.measurements.proved_eps.toFixed(3)}</strong>
              {typeof result.sheet?.total_proved_eps === 'number' && (
                <>
                  {' · '}
                  <span title={t('jobs.releaseEpsTitle')}>{t('jobs.releaseEps')}</span>:{' '}
                  <strong className="text-ink">{(result.sheet.total_proved_eps as number).toFixed(3)}</strong>
                </>
              )}
              {' · '}
              {t('jobs.chargedAtStart')}: <strong className="text-ink">ε {result.ledger.eps_charged}</strong>
            </p>
          )}
          {result?.diagnostics_withheld && (
            <p data-testid="diagnostics-withheld" className="mb-2 font-mono text-xs text-muted">
              {result.diagnostics_withheld}
            </p>
          )}
          <ErrorBoundary fallbackTitle="Cryptographic Privacy Ledger">
            <LedgerChain
              ledger={ledger}
              onRefresh={refreshLedger}
              onOpenBlockExplainer={(idx) => openExplainer('ledger', idx)}
            />
          </ErrorBoundary>
        </section>

        {/* 5. Frontier Curve & Correlation Topology (if available) */}
        {result && (
          <section>
            <ErrorBoundary fallbackTitle="Frontier Modeling Studio">
              <Suspense fallback={<Loading label="the frontier" />}>
              <FrontierStudio
                result={result}
                points={submitted ? seriesFor(frontier, seriesKey(submitted)) : []}
                onSweep={handleSweep}
                running={running}
                sweepProgress={sweepProgress}
              />
              </Suspense>
            </ErrorBoundary>
          </section>
        )}

        {/* 6. Privacy Data Sheet Export */}
        {result && start && (
          <section className="rounded-xl border border-line bg-card p-6 shadow-e0">
            <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-display text-2xl text-ink">{t('sheet.title')}</h3>
                <p className="mt-0.5 text-xs text-muted">{t('sheet.blurb')}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider ${
                    result.sheet?.signature
                      ? 'border-verify/40 bg-verify-bg text-verify'
                      : 'border-seal/40 bg-seal-bg text-seal'
                  }`}
                >
                  {result.sheet?.signature ? '✓ Signed (Ed25519)' : 'Unsigned'}
                </span>
                <button
                  onClick={() => setVerifierOpen(true)}
                  className="btn-brass px-3! py-1! text-xs!"
                >
                  🛡️ Inspect in Verifier
                </button>
                <button
                  onClick={copySheetJson}
                  className="btn-ghost px-3! py-1! text-xs!"
                >
                  {copiedSheet ? '✓ Copied!' : '📋 Copy JSON-LD'}
                </button>
                <button
                  onClick={handleDownloadCapsule}
                  disabled={exportingCapsule}
                  className="btn-verify px-3! py-1! text-xs!"
                >
                  {exportingCapsule ? 'Packaging...' : '📦 Export Standalone Capsule (.html)'}
                </button>
              </div>
            </header>

            <pre tabIndex={0} aria-label="Privacy Data Sheet JSON" className="thin-scroll max-h-72 overflow-auto rounded-lg border border-line bg-paper-2 p-4 font-mono text-[11px] leading-relaxed text-ink shadow-inset">
              {JSON.stringify(result.sheet, null, 2)}
            </pre>
          </section>
        )}

        {/* Footer */}
        <footer className="border-t border-line py-5">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-muted font-sans">
            <div>
              SynthProof — B.Tech Capstone · Runs locally · Every number computed.
            </div>
            <div className="font-mono text-[11px] text-faint">
              docs/design/PUBLIC_RELEASE_BOUNDARY.md
            </div>
          </div>
        </footer>
      </main>

      {/* One boundary each: the drawer and the tour now load on first use, and a chunk still in
          flight must not blank a modal that is already open. */}
      {/* Signature DetailDrawer */}
      {drawerMounted && (
        <Suspense fallback={null}>
          <DetailDrawer
            explainerKey={activeExplainer}
            context={explainerContext}
            onClose={() => setActiveExplainer(null)}
          />
        </Suspense>
      )}

      {/* Modals */}
      <Suspense fallback={null}>
        <VerifierModal
          isOpen={verifierOpen}
          onClose={() => setVerifierOpen(false)}
          initialSheet={result?.sheet}
          sampleRecords={result?.sample_records}
        />
      </Suspense>

      {tourMounted && (
        <Suspense fallback={null}>
          <GuidedTourModal
            isOpen={tourOpen}
            onClose={() => setTourOpen(false)}
            onOpenVerifier={() => setVerifierOpen(true)}
          />
        </Suspense>
      )}
    </div>
  )
}
