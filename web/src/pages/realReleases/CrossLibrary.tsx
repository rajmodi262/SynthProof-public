import type { CrcEvidence } from '@/pages/alice/api'

type Cross = NonNullable<CrcEvidence['cross_library']>

const TONE: Record<string, string> = {
  copies: 'text-seal',
  mixed: 'text-brass',
  'not detected': 'text-verify',
  'did not run': 'text-faint',
}

/**
 * W14g: the default path of each library on a table with planted one-person values. A release
 * that contains a planted value copied it from its input; the decoy column counts planted values
 * of a second table the library never saw, which only chance could produce. Read from the API.
 */
export function CrossLibrary({ data }: { data: Cross | null | undefined }) {
  if (!data) return null
  return (
    <section aria-labelledby="cross-library" className="mt-8">
      <h2 id="cross-library" className="font-display text-2xl leading-tight text-ink">
        Is it one library, or a pattern?
      </h2>
      <p className="mt-1 font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        Preregistered cross-library test · default settings · ε 1
      </p>
      <p
        className="mt-2 max-w-3xl font-sans text-sm leading-relaxed text-muted"
        data-testid="cross-headline"
      >
        A test table carries values that only one row holds. Of {data.cells_ran} library and
        method combinations that ran, {data.cells_copying} released those values on their default
        settings and {data.cells_mixed} did so in the runs that completed; {data.cells_did_not_run}{' '}
        did not finish. Values planted in a second table the libraries never saw appeared{' '}
        {data.decoy_hits} times. These are defaults, not all bugs: some libraries document that a
        public domain should be passed.
      </p>
      <div className="mt-3 overflow-x-auto rounded-2xl border border-line bg-card shadow-e0">
        <table className="w-full min-w-[34rem] border-collapse font-sans text-sm">
          <caption className="sr-only">
            Per library and method: the result, releases that ran, releases containing a planted
            value, and decoy values seen.
          </caption>
          <thead>
            <tr className="border-b border-line text-left font-mono text-[10px] uppercase tracking-[0.12em] text-muted">
              <th scope="col" className="px-3 py-2">
                Library
              </th>
              <th scope="col" className="px-3 py-2">
                Method
              </th>
              <th scope="col" className="px-3 py-2">
                Result
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                Releases with a planted value
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                Decoy values
              </th>
            </tr>
          </thead>
          <tbody>
            {data.cells.map((c) => (
              <tr
                key={`${c.library}-${c.algorithm}`}
                data-testid="cross-row"
                className="border-b border-line/60 last:border-0"
              >
                <td className="px-3 py-2 text-ink">{c.library}</td>
                <td className="px-3 py-2 font-mono text-ink">{c.algorithm}</td>
                <td className={`px-3 py-2 font-semibold ${TONE[c.classification] ?? 'text-ink'}`}>
                  {c.classification}
                </td>
                <td className="px-3 py-2 text-right font-mono tabular-nums text-ink">
                  {c.releases_with_planted_value} of {c.releases_ran}
                </td>
                <td className="px-3 py-2 text-right font-mono tabular-nums text-ink">
                  {c.decoy_hits}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="mt-3 flex flex-wrap gap-2" aria-label="Preregistered predictions (W14g)">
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
