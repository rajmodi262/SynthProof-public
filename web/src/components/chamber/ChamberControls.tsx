/* The chamber's controls: the top toolbar (title, story deck, camera, scanner, fullscreen) and
 * the filter bar beneath it (which point sets are shown). */
import type { Cloud } from '@/types'
import { CHAPTERS } from './chapters'
import { CAPACITY } from './palette'
import type { CameraView, ChapterInfo, InspectionMode, PresentationChapter } from './types'

const CAMERA_VIEWS: { view: CameraView; label: string }[] = [
  { view: 'orbit', label: 'Orbit' },
  { view: 'top', label: '2D PCA' },
  { view: 'side', label: 'Side' },
  { view: 'cinematic', label: 'Turntable' },
]

interface ChamberToolbarProps {
  cloud: Cloud | null
  running: boolean
  currentStage?: string | null
  explainedVariance: number | null
  activeChapter: PresentationChapter | null
  onSelectChapter: (ch: ChapterInfo) => void
  onResetChapter: () => void
  view: CameraView
  onViewChange: (view: CameraView) => void
  show3dBadges: boolean
  onToggleBadges: () => void
  scannerActive: boolean
  onToggleScanner: () => void
  orbitActive: boolean
  onToggleOrbit: () => void
  isFullscreen: boolean
  onToggleFullscreen: () => void
}

