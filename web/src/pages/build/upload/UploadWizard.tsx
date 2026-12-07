import { useEffect, useId, useMemo, useRef, useState, type DragEvent, type ReactNode } from 'react'
import { motion, useReducedMotion } from 'framer-motion'

import { ChannelsPanel } from '@/components/ChannelsPanel'
import { Choice } from '@/components/Choice'
import { useTerms } from '@/components/terms/PlainEnglish'
import type { TermKey } from '@/components/terms/terms'
import { api } from '@/lib/api'
import type { Channel, DomainCostResult, UploadPreview, UploadResult } from '@/types'
import { channelsReport } from '../channelsApi'
import { DomainSourceTag } from './DomainSourceTag'
import {
  chooseCode,
  columnErrors,
  costSchema,
  domainSourceOf,
  draftFromPreview,
  needsTypedCodes,
  parseCategories,
  toSchemaJson,
  validateDraft,
  type ColumnDraft,
  type DomainMode,
  type Draft,
} from './schemaDraft'

const STEP_TERMS: readonly TermKey[] = [
  'upload.step.file',
  'upload.step.columns',
  'upload.step.domain',
  'upload.step.review',
]

const quoted = (codes: readonly string[]) => codes.map((c) => `"${c}"`).join(', ')
/** Shares and budgets as the API returned them, rounded for display only. */
const pct = (f: number) => `${Math.round(f * 100)}%`
const eps3 = (x: number) => x.toFixed(3)
const count = (x: number) => (Number.isInteger(x) ? String(x) : x.toFixed(1))

function FieldError({ id, errors }: { id: string; errors: string[] | undefined }) {
  if (!errors?.length) return null
  return (
    <p id={id} className="mt-1 font-sans text-xs text-seal">
      {errors.join(' ')}
    </p>
  )
}

// ------------------------------------------------------------------------------ step 1: file

