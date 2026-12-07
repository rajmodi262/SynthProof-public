import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'

import { Choice, type ChoiceOption } from '@/components/Choice'
import type { Channel } from '@/types'
import { ChannelMeter } from './ChannelMeter'
import { channelsReport, type ChannelsReport } from './channelsApi'
import {
  activeForm,
  anyScore,
  buildSheet,
  headline,
  LEGEND,
  PRESETS,
  reasonFor,
  type Recipe,
  sameRecipe,
  SCORE_CHANNELS,
  NAIVE,
  VERDICT_LABEL,
  VERDICT_TONE,
} from './recipe'

const PUBLISH: readonly ChoiceOption<'yes' | 'no'>[] = [
  { value: 'yes', label: 'publish' },
  { value: 'no', label: 'don’t publish' },
]

function ChannelRow({ c, recipe }: { c: Channel; recipe: Recipe }) {
  return (
    <motion.li
      layout="position"
      className="rounded-xl border border-line bg-card p-3 shadow-e0"
      data-channel={c.channel}
      data-verdict={c.verdict}
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <span className="min-w-0 font-sans text-sm text-ink">
          <span className="mr-1.5 font-mono text-[10px] text-faint">{c.channel}</span>
          {c.name}
        </span>
        <span
          className={`shrink-0 font-mono text-[11px] font-medium tracking-wide ${VERDICT_TONE[c.verdict]}`}
        >
          {VERDICT_LABEL[c.verdict]}
        </span>
      </div>
      <p className="mt-1 font-sans text-xs leading-snug text-muted" data-testid="reason">
        {reasonFor(c)}
      </p>
      <p className="mt-1 truncate font-mono text-[10px] text-faint" title={c.how}>
        {c.how}
        {c.findings.length > 0 && ` · ${c.findings.join(', ')}`}
      </p>
      <div className="mt-2">
        <ChannelMeter measured={c.measured} active={activeForm(c.channel, recipe)} />
      </div>
    </motion.li>
  )
}

/**
 * Part 1 of Door 2. Switches for what a release publishes beside its table. Every change builds
 * the sheet that recipe would carry and asks the boundary checker about it
 * (/api/channels/report); nothing is run. Verdicts and measured ranges come from the API.
 */
