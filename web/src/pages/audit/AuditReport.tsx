/**
 * The external audit's report, channel by channel (tracker E05, U03). Every sentence is built from
 * the server's response: counts, booleans, shares and the visitor's own column names. The server
 * never sends a value from the source table, so none can appear here. `rare_threshold` is the
 * server's own RARE constant, interpolated rather than typed.
 *
 * Wording rules (the project's standing ones): nothing is called safe, and a check that found
 * nothing is "not detected", never "no leak".
 */
import { forwardRef, type ReactNode } from 'react'

import { ChannelsPanel } from '@/components/ChannelsPanel'
import { useTerms } from '@/components/terms/PlainEnglish'
import type { TermKey } from '@/components/terms/terms'
import type { ExternalAuditReport, ExternalSheet, ExternalSourceChecks } from '@/types'

type Finding = ExternalSheet['findings'][number]

const SEVERITY: Record<Finding['severity'], { tone: string; plain: TermKey }> = {
  leak: { tone: 'text-seal', plain: 'channels.verdict.leak' },
  unverifiable: { tone: 'text-brass', plain: 'channels.verdict.unverifiable' },
  note: { tone: 'text-muted', plain: 'audit.severity.note' },
}

function topic(code: string): TermKey {
  return (/^RB(\d|1[0-5])$/.test(code) ? `audit.rb.${code}` : 'audit.rb.other') as TermKey
}

/**
 * Every release-boundary finding the server returned (F3 review). The channel rows map only
 * RB1, RB2, RB4, RB5 and RB6, so a finding such as an unkeyed fingerprint (RB3) or a contribution
 * bound (RB7), or anything the Croissant layer adds, would otherwise not appear on the page.
 * A Croissant record's findings are never counted as in a channel row: the rows are built from
 * the sheet inside it, not from the record.
 */
