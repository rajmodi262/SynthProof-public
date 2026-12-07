import type { CrcEvidence } from '@/pages/alice/api'

type Membership = NonNullable<CrcEvidence['membership_test']>

const ARM_LABEL: Record<Membership['arms'][number]['arm'], string> = {
  default: 'Default settings',
  public_range_fix: 'Given income’s public range',
}

/**
 * W14f: a membership test against the library's default path. For each arm, how often a
 * one-person income appears in the release when that person's row is in the table and when it
 * is not, and the ε lower bound those counts support beside the largest bound this run count
 * could report. Every figure is read from the API; absent when the server has no result file.
 */
export function MembershipTest({ data }: { data: Membership | null | undefined }) {
  if (!data) return null
  return (
    <section aria-labelledby="membership-test" className="mt-8">
      <h2 id="membership-test" className="font-display text-2xl leading-tight text-ink">
        Can the release tell whether one person was in the data?
      </h2>
      <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        Preregistered membership test
      </p>
      <p className="mt-2 max-w-3xl font-sans text-sm leading-relaxed text-muted">
        {data.library} on a public table of {data.rows.toLocaleString()} rows. For {data.targets}{' '}
        people whose income nobody else holds, the release was made many times with that person’s
        row and many times without it. The question each time: does that person’s exact income
        appear in the release?
      </p>
      <ul className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {data.arms.map((a) => (
          <li
            key={`${a.arm}-${a.stated_epsilon}`}
            data-testid="membership-arm"
            data-arm={a.arm}
            data-eps={a.stated_epsilon}
            className="rounded-2xl border border-line bg-card p-4 shadow-e0"
          >
            <p className="font-sans text-sm font-semibold text-ink">
              {ARM_LABEL[a.arm]}{' '}
              <span className="font-mono font-normal text-muted">
                · stated ε {a.stated_epsilon}
              </span>
            </p>
            <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 font-sans text-sm text-ink">
              <dt className="text-muted">Income appears, person in the data</dt>
              <dd className="font-mono tabular-nums" data-testid="appears-in">
                {a.appears_in.k} of {a.appears_in.n}
              </dd>
              <dt className="text-muted">Income appears, person removed</dt>
              <dd className="font-mono tabular-nums" data-testid="appears-out">
                {a.appears_out.k} of {a.appears_out.n}
              </dd>
              <dt className="text-muted">Measured ε, lower bound</dt>
              <dd className="font-mono tabular-nums" data-testid="eps-bound">
                {a.eps_lower_bound.toFixed(2)}
              </dd>
              <dt className="text-muted">Largest bound this many runs can show</dt>
              <dd className="font-mono tabular-nums">{a.eps_ceiling.toFixed(2)}</dd>
            </dl>
            {a.delta_needed != null && (
              <p className="mt-2 font-sans text-xs leading-relaxed text-muted" data-testid="delta">
                Without the person the income never appeared and was not in the fitted category
                list at all, so no finite ε describes this unless δ is at least{' '}
                {a.delta_needed.toFixed(2)}.
              </p>
            )}
            {a.arm === 'public_range_fix' && a.appears_in.k === 0 && (
              <p className="mt-2 font-sans text-xs leading-relaxed text-muted">
                Not detected by this test. That is not a proof of privacy.
              </p>
            )}
          </li>
        ))}
      </ul>
      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Preregistered predictions (W14f)">
        {data.predictions.map((p) => (
          <li
            key={p.id}
            className={`rounded-full border px-2 py-0.5 font-mono text-[11px] ${
              p.outcome === 'held' ? 'border-verify/50 text-verify' : 'border-seal/50 text-seal'
            }`}
          >
            {p.id} {p.outcome}
          </li>
        ))}
      </ul>
      <p className="mt-2 font-mono text-[10px] text-faint">source: {data.source}</p>
    </section>
  )
}
