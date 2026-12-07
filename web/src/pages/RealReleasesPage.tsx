/**
 * The real-releases page (tracker U04): the W14e audit of the NIST CRC archive's DP releases, in
 * full. Every figure comes from GET /api/alice/real-releases, which reads the committed result
 * files; none is typed here. Preregistered rows say so; the post-hoc rows (amendment A1) and the
 * seeded reproduction (run afterwards) are labelled as what they are. The archive's source tables
 * are public, so no visitor data and no real person is involved.
 */
import { useCallback, useEffect, useState } from 'react'

import { DoorNav } from '@/components/DoorNav'
import {
  PlainEnglishProvider,
  PlainEnglishToggle,
  useTerms,
} from '@/components/terms/PlainEnglish'
import { AliceApiError, aliceApi, type CrcEvidence } from '@/pages/alice/api'
import { Card } from '@/pages/alice/parts'
import { RealReleases } from '@/pages/alice/RealReleases'
import { AlgorithmTable } from '@/pages/realReleases/AlgorithmTable'
import { CrossLibrary } from '@/pages/realReleases/CrossLibrary'
import { MembershipTest } from '@/pages/realReleases/MembershipTest'
import { SeedRanges } from '@/pages/realReleases/SeedRanges'

const eps = (xs: number[]) => xs.map((x) => `${x}`).join(', ')

// status: the HTTP status of a refusal; null for a network failure (no response at all).
type Load =
  | { state: 'loading' }
  | { state: 'ready'; ev: CrcEvidence }
  | { state: 'failed'; status: number | null }

function Body() {
  const { t } = useTerms()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const retry = useCallback(() => {
    setLoad({ state: 'loading' })
    setAttempt((n) => n + 1)
  }, [])

  useEffect(() => {
    let live = true
    aliceApi
      .realReleases()
      .then((ev) => live && setLoad({ state: 'ready', ev }))
      .catch(
        (e: unknown) =>
          live &&
          setLoad({ state: 'failed', status: e instanceof AliceApiError ? e.status : null }),
      )
    return () => {
      live = false
    }
  }, [attempt])

  return (
    <main className="min-h-screen overflow-x-hidden bg-paper text-ink">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
        <DoorNav label="Doors" />
        <div className="mt-8 flex items-center justify-between gap-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-seal">
            Evidence · W14e
          </p>
          <PlainEnglishToggle />
        </div>
        <h1 className="mt-2 font-display text-4xl leading-tight sm:text-5xl">
          {t('realReleases.title')}
        </h1>

        {load.state === 'loading' && (
          <p className="mt-6 font-mono text-xs text-faint" aria-busy="true">
            loading the audit results…
          </p>
        )}
        {load.state === 'failed' && <Failed status={load.status} onRetry={retry} />}
        {load.state === 'ready' && <Evidence ev={load.ev} />}

        <footer className="mt-16 border-t border-line pt-6">
          <DoorNav label="Doors (end of page)" />
        </footer>
      </div>
    </main>
  )
}

/**
 * Only a 404 means the result files are absent (the endpoint's own answer for that). Anything
 * else, a server error, an auth refusal or no response, is said as what it is and can be retried.
 */
function Failed({ status, onRetry }: { status: number | null; onRetry: () => void }) {
  const box = 'mt-6 rounded-xl border border-line bg-card p-4 font-sans text-sm text-muted'
  if (status === 404) {
    return (
      <p role="status" className={box}>
        The audit result files are not on this server.
      </p>
    )
  }
  return (
    <div className={`${box} flex flex-wrap items-center justify-between gap-3`}>
      <p role="status">
        Could not load the audit results ({status === null ? 'network error' : `status ${status}`}).
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="min-h-11 rounded-full border border-line px-4 font-sans text-sm text-ink hover:border-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink"
      >
        Try again
      </button>
    </div>
  )
}

function Evidence({ ev }: { ev: CrcEvidence }) {
  const { t } = useTerms()
  return (
    <>
      <p className="mt-3 max-w-3xl font-sans text-base leading-relaxed text-muted">
        The channels from Catch Alice, measured in {ev.dp_releases} differentially private
        releases made by others, each checked against the private table it was made from
        {ev.repro_seeds
          ? `, and one finding reproduced over ${ev.repro_seeds.seeds} seeds`
          : ''}
        . Every figure on this page is read from the result files named at its foot.
      </p>

      <div className="mt-6">
        <RealReleases evidence={ev} onPage />
      </div>

      <AlgorithmTable rows={ev.per_algorithm ?? []} />

      <MembershipTest data={ev.membership_test} />
      <CrossLibrary data={ev.cross_library} />
      {[ev.membership_test_error, ev.cross_library_error].filter(Boolean).map((why) => (
        <p
          key={why}
          className="mt-8 rounded-xl border border-line bg-card p-4 font-sans text-sm text-muted"
          data-testid="section-error"
        >
          A section is not shown: {why}. The other figures do not depend on it.
        </p>
      ))}

      <SeedRanges data={ev.repro_seeds} />
      {!ev.repro_seeds && ev.repro_seeds_error && (
        <p
          className="mt-8 rounded-xl border border-line bg-card p-4 font-sans text-sm text-muted"
          data-testid="seeds-error"
        >
          The seeded reproduction is not shown: {ev.repro_seeds_error}. The figures above do not
          depend on it.
        </p>
      )}

      {ev.income_copying_post_hoc.length > 0 && (
        <section aria-labelledby="post-hoc" className="mt-8">
          <h2 id="post-hoc" className="font-display text-2xl leading-tight text-ink">
            Income values copied from the private table
          </h2>
          <p
            className="mt-1 font-mono text-[10px] uppercase tracking-[0.16em] text-brass"
            data-testid="post-hoc-label"
          >
            {t('realReleases.postHoc')}
          </p>
          <ul className="mt-3 flex flex-col gap-2 font-sans text-sm leading-relaxed text-ink">
            {ev.income_copying_post_hoc.map((c) => (
              <li key={c.algorithm} data-testid="post-hoc-row">
                <strong>{c.algorithm}:</strong> {c.copying} of {c.with_income} releases with an
                income column output only incomes from their own private table, at ε{' '}
                {eps(c.epsilons)}, including up to {c.singletons_max} incomes held by a single
                person.
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="predictions" className="mt-8">
        <h2 id="predictions" className="font-display text-2xl leading-tight text-ink">
          Preregistered predictions (W14e)
        </h2>
        <ul className="mt-3 flex flex-col gap-2" aria-label="Preregistered predictions">
          {ev.predictions.map((p) => (
            <li key={p.id} className="flex flex-wrap items-baseline gap-2 font-sans text-sm">
              <span
                className={`rounded-full border px-2 py-0.5 font-mono text-[11px] ${
                  p.held ? 'border-verify/50 text-verify' : 'border-seal/50 text-seal'
                }`}
              >
                {p.id} {p.held ? 'held' : 'did not hold'}
              </span>
              <span className="min-w-0 text-ink">{p.text}</span>
            </li>
          ))}
        </ul>
      </section>

      <Card className="mt-8">
        <p className="font-sans text-xs leading-relaxed text-muted">
          A count here is what this audit detected in those releases, not a verdict that the rest
          are clean: a channel it did not detect may still be there.
        </p>
        <p className="mt-2 font-mono text-[10px] text-faint" data-testid="sources">
          sources: {ev.sources.join(' · ')}
        </p>
      </Card>
    </>
  )
}

export function RealReleasesPage() {
  return (
    <PlainEnglishProvider>
      <Body />
    </PlainEnglishProvider>
  )
}
