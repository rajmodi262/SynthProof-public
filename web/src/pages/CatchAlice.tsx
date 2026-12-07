/**
 * Door 1: Catch Alice. The visitor plays the membership adversary against LIVE releases.
 *
 * Every release is built on the server by the audited pipeline (synthproof/game/alice.py), from
 * a world a server-side coin picked in secret; the page never learns the world before the guess.
 * The rounds add one published channel at a time to show that epsilon covers the synthetic
 * table, not the release around it (results/CHANNEL_AUDIT.md).
 */
import { useCallback, useEffect, useRef, useState } from 'react'

import { aliceApi, type AliceChallenge, type AliceEvidence, type AliceVerdict } from './alice/api'
import { Finale } from './alice/Finale'
import { nextStep, ROUNDS, type RoundVerdicts, type Step, type Tally } from './alice/game'
import { HoldoutRound } from './alice/HoldoutRound'
import { Intro } from './alice/Intro'
import { Round } from './alice/Round'

const TITLES: Record<string, { eyebrow: string; title: string }> = {
  intro: { eyebrow: 'Door 1 · about 3 minutes', title: 'Catch Alice' },
  1: { eyebrow: 'Round 1 of 5', title: ROUNDS[0].title },
  2: { eyebrow: 'Round 2 of 5', title: ROUNDS[1].title },
  3: { eyebrow: 'Round 3 of 5', title: ROUNDS[2].title },
  4: { eyebrow: 'Round 4 of 5', title: ROUNDS[3].title },
  5: { eyebrow: 'Round 5 of 5', title: 'The accuracy score' },
  finale: { eyebrow: 'The reveal', title: 'Same proof, every time' },
}

const STEPS: Step[] = ['intro', 1, 2, 3, 4, 5, 'finale']

export function CatchAlice({ animationMs = 1400 }: { animationMs?: number }) {
  const [step, setStep] = useState<Step>('intro')
  const [first, setFirst] = useState<AliceChallenge | null>(null)
  const [firstError, setFirstError] = useState<string | null>(null)
  const [evidence, setEvidence] = useState<AliceEvidence | null>(null)
  const [evidenceError, setEvidenceError] = useState<string | null>(null)
  const [verdicts, setVerdicts] = useState<RoundVerdicts>({})
  const [tallies, setTallies] = useState<Partial<Record<number, Tally>>>({})
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => {
    aliceApi
      .challenge([])
      .then(setFirst)
      .catch((e: Error) => setFirstError(e.message))
    aliceApi
      .evidence()
      .then(setEvidence)
      .catch((e: Error) => setEvidenceError(e.message))
  }, [])

  const go = useCallback((s: Step) => {
    setStep(s)
    window.scrollTo?.(0, 0)
    // Move focus to the new step's heading, so keyboard and screen-reader users land on it.
    requestAnimationFrame(() => heading.current?.focus())
  }, [])

  const record = (n: number) => (v: AliceVerdict, t: Tally) => {
    setVerdicts((m) => ({ ...m, [n]: v }))
    setTallies((m) => ({ ...m, [n]: t }))
  }

  const t = TITLES[String(step)]
  const at = STEPS.indexOf(step)

  return (
    <main className="min-h-screen bg-paper text-ink">
      <div className="mx-auto flex max-w-3xl flex-col gap-5 px-4 py-8 sm:px-6 sm:py-12">
        <div className="flex items-center justify-between gap-3">
          <a
            href="#/"
            className="rounded font-mono text-xs text-faint hover:text-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          >
            ← all doors
          </a>
          <ol className="flex gap-1.5" aria-label="Progress">
            {STEPS.map((s, i) => (
              <li
                key={String(s)}
                aria-current={i === at ? 'step' : undefined}
                className={`h-1.5 w-5 rounded-full ${
                  i < at ? 'bg-brass' : i === at ? 'bg-ink' : 'bg-line'
                }`}
              >
                <span className="sr-only">{TITLES[String(s)].title}</span>
              </li>
            ))}
          </ol>
        </div>

        <header>
          <p className="font-mono text-[11px] uppercase tracking-[0.16em] text-seal">
            {t.eyebrow}
          </p>
          <h1
            ref={heading}
            tabIndex={-1}
            className="mt-2 font-display text-4xl leading-tight focus:outline-none sm:text-5xl"
          >
            {t.title}
          </h1>
          {step === 'intro' && (
            <p className="mt-3 font-sans text-base leading-relaxed text-muted">
              Alice is one person in a study. A privacy-protected copy of the study is released.
              Your job: work out whether Alice’s record was used to make it.
            </p>
          )}
        </header>

        {step === 'intro' && (
          <Intro challenge={first} error={firstError} onStart={() => go(1)} />
        )}
        {firstError && step === 'intro' && (
          <p role="alert" className="text-sm text-seal">
            Could not reach the release server: {firstError}
          </p>
        )}

        {ROUNDS.map(
          (r) =>
            step === r.n && (
              <Round
                key={r.n}
                spec={r}
                initial={r.n === 1 ? first : null}
                animationMs={animationMs}
                onVerdict={record(r.n)}
                onNext={() => go(nextStep(step))}
              />
            ),
        )}

        {step === 5 && (
          <HoldoutRound evidence={evidence} error={evidenceError} onNext={() => go('finale')} />
        )}

        {step === 'finale' && <Finale verdicts={verdicts} tallies={tallies} evidence={evidence} />}
      </div>
    </main>
  )
}
