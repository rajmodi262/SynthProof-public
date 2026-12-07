import { AnimatePresence, motion } from 'framer-motion'
import { useCallback, useEffect, useState } from 'react'

import { aliceApi, type AliceChallenge, type AliceVerdict, type AliceWorld } from './api'
import {
  addResult,
  CHANNEL_LABEL,
  EMPTY_TALLY,
  pct,
  rate,
  type RoundSpec,
  type Tally,
} from './game'
import { Button, Card, ErrorNote, Eyebrow, RateBars } from './parts'
import { ReleaseView } from './ReleaseView'
import { ReplayPanel } from './ReplayPanel'
import { RobotPanel } from './RobotPanel'

/**
 * One round: fresh releases from the server, the visitor's guesses, and a running tally against
 * the limit the guarantee sets on any attacker. Each guess consumes its challenge.
 */
export function Round({
  spec,
  initial,
  animationMs,
  onVerdict,
  onNext,
}: {
  spec: RoundSpec
  initial?: AliceChallenge | null
  animationMs: number
  onVerdict: (v: AliceVerdict, tally: Tally) => void
  onNext: () => void
}) {
  const [challenge, setChallenge] = useState<AliceChallenge | null>(initial ?? null)
  const [verdict, setVerdict] = useState<AliceVerdict | null>(null)
  const [tally, setTally] = useState<Tally>(EMPTY_TALLY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const fresh = useCallback(async () => {
    setBusy(true)
    setError(null)
    setVerdict(null)
    try {
      setChallenge(await aliceApi.challenge(spec.publish))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [spec.publish])

  useEffect(() => {
    // A round fetches its first release once, on entry (unless one was prefetched).
    if (!initial) void fresh()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const guess = async (g: AliceWorld) => {
    if (!challenge) return
    setBusy(true)
    setError(null)
    try {
      const v = await aliceApi.guess(challenge.challenge_id, g)
      const t = addResult(tally, v.correct)
      setVerdict(v)
      setTally(t)
      onVerdict(v, t)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <p className="font-sans text-sm text-ink">{spec.adds}</p>
        <p className="mt-1 font-sans text-xs text-muted">
          A server-side coin decided whether Alice is in the training data. Guess which.
        </p>
      </Card>

      {error && <ErrorNote message={error} />}
      {!challenge && busy && (
        <p className="font-mono text-xs text-faint" role="status">
          building a release…
        </p>
      )}

      {challenge && (
        <Card>
          <ReleaseView challenge={challenge} />
          {spec.publish.includes('seed') && !verdict && (
            <div className="mt-4">
              <ReplayPanel
                key={challenge.challenge_id}
                challenge={challenge}
                animationMs={animationMs}
              />
            </div>
          )}

          {!verdict && (
            <div className="mt-5 flex flex-wrap gap-3" role="group" aria-label="Your guess">
              <Button kind="seal" disabled={busy} onClick={() => guess('in')}>
                Alice is IN
              </Button>
              <Button kind="ghost" disabled={busy} onClick={() => guess('out')}>
                Alice is OUT
              </Button>
            </div>
          )}

          <AnimatePresence>
            {verdict && (
              <motion.div
                key={verdict.challenge_id}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className={`mt-5 rounded-xl border p-3 ${
                  verdict.correct ? 'border-verify/60 bg-verify/5' : 'border-seal/50 bg-seal/5'
                }`}
                role="status"
                aria-live="polite"
                data-testid="verdict"
              >
                <p className="font-display text-xl text-ink">
                  {verdict.correct ? 'Right.' : 'Wrong.'} Alice was{' '}
                  {verdict.truth === 'in' ? 'IN' : 'OUT'}.
                </p>
                <p className="mt-1 font-sans text-sm text-muted">{verdict.reason}</p>
                <p className="mt-1 font-sans text-[11px] text-faint">
                  What settled it: {CHANNEL_LABEL[verdict.decided_by]}.
                </p>
                <div className="mt-3 flex flex-wrap gap-3">
                  <Button kind="ghost" onClick={fresh} disabled={busy}>
                    Try another release
                  </Button>
                  <Button onClick={onNext}>
                    {spec.n === 4 ? 'Next: the accuracy score →' : 'Next round →'}
                  </Button>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </Card>
      )}

      {challenge && (
        <Card>
          <Eyebrow>Your score this round</Eyebrow>
          <p className="mt-1 font-sans text-sm text-ink" data-testid="tally">
            {tally.played === 0
              ? 'No guesses yet.'
              : `${tally.won} of ${tally.played} right (${pct(rate(tally))}).`}
          </p>
          <div className="mt-3">
            <RateBars
              bound={challenge.dp_bound}
              rows={[
                {
                  label: 'You',
                  value: rate(tally),
                  tone: (rate(tally) ?? 0) > challenge.dp_bound ? 'bg-seal' : 'bg-verify',
                },
              ]}
            />
          </div>
          <div className="mt-4">
            <RobotPanel key={spec.n} publish={spec.publish} />
          </div>
          {tally.played > 0 && (
            <p className="mt-4 font-sans text-sm leading-relaxed text-ink">{spec.lesson}</p>
          )}
        </Card>
      )}
    </div>
  )
}
