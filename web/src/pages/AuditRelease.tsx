/**
 * Door 4, "Audit a release" (tracker E05, U03): a visitor brings a synthetic release someone else
 * made, its data sheet and, if they hold it, the source table, and gets the channel checks from
 * the W14e audit of real releases. The files go to POST /api/audit/external, which reads them in
 * memory and keeps nothing; this page keeps the report in component state only.
 */
import { useEffect, useRef, useState, type FormEvent } from 'react'

import { DoorNav } from '@/components/DoorNav'
import {
  PlainEnglishProvider,
  PlainEnglishToggle,
  useTerms,
} from '@/components/terms/PlainEnglish'
import { AuditReport } from '@/pages/audit/AuditReport'
import { auditRelease } from '@/pages/audit/auditApi'
import { FileDrop } from '@/pages/audit/FileDrop'
import type { ExternalAuditReport } from '@/types'

type Status =
  | { state: 'idle' }
  | { state: 'running' }
  | { state: 'done'; report: ExternalAuditReport }
  | { state: 'failed'; message: string }

function Body() {
  const { t } = useTerms()
  const [release, setRelease] = useState<File | null>(null)
  const [sheet, setSheet] = useState<File | null>(null)
  const [source, setSource] = useState<File | null>(null)
  const [status, setStatus] = useState<Status>({ state: 'idle' })
  const heading = useRef<HTMLHeadingElement>(null)
  const running = status.state === 'running'

  // A report (or an error) describes the files it was made from: once the visitor changes or
  // removes one, it no longer does, so it comes down until the form is submitted again.
  const picked = (set: (f: File | null) => void) => (f: File | null) => {
    set(f)
    setStatus({ state: 'idle' })
  }

  // Move focus to the report's heading when it arrives, so a screen reader reads it next.
  useEffect(() => {
    if (status.state === 'done') heading.current?.focus()
  }, [status])

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!release || running) return
    setStatus({ state: 'running' })
    try {
      const report = await auditRelease({ release, sheet, source })
      setStatus({ state: 'done', report })
    } catch (err) {
      setStatus({ state: 'failed', message: err instanceof Error ? err.message : String(err) })
    }
  }

  return (
    <main className="min-h-screen overflow-x-hidden bg-paper text-ink">
      <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-12">
        <DoorNav label="Doors" />
        <div className="mt-8 flex items-center justify-between gap-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
            Door 4 · bring your own
          </p>
          <PlainEnglishToggle />
        </div>
        <h1 className="mt-2 font-display text-4xl leading-tight sm:text-5xl">Audit a release</h1>
        <p className="mt-3 max-w-3xl font-sans text-base leading-relaxed text-muted">
          {t('audit.intro')}
        </p>

        <form onSubmit={submit} aria-busy={running} className="mt-8 flex flex-col gap-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <FileDrop
              label={t('audit.field.release')}
              hint={t('audit.field.releaseHint')}
              accept=".csv,.txt,text/csv"
              file={release}
              onChange={picked(setRelease)}
              disabled={running}
            />
            <FileDrop
              label={t('audit.field.sheet')}
              hint={t('audit.field.sheetHint')}
              accept=".json,application/json"
              file={sheet}
              onChange={picked(setSheet)}
              disabled={running}
            />
            <FileDrop
              label={t('audit.field.source')}
              hint={t('audit.field.sourceHint')}
              accept=".csv,.txt,text/csv"
              file={source}
              onChange={picked(setSource)}
              disabled={running}
            />
          </div>
          <p className="font-sans text-xs text-muted">{t('audit.memoryNote')}</p>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={!release || running}
              className="rounded-lg bg-ink px-4 py-2 font-sans text-sm font-semibold text-paper transition hover:bg-ink/85 focus:outline-none focus-visible:ring-2 focus-visible:ring-brass disabled:cursor-not-allowed disabled:opacity-50"
            >
              {t('audit.submit')}
            </button>
            {running && (
              <p role="status" className="font-mono text-xs text-muted">
                {t('audit.busy')}
              </p>
            )}
          </div>
          {status.state === 'failed' && (
            <p
              role="alert"
              className="rounded-xl border border-seal/50 bg-card p-4 font-sans text-sm text-seal"
            >
              {status.message}
            </p>
          )}
        </form>

        {status.state === 'done' && <AuditReport ref={heading} report={status.report} />}

        <footer className="mt-16 border-t border-line pt-6">
          <DoorNav label="Doors (end of page)" />
        </footer>
      </div>
    </main>
  )
}

export function AuditRelease() {
  return (
    <PlainEnglishProvider>
      <Body />
    </PlainEnglishProvider>
  )
}