export function ChamberToolbar({
  cloud,
  running,
  currentStage,
  explainedVariance,
  activeChapter,
  onSelectChapter,
  onResetChapter,
  view,
  onViewChange,
  show3dBadges,
  onToggleBadges,
  scannerActive,
  onToggleScanner,
  orbitActive,
  onToggleOrbit,
  isFullscreen,
  onToggleFullscreen,
}: ChamberToolbarProps) {
  return (
    <div className="z-20 flex flex-wrap items-center justify-between gap-3 border-b border-line/70 bg-card/90 px-4 py-2.5 shadow-sm backdrop-blur-md">
      {/* Left: Stage Title & PCA Metrics */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 font-mono text-[11px]">
          <span className="h-2.5 w-2.5 rounded-full bg-brass animate-pulse" />
          <span className="font-semibold text-ink">
            {running
              ? currentStage
                ? `Executing: ${currentStage}`
                : 'Synthesizing...'
              : '3D Privacy Chamber'}
          </span>
          {explainedVariance !== null && (
            <span className="text-muted">· Fitted PCA ({explainedVariance}% variance)</span>
          )}
        </div>

        {cloud && (cloud.real.length > CAPACITY || cloud.synthetic.length > CAPACITY) && (
          <span className="hidden sm:inline-block rounded bg-paper-2 px-2 py-0.5 font-mono text-[10px] text-faint border border-line">
            Subsampled to 6,000 instances
          </span>
        )}
      </div>

      {/* Center: Presentation Chapters (Engineered Storytelling Deck) */}
      <div className="hidden 2xl:flex items-center gap-1 rounded-lg border border-line bg-paper-2 p-1">
        <span className="px-2 font-mono text-[10px] font-semibold uppercase tracking-wider text-muted">
          Story Deck:
        </span>
        {CHAPTERS.map((ch) => (
          <button
            key={ch.num}
            type="button"
            onClick={() => onSelectChapter(ch)}
            className={`rounded px-2.5 py-1 font-mono text-[10px] font-medium transition-all ${
              activeChapter === ch.num
                ? 'bg-brass text-on-accent shadow-xs font-semibold'
                : 'text-muted hover:text-ink hover:bg-card'
            }`}
          >
            {ch.num}. {ch.title.split('. ')[1]}
          </button>
        ))}
        {activeChapter !== null && (
          <button
            type="button"
            onClick={onResetChapter}
            className="px-1.5 py-0.5 text-faint hover:text-seal font-mono text-[10px]"
            title="Reset presentation step"
          >
            ✕
          </button>
        )}
      </div>

      {/* Right: Camera Views, Scanner Toggle & Fullscreen Button */}
      <div className="flex items-center gap-2">
        {/* Camera Angles */}
        <div className="flex rounded-md bg-paper-2 p-0.5 border border-line">
          {CAMERA_VIEWS.map((c) => (
            <button
              key={c.view}
              type="button"
              onClick={() => onViewChange(c.view)}
              className={`rounded px-2 py-0.5 font-mono text-[10px] font-medium transition-all ${
                view === c.view ? 'bg-brass text-on-accent shadow-xs' : 'text-muted hover:text-ink'
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>

        {/* 3D Badges toggle */}
        <button
          type="button"
          onClick={onToggleBadges}
          className={`rounded-md border px-2 py-1 font-mono text-[10px] transition-all ${
            show3dBadges
              ? 'border-brass bg-brass/10 text-brass'
              : 'border-line bg-card text-muted hover:text-ink'
          }`}
          title="Toggle floating 3D cluster badges"
        >
          🏷️ Badges
        </button>

        {/* Audit Scanner Plane Toggle */}
        <button
          type="button"
          onClick={onToggleScanner}
          className={`rounded-md border px-2 py-1 font-mono text-[10px] transition-all ${
            scannerActive
              ? 'border-brass bg-brass text-on-accent'
              : 'border-line bg-card text-muted hover:border-brass hover:text-ink'
          }`}
          title="Toggle volumetric laser audit scanner"
        >
          ⚡ Scanner
        </button>

        {/* Auto-Rotation Toggle */}
        <button
          type="button"
          onClick={onToggleOrbit}
          className="rounded-md border border-line bg-card px-2 py-1 font-mono text-[10px] text-muted hover:border-brass hover:text-ink"
          title="Toggle auto-orbit camera rotation"
        >
          {orbitActive ? '🌀 Auto' : '⏸️ Fixed'}
        </button>

        {/* Primary Fullscreen / Presentation Studio Toggle */}
        <button
          type="button"
          onClick={onToggleFullscreen}
          className={`flex items-center gap-1.5 rounded-md px-3 py-1 font-mono text-xs font-semibold uppercase tracking-wider transition-all shadow-xs ${
            isFullscreen
              ? 'border border-line bg-card text-ink hover:bg-paper-2'
              : 'border border-brass bg-brass text-on-accent shadow-brass hover:bg-[#966330]'
          }`}
          title={
            isFullscreen
              ? 'Exit Fullscreen Presentation Studio (ESC)'
              : 'Expand Fullscreen Presentation Studio (F)'
          }
        >
          <span>{isFullscreen ? '✕ Exit Studio' : '⛶ Studio Focus'}</span>
          <span className="text-[10px]">({isFullscreen ? 'ESC' : 'F'})</span>
        </button>
      </div>
    </div>
  )
}

interface InspectionBarProps {
  cloud: Cloud | null
  inspectionMode: InspectionMode
  onModeChange: (mode: InspectionMode) => void
}

export function InspectionBar({ cloud, inspectionMode, onModeChange }: InspectionBarProps) {
  return (
    <div className="z-10 flex flex-wrap items-center justify-between gap-2 border-b border-line/60 bg-card/70 px-4 py-1.5 backdrop-blur-sm">
      <div className="flex items-center gap-1.5 font-mono text-xs text-muted">
        <span className="font-semibold uppercase text-[10px] tracking-wider text-muted">
          Filter View:
        </span>
        <div className="flex rounded-lg border border-line bg-paper-2 p-0.5">
          <button
            type="button"
            onClick={() => onModeChange('both')}
            className={`rounded px-2.5 py-1 font-mono text-[11px] font-semibold transition-all ${
              inspectionMode === 'both'
                ? 'bg-card text-ink shadow-xs border border-line'
                : 'text-muted hover:text-ink'
            }`}
          >
            ⚡ All Superimposed
          </button>
          <button
            type="button"
            onClick={() => onModeChange('real')}
            className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-mono text-[11px] font-semibold transition-all ${
              inspectionMode === 'real'
                ? 'bg-[#38BDF8]/20 text-[#0369A1] dark:text-[#38BDF8] shadow-xs border border-[#38BDF8]/50'
                : 'text-muted hover:text-ink'
            }`}
          >
            <span className="h-2 w-2 rounded-full bg-[#38BDF8] shadow-[0_0_8px_#38BDF8]" />
            <span>Solo Real ({cloud?.real.length ?? 0})</span>
          </button>
          <button
            type="button"
            onClick={() => onModeChange('synthetic')}
            className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-mono text-[11px] font-semibold transition-all ${
              inspectionMode === 'synthetic'
                ? 'bg-[#F59E0B]/20 text-[#854D0E] dark:text-[#F59E0B] shadow-xs border border-[#F59E0B]/50'
                : 'text-muted hover:text-ink'
            }`}
          >
            <span className="h-2 w-2 rounded-full bg-[#FACC15] shadow-[0_0_8px_#FACC15]" />
            <span>Solo Synthetic ({cloud?.synthetic.length ?? 0})</span>
          </button>
          <button
            type="button"
            onClick={() => onModeChange('canaries')}
            className={`flex items-center gap-1.5 rounded px-2.5 py-1 font-mono text-[11px] font-semibold transition-all ${
              inspectionMode === 'canaries'
                ? 'bg-[#FF2E55]/20 text-[#B91C1C] dark:text-[#FF2E55] shadow-xs border border-[#FF2E55]/50'
                : 'text-muted hover:text-ink'
            }`}
          >
            <span className="h-2 w-2 rounded-full bg-[#FF2E55] shadow-[0_0_8px_#FF2E55]" />
            <span>Solo Canaries ({cloud?.canaries.length ?? 0})</span>
          </button>
          <button
            type="button"
            onClick={() => onModeChange('split')}
            className={`flex items-center gap-1.5 rounded px-3 py-1 font-mono text-[11px] font-bold transition-all ${
              inspectionMode === 'split'
                ? 'bg-brass text-on-accent shadow-brass'
                : 'text-muted hover:text-ink hover:bg-card'
            }`}
            title="Separates Real and Synthetic clouds side-by-side with an illuminated divider"
          >
            <span>↔ Split Comparison</span>
            <span className="rounded border border-current px-1 text-[9px] uppercase">
              Zero Overlap
            </span>
          </button>
        </div>
      </div>

      {/* Quick hint banner */}
      <div className="hidden lg:flex items-center gap-2 font-mono text-[10px] text-faint">
        <span className="text-muted">
          Click any cluster point to inspect differential privacy properties.
        </span>
      </div>
    </div>
  )
}
