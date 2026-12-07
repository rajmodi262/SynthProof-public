import { ChannelsPanel } from '@/components/ChannelsPanel'

import type { AliceEvidence } from './api'
import { fmtEps, pct, rate, ROUNDS, type RoundVerdicts, type Tally } from './game'
import { Card, Eyebrow } from './parts'
import { RealReleases } from './RealReleases'

/**
 * "Epsilon was the same the whole time": every round's release, with what the static checker
 * says about the sheet it would carry, and the checker's record on the committed audits.
 */
export function Finale({
  verdicts,
  tallies,
  evidence,
}: {
  verdicts: RoundVerdicts
  tallies: Partial<Record<number, Tally>>
  evidence: AliceEvidence | null
}) {
  const proved = ROUNDS.map((r) => verdicts[r.n]?.proved_eps).filter(
    (x): x is number => typeof x === 'number',
  )
  const lo = proved.length ? Math.min(...proved) : null
  const hi = proved.length ? Math.max(...proved) : null
  const w14b = evidence?.checker.W14b
  const w14 = evidence?.checker.W14

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <h2 className="font-display text-3xl leading-tight text-ink" data-testid="finale-eps">
          ε was {fmtEps(lo)}
          {lo !== null && hi !== null && fmtEps(lo) !== fmtEps(hi) ? `–${fmtEps(hi)}` : ''} the
          whole time.
        </h2>
        <p className="mt-2 font-sans text-sm leading-relaxed text-muted">
          Every release you attacked carried the same proof, with the same privacy budget. The
          proof was right about the synthetic table. Whenever Alice was given away, it was by
          something published next to the table, which the proof never covered.
        </p>
      </Card>

      {ROUNDS.map((r) => {
        const v = verdicts[r.n]
        const t = tallies[r.n]
        return (
          <Card key={r.n}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="font-sans text-sm font-semibold text-ink">
                Round {r.n}: {r.title}
              </span>
              <span className="font-mono text-xs text-muted">
                {t ? `you: ${t.won} of ${t.played} (${pct(rate(t))})` : 'not played'}
              </span>
            </div>
            {v ? (
              <div className="mt-3">
                <ChannelsPanel channels={v.channels} provedEps={v.proved_eps} />
              </div>
            ) : (
              <p className="mt-2 font-sans text-xs text-faint">No release was guessed here.</p>
            )}
          </Card>
        )
      })}

      <Card>
        <Eyebrow>The checker</Eyebrow>
        <p className="mt-1 font-sans text-sm leading-relaxed text-ink">
          The panels above come from a checker that reads only the release’s data sheet, never
          the data. A red “leak” row is a channel it reads as published outside ε; the figures
          on the right are what the audits measured for that kind of channel.
        </p>
        {evidence && w14b && (
          <p
            className="mt-2 font-sans text-sm leading-relaxed text-ink"
            data-testid="checker-record"
          >
            Across {w14b.configurations} preregistered configurations (three datasets, two
            methods, two kinds of target)
            {w14 ? `, plus ${w14.configurations} in the first audit,` : ''} it missed{' '}
            <strong>{evidence.missed === 0 ? 'no leak' : `${evidence.missed} leaks`}</strong>:
            every channel measured above the proved ε was flagged. It is cautious on purpose and
            over-flags {evidence.over_flags} times, because it reads one release and cannot know
            which person an attacker has in mind.
          </p>
        )}
        {evidence && (
          <p className="mt-2 font-mono text-[10px] text-faint">
            sources: {evidence.sources.join(' · ')}
          </p>
        )}
      </Card>

      <RealReleases />

      <nav aria-label="Where next" className="grid gap-3 sm:grid-cols-2">
        <a
          href="#/build"
          className="rounded-2xl border border-brass/50 bg-card p-4 font-sans text-sm text-ink shadow-e0 transition hover:border-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
        >
          <span className="font-semibold">Build a release →</span>
          <span className="mt-1 block text-xs text-muted">
            Choose what to publish and see each switch’s cost.
          </span>
        </a>
        <a
          href="#/console"
          className="rounded-2xl border border-verify/50 bg-card p-4 font-sans text-sm text-ink shadow-e0 transition hover:border-verify focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
        >
          <span className="font-semibold">Expert console →</span>
          <span className="mt-1 block text-xs text-muted">
            Run, audit and sign real releases.
          </span>
        </a>
      </nav>
    </div>
  )
}
