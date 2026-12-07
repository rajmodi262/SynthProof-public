/** One stored release, reopened: its headline figures, channels, first rows and downloads. */
import { forwardRef, useState } from 'react'

import { ChannelsPanel } from '@/components/ChannelsPanel'
import { KpiCard } from '@/components/KpiCard'
import { useTerms } from '@/components/terms/PlainEnglish'
import type { TermKey } from '@/components/terms/terms'
import { DomainSourceTag } from '@/pages/build/upload/DomainSourceTag'
import type { Channel } from '@/types'

import { num, when } from './format'
import { MemoryTag, VerdictCounts } from './ReleaseList'
import { DOWNLOAD_KINDS, releasesApi, type DownloadKind, type ReleaseRecord } from './releasesApi'

function Downloads({ id }: { id: string }) {
  const { t } = useTerms()
  const [failed, setFailed] = useState(false)
  const download = async (kind: DownloadKind) => {
    setFailed(false)
    try {
      await releasesApi.download(id, kind)
    } catch {
      setFailed(true)
    }
  }
  return (
    <section aria-labelledby="downloads-heading" className="rounded-xl border border-line bg-card p-4 shadow-e0">
      <h3 id="downloads-heading" className="font-sans text-sm font-semibold text-ink">
        {t('releases.downloads')}
      </h3>
      <div className="mt-3 flex flex-wrap gap-2">
        {DOWNLOAD_KINDS.map((kind) => (
          <button
            key={kind}
            type="button"
            data-kind={kind}
            onClick={() => download(kind)}
            className="rounded-lg border border-line bg-paper px-3 py-1.5 font-mono text-xs text-ink transition hover:border-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          >
            {t(`releases.download.${kind}` as TermKey)}
          </button>
        ))}
      </div>
      <p className="mt-2 font-sans text-xs leading-relaxed text-muted">{t('releases.downloadNote')}</p>
      {failed && (
        <p role="alert" className="mt-2 font-sans text-xs text-seal">
          {t('releases.downloadFailed')}
        </p>
      )}
    </section>
  )
}

function Preview({ record }: { record: ReleaseRecord }) {
  const { t, phrase } = useTerms()
  const { columns, rows } = record.preview
  return (
    <section aria-labelledby="preview-heading" className="rounded-xl border border-line bg-card p-4 shadow-e0">
      <h3 id="preview-heading" className="font-sans text-sm font-semibold text-ink">
        {t('releases.previewTitle')}
      </h3>
      <div className="mt-3 max-h-96 overflow-auto rounded-lg border border-line" tabIndex={0} role="region" aria-labelledby="preview-heading">
        <table className="w-full border-collapse font-mono text-[11px]" data-testid="preview-table">
          <caption className="p-2 text-left font-sans text-xs text-muted">
            {phrase('releases.previewCaption', rows.length, record.summary.num_rows)}
          </caption>
          <thead className="sticky top-0 bg-paper-2">
            <tr>
              {columns.map((c) => (
                <th key={c} scope="col" className="whitespace-nowrap px-2 py-1 text-left font-semibold text-ink">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i} className="border-t border-line">
                {r.map((cell, j) => (
                  <td key={j} className="whitespace-nowrap px-2 py-0.5 text-muted">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

type Kpi = 'proved' | 'charged' | 'audited' | 'ceiling'

export const ReleaseView = forwardRef<HTMLHeadingElement, { record: ReleaseRecord }>(
  function ReleaseView({ record }, heading) {
    const { t } = useTerms()
    const s = record.summary
    const [open, setOpen] = useState<Kpi | null>(null)
    const kpis: { id: Kpi; value: number | null; source: string }[] = [
      { id: 'proved', value: s.total_proved_eps, source: 'sheet.total_proved_eps' },
      { id: 'charged', value: s.eps_charged, source: 'ledger entry eps_spent' },
      { id: 'audited', value: s.total_audited_eps, source: 'sheet.total_audited_eps' },
      { id: 'ceiling', value: s.audit_ceiling, source: 'sheet.audit_ceiling' },
    ]
    return (
      <section aria-labelledby="release-heading" className="mt-8 flex flex-col gap-5">
        <div>
          <a href="#/releases" className="font-mono text-xs text-faint hover:text-brass">
            {t('releases.back')}
          </a>
          <h2
            id="release-heading"
            ref={heading}
            tabIndex={-1}
            data-view-heading
            className="mt-2 break-words font-display text-2xl focus:outline-none sm:text-3xl"
          >
            {s.dataset_name} · {s.mechanism}
          </h2>
          <div className="mt-2 flex flex-wrap items-center gap-2 font-mono text-[11px] text-faint">
            <span>{when(s.created_at)}</span>
            <DomainSourceTag source={s.domain_source} />
            {s.persisted === 'memory' && <MemoryTag />}
          </div>
          <div className="mt-1">
            <VerdictCounts s={s} />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {kpis.map((k) => (
            <KpiCard
              key={k.id}
              id={`release-${k.id}`}
              keyLabel={t(`releases.kpi.${k.id}` as TermKey)}
              value={k.value === null ? null : num(k.value)}
              laymanLabel={t(`releases.kpi.${k.id}Label` as TermKey)}
              source={k.source}
              isOpen={open === k.id}
              popup={false}
              onClick={() => setOpen(open === k.id ? null : k.id)}
            />
          ))}
        </div>
        {open && (
          <p role="note" className="rounded-lg border border-line bg-card p-3 font-sans text-xs text-muted">
            {t('releases.kpi.source')}{' '}
            <code className="font-mono text-[11px] text-ink">
              {kpis.find((k) => k.id === open)?.source}
            </code>
          </p>
        )}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <ChannelsPanel channels={record.channels as Channel[]} provedEps={s.total_proved_eps} />
          <Downloads id={s.release_id} />
        </div>
        <Preview record={record} />
      </section>
    )
  },
)
