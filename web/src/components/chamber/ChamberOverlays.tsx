/* What floats over the chamber's stage: the empty state, the inspected-cluster card, the legend
 * with its real/synthetic crossfader, and the fullscreen presentation sidebar. */
import { useMemo } from 'react'
import katex from 'katex'
import { AnimatePresence, motion } from 'framer-motion'
import { EXPLAINERS } from '@/explainers/explainers'
import { useTerms } from '../terms/PlainEnglish'
import type { Cloud } from '@/types'
import type { ChapterInfo, InspectedDetail, InspectionMode, PointKind } from './types'

export function ChamberEmptyState() {
  return (
    <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center p-6 text-center">
      <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl border border-brass/40 bg-brass/10 text-brass shadow-brass">
        <svg className="h-7 w-7" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={1.75}
            d="M14 10l-2 1m0 0l-2-1m2 1v2.5M20 7l-2 1m2-1l-2-1m2 1v2.5M14 4l-2-1-2 1M4 7l2-1M4 7l2 1M4 7v2.5M12 21l-2-1m2 1l2-1m-2 1v-2.5M6 18l-2-1v-2.5M18 18l2-1v-2.5"
          />
        </svg>
      </div>
      <p className="font-display text-3xl text-ink">Privacy Chamber at Rest</p>
      <p className="mt-1.5 max-w-md font-sans text-xs text-muted">
        Select a dataset and privacy budget above, then click <strong>Run release</strong>. Real
        sensitive records (Cyan), synthetic points (Gold), and adversarial decoys (Crimson) will
        project into this 3D manifold.
      </p>
    </div>
  )
}