export function Switchboard({ debounceMs = 250 }: { debounceMs?: number }) {
  const [recipe, setRecipe] = useState<Recipe>(NAIVE)
  const [report, setReport] = useState<ChannelsReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const latest = useRef(0)

  const sheet = useMemo(() => buildSheet(recipe), [recipe])

  useEffect(() => {
    const id = ++latest.current
    const controller = new AbortController()
    setLoading(true)
    const timer = setTimeout(() => {
      channelsReport(sheet, controller.signal)
        .then((r) => {
          if (id !== latest.current) return
          setReport(r)
          setError(null)
        })
        .catch((e: Error) => {
          if (id !== latest.current || e.name === 'AbortError') return
          setError(e.message || 'The checker could not be reached.')
        })
        .finally(() => {
          if (id === latest.current) setLoading(false)
        })
    }, debounceMs)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [sheet, debounceMs, attempt])

  const set = useCallback(
    <K extends keyof Recipe>(k: K, v: Recipe[K]) => setRecipe((r) => ({ ...r, [k]: v })),
    [],
  )

  const channels = report?.channels ?? []
  const table = channels.find((c) => c.channel === 'C1')
  const around = channels.filter((c) => c.channel !== 'C1')
  const counts = headline(channels)
  const unpublished = SCORE_CHANNELS.filter((s) => !recipe[s.key])

  return (
    <section aria-labelledby="switchboard-title" className="mt-10">
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
        Part 1 · The switchboard
      </p>
      <h2 id="switchboard-title" className="mt-2 font-display text-3xl leading-tight">
        Choose what the release publishes
      </h2>
      <p className="mt-2 max-w-2xl font-sans text-sm leading-relaxed text-muted">
        Nothing runs here. Each switch changes the Privacy Data Sheet this release would carry, and
        the same checker a reader would use says what it gives away. The bars show what the
        preregistered channel audits measured for that kind of channel.
      </p>

      <div className="mt-5 flex flex-wrap items-center gap-2" role="group" aria-label="Presets">
        <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-faint">
          Presets
        </span>
        {PRESETS.map((p) => {
          const on = sameRecipe(recipe, p.recipe)
          return (
            <button
              key={p.id}
              type="button"
              aria-pressed={on}
              onClick={() => setRecipe(p.recipe)}
              className={
                on ? 'btn-brass px-3! py-1.5! text-xs!' : 'btn-ghost px-3! py-1.5! text-xs!'
              }
            >
              {p.label}
            </button>
          )
        })}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <div className="flex flex-col gap-5 rounded-2xl border border-line bg-card p-4 shadow-e0 sm:p-5">
          <Choice
            name="rows"
            legend="Row count"
            hint="How many rows the release says it has."
            value={recipe.rows}
            options={[
              { value: 'exact', label: 'exact count' },
              { value: 'declared', label: 'declared in advance' },
            ]}
            onChange={(v) => set('rows', v)}
          />
          <Choice
            name="bounds"
            legend="Column bounds"
            hint="Where each column’s smallest and largest values come from."
            value={recipe.bounds}
            options={[
              { value: 'data', label: 'read from the data' },
              { value: 'schema', label: 'declared schema' },
              { value: 'dp', label: 'estimated under DP' },
            ]}
            onChange={(v) => set('bounds', v)}
          />
          <Choice
            name="seed"
            legend="Random seed"
            hint="The number every bit of noise is drawn from."
            value={recipe.seed}
            options={[
              { value: 'published', label: 'published' },
              { value: 'withheld', label: 'withheld' },
            ]}
            onChange={(v) => set('seed', v)}
          />
          <Choice
            name="trtr"
            legend="Accuracy of a model trained on real data (TRTR)"
            hint="A baseline score: train on the real table, test on real data."
            value={recipe.trtr ? 'yes' : 'no'}
            options={PUBLISH}
            onChange={(v) => set('trtr', v === 'yes')}
          />
          <Choice
            name="corr"
            legend="Correlation error vs training data"
            hint="How far the synthetic table’s correlations are from the real ones."
            value={recipe.corr ? 'yes' : 'no'}
            options={PUBLISH}
            onChange={(v) => set('corr', v === 'yes')}
          />
          <Choice
            name="tstr"
            legend="Synthetic-on-real-holdout score (TSTR)"
            hint="Train on the synthetic table, test on real people held out of training."
            value={recipe.tstr ? 'yes' : 'no'}
            options={PUBLISH}
            onChange={(v) => set('tstr', v === 'yes')}
          />
          {anyScore(recipe) && (
            <Choice
              name="label"
              legend="Label the scores in the sheet"
              hint="Say in the file itself that epsilon does not cover these scores."
              value={recipe.labelScores ? 'yes' : 'no'}
              options={[
                { value: 'yes', label: 'labelled outside ε' },
                { value: 'no', label: 'no label' },
              ]}
              onChange={(v) => set('labelScores', v === 'yes')}
            />
          )}
        </div>

        <div className="min-w-0">
          <div
            className="flex flex-wrap items-baseline justify-between gap-2"
            aria-live="polite"
            aria-busy={loading}
          >
            <p className="font-display text-2xl" data-testid="headline">
              {report ? (
                <>
                  <span className={counts.leaks > 0 ? 'text-seal' : 'text-verify'}>
                    {counts.leaks} leak{counts.leaks === 1 ? '' : 's'}
                  </span>
                  <span className="text-faint"> · </span>
                  <span className={counts.notCovered > 0 ? 'text-brass' : 'text-verify'}>
                    {counts.notCovered} not covered
                  </span>
                </>
              ) : error ? (
                <span className="text-seal">No verdict</span>
              ) : (
                <span className="text-faint">asking the checker…</span>
              )}
            </p>
            <span className="font-mono text-[10px] text-faint">
              {loading ? 'checking…' : report ? 'around the table' : ''}
            </span>
          </div>

          {error && (
            <div
              role="alert"
              className="mt-3 rounded-xl border border-seal/50 bg-seal-bg p-3 font-sans text-xs text-seal"
            >
              The checker could not be reached: {error}{' '}
              <button
                type="button"
                className="ml-1 underline underline-offset-2"
                onClick={() => setAttempt((a) => a + 1)}
              >
                Try again
              </button>
              {report && <span className="text-muted"> (showing the last answer)</span>}
            </div>
          )}

          {report && (
            <>
              <ul className="mt-3 flex flex-col gap-2">
                <AnimatePresence initial={false}>
                  {around.map((c, i) => (
                    <ChannelRow key={`${c.channel}-${c.name}-${i}`} c={c} recipe={recipe} />
                  ))}
                </AnimatePresence>
                {unpublished.map((s) => (
                  <li
                    key={s.channel}
                    className="rounded-xl border border-dashed border-line px-3 py-2 font-sans text-xs text-faint"
                    data-channel={s.channel}
                    data-verdict="not-published"
                  >
                    <span className="mr-1.5 font-mono text-[10px]">{s.channel}</span>
                    {s.name} — not published, so nothing to check
                  </li>
                ))}
              </ul>

              {table && (
                <div className="mt-4 rounded-xl border border-line bg-paper-2 p-3">
                  <p className="font-sans text-xs font-semibold text-ink">
                    The table itself (C1){' '}
                    <span className={`font-mono font-normal ${VERDICT_TONE[table.verdict]}`}>
                      · {VERDICT_LABEL[table.verdict]}
                    </span>
                  </p>
                  <p className="mt-1 font-sans text-xs leading-snug text-muted">
                    {reasonFor(table)}
                  </p>
                  <div className="mt-2">
                    <ChannelMeter measured={table.measured} active={null} />
                  </div>
                </div>
              )}

              <p className="mt-3 font-sans text-[11px] leading-snug text-faint">
                Bars: audited epsilon for each kind of channel over {report.configurations}{' '}
                preregistered channel-audit configuration{report.configurations === 1 ? '' : 's'}.
                That is evidence about the channel, not a measurement of a release built here. The
                checker over-flags (it cannot know which person an attacker is after) and it missed
                no leaking channel in the audits; it is not claimed to be validated.
              </p>
            </>
          )}

          <dl className="mt-5 grid gap-x-4 gap-y-2 rounded-xl border border-line p-3 sm:grid-cols-2">
            {LEGEND.map((l) => (
              <div key={l.verdict} className="min-w-0">
                <dt className={`font-mono text-[10px] tracking-wide ${VERDICT_TONE[l.verdict]}`}>
                  {VERDICT_LABEL[l.verdict]}
                </dt>
                <dd className="font-sans text-[11px] leading-snug text-muted">{l.text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  )
}
