/* Data mapping for the privacy chamber: from the release's cloud and the viewer's choices to
 * what is drawn. Pure functions, so the scene components only render what they are given. */
import type { Cloud } from '@/types'
import type { ChamberPalette } from './palette'
import type {
  CloudLayer,
  InspectedDetail,
  InspectionMode,
  LayerCallbacks,
  PointKind,
} from './types'

/** Total explained variance of the fitted PCA, as a whole percent, or null when not sent. */
export function explainedVariancePercent(cloud: Cloud | null): number | null {
  if (!cloud?.explained_variance) return null
  return Math.round(cloud.explained_variance.reduce((a, b) => a + b, 0) * 100)
}

export interface CloudVisibility {
  isSplit: boolean
  realOffsetX: number
  synthOffsetX: number
  canaryOffsetX: number
  realOpacity: number
  synthOpacity: number
  canariesVisible: boolean
}

/** Opacities, visibility and split offsets for the three point sets. */
export function cloudVisibility(
  inspectionMode: InspectionMode,
  layer: CloudLayer,
  blendRatio: number,
  showCanaries: boolean,
): CloudVisibility {
  // Coordinate X offsets for Side-by-Side Split mode
  const isSplit = inspectionMode === 'split'

  const realOpacity = (() => {
    if (inspectionMode === 'synthetic') return 0
    if (inspectionMode === 'real' || inspectionMode === 'split') return 0.95
    if (layer === 'synthetic') return 0
    if (layer === 'real') return 0.95
    return (1 - blendRatio * 0.7) * 0.85
  })()

  const synthOpacity = (() => {
    if (inspectionMode === 'real') return 0
    if (inspectionMode === 'synthetic' || inspectionMode === 'split') return 0.95
    if (layer === 'real') return 0
    if (layer === 'synthetic') return 0.95
    return (0.25 + blendRatio * 0.7) * 0.95
  })()

  const canariesVisible = (() => {
    if (inspectionMode === 'synthetic') return false
    if (inspectionMode === 'canaries') return true
    return showCanaries
  })()

  return {
    isSplit,
    realOffsetX: isSplit ? -3.0 : 0,
    synthOffsetX: isSplit ? 3.0 : 0,
    canaryOffsetX: isSplit ? -3.0 : 0,
    realOpacity,
    synthOpacity,
    canariesVisible,
  }
}

/** Pushes the layer settings an inspection mode implies up to the chamber's parent. */
export function applyInspectionMode(mode: InspectionMode, cb: LayerCallbacks) {
  if (mode === 'real') {
    cb.onLayerChange?.('real')
    cb.onToggleCanaries?.(false)
  } else if (mode === 'synthetic') {
    cb.onLayerChange?.('synthetic')
    cb.onToggleCanaries?.(false)
  } else if (mode === 'canaries') {
    cb.onLayerChange?.('both')
    cb.onToggleCanaries?.(true)
    cb.onToggleLinks?.(true)
  } else if (mode === 'split') {
    cb.onLayerChange?.('both')
    cb.onToggleCanaries?.(true)
    cb.onToggleLinks?.(false)
  } else {
    // 'both'
    cb.onLayerChange?.('both')
    cb.onToggleCanaries?.(true)
  }
}

/** The floating card's content for a clicked cluster. */
export function inspectedDetailFor(
  type: PointKind,
  cloud: Cloud | null,
  palette: ChamberPalette,
): InspectedDetail {
  if (type === 'real') {
    return {
      type: 'real',
      title: 'Sensitive Training Records (Ground Truth)',
      color: palette.realHex,
      count: cloud?.real.length ?? 0,
      description:
        'Original sensitive records from the source training distribution. Under differential privacy, individual record presence is mathematically obscured.',
    }
  }
  if (type === 'synthetic') {
    return {
      type: 'synthetic',
      title: 'DP Synthetic Cloud (AIM Generative Output)',
      color: palette.synthHex,
      count: cloud?.synthetic.length ?? 0,
      description:
        'Calibrated synthetic samples generated under strict DP bounds (ε). Aims to keep joint column correlations; the ε guarantee bounds what any one training record can change, it does not promise zero memorisation.',
    }
  }
  return {
    type: 'canary',
    title: 'Adversarial Canary Decoys (Audit Probes)',
    color: palette.canaryHex,
    count: cloud?.canaries.length ?? 0,
    description:
      'High-dimensional outlier decoys planted during generation. The empirical distance to the nearest synthetic sample establishes the verified privacy ceiling.',
  }
}
