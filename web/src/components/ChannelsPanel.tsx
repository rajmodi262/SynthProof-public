import type { Channel } from '@/types'
import { useTerms } from './terms/PlainEnglish'
import type { TermKey } from './terms/terms'

interface ChannelsPanelProps {
  channels: Channel[]
  provedEps: number | null
  /** The epsilon is only what an uploaded sheet declares (Door 4): never call it proved. */
  declared?: boolean
}

type Measure = NonNullable<Channel['measured']>[string]

// What each verdict means, and its colour. Only "leak" is a finding against the release; the
// other two are channels epsilon does not cover by construction.
const VERDICT: Record<Channel['verdict'], { label: string; tone: string; tip: string }> = {
  leak: {
    label: 'leak',
    tone: 'text-seal',
    tip: 'A boundary check found this channel published outside epsilon.',
  },
  unverifiable: {
    label: 'unverifiable',
    tone: 'text-brass',
    tip: 'Declared public, but nothing in the artefact can show it was not read off the data.',
  },
  outside: {
    label: 'outside ε',
    tone: 'text-brass',
    tip: 'Measured on real data and declared outside epsilon by the sheet itself.',
  },
  inside: { label: 'inside', tone: 'text-verify', tip: 'Covered: no finding.' },
  withheld: { label: 'withheld', tone: 'text-faint', tip: 'Not published.' },
}

// The plain-English sentence for each verdict, replacing "label · RB code" (terms.ts).
const VERDICT_PLAIN: Record<Channel['verdict'], TermKey> = {
  leak: 'channels.verdict.leak',
  unverifiable: 'channels.verdict.unverifiable',
  outside: 'channels.verdict.outside',
  inside: 'channels.verdict.inside',
  withheld: 'channels.verdict.withheld',
}

function range(m: Measure | undefined): string {
  if (!m) return '—'
  const lo = m.audited_eps_min
  const hi = m.audited_eps_max
  return Math.abs(hi - lo) < 5e-3 ? lo.toFixed(2) : `${lo.toFixed(2)}–${hi.toFixed(2)}`
}

/**
 * Epsilon covers the synthetic table, not the artefact around it (results/CHANNEL_AUDIT.md).
 * One row per channel this release publishes: what it publishes, the boundary check's verdict,
 * and the audited epsilon the preregistered channel audits measured for that KIND of channel.
 * The measured column is evidence about the channel type on the audited instances, never about
 * this release's data, and a channel no audit covered says "not audited", never "safe".
 */
export function ChannelsPanel({ channels, provedEps, declared = false }: ChannelsPanelProps) {
  const { plain, t, phrase } = useTerms()
  if (channels.length === 0) return null
  const configs = Math.max(
    0,
    ...channels.flatMap((c) => Object.values(c.measured ?? {}).map((m) => m.configurations)),
  )
  const leaks = channels.filter((c) => c.verdict === 'leak').length
  const uncovered = channels.filter(
    (c) => c.verdict === 'unverifiable' || c.verdict === 'outside',
  ).length

  return (
    <div
      className="rounded-xl border border-line bg-card p-4 shadow-e0"
      data-testid="channels-panel"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="font-mono text-[10px] font-medium uppercase tracking-[0.14em] text-faint">
            {t('channels.eyebrow')}
          </span>
          <span className="font-sans text-xs font-semibold text-ink">{t('channels.title')}</span>
        </div>
        <span
          className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
            leaks > 0
              ? 'bg-seal/10 text-seal'
              : uncovered > 0
                ? 'bg-brass/10 text-brass'
                : 'bg-verify/10 text-verify'
          }`}
        >
          {leaks > 0
            ? phrase('channels.leaks', leaks)
            : uncovered > 0
              ? phrase('channels.uncovered', uncovered)
              : t('channels.allInside')}
        </span>
      </div>

      <ul className="mt-3 flex flex-col divide-y divide-line">
        {channels.map((c, i) => {
          const naive = c.measured?.naive
          const v = VERDICT[c.verdict]
          const mitigated = c.measured?.mitigated
          return (
            <li key={`${c.channel}-${i}`} className="py-2" data-channel={c.channel}>
              <div className="flex items-baseline justify-between gap-2">
                <span className="min-w-0 font-sans text-xs text-ink">
                  <span className="mr-1.5 font-mono text-[10px] text-faint">{c.channel}</span>
                  {c.name}
                </span>
                <span
                  className={`shrink-0 font-mono text-[10px] ${v.tone}`}
                  title={`${v.tip} ${c.findings.join(', ') || `${c.check}: no finding`}`}
                >
                  {/* Plain mode: one sentence per verdict; the check code stays in the tooltip. */}
                  {plain ? t(VERDICT_PLAIN[c.verdict]) : `${v.label} · ${c.check}`}
                </span>
              </div>
              <div className="mt-0.5 flex items-baseline justify-between gap-2 font-mono text-[10px] text-faint">
                <span className="min-w-0 truncate" title={c.how}>
                  {c.how}
                </span>
                <span className="shrink-0" title={t('channels.measuredTitle')}>
                  {c.measured === null
                    ? t('channels.notAudited')
                    : `${range(naive)} | ${range(mitigated)}`}
                </span>
              </div>
            </li>
          )
        })}
      </ul>

      <p className="mt-2 font-sans text-[11px] leading-snug text-faint">
        {phrase(
          declared ? 'channels.footerDeclared' : 'channels.footer',
          provedEps !== null ? provedEps.toFixed(2) : '',
          configs,
        )}
      </p>
    </div>
  )
}
