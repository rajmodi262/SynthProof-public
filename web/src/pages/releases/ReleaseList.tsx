/** The caller's own releases, newest first. Pick exactly two to compare them. */
import { useState } from 'react'

import { useTerms } from '@/components/terms/PlainEnglish'
import { DomainSourceTag } from '@/pages/build/upload/DomainSourceTag'
import { compareHref, releaseHref } from '@/lib/hashPath'

import { num, when } from './format'
import type { ReleaseList as List, ReleaseSummary } from './releasesApi'

export function MemoryTag() {
  const { t } = useTerms()
  return (
    <span
      data-testid="memory-tag"
      title={t('releases.memoryTagTitle')}
      className="inline-flex items-center rounded-full border border-brass/40 bg-brass/10 px-2 py-0.5 font-mono text-[10px] text-brass"
    >
      {t('releases.memoryTag')}
    </span>
  )
}

export function VerdictCounts({ s }: { s: ReleaseSummary }) {
  const { phrase } = useTerms()
  const v = s.verdicts
  return (
    <span className="font-mono text-[11px] text-muted">
      {phrase('releases.verdictCounts', v.leak, v.unverifiable, v.outside, v.inside, v.withheld)}
    </span>
  )
}

function Row({
  s,
  checked,
  onToggle,
}: {
  s: ReleaseSummary
  checked: boolean
  onToggle: () => void
}) {
  const { t, phrase } = useTerms()
  const box = `select-${s.release_id}`
  return (
    <li
      data-testid="release-row"
      data-release-id={s.release_id}
      className="rounded-xl border border-line bg-card p-4 shadow-e0"
    >
      <div className="flex flex-wrap items-start gap-3">
        <input
          id={box}
          type="checkbox"
          checked={checked}
          onChange={onToggle}
          className="mt-1 h-4 w-4 shrink-0 accent-brass"
        />
        <label htmlFor={box} className="min-w-0 flex-1 cursor-pointer">
          <span className="sr-only">
            {phrase('releases.selectLabel', s.mechanism, s.dataset_name, when(s.created_at))}
          </span>
          <span aria-hidden="true" className="block break-words font-sans text-sm font-semibold text-ink">
            {s.dataset_name} · {s.mechanism}
          </span>
          <span aria-hidden="true" className="block font-mono text-[11px] text-faint">
            {when(s.created_at)}
          </span>
        </label>
        <a
          href={releaseHref(s.release_id)}
          className="shrink-0 rounded-md border border-line px-2 py-1 font-mono text-xs text-ink hover:border-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          aria-label={`${t('releases.open')}: ${s.dataset_name} · ${s.mechanism} · ${when(s.created_at)}`}
        >
          {t('releases.open')} →
        </a>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-[11px] sm:grid-cols-4">
        <div>
          <dt className="text-faint">{t('releases.col.proved')}</dt>
          <dd className="text-ink" data-cell="proved">
            {num(s.total_proved_eps)}
          </dd>
        </div>
        <div>
          <dt className="text-faint">{t('releases.col.charged')}</dt>
          <dd className="text-ink" data-cell="charged">
            {num(s.eps_charged)}
          </dd>
        </div>
        <div>
          <dt className="text-faint">{t('releases.col.rows')}</dt>
          <dd className="text-ink">{s.num_rows}</dd>
        </div>
        <div>
          <dt className="text-faint">{t('releases.col.domain')}</dt>
          <dd>
            <DomainSourceTag source={s.domain_source} />
          </dd>
        </div>
      </dl>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <VerdictCounts s={s} />
        {s.persisted === 'memory' && <MemoryTag />}
      </div>
    </li>
  )
}

export function ReleaseList({ list }: { list: List }) {
  const { t } = useTerms()
  const [selected, setSelected] = useState<string[]>([])
  const releases = [...list.releases].sort((a, b) => b.created_at.localeCompare(a.created_at))
  const toggle = (id: string) =>
    setSelected((cur) => (cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id]))
  const ready = selected.length === 2

  return (
    <section aria-labelledby="releases-list-heading" className="mt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2
          id="releases-list-heading"
          tabIndex={-1}
          data-view-heading
          className="font-display text-2xl focus:outline-none"
        >
          {t('releases.listTitle')}
        </h2>
        {releases.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <p id="compare-hint" className="font-sans text-xs text-muted">
              {t('releases.compareHint')}
            </p>
            <button
              type="button"
              disabled={!ready}
              aria-describedby="compare-hint"
              onClick={() => {
                if (ready) window.location.hash = compareHref(selected[0], selected[1])
              }}
              className="rounded-lg bg-ink px-3 py-1.5 font-sans text-sm font-semibold text-paper transition hover:bg-ink/85 focus:outline-none focus-visible:ring-2 focus-visible:ring-brass disabled:cursor-not-allowed disabled:opacity-50"
            >
              {t('releases.compare')}
            </button>
          </div>
        )}
      </div>

      {releases.length === 0 ? (
        <p
          data-testid="releases-empty"
          className="mt-4 rounded-xl border border-line bg-card p-4 font-sans text-sm text-ink"
        >
          {t('releases.empty')}
        </p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {releases.map((s) => (
            <Row
              key={s.release_id}
              s={s}
              checked={selected.includes(s.release_id)}
              onToggle={() => toggle(s.release_id)}
            />
          ))}
        </ul>
      )}
      <p data-testid="releases-note" className="mt-4 font-sans text-xs leading-relaxed text-muted">
        {list.note}
      </p>
    </section>
  )
}
