import { motion } from 'framer-motion'
import { useState } from 'react'

import { aliceApi, type AliceChallenge, type AliceReplay } from './api'
import { shortHash } from './game'
import { Button, ErrorNote, Eyebrow } from './parts'

const LANES: { world: 'in' | 'out'; label: string }[] = [
  { world: 'in', label: 'Rebuilt from the table WITH Alice' },
  { world: 'out', label: 'Rebuilt from the table WITHOUT Alice' },
]

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

/**
 * Round 4's tool: rebuild the release from both candidate worlds with the published seed and
 * compare fingerprints (SHA-256) with the published table. The server does the rebuilding; the
 * animation only paces the reveal.
 */
export function ReplayPanel({
  challenge,
  animationMs,
  onReplayed,
}: {
  challenge: AliceChallenge
  animationMs: number
  onReplayed?: (r: AliceReplay) => void
}) {
  const [state, setState] = useState<'idle' | 'running' | 'done'>('idle')
  const [result, setResult] = useState<AliceReplay | null>(null)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    setState('running')
    setError(null)
    try {
      const [r] = await Promise.all([aliceApi.replay(challenge.challenge_id), wait(animationMs)])
      setResult(r)
      setState('done')
      onReplayed?.(r)
    } catch (e) {
      setError((e as Error).message)
      setState('idle')
    }
  }

  return (
    <div className="rounded-xl border border-brass/50 bg-card p-3 sm:p-4" data-testid="replay">
      <Eyebrow tone="text-brass">Replay</Eyebrow>
      <p className="mt-1 font-sans text-sm text-muted">
        Fair play: the privacy guarantee assumes the attacker already knows everyone except Alice,
        so you are allowed to know both possible training tables.
      </p>
      {state === 'idle' && (
        <Button className="mt-3" onClick={run} kind="primary">
          Rebuild both worlds with seed {challenge.published.seed}
        </Button>
      )}
      {error && (
        <div className="mt-3">
          <ErrorNote message={error} />
        </div>
      )}
      {state !== 'idle' && (
        <div className="mt-3 flex flex-col gap-3" aria-live="polite">
          {LANES.map((lane) => {
            const hash = result ? (lane.world === 'in' ? result.in_sha256 : result.out_sha256) : ''
            const match = result?.match === lane.world
            return (
              <div
                key={lane.world}
                className={`rounded-lg border p-2 ${
                  state === 'done' && match ? 'border-verify bg-verify/5' : 'border-line'
                }`}
                data-world={lane.world}
                data-match={state === 'done' ? String(match) : undefined}
              >
                <p className="font-sans text-xs text-ink">{lane.label}</p>
                <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-paper-2">
                  <motion.div
                    className="h-full bg-brass"
                    initial={{ width: '0%' }}
                    animate={{ width: '100%' }}
                    transition={{ duration: animationMs / 1000, ease: 'easeInOut' }}
                  />
                </div>
                <p className="mt-1.5 font-mono text-[11px] text-muted">
                  {state === 'done' ? (
                    <>
                      fingerprint <span title={hash}>{shortHash(hash)}</span>{' '}
                      <span className={match ? 'text-verify' : 'text-seal'}>
                        {match ? '= published table' : '≠ published table'}
                      </span>
                    </>
                  ) : (
                    'running the release program…'
                  )}
                </p>
              </div>
            )
          })}
          {result && (
            <p className="font-mono text-[11px] text-faint">
              published table fingerprint{' '}
              <span title={result.published_sha256}>{shortHash(result.published_sha256)}</span>{' '}
              (SHA-256)
            </p>
          )}
        </div>
      )}
    </div>
  )
}
