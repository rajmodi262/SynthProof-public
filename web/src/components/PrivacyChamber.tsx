/* The 3D privacy chamber: real records, the DP synthetic cloud and the audit canaries in one
 * PCA projection. This file holds the chamber's state and layout; the pieces live in ./chamber/:
 *
 *   palette.ts          colours, point capacity, theme and particle-texture hooks
 *   types.ts, chapters  the chamber's types and the five-step story deck
 *   mapping.ts          release cloud + viewer choices -> opacities, offsets, inspected card
 *   SceneObjects.tsx    the three.js objects (point layers, canary probes, scanner, camera)
 *   ChamberStage.tsx    the Canvas scene, or the 2D fallback scatter without WebGL
 *   ChamberControls.tsx the toolbar and the filter bar
 *   ChamberOverlays.tsx empty state, inspected card, legend, fullscreen presentation sidebar
 */
import { useEffect, useMemo, useState } from 'react'
import type { Cloud } from '@/types'
import { ChamberStage } from './chamber/ChamberStage'
import { ChamberToolbar, InspectionBar } from './chamber/ChamberControls'
import {
  ChamberEmptyState,
  InspectedDetailCard,
  ManifoldLegend,
  PresentationSidebar,
} from './chamber/ChamberOverlays'
import { CHAPTERS } from './chamber/chapters'
import {
  applyInspectionMode,
  cloudVisibility,
  explainedVariancePercent,
  inspectedDetailFor,
} from './chamber/mapping'
import { PALETTE, useCircleParticleTexture, useIsDarkMode } from './chamber/palette'
import type {
  CameraView,
  ChapterInfo,
  CloudLayer,
  InspectedDetail,
  InspectionMode,
  PointKind,
  PresentationChapter,
} from './chamber/types'

export { PALETTE }
export type { CameraView, CloudLayer, InspectionMode, PresentationChapter }

interface PrivacyChamberProps {
  cloud: Cloud | null
  layer: CloudLayer
  showCanaries: boolean
  showLinks: boolean
  running: boolean
  currentStage?: string | null
  onLayerChange?: (layer: CloudLayer) => void
  onToggleCanaries?: (show: boolean) => void
  onToggleLinks?: (show: boolean) => void
  onPointClick?: (pointType: PointKind) => void
  /** The mechanism and epsilon of the release shown. The label was hard-coded "AIM (eps=1.0)". */
  mechanism?: string
  eps?: number
}

