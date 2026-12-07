/** Two stored releases side by side. Compared in the browser, from their stored summaries,
 * sheets and channels: nothing new is asked of the server. */
import { forwardRef } from 'react'

import { useTerms } from '@/components/terms/PlainEnglish'
import type { TermKey } from '@/components/terms/terms'
import { releaseHref } from '@/lib/hashPath'

import { num, small, when } from './format'
import { MemoryTag } from './ReleaseList'
import type { ReleaseRecord, ReleaseSummary } from './releasesApi'

interface Row {
  key: string
  label: string
  a: string
  b: string
  differs: boolean
}

type Field = { key: string; term: TermKey; get: (s: ReleaseSummary) => unknown; show: (s: ReleaseSummary) => string }

const FIELDS: Field[] = [
  { key: 'dataset', term: 'releases.col.dataset', get: (s) => s.dataset_name, show: (s) => s.dataset_name },
  { key: 'mechanism', term: 'releases.col.mechanism', get: (s) => s.mechanism, show: (s) => s.mechanism },
  { key: 'rows', term: 'releases.col.rows', get: (s) => s.num_rows, show: (s) => String(s.num_rows) },
  { key: 'target', term: 'releases.col.target', get: (s) => s.target_eps, show: (s) => num(s.target_eps) },
  { key: 'proved', term: 'releases.col.proved', get: (s) => s.total_proved_eps, show: (s) => num(s.total_proved_eps) },
  { key: 'charged', term: 'releases.col.charged', get: (s) => s.eps_charged, show: (s) => num(s.eps_charged) },
  { key: 'audited', term: 'releases.col.audited', get: (s) => s.total_audited_eps, show: (s) => num(s.total_audited_eps) },
  { key: 'ceiling', term: 'releases.col.ceiling', get: (s) => s.audit_ceiling, show: (s) => num(s.audit_ceiling) },
  { key: 'delta', term: 'releases.col.delta', get: (s) => s.delta, show: (s) => small(s.delta) },
  { key: 'domain', term: 'releases.col.domain', get: (s) => s.domain_source, show: (s) => s.domain_source },
  { key: 'tstr', term: 'releases.col.tstr', get: (s) => s.evaluation.tstr_f1, show: (s) => num(s.evaluation.tstr_f1) },
  { key: 'trtr', term: 'releases.col.trtr', get: (s) => s.evaluation.trtr_f1, show: (s) => num(s.evaluation.trtr_f1) },
  { key: 'mia', term: 'releases.col.mia', get: (s) => s.evaluation.mia_auc, show: (s) => num(s.evaluation.mia_auc) },
  {
    key: 'corr',
    term: 'releases.col.corr',
    get: (s) => s.evaluation.correlation_error,
    show: (s) => num(s.evaluation.correlation_error),
  },
  { key: 'created', term: 'releases.col.created', get: (s) => s.created_at, show: (s) => when(s.created_at) },
]

function rows(a: ReleaseRecord, b: ReleaseRecord, label: (k: TermKey) => string): Row[] {
  const out: Row[] = FIELDS.map((f) => ({
    key: f.key,
    label: label(f.term),
    a: f.show(a.summary),
    b: f.show(b.summary),
    differs: JSON.stringify(f.get(a.summary)) !== JSON.stringify(f.get(b.summary)),
  }))
  // One row per channel either release publishes, by verdict.
  const names = new Map<string, string>()
  for (const c of [...a.channels, ...b.channels]) if (!names.has(c.channel)) names.set(c.channel, c.name)
  for (const [channel, name] of names) {
    const va = a.channels.find((c) => c.channel === channel)?.verdict ?? '—'
    const vb = b.channels.find((c) => c.channel === channel)?.verdict ?? '—'
    out.push({ key: `channel-${channel}`, label: `${channel} ${name}`, a: va, b: vb, differs: va !== vb })
  }
  return out
}

function Head({ r, which }: { r: ReleaseRecord; which: string }) {
  const { t } = useTerms()
  const s = r.summary
  return (
    <div className="min-w-0 rounded-xl border border-line bg-card p-4 shadow-e0" data-testid={`compare-${which}`}>
      <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">{which}</p>
      <p className="mt-1 break-words font-sans text-sm font-semibold text-ink">
        {s.dataset_name} · {s.mechanism}
      </p>
      <p className="font-mono text-[11px] text-faint">{when(s.created_at)}</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <a
          href={releaseHref(s.release_id)}
          className="rounded-md border border-line px-2 py-1 font-mono text-xs text-ink hover:border-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
        >
          {t('releases.open')} {which} →
        </a>
        {s.persisted === 'memory' && <MemoryTag />}
      </div>
    </div>
  )
}

export const ReleaseCompare = forwardRef<HTMLHeadingElement, { a: ReleaseRecord; b: ReleaseRecord }>(
  function ReleaseCompare({ a, b }, heading) {
    const { t } = useTerms()
    const table = rows(a, b, t)
    return (
      <section aria-labelledby="compare-heading" className="mt-8 flex flex-col gap-5">
        <div>
          <a href="#/releases" className="font-mono text-xs text-faint hover:text-brass">
            {t('releases.back')}
          </a>
          <h2
            id="compare-heading"
            ref={heading}
            tabIndex={-1}
            data-view-heading
            className="mt-2 font-display text-2xl focus:outline-none sm:text-3xl"
          >
            {t('releases.compareTitle')}
          </h2>
        </div>
        {/* Two columns on a wide screen, stacked on a phone. */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Head r={a} which="A" />
          <Head r={b} which="B" />
        </div>
        <table className="w-full table-fixed border-collapse font-mono text-[11px]" data-testid="compare-table">
          <caption className="pb-2 text-left font-sans text-xs text-muted">{t('releases.compareCaption')}</caption>
          <thead>
            <tr className="border-b border-line">
              <th scope="col" className="w-2/5 px-2 py-1 text-left font-semibold text-faint">
                {t('releases.col.field')}
              </th>
              <th scope="col" className="px-2 py-1 text-left font-semibold text-ink">
                A
              </th>
              <th scope="col" className="px-2 py-1 text-left font-semibold text-ink">
                B
              </th>
            </tr>
          </thead>
          <tbody>
            {table.map((r) => {
              const note = r.differs ? `differs-${r.key}` : undefined
              return (
                <tr
                  key={r.key}
                  data-testid="compare-row"
                  data-row={r.key}
                  data-differs={r.differs ? 'true' : 'false'}
                  className={`border-b border-line ${r.differs ? 'bg-brass/5' : ''}`}
                >
                  <th scope="row" className="break-words px-2 py-1 text-left align-top font-normal text-muted">
                    {r.label}
                    {r.differs && (
                      <span
                        id={note}
                        title={t('releases.differsNote')}
                        className="ml-1.5 inline-block rounded-full border border-brass/40 px-1.5 font-mono text-[10px] text-brass"
                      >
                        {t('releases.differs')}
                      </span>
                    )}
                  </th>
                  <td aria-describedby={note} className="break-words px-2 py-1 align-top text-ink">
                    {r.a}
                  </td>
                  <td aria-describedby={note} className="break-words px-2 py-1 align-top text-ink">
                    {r.b}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </section>
    )
  },
)
