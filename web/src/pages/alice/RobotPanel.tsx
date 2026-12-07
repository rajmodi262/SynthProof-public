import { useState } from 'react'

import { aliceApi, type AliceChannel, type AliceSimulation } from './api'
import { pct } from './game'
import { Button, ErrorNote, RateBars } from './parts'

export const ROBOT_TRIALS = 100

/** "Let a robot attack 100 times": the stated attacker's win rate beside the DP bound. */
export function RobotPanel({ publish }: { publish: AliceChannel[] }) {
  const [sim, setSim] = useState<AliceSimulation | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const run = async () => {
    setBusy(true)
    setError(null)
    try {
      setSim(await aliceApi.simulate(publish, ROBOT_TRIALS))
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="rounded-xl border border-line bg-paper-2 p-3 sm:p-4" data-testid="robot">
      {!sim && (
        <Button kind="ghost" onClick={run} disabled={busy}>
          {busy ? 'The robot is attacking…' : `Let a robot attack ${ROBOT_TRIALS} times`}
        </Button>
      )}
      {error && <ErrorNote message={error} />}
      {sim && (
        <div className="flex flex-col gap-3" aria-live="polite">
          <p className="font-sans text-sm text-ink">
            The robot won <span className="font-mono">{sim.wins}</span> of{' '}
            <span className="font-mono">{sim.trials}</span> fresh releases:{' '}
            <span className="font-mono" data-testid="robot-rate">
              {pct(sim.win_rate)}
            </span>{' '}
            <span className="text-muted">
              (95% confidence range {pct(sim.ci95_low)}–{pct(sim.ci95_high)})
            </span>
            .
          </p>
          <RateBars
            note={false}
            bound={sim.dp_bound}
            rows={[
              {
                label: 'Robot',
                value: sim.win_rate,
                tone: sim.win_rate > sim.dp_bound ? 'bg-seal' : 'bg-verify',
              },
            ]}
          />
          <p className="font-sans text-[11px] leading-snug text-faint">
            How it attacks: {sim.attacker}{' '}
            {sim.cap_note ? `(${sim.cap_note}.) ` : ''}
            {sim.trials} attacks in {sim.elapsed_seconds.toFixed(1)} s.
          </p>
        </div>
      )}
    </div>
  )
}