export function PrivacyChamber({
  cloud,
  layer,
  showCanaries,
  showLinks,
  running,
  currentStage,
  onLayerChange,
  onToggleCanaries,
  onToggleLinks,
  onPointClick,
  mechanism,
  eps,
}: PrivacyChamberProps) {
  const isDarkMode = useIsDarkMode()
  const palette = isDarkMode ? PALETTE.dark : PALETTE.light
  const circleTexture = useCircleParticleTexture()

  const [view, setView] = useState<CameraView>('orbit')
  const [orbitActive, setOrbitActive] = useState(true)
  const [webGlSupported, setWebGlSupported] = useState(true)
  const [isFullscreen, setIsFullscreen] = useState(false)
  const [scannerActive, setScannerActive] = useState(false)
  const [show3dBadges, setShow3dBadges] = useState(true)

  // Inspection mode: 'both' | 'real' | 'synthetic' | 'canaries' | 'split'
  const [inspectionMode, setInspectionMode] = useState<InspectionMode>('both')

  // Interactive Density Crossfader: 0 = 100% Real, 1 = 100% Synthetic
  const [blendRatio, setBlendRatio] = useState<number>(0.5)

  // Presentation Chapter Walkthrough State
  const [activeChapter, setActiveChapter] = useState<PresentationChapter | null>(null)

  // Inspected point state for tooltip
  const [inspectedDetail, setInspectedDetail] = useState<InspectedDetail | null>(null)

  // Keyboard shortcut: ESC to exit fullscreen, F to toggle fullscreen
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isFullscreen) {
        setIsFullscreen(false)
      } else if (
        (e.key === 'f' || e.key === 'F') &&
        !['INPUT', 'TEXTAREA'].includes((e.target as HTMLElement).tagName)
      ) {
        setIsFullscreen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isFullscreen])

  const layerCallbacks = { onLayerChange, onToggleCanaries, onToggleLinks }

  function selectChapter(ch: ChapterInfo) {
    setActiveChapter(ch.num)
    setInspectionMode('both')
    onLayerChange?.(ch.layer)
    onToggleCanaries?.(ch.canaries)
    onToggleLinks?.(ch.links)
    setScannerActive(ch.scanner)
    setBlendRatio(ch.blend)
  }

  function resetChapter() {
    setActiveChapter(null)
    setScannerActive(false)
    setInspectionMode('both')
    onLayerChange?.('both')
    onToggleCanaries?.(true)
    onToggleLinks?.(true)
    setBlendRatio(0.5)
  }

  function handleInspectionModeChange(mode: InspectionMode) {
    setInspectionMode(mode)
    applyInspectionMode(mode, layerCallbacks)
  }

  const explainedVariance = useMemo(() => explainedVariancePercent(cloud), [cloud])

  // Live point opacities, visibility and split offsets from the inspection mode and blend.
  const visibility = useMemo(
    () => cloudVisibility(inspectionMode, layer, blendRatio, showCanaries),
    [inspectionMode, layer, blendRatio, showCanaries],
  )

  // Current active chapter for the presentation tray
  const currentChapterInfo = activeChapter
    ? (CHAPTERS.find((c) => c.num === activeChapter) ?? null)
    : null

  const handleInspect = (type: PointKind) => {
    setInspectedDetail(inspectedDetailFor(type, cloud, palette))
    onPointClick?.(type)
  }

  return (
    <div
      className={`transition-all duration-300 ${
        isFullscreen
          ? 'fixed inset-0 z-50 flex h-screen w-screen flex-col bg-paper text-ink overflow-hidden p-6'
          : 'well relative flex h-full min-h-[580px] w-full flex-col overflow-hidden rounded-2xl'
      }`}
    >
      {/* ------------------------------------------------ Top Toolbar & Presentation Deck */}
      <ChamberToolbar
        cloud={cloud}
        running={running}
        currentStage={currentStage}
        explainedVariance={explainedVariance}
        activeChapter={activeChapter}
        onSelectChapter={selectChapter}
        onResetChapter={resetChapter}
        view={view}
        onViewChange={setView}
        show3dBadges={show3dBadges}
        onToggleBadges={() => setShow3dBadges(!show3dBadges)}
        scannerActive={scannerActive}
        onToggleScanner={() => setScannerActive(!scannerActive)}
        orbitActive={orbitActive}
        onToggleOrbit={() => setOrbitActive(!orbitActive)}
        isFullscreen={isFullscreen}
        onToggleFullscreen={() => setIsFullscreen(!isFullscreen)}
      />

      {/* ------------------------------------------------ Primary Manifold Inspection Bar */}
      <InspectionBar
        cloud={cloud}
        inspectionMode={inspectionMode}
        onModeChange={handleInspectionModeChange}
      />

      {/* ------------------------------------------------ Main Stage Area */}
      <div className="relative flex-1 w-full h-full min-h-[460px]">
        <ChamberStage
          webGlSupported={webGlSupported}
          onWebGlUnsupported={() => setWebGlSupported(false)}
          cloud={cloud}
          palette={palette}
          circleTexture={circleTexture}
          visibility={visibility}
          layer={layer}
          showCanaries={showCanaries}
          showLinks={showLinks}
          scannerActive={scannerActive}
          running={running}
          show3dBadges={show3dBadges}
          view={view}
          orbitActive={orbitActive}
          mechanism={mechanism}
          eps={eps}
          onInspect={handleInspect}
          onPointClick={onPointClick}
        />

        {/* Empty state when no run has happened */}
        {!cloud && !running && <ChamberEmptyState />}

        {/* ------------------------------------------------ Inspected Point Info Floating Card */}
        <InspectedDetailCard detail={inspectedDetail} onClose={() => setInspectedDetail(null)} />

        {/* ------------------------------------------------ Floating Bottom Left Legend & Crossfader */}
        <ManifoldLegend
          cloud={cloud}
          isSplit={visibility.isSplit}
          blendRatio={blendRatio}
          onBlendChange={setBlendRatio}
          inspectionMode={inspectionMode}
          onModeChange={handleInspectionModeChange}
          onInspect={handleInspect}
          showCanaries={showCanaries}
          showLinks={showLinks}
          onToggleCanaries={onToggleCanaries}
          onToggleLinks={onToggleLinks}
        />

        {/* ------------------------------------------------ Fullscreen Presentation Sidebar Overlay */}
        <PresentationSidebar open={isFullscreen} chapter={currentChapterInfo} />
      </div>
    </div>
  )
}

// Re-export as RecordCloud for backward compatibility
export const RecordCloud = PrivacyChamber
