import { useTerms } from '@/components/terms/PlainEnglish'
import type { CrcEvidence } from '@/pages/alice/api'

type Seeds = NonNullable<CrcEvidence['repro_seeds']>

const ARM_LABEL: Record<Seeds['arms'][number]['arm'], string> = {
  default: 'Default settings',
  public_range_fix: 'Given income’s public range',
}

/**
 * The SmartNoise reproduction repeated over several seeds: per arm and ε, the range of one-person
 * incomes released and how many runs released the largest income. It is outside the
 * preregistration and says so. Absent when the server has no seeds file.
 */
export function SeedRanges({ data }: { data: Seeds | null | undefined }) {
  const { phrase } = useTerms()
  if (!data) return null
  return (
    <section aria-labelledby="seed-ranges" className="mt-8">
      <h2 id="seed-ranges" className="font-display text-2xl leading-tight text-ink">
        The reproduction, over {data.seeds} seeds
      </h2>
      <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        Outside the preregistration: run afterwards
      </p>
      <p className="mt-2 max-w-3xl font-sans text-sm leading-relaxed text-muted">
        {data.library}, run on the archive’s public source table, once on its default settings and
        once given income’s public range, at each ε below. A seed does not fully determine a run,
        so these ranges, not any single run, are the figures to quote.
      </p>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {data.arms.map((a) => (
          <li
            key={`${a.arm}-${a.epsilon}`}
            data-testid="seed-arm"
            data-arm={a.arm}
            data-eps={a.epsilon}
            className="rounded-2xl border border-line bg-card p-4 shadow-e0"
          >
            <p className="font-sans text-sm font-semibold text-ink">
              {ARM_LABEL[a.arm]}{' '}
              <span className="font-mono font-normal text-muted">· ε {a.epsilon}</span>
            </p>
            <p className="mt-1 font-sans text-sm leading-relaxed text-ink" data-testid="seed-range">
              {phrase(
                'realReleases.seedRange',
                a.singletons_released_min,
                a.singletons_released_max,
                a.singletons,
                a.runs,
                a.max_released.k,
                a.max_released.n,
              )}
            </p>
          </li>
        ))}
      </ul>
      <p className="mt-2 font-mono text-[10px] text-faint">source: {data.source}</p>
    </section>
  )
}