function FindingsPart({ sheet }: { sheet: ExternalSheet }) {
  const { plain, t, phrase } = useTerms()
  const checks = new Set(sheet.channels.map((c) => c.check))
  const inChannel = (f: Finding) => sheet.kind !== 'croissant' && checks.has(f.code)
  const findings = sheet.findings
  if (findings.length === 0)
    return (
      <p className="text-muted" data-testid="findings-summary">
        {t('audit.findings.none')}
      </p>
    )
  const count = (s: Finding['severity']) => findings.filter((f) => f.severity === s).length
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <h4 className="font-sans text-sm font-semibold text-ink">{t('audit.findings.title')}</h4>
      <p data-testid="findings-summary">
        {phrase(
          'audit.findingsSummary',
          findings.length,
          count('leak'),
          count('unverifiable'),
          count('note'),
          findings.filter((f) => !inChannel(f)).length,
        )}
      </p>
      <ul aria-label={t('audit.findings.list')} className="flex flex-col gap-2 pl-5">
        {findings.map((f, i) => (
          <li
            key={`${f.code}-${f.field}-${i}`}
            data-testid="boundary-finding"
            data-code={f.code}
            data-severity={f.severity}
            data-in-channel={inChannel(f)}
            className="list-disc break-words"
          >
            <span className={`font-semibold ${SEVERITY[f.severity].tone}`}>
              {plain
                ? `${t(SEVERITY[f.severity].plain)} · ${t(topic(f.code))}`
                : `${f.severity} · ${f.code} · ${f.field}`}
            </span>
            {!plain && <span className="text-muted"> ({t(topic(f.code))})</span>}
            <span className="block text-ink">
              {plain ? `${t('audit.findings.details')}: ` : ''}
              {f.finding}
            </span>
            {!plain && (
              <span className="block text-muted">
                {t('audit.findings.consequence')}: {f.consequence}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

const pct = (x: number) => `${(Math.round(x * 1000) / 10).toString()}%`

function Subsection({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section
      aria-labelledby={id}
      className="min-w-0 rounded-2xl border border-line bg-card p-4 shadow-e0 sm:p-5"
    >
      <h3 id={id} className="font-display text-2xl leading-tight text-ink">
        {title}
      </h3>
      <div className="mt-3 flex flex-col gap-3 font-sans text-sm leading-relaxed text-ink">
        {children}
      </div>
    </section>
  )
}

function SheetPart({ sheet }: { sheet: ExternalSheet | null }) {
  const { t, phrase } = useTerms()
  if (sheet === null) return <p className="text-muted">{t('audit.sheet.absent')}</p>
  if (!sheet.recognised)
    return (
      <p className="text-muted" data-testid="sheet-not-recognised">
        {t('audit.sheet.notRecognised')}
      </p>
    )
  const signature = `audit.sig.${sheet.signature}` as TermKey
  return (
    <>
      <p
        data-testid="sheet-signature"
        className={sheet.signature === 'valid-embedded-key' ? 'text-ink' : 'text-seal'}
      >
        {t(signature)}
      </p>
      {sheet.declared_rows !== null && sheet.rows_match_release !== null && (
        <p>{phrase('audit.sheetRows', sheet.declared_rows, sheet.rows_match_release)}</p>
      )}
      {/* `declared`: the epsilon is what the uploaded file says, signed or not. */}
      <ChannelsPanel channels={sheet.channels} provedEps={sheet.proved_eps} declared />
      <FindingsPart sheet={sheet} />
    </>
  )
}

function SourcePart({ source }: { source: ExternalSourceChecks | null }) {
  const { t, phrase } = useTerms()
  if (source === null) return <p className="text-muted">{t('audit.source.absent')}</p>
  return (
    <>
      <p data-testid="row-count" className={source.row_count_exact ? 'text-seal' : 'text-ink'}>
        {phrase('audit.rowCount', source.row_count_exact, source.source_rows, source.release_rows)}
      </p>
      <p className="text-muted">
        {phrase(
          'audit.columns',
          source.common_columns.length,
          source.release_only_columns.length,
          source.source_only_columns_count,
        )}
      </p>
      <p data-testid="extremes-summary">
        {phrase(
          'audit.extremes',
          source.extremes_checked,
          source.extremes_reproduced.length,
          source.rare_extremes_reproduced,
          source.rare_threshold,
        )}
      </p>
      {source.extremes_reproduced.length > 0 && (
        <ul aria-label={t('audit.extremes.list')} className="flex flex-col gap-1 pl-5">
          {source.extremes_reproduced.map((e) => (
            <li
              key={`${e.column}-${e.side}`}
              data-testid="extreme"
              data-rare={e.rare}
              className={`list-disc break-words ${e.rare ? 'text-seal' : 'text-muted'}`}
            >
              {phrase('audit.extreme', e.column, e.side, e.rare, source.rare_threshold)}
            </li>
          ))}
        </ul>
      )}
      {source.value_sets.length > 0 && (
        <ul aria-label={t('audit.valueSets.list')} className="flex flex-col gap-1 pl-5">
          {source.value_sets.map((v) => (
            <li
              key={v.column}
              data-testid="value-set"
              className={`list-disc break-words ${
                v.copies_private_value_set || v.private_singletons_released > 0
                  ? 'text-seal'
                  : 'text-muted'
              }`}
            >
              {phrase(
                'audit.valueSet',
                v.column,
                v.distinct_released,
                pct(v.share_in_private_set),
                v.private_singletons_released,
                v.private_singletons,
                v.copies_private_value_set,
                v.informative,
              )}
            </li>
          ))}
        </ul>
      )}
      <p
        data-testid="records"
        className={`break-words ${source.records.copies_records ? 'text-seal' : 'text-muted'}`}
      >
        {phrase(
          'audit.records',
          source.records.informative,
          source.records.copies_records,
          source.records.columns_compared,
          pct(source.records.release_match_share),
          source.records.unique_source_rows_reproduced,
          source.records.unique_source_rows,
          pct(source.records.unique_reproduced_share),
        )}
      </p>
    </>
  )
}

function LimitsPart({ report }: { report: ExternalAuditReport }) {
  const { plain, t } = useTerms()
  const s = report.source
  return (
    <>
      {s === null ? (
        <p>{t('audit.limits.noSource')}</p>
      ) : (
        <>
          <p data-testid="chance-note">
            {plain ? t('audit.limits.chance') : s.chance_control_note}
          </p>
          <p data-testid="range-note">{plain ? t('audit.limits.range') : s.public_range_note}</p>
        </>
      )}
      <p>{t('audit.zeroNote')}</p>
      {!plain && (
        <ul className="flex flex-col gap-1 pl-5 text-muted">
          {report.notes.map((n) => (
            <li key={n} className="list-disc">
              {n}
            </li>
          ))}
        </ul>
      )}
    </>
  )
}

export const AuditReport = forwardRef<HTMLHeadingElement, { report: ExternalAuditReport }>(
  function AuditReport({ report }, heading) {
    const { t, phrase } = useTerms()
    return (
      <section
        aria-labelledby="audit-results"
        className="mt-10 flex min-w-0 flex-col gap-4"
        data-testid="audit-report"
      >
        <h2
          id="audit-results"
          ref={heading}
          tabIndex={-1}
          className="font-display text-3xl leading-tight text-ink focus:outline-none"
        >
          {t('audit.results')}
        </h2>
        <p className="font-sans text-sm text-muted">
          {phrase('audit.shape', report.release.rows, report.release.columns.length)}
        </p>
        <Subsection id="audit-sheet" title={t('audit.sheet.title')}>
          <SheetPart sheet={report.sheet} />
        </Subsection>
        <Subsection id="audit-source" title={t('audit.source.title')}>
          <SourcePart source={report.source} />
        </Subsection>
        <Subsection id="audit-limits" title={t('audit.limits.title')}>
          <LimitsPart report={report} />
        </Subsection>
      </section>
    )
  },
)
