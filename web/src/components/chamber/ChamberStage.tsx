/* The chamber's stage: the WebGL scene (lights, cage, the three point sets, the attack lines and
 * the floating cluster badges), or the 2D scatter when WebGL is unavailable. */
import { Canvas } from '@react-three/fiber'
import { Html } from '@react-three/drei'
import type * as THREE from 'three'
import type { Cloud } from '@/types'
import { useTerms } from '../terms/PlainEnglish'
import { Fallback2DScatter } from './Fallback2DScatter'
import type { CloudVisibility } from './mapping'
import type { ChamberPalette } from './palette'
import {
  CameraRig,
  CanaryProbes,
  LaserAuditScanner,
  MeasurementBoundingBox,
  NearestMatchLinks,
  PointCloudLayer,
  SplitDividerPlane,
} from './SceneObjects'
import type { CameraView, CloudLayer, PointKind } from './types'

interface ChamberStageProps {
  webGlSupported: boolean
  onWebGlUnsupported: () => void
  cloud: Cloud | null
  palette: ChamberPalette
  circleTexture: THREE.Texture | null
  visibility: CloudVisibility
  layer: CloudLayer
  showCanaries: boolean
  showLinks: boolean
  scannerActive: boolean
  running: boolean
  show3dBadges: boolean
  view: CameraView
  orbitActive: boolean
  mechanism?: string
  eps?: number
  onInspect: (type: PointKind) => void
  onPointClick?: (type: PointKind) => void
}

export function ChamberStage({
  webGlSupported,
  onWebGlUnsupported,
  cloud,
  palette,
  circleTexture,
  visibility,
  layer,
  showCanaries,
  showLinks,
  scannerActive,
  running,
  show3dBadges,
  view,
  orbitActive,
  mechanism,
  eps,
  onInspect,
  onPointClick,
}: ChamberStageProps) {
  // Read outside the Canvas: the badges below render inside react-three-fiber's own root.
  const { t } = useTerms()
  const {
    isSplit,
    realOffsetX,
    synthOffsetX,
    canaryOffsetX,
    realOpacity,
    synthOpacity,
    canariesVisible,
  } = visibility

  if (!webGlSupported) {
    return (
      <Fallback2DScatter
        cloud={cloud}
        layer={layer}
        showCanaries={showCanaries}
        palette={palette}
        onPointClick={onPointClick}
      />
    )
  }

  return (
    <Canvas
      dpr={[1, 2]}
      camera={{ fov: 42, position: [5.2, 3.4, 6.2], near: 0.1, far: 100 }}
      gl={{ antialias: true, alpha: true }}
      onCreated={({ gl }) => {
        if (!gl) onWebGlUnsupported()
      }}
    >
      <ambientLight intensity={1.1} />
      <directionalLight position={[5, 8, 4]} intensity={1.4} color="#FFF8EE" />
      <directionalLight position={[-5, -4, -3]} intensity={0.6} color="#BEE3F8" />

      <MeasurementBoundingBox gridSubColor={palette.gridFloor} />
      <LaserAuditScanner active={scannerActive || running} color={palette.scanner} />
      <SplitDividerPlane visible={isSplit} />

      {/* Real record point cloud (Electric Sky Blue / Cyan) */}
      <PointCloudLayer
        points={cloud?.real ?? []}
        color={palette.real}
        size={0.16}
        opacity={realOpacity}
        offsetX={realOffsetX}
        texture={circleTexture}
        visible={realOpacity > 0 && !!cloud}
        onClick={() => onInspect('real')}
      />

      {/* Synthetic record point cloud (Radiant Bright Yellow) */}
      <PointCloudLayer
        points={cloud?.synthetic ?? []}
        color={palette.synth}
        size={0.16}
        opacity={synthOpacity}
        offsetX={synthOffsetX}
        texture={circleTexture}
        visible={synthOpacity > 0 && !!cloud}
        onClick={() => onInspect('synthetic')}
      />

      {/* Canary adversarial decoys (Glowing 3D Crimson Probes) */}
      <CanaryProbes
        points={cloud?.canaries ?? []}
        color={palette.canary}
        visible={canariesVisible && !!cloud}
        offsetX={canaryOffsetX}
        onClick={() => onInspect('canary')}
      />

      {/* Canary nearest match attack lines */}
      <NearestMatchLinks
        cloud={cloud}
        visible={showLinks && canariesVisible}
        color={palette.beam}
        offsetXCanary={canaryOffsetX}
        offsetXSynth={synthOffsetX}
      />

      {/* Floating 3D Cluster Labels */}
      {show3dBadges && cloud && (
        <group>
          {/* Real Data Cluster Badge */}
          {realOpacity > 0 && (
            <Html center position={[realOffsetX - 0.5, 2.7, 0]} distanceFactor={11}>
              <div
                onClick={() => onInspect('real')}
                className="cursor-pointer select-none rounded-md border border-[#38BDF8]/60 bg-slate-950/90 px-3 py-1 font-mono text-[11px] font-bold text-[#38BDF8] shadow-[0_0_15px_rgba(56,189,248,0.4)] backdrop-blur transition-transform hover:scale-105"
              >
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#38BDF8] animate-pulse" />
                  <span>{t('chamber.badgeReal')}</span>
                </div>
                <div className="text-[9px] font-normal text-slate-300">
                  N = {cloud.real.length.toLocaleString()} records · Protected Ground Truth
                </div>
              </div>
            </Html>
          )}

          {/* Synthetic Data Cluster Badge */}
          {synthOpacity > 0 && (
            <Html center position={[synthOffsetX + 0.5, 2.7, 0]} distanceFactor={11}>
              <div
                onClick={() => onInspect('synthetic')}
                className="cursor-pointer select-none rounded-md border border-[#F59E0B]/60 bg-slate-950/90 px-3 py-1 font-mono text-[11px] font-bold text-[#F59E0B] shadow-[0_0_15px_rgba(245,158,11,0.4)] backdrop-blur transition-transform hover:scale-105"
              >
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#F59E0B] animate-pulse" />
                  <span>{t('chamber.badgeSynth')}</span>
                </div>
                <div className="text-[9px] font-normal text-amber-200/80">
                  N = {cloud.synthetic.length.toLocaleString()} records
                  {mechanism ? ` · ${mechanism}` : ''}
                  {eps !== undefined ? ` (ε=${eps})` : ''}
                </div>
              </div>
            </Html>
          )}

          {/* Split Center Boundary Badge */}
          {isSplit && (
            <Html center position={[0, 3.1, 0]} distanceFactor={11}>
              <div className="select-none rounded-md border border-line bg-card/90 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-brass shadow-sm backdrop-blur">
                ↔ PRIVACY BARRIER
              </div>
            </Html>
          )}
        </group>
      )}

      <CameraRig view={view} orbitActive={orbitActive} />
    </Canvas>
  )
}
