import { useState } from 'react'

import type { AliceChallenge } from './api'
import { Eyebrow } from './parts'

const COLUMNS: { key: string; label: string }[] = [
  { key: 'age', label: 'Age' },
  { key: 'education_num', label: 'Edu.' },
  { key: 'hours_per_week', label: 'Hours' },
  { key: 'workclass', label: 'Works in' },
  { key: 'high_income', label: 'High inc.' },
]

function cell(v: unknown): string {
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(1)
  return String(v ?? '')
}

function Published({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="rounded-xl border border-brass/50 bg-brass/5 p-3">
      <p className="font-sans text-[11px] text-muted">{label}</p>
      <p className="mt-0.5 break-all font-mono text-lg text-ink">{value}</p>
      <p className="mt-1 font-sans text-[11px] leading-snug text-faint">{hint}</p>
    </div>
  )
}

/** One live release, as the visitor sees it: the table, and whatever else it publishes. */
export function ReleaseView({ challenge }: { challenge: AliceChallenge }) {
  const [all, setAll] = useState(false)
  const p = challenge.published
  const rows = all ? challenge.sample_rows : challenge.sample_rows.slice(0, 8)

  return (
    <section aria-label="The published release" className="flex flex-col gap-4">
      <div>
        <Eyebrow>What was published</Eyebrow>
        <p className="mt-1 font-sans text-sm text-muted">
          A fresh release, built just now from one of the two worlds. It contains{' '}
          {challenge.synthetic_rows} synthetic people, made up by the {challenge.mechanism} method
          at a proved privacy budget of ε = {challenge.proved_eps.toFixed(2)}.
        </p>
      </div>

      {(p.row_count !== null || p.age_max !== null || p.seed !== null) && (
        <div className="grid gap-3 sm:grid-cols-2" data-testid="published-channels">
          {p.row_count !== null && (
            <Published
              label="Number of people in the training data"
              value={String(p.row_count)}
              hint={`With Alice the training data has ${challenge.rows_with_alice} people; without her, ${challenge.rows_without_alice}.`}
            />
          )}
          {p.age_min !== null && p.age_max !== null && (
            <Published
              label="Age range, read from the real people"
              value={`${p.age_min} – ${p.age_max}`}
              hint={`Alice is ${challenge.alice.age}, and nobody else in the data is that old.`}
            />
          )}
          {p.seed !== null && (
            <Published
              label="The seed (fixes every random choice)"
              value={String(p.seed)}
              hint="Anyone with the seed can run the same program and get the same noise."
            />
          )}
        </div>
      )}

      <div className="rounded-xl border border-line bg-paper-2 p-3">
        <p className="font-sans text-sm text-ink">
          <span className="font-mono text-2xl" data-testid="look-alikes">
            {challenge.look_alikes}
          </span>{' '}
          synthetic {challenge.look_alikes === 1 ? 'person looks' : 'people look'} like Alice.
        </p>
        <p className="mt-1 font-sans text-[11px] leading-snug text-muted">
          “Looks like Alice” means: {challenge.look_alike_rule}. In the real data there are{' '}
          {challenge.real_look_alikes_without_alice} such people without Alice and{' '}
          {challenge.real_look_alikes_with_alice} with her.
        </p>
      </div>

      <details className="group rounded-xl border border-line bg-card">
        <summary className="cursor-pointer select-none rounded-xl px-3 py-2 font-sans text-sm text-ink focus:outline-none focus-visible:ring-2 focus-visible:ring-brass">
          Look at the synthetic table ({challenge.sample_rows.length} of{' '}
          {challenge.synthetic_rows} rows)
        </summary>
        <div className="overflow-x-auto px-3 pb-3">
          <table className="w-full min-w-[320px] font-mono text-[11px]">
            <thead>
              <tr className="text-left text-faint">
                {COLUMNS.map((c) => (
                  <th key={c.key} scope="col" className="py-1 pr-2 font-normal">
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className="border-t border-line text-ink">
                  {COLUMNS.map((c) => (
                    <td key={c.key} className="py-1 pr-2">
                      {cell(r[c.key])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {challenge.sample_rows.length > 8 && (
            <button
              type="button"
              onClick={() => setAll((x) => !x)}
              className="mt-2 font-sans text-xs text-brass underline-offset-2 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
            >
              {all ? 'Show fewer rows' : `Show all ${challenge.sample_rows.length} rows`}
            </button>
          )}
        </div>
      </details>
    </section>
  )
}
