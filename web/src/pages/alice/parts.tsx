import type { ReactNode } from 'react'

import type { AliceChallenge } from './api'

export function Eyebrow({ children, tone = 'text-faint' }: { children: ReactNode; tone?: string }) {
  return (
    <p className={`font-mono text-[10px] uppercase tracking-[0.16em] ${tone}`}>{children}</p>
  )
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-2xl border border-line bg-card p-4 shadow-e0 sm:p-5 ${className}`}>
      {children}
    </div>
  )
}

const BUTTON = {
  primary: 'bg-ink text-paper hover:bg-ink/85',
  ghost: 'border border-line bg-card text-ink hover:border-brass',
  seal: 'bg-seal text-on-accent hover:bg-seal/85',
  verify: 'bg-verify text-on-accent hover:bg-verify/85',
}

export function Button({
  children,
  onClick,
  disabled,
  kind = 'primary',
  className = '',
  ariaLabel,
}: {
  children: ReactNode
  onClick?: () => void
  disabled?: boolean
  kind?: keyof typeof BUTTON
  className?: string
  ariaLabel?: string
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
      className={`min-h-11 rounded-xl px-4 py-2 font-sans text-sm font-semibold transition focus:outline-none focus-visible:ring-2 focus-visible:ring-brass focus-visible:ring-offset-2 focus-visible:ring-offset-paper disabled:cursor-not-allowed disabled:opacity-50 ${BUTTON[kind]} ${className}`}
    >
      {children}
    </button>
  )
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <p role="alert" className="rounded-xl border border-seal/40 bg-seal/5 p-3 text-sm text-seal">
      {message}
    </p>
  )
}

const FIELDS: { key: keyof AliceChallenge['alice']; label: string }[] = [
  { key: 'age', label: 'Age' },
  { key: 'education_num', label: 'Education level (1–16)' },
  { key: 'hours_per_week', label: 'Hours worked per week' },
  { key: 'workclass', label: 'Works in' },
  { key: 'high_income', label: 'High income' },
]

export function AliceCard({ alice }: { alice: AliceChallenge['alice'] }) {
  return (
    <figure
      className="rounded-2xl border border-seal/40 bg-card p-4 shadow-e0"
      aria-label="Alice's record"
    >
      <figcaption className="flex items-baseline justify-between gap-2">
        <span className="font-display text-2xl text-ink">Alice</span>
        <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-seal">
          the person you are hunting
        </span>
      </figcaption>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-5">
        {FIELDS.map((f) => (
          <div key={f.key} className="min-w-0">
            <dt className="font-sans text-[11px] text-faint">{f.label}</dt>
            <dd className="font-mono text-sm text-ink">{String(alice[f.key])}</dd>
          </div>
        ))}
      </dl>
    </figure>
  )
}

/** Visitor's hit rate against the bound, as two bars on one 0-100% scale. */
export function RateBars({
  rows,
  bound,
  note = true,
}: {
  rows: { label: string; value: number | null; tone: string }[]
  bound: number
  note?: boolean
}) {
  return (
    <div className="flex flex-col gap-2">
      {rows.map((r) => (
        <div key={r.label}>
          <div className="flex items-baseline justify-between gap-2 font-sans text-xs">
            <span className="text-muted">{r.label}</span>
            <span className="font-mono text-ink">
              {r.value === null ? '—' : `${(r.value * 100).toFixed(0)}%`}
            </span>
          </div>
          <div className="relative mt-1 h-2.5 rounded-full bg-paper-2">
            <div
              className={`h-full rounded-full ${r.tone}`}
              style={{ width: `${Math.max(0, Math.min(1, r.value ?? 0)) * 100}%` }}
            />
            <div
              className="absolute -top-1 h-4.5 w-0.5 bg-ink"
              style={{ left: `${bound * 100}%` }}
              aria-hidden="true"
            />
          </div>
        </div>
      ))}
      {note && (
        <p className="font-sans text-[11px] text-faint">
          The black tick is the limit: {(bound * 100).toFixed(0)}% is the best any attacker can do
          on average, if the guarantee covers everything that was published. 50% is a coin toss.
        </p>
      )}
    </div>
  )
}
