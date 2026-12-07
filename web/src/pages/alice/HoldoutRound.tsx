import type { AliceEvidence } from './api'
import { fmtEps } from './game'
import { Button, Card, ErrorNote, Eyebrow } from './parts'

type Measure = AliceEvidence['channels'][string][string]

function Scale({
  label,
  m,
  proved,
  max,
  testId,
}: {
  label: string
  m: Measure
  proved: number
  max: number
  testId: string
}) {
  const at = (x: number) => `${Math.max(0, Math.min(1, x / max)) * 100}%`
  const above = m.audited_eps_max > proved
  return (
    <div data-testid={testId}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 font-sans text-xs">
        <span className="text-ink">{label}</span>
        <span className={`font-mono ${above ? 'text-seal' : 'text-verify'}`}>
          measured ε {fmtEps(m.audited_eps_min)}
          {Math.abs(m.audited_eps_max - m.audited_eps_min) >= 5e-3
            ? `–${fmtEps(m.audited_eps_max)}`
            : ''}
        </span>
      </div>
      <div className="relative mt-1.5 h-3 rounded-full bg-paper-2">
        <div
          className={`absolute h-full rounded-full ${above ? 'bg-seal/70' : 'bg-verify/70'}`}
          style={{
            left: at(m.audited_eps_min),
            width: `max(4px, calc(${at(m.audited_eps_max)} - ${at(m.audited_eps_min)}))`,
          }}
        />
        <div
          className="absolute -top-1 h-5 w-0.5 bg-ink"
          style={{ left: at(proved) }}
          aria-hidden="true"
        />
      </div>
      <p className="mt-1 font-sans text-[11px] text-faint">
        Above the proved ε in {m.above_proved} of {m.configurations} audited configurations.
      </p>
    </div>
  )
}

/**
 * Round 5: the accuracy score measured on real held-out people. No live run: the evidence is
 * the committed preregistered channel audits (results/CHANNEL_AUDIT.md), read through the API.
 */
export function HoldoutRound({
  evidence,
  error,
  onNext,
}: {
  evidence: AliceEvidence | null
  error: string | null
  onNext: () => void
}) {
  const c7 = evidence?.channels.C7?.naive
  const c8 = evidence?.channels.C8?.naive
  const proved = evidence?.proved_eps_max ?? null
  const ceiling = Math.max(c7?.max_ceiling ?? 0, c8?.max_ceiling ?? 0)

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <p className="font-sans text-sm leading-relaxed text-ink">
          Releases often come with a score: “a model trained on our synthetic table is this
          accurate on real people.” The real people used for that test, the <em>holdout</em>, were
          never fed to the private generator, so the guarantee says nothing about them.
        </p>
        <p className="mt-2 font-sans text-sm leading-relaxed text-muted">
          If Alice is in the training data, the score only sees her through the private table,
          and stays covered. If Alice is one of the holdout people, the score is computed on her
          own record, and moves with her.
        </p>
      </Card>

      {error && <ErrorNote message={error} />}
      {!evidence && !error && (
        <p className="font-mono text-xs text-faint" role="status">
          reading the committed audits…
        </p>
      )}

      {evidence && c7 && c8 && proved !== null && (
        <Card>
          <Eyebrow>Measured, not computed here</Eyebrow>
          <p className="mt-1 font-sans text-sm text-muted">
            These numbers come from the preregistered channel audits: an attack run thousands of
            times per setting on real census, bank and hospital data. Proved ε was{' '}
            {fmtEps(evidence.proved_eps_min)}
            {evidence.proved_eps_min !== evidence.proved_eps_max
              ? `–${fmtEps(evidence.proved_eps_max)}`
              : ''}{' '}
            (the black tick); a measured ε above it is a leak the proof did not cover.
          </p>
          <div className="mt-4 flex flex-col gap-4">
            <Scale
              label="Score, Alice in the training data"
              m={c7}
              proved={proved}
              max={ceiling}
              testId="holdout-c7"
            />
            <Scale
              label="Score, Alice in the holdout"
              m={c8}
              proved={proved}
              max={ceiling}
              testId="holdout-c8"
            />
          </div>
          <p className="mt-3 font-sans text-[11px] leading-snug text-faint">
            The scale ends at {fmtEps(ceiling)}, the most these audits could certify with the
            number of runs they made. A measured ε is a lower bound on the true leak, never the
            whole of it.
          </p>
          <p className="mt-4 font-sans text-sm leading-relaxed text-ink">
            The same score is safe for one person and a leak for another. Rounding it does not fix
            this reliably, and no proof about the table can cover it.
          </p>
          <div className="mt-4">
            <Button onClick={onNext}>See what the checker said →</Button>
          </div>
        </Card>
      )}
    </div>
  )
}
