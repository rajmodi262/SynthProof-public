import { useEffect, useState } from 'react'

import { aliceApi, type CrcEvidence } from './api'
import { Card, Eyebrow } from './parts'

const eps = (xs: number[]) => xs.map((x) => `${x}`).join(', ')

/**
 * The game's channels, measured in releases made by others (W14e, results/CRC_CHANNEL_AUDIT.md).
 * Every count comes from GET /api/alice/real-releases; if the server does not have the result
 * files, the card is not shown. The income-copying rows are post hoc and say so.
 *
 * In the finale the card fetches its own evidence and links to the real-releases page. That page
 * passes the evidence it already holds and `onPage`, which drops the link and the parts the page
 * shows in full (the post-hoc rows, the predictions and the sources). On the page the title is an
 * h2 (it sits under the page's h1); in the finale it stays an h3. When the page also shows the
 * seed ranges, the card does not quote the single seeded run, since the seed section says its
 * ranges, not any one run, are the figures to quote; without seeds the run is labelled as one run.
 */
export function RealReleases({
  evidence,
  onPage = false,
}: { evidence?: CrcEvidence; onPage?: boolean } = {}) {
  const [fetched, setFetched] = useState<CrcEvidence | null>(null)

  useEffect(() => {
    if (evidence) return
    let live = true
    aliceApi
      .realReleases()
      .then((e) => live && setFetched(e))
      .catch(() => live && setFetched(null))
    return () => {
      live = false
    }
  }, [evidence])

  const ev = evidence ?? fetched

  if (!ev) return null
  const dflt = ev.repro_default[0]
  const fix = ev.repro_fix[0]
  const Title = onPage ? 'h2' : 'h3'
  const seedsBelow = onPage && ev.repro_seeds ? ev.repro_seeds : null

  return (
    <div data-testid="real-releases">
      <Card className="border-seal/40">
        <Eyebrow tone="text-seal">Outside the game: real releases</Eyebrow>
        <Title className="mt-1 font-display text-2xl leading-tight text-ink">
          The same channels, in {ev.dp_releases} DP releases made by others
        </Title>
        <p className="mt-2 font-sans text-sm leading-relaxed text-muted">
          The NIST CRC archive publishes differentially private synthetic data from {ev.libraries}{' '}
          libraries and {ev.algorithms} algorithms, together with the private tables they were made
          from, so each release can be checked against its source. The measurement was preregistered
          before any release was opened.
        </p>
        <ul className="mt-3 flex flex-col gap-2 font-sans text-sm leading-relaxed text-ink">
          <li data-testid="crc-row-count">
            <strong>Row count:</strong> {ev.row_count_exact.k} of {ev.row_count_exact.n} releases
            have exactly the private table’s number of rows.
          </li>
          <li>
            <strong>Seed:</strong> {ev.seed_stated.k} of {ev.seed_stated.n} state one.
          </li>
          {!onPage &&
            ev.income_copying_post_hoc.map((c) => (
              <li key={c.algorithm}>
                <strong>{c.algorithm}:</strong> {c.copying} of {c.with_income} releases with an
                income column output only incomes from their own private table, at ε{' '}
                {eps(c.epsilons)}, including up to {c.singletons_max} incomes held by a single
                person. <span className="text-faint">(post hoc, exploratory)</span>
              </li>
            ))}
          {seedsBelow && (
            <li data-testid="crc-repro-seeds">
              <strong>Reproduced</strong> with {seedsBelow.library} over {seedsBelow.seeds} seeds:
              the ranges are below.
            </li>
          )}
          {dflt && !seedsBelow && (
            <li data-testid="crc-repro">
              <strong>Reproduced:</strong> {onPage ? 'In one run, ' : ''}
              {ev.repro_library} on its default settings released{' '}
              {dflt.singletons_released} of {dflt.singletons} one-person incomes at ε {dflt.epsilon}
              {dflt.max_released ? ', and the largest income' : ''}.
              {fix &&
                ` Given income's public range instead, it released ${fix.singletons_released}.`}
            </li>
          )}
        </ul>
        {!onPage && (
          <div className="mt-3 flex flex-wrap gap-2" aria-label="Preregistered predictions">
            {ev.predictions.map((p) => (
              <span
                key={p.id}
                title={p.text}
                className={`rounded-full border px-2 py-0.5 font-mono text-[11px] ${
                  p.held ? 'border-verify/50 text-verify' : 'border-seal/50 text-seal'
                }`}
              >
                {p.id} {p.held ? 'held' : 'did not hold'}
              </span>
            ))}
          </div>
        )}
        <p className="mt-3 font-sans text-xs leading-relaxed text-muted">
          The archive’s source tables are public, so no real person is exposed. The point is the
          same as in the game: these channels sit outside what ε covers.
        </p>
        {!onPage && (
          <>
            <p className="mt-2 font-mono text-[10px] text-faint">
              sources: {ev.sources.join(' · ')}
            </p>
            <a
              href="#/real-releases"
              data-testid="real-releases-link"
              className="mt-3 inline-block rounded font-sans text-sm font-semibold text-ink underline decoration-seal/50 underline-offset-4 hover:decoration-seal focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
            >
              {ev.repro_seeds
                ? `Every algorithm and the ${ev.repro_seeds.seeds}-seed reproduction →`
                : 'Every algorithm →'}
            </a>
          </>
        )}
      </Card>
    </div>
  )
}
