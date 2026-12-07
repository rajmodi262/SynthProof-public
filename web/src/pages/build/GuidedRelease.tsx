import { useEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'

import { ChannelsPanel } from '@/components/ChannelsPanel'
import { useTerms } from '@/components/terms/PlainEnglish'
import { api, runRelease } from '@/lib/api'
import type {
  DatasetOption,
  DomainCostResult,
  RunRequest,
  RunResult,
  StageEvent,
  UploadResult,
} from '@/types'
import { STAGE_ORDER } from '@/types'
import { DomainSourceTag } from './upload/DomainSourceTag'
import { PassingLine, UploadWizard } from './upload/UploadWizard'
import { VerifyStep } from './VerifyStep'

export const STEPS = ['Pick data', 'Set privacy', 'Release', 'What leaked', 'Verify'] as const

// Epsilon choices, smallest (most private) first. Inputs to a run, not results.
export const EPS_CHOICES = [0.25, 0.5, 1, 2, 4, 8] as const
const DEFAULT_EPS_INDEX = 2

// The run route's own defaults (synthproof/api/routes/run.py RunRequest).
const DEFAULT_ROWS = 2000
const MIN_ROWS = 100
const DELTA = 1e-5

const STAGE_LABEL: Record<string, string> = {
  split: 'Split off a real holdout',
  budget: 'Plan the privacy budget',
  canaries: 'Plant test records (canaries)',
  profile: 'Profile the columns',
  fit: 'Fit the private model',
  generate: 'Generate the synthetic table',
  audit: 'Audit: look for the canaries',
  utility_fit: 'Train models for utility',
  utility: 'Score utility',
  attack: 'Membership attack',
  attack_domias: 'Density attack (DOMIAS)',
  attack_singling_out: 'Singling-out attack',
  attack_linkability: 'Linkability attack',
  attack_attribute_inference: 'Attribute-inference attack',
}

function rowsFor(d: DatasetOption | undefined): number {
  if (!d || d.rows === null) return DEFAULT_ROWS
  return Math.max(MIN_ROWS, Math.min(d.rows, DEFAULT_ROWS))
}

type RunState =
  | { status: 'idle' }
  | { status: 'running'; stages: StageEvent[] }
  | { status: 'done'; stages: StageEvent[]; result: RunResult }
  | { status: 'error'; stages: StageEvent[]; message: string }

function DataStep({
  datasets,
  error,
  chosen,
  onChoose,
  onRetry,
  eps,
  onUploaded,
}: {
  datasets: DatasetOption[] | null
  error: string | null
  chosen: string | null
  onChoose: (id: string) => void
  onRetry: () => void
  eps: number
  onUploaded: (res: UploadResult) => void
}) {
  const { t } = useTerms()
  const [uploadOpen, setUploadOpen] = useState(false)
  if (error) {
    return (
      <div
        role="alert"
        className="rounded-xl border border-seal/50 bg-seal-bg p-3 text-sm text-seal"
      >
        Could not load the datasets: {error}{' '}
        <button type="button" className="underline underline-offset-2" onClick={onRetry}>
          Try again
        </button>
      </div>
    )
  }
  if (!datasets) return <p className="font-mono text-xs text-faint">loading datasets…</p>
  return (
    <div className="flex flex-col gap-4">
      <fieldset>
        <legend className="font-sans text-sm text-muted">
          Which table should the release be built from?
        </legend>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {datasets.map((d) => {
            const on = d.id === chosen
            return (
              <label
                key={d.id}
                className={`flex cursor-pointer flex-col rounded-xl border p-3 transition focus-within:outline-2 focus-within:outline-brass ${
                  on ? 'border-brass bg-card shadow-e1' : 'border-line bg-card hover:border-muted'
                }`}
              >
                <span className="flex items-center gap-2 font-sans text-sm font-semibold text-ink">
                  <input
                    type="radio"
                    name="dataset"
                    value={d.id}
                    checked={on}
                    onChange={() => onChoose(d.id)}
                    className="accent-(--brass)"
                  />
                  {d.label}
                </span>
                {(d.rows !== null || d.domain_source) && (
                  <span className="mt-0.5 flex flex-wrap items-center gap-2">
                    {d.rows !== null && (
                      <span className="font-mono text-[10px] text-faint">{d.rows} rows</span>
                    )}
                    <DomainSourceTag source={d.domain_source} />
                  </span>
                )}
                {d.note && (
                  <span className="mt-1 font-sans text-xs leading-snug text-muted">{d.note}</span>
                )}
              </label>
            )
          })}
        </div>
      </fieldset>
      {uploadOpen ? (
        <UploadWizard
          defaultEps={eps}
          delta={DELTA}
          runRows={DEFAULT_ROWS}
          onCancel={() => setUploadOpen(false)}
          onUploaded={(res) => {
            setUploadOpen(false)
            onUploaded(res)
          }}
        />
      ) : (
        <div className="rounded-xl border border-dashed border-line bg-card p-3">
          <button type="button" className="btn-ghost" onClick={() => setUploadOpen(true)}>
            {t('upload.own')}
          </button>
          <p className="mt-1.5 font-sans text-xs leading-snug text-muted">{t('upload.ownHint')}</p>
        </div>
      )}
    </div>
  )
}

type PrivacyCost =
  | { status: 'none' }
  | { status: 'loading' }
  | { status: 'ok'; cost: DomainCostResult }
  | { status: 'error'; message: string }

/**
 * The domain cost of a DP-estimated upload, priced again at the epsilon and row count this
 * release runs at. The wizard priced it before this step existed, at whatever epsilon it was
 * opened with; a release that cannot clear the category threshold fails at run time
 * (finding 3, workflow 1). Every figure comes from POST /api/domain/cost.
 */
function PrivacyCostPanel({ state }: { state: PrivacyCost }) {
  const { t, phrase } = useTerms()
  if (state.status === 'none') return null
  return (
    <div
      className="mt-4 rounded-xl border border-line bg-card p-3"
      data-testid="privacy-domain-cost"
    >
      <p className="font-sans text-sm font-semibold text-ink">{t('privacy.costTitle')}</p>
      <div aria-live="polite" className="mt-1 font-sans text-sm leading-relaxed text-ink">
        {state.status === 'loading' && (
          <p className="font-mono text-xs text-faint">{t('upload.costLoading')}</p>
        )}
        {state.status === 'error' && (
          <p role="alert" className="text-seal">
            {state.message}
          </p>
        )}
        {state.status === 'ok' && (
          <ul className="flex flex-col gap-1">
            <li>
              {phrase(
                'upload.cost',
                state.cost.profile_eps.toFixed(3),
                state.cost.synthesis_eps.toFixed(3),
              )}
            </li>
            {state.cost.category_threshold !== null && (
              <li>
                {phrase(
                  'upload.threshold',
                  Number.isInteger(state.cost.category_threshold)
                    ? String(state.cost.category_threshold)
                    : state.cost.category_threshold.toFixed(1),
                )}
              </li>
            )}
            <PassingLine cost={state.cost} />
          </ul>
        )}
      </div>
    </div>
  )
}

function PrivacyStep({
  epsIndex,
  onChange,
  cost,
}: {
  epsIndex: number
  onChange: (i: number) => void
  cost: PrivacyCost
}) {
  const eps = EPS_CHOICES[epsIndex]
  return (
    <div>
      <label htmlFor="eps" className="font-sans text-sm text-muted">
        Epsilon (ε), the privacy budget
      </label>
      <div className="mt-2 flex items-center gap-4">
        <input
          id="eps"
          type="range"
          min={0}
          max={EPS_CHOICES.length - 1}
          step={1}
          value={epsIndex}
          aria-valuetext={`epsilon ${eps}`}
          onChange={(e) => onChange(Number(e.target.value))}
          className="w-full accent-(--brass)"
        />
        <span
          className="w-14 shrink-0 text-right font-mono text-lg text-ink"
          data-testid="eps-value"
        >
          {eps}
        </span>
      </div>
      <div className="mt-1 flex justify-between font-mono text-[10px] text-faint">
        <span>more private</span>
        <span>more accurate</span>
      </div>
      <p className="mt-4 font-sans text-sm leading-relaxed text-muted">
        A smaller ε adds more noise, so each person is better hidden and the synthetic table is less
        faithful; a larger ε is more useful and promises less.
      </p>
      <PrivacyCostPanel state={cost} />
    </div>
  )
}

function RunStep({
  run,
  onRun,
  onCancel,
  datasetLabel,
  eps,
}: {
  run: RunState
  onRun: () => void
  onCancel: () => void
  datasetLabel: string
  eps: number
}) {
  const reduce = useReducedMotion()
  const stages = run.status === 'idle' ? [] : run.stages
  const seen = new Set(stages.map((s) => s.stage))
  const done = STAGE_ORDER.filter((s) => seen.has(s)).length
  return (
    <div className="flex flex-col gap-4">
      <p className="font-sans text-sm text-muted">
        Build a real release from <strong className="text-ink">{datasetLabel}</strong> at ε ={' '}
        <strong className="font-mono text-ink">{eps}</strong>: fit a private model, generate a
        synthetic table, audit it, attack it, and sign its Privacy Data Sheet.
      </p>
      <div className="flex flex-wrap gap-2">
        {run.status === 'running' ? (
          <button type="button" className="btn-ghost" onClick={onCancel}>
            Stop watching
          </button>
        ) : (
          <button type="button" className="btn-brass" onClick={onRun}>
            {run.status === 'idle' ? 'Run the release' : 'Run it again'}
          </button>
        )}
      </div>

      {run.status !== 'idle' && (
        <div>
          <div
            className="h-1.5 overflow-hidden rounded-full bg-paper-2"
            role="progressbar"
            aria-label="Release progress"
            aria-valuemin={0}
            aria-valuemax={STAGE_ORDER.length}
            aria-valuenow={run.status === 'done' ? STAGE_ORDER.length : done}
          >
            <motion.div
              className="h-full bg-brass"
              initial={false}
              animate={{
                width: `${((run.status === 'done' ? STAGE_ORDER.length : done) / STAGE_ORDER.length) * 100}%`,
              }}
              transition={reduce ? { duration: 0 } : { duration: 0.3 }}
            />
          </div>
          <ol className="mt-3 grid gap-1 sm:grid-cols-2" aria-live="polite">
            {stages.map((s, i) => (
              <li
                key={`${s.stage}-${i}`}
                className="flex items-center gap-2 font-sans text-xs text-ink"
              >
                <span className="text-verify" aria-hidden>
                  ✓
                </span>
                {STAGE_LABEL[s.stage] ?? s.stage}
              </li>
            ))}
            {run.status === 'running' && <li className="font-mono text-xs text-faint">working…</li>}
          </ol>
        </div>
      )}

      {run.status === 'error' && (
        <div
          role="alert"
          className="rounded-xl border border-seal/50 bg-seal-bg p-3 text-sm text-seal"
        >
          The release did not complete: {run.message}
        </div>
      )}
      {run.status === 'done' && (
        <p className="font-sans text-sm text-verify">
          Released and signed. Go on to see what it gives away.
        </p>
      )}
    </div>
  )
}

function LeakStep({ result }: { result: RunResult }) {
  const m = result.measurements
  const a = result.attack
  return (
    <div className="flex flex-col gap-4">
      <div className="rounded-xl border border-line bg-card p-4">
        <p className="font-sans text-sm font-semibold text-ink">What the attacks found</p>
        <ul className="mt-2 flex flex-col gap-2 font-sans text-sm leading-relaxed text-muted">
          <li>
            <strong className="text-ink">Canary audit.</strong> Test records were planted in the
            data and the audit looked for them in the output. It measured an ε of{' '}
            <span className="font-mono text-ink">{m.audited_eps.toFixed(3)}</span> against the
            proved <span className="font-mono text-ink">{m.proved_eps.toFixed(3)}</span>
            {m.audit_ceiling !== null && (
              <>
                , and could not have shown more than{' '}
                <span className="font-mono text-ink">{m.audit_ceiling.toFixed(2)}</span>
              </>
            )}
            . A low number means the audit did not detect a leak, not that there is none.
          </li>
          <li>
            <strong className="text-ink">Membership attack</strong> ({a.name}). It tried to tell who
            was in the training data and scored an AUC of{' '}
            <span className="font-mono text-ink">{a.auc.toFixed(3)}</span>, where 0.5 is a coin flip
            and 1 is certainty.
          </li>
        </ul>
        {result.audit.range_note && (
          <p className="mt-2 font-sans text-xs leading-snug text-faint">
            {result.audit.range_note}
          </p>
        )}
      </div>
      <p className="font-sans text-sm leading-relaxed text-muted">
        Those attacks look at the table. The rest of the release is listed channel by channel below,
        as the checker reads this release’s signed sheet.
      </p>
      <ChannelsPanel channels={result.channels} provedEps={m.proved_eps} />
    </div>
  )
}

/**
 * Part 2 of Door 2: one real release, step by step. Every figure on these steps comes from the
 * run stream's frames or the verifier; nothing is typed in.
 */
export function GuidedRelease() {
  const [step, setStep] = useState(0)
  const [datasets, setDatasets] = useState<DatasetOption[] | null>(null)
  const [dataError, setDataError] = useState<string | null>(null)
  const [dataAttempt, setDataAttempt] = useState(0)
  const [dataset, setDataset] = useState<string | null>(null)
  const [epsIndex, setEpsIndex] = useState(DEFAULT_EPS_INDEX)
  const [run, setRun] = useState<RunState>({ status: 'idle' })
  // Schemas of the DP-estimated uploads made here, so Set privacy can price their domain again.
  const [dpSchemas, setDpSchemas] = useState<Record<string, UploadResult['schema']>>({})
  const [privacyCost, setPrivacyCost] = useState<PrivacyCost>({ status: 'none' })
  const cancel = useRef<(() => void) | null>(null)
  const panel = useRef<HTMLDivElement>(null)
  const reduce = useReducedMotion()

  useEffect(() => {
    let live = true
    setDataError(null)
    api
      .datasets()
      .then((d) => {
        if (!live) return
        setDatasets(d.datasets)
        setDataset((cur) => cur ?? d.datasets[0]?.id ?? null)
      })
      .catch((e: Error) => live && setDataError(e.message || 'Request failed.'))
    return () => {
      live = false
    }
  }, [dataAttempt])

  useEffect(() => () => cancel.current?.(), [])

  const chosen = datasets?.find((d) => d.id === dataset)
  const eps = EPS_CHOICES[epsIndex]
  const result = run.status === 'done' ? run.result : null
  const dpSchema = dataset ? dpSchemas[dataset] : undefined
  const runRows = rowsFor(chosen)

  useEffect(() => {
    if (step !== 1 || !dpSchema) {
      setPrivacyCost({ status: 'none' })
      return
    }
    let live = true
    setPrivacyCost({ status: 'loading' })
    api
      .domainCost({ schema: dpSchema, target_eps: eps, delta: DELTA, rows: runRows })
      .then((cost) => live && setPrivacyCost({ status: 'ok', cost }))
      .catch((e: Error) => live && setPrivacyCost({ status: 'error', message: e.message }))
    return () => {
      live = false
    }
  }, [step, dpSchema, eps, runRows])
  const furthest = result ? 4 : dataset ? 2 : 0

  function invalidate() {
    cancel.current?.()
    cancel.current = null
    setRun({ status: 'idle' })
  }

  function go(i: number) {
    if (i < 0 || i > furthest) return
    setStep(i)
    requestAnimationFrame(() => panel.current?.focus())
  }

  function start() {
    if (!dataset) return
    cancel.current?.()
    const req: RunRequest = {
      dataset,
      mechanism: 'pairwise',
      target_eps: eps,
      delta: DELTA,
      num_canaries: 60,
      rows: runRows,
    }
    setRun({ status: 'running', stages: [] })
    cancel.current = runRelease(req, {
      onStage: (e) =>
        setRun((r) => (r.status === 'running' ? { ...r, stages: [...r.stages, e] } : r)),
      onDone: (res) =>
        setRun((r) => ({
          status: 'done',
          stages: r.status === 'idle' ? [] : r.stages,
          result: res,
        })),
      onError: (message) =>
        setRun((r) => ({ status: 'error', stages: r.status === 'idle' ? [] : r.stages, message })),
    })
  }

  const nextDisabled = step >= STEPS.length - 1 || step + 1 > furthest || (step === 0 && !dataset)

  return (
    <section aria-labelledby="guided-title" className="mt-16">
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        Part 2 · Guided release
      </p>
      <h2 id="guided-title" className="mt-2 font-display text-3xl leading-tight">
        Build one for real
      </h2>
      <p className="mt-2 max-w-2xl font-sans text-sm leading-relaxed text-muted">
        Five steps. The release runs on this machine with SynthProof’s defaults: declared row count,
        declared schema where the dataset has one, seed withheld, and its scores labelled.
      </p>

      <nav aria-label="Release steps" className="mt-6">
        <ol className="grid grid-cols-5 gap-1">
          {STEPS.map((label, i) => {
            const current = i === step
            const reachable = i <= furthest
            return (
              <li key={label} className="min-w-0">
                <button
                  type="button"
                  onClick={() => go(i)}
                  disabled={!reachable}
                  aria-current={current ? 'step' : undefined}
                  className={`flex w-full flex-col items-start gap-1 border-t-2 pt-2 text-left transition disabled:cursor-not-allowed ${
                    current
                      ? 'border-brass text-ink'
                      : reachable
                        ? 'border-line text-muted hover:border-muted hover:text-ink'
                        : 'border-line text-faint opacity-60'
                  }`}
                >
                  <span className="font-mono text-[10px]">{i + 1}</span>
                  <span className="hidden font-sans text-xs sm:block">{label}</span>
                  <span className="sr-only sm:hidden">{label}</span>
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      <div
        ref={panel}
        tabIndex={-1}
        className="mt-6 rounded-2xl border border-line bg-paper-2/60 p-4 outline-none sm:p-6"
        aria-labelledby="step-title"
      >
        <h3 id="step-title" className="font-display text-2xl">
          {step + 1}. {STEPS[step]}
        </h3>
        <motion.div
          key={step}
          className="mt-4"
          initial={reduce ? false : { opacity: 0, y: 6 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
        >
          {step === 0 && (
            <DataStep
              datasets={datasets}
              error={dataError}
              chosen={dataset}
              onChoose={(id) => {
                setDataset(id)
                invalidate()
              }}
              onRetry={() => setDataAttempt((n) => n + 1)}
              eps={eps}
              onUploaded={(res) => {
                if (res.domain_source === 'dp-estimated') {
                  setDpSchemas((m) => ({ ...m, [res.id]: res.schema }))
                }
                setDataset(res.id)
                invalidate()
                setDataAttempt((n) => n + 1)
              }}
            />
          )}
          {step === 1 && (
            <PrivacyStep
              cost={privacyCost}
              epsIndex={epsIndex}
              onChange={(i) => {
                setEpsIndex(i)
                invalidate()
              }}
            />
          )}
          {step === 2 && (
            <RunStep
              run={run}
              onRun={start}
              onCancel={() => {
                cancel.current?.()
                cancel.current = null
                setRun((r) =>
                  r.status === 'running'
                    ? {
                        status: 'error',
                        stages: r.stages,
                        message: 'Stopped watching. The server may still finish the run.',
                      }
                    : r,
                )
              }}
              datasetLabel={chosen?.label ?? dataset ?? ''}
              eps={eps}
            />
          )}
          {step === 3 && result && <LeakStep result={result} />}
          {step === 4 && result && <VerifyStep sheet={result.sheet} />}
        </motion.div>

        <div className="mt-6 flex items-center justify-between gap-2">
          <button
            type="button"
            className="btn-ghost"
            onClick={() => go(step - 1)}
            disabled={step === 0}
          >
            ← Back
          </button>
          <button
            type="button"
            className="btn-brass"
            onClick={() => go(step + 1)}
            disabled={nextDisabled}
          >
            {step === 2 && !result ? 'Run it first' : 'Next →'}
          </button>
        </div>
      </div>
    </section>
  )
}