function FileStep({
  inputId,
  file,
  preview,
  reading,
  error,
  onFile,
}: {
  inputId: string
  file: File | null
  preview: UploadPreview | null
  reading: boolean
  error: string | null
  onFile: (f: File) => void
}) {
  const { t, phrase } = useTerms()
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  function drop(e: DragEvent) {
    e.preventDefault()
    setDragging(false)
    const f = e.dataTransfer.files?.[0]
    if (f) onFile(f)
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <label htmlFor={inputId} className="sr-only">
          {t('upload.fileLabel')}
        </label>
        <input
          ref={input}
          id={inputId}
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          tabIndex={-1}
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) onFile(f)
            e.target.value = ''
          }}
        />
        <button
          type="button"
          onClick={() => input.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={drop}
          disabled={reading}
          className={`flex w-full flex-col items-center justify-center rounded-xl border-2 border-dashed p-4 text-center transition disabled:opacity-60 ${
            dragging ? 'border-brass bg-card' : 'border-line hover:border-brass/70 hover:bg-card'
          }`}
        >
          <span className="font-sans text-sm font-medium text-ink">
            {reading ? t('upload.reading') : t('upload.drop')}
          </span>
          {file && (
            <span className="mt-1 max-w-full truncate font-mono text-[10px] text-faint">
              {file.name}
            </span>
          )}
        </button>
        <p className="mt-2 font-sans text-xs text-muted">{t('upload.preview')}</p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-sm text-seal"
        >
          {error}
        </div>
      )}

      {preview && (
        <>
          <p className="font-mono text-xs text-muted" data-testid="preview-rows">
            {phrase('upload.rows', preview.rows)}
          </p>
          {preview.columns
            .filter((c) => c.text_codes.length > 0)
            .map((c) => (
              <div
                key={c.name}
                role="alert"
                className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-sm text-seal"
              >
                {phrase('upload.textCode', c.name, quoted(c.text_codes), pct(c.numeric_fraction))}
              </div>
            ))}
          <div className="overflow-x-auto rounded-xl border border-line bg-card">
            <table className="min-w-full text-left font-mono text-[11px]">
              <caption className="px-3 pt-2 text-left font-sans text-xs text-muted">
                {t('upload.sampleCaption')}
              </caption>
              <thead>
                <tr className="border-b border-line">
                  {preview.columns.map((c) => (
                    <th key={c.name} scope="col" className="px-3 py-2 font-semibold text-ink">
                      {c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Array.from({
                  length: Math.max(0, ...preview.columns.map((c) => c.sample.length)),
                }).map((_, r) => (
                  <tr key={r} className="border-b border-line/50 last:border-0">
                    {preview.columns.map((c) => (
                      <td key={c.name} className="whitespace-nowrap px-3 py-1.5 text-muted">
                        {c.sample[r] ?? ''}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

// --------------------------------------------------------------------------- step 2: columns

function ColumnsStep({
  prefix,
  draft,
  errors,
  onChange,
}: {
  prefix: string
  draft: Draft
  errors: Record<string, string[]> | null
  onChange: (i: number, col: ColumnDraft) => void
}) {
  const { t, phrase } = useTerms()
  return (
    <div className="flex flex-col gap-3">
      {errors?.[''] && (
        <p role="alert" className="font-sans text-sm text-seal">
          {errors[''].join(' ')}
        </p>
      )}
      {draft.map((c, i) => {
        const errId = `${prefix}-colerr-${i}`
        const errs = errors?.[c.name]
        return (
          <div
            key={c.name}
            className="rounded-xl border border-line bg-card p-3"
            data-testid={`column-${c.name}`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-sm font-semibold text-ink">{c.name}</span>
              <label className="flex items-center gap-2 font-sans text-xs text-muted">
                <input
                  type="checkbox"
                  checked={c.include}
                  onChange={(e) => onChange(i, { ...c, include: e.target.checked })}
                  className="accent-(--brass)"
                />
                {t('upload.include')}
              </label>
            </div>
            {!c.include ? (
              <p className="mt-1 font-mono text-[10px] text-faint">{t('upload.excluded')}</p>
            ) : c.textCodes.length > 0 ? (
              <div className="mt-2">
                <Choice
                  name={`${prefix}-code-${i}`}
                  legend={`${t('upload.code.legend')} · ${quoted(c.textCodes)}`}
                  hint={t('upload.code.hint')}
                  value={c.codeChoice}
                  stack
                  invalid={Boolean(errs)}
                  describedBy={errs ? errId : undefined}
                  options={[
                    {
                      value: 'missing',
                      label: phrase('upload.treatAsMissing', quoted(c.textCodes), c.name),
                    },
                    { value: 'categorical', label: t('upload.code.categorical') },
                  ]}
                  onChange={(v) => onChange(i, chooseCode(c, v))}
                />
                <FieldError id={errId} errors={errs} />
              </div>
            ) : (
              <div className="mt-2">
                <Choice
                  name={`${prefix}-kind-${i}`}
                  legend={t('upload.kind.legend')}
                  hint={t('upload.kind.hint')}
                  value={c.kind}
                  options={[
                    { value: 'numerical', label: t('upload.kind.numerical') },
                    { value: 'categorical', label: t('upload.kind.categorical') },
                  ]}
                  onChange={(v) => onChange(i, { ...c, kind: v })}
                />
                {needsTypedCodes(c) && (
                  <div className="mt-2">
                    <p
                      role="alert"
                      className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-sm text-seal"
                    >
                      {phrase('upload.unlisted', c.name, c.unlistedTokens, pct(c.numericFraction))}
                    </p>
                    <label
                      htmlFor={`${prefix}-typed-${i}`}
                      className="mt-2 block font-sans text-xs text-muted"
                    >
                      {t('upload.typedCodes')}
                    </label>
                    <input
                      id={`${prefix}-typed-${i}`}
                      type="text"
                      autoComplete="off"
                      className={`field mt-1 font-mono ${errs ? 'border-seal/60' : ''}`}
                      value={c.typedCodes}
                      aria-invalid={Boolean(errs) || undefined}
                      aria-describedby={[`${prefix}-typedhint-${i}`, errs ? errId : '']
                        .filter(Boolean)
                        .join(' ')}
                      onChange={(e) => onChange(i, { ...c, typedCodes: e.target.value })}
                    />
                    <p
                      id={`${prefix}-typedhint-${i}`}
                      className="mt-1 font-sans text-xs leading-snug text-muted"
                    >
                      {t('upload.typedCodesHint')}
                    </p>
                  </div>
                )}
                <FieldError id={errId} errors={errs} />
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}

// ---------------------------------------------------------------------------- step 3: domain

function NumberField({
  id,
  label,
  value,
  invalid,
  describedBy,
  onChange,
}: {
  id: string
  label: string
  value: string
  invalid: boolean
  describedBy?: string
  onChange: (v: string) => void
}) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="font-sans text-xs text-muted">
        {label}
      </label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        autoComplete="off"
        className={`field mt-1 font-mono ${invalid ? 'border-seal/60' : ''}`}
        value={value}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}

function ColumnDomain({
  prefix,
  index,
  col,
  errors,
  onChange,
}: {
  prefix: string
  index: number
  col: ColumnDraft
  errors: string[] | undefined
  onChange: (col: ColumnDraft) => void
}) {
  const { t } = useTerms()
  const dp = col.domain === 'dp-estimate'
  const errId = `${prefix}-domerr-${index}`
  const hintId = `${prefix}-domhint-${index}`
  const described = [hintId, errors ? errId : ''].filter(Boolean).join(' ')
  return (
    <div className="rounded-xl border border-line bg-card p-3" data-testid={`domain-${col.name}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-mono text-sm font-semibold text-ink">{col.name}</span>
        <span className="font-mono text-[10px] text-faint">
          {t(col.kind === 'numerical' ? 'upload.kind.numerical' : 'upload.kind.categorical')}
          {col.codeChoice === 'missing' && ` · ${quoted(col.textCodes)} → ${col.name}__missing`}
          {needsTypedCodes(col) &&
            ` · ${quoted(parseCategories(col.typedCodes))} → ${col.name}__missing`}
        </span>
      </div>
      <div className="mt-2">
        <Choice
          name={`${prefix}-dom-${index}`}
          legend={t('upload.col.legend')}
          value={col.domain}
          options={[
            { value: 'declared', label: t('upload.declare') },
            { value: 'dp-estimate', label: t('upload.dpEstimate') },
          ]}
          onChange={(v) => onChange({ ...col, domain: v })}
        />
      </div>
      {col.kind === 'numerical' ? (
        <div className="mt-3">
          <div className="grid gap-2 sm:grid-cols-2">
            <NumberField
              id={`${prefix}-lo-${index}`}
              label={t(dp ? 'upload.outerLower' : 'upload.lower')}
              value={col.lower}
              invalid={Boolean(errors)}
              describedBy={described}
              onChange={(v) => onChange({ ...col, lower: v })}
            />
            <NumberField
              id={`${prefix}-hi-${index}`}
              label={t(dp ? 'upload.outerUpper' : 'upload.upper')}
              value={col.upper}
              invalid={Boolean(errors)}
              describedBy={described}
              onChange={(v) => onChange({ ...col, upper: v })}
            />
          </div>
          <p id={hintId} className="mt-1 font-sans text-xs leading-snug text-muted">
            {t(dp ? 'upload.outerHint' : 'upload.boundsHint')}
          </p>
        </div>
      ) : dp ? (
        <p id={hintId} className="mt-3 font-sans text-xs leading-snug text-muted">
          {t('upload.dpCategoriesHint')}
        </p>
      ) : (
        <div className="mt-3">
          <label htmlFor={`${prefix}-cats-${index}`} className="font-sans text-xs text-muted">
            {t('upload.categories')}
          </label>
          <textarea
            id={`${prefix}-cats-${index}`}
            rows={2}
            className={`field mt-1 font-mono ${errors ? 'border-seal/60' : ''}`}
            value={col.categories}
            aria-invalid={Boolean(errors) || undefined}
            aria-describedby={described}
            onChange={(e) => onChange({ ...col, categories: e.target.value })}
          />
          <p id={hintId} className="mt-1 font-sans text-xs leading-snug text-muted">
            {t('upload.categoriesHint')}
          </p>
        </div>
      )}
      <FieldError id={errId} errors={errors} />
    </div>
  )
}

/**
 * How many categories of a DP-estimated column can clear the threshold at the release's row
 * count, from the API (`max_passing_categories`, `fit_rows`). Shared with the guided release's
 * Set-privacy step, which prices the cost again at the epsilon the release actually runs at.
 */
export function PassingLine({ cost }: { cost: DomainCostResult }) {
  const { phrase } = useTerms()
  if (
    cost.max_passing_categories == null ||
    cost.fit_rows == null ||
    cost.category_threshold == null
  ) {
    return null
  }
  // Fewer than two can pass: a DP-estimated column then keeps one category at most.
  const severe = cost.max_passing_categories < 2
  return (
    <li
      role={severe ? 'alert' : undefined}
      className={severe ? 'font-medium text-seal' : undefined}
      data-testid="passing-categories"
    >
      {phrase(
        'upload.passing',
        cost.max_passing_categories,
        cost.fit_rows,
        count(cost.category_threshold),
      )}
    </li>
  )
}

type CostState =
  | { status: 'none' }
  | { status: 'loading' }
  | { status: 'ok'; cost: DomainCostResult }
  | { status: 'error'; message: string }

function CostPanel({
  prefix,
  eps,
  onEps,
  state,
}: {
  prefix: string
  eps: string
  onEps: (v: string) => void
  state: CostState
}) {
  const { t, phrase } = useTerms()
  return (
    <div className="rounded-xl border border-line bg-card p-3" data-testid="domain-cost">
      <p className="font-sans text-sm font-semibold text-ink">{t('upload.costTitle')}</p>
      {state.status === 'none' ? (
        <p className="mt-1 font-sans text-xs text-muted">{t('upload.noCost')}</p>
      ) : (
        <>
          <div className="mt-2 max-w-[12rem]">
            <NumberField
              id={`${prefix}-cost-eps`}
              label={t('upload.costEps')}
              value={eps}
              invalid={!(Number(eps) > 0)}
              describedBy={`${prefix}-cost-hint`}
              onChange={onEps}
            />
          </div>
          <p id={`${prefix}-cost-hint`} className="mt-1 font-sans text-xs text-muted">
            {t('upload.costHint')}
          </p>
          <div aria-live="polite" className="mt-2 font-sans text-sm leading-relaxed text-ink">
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
                    eps3(state.cost.profile_eps),
                    eps3(state.cost.synthesis_eps),
                  )}
                </li>
                {state.cost.category_threshold !== null && (
                  <li>{phrase('upload.threshold', count(state.cost.category_threshold))}</li>
                )}
                {state.cost.bounds_bins !== null && (
                  <li>{phrase('upload.bins', state.cost.bounds_bins)}</li>
                )}
                <PassingLine cost={state.cost} />
              </ul>
            )}
          </div>
        </>
      )}
    </div>
  )
}

function DomainStep({
  prefix,
  draft,
  mode,
  onMode,
  errors,
  onChange,
  cost,
}: {
  prefix: string
  draft: Draft
  mode: DomainMode
  onMode: (m: DomainMode) => void
  errors: Record<string, string[]> | null
  onChange: (i: number, col: ColumnDraft) => void
  cost: ReactNode
}) {
  const { t } = useTerms()
  return (
    <div className="flex flex-col gap-3">
      <Choice
        name={`${prefix}-mode`}
        legend={t('upload.mode.legend')}
        hint={t('upload.mode.hint')}
        value={mode}
        stack
        options={[
          { value: 'declare', label: t('upload.mode.declare') },
          { value: 'inferred', label: t('upload.mode.inferred') },
        ]}
        onChange={onMode}
      />
      {mode === 'inferred' ? (
        <p
          className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-sm leading-relaxed text-seal"
          data-testid="inferred-warning"
        >
          {t('upload.inferredWarning')}
        </p>
      ) : (
        <>
          {draft.map((c, i) =>
            c.include ? (
              <ColumnDomain
                key={c.name}
                prefix={prefix}
                index={i}
                col={c}
                errors={errors?.[c.name]}
                onChange={(col) => onChange(i, col)}
              />
            ) : null,
          )}
          {cost}
        </>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------- step 4: review

type CheckerState =
  | { status: 'loading' }
  | { status: 'ok'; channels: Channel[] }
  | { status: 'error'; message: string }

function ReviewStep({
  source,
  checker,
  uploading,
  canUpload,
  error,
  done,
  onUpload,
}: {
  source: string
  checker: CheckerState
  uploading: boolean
  /** False while the draft is incomplete or a new file is still being read. */
  canUpload: boolean
  error: string | null
  done: UploadResult | null
  onUpload: () => void
}) {
  const { t, phrase } = useTerms()
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-sans text-sm text-muted">{t('upload.signs')}:</span>
        <code className="font-mono text-sm text-ink" data-testid="signs">
          {source}
        </code>
        <DomainSourceTag source={source} />
      </div>

      <div>
        <p className="font-sans text-sm font-semibold text-ink">{t('upload.checkerTitle')}</p>
        <div className="mt-2" aria-live="polite">
          {checker.status === 'loading' && (
            <p className="font-mono text-xs text-faint">{t('upload.costLoading')}</p>
          )}
          {checker.status === 'error' && (
            <p role="alert" className="font-sans text-sm text-seal">
              {checker.message}
            </p>
          )}
          {checker.status === 'ok' && (
            <ChannelsPanel channels={checker.channels} provedEps={null} />
          )}
        </div>
        {source === 'dp-estimated' && (
          <p className="mt-2 font-sans text-xs leading-snug text-muted">{t('upload.checkerDp')}</p>
        )}
        <p className="mt-2 font-sans text-xs leading-snug text-muted">{t('upload.checkerAfter')}</p>
      </div>

      <p className="font-sans text-xs leading-snug text-muted">{t('upload.rowsNote')}</p>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-sm text-seal"
        >
          {error}
        </div>
      )}

      {done ? (
        <div role="status" className="flex flex-col gap-2">
          <p className="font-sans text-sm text-verify">
            {phrase('upload.done', done.dataset.name, done.domain_source, done.dataset.rows)}
          </p>
          {done.warning && (
            <p className="rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-xs leading-snug text-seal">
              {done.warning}
            </p>
          )}
        </div>
      ) : (
        <div>
          <button
            type="button"
            className="btn-brass"
            onClick={onUpload}
            disabled={uploading || !canUpload}
          >
            {uploading
              ? t('upload.uploading')
              : source === 'inferred-nonprivate'
                ? t('upload.submitInferred')
                : t('upload.submit')}
          </button>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------------- wizard

/**
 * Uploads a CSV with a public schema the uploader declares, a domain estimated under DP, or
 * (flagged) one inferred from the file. Four steps: file and preview, column kinds and text
 * codes, domain per column with the DP cost, review with the checker's C3 verdict on a sketch.
 *
 * Nothing here reads a domain off the data: the preview returns raw sample cells and kinds, and
 * every bound and category list starts empty (schemaDraft.ts). The DP cost and the verdict come
 * from the API; the wizard types no number of its own.
 */
export function UploadWizard({
  onUploaded,
  onCancel,
  initialFile = null,
  defaultEps = 1,
  delta = 1e-5,
  runRows,
  debounceMs = 300,
}: {
  onUploaded: (res: UploadResult) => void
  onCancel?: () => void
  /** A file already chosen (the console's drop zone); its preview starts at once. */
  initialFile?: File | null
  /** The ε the caller's run is set to, used for the cost estimate. */
  defaultEps?: number
  delta?: number
  /** Rows the caller's release asks for; the cost's row figures use min(file rows, this). */
  runRows?: number
  debounceMs?: number
}) {
  const { t } = useTerms()
  const prefix = useId().replace(/:/g, '')
  const reduce = useReducedMotion()
  const panel = useRef<HTMLHeadingElement>(null)

  const [step, setStep] = useState(0)
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<UploadPreview | null>(null)
  const [reading, setReading] = useState(false)
  const [readError, setReadError] = useState<string | null>(null)
  const [draft, setDraft] = useState<Draft>([])
  const [mode, setMode] = useState<DomainMode>('declare')
  const [showErrors, setShowErrors] = useState(false)
  const [eps, setEps] = useState(String(defaultEps))
  const [cost, setCost] = useState<CostState>({ status: 'none' })
  const [checker, setChecker] = useState<CheckerState>({ status: 'loading' })
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [done, setDone] = useState<UploadResult | null>(null)
  const readSeq = useRef(0)

  async function readFile(f: File) {
    const seq = ++readSeq.current
    // A new file starts the wizard over: the steps after File describe the old draft, and the
    // Review step's Upload would otherwise send the new file with an empty schema (finding 1).
    setStep(0)
    setFile(f)
    setPreview(null)
    setDraft([])
    setReadError(null)
    setDone(null)
    setUploadError(null)
    setShowErrors(false)
    setReading(true)
    try {
      const p = await api.uploadPreview(f)
      if (seq !== readSeq.current) return
      setPreview(p)
      setDraft(draftFromPreview(p))
    } catch (e) {
      if (seq === readSeq.current) setReadError((e as Error).message || 'Preview failed.')
    } finally {
      if (seq === readSeq.current) setReading(false)
    }
  }

  useEffect(() => {
    if (initialFile) void readFile(initialFile)
    // Only the file the wizard was opened with; later files come through the drop zone.
  }, [initialFile])

  // The caller's epsilon can change while the wizard is open (the console's field); the estimate
  // follows it rather than keeping the value the wizard opened with (finding 3).
  useEffect(() => setEps(String(defaultEps)), [defaultEps])

  const colErrs = useMemo(() => columnErrors(draft), [draft])
  const domErrs = useMemo(() => validateDraft(draft), [draft])
  const source = domainSourceOf(draft, mode)

  // How far the stepper may go: each step needs the one before it complete.
  const okFile = preview !== null && draft.length > 0
  const okColumns = okFile && Object.keys(colErrs).length === 0
  const okDomain = okColumns && (mode === 'inferred' || Object.keys(domErrs).length === 0)
  const furthest = okDomain ? 3 : okColumns ? 2 : okFile ? 1 : 0
  const canUpload = okDomain && !reading && file !== null

  // The cost of the DP-estimated columns, from the API, debounced while the person types.
  const costBody = mode === 'declare' ? costSchema(draft) : null
  const costKey = costBody ? JSON.stringify(costBody) : ''
  const costRows =
    preview === null ? undefined : runRows ? Math.min(preview.rows, runRows) : preview.rows
  useEffect(() => {
    if (!costKey) {
      setCost({ status: 'none' })
      return
    }
    const target = Number(eps)
    if (!(target > 0)) {
      setCost({ status: 'error', message: t('upload.costEps') })
      return
    }
    let live = true
    setCost({ status: 'loading' })
    const timer = setTimeout(() => {
      api
        .domainCost({ schema: JSON.parse(costKey), target_eps: target, delta, rows: costRows })
        .then((c) => live && setCost({ status: 'ok', cost: c }))
        .catch((e: Error) => live && setCost({ status: 'error', message: e.message }))
    }, debounceMs)
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [costKey, eps, delta, costRows, debounceMs, t])

  // The checker's verdict on a sketch sheet carrying only the domain source. A DP sketch has no
  // domain charge on record (nothing ran), so the checker says "unverifiable" for it.
  useEffect(() => {
    if (step !== 3) return
    const ctrl = new AbortController()
    const sheet: Record<string, unknown> = { domain_source: source }
    if (source === 'dp-estimated') sheet.mechanism_events = []
    setChecker({ status: 'loading' })
    channelsReport(sheet, ctrl.signal)
      .then((r) =>
        setChecker({ status: 'ok', channels: r.channels.filter((c) => c.channel === 'C3') }),
      )
      .catch((e: Error) => {
        if (!ctrl.signal.aborted) setChecker({ status: 'error', message: e.message })
      })
    return () => ctrl.abort()
  }, [step, source])

  function go(i: number) {
    if (i < 0 || i > furthest) return
    setStep(i)
    setShowErrors(false)
    requestAnimationFrame(() => panel.current?.focus())
  }

  function next() {
    if (step + 1 > furthest) {
      setShowErrors(true)
      return
    }
    go(step + 1)
  }

  function edit(i: number, col: ColumnDraft) {
    setDraft((d) => d.map((c, j) => (j === i ? col : c)))
    setDone(null)
  }

  async function upload() {
    if (!file || !canUpload) return
    setUploading(true)
    setUploadError(null)
    try {
      const res = await api.upload(file, mode === 'inferred' ? undefined : toSchemaJson(draft))
      setDone(res)
      onUploaded(res)
    } catch (e) {
      setUploadError((e as Error).message || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const stepErrors = showErrors ? (step === 1 ? colErrs : step === 2 ? domErrs : null) : null
  const blocked = showErrors && step + 1 > furthest && step < 3

  return (
    <section
      aria-labelledby={`${prefix}-title`}
      className="rounded-2xl border border-line bg-paper-2/60 p-4 sm:p-5"
      data-testid="upload-wizard"
    >
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        {t('upload.title')}
      </p>
      <p id={`${prefix}-title`} className="sr-only">
        {t('upload.title')}
      </p>
      <p className="mt-1 font-sans text-xs leading-relaxed text-muted">{t('upload.blurb')}</p>

      <nav aria-label={t('upload.steps')} className="mt-4">
        <ol className="grid grid-cols-4 gap-1">
          {STEP_TERMS.map((key, i) => {
            const current = i === step
            const reachable = i <= furthest
            return (
              <li key={key} className="min-w-0">
                <button
                  type="button"
                  onClick={() => go(i)}
                  disabled={!reachable}
                  aria-current={current ? 'step' : undefined}
                  className={`flex w-full flex-col items-start gap-0.5 border-t-2 pt-1.5 text-left transition disabled:cursor-not-allowed ${
                    current
                      ? 'border-brass text-ink'
                      : reachable
                        ? 'border-line text-muted hover:border-muted hover:text-ink'
                        : 'border-line text-faint opacity-60'
                  }`}
                >
                  <span className="font-mono text-[10px]">{i + 1}</span>
                  <span className="truncate font-sans text-xs">{t(key)}</span>
                </button>
              </li>
            )
          })}
        </ol>
      </nav>

      <h3
        ref={panel}
        tabIndex={-1}
        className="mt-4 font-display text-xl outline-none"
        data-testid="upload-step-title"
      >
        {step + 1}. {t(STEP_TERMS[step])}
      </h3>
      <motion.div
        key={step}
        className="mt-3"
        initial={reduce ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.18 }}
      >
        {step === 0 && (
          <FileStep
            inputId={`${prefix}-file`}
            file={file}
            preview={preview}
            reading={reading}
            error={readError}
            onFile={(f) => void readFile(f)}
          />
        )}
        {step === 1 && (
          <ColumnsStep prefix={prefix} draft={draft} errors={stepErrors} onChange={edit} />
        )}
        {step === 2 && (
          <DomainStep
            prefix={prefix}
            draft={draft}
            mode={mode}
            onMode={(m) => {
              setMode(m)
              setDone(null)
            }}
            errors={stepErrors}
            onChange={edit}
            cost={<CostPanel prefix={prefix} eps={eps} onEps={setEps} state={cost} />}
          />
        )}
        {step === 3 && (
          <ReviewStep
            source={source}
            checker={checker}
            uploading={uploading}
            canUpload={canUpload}
            error={uploadError}
            done={done}
            onUpload={() => void upload()}
          />
        )}
      </motion.div>

      {blocked && (
        <p role="alert" className="mt-3 font-sans text-sm text-seal">
          {t('upload.fixFirst')}
        </p>
      )}

      <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          <button
            type="button"
            className="btn-ghost"
            onClick={() => go(step - 1)}
            disabled={step === 0}
          >
            {t('upload.back')}
          </button>
          {onCancel && (
            <button type="button" className="btn-ghost" onClick={onCancel}>
              {t('upload.cancel')}
            </button>
          )}
        </div>
        {step < 3 && (
          <button type="button" className="btn-brass" onClick={next} disabled={!okFile}>
            {t('upload.next')}
          </button>
        )}
      </div>
    </section>
  )
}
