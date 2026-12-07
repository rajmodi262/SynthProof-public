import { motion, useReducedMotion } from 'framer-motion'

import type { Channel } from '@/types'

type Measure = NonNullable<Channel['measured']>[string]

export function rangeText(m: Measure): string {
  const lo = m.audited_eps_min
  const hi = m.audited_eps_max
  return Math.abs(hi - lo) < 5e-3 ? lo.toFixed(2) : `${lo.toFixed(2)}–${hi.toFixed(2)}`
}

const FORM_LABEL = { naive: 'published as-is', mitigated: 'with SynthProof’s fix' } as const

function Lane({
  form,
  m,
  scale,
  active,
  marked,
}: {
  form: 'naive' | 'mitigated'
  m: Measure
  scale: number
  active: boolean
  marked: boolean
}) {
  const reduce = useReducedMotion()
  const left = scale > 0 ? (m.audited_eps_min / scale) * 100 : 0
  const width =
    scale > 0 ? Math.max(((m.audited_eps_max - m.audited_eps_min) / scale) * 100, 1.5) : 0
  const above = m.above_proved > 0
  return (
    // Only the bar is dimmed when inactive: dimming the text too took it below 4.5:1 (axe).
    <div data-form={form} data-active={active}>
      <div className="flex items-baseline justify-between gap-2 font-mono text-[10px]">
        <span className={active ? 'text-ink' : 'text-faint'}>
          {FORM_LABEL[form]}
          {marked && <span className="ml-1 text-brass">← your recipe</span>}
        </span>
        <span className={above ? 'text-seal' : 'text-verify'}>audited ε {rangeText(m)}</span>
      </div>
      <div
        className={`relative mt-1 h-2 overflow-hidden rounded-full bg-paper-2 ${active ? '' : 'opacity-55'}`}
        role="img"
        aria-label={`${FORM_LABEL[form]}: audited epsilon ${rangeText(m)}, above the proved epsilon in ${m.above_proved} of ${m.configurations} configurations`}
      >
        <motion.div
          className={`absolute inset-y-0 rounded-full ${above ? 'bg-seal' : 'bg-verify'}`}
          initial={false}
          animate={{ left: `${left}%`, width: `${width}%` }}
          transition={reduce ? { duration: 0 } : { duration: 0.32 }}
        />
      </div>
      <p className="mt-0.5 font-sans text-[10px] leading-snug text-faint">
        above the proved epsilon of the audited releases in {m.above_proved} of {m.configurations}{' '}
        configurations
      </p>
    </div>
  )
}

/**
 * The audited epsilon measured for this KIND of channel by the preregistered channel audits,
 * drawn on a scale from 0 to the instrument's ceiling. It is evidence about the channel type on
 * the audited instances, not a measurement of any release built here. The proved epsilon is not
 * in the API response, so it is named, never drawn as a typed-in number.
 */
export function ChannelMeter({
  measured,
  active,
}: {
  measured: Channel['measured']
  active: 'naive' | 'mitigated' | null
}) {
  if (measured === null) {
    return <p className="font-mono text-[10px] text-faint">not audited</p>
  }
  const forms = (['naive', 'mitigated'] as const).filter((f) => measured[f])
  if (forms.length === 0) return <p className="font-mono text-[10px] text-faint">not audited</p>
  const scale = Math.max(...forms.map((f) => measured[f]!.max_ceiling))
  const activeForm = active === null ? null : measured[active] ? active : forms[0]
  return (
    <div className="flex flex-col gap-2">
      {forms.map((f) => (
        <Lane
          key={f}
          form={f}
          m={measured[f]!}
          scale={scale}
          active={activeForm === null || f === activeForm}
          marked={f === activeForm}
        />
      ))}
      <div className="flex justify-between font-mono text-[9px] text-faint">
        <span>0</span>
        <span>instrument ceiling {scale.toFixed(2)}</span>
      </div>
    </div>
  )
}