export function InspectedDetailCard({
  detail,
  onClose,
}: {
  detail: InspectedDetail | null
  onClose: () => void
}) {
  const { plain, t } = useTerms()
  // The card keeps the count captured at click time; only the wording follows the mode.
  const title = detail && plain ? t(`chamber.inspect.${detail.type}.title`) : detail?.title
  const description =
    detail && plain ? t(`chamber.inspect.${detail.type}.desc`) : detail?.description
  return (
    <AnimatePresence>
      {detail && (
        <motion.div
          initial={{ opacity: 0, y: -10, scale: 0.95 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, scale: 0.95 }}
          className="absolute top-4 left-4 z-20 max-w-sm rounded-xl border border-line bg-card/95 p-4 shadow-e2 backdrop-blur-md"
        >
          <div className="flex items-center justify-between border-b border-line/60 pb-2">
            <div className="flex items-center gap-2">
              <span
                className="h-3 w-3 rounded-full"
                style={{ backgroundColor: detail.color, boxShadow: `0 0 8px ${detail.color}` }}
              />
              <span className="font-mono text-xs font-bold text-ink">{title}</span>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="text-faint hover:text-ink font-mono text-xs"
            >
              ✕
            </button>
          </div>

          <div className="mt-2 text-xs text-muted leading-relaxed">{description}</div>

          <div className="mt-3 flex items-center justify-between border-t border-line/50 pt-2 font-mono text-[10px]">
            <span className="text-faint">Total Population:</span>
            <span className="font-semibold text-ink">
              {detail.count.toLocaleString()} instances
            </span>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

/** One legend row: swatch, name, count, one-line description and a Solo toggle. */
function LegendRow({
  swatch,
  name,
  countBg,
  countText,
  count,
  description,
  active,
  activeClass,
  onInspect,
  onSolo,
}: {
  swatch: string
  name: string
  countBg: string
  countText: string
  count: string | number
  description: string
  active: boolean
  activeClass: string
  onInspect: () => void
  onSolo: () => void
}) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-line/60 bg-paper-2/60 p-2">
      <div className="flex items-center gap-2 cursor-pointer" onClick={onInspect}>
        <span className={`h-3.5 w-3.5 rounded-full ${swatch}`} />
        <div>
          <div className="font-mono text-xs font-bold text-ink flex items-center gap-1.5">
            <span>{name}</span>
            <span className={`rounded ${countBg} px-1 py-0.2 text-[10px] ${countText}`}>
              {count}
            </span>
          </div>
          <div className="text-[10px] text-muted">{description}</div>
        </div>
      </div>
      <button
        type="button"
        onClick={onSolo}
        className={`rounded px-1.5 py-0.5 font-mono text-[10px] border transition-all ${
          active ? activeClass : 'border-line text-muted hover:text-ink'
        }`}
      >
        {active ? 'Solo ✓' : 'Solo'}
      </button>
    </div>
  )
}

interface ManifoldLegendProps {
  cloud: Cloud | null
  isSplit: boolean
  blendRatio: number
  onBlendChange: (ratio: number) => void
  inspectionMode: InspectionMode
  onModeChange: (mode: InspectionMode) => void
  onInspect: (type: PointKind) => void
  showCanaries: boolean
  showLinks: boolean
  onToggleCanaries?: (show: boolean) => void
  onToggleLinks?: (show: boolean) => void
}

export function ManifoldLegend({
  cloud,
  isSplit,
  blendRatio,
  onBlendChange,
  inspectionMode,
  onModeChange,
  onInspect,
  showCanaries,
  showLinks,
  onToggleCanaries,
  onToggleLinks,
}: ManifoldLegendProps) {
  const { t } = useTerms()
  const solo = (mode: InspectionMode) => onModeChange(inspectionMode === mode ? 'both' : mode)

  return (
    <div className="absolute bottom-4 left-4 z-20 flex flex-col gap-2.5 rounded-2xl border border-line bg-card/95 p-4 shadow-e2 backdrop-blur-md max-w-xs md:max-w-sm">
      {/* Header Title */}
      <div className="flex items-center justify-between border-b border-line/60 pb-2">
        <span className="font-mono text-[11px] font-bold uppercase tracking-wider text-ink">
          {t('chamber.legendTitle')}
        </span>
        <span className="font-mono text-[10px] text-brass">
          {isSplit
            ? 'Side-by-Side'
            : `${Math.round((1 - blendRatio) * 100)}% Real / ${Math.round(blendRatio * 100)}% Synth`}
        </span>
      </div>

      {/* Real vs Synthetic Density Crossfader. The text colours are darker shades of the point
          colours in the light theme: the bright ones were about 2:1 on the ivory card (axe). */}
      {!isSplit && (
        <div className="pb-1">
          <div className="flex items-center justify-between font-mono text-[10px] text-muted mb-1">
            <span className="font-semibold text-[#0369A1] dark:text-[#38BDF8]">
              Real Sensitive (Blue)
            </span>
            <span className="text-faint font-semibold">DP Noise Dissolve</span>
            <span className="font-semibold text-[#854D0E] dark:text-[#FACC15]">
              DP Synthetic (Yellow)
            </span>
          </div>
          <input
            type="range"
            min={0}
            max={1}
            step={0.02}
            value={blendRatio}
            onChange={(e) => onBlendChange(Number(e.target.value))}
            className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-paper-2 accent-[#8A5A2B]"
            title="Crossfade between pure real records and pure DP synthetic cloud"
          />
        </div>
      )}

      {/* Three Unmistakable Legend Rows with Swatches & Direct Solo Buttons */}
      <div className="space-y-2">
        <LegendRow
          swatch="bg-[#38BDF8] shadow-[0_0_8px_#38BDF8]"
          name={t('chamber.real')}
          countBg="bg-[#38BDF8]/10"
          countText="text-[#0369A1] dark:text-[#38BDF8]"
          count={cloud?.real.length.toLocaleString() ?? '—'}
          description={t('chamber.realDesc')}
          active={inspectionMode === 'real'}
          activeClass="border-[#38BDF8] bg-[#38BDF8] text-white font-bold"
          onInspect={() => onInspect('real')}
          onSolo={() => solo('real')}
        />
        <LegendRow
          swatch="bg-[#FACC15] shadow-[0_0_8px_#FACC15]"
          name={t('chamber.synth')}
          countBg="bg-[#FACC15]/10"
          countText="text-[#854D0E] dark:text-[#FACC15]"
          count={cloud?.synthetic.length.toLocaleString() ?? '—'}
          description={t('chamber.synthDesc')}
          active={inspectionMode === 'synthetic'}
          activeClass="border-[#FACC15] bg-[#FACC15] text-black font-bold"
          onInspect={() => onInspect('synthetic')}
          onSolo={() => solo('synthetic')}
        />
        <LegendRow
          swatch="bg-[#FF2E55] shadow-[0_0_8px_#FF2E55]"
          name={t('chamber.canaries')}
          countBg="bg-[#FF2E55]/10"
          countText="text-[#B91C1C] dark:text-[#FF2E55]"
          count={cloud?.canaries.length ?? '—'}
          description={t('chamber.canariesDesc')}
          active={inspectionMode === 'canaries'}
          activeClass="border-[#FF2E55] bg-[#FF2E55] text-white font-bold"
          onInspect={() => onInspect('canary')}
          onSolo={() => solo('canaries')}
        />
      </div>

      {/* Quick Canary Controls */}
      <div className="flex items-center justify-between border-t border-line/60 pt-2 text-muted">
        <label className="flex cursor-pointer items-center gap-1.5 font-mono text-[10px]">
          <input
            type="checkbox"
            checked={showCanaries}
            onChange={(e) => onToggleCanaries?.(e.target.checked)}
            className="accent-[#FF2E55]"
          />
          <span>{t('chamber.renderCanaries')}</span>
        </label>
        <label className="flex cursor-pointer items-center gap-1.5 font-mono text-[10px]">
          <input
            type="checkbox"
            checked={showLinks}
            disabled={!showCanaries}
            onChange={(e) => onToggleLinks?.(e.target.checked)}
            className="accent-[#FF2E55]"
          />
          <span>{t('chamber.affinityRays')}</span>
        </label>
      </div>
    </div>
  )
}

/** The fullscreen explainer for the active story-deck chapter, with its formula. */
export function PresentationSidebar({
  open,
  chapter,
}: {
  open: boolean
  chapter: ChapterInfo | null
}) {
  const explainer = chapter ? EXPLAINERS[chapter.explainerKey] : null
  const renderedFormula = useMemo(() => {
    if (!explainer?.katex) return ''
    try {
      return katex.renderToString(explainer.katex, { displayMode: true, throwOnError: false })
    } catch {
      return explainer.katex
    }
  }, [explainer])

  return (
    <AnimatePresence>
      {open && chapter && explainer && (
        <motion.div
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: 20 }}
          className="absolute right-6 top-6 bottom-6 z-30 flex w-96 flex-col justify-between rounded-2xl border border-line bg-card/95 p-5 shadow-e2 backdrop-blur-lg"
        >
          <div>
            <div className="flex items-center justify-between border-b border-line pb-2.5">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-brass">
                Presentation Explainer
              </span>
              <span className="font-mono text-[10px] text-faint">Step {chapter.num} of 5</span>
            </div>

            <h3 className="mt-3 font-display text-2xl text-ink">{chapter.title}</h3>
            <p className="mt-1 font-sans text-xs leading-relaxed text-muted">{chapter.blurb}</p>

            {/* Formula Block */}
            <div className="mt-4 rounded-lg border border-line bg-paper-2 p-3 shadow-inset overflow-x-auto text-center">
              <div
                className="text-sm text-ink"
                dangerouslySetInnerHTML={{ __html: renderedFormula }}
              />
            </div>

            {/* Rigorous Plain Words */}
            <div className="mt-4 rounded-r border-l-2 border-brass bg-paper-2/50 py-2 pl-3 pr-2 text-xs leading-relaxed text-ink font-sans">
              {explainer.plain}
            </div>
          </div>

          {/* Source verification footer */}
          <div className="border-t border-line pt-3 font-mono text-[10px] text-faint flex items-center gap-1.5">
            <span className="text-brass">Source:</span>
            <code className="truncate">{explainer.source}</code>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
