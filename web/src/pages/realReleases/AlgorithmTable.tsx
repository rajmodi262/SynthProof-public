import { useTerms } from '@/components/terms/PlainEnglish'
import type { CrcEvidence } from '@/pages/alice/api'

type Row = NonNullable<CrcEvidence['per_algorithm']>[number]
type KOfN = Row['row_count_exact']

const kn = (x: KOfN) => `${x.k} of ${x.n}`

/**
 * Every DP algorithm of the CRC archive, one row each, in the result file's order. The chance
 * control sits next to the rare-extreme count it calibrates. A table from `sm` up; below that the
 * same rows as stacked cards, so nothing scrolls sideways on a phone.
 */
export function AlgorithmTable({ rows }: { rows: Row[] }) {
  const { t } = useTerms()
  if (!rows.length) return null
  const cols = {
    library: t('realReleases.col.library'),
    algorithm: t('realReleases.col.algorithm'),
    releases: t('realReleases.col.releases'),
    rowCount: t('realReleases.col.rowCount'),
    rare: t('realReleases.col.rare'),
    chance: t('realReleases.chance'),
  }
  return (
    <section aria-labelledby="per-algorithm" className="mt-8">
      <h2 id="per-algorithm" className="font-display text-2xl leading-tight text-ink">
        Per algorithm
      </h2>
      <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.16em] text-verify">
        Preregistered (W14e)
      </p>
      <div className="mt-3 hidden overflow-x-auto rounded-2xl border border-line bg-card shadow-e0 sm:block">
        <table className="w-full min-w-[640px] border-collapse text-left font-sans text-sm">
          <caption className="px-4 pt-4 pb-2 text-left font-sans text-xs leading-relaxed text-muted">
            {t('realReleases.algorithmCaption')}
          </caption>
          <thead>
            <tr className="border-b border-line font-mono text-[11px] text-muted">
              <th scope="col" className="px-4 py-2 font-normal">
                {cols.library}
              </th>
              <th scope="col" className="px-4 py-2 font-normal">
                {cols.algorithm}
              </th>
              <th scope="col" className="px-4 py-2 text-right font-normal">
                {cols.releases}
              </th>
              <th scope="col" className="px-4 py-2 text-right font-normal">
                {cols.rowCount}
              </th>
              <th scope="col" className="px-4 py-2 text-right font-normal">
                {cols.rare}
              </th>
              <th scope="col" className="px-4 py-2 text-right font-normal">
                {cols.chance}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={`${r.library}/${r.algorithm}`}
                data-testid="algo-row"
                className="border-b border-line/60 last:border-0"
              >
                <td className="px-4 py-2 text-muted" data-cell="library">
                  {r.library}
                </td>
                <th scope="row" className="px-4 py-2 font-semibold text-ink" data-cell="algorithm">
                  {r.algorithm}
                </th>
                <td className="px-4 py-2 text-right font-mono" data-cell="releases">
                  {r.releases}
                </td>
                <td className="px-4 py-2 text-right font-mono" data-cell="row_count_exact">
                  {kn(r.row_count_exact)}
                </td>
                <td className="px-4 py-2 text-right font-mono" data-cell="rare_extreme">
                  {kn(r.rare_extreme)}
                </td>
                <td className="px-4 py-2 text-right font-mono text-muted" data-cell="chance_rare">
                  {kn(r.chance_rare)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="mt-3 sm:hidden">
        <p className="font-sans text-xs leading-relaxed text-muted">
          {t('realReleases.algorithmCaption')}
        </p>
        <ul className="mt-3 flex flex-col gap-3">
          {rows.map((r) => (
            <li
              key={`${r.library}/${r.algorithm}`}
              data-testid="algo-card"
              className="rounded-2xl border border-line bg-card p-4 shadow-e0"
            >
              <p className="font-sans text-sm font-semibold text-ink">
                {r.algorithm} <span className="font-normal text-muted">· {r.library}</span>
              </p>
              <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 font-sans text-xs">
                <dt className="text-muted">{cols.releases}</dt>
                <dd className="text-right font-mono text-ink">{r.releases}</dd>
                <dt className="text-muted">{cols.rowCount}</dt>
                <dd className="text-right font-mono text-ink">{kn(r.row_count_exact)}</dd>
                <dt className="text-muted">{cols.rare}</dt>
                <dd className="text-right font-mono text-ink">{kn(r.rare_extreme)}</dd>
                <dt className="text-muted">{cols.chance}</dt>
                <dd className="text-right font-mono text-ink">{kn(r.chance_rare)}</dd>
              </dl>
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-2 font-sans text-xs leading-relaxed text-muted">
        {t('realReleases.zeroNote')}
      </p>
    </section>
  )
}
