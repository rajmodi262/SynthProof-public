import type { AliceChallenge } from './api'
import { pct } from './game'
import { AliceCard, Button, Card } from './parts'

/** Who Alice is, what the guarantee promises, and the rules. */
export function Intro({
  challenge,
  error,
  onStart,
}: {
  challenge: AliceChallenge | null
  error: string | null
  onStart: () => void
}) {
  return (
    <div className="flex flex-col gap-4">
      {challenge ? (
        <AliceCard alice={challenge.alice} />
      ) : (
        !error && (
          <p className="font-mono text-xs text-faint" role="status">
            building the first release…
          </p>
        )
      )}

      <Card>
        <h2 className="font-display text-2xl text-ink">The promise</h2>
        <p className="mt-2 font-sans text-sm leading-relaxed text-ink">
          A differentially private release promises that nobody looking at it can tell, much
          better than by guessing, whether any one person’s record was used to make it.
        </p>
        {challenge && (
          <p className="mt-2 font-sans text-sm leading-relaxed text-muted">
            How much better is set by ε (epsilon), the privacy budget: smaller is more private.
            These releases use ε = {challenge.proved_eps.toFixed(2)}, which caps any attacker
            at <span className="font-mono text-ink">{pct(challenge.dp_bound)}</span> correct
            guesses on average, against 50% for a coin.
          </p>
        )}
      </Card>

      <Card>
        <h2 className="font-display text-2xl text-ink">The rules</h2>
        <ol className="mt-2 list-decimal space-y-1.5 pl-5 font-sans text-sm leading-relaxed text-ink">
          {challenge && (
            <li>
              There are two possible training tables: {challenge.rows_without_alice} real people,
              or the same {challenge.rows_without_alice} plus Alice ({challenge.rows_with_alice}).
            </li>
          )}
          <li>For every release, a coin on the server picks one of the two in secret.</li>
          <li>A private synthetic table is made from it, live, and shown to you.</li>
          <li>You guess: is Alice IN or OUT? Then the answer is revealed.</li>
          <li>From round 2 on, the release also publishes one extra thing next to its table.</li>
        </ol>
        <div className="mt-4">
          <Button onClick={onStart} disabled={!challenge}>
            Start round 1 →
          </Button>
        </div>
      </Card>
    </div>
  )
}
